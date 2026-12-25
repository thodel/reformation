"""Korrekturen von tei kommen in die Edition, ohne fremde Arbeit zu überschreiben (#100)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import import_corrections as ic  # noqa: E402

VOL = "a_v_1444_cyro"
XML = """<?xml version="1.0" encoding="UTF-8"?>
<PcGts xmlns="http://schema.primaresearch.org/PAGE/gts/pagecontent/2013-07-15">
  <Page imageFilename="p.jpg" imageWidth="400" imageHeight="200">
    <TextRegion id="r1"><Coords points="0,0 400,0 400,200 0,200"/>
      <TextLine id="l1"><Coords points="10,10 390,10 390,50 10,50"/>
        <TextEquiv><Unicode>{l1}</Unicode></TextEquiv></TextLine>
      <TextLine id="l2"><Coords points="10,60 390,60 390,100 10,100"/>
        <TextEquiv><Unicode>{l2}</Unicode></TextEquiv></TextLine>
    </TextRegion>
  </Page>
</PcGts>
"""


def page_xml(l1: str, l2: str) -> str:
    return XML.replace("{l1}", l1).replace("{l2}", l2)


def make_data(tmp_path: Path) -> Path:
    data = tmp_path / "disputation"
    v = data / VOL
    (v / "pagexml").mkdir(parents=True)
    (v / "transcriptions").mkdir()
    (v / "pagexml" / "page_16.xml").write_text(page_xml("Jn dem namen", "amen"), encoding="utf-8")
    (v / "transcriptions" / "page_16.md").write_text("# Seite 16\n\nJn dem namen\namen\n", encoding="utf-8")
    (v / "pagexml" / "page_17.xml").write_text(page_xml("", ""), encoding="utf-8")
    (v / "transcriptions" / "page_17.md").write_text("# Seite 17\n\n", encoding="utf-8")
    (v / "sync_state.json").write_text(json.dumps({"pages": {
        "16": {"md5": "x", "status": "DONE", "ts_id": 111, "source": "transkribus"},
        "17": {"md5": "y", "status": "NEW", "ts_id": 222, "source": "transkribus"}}}), encoding="utf-8")
    return data


def run(tmp_path: Path, data: Path, export: dict) -> list[str]:
    f = tmp_path / "export.json"
    f.write_text(json.dumps(export), encoding="utf-8")
    summary = tmp_path / "summary.md"
    assert ic.main(["--from-file", str(f), "--data", str(data), "--summary", str(summary)]) == 0
    return summary.read_text(encoding="utf-8").splitlines()


def edition_entry(lines, last_id=1, page=16):
    return {"volume": VOL, "page": page, "reading": "edition", "last_id": last_id,
            "lines": [{"id": i, "old": o, "new": n, "editor": "anna", "at": 0} for i, o, n in lines]}


def test_edition_lines_are_applied_by_id_and_the_page_keeps_its_status(tmp_path):
    data = make_data(tmp_path)
    run(tmp_path, data, {"last_id": 1, "pages": [edition_entry([("l2", "amen", "Amen")])]})
    v = data / VOL
    assert ic.line_texts((v / "pagexml" / "page_16.xml").read_text(encoding="utf-8")) == \
        {"l1": "Jn dem namen", "l2": "Amen"}
    assert (v / "transcriptions" / "page_16.md").read_text(encoding="utf-8") == "# Seite 16\n\nJn dem namen\nAmen\n"
    st = json.loads((v / "sync_state.json").read_text(encoding="utf-8"))["pages"]["16"]
    assert (st["status"], st["ts_id"], st["source"]) == ("DONE", 111, "korrektur:edition")
    assert json.loads((data / "corrections_state.json").read_text(encoding="utf-8"))["last_id"] == 1
    xml = (v / "pagexml" / "page_16.xml").read_text(encoding="utf-8")
    assert "ns0:" not in xml and 'xmlns="http://schema.primaresearch.org' in xml


def test_a_line_changed_in_between_is_left_alone_and_reported(tmp_path):
    data = make_data(tmp_path)
    summary = run(tmp_path, data, {"last_id": 2, "pages": [edition_entry(
        [("l1", "Jn dem nam", "Jn dem namē"), ("l2", "amen", "Amen")], last_id=2)]})
    here = ic.line_texts((data / VOL / "pagexml" / "page_16.xml").read_text(encoding="utf-8"))
    assert here == {"l1": "Jn dem namen", "l2": "Amen"}
    assert any("Konflikt" in s and "l1" in s for s in summary)


def test_a_second_run_with_the_same_export_changes_nothing(tmp_path):
    data = make_data(tmp_path)
    export = {"last_id": 1, "pages": [edition_entry([("l2", "amen", "Amen")])]}
    run(tmp_path, data, export)
    before = (data / VOL / "sync_state.json").read_text(encoding="utf-8")
    summary = run(tmp_path, data, export)
    assert "0 Seite(n)" in " ".join(summary)
    assert (data / VOL / "sync_state.json").read_text(encoding="utf-8") == before


def test_a_run_reading_fills_an_empty_page_but_never_replaces_text(tmp_path):
    data = make_data(tmp_path)
    entries = [
        {"volume": VOL, "page": 17, "reading": "carbon-offline", "last_id": 3,
         "lines": [], "pagexml": page_xml("vnnd nunschaffly", "Jch ha")},
        {"volume": VOL, "page": 16, "reading": "carbon-offline", "last_id": 4,
         "lines": [], "pagexml": page_xml("anders", "gelesen")},
    ]
    summary = run(tmp_path, data, {"last_id": 4, "pages": entries})
    v = data / VOL
    assert (v / "transcriptions" / "page_17.md").read_text(encoding="utf-8") == \
        "# Seite 17\n\nvnnd nunschaffly\nJch ha\n"
    assert "amen" in (v / "transcriptions" / "page_16.md").read_text(encoding="utf-8")
    assert any("Konflikt" in s and "p16" in s for s in summary)
    st = json.loads((v / "sync_state.json").read_text(encoding="utf-8"))["pages"]
    assert st["17"]["source"] == "korrektur:carbon-offline" and st["17"]["ts_id"] == 222
    assert st["17"]["status"] == "IN_PROGRESS"
    # the same reading may correct its own page again
    entries[0].update(last_id=5, pagexml=page_xml("vnnd nunschaffly /", "Jch ha"))
    run(tmp_path, data, {"last_id": 5, "pages": [entries[0]]})
    assert "nunschaffly /" in (v / "transcriptions" / "page_17.md").read_text(encoding="utf-8")


def test_set_lines_drops_the_words_of_a_corrected_line():
    xml = page_xml("Jn dem namen", "amen").replace(
        '<TextEquiv><Unicode>Jn dem namen',
        '<Word id="w1"><TextEquiv><Unicode>Jn</Unicode></TextEquiv></Word><TextEquiv><Unicode>Jn dem namen')
    out = ic.set_lines(xml, {"l1": "Jn dem namē"})
    assert "<Word" not in out and ic.line_texts(out) == {"l1": "Jn dem namē", "l2": "amen"}


def test_an_unknown_volume_is_refused(tmp_path):
    data = make_data(tmp_path)
    summary = run(tmp_path, data, {"last_id": 1, "pages": [
        {"volume": "../../etc", "page": 1, "reading": "edition", "last_id": 1, "lines": []}]})
    assert any("unknown volume" in s for s in summary)


def test_without_a_token_nothing_is_fetched(tmp_path, monkeypatch):
    monkeypatch.delenv("KORREKTUR_EXPORT_TOKEN", raising=False)
    data = make_data(tmp_path)
    assert ic.main(["--data", str(data)]) == 0
    assert not (data / "corrections_state.json").exists()
