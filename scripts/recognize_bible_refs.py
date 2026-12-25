#!/usr/bin/env python3
"""Recognise biblical citations in the recognised texts.

The Disputation argues from Scripture throughout, so where a passage is cited
is a first-order question for the edition - and the citations are currently
mis-filed. The person recogniser reads book names as people: "Mathei" 33 times,
"Johannis" 34, "Esa" 17. Those are references, not participants.

Matching runs through the orthographic normalisation, which already folds the
long s, v/u and i/j that make "Epheſ" and "Ephes", or "Johannis" and "Iohannis",
look unrelated. Edit distance on top absorbs a misread letter, which is common
here: the corpus contains "chorin" for Corinth, "pſalmo" for Psalm, "pite" for
Petri.

A citation is book plus chapter. Verses are not attempted: the sixteenth-century
text rarely gives them, and inventing precision the source does not have would
be worse than leaving it out.

Output is an editable table, like the person register and the segment table,
because deciding that "hier" means Jeremias is a judgement a reader should be
able to overturn.

Decisions a reader has made live in data/normalization/decisions.tsv (#46).
The table wins over the fuzzy threshold: a row `bible  Matthi  Matthäus`
forces the match, and an empty `to` is the decision that a token is no book
at all. A run never overwrites a decision: the `confirmed` column is carried
across re-runs, and the still-open cases are written to
data/normalization/open.tsv, sorted by frequency.
"""

from __future__ import annotations

import argparse
import collections
import csv
import difflib
import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from normalize_orthography import normalize  # noqa: E402
from normalization_decisions import (  # noqa: E402
    DECISIONS_FILE,
    OPEN_FILE,
    DecisionTable,
    write_open,
)

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "data" / "register"

# Canonical book, its modern short form, and the spellings the period uses.
# Latin and German forms both occur, often abbreviated and often inflected -
# "zun Galatern", "Johannis", "Exodi".
BOOKS: list[tuple[str, str, list[str]]] = [
    ("Genesis", "Gen", ["genesis", "gen", "1 mose", "erst buch mose", "moses i"]),
    ("Exodus", "Ex", ["exodi", "exodus", "exod", "2 mose", "ander buch mose"]),
    ("Leviticus", "Lev", ["levitici", "leviticus", "3 mose"]),
    ("Numeri", "Num", ["numeri", "num", "4 mose"]),
    ("Deuteronomium", "Dtn", ["deuteronomii", "deutero", "deut", "5 mose"]),
    ("Josua", "Jos", ["josue", "josua", "jos"]),
    ("Richter", "Ri", ["judicum", "iudicum"]),
    ("1 Samuel", "1 Sam", ["samuel", "samuelis", "regum", "1 reg", "kunig i"]),
    ("2 Samuel", "2 Sam", []),
    ("1 Könige", "1 Kön", []),
    ("2 Könige", "2 Kön", []),
    ("1 Chronik", "1 Chr", ["paralipomenon", "paralip"]),
    ("2 Chronik", "2 Chr", []),
    ("Hiob", "Ijob", ["hiob"]),
    ("Psalmen", "Ps", ["psalmo", "psalm", "psalmen", "psal", "ps"]),
    ("Sprüche", "Spr", ["prouerb", "prouerbiorum", "spruch"]),
    ("Prediger", "Koh", ["ecclesiastes"]),
    ("Weisheit", "Weish", ["sapientie"]),
    ("Jesus Sirach", "Sir", ["ecclesiasticus", "ecclesiastici"]),
    ("Jesaja", "Jes", ["esaie", "esaia", "esaias", "esa", "jesaia", "isaie"]),
    ("Jeremia", "Jer", ["jeremie", "jeremia", "hieremie", "hierem", "jere"]),
    ("Ezechiel", "Ez", ["ezechiel", "ezech", "hesekiel"]),
    ("Daniel", "Dan", ["danielis", "daniel", "dan"]),
    ("Hosea", "Hos", ["osee", "hosea"]),
    ("Joel", "Joel", ["joel", "johel"]),
    ("Amos", "Am", ["amos"]),
    ("Micha", "Mi", ["michee", "micha"]),
    ("Sacharja", "Sach", ["zacharie", "zachar", "sacharie"]),
    ("Maleachi", "Mal", ["malachie", "malach"]),
    ("Tobit", "Tob", ["thobie", "tobie"]),
    ("Baruch", "Bar", ["baruch"]),
    ("1 Makkabäer", "1 Makk", ["machabeorum", "machab"]),
    ("2 Makkabäer", "2 Makk", []),
    ("Matthäus", "Mt", ["mathei", "matthei", "matth", "mathe", "matthaeus", "matheus"]),
    ("Markus", "Mk", ["marci", "marcus", "marc"]),
    ("Lukas", "Lk", ["luce", "lucas", "luc"]),
    ("Johannes", "Joh", ["johannis", "johannes", "johan", "joh", "iohannis"]),
    ("Apostelgeschichte", "Apg", ["actorum", "acta", "actuum", "geschicht der apostel"]),
    ("Römer", "Röm", ["romanos", "romer", "rom", "zun romern"]),
    ("1 Korinther", "1 Kor", ["corinth", "corinthios", "corint", "chorin", "korinth"]),
    ("2 Korinther", "2 Kor", []),
    ("Galater", "Gal", ["galatas", "galatern", "galat", "gala"]),
    ("Epheser", "Eph", ["ephesios", "ephesern", "ephes", "ephe"]),
    ("Philipper", "Phil", ["philippenses", "philipper", "philip"]),
    ("Kolosser", "Kol", ["colossenses", "colossern", "coloss"]),
    ("1 Thessalonicher", "1 Thess", ["thessalonicenses", "thessal"]),
    ("2 Thessalonicher", "2 Thess", []),
    ("1 Timotheus", "1 Tim", ["timotheum", "timotheo", "timoth", "thimotheo", "chimotheum"]),
    ("2 Timotheus", "2 Tim", []),
    ("Titus", "Tit", ["titum", "tito", "titus"]),
    ("Hebräer", "Hebr", ["hebreos", "hebreern", "hebre", "ebreern"]),
    ("Jakobus", "Jak", ["jacobi", "jacobus", "jacob"]),
    ("1 Petrus", "1 Petr", ["petri", "pite", "petrus i", "1 petri"]),
    ("2 Petrus", "2 Petr", []),
    ("1 Johannes", "1 Joh", []),
    ("2 Johannes", "2 Joh", []),
    ("3 Johannes", "3 Joh", []),
    ("Offenbarung", "Offb", ["apocalipsis", "apocal", "offenbarung"]),
]

