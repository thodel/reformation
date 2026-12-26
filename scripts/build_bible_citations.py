#!/usr/bin/env python3
"""Biblical citations of the Disputation, read vote by vote and cross-checked.

``data/register/bible_citations.tsv`` is kept by hand: every place in the final
redaction (A V 1447) where a book of the Bible is named, with chapter and, where
the text quotes the passage, the verse. There were no verse numbers in 1528; a
verse here is always worked out from the quotation, never read off the page.

This script changes nothing in that table. It finds each entry in the
transcription, looks up the same place in the four protocols and the print of
1528, notes which of them give the same chapter number, and writes
``data/register/bible_citations.json`` for the page. A chapter misread or
miswritten in one witness shows up as a disagreement with the others. Where the
quotation belongs to another chapter than the one named, the others often name
the right one (``richtig``); two of them settle the case.

``orte`` says where each of the other witnesses has the citation: the page and
its wording there, an empty wording if the witness leaves it out, or, where the
texts run too far apart, only the first and last page of the vote.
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

from align_redaktionen import Word, align, page_lines, words  # noqa: E402
from build_redaktionen import WITNESSES  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
TABLE = ROOT / "data/register/bible_citations.tsv"
OUT = ROOT / "data/register/bible_citations.json"
VOTES = ROOT / "data/comparison/redaktionen/index.json"
COLUMNS = ("votum these sprecher seite buch kap_text kapitel vers_von vers_bis vers_art "
           "fundstelle zitat sicher bemerkung").split()

# Short form, name, part: A(ltes), N(eues Testament), S(pätschriften).
BOOKS = [tuple(x.split("|")) for x in """Gen|Genesis|A
Ex|Exodus|A
Lev|Levitikus|A
Num|Numeri|A
Dtn|Deuteronomium|A
Jos|Josua|A
Ri|Richter|A
Rut|Rut|A
1Sam|1. Samuel|A
2Sam|2. Samuel|A
1Kön|1. Könige|A
2Kön|2. Könige|A
1Chr|1. Chronik|A
2Chr|2. Chronik|A
Esra|Esra|A
Neh|Nehemia|A
Est|Ester|A
Ijob|Hiob|A
Ps|Psalmen|A
Spr|Sprüche|A
Koh|Prediger|A
Hld|Hoheslied|A
Jes|Jesaja|A
Jer|Jeremia|A
Klgl|Klagelieder|A
Ez|Ezechiel|A
Dan|Daniel|A
Hos|Hosea|A
Joel|Joel|A
Am|Amos|A
Obd|Obadja|A
Jona|Jona|A
Mi|Micha|A
Nah|Nahum|A
Hab|Habakuk|A
Zef|Zefanja|A
Hag|Haggai|A
Sach|Sacharja|A
Mal|Maleachi|A
Tob|Tobit|S
Jdt|Judit|S
Weish|Weisheit|S
Sir|Jesus Sirach|S
Bar|Baruch|S
1Makk|1. Makkabäer|S
2Makk|2. Makkabäer|S
Mt|Matthäus|N
Mk|Markus|N
Lk|Lukas|N
Joh|Johannes|N
Apg|Apostelgeschichte|N
Röm|Römer|N
1Kor|1. Korinther|N
2Kor|2. Korinther|N
Gal|Galater|N
Eph|Epheser|N
Phil|Philipper|N
Kol|Kolosser|N
1Thess|1. Thessalonicher|N
2Thess|2. Thessalonicher|N
1Tim|1. Timotheus|N
2Tim|2. Timotheus|N
Tit|Titus|N
Phlm|Philemon|N
Hebr|Hebräer|N
Jak|Jakobus|N
1Petr|1. Petrus|N
2Petr|2. Petrus|N
1Joh|1. Johannes|N
2Joh|2. Johannes|N
3Joh|3. Johannes|N
Jud|Judas|N
Offb|Offenbarung|N""".splitlines()]
SHORT = {b[0] for b in BOOKS}

ROMAN = re.compile(r"^(c{0,3})(xc|xl|l?x{0,4})(ix|iv|v?i{0,4})$")
VALUE = {"i": 1, "v": 5, "x": 10, "l": 50, "c": 100}
ORDINALS = {"erst": 1, "prim": 1, "ander": 2, "secund": 2, "dritt": 3, "terti": 3, "vierd": 4, "viert": 4,
            "quart": 4, "funfft": 5, "funft": 5, "quint": 5, "sechst": 6, "sext": 6, "sibent": 7,
            "sibend": 7, "acht": 8, "nund": 9, "nunt": 9, "zehend": 10, "zechend": 10}


def roman(text: str) -> int | None:
    text = text.lower().replace("j", "i").replace("y", "i").replace("u", "v")
    if not text or not ROMAN.match(text):
        return None
    total = 0
    for a, b in zip(text, text[1:] + " "):
        total += -VALUE[a] if VALUE.get(b, 0) > VALUE[a] else VALUE[a]
    return total


def numbers(text: str) -> set[int]:
    """Every number a passage may contain, written in figures, Roman or as an ordinal."""
    import unicodedata
    plain = "".join(c for c in unicodedata.normalize("NFD", text.lower()) if not unicodedata.combining(c))
    tokens = re.findall(r"\d+|[a-z]+", plain.replace("ſ", "s"))
    found = {int(t) for t in tokens if t.isdigit()}
    letters = [t for t in tokens if not t.isdigit()]
    for i, token in enumerate(letters):
        joined = token + letters[i + 1] if i + 1 < len(letters) else ""
        for candidate in (token, re.sub(r"(ten|ter|o|a|e)$", "", token), joined):
            value = roman(candidate)
            if value:
                found.add(value)
        for stem, value in ORDINALS.items():
            if token.startswith(stem):
                found.add(value)
    return found


def misread_x(text: str) -> set[int]:
    """Numbers the passage would contain if a ``v`` were an ``x``.

    The transcription of the print reads the x of its numerals as v: "Jheremie
    am vj. cap." on page 320 is "xj" in the book.
    """
    return numbers(re.sub(r"\bv(?=[xvij]*\b)", "x", text, flags=re.I))


def read_table(path: Path = TABLE) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t", quoting=csv.QUOTE_NONE))


def squeeze(text: str) -> str:
    return re.sub(r"\s+", "", text)


class Finder:
    """Finds the wording of an entry on its page, one after the other."""

    def __init__(self, pages: dict[int, list[str]], ws: list[Word]):
        self.pages = pages
        self.by_place: dict[tuple[int, int], list[tuple[int, int, int]]] = {}
        for i, w in enumerate(ws):
            self.by_place.setdefault((w.page, w.line), []).append((w.start, w.end, i))
        self.last = (0, 0)

    def find(self, page: int, wording: str) -> tuple[int, int] | None:
        """First and last word of the wording; it may run over to the next page."""
        chars: list[tuple[str, int, int, int]] = []
        for p in (page, page + 1):
            for n, line in enumerate(self.pages.get(p, [])):
                chars += [(c, p, n, i) for i, c in enumerate(line) if not c.isspace()]
        text = "".join(c[0] for c in chars)
        wanted = squeeze(wording)
        offset = self.last[1] if self.last[0] == page else 0
        at = text.find(wanted, offset)
        if at < 0:
            at = text.find(wanted)
        if at < 0 or not wanted:
            return None
        self.last = (page, at + 1)
        span = chars[at : at + len(wanted)]
        hit = [i for _, p, n, x in span for s, e, i in self.by_place.get((p, n), []) if s <= x < e]
        return (min(hit), max(hit)) if hit else None


def same_place(first: int, last: int, links: dict[int, int], reach: int = 12) -> tuple[int, int] | None:
    """The stretch of the other witness between the nearest aligned neighbours."""
    before = next((links[i] for i in range(first - 1, first - 1 - reach, -1) if i in links), None)
    after = next((links[i] for i in range(last + 1, last + 1 + reach) if i in links), None)
    if before is None or after is None or not before < after <= before + 40:
        return None
    return before, after


def wording(first: int, last: int, links: dict[int, int]) -> tuple[int, int] | None:
    """The citation itself in the other witness, first and last word.

    ``last < first`` if its neighbours follow each other there without it.
    """
    inside = [links[i] for i in range(first, last + 1) if i in links]
    span = same_place(first, last, links)
    if span is None:
        return (inside[0], inside[-1]) if inside else None
    a, b = span[0] + 1, span[1] - 1
    if inside and b - a > last - first + 4:
        a, b = max(a, inside[0] - 2), min(b, inside[-1] + 2)
    return a, b


def raw(pages: dict[int, list[str]], a: Word, b: Word) -> str:
    """Transcription between two words, both included."""
    if (a.page, a.line) == (b.page, b.line):
        return pages[a.page][a.line][a.start : b.end]
    out = [pages[a.page][a.line][a.start :]]
    for p in range(a.page, b.page + 1):
        for n, line in enumerate(pages.get(p, [])):
            if (a.page, a.line) < (p, n) < (b.page, b.line):
                out.append(line)
    return " ".join(out + [pages[b.page][b.line][: b.end]])


def build() -> dict[str, Any]:
    pages = {k: page_lines(key) for k, key in WITNESSES.items()}
    texts = {k: words(p) for k, p in pages.items()}
    links = {k: align(texts["S"], texts[k]) for k in texts if k != "S"}
    finder = Finder(pages["S"], texts["S"])
    votes = {v["n"]: v["seiten"] for v in json.loads(VOTES.read_text(encoding="utf-8"))["voten"]}
    entries, lost = [], []
    for row in read_table():
        entry: dict[str, Any] = {
            "v": int(row["votum"]), "t": row["these"], "wer": row["sprecher"], "s": int(row["seite"]),
            "b": row["buch"], "wort": row["fundstelle"],
        }
        for short, column in (("k", "kapitel"), ("von", "vers_von"), ("bis", "vers_bis"), ("kt", "kap_text")):
            if row[column]:
                entry[short] = int(row[column])
        if entry.get("kt") == entry.get("k"):
            entry.pop("kt", None)
        elif "k" in entry and "kt" not in entry:
            entry["erschlossen"] = 1
        for short, column in (("art", "vers_art"), ("zitat", "zitat"), ("bem", "bemerkung")):
            if row[column]:
                entry[short] = row[column]
        if row["sicher"] != "ja":
            entry["unsicher"] = 1
        place = finder.find(entry["s"], row["fundstelle"])
        if place is None:
            lost.append(f"S. {row['seite']}: {row['fundstelle']}")
        elif row["kap_text"]:
            chapter = int(row["kap_text"])
            # A number the quotation contradicts: do the others have the right one?
            meant = int(row["kapitel"]) if row["kapitel"] and row["buch"] != "Ps" else chapter
            agree, right, misread, differ = [], [], [], {}
            for k in links:
                span = same_place(*place, links[k])
                if span is None:
                    continue
                there = raw(pages[k], texts[k][span[0]], texts[k][span[1]])
                given = numbers(there)
                if meant != chapter and meant in given:
                    right.append(k)
                elif chapter in given:
                    agree.append(k)
                elif k == "D" and chapter in misread_x(there):
                    misread.append(k)
                elif given - {1, 2, 3}:
                    differ[k] = sorted(given - {1, 2, 3})[:3]
            if agree:
                entry["gleich"] = "".join(agree)
            if right:
                entry["richtig"] = "".join(right)
                if len(right) > 1:
                    entry.pop("unsicher", None)
            if misread:
                entry["verlesen"] = "".join(misread)
            if differ:
                entry["anders"] = differ
        where: dict[str, list[Any]] = {}
        for k in links:
            found = wording(*place, links[k]) if place else None
            vote = votes.get(entry["v"], {}).get(k)
            if found:
                a, b = found
                text = re.sub(r"\s+", " ", raw(pages[k], texts[k][a], texts[k][b])) if a <= b else ""
                where[k] = [texts[k][min(a, len(texts[k]) - 1)].page, text]
            elif vote:
                where[k] = [vote[0], None, vote[-1]]
        entry["orte"] = where
        entries.append(entry)
    used = {e["b"] for e in entries}
    return {"quelle": WITNESSES["S"], "buecher": [b for b in BOOKS if b[0] in used],
            "nicht_gefunden": lost, "stellen": entries}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="only say whether the output is up to date")
    args = parser.parse_args(argv)
    data = build()
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace('},{"v"', '},\n{"v"') + "\n"
    if args.check:
        fresh = OUT.exists() and OUT.read_text(encoding="utf-8") == text
        print("bible citations:", "fresh" if fresh else "stale")
        return 0 if fresh else 1
    OUT.write_text(text, encoding="utf-8")
    entries = data["stellen"]
    print(f"{len(entries)} citations, {sum('k' in e for e in entries)} with chapter, "
          f"{sum('von' in e for e in entries)} with verse, {len(data['nicht_gefunden'])} not found in the text")
    print(f"print of 1528, x read as v: {sum('verlesen' in e for e in entries)}")
    print(f"chapter confirmed by another witness: {sum('gleich' in e for e in entries)}, "
          f"corrected with their support: {sum('richtig' in e for e in entries)}, "
          f"only contradicted: {sum('anders' in e and not {'gleich', 'richtig'} & set(e) for e in entries)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
