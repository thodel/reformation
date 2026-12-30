#!/usr/bin/env python3
"""How two versions run together through the whole work, and where they part.

The page view used to pair one page of a version with one page of the other and
to compare the two. Print and manuscripts break their pages at different places
- 494 pages of print stand against some 750 of a manuscript -, so every pair
compared text that partly belonged to the neighbouring page: print and final
redaction, one set from the other, came out at 45 %. This module aligns the
running text word by word instead (align_redaktionen.py) and says for every
word of either side which of these holds:

  same     the same word; spelling variants count as the same
  form     the same place and a similar word: ending, abbreviation, misreading
  replaced another word at the same place
  only_a   words that B does not have
  only_b   words that A does not have
  moved    words that B has at another place
  gap      words that a machine reading lost or got wrong (see below)

Similarity is the share of the words of both sides that are same or form. Words
in a gap are left out of it.

Faults of the machine reading
-----------------------------
All later prints go back to the print of March 1528. What a manuscript and a
later print share therefore stood in it, and where its reading has something
else or nothing, the reading is at fault - it loses lines at the foot of pages.
The two copies of 1608 are one edition and vouch for each other in the same way.
Such places are reported as gaps. Misreadings of the manuscripts cannot be told
from variants like this and stay among the differences.

What is left out before comparing: running heads and catchwords, marginal notes
recognised as such, and whatever stands before the first or after the last
common passage (title pages, the texts bound or printed with the disputation).

Standard library only, because the daily job installs no packages.
"""

from __future__ import annotations

import re
import sys
import unicodedata
from collections import Counter
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent))

from align_redaktionen import (  # noqa: E402
    SHORT, Word, align, content, fold, other_words, page_lines, same_reading, words,
)

VERSION = 6
TWINS = ("druck_1608_bern", "druck_1608_zuerich")
PRINTS = ("druck_1528", "druck_1528_04", "druck_1608_bern", "druck_1608_zuerich", "druck_1701")
KINDS = ("same", "form", "replaced", "only_a", "only_b", "moved", "gap")
DIFFERENT = ("replaced", "only_a", "only_b", "moved")

# Last page of the disputation where the volume goes on with other texts: the
# Synodus of 1532 and the Second Helvetic Confession.
LAST_PAGE = {"druck_1608_zuerich": 569, "druck_1701": 505}

# Pages that are not part of the text. Leaf XXVIIv of the print of March 1528 is
# not in the digital copy: page 70 shows leaf XXVIIIv, the text of page 72, a
# second time. The first page of two manuscripts is the label of the archive.
SKIP = {"druck_1528": {70}, "a_v_1446_ruemlang": {1}, "a_v_1447_schlussredaktion": {1}}

# Faults of the digital copies, told by the printed page numbers: after page 49
# of the print of 1701 (image 67) comes page 52, and in the Zürich copy of 1608
# images 12 and 13 stand in the wrong order.
LOST_AFTER = {"druck_1701": {67}}
SWAPPED = {"druck_1608_zuerich": {12: 13, 13: 12}}

MOVED_MIN = 8      # shorter stretches recur by chance
MOVED_SHARE = 0.5  # of the four-word sequences of a stretch
GAP_MIN = 6        # words; below that a gap in the reading cannot be told
GAP_SHARE = 0.4    # of the three-word sequences found in the controlling print
EDGE_LINKS = 40    # so many common words ...
EDGE_SPAN = 90     # ... within so many words of both sides make a common passage

HEAD_RE = re.compile(
    r"^\W*(?:\d+\s+)?(?:(?:\w\s+)?(?:die|der)\s+(?:erste?|ander|dritt?e?|vierd?e?|f\w+nn?ff?te?|s\w+[sß]te?"
    r"|si\w+[dt]t?e?|acht\w*|n\w+nd?te?|zehe?nd?e?)"
    r"|(?:(?:die|der)\s+)?(?:\w+\s+)?s(?:ch)?l\w{2,5}\s?re\w{0,2}d?\w*\W*(?:[ivxlcdm]+\W*)?(?:\d+)?)\W*$", re.I)
# A sheet signature at the foot of a print, alone or before the catchword.
SIGNATURE_RE = re.compile(r"^\W*(?:[A-Z][A-Za-z]{0,4}\s*(?:i{0,3}[ij]|v)?\W+)?(\w*)\W*$")
NUMBER_RE = re.compile(r"^\W*(?:[ivxlcdmj]+|\d+)\W*$", re.I)


def is_head(line: str) -> bool:
    plain = "".join(c for c in unicodedata.normalize("NFD", line.replace("ſ", "s"))
                    if not unicodedata.combining(c))
    return bool(HEAD_RE.match(plain) or NUMBER_RE.match(plain))


