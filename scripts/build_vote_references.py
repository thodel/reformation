#!/usr/bin/env python3
"""Which vote of the disputation refers to which other vote, and where?

Two sources, both kept by hand and never written here:

* data/register/vote_references.tsv: passages of the final redaction in which a
  speaker takes up what was said before ("wie her Berchtold geseit", "vff min
  Inred"). One line per pair of votes, with the clearest passage. Read by a
  language model from the machine-read text, every quotation checked against it.
* data/register/print_margin_references.tsv: the references Froschauer's print
  of 1528 has in its margins ("Sůch hieuor am 63. blatt"), numbers checked on
  the image. A leaf holds several votes, so the target is the leaf.

This script finds each quotation in the current text, follows it into the other
witnesses by the word alignment and lists the votes on the leaves named.

Output  data/register/vote_references.json

Usage:
  python3 scripts/build_vote_references.py [--check]
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from align_redaktionen import align, page_lines, words  # noqa: E402
from build_bible_citations import Finder, wording  # noqa: E402
from build_redaktionen import OUT as VOTES, WITNESSES  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
TABLE = ROOT / "data/register/vote_references.tsv"
MARGINS = ROOT / "data/register/print_margin_references.tsv"
OUT = ROOT / "data/register/vote_references.json"
KINDS = ("antwort", "zustimmung", "eigen", "erwaehnung")


def read(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t", quoting=csv.QUOTE_NONE))


def readable(text: str) -> str:
    """The quotation without the marks of a word broken over a line."""
    return re.sub(r"\s+", " ", re.sub(r"\s*(//|¬)\s*", "", text)).strip()


def leaf_pages(leaf: int) -> tuple[int, int]:
    """Images of a leaf of the print; leaf I recto is image 17."""
    return 2 * leaf + 15, 2 * leaf + 16


def build() -> dict[str, Any]:
    pages = {k: page_lines(key) for k, key in WITNESSES.items()}
    texts = {k: words(p) for k, p in pages.items()}
    links = {k: align(texts["S"], texts[k]) for k in texts if k != "S"}
    votes = {v["n"]: v for v in json.loads((VOTES / "index.json").read_text(encoding="utf-8"))["voten"]}
    lines = json.loads((VOTES / "zeilen.json").read_text(encoding="utf-8"))
    finder = Finder(pages["S"], texts["S"])
    entries, lost = [], []
    for row in read(TABLE):
        source = int(row["von"])
        entry: dict[str, Any] = {"von": source, "art": row["art"], "beleg": readable(row["beleg"]), "was": row["was"]}
        if row["auf"]:
            entry["auf"] = int(row["auf"])
        else:
            entry["ziel"] = row["ziel"]
        if row["sicher"] != "1":
            entry["unsicher"] = 1
        first, last = votes[source]["seiten"]["S"]
        place = next((hit for p in range(first, last + 1) if (hit := finder.find(p, row["beleg"]))), None)
        if place is None:
            lost.append(f"{source}: {row['beleg']}")
        where = {"S": texts["S"][place[0]].page if place else first}
        for k, link in links.items():
            found = wording(*place, link) if place else None
            if found and found[0] <= found[1]:
                where[k] = texts[k][found[0]].page
            elif k in votes[source]["seiten"]:
                where[k] = votes[source]["seiten"][k][0]
        entry["orte"] = where
        entries.append(entry)
    pairs = {(e["von"], e.get("auf")) for e in entries}
    margins = []
    for row in read(MARGINS):
        source, leaves = int(row["votum"]), [int(n) for n in row["blaetter"].split(",")]
        there = {leaf: [n for n, p, _, q, _ in lines["D"] if n != source and p <= leaf_pages(leaf)[1] and q >= leaf_pages(leaf)[0]]
                 for leaf in leaves}
        margins.append({"von": source, "seite": int(row["seite"]), "blatt": [[leaf, there[leaf]] for leaf in leaves],
                        "im_text": sorted({n for ns in there.values() for n in ns if (source, n) in pairs})})
    return {"nicht_gefunden": lost, "verweise": entries, "rand": margins}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="only say whether the output is up to date")
    args = parser.parse_args(argv)
    data = build()
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace('},{"von"', '},\n{"von"') + "\n"
    if args.check:
        fresh = OUT.exists() and OUT.read_text(encoding="utf-8") == text
        print("vote references:", "fresh" if fresh else "stale")
        return 0 if fresh else 1
    OUT.write_text(text, encoding="utf-8")
    entries, margins = data["verweise"], data["rand"]
    print(f"{len(entries)} references, {sum('auf' in e for e in entries)} with a target, "
          f"{sum('unsicher' in e for e in entries)} uncertain, {len(data['nicht_gefunden'])} quotations not found")
    print(f"{len(margins)} margins of the print, {sum(bool(m['im_text']) for m in margins)} "
          "of them lead to a leaf the text refers to as well")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