# A number before the name decides between the books that share it: "j. Corinth.",
# "secunda Petri", "3 Regum". The books of Kings are counted as in the Vulgate.
NUMBERED: dict[str, dict[int, str]] = {
    "1 Korinther": {2: "2 Korinther"},
    "1 Thessalonicher": {2: "2 Thessalonicher"},
    "1 Timotheus": {2: "2 Timotheus"},
    "1 Petrus": {2: "2 Petrus"},
    "1 Chronik": {2: "2 Chronik"},
    "1 Makkabäer": {2: "2 Makkabäer"},
    "1 Samuel": {2: "2 Samuel", 3: "1 Könige", 4: "2 Könige"},
    "Johannes": {1: "1 Johannes", 2: "2 Johannes", 3: "3 Johannes"},
}
# Chapters each book has. A higher number is a misreading, or the name is not
# a book here. Psalms and Esther aside, the Vulgate and Luther agree closely.
CHAPTERS = {
    "Gen": 50, "Ex": 40, "Lev": 27, "Num": 36, "Dtn": 34, "Jos": 24, "Ri": 21, "1 Sam": 31,
    "2 Sam": 24, "1 Kön": 22, "2 Kön": 25, "1 Chr": 29, "2 Chr": 36, "Ijob": 42, "Ps": 150,
    "Spr": 31, "Koh": 12, "Weish": 19, "Sir": 51, "Jes": 66, "Jer": 52, "Ez": 48, "Dan": 14,
    "Hos": 14, "Joel": 4, "Am": 9, "Mi": 7, "Sach": 14, "Mal": 4, "Tob": 14, "Bar": 6,
    "1 Makk": 16, "2 Makk": 15, "Mt": 28, "Mk": 16, "Lk": 24, "Joh": 21, "Apg": 28, "Röm": 16,
    "1 Kor": 16, "2 Kor": 13, "Gal": 6, "Eph": 6, "Phil": 4, "Kol": 4, "1 Thess": 5,
    "2 Thess": 3, "1 Tim": 6, "2 Tim": 4, "Tit": 3, "Hebr": 13, "Jak": 5, "1 Petr": 5,
    "2 Petr": 3, "1 Joh": 5, "2 Joh": 1, "3 Joh": 1, "Offb": 22,
}
# Everyday words that sit within a letter of a book name.
NOT_A_BOOK = {"dann", "dan", "den", "dem", "deni", "spruch", "spruchs", "sprüch", "capitel", "romisch"}

