#!/usr/bin/env python3
"""The course of every pair of versions, and the features in which they differ.

Runs running_comparison.py over all pairs and writes

  data/comparison/verlauf/<a>__<b>.json  per page of A what stands where in B and
                                         how much of it is the same, replaced,
                                         missing, added, moved; then the places
                                         that are more than spelling
  data/comparison/similarity_matrix.json one similarity per pair
  data/comparison/divergence_heatmap.json per section of the print of March 1528
                                         how far each version departs from it

Every place says which of the other versions go with A and which with B. That
tells an addition of one scribe from a cut of the other, and it needs no model.

Judgements on single places, by hand or by a language model, are kept in
data/segments/fassungen_befunde.tsv and joined by their wording, so they survive
a rerun as long as the transcription of the place does not change.

Usage:
  python3 scripts/build_verlauf.py [--check] [--force]
"""

from __future__ import annotations

import argparse
import csv
import itertools
import json
import multiprocessing
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import running_comparison as rc  # noqa: E402
from align_redaktionen import fold, same_reading  # noqa: E402
from compare_witnesses import available_witnesses, fingerprint  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
COMPARISON = ROOT / "data" / "comparison"
OUT = COMPARISON / "verlauf"
MATRIX = COMPARISON / "similarity_matrix.json"
HEATMAP = COMPARISON / "divergence_heatmap.json"
JUDGEMENTS = ROOT / "data" / "segments" / "fassungen_befunde.tsv"
SEGMENTS = ROOT / "data" / "segments" / "druck_1528_segments.tsv"
VERSION = 1  # raise when the method or the output format changes
REFERENCE = "druck_1528"

MIN_PAGES = 20       # below this many pages a share is an accident
MIN_WORDS = 200      # the same for one section of the heatmap
LONG = 12            # words: from here on a place is a passage
SHOWN = 45           # words of a place that are written out
CONTEXT = 5          # words before a place

NEGATION = {fold(w) for w in (
    "nit nitt nüt nütt nüdt nichts nie niemand niemands niemant nyemand kein keine keinen keiner"
    " keins dhein dheine dheinen dheiner dheins on ohne weder noch").split()}
REFER_RE = re.compile(r"\b(s[uüůiyō]\w*ch|lis|lisz|besihe?)\b.*\b(hie\s?\w+|blatt?|am)\b", re.I)
NAMES = {fold(w) for w in (
    "meister doctor doctar her herr herren predicant pfarrer bichtvatter lesmeister berchtold"
    " berchtoldus haller zwingli zwinglius vlrich ulrich huldrych buchstab bůchstab iohannes"
    " johannes hans niclaus nicolaus theobald theobaldus huter huotter burgauer oecolampad"
    " oecolampadius bucer butzer capito alexius grad gilg egidius murer franciscus frantz kolb"
    " treger conrad cunrad edlibach jacob christen gallen bern zürich basel straßburg"
    " appenzell zofingen präsidenten presidenten").split()}


def tags(a_words: list[str], b_words: list[str]) -> list[str]:
    """Features of a place that can be read off its words."""
    out = []
    a_keys, b_keys = {rc.lemma(w) for w in a_words}, {rc.lemma(w) for w in b_words}
    if REFER_RE.search(" ".join(a_words)) or REFER_RE.search(" ".join(b_words)):
        out.append("verweis")
    if bool(a_keys & NEGATION) != bool(b_keys & NEGATION):
        out.append("verneinung")
    only = (a_keys ^ b_keys) - {""}
    if only and len(only & NAMES) * 2 >= len(only):
        out.append("name")
    if max(len(a_words), len(b_words)) >= LONG:
        out.append("passage")
    return out


def support(a_key: str, b_key: str, s: rc.Stretch, others: list[str]) -> tuple[list[int], list[int]]:
    """Which other versions have the reading of A, which that of B."""
    mine, theirs = rc.lemmas(rc.text(a_key)[s.a0:s.a1]), rc.lemmas(rc.text(b_key)[s.b0:s.b1])
    with_a, with_b = [], []
    for at, other in enumerate(others):
        found = rc.reading(a_key, s.a0, s.a1, other)
        if found is None:
            found = rc.reading(b_key, s.b0, s.b1, other)
        if found is None:
            continue
        there = rc.lemmas(found)
        for reading, side in ((mine, with_a), (theirs, with_b)):
            if (same_reading(reading, there) if reading and there else reading == there):
                side.append(at)
                break
    return with_a, with_b


