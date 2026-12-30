#!/usr/bin/env python3
"""Aktensammlung Steck/Tobler (1521-1532) fuer den Bereich «Akten».

  python3 scripts/build_akten.py --pieces ~/Repos/qsg_print/out/split/STECK_TOBLER.jsonl \\
      --site ~/Repos/swiss-materials-reread/docs --scans ~/Repos/qsg_print/config/scan_links.json

Die Stuecke hat qsg_print aus den Seiten des Drucks gebildet (Text: Claude Sonnet 5.6, nicht korrigiert). Hier entstehen daraus
  data/akten/index.json     je Stueck: Nummer, Datum (ISO), Datum im Druck, Titel, zur Disputation?
  data/akten/<jahr>.json    je Nummer: Absaetze, Ueberlieferung, Anmerkungen, Seiten
  data/akten/personen.json  Schluessel aus data/register/persons.tsv -> Nummern, ueber dieselbe HLS-Nummer im gedruckten
                            Personenregister der Aktensammlung; nur gesicherte Verknuepfungen
"""

from __future__ import annotations

import argparse
import csv
import json
import re
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "akten"
VOLUME = "STECK_TOBLER"
MARKS = re.compile(r"⟦m:|⟦\d+⟧|[⟦⟧¶]|\^\{[^}]*\}\)?")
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


def paragraphs(blocks: list[dict]) -> list[str]:
    """Ein Block ohne `par` setzt nach einem Seitenwechsel den Absatz davor fort."""
    groups: list[tuple[int, list[str]]] = []
    for b in blocks:
        if groups and not b.get("par") and groups[-1][0] != b["pdf"]:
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


def dump(name: str, data) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / name).write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")


def build(pieces: list[dict], scans: list[int], register: list[dict], details: dict, persons: list[dict]) -> dict:
    rows, years = [], defaultdict(dict)
    for r in pieces:
        text = paragraphs(r["text"])
        body = " ".join([r["title"], *text])
        rows.append([r["no"], r.get("date_iso") or "", r.get("date") or "", r["title"], int(bool(DISPUTATION.search(body))),
                     int(bool(r.get("date_sure")))])
        years[year_of(r)][r["no"]] = {
            "p": text, "q": r.get("tradition") or "", "a": [n["text"] for n in r.get("apparatus") or [] if n.get("text")],
            "s": [r["page_from"], r["page_to"]], "c": scans[r["pdf_pages"][0]]}
    return {"index": rows, "years": dict(years), "persons": linked_persons(register, details, persons)}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pieces", type=Path, required=True)
    ap.add_argument("--site", type=Path, required=True, help="gebaute Seite von swiss-early-modern-reread (g/register.json)")
    ap.add_argument("--scans", type=Path, required=True, help="config/scan_links.json von qsg_print")
    a = ap.parse_args()
    pieces = [json.loads(x) for x in a.pieces.read_text(encoding="utf-8").splitlines()]
    with (ROOT / "data/register/persons.tsv").open(encoding="utf-8") as fh:
        persons = list(csv.DictReader(fh, delimiter="\t", quoting=csv.QUOTE_NONE))
    details = {}
    for f in sorted((a.site / "g/data").glob("*.json")):
        details |= json.loads(f.read_text(encoding="utf-8"))
    data = build(pieces, json.loads(a.scans.read_text())[VOLUME]["erara"],
                 json.loads((a.site / "g/register.json").read_text(encoding="utf-8")), details, persons)
    dump("index.json", data["index"])
    dump("personen.json", data["persons"])
    for y, recs in data["years"].items():
        dump(f"{y}.json", recs)
    print(f"{len(data['index'])} Stuecke, {sum(r[4] for r in data['index'])} zur Disputation, "
          f"{len(data['persons'])} Personen verbunden, Jahre {', '.join(data['years'])}")


if __name__ == "__main__":
    main()
