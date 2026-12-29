#!/usr/bin/env python3
"""Precompute comparison data between witnesses (issue #12).

One unit per page of the first witness, against whatever the second has at that
place, wherever its own pages break (running_comparison.py). Two granularities:

  sentences - groups of some twenty words, paired by likeness; between prints
              only, as input of the typology (semantic_divergence.py)
  fine      - word level, with the original wording for display; the operations
              are those of running_comparison.py: equal, form, replace, delete,
              insert, moved, gap

The number of a unit is the page number of the first witness, so a link to a
unit keeps pointing at the same place when the text is corrected.

Results are precomputed to JSON so the published site needs no server.

Rerunning
---------
The sources are not static. Manuscript transcriptions are corrected by hand in
Transkribus and arrive through the daily sync, and recognised print text may be
redone with a better model. So every output records a fingerprint of the exact
source text it was built from: the md5 of each witness's normalised page text.
A run whose fingerprints match the stored ones does nothing and writes nothing,
so an unchanged day produces no diff and therefore no commit; a run whose
sources moved regenerates the pair.

Usage:
  python3 scripts/compare_witnesses.py --a druck_1528 --b a_v_1447_schlussredaktion
  python3 scripts/compare_witnesses.py --all --check    # report staleness only
"""

from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import multiprocessing
import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import running_comparison as rc  # noqa: E402
from align_redaktionen import page_lines  # noqa: E402
from align_witnesses import page_body, witness_dir  # noqa: E402
from normalize_orthography import normalize  # noqa: E402
from sentence_align import align_sentences, sentences, summarise  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "data" / "comparison"
PAGE_RE = re.compile(r"page_(\d+)\.md$")
METHOD = {"alignment": "running text", "version": rc.VERSION}


def page_texts(key: str) -> dict[int, str]:
    """page number -> original (un-normalised) body text."""
    texts: dict[int, str] = {}
    for path in witness_dir(key).glob("page_*.md"):
        match = PAGE_RE.match(path.name)
        if not match:
            continue
        body = page_body(path.read_text(encoding="utf-8"))
        if body:
            texts[int(match.group(1))] = body
    return texts


_FINGERPRINTS: dict[str, str] = {}


def fingerprint(key: str) -> str:
    """Hash of the witness's normalised text, stable across reruns.

    Normalised rather than raw, so a correction that only changes orthography
    - which the comparison folds away anyway - does not force a regeneration.
    """
    if key in _FINGERPRINTS:
        return _FINGERPRINTS[key]
    texts = page_texts(key)          # read once; this used to re-read every page
    digest = hashlib.md5()
    for page in sorted(texts):
        digest.update(str(page).encode())
        digest.update(normalize(texts[page]).normalized.encode("utf-8"))
    _FINGERPRINTS[key] = digest.hexdigest()
    return _FINGERPRINTS[key]


OPS = {"same": "equal", "form": "form", "replaced": "replace", "only_a": "delete",
       "only_b": "insert", "moved": "moved", "gap": "gap"}


def fine_diff(a_key: str, b_key: str, stretches: list[rc.Stretch]) -> dict[str, Any]:
    """Word-level comparison of one page, equal stretches included.

    The viewer shows each witness in full with the differences marked in place;
    the differing fragments alone would lack the context that makes a variant
    legible. Spelling never counts as a difference, but the text shown is the
    one on the page.
    """
    a, b = rc.text(a_key), rc.text(b_key)
    segments = [{"op": OPS[s.kind], "a": " ".join(w.text for w in a[s.a0:s.a1]),
                 "b": " ".join(w.text for w in b[s.b0:s.b1])} for s in stretches]
    counts = rc.count(stretches)
    value = rc.similarity(counts)
    return {
        "similarity": None if value is None else round(value, 4),
        "words": {"a": sum(s.a1 - s.a0 for s in stretches), "b": sum(s.b1 - s.b0 for s in stretches)},
        "segments": segments,
        "ops": sum(s.kind in rc.DIFFERENT for s in stretches),
        "truncated": False,
    }


def passage(key: str, lines: dict[int, list[str]], spans: list[tuple[int, int]]) -> str:
    """The lines on which the words of the spans stand, as transcribed."""
    seen: dict[tuple[int, int], None] = {}
    for lo, hi in spans:
        for w in rc.text(key)[lo:hi]:
            seen[(w.page, w.line)] = None
    return "\n".join(lines[page][line] for page, line in sorted(seen))


def compare(a_key: str, b_key: str) -> dict[str, Any]:
    a, b = rc.text(a_key), rc.text(b_key)
    a_lines, b_lines = (rc.clean_lines(page_lines(k)) for k in (a_key, b_key))
    stretches = rc.compare(a_key, b_key)
    units = []
    for page, own in sorted(rc.by_page(a_key, stretches).items()):
        there = sorted({b[j].page for s in own for j in range(s.b0, s.b1)})
        if not there:
            continue
        unit = {"unit": page, "pages": {a_key: [page], b_key: there},
                "fine": fine_diff(a_key, b_key, own)}
        if a_key in rc.PRINTS and b_key in rc.PRINTS:
            sentence_pairs = align_sentences(
                sentences(passage(a_key, a_lines, [(s.a0, s.a1) for s in own])),
                sentences(passage(b_key, b_lines, [(s.b0, s.b1) for s in own])))
            unit["sentences"] = {**summarise(sentence_pairs), "pairs": sentence_pairs}
        units.append(unit)

    total = rc.similarity(rc.count(stretches))
    return {
        "a": a_key,
        "b": b_key,
        "source_fingerprints": {a_key: fingerprint(a_key), b_key: fingerprint(b_key)},
        "method": METHOD,
        "aligned_pages": len(units),
        "mean_similarity": 0.0 if total is None else round(total, 4),
        "units": units,
    }