ROMAN = re.compile(r"^[ivxlcjIVXLCJ]{1,8}$")
SIMILARITY = 0.84
# A book name shorter than this matches too much noise to be trusted.
MIN_TOKEN = 3


def roman_to_int(value: str) -> int | None:
    numerals = {"i": 1, "v": 5, "x": 10, "l": 50, "c": 100}
    total = 0
    previous = 0
    for char in reversed(value.lower().replace("j", "i")):
        current = numerals.get(char)
        if current is None:
            return None
        total = total - current if current < previous else total + current
        previous = max(previous, current)
    return total or None


def norm(word: str) -> str:
    return normalize(word).normalized.lower()


def build_index() -> dict[str, tuple[str, str]]:
    index: dict[str, tuple[str, str]] = {}
    for canonical, short, variants in BOOKS:
        for variant in variants:
            index[norm(variant.replace(" ", ""))] = (canonical, short)
        index[norm(canonical)] = (canonical, short)
    return index


BOOK_INDEX = build_index()
BOOK_KEYS = list(BOOK_INDEX)
# Short forms ("Mt", "Joh") are not in the variant index but must resolve too:
# a decision may point at either the canonical name or the short form.
SHORT_FORMS = {
    norm(short): (canonical, short)
    for canonical, short, _ in BOOKS
}


def book_by_name(name: str) -> tuple[str, str]:
    """Canonical book by canonical name, short form, or period variant."""
    for key in (norm(name), norm(name.replace(" ", ""))):
        if key in BOOK_INDEX:
            return BOOK_INDEX[key]
        if key in SHORT_FORMS:
            return SHORT_FORMS[key]
    raise ValueError(f"Unbekanntes Buch in decisions.tsv: {name!r}")


def match_book(
    token: str,
    table: DecisionTable | None = None,
    witness: str | None = None,
) -> tuple[str, str, float] | None:
    """Match a book token; an entry in decisions.tsv wins over the fuzzy
    threshold, and an empty `to` is the decision that it is no book.
    A witness-scoped entry applies when the token is read in that witness."""
    key = norm(token)
    if len(key) < MIN_TOKEN:
        return None
    if table is not None:
        decision = table.lookup("bible", token, witness=witness)
        if decision is not None:
            if not decision.to:
                return None
            return (*book_by_name(decision.to), 1.0)
    if key in BOOK_INDEX:
        canonical, short = BOOK_INDEX[key]
        return canonical, short, 1.0
    best, score = None, 0.0
    for candidate in BOOK_KEYS:
        # Only compare where lengths are close; otherwise "joh" matches too much.
        if abs(len(candidate) - len(key)) > 3:
            continue
        ratio = difflib.SequenceMatcher(None, key, candidate).ratio()
        if ratio > score:
            best, score = candidate, ratio
    if best and score >= SIMILARITY:
        canonical, short = BOOK_INDEX[best]
        return canonical, short, round(score, 3)
    return None


ORDINAL = {"prima": 1, "primo": 1, "erst": 1, "secunda": 2, "ander": 2, "tertia": 3, "tertio": 3,
           "dritt": 3, "quarto": 4, "vierd": 4}

