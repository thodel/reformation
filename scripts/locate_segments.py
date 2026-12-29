#!/usr/bin/env python3
"""Die Abschnitte der Übersicht in den fünf Handschriften verorten.

Die Abschnitte sind auf dem Druck vom 23. März 1528 definiert. Die
Konkordanz (`build_concordance.py`) leitet ihre Handschriftenseiten aus der
seitenweisen Ausrichtung ab: Seiten ohne Partner fallen heraus, Abschnitte
enden dadurch zu früh oder fehlen ganz. Hier wird stattdessen für jeden
Abschnitt der Anfang im Text gesucht:

1. Die Votentabelle (`data/comparison/redaktionen/index.json`) sagt, auf
   welchen Seiten das Votum am Abschnittsanfang in jeder Handschrift steht.
2. In diesem Fenster wird die Stelle gesucht, deren Wortlaut den ersten
   Wörtern des Abschnitts am ähnlichsten ist (Buchstabentripel nach grober
   Vereinheitlichung der Schreibung).

Ein Abschnitt endet, wo der nächste beginnt; so entstehen keine Lücken. Das
Ergebnis steht in `data/segments/handschriften_stellen.tsv`. Die Tabelle darf
von Hand berichtigt werden: Zeilen mit `herkunft = hand` bleiben bei einem
neuen Lauf stehen. Vorspann und Theseliste stehen nicht in jeder Handschrift;
auch das ist dort von Hand vermerkt (`first_page` leer, Grund in `beleg`).
Steht ein Teil des Abschnitts an anderer Stelle des Bandes, nennt `weitere` sie.

Auf demselben Weg werden die Sitzungstage gesucht: Der Druck setzt vor jede
Sitzung das Datum (`druck_1528_days.tsv`), gesucht wird der Wortlaut danach.
Sie stehen in `data/segments/handschriften_sitzungen.tsv`, mit derselben Regel
für Zeilen von Hand.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SEGMENTS = ROOT / "data" / "segments"
TABLE = SEGMENTS / "druck_1528_segments.tsv"
OUT = SEGMENTS / "handschriften_stellen.tsv"
DAYS = SEGMENTS / "druck_1528_days.tsv"
SESSIONS = SEGMENTS / "handschriften_sitzungen.tsv"
SESSION_FIELDS = ["datum", "witness", "page", "naehe", "herkunft", "beleg"]
INDEX = ROOT / "data" / "comparison" / "redaktionen" / "index.json"
FIELDS = ["segment", "witness", "first_page", "last_page", "weitere", "naehe", "herkunft", "beleg"]
WORDS = 70
STEP = 6
SLACK = 2
EDGE = 10


def norm(text: str) -> str:
    t = text.lower().replace("ſ", "s").replace("ꝛ", "r")
    t = re.sub(r"[\u0300-\u036f]", "", t)
    for a, b in (("ä", "a"), ("ö", "o"), ("ü", "u"), ("ß", "s"), ("v", "u"), ("w", "u"),
                 ("j", "i"), ("y", "i"), ("th", "t"), ("dt", "t"), ("ck", "k"), ("c", "k"), ("ph", "f")):
        t = t.replace(a, b)
    return re.sub(r"(.)\1+", r"\1", t)


def tokens(folder: str) -> list[tuple[int, str]]:
    out = []
    files = (ROOT / "data" / "disputation" / folder / "transcriptions").glob("page_*.md")
    numbered = sorted((int(m[1]), f) for f in files if (m := re.fullmatch(r"page_(\d+)\.md", f.name)))
    for page, f in numbered:
        text = re.sub(r"^#\s*Seite.*$|</?div[^>]*>|\*\*", " ", f.read_text(encoding="utf-8"), flags=re.M)
        text = re.sub(r"[-=¬]\s*\n|//\s*\n", "", text)
        out += [(page, w) for w in re.findall(r"[a-z]+", norm(text)) if len(w) > 1]
    return out


def session_probe(page: int, line: int) -> list[str]:
    """Die ersten Wörter nach der Datumszeile einer Sitzung im Druck."""
    folder = ROOT / "data" / "disputation" / "druck_1528" / "transcriptions"
    words: list[str] = []
    while len(words) < WORDS and (f := folder / f"page_{page}.md").exists():
        lines = f.read_text(encoding="utf-8").splitlines()
        text = re.sub(r"[-=¬]\s*\n|//\s*\n", "", "\n".join(lines[line:] if not words else lines[2:]))
        words += [w for w in re.findall(r"[a-z]+", norm(text)) if len(w) > 1]
        page += 1
    return words[:WORDS]


def grams(words: list[str]) -> Counter:
    s = " " + " ".join(words) + " "
    return Counter(s[i:i + 3] for i in range(len(s) - 2))


def cosine(a: Counter, b: Counter) -> float:
    dot = sum(n * b[g] for g, n in a.items() if g in b)
    return dot / math.sqrt(sum(n * n for n in a.values()) * sum(n * n for n in b.values()) or 1)


def window(votes: list[dict], sigle: str, page: int, last: int) -> tuple[int, int]:
    """Seiten der Handschrift, auf denen die Druckseite nach den Voten liegt."""
    hits = [v for v in votes if "D" in v["seiten"] and sigle in v["seiten"]
            and v["seiten"]["D"][0] <= page <= v["seiten"]["D"][1]]
    if not hits:
        before = [v for v in votes if "D" in v["seiten"] and sigle in v["seiten"] and v["seiten"]["D"][1] < page]
        hits = before[-1:]
        if not hits:
            return 1, SLACK + 1
    return (min(v["seiten"][sigle][0] for v in hits) - SLACK,
            min(max(v["seiten"][sigle][1] for v in hits) + SLACK, last))


def locate(probe: list[str], text: list[tuple[int, str]], lo: int, hi: int) -> tuple[int, float]:
    span = [i for i, (p, _) in enumerate(text) if lo <= p <= hi]
    if not span:
        return 0, 0.0
    goal, best = grams(probe), (0.0, 0)
    for step, near in ((STEP, None), (1, STEP)):
        starts = range(span[0], span[-1] + 1, step) if near is None else \
            range(max(span[0], best[1] - near), min(span[-1], best[1] + near) + 1)
        for i in starts:
            score = cosine(goal, grams([w for _, w in text[i:i + len(probe)]]))
            if score > best[0]:
                best = (score, i)
    page, i = text[best[1]][0], best[1]
    # Beginnt die Fundstelle in den letzten Wörtern einer Seite, meint sie die
    # nächste: Dort setzt der Abschnitt ein, davor stehen nur Randwörter.
    for p, _ in text[i:i + EDGE]:
        if p > page:
            return p, best[0]
    return page, best[0]


def read(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def by_hand(path: Path, key: str) -> dict[tuple[str, str], dict]:
    if not path.exists():
        return {}
    return {(r[key], r["witness"]): r for r in read(path) if r["herkunft"] == "hand"}


def write(path: Path, fields: list[str], rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fields, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main() -> int:
    argparse.ArgumentParser(description=__doc__.split("\n")[0]).parse_args()
    index = json.loads(INDEX.read_text(encoding="utf-8"))
    votes, names = index["voten"], index["zeugen"]
    segments = read(TABLE)
    days = [d for d in read(DAYS) if d["first_page"]]
    hand, rows = by_hand(OUT, "segment"), []
    hand_days, sessions = by_hand(SESSIONS, "datum"), []
    base = tokens(names["D"])
    probes = {}
    for s in segments:
        start = next(i for i, (p, _) in enumerate(base) if p >= int(s["first_page"]))
        # Der Kolumnentitel steht nicht im Fliesstext der Handschriften.
        probes[s["segment"]] = [w for _, w in base[start + 3:start + 3 + WORDS]]
    for sigle in "SHCOR":
        text = tokens(names[sigle])
        last_page = max(v["seiten"][sigle][1] for v in votes if sigle in v["seiten"])
        found = []
        for s in segments:
            key = (s["segment"], names[sigle])
            if key in hand:
                found.append((key, hand[key], None))
                continue
            lo, hi = window(votes, sigle, int(s["first_page"]), last_page)
            page, score = locate(probes[s["segment"]], text, lo, hi)
            found.append((key, None, (page, score)))
        for n, (key, fixed, auto) in enumerate(found):
            if fixed:
                rows.append(fixed)
                continue
            page, score = auto
            following = next((int(f["first_page"]) if f else a[0]
                              for _, f, a in found[n + 1:] if (a or f["first_page"])), last_page)
            rows.append({"segment": key[0], "witness": key[1], "first_page": page,
                         "last_page": max(page, following), "weitere": "", "naehe": f"{score:.2f}",
                         "herkunft": "auto", "beleg": ""})
        for d in days:
            key = (d["date"], names[sigle])
            if key in hand_days:
                sessions.append(hand_days[key])
                continue
            page = int(d["marker_page"])
            lo, hi = window(votes, sigle, page, last_page)
            found_page, score = locate(session_probe(page, int(d["marker_line"])), text, lo, hi)
            sessions.append({"datum": key[0], "witness": key[1], "page": found_page,
                             "naehe": f"{score:.2f}", "herkunft": "auto", "beleg": ""})
    order = {names[s]: i for i, s in enumerate("SHCOR")}
    rows.sort(key=lambda r: (int(r["segment"]), order[r["witness"]]))
    sessions.sort(key=lambda r: (r["datum"], order[r["witness"]]))
    write(OUT, FIELDS, rows)
    write(SESSIONS, SESSION_FIELDS, sessions)
    weak = [r for r in rows + sessions if r["herkunft"] == "auto" and float(r["naehe"]) < 0.6]
    print(f"{len(rows)} Abschnittsstellen, {len(sessions)} Sitzungen, davon {len(weak)} mit schwacher Nähe")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