def pair_dir(a_key: str, b_key: str) -> Path:
    return OUT_DIR / f"{a_key}__{b_key}"


def out_path(a_key: str, b_key: str) -> Path:
    """The pair's index file."""
    return pair_dir(a_key, b_key) / "index.json"


def write_pair(payload: dict[str, Any]) -> tuple[int, int]:
    """Write a light index plus one file per unit.

    The viewer must not download the whole comparison to show one page: the
    druck_1528/a_v_1447 pair is 2.7 MB while a single unit is about 3 KB. The
    index carries only what a list needs - page numbers and scores - and each
    unit's diff is fetched when it is opened.
    """
    a_key, b_key = payload["a"], payload["b"]
    directory = pair_dir(a_key, b_key)
    directory.mkdir(parents=True, exist_ok=True)

    # Drop any units left from a previous, longer run.
    for stale in directory.glob("unit_*.json"):
        stale.unlink()

    index_units = []
    unit_bytes = 0
    for unit in payload["units"]:
        number = unit["unit"]
        text = json.dumps(unit, ensure_ascii=False, separators=(",", ":")) + "\n"
        (directory / f"unit_{number}.json").write_text(text, encoding="utf-8")
        unit_bytes += len(text.encode("utf-8"))
        index_units.append({
            "unit": number,
            "pages": unit["pages"],
            "similarity": unit["fine"]["similarity"],
            "ops": unit["fine"]["ops"],
        })

    index = {k: v for k, v in payload.items() if k != "units"}
    index["units"] = index_units
    index_text = json.dumps(index, ensure_ascii=False, indent=1) + "\n"
    (directory / "index.json").write_text(index_text, encoding="utf-8")
    return len(index_text.encode("utf-8")), unit_bytes


def is_stale(a_key: str, b_key: str) -> bool:
    path = out_path(a_key, b_key)
    if not path.exists():
        return True
    try:
        index = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return True
    if index.get("method") != METHOD:
        return True
    stored = index.get("source_fingerprints", {})
    return stored.get(a_key) != fingerprint(a_key) or stored.get(b_key) != fingerprint(b_key)


def available_witnesses() -> list[str]:
    keys = []
    for root in (ROOT / "data" / "disputation", ROOT / "data" / "prints"):
        if not root.is_dir():
            continue
        for child in sorted(root.iterdir()):
            if (child / "transcriptions").is_dir() and any(
                (child / "transcriptions").glob("page_*.md")
            ):
                keys.append(child.name)
    return keys


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Precompute witness comparison data")
    parser.add_argument("--a")
    parser.add_argument("--b")
    parser.add_argument("--all", action="store_true",
                        help="Every pair of available witnesses (45 pairs, ~200 MB - "
                             "prefer --reference)")
    parser.add_argument("--reference", metavar="KEY",
                        help="Pair this witness with every other one")
    parser.add_argument("--pair", action="append", metavar="A:B", default=[],
                        help="An explicit extra pair, repeatable")
    parser.add_argument("--check", action="store_true",
                        help="Report which pairs are stale and exit non-zero if any are")
    parser.add_argument("--force", action="store_true", help="Rebuild even if fingerprints match")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    pairs: list[tuple[str, str]] = []
    if args.all:
        pairs = list(itertools.combinations(available_witnesses(), 2))
    elif args.reference:
        # Comparing every witness with every other is 45 pairs and roughly
        # 200 MB. Pairing against one base text answers the same questions for
        # a tenth of that, with explicit extras for the pairs that matter on
        # their own.
        others = [w for w in available_witnesses() if w != args.reference]
        pairs = [(args.reference, other) for other in others]
    elif args.a and args.b:
        pairs = [(args.a, args.b)]

    for extra in args.pair:
        if ":" not in extra:
            print(f"[ERROR] --pair expects A:B, got {extra!r}", file=sys.stderr)
            return 2
        left, right = extra.split(":", 1)
        if (left, right) not in pairs and (right, left) not in pairs:
            pairs.append((left, right))

    if not pairs:
        print("[ERROR] give --a and --b, --reference, or --all", file=sys.stderr)
        return 2

    stale = [pair for pair in pairs if args.force or is_stale(*pair)]

    if args.check:
        print(f"{len(pairs)} pair(s); {len(stale)} stale")
        for a_key, b_key in stale:
            print(f"  stale: {a_key} <-> {b_key}")
        return 1 if stale else 0

    if not stale:
        print(f"{len(pairs)} pair(s), all current. Nothing regenerated.")
        return 0

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with multiprocessing.get_context("fork").Pool() as pool:
        payloads = pool.starmap(compare, stale, chunksize=1)
    for (a_key, b_key), payload in zip(stale, payloads):
        index_bytes, unit_bytes = write_pair(payload)
        print(f"{a_key} <-> {b_key}: {payload['aligned_pages']} unit(s), "
              f"mean word similarity {payload['mean_similarity']:.1%}, "
              f"index {index_bytes / 1024:.0f} KB + units {unit_bytes / 1048576:.1f} MB")
    print(f"\nregenerated {len(stale)} of {len(pairs)} pair(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