def key_of(a_text: str, b_text: str) -> str:
    return "|".join(" ".join(filter(None, (fold(w) for w in t.split()))) for t in (a_text, b_text))


def read_judgements() -> dict[tuple[str, str], dict[str, str]]:
    if not JUDGEMENTS.exists():
        return {}
    with JUDGEMENTS.open(encoding="utf-8") as fh:
        return {(r["paar"], key_of(r["a"], r["b"])): r for r in csv.DictReader(fh, delimiter="\t", quoting=csv.QUOTE_NONE)}


def pair(job: tuple[str, str]) -> dict[str, Any]:
    a_key, b_key = job
    witnesses = available_witnesses()
    others = [w for w in witnesses if w not in job]
    a, b = rc.text(a_key), rc.text(b_key)
    stretches = rc.compare(a_key, b_key)
    judged = read_judgements()

    pages = []
    for page, own in sorted(rc.by_page(a_key, stretches).items()):
        there = [b[j].page for s in own for j in (s.b0, s.b1 - 1) if s.b1 > s.b0]
        c = rc.count(own)
        pages.append([page, min(there, default=0), max(there, default=0), *(c[k] for k in rc.KINDS)])

    places = []
    for s in stretches:
        if s.kind in ("same", "form"):
            continue
        a_words = [w.text for w in a[s.a0:s.a1]]
        b_words = [w.text for w in b[s.b0:s.b1]]
        if s.kind == "gap":
            if max(len(a_words), len(b_words)) < rc.GAP_MIN:
                continue
        elif not rc.telling(a_words, b_words, s.kind):
            continue
        with_a, with_b = support(a_key, b_key, s, others)
        place = {
            "k": s.kind, "p": a[min(s.a0, len(a) - 1) if a_words else max(s.a0 - 1, 0)].page,
            "q": b[min(s.b0, len(b) - 1) if b_words else max(s.b0 - 1, 0)].page,
            "v": " ".join(w.text for w in a[max(0, s.a0 - CONTEXT):s.a0]),
            "a": " ".join(a_words[:SHOWN]) + (" …" if len(a_words) > SHOWN else ""),
            "b": " ".join(b_words[:SHOWN]) + (" …" if len(b_words) > SHOWN else ""),
            "n": max(len(a_words), len(b_words)),
        }
        if found := tags(a_words, b_words):
            place["m"] = found
        if with_a:
            place["wa"] = with_a
        if with_b:
            place["wb"] = with_b
        if verdict := judged.get((f"{a_key}__{b_key}", key_of(place["a"], place["b"]))):
            place["u"] = verdict["urteil"]
            if verdict.get("notiz"):
                place["un"] = verdict["notiz"]
        places.append(place)

    # Where the pages of A stand in the print of March 1528, whose outline of
    # chapters every pair is shown by.
    chapter: dict[int, int] = {}
    if a_key != REFERENCE:
        ref = rc.text(REFERENCE)
        for i, j in sorted(rc.links(REFERENCE, a_key).items()):
            chapter.setdefault(a[j].page, ref[i].page)

    total = rc.count(stretches)
    value = rc.similarity(total)
    return {
        "a": a_key, "b": b_key, "others": others,
        "similarity": None if value is None else round(value, 4),
        "counts": {k: total[k] for k in rc.KINDS},
        "columns": ["a", "b_first", "b_last", *rc.KINDS],
        "pages": pages, "places": places, **({"chapter_page": chapter} if chapter else {}),
    }


