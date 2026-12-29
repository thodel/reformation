"""Die Übersicht verweist aus jedem Abschnitt auf alle fünf Handschriften.

Geprüft wird die Tabelle, aus der die Links entstehen: vollständig, ohne
Lücken, nur mit vorhandenen Seiten - und dass die Konkordanz ihr folgt.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SEGMENTS = ROOT / "data" / "segments"
HANDSCHRIFTEN = ["a_v_1447_schlussredaktion", "a_v_1443_hertwig", "a_v_1444_cyro",
                 "a_v_1445_schoeni", "a_v_1446_ruemlang"]


def table(name: str) -> list[dict]:
    with (SEGMENTS / name).open(encoding="utf-8") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def pages(witness: str) -> set[int]:
    folder = ROOT / "data" / "disputation" / witness
    manifest = json.loads((folder / "viewer_manifest.json").read_text(encoding="utf-8"))
    return {int(p["page_nr"]) for p in manifest["pages"]}


def test_jeder_abschnitt_hat_einen_eintrag_je_handschrift():
    segments = {r["segment"] for r in table("druck_1528_segments.tsv")}
    found = [(r["segment"], r["witness"]) for r in table("handschriften_stellen.tsv")]
    assert len(found) == len(set(found))
    assert set(found) == {(s, w) for s in segments for w in HANDSCHRIFTEN}


def test_fehlende_abschnitte_nennen_den_grund():
    ohne = [r for r in table("handschriften_stellen.tsv") if not r["first_page"]]
    assert all(r["herkunft"] == "hand" and r["beleg"].startswith("nicht enthalten") for r in ohne)
    # Nur Ausschreiben und Theseliste fehlen in Handschriften, der Verlauf nie.
    assert {r["segment"] for r in ohne} <= {"1", "2"}


def test_stellen_liegen_auf_vorhandenen_seiten():
    vorhanden = {w: pages(w) for w in HANDSCHRIFTEN}
    for r in table("handschriften_stellen.tsv"):
        if not r["first_page"]:
            continue
        first, last = int(r["first_page"]), int(r["last_page"])
        assert first <= last, r
        assert {first, last} <= vorhanden[r["witness"]], r
    for r in table("handschriften_sitzungen.tsv"):
        assert int(r["page"]) in vorhanden[r["witness"]], r


def test_abschnitte_schliessen_ab_der_ersten_schlussrede_aneinander():
    rows = table("handschriften_stellen.tsv")
    for w in HANDSCHRIFTEN:
        own = [r for r in rows if r["witness"] == w and int(r["segment"]) >= 4]
        for a, b in zip(own, own[1:]):
            if w == "a_v_1443_hertwig" and a["segment"] == "16":
                continue  # Blattfolge gestört, von Hand vermerkt
            assert a["last_page"] == b["first_page"], (w, a["segment"])


def test_jede_sitzung_ist_in_jeder_handschrift_verortet():
    tage = {d["date"] for d in table("druck_1528_days.tsv") if d["first_page"]}
    found = [(r["datum"], r["witness"]) for r in table("handschriften_sitzungen.tsv")]
    assert sorted(found) == sorted((t, w) for t in tage for w in HANDSCHRIFTEN)


def test_konkordanz_folgt_der_tabelle():
    conc = json.loads((SEGMENTS / "concordance.json").read_text(encoding="utf-8"))
    by_segment = {s["segment"]: s["witnesses"] for s in conc["segments"]}
    for r in table("handschriften_stellen.tsv"):
        entry = by_segment[int(r["segment"])][r["witness"]]
        if r["first_page"]:
            assert entry["status"] == "ok"
            assert (entry["first_page"], entry["last_page"]) == (int(r["first_page"]), int(r["last_page"]))
        else:
            assert entry["status"] == "missing" and entry["note"] == r["beleg"]


def test_jede_schlussrede_hat_wortlaut_und_ueberblick():
    rows = table("druck_1528_schlussreden.tsv")
    assert [r["these"] for r in rows] == [str(n) for n in range(1, 11)]
    assert all(r["wortlaut"] and r["ueberblick"] for r in rows)
