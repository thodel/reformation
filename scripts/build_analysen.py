#!/usr/bin/env python3
"""Who spoke how much, who answered whom, and did the final redaction cut one side?

Three questions put to the 629 votes of the final redaction (A V 1447):

Shares     Words per speaker, party and thesis, counted in the final redaction.
Answers    Which vote answers which, from data/register/vote_references.json.
           Only answers that the text itself shows are in there, so a vote
           without an answer may still have been answered without saying so.
Cuts       For every vote the length in the final redaction against the median
           of the four protocols. Compared is the stretch between the first and
           the last word both have, so that a vote boundary set elsewhere does
           not count. Page numbers, abbreviated references and headings are left
           out. The party is a property of the speaker, not of the vote; the
           permutation test therefore exchanges speakers, not votes.

The party of each speaker is kept by hand in data/analyse/lager.tsv, the
passages missing from the final redaction in data/analyse/weggefallen.tsv.

Output  data/analyse/analysen.json

Usage:
  python3 scripts/build_analysen.py [--check]
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import random
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from align_redaktionen import align, content, page_lines, words  # noqa: E402
from build_redaktionen import PROTOCOLS, WITNESSES, locate, read_votes  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "analyse"
OUT = DATA / "analysen.json"
INDEX = ROOT / "data" / "comparison" / "redaktionen" / "index.json"
REFERENCES = ROOT / "data" / "register" / "vote_references.json"
VERSION = 2
PARTIES = ("reformiert", "altglaeubig", "gegen4", "leitung")
LEAST = 20       # common words a vote needs for the length comparison
SHORT = 40       # shorter votes ("bevilch es der gschrifft") call for no answer
ROUNDS = 20_000
# Votes whose stretch contains something else than the vote itself.
LEFT_OUT = {
    4: "vor dem Votum steht bei den Schreibern der Aufruf der Orte",
    7: "in der Schlussredaktion ist ein Briefentwurf eingebunden (S. 36)",
    483: "davor fehlt ein Wortwechsel zweier anderer Redner, siehe weggefallen.tsv",
    629: "die Erklärung der drei Appenzeller steht in der Schlussredaktion an anderer Stelle (Votum 379)",
}


def table(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8") as handle:
        return list(csv.DictReader(handle, delimiter="\t", quoting=csv.QUOTE_NONE))


def state() -> str:
    digest = hashlib.md5(f"v{VERSION}".encode())
    digest.update(json.loads(INDEX.read_text(encoding="utf-8"))["stand"].encode())
    for path in (REFERENCES, DATA / "lager.tsv"):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def length_ratios(votes: list[dict[str, Any]]) -> dict[int, float]:
    """Vote -> log of its length in the final redaction over the protocols' median."""
    texts = {k: words(page_lines(WITNESSES[k])) for k in "S" + PROTOCOLS}
    base = texts["S"]
    links = {k: align(base, texts[k]) for k in PROTOCOLS}
    counted = {}
    for k, ws in texts.items():
        counted[k] = [0]
        for w in ws:
            counted[k].append(counted[k][-1] + bool(content([w.text])))
    first: dict[int, int] = {}
    for i, w in enumerate(base):
        first.setdefault(w.page, i)
    starts = sorted(at for v in read_votes() if (at := locate(v, base, first)) is not None)
    out = {}
    for vote, at, end in zip(votes, starts, [*starts[1:], len(base)]):
        if vote["n"] in LEFT_OUT or vote.get("umgestellt"):
            continue
        ratios = []
        for k in PROTOCOLS:
            hit = [i for i in range(at, end) if i in links[k] and len(base[i].key) > 1]
            if len(hit) < LEAST:
                continue
            here = counted["S"][hit[-1] + 1] - counted["S"][hit[0]]
            there = counted[k][links[k][hit[-1]] + 1] - counted[k][links[k][hit[0]]]
            if here and there:
                ratios.append(math.log(here / there))
        if len(ratios) >= 3:
            out[vote["n"]] = statistics.median(ratios)
    return out


def permutation(values: dict[str, list[float]], group: set[str], rounds: int = ROUNDS) -> tuple[float, float]:
    """Difference of means, group against the rest, and its two-sided p over speakers."""
    sums = {name: (sum(v), len(v)) for name, v in values.items()}
    total, number = sum(s for s, _ in sums.values()), sum(n for _, n in sums.values())

    def difference(names: Any) -> float:
        s, n = (sum(sums[x][i] for x in names) for i in (0, 1))
        return s / n - (total - s) / (number - n)

    seen = difference(group)
    chance, names = random.Random(1528), sorted(sums)
    extreme = sum(abs(difference(chance.sample(names, len(group)))) >= abs(seen) - 1e-12 for _ in range(rounds))
    return seen, (extreme + 1) / (rounds + 1)


