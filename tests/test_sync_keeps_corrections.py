"""Der Transkribus-Sync überschreibt keine auf tei korrigierten Seiten (#101)."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from sync_disputation_transkribus import correction_decision, is_tei_correction  # noqa: E402

XML = """<?xml version="1.0" encoding="UTF-8"?>
<PcGts xmlns="http://schema.primaresearch.org/PAGE/gts/pagecontent/2013-07-15">
  <Page imageFilename="p.jpg" imageWidth="400" imageHeight="200"><TextRegion id="r1">
    <TextLine id="l1"><Coords points="1,1 2,2"/><TextEquiv><Unicode>{l1}</Unicode></TextEquiv></TextLine>
    <TextLine id="l2"><Coords points="1,1 2,2"/><TextEquiv><Unicode>{l2}</Unicode></TextEquiv></TextLine>
  </TextRegion></Page>
</PcGts>"""


def xml(l1, l2):
    return XML.replace("{l1}", l1).replace("{l2}", l2)


RECORDED = {"ts_id": 111, "md5": "local", "status": "IN_PROGRESS", "source": "korrektur:edition"}
LOCAL = xml("Jn dem namen", "Amen")


def never():
    raise AssertionError("must not fetch")


def test_only_pages_from_tei_are_protected():
    assert is_tei_correction(RECORDED)
    assert not is_tei_correction({"ts_id": 1, "source": "transkribus"})
    assert not is_tei_correction({"ts_id": 1})
    assert not is_tei_correction(None)


def test_kept_while_transkribus_serves_the_transcript_it_was_made_on():
    decision, reason, remote = correction_decision(RECORDED, {"ts_id": 111, "md5": "remote"}, LOCAL, never)
    assert decision == "keep" and remote is None and "not yet" in reason


def test_accepted_once_the_same_text_is_back_in_transkribus():
    decision, reason, remote = correction_decision(
        RECORDED, {"ts_id": 222}, LOCAL, lambda: xml("Jn dem namen", "Amen"))
    assert decision == "accept" and remote is not None


def test_kept_and_reported_when_transkribus_changed_otherwise():
    decision, reason, _ = correction_decision(
        RECORDED, {"ts_id": 222}, LOCAL, lambda: xml("Jn dem namen", "amen."))
    assert decision == "keep" and reason.startswith("CONFLICT")


def test_sync_variant_keeps_a_corrected_page_and_its_state(tmp_path, monkeypatch):
    import json
    import sync_disputation_transkribus as sd

    vdir = tmp_path / "a_v_1444_cyro"
    (vdir / "pagexml").mkdir(parents=True)
    (vdir / "pagexml" / "page_1.xml").write_text(LOCAL, encoding="utf-8")
    (vdir / "pagexml" / "page_2.xml").write_text(xml("alt", "alt"), encoding="utf-8")
    (vdir / "sync_state.json").write_text(json.dumps({"pages": {
        "1": RECORDED, "2": {"ts_id": 5, "md5": "old", "source": "transkribus"}}}), encoding="utf-8")

    def transcript(ts_id, md5):
        return {"tsList": {"transcripts": [{"tsId": ts_id, "status": "IN_PROGRESS", "timestamp": 1,
                                            "md5Sum": md5, "url": f"https://x/{ts_id}",
                                            "nrOfTranscribedLines": 2}]}}

    doc = {"pageList": {"pages": [dict(pageNr=1, **transcript(111, "remote1")),
                                  dict(pageNr=2, **transcript(6, "remote2"))]}}
    monkeypatch.setattr(sd, "fetch_document_content", lambda *a: doc)

    class R:
        def __init__(self, text):
            self.text = text

    fetched = []

    def get(session, auth, url, timeout=60):
        fetched.append(url)
        return R(xml("neu", "neu"))

    monkeypatch.setattr(sd, "get_with_auth", get)
    variant = sd.VariantConfig("a-v-1444", 1, 2, ["IN_PROGRESS"])
    stats = sd.sync_variant(None, None, variant, tmp_path, overwrite=False,
                            download_images=False, refresh=True)
    assert stats["corrections_kept"] == 1 and stats["fetched"] == 1
    assert fetched == ["https://x/6"]                      # page 1 not even fetched
    assert (vdir / "pagexml" / "page_1.xml").read_text(encoding="utf-8") == LOCAL
    state = json.loads((vdir / "sync_state.json").read_text(encoding="utf-8"))["pages"]
    assert state["1"]["source"] == "korrektur:edition" and state["2"]["ts_id"] == 6
    assert "Amen" in (vdir / "transcriptions" / "page_1.md").read_text(encoding="utf-8")