def heatmap(results: dict[tuple[str, str], dict[str, Any]]) -> dict[str, Any]:
    """Departure from the print of March 1528, section by section of the overview."""
    with SEGMENTS.open(encoding="utf-8") as fh:
        sections = [{"segment": int(r["segment"]), "thesis": r["thesis"], "title": r["title"],
                     "first_page": int(r["first_page"]), "last_page": int(r["last_page"])}
                    for r in csv.DictReader(fh, delimiter="\t")]
    rows = {}
    for (a_key, b_key), result in results.items():
        if REFERENCE not in (a_key, b_key):
            continue
        cells: list[Counter] = [Counter() for _ in sections]
        for page, _, _, *counts in result["pages"]:
            for at, s in enumerate(sections):
                if s["first_page"] <= page <= s["last_page"]:
                    cells[at].update(dict(zip(rc.KINDS, counts)))
        out = []
        for c in cells:
            words = sum(c[k] for k in rc.KINDS if k != "gap")
            value = rc.similarity(c)
            sure = words >= MIN_WORDS and value is not None
            out.append({"words": words, "divergence": round(1 - value, 4) if sure else None,
                        "confident": sure})
        rows[b_key] = {"cells": out}
    return {"reference": REFERENCE, "min_words": MIN_WORDS, "sections": sections, "rows": rows}


def state(witnesses: list[str]) -> dict[str, Any]:
    import hashlib
    text = JUDGEMENTS.read_bytes() if JUDGEMENTS.exists() else b""
    return {"version": [VERSION, rc.VERSION], "witnesses": {w: fingerprint(w) for w in witnesses},
            "judgements": hashlib.md5(text + SEGMENTS.read_bytes()).hexdigest()}


def _links(job: tuple[str, str]) -> tuple[tuple[str, str], dict[int, int]]:
    return job, rc.align(rc.text(job[0]), rc.text(job[1]))


def ordered(witnesses: list[str]) -> list[tuple[str, str]]:
    """All pairs, the print of March 1528 always as the first member."""
    rank = {w: (w != REFERENCE, i) for i, w in enumerate(witnesses)}
    return [tuple(sorted(p, key=rank.get)) for p in itertools.combinations(witnesses, 2)]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="report staleness, exit 1 if stale")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    witnesses = available_witnesses()
    now = state(witnesses)
    try:
        stored = json.loads(MATRIX.read_text(encoding="utf-8")).get("state")
    except (OSError, ValueError):
        stored = None
    current = stored == now and OUT.is_dir()
    if args.check:
        print("verlauf: " + ("current" if current else "stale"))
        return 0 if current else 1
    if current and not args.force:
        print("verlauf current; nothing regenerated.")
        return 0

    jobs = ordered(witnesses)
    fork = multiprocessing.get_context("fork")
    for w in witnesses:  # read once, inherited by the workers
        rc.text(w)
    with fork.Pool() as pool:
        links = dict(pool.imap_unordered(_links, [tuple(sorted(j)) for j in jobs]))
    rc.preload(links)
    with fork.Pool() as pool:
        results = dict(zip(jobs, pool.map(pair, jobs, chunksize=1)))

    OUT.mkdir(parents=True, exist_ok=True)
    names = {f"{a}__{b}.json" for a, b in jobs}
    for old in OUT.glob("*.json"):
        if old.name not in names:
            old.unlink()
    matrix: dict[str, dict[str, Any]] = {}
    for (a_key, b_key), result in results.items():
        (OUT / f"{a_key}__{b_key}.json").write_text(
            json.dumps(result, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
        matrix.setdefault(a_key, {})[b_key] = {
            "similarity": result["similarity"], "aligned": len(result["pages"]),
            "confident": len(result["pages"]) >= MIN_PAGES}
        kinds = Counter(p["k"] for p in result["places"])
        print(f"  {a_key:28} {b_key:28} {result['similarity']:6.1%}  {len(result['places'])} places  "
              + ", ".join(f"{k} {n}" for k, n in kinds.most_common()))
    MATRIX.write_text(json.dumps({"witnesses": witnesses, "state": now,
                                  "min_units_for_confidence": MIN_PAGES, "matrix": matrix},
                                 ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    HEATMAP.write_text(json.dumps(heatmap(results), ensure_ascii=False, indent=1) + "\n",
                       encoding="utf-8")
    size = sum(f.stat().st_size for f in OUT.glob("*.json"))
    print(f"wrote {len(results)} pair(s), {size / 1048576:.1f} MB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