# The book and the chapter must be separated by a period or whitespace. Without
# that requirement the pattern splits a single word: "Matthei" became Matthe +
# i = Mt 1 forty-eight times, "pitel" (the tail of "capitel") became 1 Petr 50,
# and "ſeel" became Hosea 50. A trailing Roman numeral glued to a word is part
# of the word, not a chapter.
NUMBER = r"(?:[ivxlcj]{1,3}\s[ivxlcj]{1,5}o?(?=[\s.,/:;)]|$)|[ivxlcj]{1,8}|\d{1,3})"
CITATION = re.compile(
    r"(?ix)"
    r"(?:\b(prima|primo|secunda|tertia|tertio|quarto|erst\w*|ander\w*|dritt\w*|vierd\w*|j{1,2}|ij|iij|iiij|[1-4])"
    r"[\s./]+(?:epist\w*[\s./]+|epi?[\s.:/]+|b[uů]ch\w*[\s./]+|zu[nm]?\s+|der\s+|ad\s+)*)?"
    r"\b([^\W\d_]{3,16})"                      # book, abbreviated or inflected
    r"[\s.,:/]+"                               # a real boundary, not nothing
    r"(?:in\s+der\s+(erst\w*|ander\w*|j{1,2}|ij|[12])a?\.?\s+(?:epi?s?t?\w*[\s.:/]+)?)?"
    r"(?:(?:am|an|im|dem|das|den|ca?p?|cap[ip]t\w*|psalm\w*|vnd)[\s.:/]+){0,3}"
    r"(" + NUMBER + r")(?:o|ten|t|en)?\b\.?"   # chapter, Roman or Arabic
    r"\s*(?:ca(?:p\w*)?\b[.:]?)?"
)


def readable(text: str) -> str:
    """Undo what stands between a name and its number on the page: words divided
    at the line end, rings and strokes above numerals, stray points around them."""
    text = re.sub(r"\s*[¬=⸗]\s*(?:\n|$)\s*|\s*//\s*(?=\n)\n?", lambda m: "" if "/" not in m.group(0) else " ", text)
    text = "".join(c for c in unicodedata.normalize("NFD", text)
                   if not unicodedata.combining(c) or c == "\u0308")
    text = unicodedata.normalize("NFC", text)
    text = re.sub(r"[ºª°]", "", text)
    return re.sub(r"(?<=\s)\.\s?(?=[ivxlcj]+o?\b)", "", text, flags=re.I)