def clean_lines(pages: dict[int, list[str]]) -> dict[int, list[str]]:
    """Page lines without running heads, catchwords and marked marginal notes."""
    out: dict[int, list[str]] = {}
    numbers = list(pages)
    for at, page in enumerate(numbers):
        lines = []
        for line in pages[page]:
            if re.match(r"^#+\s*Marginal", line):
                break
            lines.append(re.sub(r"\[unleserlich\]|\[\.\.\.\]|</?\w[^>]*>", " ", line))
        edge = {0, 1, 2, len(lines) - 2, len(lines) - 1}
        lines = [line for i, line in enumerate(lines) if i not in edge or not is_head(line)]
        if lines and at + 1 < len(numbers) and (foot := SIGNATURE_RE.match(lines[-1])):
            below = [line for line in pages[numbers[at + 1]][:5] if not is_head(line)]
            after = [fold(w) for w in " ".join(below[:2]).split()][:6]
            caught = fold(foot[1])
            if len(foot[1]) < 2 or (len(caught) > 1 and any(w.startswith(caught) for w in after)):
                lines = lines[:-1]
        if lines:
            out[page] = lines
    return out


@lru_cache(maxsize=None)
def text(key: str) -> list[Word]:
    last = LAST_PAGE.get(key, 10 ** 6)
    pages = page_lines(key)
    swap = SWAPPED.get(key, {})
    order = [q for q in (swap.get(p, p) for p in pages) if q in pages]
    return words(clean_lines({p: pages[p] for p in order
                              if p <= last and p not in SKIP.get(key, ())}))


@lru_cache(maxsize=None)
def grams(key: str, n: int) -> frozenset[tuple[str, ...]]:
    ws = text(key)
    return frozenset(tuple(w.key for w in ws[i:i + n]) for i in range(len(ws) - n + 1))


@lru_cache(maxsize=None)
def lemma(word: str) -> str:
    """Spelling key with the common abbreviations written out: dz is das."""
    return fold(SHORT.get(word.lower().strip("."), word))


def lemmas(part: list[Word]) -> list[str]:
    return [lemma(w.text) for w in part]


def share(part: list[Word], other: frozenset[tuple[str, ...]], n: int) -> float:
    if len(part) < n:
        return 0.0
    seen = [tuple(w.key for w in part[i:i + n]) for i in range(len(part) - n + 1)]
    return sum(g in other for g in seen) / len(seen)


class Stretch(NamedTuple):
    """A run of words with one relation; [a0, a1) in A stands at [b0, b1) in B."""
    kind: str
    a0: int
    a1: int
    b0: int
    b1: int


def common_range(to: dict[int, int]) -> tuple[int, int, int, int]:
    """First and last common passage: (a0, a1, b0, b1), ends exclusive."""
    at = sorted(to)

    def edge(seq: list[int]) -> int:
        for q in range(len(seq) - EDGE_LINKS + 1):
            i, k = seq[q], seq[q + EDGE_LINKS - 1]
            if abs(k - i) <= EDGE_SPAN and abs(to[k] - to[i]) <= EDGE_SPAN:
                return i
        return seq[0]

    first, last = edge(at), edge(at[::-1])
    return first, last + 1, to[first], to[last] + 1


_READY: dict[tuple[str, str], dict[int, int]] = {}


def preload(ready: dict[tuple[str, str], dict[int, int]]) -> None:
    """Alignments made elsewhere, keyed by the sorted pair."""
    _READY.update(ready)
    links.cache_clear()


@lru_cache(maxsize=None)
def links(a_key: str, b_key: str) -> dict[int, int]:
    """Word positions of A -> positions in B; one alignment serves both ways."""
    if a_key > b_key:
        return {j: i for i, j in links(b_key, a_key).items()}
    return _READY.get((a_key, b_key)) or align(text(a_key), text(b_key))


def reading(a_key: str, i0: int, i1: int, other: str) -> list[Word] | None:
    """What ``other`` has where A has [i0, i1); None if the place is not found."""
    to = links(a_key, other)
    lo, hi = to.get(i0 - 1), to.get(i1)
    if lo is None or hi is None or hi - lo - 1 > 3 * (i1 - i0) + 60:
        return None
    return text(other)[lo + 1:hi]


def controls(key: str, other: str) -> list[str]:
    """Versions that prove a machine reading of ``key`` wrong against ``other``.

    The print of March 1528 is the source of all later ones, so what a later one
    shares with a manuscript stood in it, and what a manuscript shares with a
    later print did, too. The two copies of 1608 are one edition and vouch for
    each other. No other version has such a witness.
    """
    if key == "druck_1528":
        return [p for p in PRINTS[1:]] if other not in PRINTS else ["a_v_1447_schlussredaktion"]
    if key in TWINS and other not in TWINS:
        return [t for t in TWINS if t != key]
    return []


def is_gap(part: list[Word], missing_in: str, present_in: str) -> bool:
    return len(part) >= GAP_MIN and any(
        share(part, grams(k, 3), 3) >= GAP_SHARE for k in controls(missing_in, present_in))


def is_lost(part: list[Word], missing_in: str, at: int) -> bool:
    """Would the words stand on pages that the digital copy leaves out?"""
    ws = text(missing_in)
    near = {w.page for w in ws[max(at - 60, 0):at + 60]}
    return len(part) >= GAP_MIN and any({p, p + 1} <= near for p in LOST_AFTER.get(missing_in, ()))