def cuts(votes: list[dict[str, Any]], party: dict[str, str]) -> dict[str, Any]:
    ratio = length_ratios(votes)
    by_party: dict[str, list[float]] = defaultdict(list)
    by_speaker: dict[str, list[float]] = defaultdict(list)
    for vote in votes:
        if vote["n"] in ratio:
            by_party[party[vote["sprecher"]]].append(ratio[vote["n"]])
            by_speaker[vote["sprecher"]].append(ratio[vote["n"]])

    def percent(x: float) -> float:
        return round(100 * (math.exp(x) - 1), 1)

    two = {s: v for s, v in by_speaker.items() if party[s] in ("reformiert", "altglaeubig")}
    old = {s for s in two if party[s] == "altglaeubig"}
    seen, p = permutation(two, old)
    calm = {s: kept for s, v in two.items() if (kept := [x for x in v if abs(x) < 0.25])}
    seen_calm, p_calm = permutation(calm, old & set(calm))
    return {
        "lager": {k: {"voten": len(v), "median": percent(statistics.median(v)), "mittel": percent(statistics.mean(v))}
                  for k in PARTIES if (v := by_party.get(k))},
        "unterschied": percent(seen), "p": round(p, 3),
        "ohne_ausreisser": {"unterschied": percent(seen_calm), "p": round(p_calm, 3),
                            "voten": sum(len(v) for v in calm.values())},
        "redner": {"reformiert": len(two) - len(old), "altglaeubig": len(old)},
        "voten": [[n, percent(x)] for n, x in sorted(ratio.items())],
        "ausgenommen": [[n, why] for n, why in LEFT_OUT.items()],
    }


def answers(votes: list[dict[str, Any]], references: list[dict[str, Any]], party: dict[str, str]) -> dict[str, Any]:
    speaker = {v["n"]: v["sprecher"] for v in votes}
    pairs: dict[tuple[str, str], list[list[int]]] = defaultdict(list)
    met: set[int] = set()
    for r in references:
        if not r.get("auf"):
            continue
        a, b = speaker[r["von"]], speaker[r["auf"]]
        if r["art"] in ("antwort", "zustimmung") and a != b:
            met.add(r["auf"])
        if r["art"] == "antwort" and a != b and [r["von"], r["auf"]] not in pairs[a, b]:
            pairs[a, b].append([r["von"], r["auf"]])
    silent = [v for v in votes if v["woerter"]["S"] >= SHORT and party[v["sprecher"]] != "leitung"]

    def unanswered(among: list[dict[str, Any]]) -> dict[str, list[int]]:
        return {k: [sum(v["n"] not in met for v in among if party[v["sprecher"]] == k),
                    sum(party[v["sprecher"]] == k for v in among)] for k in PARTIES[:3]}

    # The first and the last vote on a thesis and the speeches outside the
    # theses call for an answer less often, whoever gives them.
    edge = {pick(v["n"] for v in votes if v["these"] == t) for t in {v["these"] for v in votes} for pick in (min, max)}
    middle = [v for v in silent if v["these"].isdigit() and v["these"] != "0" and v["n"] not in edge]
    crossing = Counter()
    for (a, b), found in pairs.items():
        crossing[party[a], party[b]] += len(found)
    return {
        "paare": [{"von": a, "auf": b, "stellen": sorted(s)} for (a, b), s in sorted(pairs.items(), key=lambda x: (-len(x[1]), x[0]))],
        "lager": [[a, b, n] for (a, b), n in sorted(crossing.items(), key=lambda x: -x[1])],
        "ohne_antwort": unanswered(silent),
        "ohne_antwort_mitten": unanswered(middle),
        "laengste_ohne_antwort": [[v["n"], v["sprecher"], v["these"], v["woerter"]["S"]] for v in sorted(silent, key=lambda v: -v["woerter"]["S"]) if v["n"] not in met][:20],
    }


def shares(votes: list[dict[str, Any]], party: dict[str, str]) -> dict[str, Any]:
    speakers: dict[str, dict[str, Any]] = {}
    theses: dict[str, Counter] = {}
    for v in votes:
        if v["sprecher"] == "An den Leser":
            continue
        s = speakers.setdefault(v["sprecher"], {"name": v["sprecher"], "lager": party[v["sprecher"]], "voten": 0, "woerter": 0, "thesen": {}})
        s["voten"] += 1
        s["woerter"] += v["woerter"]["S"]
        s["thesen"][v["these"]] = s["thesen"].get(v["these"], 0) + v["woerter"]["S"]
        theses.setdefault(v["these"], Counter())[party[v["sprecher"]]] += v["woerter"]["S"]
    return {
        "redner": sorted(speakers.values(), key=lambda s: -s["woerter"]),
        "thesen": [{"these": t, **{k: c[k] for k in PARTIES if c[k]}} for t, c in theses.items()],
    }


def build() -> dict[str, Any]:
    votes = json.loads(INDEX.read_text(encoding="utf-8"))["voten"]
    references = json.loads(REFERENCES.read_text(encoding="utf-8"))["verweise"]
    party = {r["sprecher"]: r["lager"] for r in table(DATA / "lager.tsv")}
    if missing := {v["sprecher"] for v in votes} - set(party):
        raise SystemExit(f"data/analyse/lager.tsv: no party for {', '.join(sorted(missing))}")
    return {"stand": state(), "anteile": shares(votes, party),
            "antworten": answers(votes, references, party), "kuerzung": cuts(votes, party)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--check", action="store_true", help="report staleness only")
    args = parser.parse_args()
    fresh = OUT.exists() and json.loads(OUT.read_text(encoding="utf-8")).get("stand") == state()
    if args.check or fresh:
        print("analysen: " + ("fresh" if fresh else "STALE"))
        return 0 if fresh else 1
    result = build()
    OUT.write_text(json.dumps(result, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    cut = result["kuerzung"]
    print(f"analysen: {len(cut['voten'])} votes compared, difference {cut['unterschied']} % (p = {cut['p']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
