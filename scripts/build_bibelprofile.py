#!/usr/bin/env python3
"""Which parts of the Bible did each speaker draw on, and which chapters did both sides claim?

Counted are the citations of data/register/bible_citations.json, one per naming
of a book in the final redaction (A V 1447).

Profiles   Citations per speaker and group of books, for speakers with at least
           LEAST citations. What a speaker cites depends on the theses they
           spoke to: whoever speaks on the fourth cites the Last Supper. So each
           count stands against an expected one, the mix the other speakers cite
           on the same theses, weighted by how often the speaker cites there.
Chance     Citations come in bundles, several to a vote. The test therefore
           exchanges whole votes between the speakers of a thesis. With dozens
           of comparisons some deviate by chance; ``fest`` marks those that hold
           after multiplying p by the number of comparisons (Bonferroni).
Chapters   Every chapter named, with the citations per party.

What both sides made of the chapters in dispute is kept by hand in
data/analyse/bibelstellen_streit.tsv.

Output  data/analyse/bibelprofile.json

Usage:
  python3 scripts/build_bibelprofile.py [--check]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from build_analysen import DATA, INDEX, PARTIES, ROOT, table  # noqa: E402

CITATIONS = ROOT / "data" / "register" / "bible_citations.json"
OUT = DATA / "bibelprofile.json"
VERSION = 1
LEAST = 30       # citations a speaker needs for a profile
ROUNDS = 10_000
# Short form, name, books. Hebrews stands apart from Paul, as today; in 1528 it passed for his.
GROUPS = [tuple(x.split("|")) for x in """mose|Mose und Geschichte|Gen Ex Lev Num Dtn Jos Ri Rut 1Sam 2Sam 1Kön 2Kön 1Chr 2Chr Esra Neh Est
psalmen|Psalmen und Weisheit|Ijob Ps Spr Koh Hld
propheten|Propheten|Jes Jer Klgl Ez Dan Hos Joel Am Obd Jona Mi Nah Hab Zef Hag Sach Mal
spaet|Spätschriften|Tob Jdt Weish Sir Bar 1Makk 2Makk
evangelien|Evangelien|Mt Mk Lk Joh
apg|Apostelgeschichte|Apg
paulus|Paulusbriefe|Röm 1Kor 2Kor Gal Eph Phil Kol 1Thess 2Thess 1Tim 2Tim Tit Phlm
briefe|Hebräer und übrige Briefe|Hebr Jak 1Petr 2Petr 1Joh 2Joh 3Joh Jud
offb|Offenbarung|Offb""".splitlines()]
KEYS = [g[0] for g in GROUPS]
GROUP_OF = {book: i for i, g in enumerate(GROUPS) for book in g[2].split()}


def state() -> str:
    digest = hashlib.md5(f"v{VERSION}".encode())
    for path in (CITATIONS, INDEX, DATA / "lager.tsv"):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def bundles(citations: list[dict[str, Any]], group_of: dict[str, int] = GROUP_OF) -> dict[str, list[tuple[str, list[int]]]]:
    """Thesis -> one (speaker, citations per group) for each vote that cites."""
    votes: dict[tuple[str, int], tuple[str, list[int]]] = {}
    for e in citations:
        votes.setdefault((e["t"], e["v"]), (e["wer"], [0] * len(KEYS)))[1][group_of[e["b"]]] += 1
    out: dict[str, list[tuple[str, list[int]]]] = defaultdict(list)
    for (thesis, _), bundle in votes.items():
        out[thesis].append(bundle)
    return out


def compare(by_thesis: dict[str, list[tuple[str, list[int]]]], speakers: list[str]) -> dict[str, tuple[list[int], list[float]]]:
    """Speaker -> citations per group, and those expected from the others on the same theses."""
    size = range(len(KEYS))
    wanted = set(speakers)
    seen = {s: [0] * len(KEYS) for s in speakers}
    expected = {s: [0.0] * len(KEYS) for s in speakers}
    for votes in by_thesis.values():
        total, own = [0] * len(KEYS), {}
        for who, counts in votes:
            mine = own.setdefault(who, [0] * len(KEYS)) if who in wanted else None
            for i, n in enumerate(counts):
                if n:
                    total[i] += n
                    if mine is not None:
                        mine[i] += n
        everything = sum(total)
        for who, mine in own.items():
            number = sum(mine)
            others = everything - number
            for i in size:
                seen[who][i] += mine[i]
                # Alone on a thesis there is nobody to compare with.
                expected[who][i] += number * (total[i] - mine[i]) / others if others else mine[i]
    return {s: (seen[s], expected[s]) for s in speakers}


def chance(by_thesis: dict[str, list[tuple[str, list[int]]]], speakers: list[str], rounds: int = ROUNDS) -> dict[str, list[float]]:
    """Two-sided p for every speaker and group; whole votes change hands within a thesis."""
    def deviations(found: dict[str, tuple[list[int], list[float]]]) -> dict[str, list[float]]:
        return {s: [abs(a - b) / max(1, sum(seen)) for a, b in zip(seen, expected)] for s, (seen, expected) in found.items()}

    real, dice = deviations(compare(by_thesis, speakers)), random.Random(1528)
    extreme = {s: [0] * len(KEYS) for s in speakers}
    names = {t: [who for who, _ in votes] for t, votes in by_thesis.items()}
    for _ in range(rounds):
        mixed = {}
        for t, votes in by_thesis.items():
            dice.shuffle(names[t])
            mixed[t] = [(who, counts) for who, (_, counts) in zip(names[t], votes)]
        for s, found in deviations(compare(mixed, speakers)).items():
            for i, x in enumerate(found):
                extreme[s][i] += x >= real[s][i] - 1e-12
    return {s: [(n + 1) / (rounds + 1) for n in counts] for s, counts in extreme.items()}


def profiles(citations: list[dict[str, Any]], votes: list[dict[str, Any]], party: dict[str, str], rounds: int = ROUNDS) -> dict[str, Any]:
    number = Counter(e["wer"] for e in citations)
    speakers = [s for s, n in number.most_common() if n >= LEAST]
    by_thesis = bundles(citations)
    found, p = compare(by_thesis, speakers), chance(by_thesis, speakers, rounds)
    comparisons = len(speakers) * len(KEYS)
    length, spoken, citing = Counter(), Counter(), defaultdict(set)
    for v in votes:
        length[v["sprecher"]] += v["woerter"]["S"]
        spoken[v["sprecher"]] += 1
    for e in citations:
        citing[e["wer"]].add(e["v"])
    return {
        "vergleiche": comparisons,
        "redner": [{
            "name": s, "lager": party[s], "nennungen": number[s], "woerter": length[s],
            "voten": spoken[s], "voten_mit": len(citing[s]),
            "gruppen": found[s][0], "erwartet": [round(x, 1) for x in found[s][1]],
            "fest": [i for i in range(len(KEYS)) if p[s][i] * comparisons < 0.05],
        } for s in speakers],
        "uebrige": {"redner": len(number) - len(speakers), "nennungen": sum(n for s, n in number.items() if s not in speakers)},
    }


def chapters(citations: list[dict[str, Any]], party: dict[str, str]) -> list[list[Any]]:
    """Book, chapter and the citations of reformed, Catholic and 'only against the fourth'."""
    count: dict[tuple[str, int], Counter] = defaultdict(Counter)
    for e in citations:
        if e.get("k"):
            count[e["b"], e["k"]][party[e["wer"]]] += 1
    return [[b, k, *(c[x] for x in PARTIES[:3])] for (b, k), c in sorted(count.items(), key=lambda x: (-sum(x[1].values()), x[0]))]


def build(rounds: int = ROUNDS) -> dict[str, Any]:
    citations = json.loads(CITATIONS.read_text(encoding="utf-8"))["stellen"]
    votes = json.loads(INDEX.read_text(encoding="utf-8"))["voten"]
    party = {r["sprecher"]: r["lager"] for r in table(DATA / "lager.tsv")}
    return {
        "stand": state(),
        "gruppen": [{"id": key, "name": name, "buecher": [b for b in books.split()]} for key, name, books in GROUPS],
        "alle": [sum(GROUP_OF[e["b"]] == i for e in citations) for i in range(len(KEYS))],
        **profiles(citations, votes, party, rounds),
        "kapitel": chapters(citations, party),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--check", action="store_true", help="report staleness only")
    args = parser.parse_args()
    fresh = OUT.exists() and json.loads(OUT.read_text(encoding="utf-8")).get("stand") == state()
    if args.check or fresh:
        print("bibelprofile: " + ("fresh" if fresh else "STALE"))
        return 0 if fresh else 1
    result = build()
    OUT.write_text(json.dumps(result, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    firm = [f"{r['name']}: {KEYS[i]}" for r in result["redner"] for i in r["fest"]]
    print(f"bibelprofile: {len(result['redner'])} speakers, beyond chance: {', '.join(firm) or 'none'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
