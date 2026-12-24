#!/usr/bin/env python3
"""Word alignment of the six witnesses of the disputation.

compare_witnesses.py answers "how similar are two versions, page by page". For
the question whom the final redaction follows that is too coarse: it needs to
know, word by word, what stands at the same place in all four protocols. This
module provides that word alignment and the variation units built on it. It uses
the standard library only, because the daily job installs no packages.

Method
------
Words are folded to a coarse spelling key, so that "Schlußred", "schlusred" and
"Schluͦsßred" are one word. Five-word sequences that occur exactly once in both
texts are anchors; the longest chain of anchors in the same order is kept, and
the stretches between two anchors are aligned word by word. A transposed
passage therefore appears as missing at its place, never as aligned elsewhere.
"""

from __future__ import annotations

import bisect
import re
import sys
import unicodedata
from functools import lru_cache
from pathlib import Path
from typing import Iterable, NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent))

from align_witnesses import PAGE_RE, page_body, witness_dir  # noqa: E402

ANCHOR = 5
MAX_CELLS = 400_000


class Word(NamedTuple):
    text: str
    key: str
    page: int
    line: int
    start: int  # columns within the line; for a word broken over two lines
    end: int    # they cover its second half


FOLDS = (
    ("ck", "k"), ("tz", "z"), ("cz", "z"), ("th", "t"), ("dt", "t"), ("ph", "f"),
    ("w", "u"), ("v", "u"), ("j", "i"), ("y", "i"), ("c", "k"), ("ie", "i"),
    ("ei", "ai"), ("ou", "u"), ("uo", "u"), ("ue", "u"), ("d", "t"), ("b", "p"),
    ("oi", "ai"), ("o", "u"),
)


@lru_cache(maxsize=None)
def fold(word: str) -> str:
    """Coarse spelling key: early modern spelling variants fall together."""
    s = word.lower().replace("ß", "s").replace("ſ", "s").replace("ꝛ", "r")
    s = "".join(c for c in unicodedata.normalize("NFD", s) if not unicodedata.combining(c))
    s = re.sub(r"[^a-z0-9]", "", s)
    for old, new in FOLDS:
        s = s.replace(old, new)
    return re.sub(r"(.)\1+", r"\1", s)


@lru_cache(maxsize=None)
def ratio(a: str, b: str) -> int:
    """Similarity 0-100: twice the longest common subsequence over both lengths."""
    if a == b:
        return 100
    if not a or not b:
        return 0
    masks: dict[str, int] = {}
    for i, char in enumerate(a):
        masks[char] = masks.get(char, 0) | 1 << i
    full = (1 << len(a)) - 1
    row = full
    for char in b:
        hit = row & masks.get(char, 0)
        row = ((row + hit) | (row - hit)) & full
    common = len(a) - bin(row).count("1")
    return round(200 * common / (len(a) + len(b)))


def page_lines(key: str) -> dict[int, list[str]]:
    pages: dict[int, list[str]] = {}
    for path in witness_dir(key).glob("page_*.md"):
        match = PAGE_RE.match(path.name)
        body = page_body(path.read_text(encoding="utf-8")) if match else ""
        if body:
            pages[int(match.group(1))] = [
                line.strip() for line in body.replace("**", "").splitlines() if line.strip()
            ]
    return dict(sorted(pages.items()))


BREAK_RE = re.compile(r"\s*(//|=|-|¬)\s*$")
WORD_RE = re.compile(r"[^\s/.,:;()\[\]?!+=\"“”„|]+")


def words(pages: dict[int, list[str]]) -> list[Word]:
    """All words in reading order; words broken over a line are joined."""
    out: list[Word] = []

    for page, lines in pages.items():
        carry = ""
        for number, line in enumerate(lines):
            broken = bool(BREAK_RE.search(line))
            rest = BREAK_RE.sub("", line)
            found = [(m.group(), m.start(), m.end()) for m in WORD_RE.finditer(rest)]
            if carry and found:
                text, start, end = found[0]
                found[0] = (carry + text, start, end)
                carry = ""
            if broken and found and re.search(r"\w$", rest):
                carry, _, _ = found.pop()
            for text, start, end in found:
                if key := fold(text):
                    out.append(Word(text, key, page, number, start, end))
        if carry and (key := fold(carry)):
            out.append(Word(carry, key, page, len(lines) - 1, 0, 0))
    return out


