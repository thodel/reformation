#!/usr/bin/env python3
"""Aktensammlung Steck/Tobler und Berner Chronik Anshelms (beide 1521-1532) fuer den Bereich «Akten».

  python3 scripts/build_akten.py --split ~/Repos/qsg_print/out/split \\
      --site ~/Repos/swiss-materials-reread/docs --scans ~/Repos/qsg_print/config/scan_links.json

Die Stuecke hat qsg_print aus den Seiten des Drucks gebildet (Text: Claude Sonnet 5.6, nicht korrigiert). Hier entstehen daraus
  data/akten/index.json     je Stueck: Nummer, Datum (ISO), Datum im Druck, Titel, zur Disputation?
  data/akten/<jahr>.json    je Nummer: Absaetze, Ueberlieferung, Anmerkungen, Seiten
  data/akten/personen.json  Schluessel aus data/register/persons.tsv -> Nummern, ueber dieselbe HLS-Nummer im gedruckten
                            Personenregister der Aktensammlung; nur gesicherte Verknuepfungen

Die Kapitel der Chronik (Text: Claude Opus 5.6, nicht korrigiert) tragen nur das Jahr. Gleich gebaut sind
  data/akten/anshelm.json           je Kapitel: «anshelm-<Band>-<Nummer>» und die Felder von index.json
  data/akten/anshelm-<jahr>.json    wie <jahr>.json
  data/akten/anshelm-personen.json  Schluessel -> Kapitel: Eintrag in Anshelms Register (ANSHELM_PERSONS, von Hand zugeordnet),
                                    davon die Kapitel, die den Namen auf der genannten Seite haben
  data/akten/anshelm-zitate.json    Nummer bei Steck/Tobler -> Kapitel, das dort zitiert ist (data/register/akten_anshelm.tsv)
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import unicodedata
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "akten"
VOLUME = "STECK_TOBLER"
MARKS = re.compile(r"⟦m:|⟦\d+⟧|[⟦⟧¶]|\^\{[^}]*\}\)?")
ANSHELM = ("ANSHELM_4", "ANSHELM_5", "ANSHELM_6")
YEARS = ("1521", "1532")
CITED = ROOT / "data" / "register" / "akten_anshelm.tsv"
# HLS-Nummer -> (Haupteintrag, Untereintrag) im Register von Bd. 6 und der Name, wie ihn die Chronik schreibt
ANSHELM_PERSONS = {
    "010447": (("Zwingli, Ulrich", ""), r"zwing"),
    "010457": (("Haller, Bertold", ""), r"haller|ber(?:ch)?told"),
    "021494": (("Butzer, Martin", ""), r"but?[cz]+er"),
    "010561": (("Capito, Wolfgang", ""), r"capito"),
    "010708": (("Kolb, Christian", "Franz"), r"kolb"),
    "010752": (("Megander, Kaspar (Grossmann)", ""), r"megander|gro(?:ss|ß)man"),
    "026627": (("Schmid, Andreas", "Conrad"), r"schmid|kussnach"),
    "015167": (("Blarer, Ambrosius", ""), r"bla[ru]+er"),
    "012383": (("v. Watt, Joachim (Vadian)", ""), r"\bwatt?\b|vadian"),
    "043587": (("Buchstab, Hans", ""), r"buchstab"),
    "010779": (("Oecolompad, Johann", ""), r"[ck]olampad|hus+ch[iy]n"),
    "014735": (("Edlibach. Gerold", "Jacob"), r"edlibach"),
    "010574": (("Cyro, Peter", ""), r"[cg][iy]ro"),
}
# das Glaubensgespraech selbst, seine Ausschreibung und seine Akten; «disputieren» im allgemeinen Sinn trifft mit
DISPUTATION = re.compile(r"\bdisp[uv]t|\bgespr[aäeå]ch|\bschlu(?:ss|ß|s)red", re.IGNORECASE)


def join_lines(lines: list[str]) -> str:
    """Zeilen des Drucks zu einem Absatz; die Trennung am Zeilenende faellt weg."""
    out = ""
    for line in lines:
        line = " ".join(MARKS.sub("", line).split())
        if not line:
            continue
        if re.search(r"[^\W\d_]-$", out) and line[0].islower() and not re.match(r"(?:und|oder|ouch)\b", line):
            out = out[:-1] + line
        else:
            out = f"{out} {line}" if out else line
    return out


def margin_in_brackets(line: str) -> str:
    """Randangaben der Chronik: Tagesdaten in eckige Klammern, Seiten der aelteren Ausgabe («(99)») fallen weg."""
    notes = [" ".join(x.split()).rstrip(".") for x in re.findall(r"⟦m:([^⟧]*)⟧", line)]
    line = re.sub(r"\s*⟦m:[^⟧]*⟧", "", line).rstrip()
    dates = " ".join(f"[{x}.]" for x in notes if x and not re.fullmatch(r"\(?[IVX]* ?\d+\)?", x))
    if not dates:
        return line
    if line.endswith("-"):  # vor das getrennte Wort, das auf der naechsten Zeile weitergeht
        head, _, word = line.rpartition(" ")
        return f"{head} {dates} {word}".strip()
    return f"{line} {dates}"


def paragraphs(blocks: list[dict]) -> list[str]:
    """Ein Block ohne `par` setzt nach einem Seitenwechsel den Absatz davor fort."""
    groups: list[tuple[int, list[str]]] = []
    for b in blocks:
        if groups and not b.get("par") and groups[-1][0] != b["pdf"] and b.get("type") != "heading":
            groups[-1] = (b["pdf"], groups[-1][1] + b["lines"])
        else:
            groups.append((b["pdf"], list(b["lines"])))
    return [t for _, ls in groups if (t := join_lines(ls))]


def year_of(rec: dict) -> str:
    return rec.get("group") or (rec.get("date_iso") or "")[:4]


def numbers_of(entry: list) -> set[str]:
    """Die Nummern, die ein Eintrag des gemeinsamen Registers in der Aktensammlung nennt (samt Untereintraegen)."""
    out = set()
    for member in entry[0]:
        for refs in [member[4], *(sub[1] for sub in member[5])]:
            out |= {m[1] for _, url in refs if (m := re.search(rf"/{VOLUME}/d/([\w.-]+)\.html", url or ""))}
    return out


def linked_persons(register: list[dict], details: dict[str, list], persons: list[dict]) -> dict[str, dict]:
    """Nummern je Person dieser Edition; verbunden wird nur ueber dieselbe, auf beiden Seiten gesicherte HLS-Nummer."""
    by_hls = defaultdict(set)
    for x in register:
        link = x.get("link") or {}
        if x["type"] == "person" and link.get("conf") == "sicher" and not link.get("rel") and link.get("hls"):
            by_hls[link["hls"]] |= numbers_of(details[x["id"]])
    out = {}
    for p in persons:
        if p["hls_id"] and p["confirmed"] == "ja" and by_hls.get(p["hls_id"]):
            nos = sorted(by_hls[p["hls_id"]], key=lambda n: (int(re.match(r"\d+", n)[0]), n))
            out[p["key"]] = {"n": p["hls_title"] or p["label"], "nr": nos}
    return out


def chapter_id(rec: dict) -> str:
    return f"anshelm-{rec['volume'][-1]}-{rec['no']}"


def spoken(rec: dict, page: int) -> str:
    """Titel, Text und Anmerkungen eines Kapitels auf einer Seite, ohne Zeichen ueber den Vokalen."""
    lines = [x for b in rec["text"] if b["pdf"] == page for x in b["lines"]]
    notes = [n["text"] for n in rec.get("apparatus") or [] if n["pdf"] == page]
    title = [rec["title"]] if rec["pdf_pages"][0] == page else []
    return re.sub(r"[\u0300-\u036f]", "", unicodedata.normalize("NFD", join_lines([*title, *lines, *notes]))).lower()


def chapters_of(entry: list, chapters: list[dict], name: re.Pattern) -> tuple[list[str], list[str]]:
    """Kapitel zu einem Registereintrag und die Seiten im Zeitraum, auf denen der Name nicht zu finden ist."""
    got, missed = [], []
    for label, url in entry[4]:
        volume, pdf = re.search(r"/(ANSHELM_\d)/p\.html#(\d+)", url).groups()
        pages = re.search(r"(\d+)(?:–(\d+))?$", label)
        for page in range(int(pdf), int(pdf) + int(pages[2] or pages[1]) - int(pages[1]) + 1):
            here = [c for c in chapters if c["volume"] == volume and page in c["pdf_pages"]]
            hits = [chapter_id(c) for c in here if name.search(spoken(c, page))]
            got += [h for h in hits if h not in got]
            if here and not hits:
                missed.append(f"{label} (Bild {page})")
    return got, missed


def anshelm_persons(register: list[list], chapters: list[dict], persons: list[dict]) -> dict[str, dict]:
    entries = {(e[3], e[1]) if e[2] else (e[1], ""): e for e in register}
    found = {}
    for hls, (head, name) in ANSHELM_PERSONS.items():
        found[hls], missed = chapters_of(entries[head], chapters, re.compile(name))
        if missed:
            print(f"  {' / '.join(filter(None, head))}: Name nicht gefunden auf {', '.join(missed)}")
    return {p["key"]: {"n": p["hls_title"] or p["label"], "nr": found[p["hls_id"]]}
            for p in persons if p["confirmed"] == "ja" and found.get(p["hls_id"])}


def dump(name: str, data) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / name).write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")


def piece(r: dict, number: str, scans: list[int]) -> tuple[list, dict]:
    blocks = r["text"]
    if r["volume"] != VOLUME:
        blocks = [{**b, "lines": [margin_in_brackets(x) for x in b["lines"]]} for b in blocks]
    text = paragraphs(blocks)
    row = [number, r.get("date_iso") or "", (r.get("date") or "") if r["volume"] == VOLUME else "", r["title"],
           int(bool(DISPUTATION.search(" ".join([r["title"], *text])))), int(bool(r.get("date_sure")))]
    return row, {"p": text, "q": r.get("tradition") or "", "a": [n["text"] for n in r.get("apparatus") or [] if n.get("text")],
                 "s": [r["page_from"], r["page_to"]], "c": scans[r["pdf_pages"][0]]}


def build(pieces: list[dict], scans: dict[str, list[int]]) -> tuple[list[list], dict[str, dict]]:
    rows, years = [], defaultdict(dict)
    for r in pieces:
        number = r["no"] if r["volume"] == VOLUME else chapter_id(r)
        row, years[year_of(r)][number] = piece(r, number, scans[r["volume"]])
        rows.append(row)
    return rows, dict(years)


def citations(path: Path) -> dict[str, list[str]]:
    out = defaultdict(list)
    with path.open(encoding="utf-8") as fh:
        for r in csv.DictReader(fh, delimiter="\t"):
            out[r["nummer"]].append(r["kapitel"])
    return dict(out)


def read_lines(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]


def report(name: str, rows: list[list], years: dict, persons: dict) -> None:
    print(f"{name}: {len(rows)} Stuecke, {sum(r[4] for r in rows)} zur Disputation, {len(persons)} Personen verbunden, "
          f"Jahre {', '.join(years)}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--split", type=Path, required=True, help="out/split von qsg_print (STECK_TOBLER.jsonl, ANSHELM_4-6.jsonl)")
    ap.add_argument("--site", type=Path, required=True,
                    help="gebaute Seite von swiss-early-modern-reread (g/register.json, r/data/ANSHELM_6.json)")
    ap.add_argument("--scans", type=Path, required=True, help="config/scan_links.json von qsg_print")
    a = ap.parse_args()
    scans = {k: v["erara"] for k, v in json.loads(a.scans.read_text()).items() if k == VOLUME or k in ANSHELM}
    with (ROOT / "data/register/persons.tsv").open(encoding="utf-8") as fh:
        persons = list(csv.DictReader(fh, delimiter="\t", quoting=csv.QUOTE_NONE))

    rows, years = build(read_lines(a.split / f"{VOLUME}.jsonl"), scans)
    details = {}
    for f in sorted((a.site / "g/data").glob("*.json")):
        details |= json.loads(f.read_text(encoding="utf-8"))
    linked = linked_persons(json.loads((a.site / "g/register.json").read_text(encoding="utf-8")), details, persons)
    dump("index.json", rows)
    dump("personen.json", linked)
    for y, recs in years.items():
        dump(f"{y}.json", recs)
    report("Steck/Tobler", rows, years, linked)

    chapters = [r for v in ANSHELM for r in read_lines(a.split / f"{v}.jsonl") if YEARS[0] <= year_of(r)[:4] <= YEARS[1]]
    rows, years = build(chapters, scans)
    linked = anshelm_persons(json.loads((a.site / "r/data/ANSHELM_6.json").read_text(encoding="utf-8")), chapters, persons)
    dump("anshelm.json", rows)
    dump("anshelm-personen.json", linked)
    dump("anshelm-zitate.json", citations(CITED))
    for y, recs in years.items():
        dump(f"anshelm-{y}.json", recs)
    report("Anshelm", rows, years, linked)


if __name__ == "__main__":
    main()
