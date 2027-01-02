#!/usr/bin/env python3
"""Which protocol does the final redaction follow, and where?

Four scribes took down the disputation of 1528 side by side: Hertwig, Cyro,
Schöni and Rümlang. The final redaction (A V 1447) was made from their
protocols and is itself the copy from which Froschauer's 1528 print was set.
This script measures, place by place, which protocol the final redaction goes
with, and lays the four protocols, the final redaction and the print side by
side for every vote.

The measure is the shared singular reading. Where three protocols agree and the
fourth differs, the final redaction can go with the one or with the three. A
source copied word for word shows in the first number; a protocol that was not
used shares its peculiarities only by chance. Agreement of all four says nothing
and is not counted. Spelling, abbreviations and Bible references are not
counted either: every scribe treats them as he likes.

What the numbers cannot do: they rest on machine-read transcriptions. Words that
a scribe struck out are transcribed too, so a source can look less closely
followed than it was. Single places therefore need a look at the image; those
that were checked are kept by hand in data/segments/redaktionen_befunde.json.

Input   data/segments/voten_schlussredaktion.tsv  (votes, by hand and machine)
Output  data/comparison/redaktionen/index.json    (profile, votes)
        data/comparison/redaktionen/votum_<n>.json (texts and readings)
        data/comparison/redaktionen/zeilen.json   (lines of each vote per witness)

Rerun when a transcription changes; an unchanged corpus writes nothing.

Usage:
  python3 scripts/build_redaktionen.py [--check] [--force]
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from align_redaktionen import (  # noqa: E402
    BREAK_RE,
    WORD_RE,
    Unit,
    Word,
    align,
    fold,
    other_words,
    page_lines,
    ratio,
    same_reading,
    variation_units,
    words,
)
from passages import assign, broken, divide, numbers, states  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
VOTES = ROOT / "data" / "segments" / "voten_schlussredaktion.tsv"
OUT = ROOT / "data" / "comparison" / "redaktionen"
VERSION = 2  # raise when the method or the output format changes

WITNESSES = {
    "S": "a_v_1447_schlussredaktion",
    "H": "a_v_1443_hertwig",
    "C": "a_v_1444_cyro",
    "O": "a_v_1445_schoeni",
    "R": "a_v_1446_ruemlang",
    "D": "druck_1528",
}
PROTOCOLS = "HCOR"
STEP = 10
# Written pages bound in the middle of a vote that belong to no vote: pen trials
# and drafts of a letter in the final redaction.
FOREIGN = {"S": {36}}

# The parts of the final redaction, as found: hand and main source change
# together, at blank pages, and once in the middle of page 751.
PARTS = (
    {"teil": "A1", "seiten": [16, 270], "inhalt": "1. Schlussrede", "hand": "A", "leitet": "C"},
    {"teil": "B1", "seiten": [276, 348], "inhalt": "2. und 3. Schlussrede", "hand": "B", "leitet": "H"},
    {"teil": "A2", "seiten": [354, 561], "inhalt": "4. Schlussrede", "hand": "A", "leitet": "C"},
    {"teil": "B2", "seiten": [566, 750], "inhalt": "5. bis 10. Schlussrede", "hand": "B", "leitet": "H"},
    {"teil": "A3", "seiten": [751, 752], "inhalt": "Schlusswort an den Leser", "hand": "A", "leitet": "C"},
)


def source_state(pages: dict[str, dict[int, list[str]]]) -> str:
    digest = hashlib.md5(f"v{VERSION}".encode())
    digest.update(VOTES.read_bytes())
    for k in WITNESSES:
        digest.update(json.dumps(pages[k], ensure_ascii=False).encode("utf-8"))
    return digest.hexdigest()


def read_votes() -> list[dict[str, str]]:
    with VOTES.open(encoding="utf-8") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def locate(vote: dict[str, str], base: list[Word], first: dict[int, int]) -> int | None:
    """Position of a vote's opening words.

    The list names page and opening words rather than a line number, so that a
    corrected transcription does not move the votes.
    """
    keys = [k for k in (fold(w) for w in WORD_RE.findall(vote["anfang"])) if k]
    page = int(vote["seite"])
    lo = first.get(page)
    if lo is None or not keys:
        return None
    hi = min((i for p, i in first.items() if p > page), default=len(base))
    best, where = 0.0, None
    for i in range(lo, hi):
        window = [w.key for w in base[i : i + len(keys)]]
        score = sum(ratio(a, b) for a, b in zip(keys, window)) / len(keys)
        if score > best:
            best, where = score, i
    return where if best >= 60 else None


def grouping(unit: Unit) -> tuple[str, str] | None:
    """("mit", X) when S shares the singular reading of X, ("gegen", X) when S
    goes with the other three, None when the place decides nothing."""
    c = unit.content
    for x in PROTOCOLS:
        others = [k for k in PROTOCOLS if k != x]
        if not all(same_reading(c[a], c[b]) for i, a in enumerate(others) for b in others[i + 1 :]):
            continue
        if any(same_reading(c[x], c[k]) for k in others):
            continue
        if same_reading(c["S"], c[x]):
            return "mit", x
        if same_reading(c["S"], c[others[0]]):
            return "gegen", x
        return None
    return None


def is_strong(unit: Unit, x: str) -> bool:
    other = next(k for k in PROTOCOLS if k != x)
    return other_words(unit.content[x], unit.content[other])


def tally(rows: list[tuple[Unit, str, str]]) -> dict[str, list[int]]:
    """protocol -> [S with it, S against it, the same two for other words only]"""
    out = {k: [0, 0, 0, 0] for k in PROTOCOLS}
    for unit, side, x in rows:
        offset = 0 if side == "mit" else 1
        out[x][offset] += 1
        if is_strong(unit, x):
            out[x][2 + offset] += 1
    return out


def moved_to(part: list[Word], other: list[Word], n: int = 4) -> tuple[int, int, float] | None:
    """Where else a vote stands that is missing at its place."""
    grams: dict[tuple[str, ...], list[int]] = {}
    for i in range(len(other) - n + 1):
        grams.setdefault(tuple(w.key for w in other[i : i + n]), []).append(i)
    hits = sorted(j for i in range(len(part) - n + 1)
                  if len(found := grams.get(tuple(w.key for w in part[i : i + n]), [])) == 1
                  for j in found)
    best: list[int] = []
    for i, start in enumerate(hits):
        inside = [j for j in hits[i:] if j <= start + 1.4 * len(part)]
        if len(inside) > len(best):
            best = inside
    share = len(best) / max(1, len(part) - n + 1)
    return (best[0], best[-1] + n, share) if len(part) >= 25 and share >= 0.2 else None


def phrases(part: list[Word], other: list[Word], n: int = 4) -> float:
    """Share of the vote's four-word phrases found anywhere in the witness.

    Two different texts at the same place share single words; phrases tell them
    apart from one text badly preserved.
    """
    if len(part) < 20:
        return 1.0
    grams = {tuple(w.key for w in other[i : i + n]) for i in range(len(other) - n + 1)}
    count = len(part) - n + 1
    return sum(tuple(w.key for w in part[i : i + n]) in grams for i in range(count)) / count


def with_heading(ws: list[Word], first: int, before: int, reach: int = 15) -> int:
    """Start of a vote including its heading.

    The scribes name the speaker differently ("Pfarrer von Sant Gallen",
    "Benedictus Burgawer"), so the heading is often not aligned. It is the first
    full line between the end of the vote before and the first aligned word.
    """
    start = max(before + 1, first - reach, 1)
    for j in range(start, first - 1):
        # "End der drytten schlußred." still belongs to the thesis before.
        if ws[j].key == fold("End") and ws[j + 1].key == fold("der") and ws[j].line != ws[j - 1].line:
            start = j + 1
    for j in range(start, first):
        if (ws[j].page, ws[j].line) != (ws[j - 1].page, ws[j - 1].line):
            return j
    return first


def runs(lines: dict[int, list[str]], ws: list[Word], lo: int, hi: int,
         marks: dict[int, str], passage: dict[int, int] | None = None) -> list[dict[str, Any]]:
    """Text between two word positions, by page, as [text, mark, passage] runs.

    The passage is 0 where the text belongs to none.
    """
    passage = passage or {}
    out: list[dict[str, Any]] = []
    if hi <= lo:
        return out
    begin, end = (ws[lo].page, ws[lo].line), (ws[hi - 1].page, ws[hi - 1].line)
    by_line: dict[tuple[int, int], list[int]] = {}
    for i in range(lo, hi):
        by_line.setdefault((ws[i].page, ws[i].line), []).append(i)
    last = lo - 1
    for page, text in lines.items():
        if not begin[0] <= page <= end[0]:
            continue
        parts: list[list[Any]] = []

        def put(chunk: str, mark: str, number: int) -> None:
            if not chunk:
                return
            if parts and parts[-1][1:] == [mark, number]:
                parts[-1][0] += chunk
            else:
                parts.append([chunk, mark, number])

        for number, line in enumerate(text):
            if not begin <= (page, number) <= end:
                continue
            column = ws[lo].start if (page, number) == begin else 0
            stop = ws[hi - 1].end if (page, number) == end and hi < len(ws) \
                and (ws[hi].page, ws[hi].line) == end else len(line)
            for i in by_line.get((page, number), []):
                word = ws[i]
                if word.end <= column:
                    continue
                here = passage.get(i, 0)
                # What stands between two passages goes to the one before.
                before = passage.get(i - 1, 0) if i > lo else here
                put(line[column : word.start], parts[-1][1] if parts and marks.get(i) else "", before)
                put(line[word.start : word.end], marks.get(i, ""), here)
                column = word.end
                last = i
            # The first half of a word broken at the line end goes with its second half.
            rest = last + 1 if last + 1 < hi and broken(ws[last + 1]) else max(last, lo)
            put(line[column:stop] + "\n", "", passage.get(rest, 0))
        out.append({"seite": page, "text": parts})
    return out


def line_spans(ws: list[Word], spans: list[tuple[int, int, int, bool]]) -> list[list[int]]:
    """[vote, page, line, last page, last line] for the viewer, lines counted from 0.

    A few words left over before the next vote belong to the vote before; the
    alignment only lost them. Longer gaps are notes of the scribe between two
    votes and stay outside.
    """
    out = []
    spans = sorted(spans, key=lambda s: s[1])
    for i, (number, lo, hi, moved) in enumerate(spans):
        following = spans[i + 1][1] if i + 1 < len(spans) else len(ws)
        if 0 < following - hi <= 5 and not moved:
            hi = following
        last = ws[hi - 1]
        end = (last.page, last.line)
        # A line two votes share goes to the one that begins there.
        if hi == following and hi < len(ws) and (ws[hi].page, ws[hi].line) == end and hi - 1 > lo:
            before = [w for w in ws[lo:hi] if (w.page, w.line) < end]
            if before:
                end = (before[-1].page, before[-1].line)
        out.append([number, ws[lo].page, ws[lo].line, *end])
    return sorted(out)


def foreign_pages(ws: list[Word], spans: list[list[int]], known: set[int]) -> list[int]:
    """Pages inside a vote that are not part of it, for the viewer.

    A leaf left blank gives the recognition a few words of noise, one or two to
    the line; the shortest written page has three. Pages that hold another text
    are named in FOREIGN.
    """
    count = Counter(w.page for w in ws)
    lines = Counter(page for page, _ in {(w.page, w.line) for w in ws})
    inside = {p for _, first, _, last, _ in spans for p in range(first + 1, last)}
    return sorted(p for p in inside if p in known or (0 < count[p] < 35 and count[p] < 2 * lines[p]))


def build(pages: dict[str, dict[int, list[str]]]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    texts = {k: words(p) for k, p in pages.items()}
    base = texts["S"]
    links = {k: align(base, texts[k]) for k in WITNESSES if k != "S"}
    units = variation_units("S", texts, links, PROTOCOLS)
    decided = [(u, *g) for u in units if (g := grouping(u))]

    profile = []
    for start in range(10, max(w.page for w in base) + 1, STEP):
        rows = [r for r in decided if start <= r[0].page < start + STEP]
        if rows:
            profile.append({"von": start, "bis": start + STEP - 1, "zahl": tally(rows)})
    parts = []
    for part in PARTS:
        lo, hi = part["seiten"]
        parts.append({**part, "zahl": tally([r for r in decided if lo <= r[0].page <= hi])})

    first: dict[int, int] = {}
    for i, w in enumerate(base):
        first.setdefault(w.page, i)
    located = [(at, v) for v in read_votes() if (at := locate(v, base, first)) is not None]
    located.sort(key=lambda item: item[0])

    # Marks for the display. In S: the readings it shares with one protocol
    # alone, and those no protocol has. In the others: words S does not have.
    marks: dict[str, dict[int, str]] = {k: {} for k in WITNESSES}
    for unit, side, x in decided:
        if side == "mit":
            for i in range(unit.start + 1, unit.end):
                marks["S"][i] = x
    for i in range(len(base)):
        if i not in marks["S"] and not any(i in links[k] for k in PROTOCOLS):
            marks["S"][i] = "-"
    for k, link in links.items():
        reached = set(link.values())
        marks[k] = {j: "-" for j in range(len(texts[k])) if j not in reached}

    votes, details = [], []
    spans: dict[str, list[tuple[int, int, int, bool]]] = {k: [] for k in WITNESSES}
    last = {k: -1 for k in links}
    for number, (at, vote) in enumerate(located, 1):
        end = located[number][0] if number < len(located) else len(base)
        # Blank pages of the final redaction carry stray marks that no other
        # witness has; a vote does not run on into them.
        # A single stray match does not make a page part of the vote.
        while base[end - 1].page != base[at].page:
            start = end - 1
            while base[start - 1].page == base[end - 1].page:
                start -= 1
            matched = sum(any(i in m for m in links.values()) for i in range(start, end))
            if matched >= 3 or matched * 2 >= end - start:
                break
            end = start
        part = base[at:end]
        rows = [r for r in decided if at <= r[0].start < end]
        entry: dict[str, Any] = {
            "n": number,
            "these": vote["these"],
            "tag": int(vote["tag"]),
            "sprecher": vote["sprecher"],
            "seiten": {"S": [part[0].page, part[-1].page]},
            "woerter": {"S": len(part)},
            "deckung": {},
            "zahl": {k: v[:2] for k, v in tally(rows).items()},
        }
        if vote["bemerkung"]:
            entry["bemerkung"] = vote["bemerkung"]
        if vote["herkunft"] == "hand":
            entry["hand"] = 1
        cuts = divide(base, at, end, pages["S"], list(links.values()))
        of = numbers(cuts, end)
        passages: list[dict[str, str]] = [{} for _ in cuts]
        text = {"S": runs(pages["S"], base, at, end, marks["S"], of)}
        spans["S"].append((number, at, end, False))
        for k, link in links.items():
            hit = [link[i] for i in range(at, end) if i in link]
            share = len(hit) / len(part)
            entry["deckung"][k] = round(100 * share)
            lo, hi = (hit[0], hit[-1] + 1) if hit else (0, 0)
            if share < 0.35 and (moved := moved_to(part, texts[k])):
                lo, hi = moved[0], moved[1]
                entry.setdefault("umgestellt", {})[k] = round(100 * moved[2])
            elif share < 0.15 or (share < 0.35 and phrases(part, texts[k]) < 0.03):
                entry.setdefault("fehlt", []).append(k)
                continue
            else:
                lo = with_heading(texts[k], lo, last[k])
                last[k] = hi - 1
            entry["seiten"][k] = [texts[k][lo].page, texts[k][hi - 1].page]
            entry["woerter"][k] = hi - lo
            spans[k].append((number, lo, hi, k in entry.get("umgestellt", {})))
            moved_here = k in entry.get("umgestellt", {})
            if moved_here:
                # The great alignment runs past a moved vote; align it by itself.
                own = align(part, texts[k][lo:hi])
                link = {at + i: lo + j for i, j in own.items()}
            there = assign(of, link, lo, hi)
            for n, what in states(of, link, there).items():
                passages[n - 1][what] = passages[n - 1].get(what, "") + k
            text[k] = runs(pages[k], texts[k], lo, hi, {} if moved_here else marks[k], there)
        votes.append(entry)
        readings = []
        for unit, side, x in rows:
            readings.append({
                "seite": unit.page, "art": side, "zeuge": x, "stark": is_strong(unit, x),
                "vor": base[unit.start].text, "nach": base[unit.end].text,
                "text": {k: " ".join(r) for k, r in unit.readings.items()},
            })
        details.append({**entry, "text": text, "abschnitte": passages, "lesarten": readings})
    index = {
        "zeugen": WITNESSES,
        "stand": source_state(pages),
        "teile": parts,
        "profil": profile,
        "voten": votes,
        "ohne_ort": len(read_votes()) - len(located),
    }
    index["zeilen"] = {k: line_spans(texts[k], spans[k]) for k in WITNESSES}
    index["zeilen"]["fremd"] = {k: foreign_pages(texts[k], index["zeilen"][k], FOREIGN.get(k, set())) for k in WITNESSES}
    return index, details


def dump(path: Path, data: Any) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--check", action="store_true", help="report staleness only")
    parser.add_argument("--force", action="store_true", help="rebuild even if nothing changed")
    args = parser.parse_args()

    pages = {k: page_lines(key) for k, key in WITNESSES.items()}
    index_path = OUT / "index.json"
    fresh = index_path.exists() and (OUT / "zeilen.json").exists() and \
        json.loads(index_path.read_text(encoding="utf-8")).get("stand") == source_state(pages)
    if args.check:
        print("redaktionen: " + ("fresh" if fresh else "STALE"))
        return 0 if fresh else 1
    if fresh and not args.force:
        print("redaktionen: unchanged")
        return 0
    index, details = build(pages)
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("votum_*.json"):
        old.unlink()
    for detail in details:
        dump(OUT / f"votum_{detail['n']}.json", detail)
    dump(OUT / "zeilen.json", index.pop("zeilen"))
    dump(index_path, index)
    print(f"redaktionen: {len(details)} votes written, {index['ohne_ort']} not located")
    for part in index["teile"]:
        shares = ", ".join(f"{k} {v[0]}/{v[0] + v[1]}" for k, v in part["zahl"].items())
        print(f"  {part['teil']} S. {part['seiten'][0]}-{part['seiten'][1]}: {shares}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