def _same(a: str, b: str) -> float:
    if a == b:
        return 1.0
    short = min(len(a), len(b))
    if short < 3:
        return 0.0
    value = ratio(a, b)
    return value / 100 if value >= (72 if short >= 5 else 75) else 0.0


def _anchors(a: list[Word], b: list[Word], n: int) -> list[tuple[int, int]]:
    def unique(ws: list[Word]) -> dict[tuple[str, ...], int]:
        seen: dict[tuple[str, ...], int] = {}
        for i in range(len(ws) - n + 1):
            gram = tuple(w.key for w in ws[i : i + n])
            seen[gram] = -1 if gram in seen else i
        return {gram: i for gram, i in seen.items() if i >= 0}

    left, right = unique(a), unique(b)
    return sorted((i, right[gram]) for gram, i in left.items() if gram in right)


def _chain(points: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """Longest chain that increases in both texts."""
    tails: list[int] = []
    last: list[int] = []
    previous: list[int | None] = [None] * len(points)
    for q, (_, j) in enumerate(points):
        k = bisect.bisect_left(tails, j)
        if k == len(tails):
            tails.append(j)
            last.append(q)
        else:
            tails[k], last[k] = j, q
        previous[q] = last[k - 1] if k else None
    out: list[tuple[int, int]] = []
    q = last[-1] if last else None
    while q is not None:
        out.append(points[q])
        q = previous[q]
    return out[::-1]


def _fill(a: list[Word], b: list[Word], i0: int, i1: int, j0: int, j1: int,
          links: dict[int, int]) -> None:
    n, m = i1 - i0, j1 - j0
    if n <= 0 or m <= 0 or n * m > MAX_CELLS:
        return
    table = [[0.0] * (m + 1) for _ in range(n + 1)]
    diagonal: dict[tuple[int, int], float] = {}
    keys = [w.key for w in b[j0:j1]]
    for x in range(1, n + 1):
        key = a[i0 + x - 1].key
        row, above = table[x], table[x - 1]
        weight = min(1.0, 0.4 + 0.12 * len(key))
        for y in range(1, m + 1):
            score = _same(key, keys[y - 1])
            best = above[y] if above[y] >= row[y - 1] else row[y - 1]
            if score:
                value = above[y - 1] + score * weight
                diagonal[x, y] = value
                if value > best:
                    best = value
            row[y] = best
    x, y = n, m
    while x and y:
        if diagonal.get((x, y)) == table[x][y]:
            links[i0 + x - 1] = j0 + y - 1
            x -= 1
            y -= 1
        elif table[x][y] == table[x - 1][y]:
            x -= 1
        else:
            y -= 1


def align(a: list[Word], b: list[Word]) -> dict[int, int]:
    """Position in ``a`` -> position in ``b``, strictly increasing."""
    raw: dict[int, int] = {}
    for i, j in _chain(_anchors(a, b, ANCHOR)):
        for q in range(ANCHOR):
            raw[i + q] = j + q
    fixed: list[tuple[int, int]] = []
    for i, j in sorted(raw.items()):
        if not fixed or j > fixed[-1][1]:
            fixed.append((i, j))
    links = dict(fixed)
    pi, pj = -1, -1
    for i, j in [*fixed, (len(a), len(b))]:
        n, m = i - pi - 1, j - pj - 1
        if n > 0 and m > 0:
            if n * m <= MAX_CELLS:
                _fill(a, b, pi + 1, i, pj + 1, j, links)
            else:
                qi, qj = pi, pj
                inner = _chain(_anchors(a[pi + 1 : i], b[pj + 1 : j], 3))
                for x, y in [*((pi + 1 + x, pj + 1 + y) for x, y in inner), (i, j)]:
                    if x <= qi or y <= qj:
                        continue
                    _fill(a, b, qi + 1, x, qj + 1, y, links)
                    if x < i:
                        for q in range(3):
                            links[x + q] = y + q
                        qi, qj = x + 2, y + 2
        pi, pj = i, j
    return links


# ------------------------------------------------------------ variation units

SHORT = {
    "dz": "das", "d": "der", "d3": "das", "dʒ": "das", "ps": "psalm", "s": "sant",
    "vn": "vnd", "v": "vnd", "u": "vnd", "m": "dem", "chr": "christus",
    "chrs": "christus", "chus": "christus", "chri": "christi", "cri": "christi",
    "cristj": "christi", "chrm": "christum", "pau": "paulus", "h": "herr",
    "hr": "herr", "her": "herr", "hern": "herren",
}
ROMAN_RE = re.compile(r"^[ivxljmcd]+[aoͦͣ°¹tent]*$", re.I)
NOT_ROMAN = {"mi", "im", "ich", "vil", "dil", "mild"}
# Words of Bible references: the protocols abbreviate them freely, so a
# difference here says nothing about descent.
REFERENCE = {fold(x) for x in (
    "cap capittel capittell cappittel cappittell capitel capit ca c epistel epistell"
    " epist epistl ep ad zun zuͦ den zum an am etc zc ꝛc tc prima secunda ersten"
    " andern andren anderen dritten ten ter to o a item vlt vltimo psalmo psalm psalmen"
).split()}
BOOK_RE = re.compile(
    r"^(ion|iohan|io|mat|mathe|luk|mark|akt|rom|kor|gal|ephes|eph|filip|pilip|kolos|tesal"
    r"|hepr|hep|epre|pet|genes|exot|leuit|liuit|esai|isai|ierem|esech|taniel|tan|tit"
    r"|tim|iakop|iak|apok|pau|kris|chris|oekol|ekol|oikol|haler|perkt)")


@lru_cache(maxsize=None)
def _lemma(word: str) -> str:
    return fold(SHORT.get(word.lower().strip("."), word))


def content(ws: Iterable[str]) -> list[str]:
    """The words of a reading that can carry evidence."""
    out = []
    for w in ws:
        lemma = _lemma(w)
        if (not lemma or re.search(r"\d", w) or lemma in REFERENCE or fold(w) in REFERENCE
                or (ROMAN_RE.match(w) and w.lower() not in NOT_ROMAN)):
            continue
        out.append(lemma)
    return out


@lru_cache(maxsize=None)
def _similar(a: str, b: str) -> bool:
    if a == b:
        return True
    if min(len(a), len(b)) < 3:
        return a[:1] == b[:1] and ratio(a, b) >= 60
    return (ratio(a, b) >= 66 or a.startswith(b) or b.startswith(a)
            or bool(BOOK_RE.match(a) and BOOK_RE.match(b) and a[:2] == b[:2]))


def same_reading(a: list[str], b: list[str]) -> bool:
    """Same words, allowing for spelling and misreading, not for other words."""
    if a == b or "".join(a) == "".join(b):
        return True
    if len(a) == len(b):
        return all(_similar(x, y) for x, y in zip(a, b))
    one, two = "".join(a), "".join(b)
    return bool(one and two) and abs(len(one) - len(two)) <= 2 and ratio(one, two) >= 80


def other_words(a: list[str], b: list[str]) -> bool:
    """True when one reading has a longer word the other does not have at all.

    Separates "a different or an extra word" from spelling, word order and small
    function words; the strict count of the profile uses only these.
    """
    def alien(x: list[str], y: list[str]) -> bool:
        return any(len(w) >= 4 and not any(_similar(w, v) or ratio(w, v) >= 50 or w in v or v in w
                                           for v in y) for w in x)
    return "".join(a) != "".join(b) and (alien(a, b) or alien(b, a))


class Unit(NamedTuple):
    start: int  # last common word before, position in the reference
    end: int    # first common word after
    page: int
    readings: dict[str, list[str]]
    content: dict[str, list[str]]


def variation_units(ref: str, texts: dict[str, list[Word]], links: dict[str, dict[int, int]],
                    protocols: str, longest: int = 60) -> list[Unit]:
    """Stretches between two words found in every protocol where wording differs."""
    base = texts[ref]
    common = [i for i, w in enumerate(base)
              if len(w.key) > 1 and all(i in links[k] for k in protocols)]
    units = []
    for a, b in zip(common, common[1:]):
        spans = {k: (links[k][a] + 1, links[k][b]) for k in links
                 if a in links[k] and b in links[k]}
        if b == a + 1 and all(spans[k][0] == spans[k][1] for k in protocols):
            continue
        readings = {ref: [w.text for w in base[a + 1 : b]]}
        for k, (lo, hi) in spans.items():
            readings[k] = [w.text for w in texts[k][lo:hi]]
        if max(len(r) for r in readings.values()) > longest:
            continue
        units.append(Unit(a, b, base[a].page, readings,
                          {k: content(r) for k, r in readings.items()}))
    return units
