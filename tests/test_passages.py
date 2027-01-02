"""Passages of a vote and their counterparts (scripts/passages.py)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from align_redaktionen import align, page_lines, words  # noqa: E402
from passages import LONGEST, SHORTEST, assign, divide, numbers, states  # noqa: E402

DATA = ROOT / "data/comparison/redaktionen"
DIFFERENT = {w.key: w.text for w in words(page_lines("a_v_1447_schlussredaktion")) if len(w.key) > 4}
VOTES = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(DATA.glob("votum_*.json"))]


def sample(n: int, start: int = 0) -> list[str]:
    """n words of the final redaction, all different however they are spelled."""
    return list(DIFFERENT.values())[start : start + n]


def split(text: list[str], lines: dict[int, list[str]] | None = None):
    pages = lines or {1: [" ".join(text[i : i + 8]) for i in range(0, len(text), 8)]}
    return pages, words(pages)


def test_short_vote_is_one_passage():
    pages, ws = split(sample(30))
    assert divide(ws, 0, len(ws), pages, []) == [0]


def test_cut_goes_to_the_stroke():
    text = sample(80)
    text[36] += " /"
    pages, ws = split(text)
    assert divide(ws, 0, len(ws), pages, []) == [0, 37]


def test_omission_and_addition():
    """A passage the witness lacks is named; what it adds belongs to none."""
    text, extra = sample(120), sample(30, 200)
    pages, base = split(text)
    of = numbers([0, 40, 80], 120)
    _, other = split(text[:40] + text[80:] + extra)
    there = assign(of, align(base, other), 0, len(other))
    assert states(of, align(base, other), there) == {2: "fehlt"}
    assert {there[j] for j in range(40)} == {1} and {there[j] for j in range(40, 80)} == {3}
    assert not any(j in there for j in range(85, 110))


def test_other_wording_is_kept_at_its_place():
    """A few words written differently stay in the passage around them."""
    text = sample(40)
    _, base = split(text)
    _, other = split(text[:20] + ["xxyy", "zzyy"] + text[22:])
    there = assign(numbers([0], 40), align(base, other), 0, len(other))
    assert len(there) == len(other) and set(there.values()) == {1}


def test_every_vote_is_divided_completely():
    for vote in VOTES:
        count = len(vote["abschnitte"])
        seen: list[int] = []
        sizes: dict[int, int] = {}
        for page in vote["text"]["S"]:
            for text, _, number in page["text"]:
                if text.strip():
                    seen.append(number)
                    sizes[number] = sizes.get(number, 0) + 1
        # The final redaction has every passage, in order and without a gap.
        assert seen == sorted(seen) and set(seen) == set(range(1, count + 1)), vote["n"]
        for k, pages in vote["text"].items():
            found = {r[2] for p in pages for r in p["text"]} - {0}
            gone = {n for n, p in enumerate(vote["abschnitte"], 1) if k in p.get("fehlt", "")}
            assert found <= set(range(1, count + 1)), (vote["n"], k)
            # Either it lights up or the page says that it is missing.
            assert found | gone == set(range(1, count + 1)), (vote["n"], k)


def test_lengths():
    for vote in VOTES:
        count, total = len(vote["abschnitte"]), vote["woerter"]["S"]
        assert count == 1 or SHORTEST <= total / count <= LONGEST, vote["n"]