def find_citations(
    text: str,
    table: DecisionTable | None = None,
    witness: str | None = None,
) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    text = readable(text or "")
    at = 0
    while m := CITATION.search(text, at):
        ordinal, token, chapter_raw = m.group(1) or m.group(3), m.group(2), re.sub(r"\so?|o$", "", m.group(4))
        # Without a book the search goes on behind the next word, not behind
        # the number: the word before the real name must not swallow it.
        at = m.end(2)
        decided = table is not None and table.lookup("bible", token, witness=witness) is not None
        if token.lower() in NOT_A_BOOK and not decided:
            continue
        book = match_book(token, table, witness=witness)
        if not book:
            continue
        canonical, short, score = book
        if ordinal and canonical in NUMBERED:
            low = ordinal.lower()
            number = (int(low) if low.isdigit() else roman_to_int(low) if ROMAN.match(low)
                      else next((n for stem, n in ORDINAL.items() if low.startswith(stem)), 1))
            canonical, short = book_by_name(NUMBERED[canonical].get(number, canonical))
        chapter = (roman_to_int(chapter_raw) if ROMAN.match(chapter_raw)
                   else int(chapter_raw))
        if not chapter or chapter > CHAPTERS.get(short, 150):
            continue
        at = m.end()
        found.append({
            "book": canonical,
            "short": short,
            "chapter": chapter,
            "reference": f"{short} {chapter}",
            "surface": re.sub(r"\s+", " ", m.group(0)).strip(),
            "token": token,
            "confidence": score,
        })
    return found


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Recognise biblical citations")
    parser.add_argument("--witness", action="append",
                        help="Witness key; repeatable. Default: all with text.")
    parser.add_argument("--decisions", default=None,
                        help="Path to decisions.tsv (default: data/normalization/decisions.tsv)")
    parser.add_argument("--out-dir", default=None,
                        help="Directory for the table (default: data/register)")
    parser.add_argument("--open", default=None, dest="open_file",
                        help="Path for open.tsv (default: data/normalization/open.tsv)")
    args = parser.parse_args(argv)

    from compare_witnesses import available_witnesses, page_texts

    table = DecisionTable.load(Path(args.decisions) if args.decisions else DECISIONS_FILE)
    out_dir = Path(args.out_dir) if args.out_dir else OUT_DIR
    open_path = Path(args.open_file) if args.open_file else OPEN_FILE

    witnesses = args.witness or available_witnesses()
    per_ref: dict[str, dict[str, Any]] = {}
    # Tokens matched below the certainty line: the open cases for the working
    # list, grouped by normalised form, book and confidence.
    uncertain: dict[tuple[str, str, str], dict[str, Any]] = {}
    total = 0

    for key in witnesses:
        try:
            texts = page_texts(key)
        except Exception:
            continue
        for page in sorted(texts):
            for cite in find_citations(texts[page], table, witness=key):
                total += 1
                entry = per_ref.setdefault(cite["reference"], {
                    "reference": cite["reference"],
                    "book": cite["book"],
                    "chapter": cite["chapter"],
                    "count": 0,
                    "surfaces": collections.Counter(),
                    "places": [],
                    "min_confidence": 1.0,
                })
                entry["count"] += 1
                entry["surfaces"][cite["surface"]] += 1
                entry["min_confidence"] = min(entry["min_confidence"], cite["confidence"])
                if cite["confidence"] < 1.0:
                    slot = uncertain.setdefault(
                        (norm(cite["token"]), cite["book"], cite["short"]),
                        {"surfaces": collections.Counter(), "min": 1.0},
                    )
                    slot["surfaces"][cite["token"]] += 1
                    slot["min"] = min(slot["min"], cite["confidence"])
                if len(entry["places"]) < 60:
                    entry["places"].append({"doc": key, "page": page})

    out_dir.mkdir(parents=True, exist_ok=True)
    table_path = out_dir / "bible_refs.tsv"
    # A run must not overwrite decisions a reader has made (#46, rule 2): the
    # confirmed column of a previous table is carried across by reference.
    prior_confirmed: dict[str, str] = {}
    if table_path.exists():
        with table_path.open(encoding="utf-8", newline="") as fh:
            header: list[str] = []
            for i, row in enumerate(csv.reader(fh, delimiter="\t")):
                if i == 0:
                    header = row
                elif header and "confirmed" in header and \
                        len(row) > header.index("confirmed"):
                    value = row[header.index("confirmed")].strip()
                    if value:
                        prior_confirmed[row[0]] = value

    rows = sorted(per_ref.values(), key=lambda e: (-e["count"], e["reference"]))

    with table_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh, delimiter="\t", quoting=csv.QUOTE_MINIMAL)
        writer.writerow(["reference", "book", "chapter", "count",
                         "min_confidence", "surfaces", "pages", "confirmed"])
        for e in rows:
            pages = collections.defaultdict(list)
            for place in e["places"]:
                if place["page"] not in pages[place["doc"]]:
                    pages[place["doc"]].append(place["page"])
            page_str = "; ".join(
                f"{doc}:{','.join(str(p) for p in sorted(v)[:12])}" for doc, v in sorted(pages.items()))
            writer.writerow([
                e["reference"], e["book"], e["chapter"], e["count"],
                e["min_confidence"],
                " | ".join(f"{s} ({n})" for s, n in e["surfaces"].most_common(6)),
                page_str, prior_confirmed.get(e["reference"], ""),
            ])

    cases: list[tuple[str, str, int, str]] = []
    for (_nkey, book, short), slot in uncertain.items():
        surfaces = slot["surfaces"]
        cases.append((
            surfaces.most_common(1)[0][0],
            f"{book} {short}",
            sum(surfaces.values()),
            f"unsichere Lesung, min. Conf. {slot['min']:.2f}",
        ))
    written = write_open(cases, "bible", path=open_path, table=table)
    try:
        open_rel = open_path.relative_to(ROOT)
    except ValueError:
        open_rel = open_path

    try:
        table_rel = table_path.relative_to(ROOT)
    except ValueError:
        table_rel = table_path
    print(f"{total} citation(s) recognised, {len(rows)} distinct reference(s)")
    print(f"wrote {table_rel}")
    print(f"open cases: {written} -> {open_rel}")
    for e in rows[:14]:
        top = e["surfaces"].most_common(1)[0][0]
        print(f"  {e['count']:4}x  {e['reference']:10} {e['book'][:18]:20} "
              f"conf {e['min_confidence']:.2f}  z.B. {top[:28]!r}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
