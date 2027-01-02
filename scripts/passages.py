#!/usr/bin/env python3
"""Passages of a vote, and where each of them stands in the other witnesses.

The scribes wrote a vote without paragraphs. To show the same place in all
witnesses at once, the vote is divided in the final redaction into passages of
about TARGET words, and every word of the other witnesses is given to one of
them by way of the word alignment.

Cuts go where the final redaction has a stroke or another mark of punctuation,
and where the words on both sides of the cut are aligned in many witnesses, so
that the cut falls at the same place everywhere.

What a witness has in addition (a run of EXTRA words or more without a
counterpart) belongs to no passage. It would otherwise light up as if the final
redaction had it.
"""

from __future__ import annotations

from typing import Mapping, Sequence

from align_redaktionen import Word

TARGET, SHORTEST, LONGEST = 40, 18, 75
EXTRA = 12
MISSING, OTHER = 0.15, 0.35  # aligned share of a passage


def broken(word: Word) -> bool:
    """Whether the word began on the line before."""
    return len(word.text) > word.end - word.start


def divide(ws: Sequence[Word], lo: int, hi: int, lines: Mapping[int, Sequence[str]],
           links: Sequence[Mapping[int, int]]) -> list[int]:
    """First word of every passage of ws[lo:hi]; the best cuts taken together."""
    size = hi - lo
    if size < 2 * SHORTEST:
        return [lo]

    def cost(i: int) -> float:
        """What a cut before word i costs."""
        before, word = ws[i - 1], ws[i]
        if broken(word):
            return 2.0
        line = lines[word.page][word.line]
        same = (before.page, before.line) == (word.page, word.line)
        between = line[before.end : word.start] if same else lines[before.page][before.line][before.end :] + line[: word.start]
        mark = 0.0 if any(c in between for c in "/.;:") else 0.25 if "," in between else 0.6
        loose = sum(i not in m or i - 1 not in m for m in links) / max(1, len(links))
        return mark + 0.6 * loose

    best: dict[int, tuple[float, int]] = {lo: (0.0, lo)}
    for i in range(lo + SHORTEST, hi + 1):
        if i != hi and hi - i < SHORTEST:
            continue
        here = 0.0 if i == hi else cost(i)
        found = [(best[j][0] + here + ((i - j - TARGET) / TARGET) ** 2, j)
                 for j in range(max(lo, i - LONGEST), i - SHORTEST + 1) if j in best]
        if found:
            best[i] = min(found)
    cuts, i = [], hi
    while i != lo:
        i = best[i][1]
        cuts.append(i)
    return cuts[::-1]


def numbers(cuts: Sequence[int], hi: int) -> dict[int, int]:
    """Word -> passage, counted from 1."""
    return {i: n for n, (a, b) in enumerate(zip(cuts, [*cuts[1:], hi]), 1) for i in range(a, b)}


def assign(of: Mapping[int, int], link: Mapping[int, int], lo: int, hi: int) -> dict[int, int]:
    """Word of the witness -> passage, for its words lo to hi."""
    pairs = sorted((link[i], i) for i in of if i in link and lo <= link[i] < hi)
    if not pairs:
        return {}
    out = {j: of[i] for j, i in pairs}
    first, last = min(of), max(of)
    # Imagined neighbours just outside, so that the ends are treated alike.
    for (j0, p), (j1, q) in zip([(lo - 1, first - 1), *pairs], [*pairs, (hi, last + 1)]):
        extra, gap = j1 - j0 - 1, max(0, q - p - 1)
        if extra >= EXTRA and extra > 3 * gap:
            continue
        for t in range(1, extra + 1):
            out[j0 + t] = of[min(last, max(first, round(p + t * (q - p) / (extra + 1))))]
    return out


def states(of: Mapping[int, int], link: Mapping[int, int], there: Mapping[int, int]) -> dict[int, str]:
    """Passages a witness lacks ("fehlt") or words quite differently ("anders")."""
    size: dict[int, int] = {}
    aligned: dict[int, int] = {}
    for i, n in of.items():
        size[n] = size.get(n, 0) + 1
        aligned[n] = aligned.get(n, 0) + (i in link)
    found: dict[int, int] = {}
    for n in there.values():
        found[n] = found.get(n, 0) + 1
    out = {}
    for n, words in size.items():
        share = aligned[n] / words
        if not found.get(n) or (share < MISSING and found[n] < 0.5 * words):
            out[n] = "fehlt"
        elif share < OTHER:
            out[n] = "anders"
    return out