def is_misread(key: str, i0: int, i1: int, other: str, j0: int, j1: int) -> bool:
    """Does a controlling version have the words of ``other``, not those of ``key``?"""
    mine, theirs = lemmas(text(key)[i0:i1]), lemmas(text(other)[j0:j1])
    for control in controls(key, other):
        found = reading(other, j0, j1, control)
        if found is None:
            continue
        there = lemmas(found)
        if same_reading(theirs, there) and not same_reading(mine, there):
            return True
    return False


def compare(a_key: str, b_key: str) -> list[Stretch]:
    """All stretches from the first to the last common passage, in order."""
    a, b = text(a_key), text(b_key)
    to = links(a_key, b_key)
    a0, a1, b0, b1 = common_range(to)
    pairs = [(i, j) for i, j in sorted(to.items()) if a0 <= i < a1]
    out: list[Stretch] = []

    def add(kind: str, i0: int, i1: int, j0: int, j1: int) -> None:
        if i0 == i1 and j0 == j1:
            return
        # Only words that stand one to one are joined: a position in such a
        # stretch can then be carried over from one side to the other.
        if out and out[-1].kind == kind and kind == "same":
            out[-1] = Stretch(kind, out[-1].a0, i1, out[-1].b0, j1)
        else:
            out.append(Stretch(kind, i0, i1, j0, j1))

    def one_sided(kind: str, i0: int, i1: int, j0: int, j1: int) -> None:
        part, there, missing, present = (
            (a[i0:i1], b_key, b_key, a_key) if kind == "only_a" else (b[j0:j1], a_key, a_key, b_key))
        lost = is_lost(part, missing, j0 if kind == "only_a" else i0)
        if lost or is_gap(part, missing, present) or is_misread(a_key, i0, i1, b_key, j0, j1) \
                or is_misread(b_key, j0, j1, a_key, i0, i1):
            kind = "gap"
        elif len(part) >= MOVED_MIN and share(part, grams(there, 4), 4) >= MOVED_SHARE:
            kind = "moved"
        add(kind, i0, i1, j0, j1)

    def between(i0: int, i1: int, j0: int, j1: int) -> None:
        n, m = i1 - i0, j1 - j0
        if not n and not m:
            return
        if not n:
            one_sided("only_b", i0, i1, j0, j1)
        elif not m:
            one_sided("only_a", i0, i1, j0, j1)
        elif max(n, m) <= 6 and same_reading(lemmas(a[i0:i1]), lemmas(b[j0:j1])):
            add("form", i0, i1, j0, j1)
        elif n > 2 * m + 2 or m > 2 * n + 2:
            # A long stretch against a word or two is an omission with a
            # leftover, not a replacement.
            one_sided("only_a", i0, i1, j0, j0)
            one_sided("only_b", i1, i1, j0, j1)
        else:
            wrong = (is_misread(a_key, i0, i1, b_key, j0, j1)
                     or is_misread(b_key, j0, j1, a_key, i0, i1))
            add("gap" if wrong else "replaced", i0, i1, j0, j1)

    pi, pj = a0 - 1, b0 - 1
    for i, j in pairs:
        between(pi + 1, i, pj + 1, j)
        add("same" if a[i].key == b[j].key else "form", i, i + 1, j, j + 1)
        pi, pj = i, j
    return out


def weight(s: Stretch) -> int:
    """Words of both sides together."""
    return s.a1 - s.a0 + s.b1 - s.b0


def similarity(counts: Counter) -> float | None:
    """Share of the words of both sides that stand in the other one, too."""
    shared = counts["same"] + counts["form"]
    total = shared + sum(counts[k] for k in DIFFERENT)
    return shared / total if total else None


def telling(a_words: list[str], b_words: list[str], kind: str) -> bool:
    """Is a difference more than spelling, a Bible reference or a small word?"""
    if kind == "replaced":
        return other_words(content(a_words), content(b_words))
    return sum(len(w) >= 4 for w in content(a_words or b_words)) >= 2


def by_page(a_key: str, stretches: list[Stretch]) -> dict[int, list[Stretch]]:
    """The stretches under the page of A they stand on, cut at its page breaks."""
    a = text(a_key)
    pages: dict[int, list[Stretch]] = {}
    for s in stretches:
        if s.a0 == s.a1:  # only in B: belongs to the page of the word before
            pages.setdefault(a[max(s.a0 - 1, 0)].page, []).append(s)
            continue
        lo = s.a0
        while lo < s.a1:
            hi = lo + 1
            while hi < s.a1 and a[hi].page == a[lo].page:
                hi += 1
            if s.kind == "same":
                b0, b1 = s.b0 + lo - s.a0, s.b0 + hi - s.a0
            else:  # the words of B go with the first part
                b0, b1 = (s.b0, s.b1) if lo == s.a0 else (s.b1, s.b1)
            pages.setdefault(a[lo].page, []).append(Stretch(s.kind, lo, hi, b0, b1))
            lo = hi
    return pages


def count(stretches: list[Stretch]) -> Counter:
    out: Counter = Counter()
    for s in stretches:
        out[s.kind] += weight(s)
    return out
