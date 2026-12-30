#!/usr/bin/env python3
"""Find where our pages are also printed in the Abschiede and the SSRQ.

Compares every page of the disputation with three published pieces, page
against page, by shared runs of five words in folded spelling:

  EA 4/1a Nr. 487   Ausschreiben with the ten Schlussreden
  EA 4/1a Nr. 503   letters, rules and proceedings of the disputation
  SSRQ BE I/6.1 Nr. 25a   Berner Synodus (extract)

Writes data/bezuege/parallelstellen.tsv. The texts themselves are not stored:
the table holds page numbers, the number of shared runs and links. The sources
are published editions that do not change, so this runs by hand, not daily.

    python3 scripts/build_parallelstellen.py [--cache DIR]
"""
from __future__ import annotations

import argparse
import collections
import csv
import functools
import html
import json
import re
import urllib.request
from pathlib import Path

from align_redaktionen import fold

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "bezuege" / "parallelstellen.tsv"
EA = "https://thodel.github.io/ea_print_pages/v/EA_4_1a/"
SSRQ = "https://thodel.github.io/ssrq_print_pages/v/BE_I_6.1/"
WITNESSES = {
    **{k: ROOT / "data" / "disputation" / k for k in (
        "druck_1528", "a_v_1443_hertwig", "a_v_1444_cyro", "a_v_1445_schoeni",
        "a_v_1446_ruemlang", "a_v_1447_schlussredaktion")},
    **{k: ROOT / "data" / "prints" / k for k in (
        "druck_1528_04", "druck_1608_bern", "druck_1608_zuerich", "druck_1701")},
}
RUN = 5
folded = functools.lru_cache(maxsize=None)(fold)
# Two pages count as parallel from this many shared runs on. Below it the
# matches are chancery formulas ("schultheis, klein und gross rat der statt").
MIN_RUNS = 8
FIELDS = ["witness", "seite", "werk", "nummer", "seite_dort", "laeufe", "url"]


def runs(text: str) -> set[tuple[str, ...]]:
    """The five-word runs of a text that carry at least three longer words."""
    text = re.sub(r"[=¬-]\s*\n\s*", "", text)
    words = [folded(w) for w in re.findall(r"\w[\w\u0300-\u036f]*", text) if not w.isdigit()]
    words = [w for w in words if w]
    found = (tuple(words[i:i + RUN]) for i in range(len(words) - RUN + 1))
    return {g for g in found if sum(len(w) > 3 for w in g) >= 3}


def strip(markup: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", re.sub(r"</(span|div|p)>", "\n", markup)))


def fetch(url: str, cache: Path | None) -> str:
    name = cache / re.sub(r"\W+", "_", url) if cache else None
    if name and name.exists():
        return name.read_text(encoding="utf-8")
    with urllib.request.urlopen(url, timeout=120) as response:
        text = response.read().decode("utf-8")
    if name:
        cache.mkdir(parents=True, exist_ok=True)
        name.write_text(text, encoding="utf-8")
    return text


def ea_pages(cache: Path | None) -> list[dict]:
    """The printed pages of the two Abschiede, each with its text."""
    pages = json.loads(fetch(EA + "pages.json", cache))["pages"]
    out = []
    for number, first, last in (("487", 1187, 1189), ("503", 1228, 1266)):
        for page in pages:
            if page["n"] and page["n"].isdigit() and first <= int(page["n"]) <= last:
                out.append({"werk": "EA 4/1a", "nummer": number, "seite_dort": page["n"],
                            "url": f"{EA}d/{int(number):04d}.html",
                            "text": "\n".join(strip(block[1]) for block in page["b"])})
    return out


def synodus_pages(cache: Path | None) -> list[dict]:
    page = fetch(SSRQ + "d/25a.html", cache)
    source = re.search(r'<section class="edition">.*?</section>', page, re.S).group(0)
    source = re.sub(r'<span class="ln">\d+</span>', "", source)
    parts = re.split(r'<span class="pb"[^>]*>S\. (\d+)', source)
    return [{"werk": "SSRQ BE I/6.1", "nummer": "25a", "seite_dort": number,
             "url": SSRQ + "d/25a.html", "text": strip(text)}
            for number, text in zip(parts[1::2], parts[2::2])]


def compare(theirs: list[dict]) -> list[dict]:
    index: dict[tuple[str, ...], set[int]] = collections.defaultdict(set)
    for i, page in enumerate(theirs):
        for run in runs(page["text"]):
            index[run].add(i)
    rows = []
    for witness, folder in WITNESSES.items():
        for path in (folder / "transcriptions").glob("page_*.md"):
            match = re.fullmatch(r"page_(\d+)\.md", path.name)
            if not match:
                continue
            hits: collections.Counter[int] = collections.Counter()
            for run in runs(path.read_text(encoding="utf-8")):
                hits.update(index.get(run, ()))
            for i, count in hits.items():
                if count >= MIN_RUNS:
                    rows.append({"witness": witness, "seite": int(match[1]), "laeufe": count,
                                 **{k: theirs[i][k] for k in ("werk", "nummer", "seite_dort", "url")}})
    order = list(WITNESSES)
    rows.sort(key=lambda r: (order.index(r["witness"]), r["seite"], r["werk"], r["nummer"], int(r["seite_dort"])))
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--cache", type=Path, help="keep the fetched pages here")
    args = parser.parse_args()
    rows = compare(ea_pages(args.cache) + synodus_pages(args.cache))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, FIELDS, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(f"{len(rows)} parallel page(s) written to {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
