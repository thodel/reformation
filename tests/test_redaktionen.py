#!/usr/bin/env python3
"""Tests for the comparison of the redactions (scripts/build_redaktionen.py)."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import build_redaktionen as build  # noqa: E402
from align_redaktionen import align, fold, page_lines, variation_units, words  # noqa: E402

DATA = ROOT / "data/comparison/redaktionen"
INDEX = json.loads((DATA / "index.json").read_text(encoding="utf-8"))
FINDINGS = json.loads((ROOT / "data/segments/redaktionen_befunde.json").read_text(encoding="utf-8"))["befunde"]


def text(line: str):
    return words({1: [line]})


def test_spelling_is_not_a_difference():
    assert fold("vnnd") == fold("und")
    assert fold("zuͦ") == fold("zu")


def test_reading_shared_with_one_protocol_is_found():
    common = "die kilch hat gewalt zu ordnen was {} ist nach dem wort gottes und der geschrift"
    texts = {k: text(common.format("nutzlich" if k in "SH" else "verbotten")) for k in "SHCOR"}
    links = {k: align(texts["S"], texts[k]) for k in "HCOR"}
    units = variation_units("S", texts, links, "HCOR")
    assert [u.readings["H"] for u in units] == [["nutzlich"]]
    assert build.grouping(units[0]) == ("mit", "H")
    assert build.is_strong(units[0], "H")


def test_every_vote_is_located():
    assert INDEX["ohne_ort"] in (0, [])
    assert len(INDEX["voten"]) == len(list(build.read_votes()))


def test_votes_run_forward_in_the_final_redaction():
    starts = [v["seiten"]["S"][0] for v in INDEX["voten"]]
    assert starts == sorted(starts)


def test_pages_of_the_fourth_thesis():
    """The page numbers the editor noted for the start of the fourth thesis."""
    vote = next(v for v in INDEX["voten"] if v["these"] == "4")
    assert {k: p[0] for k, p in vote["seiten"].items()} == {"S": 354, "H": 327, "C": 344, "O": 359, "R": 248, "D": 220}


def test_votes_do_not_run_into_blank_pages():
    """S. 562-565 are blank; Som, the last speaker, ends on 561."""
    last = [v for v in INDEX["voten"] if v["these"] == "4"][-1]
    assert last["seiten"]["S"] == [559, 561]


def test_leading_protocol_is_the_one_counted_most():
    for part in INDEX["teile"]:
        shares = {k: a / (a + b) for k, (a, b, *_) in part["zahl"].items() if a + b >= 10}
        assert max(shares, key=shares.get) == part["leitet"], part["teil"]


def test_detail_file_for_every_vote():
    expected = {f"votum_{v['n']}.json" for v in INDEX["voten"]}
    assert {p.name for p in DATA.glob("votum_*.json")} == expected


def test_findings_quote_the_transcriptions():
    """Quotations must stand on the page named; descriptions are left out."""
    pages = {k: page_lines(key) for k, key in build.WITNESSES.items()}
    assert len({f["id"] for f in FINDINGS}) == len(FINDINGS)
    quotes = {("S", 751, "Frommen Christenlichen läser"), ("C", 790, "Frommen Christenlichen läser"),
              ("S", 384, "Idem per seipsum probare"), ("C", 374, "per seipsum probare"),
              ("S", 539, "aber ein mall"), ("H", 498, "abermaln"), ("S", 464, "die hand nitt vßstrecken"),
              ("H", 433, "hand abgestellt"), ("H", 576, "hieuor gethan"), ("C", 503, "das aber zum lesten"),
              ("C", 350, "ist nitt war"), ("H", 298, "der geschriben statt"), ("S", 5, "Collationiert")}
    # Joined without spaces: a word may be broken at the line end.
    squeeze = lambda t: re.sub(r"[^a-z]", "", fold(t))  # noqa: E731
    named = {(s["z"], s["seite"]) for f in FINDINGS for s in f["stellen"]}
    for k, page, quote in quotes:
        assert (k, page) in named
        assert squeeze(quote) in squeeze("".join(pages[k][page])), (k, page, quote)
    for finding in FINDINGS:
        assert finding["pruefung"] in ("bild", "text")
        assert all(s["seite"] in pages[s["z"]] for s in finding["stellen"]), finding["id"]


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_addresses():
    script = """
      require('./js/redaktionen.js');
      const p = globalThis.Redaktionen.parseUrl;
      console.log(JSON.stringify(['#/vergleich/redaktionen', '#/vergleich/redaktionen/these-4',
        '#/vergleich/redaktionen/votum-12', '#/vergleich/redaktionen/xyz',
        '#/vergleich/druck_1528__a_v_1447_schlussredaktion', '#/suche/redaktionen'].map(p)));
    """
    out = subprocess.run(["node", "-e", script], cwd=ROOT, capture_output=True, text=True, check=True)
    assert json.loads(out.stdout) == ["", "these-4", "votum-12", "", None, None]
