"""Akten 1521-1532 (Steck/Tobler und Anshelm): Aufbau der Daten und ihr Stand im Repositorium."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from scripts import build_akten as akten

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "akten"


def test_lines_join_to_paragraphs():
    assert akten.join_lines(["mit den kilchern ze ver-", "schaffen, das stett-", "und land"]) == "mit den kilchern ze verschaffen, das stett- und land"
    blocks = [{"pdf": 1, "lines": ["Erster Absatz,"]}, {"pdf": 2, "lines": ["der weitergeht."]}, {"pdf": 2, "par": True, "lines": ["Zweiter."]}]
    assert akten.paragraphs(blocks) == ["Erster Absatz, der weitergeht.", "Zweiter."]
    blocks[1]["type"] = "heading"
    assert akten.paragraphs(blocks) == ["Erster Absatz,", "der weitergeht.", "Zweiter."]


def test_margins_of_the_chronicle():
    assert akten.margin_in_brackets("uf den tag ⟦m:6. Jan.⟧") == "uf den tag [6. Jan.]"
    lines = [akten.margin_in_brackets(x) for x in ("was der 6. Jen- ⟦m:6. Jan.⟧ ⟦m:(99)⟧", "ners nach mitag ⟦m:(VI 1)⟧")]
    assert akten.join_lines(lines) == "was der 6. [6. Jan.] Jenners nach mitag"


def test_disputation_filter():
    hit = akten.DISPUTATION.search
    assert hit("das gesprech, so hie gehalten") and hit("zů der disputation") and hit("die zechen schlußreden")
    assert not hit("Bern an Zürich wegen des Zehntens")


def test_persons_only_over_secure_hls_numbers():
    def entry(no):
        return [[[0, "Personenregister", 1530, "x", [[no, f"../v/STECK_TOBLER/d/{no}.html"], ["3", "../v/QSG_AF_01/p.html#9"]], []]], [], [], ""]
    register = [{"id": "a", "type": "person", "link": {"conf": "sicher", "hls": "010457"}},
                {"id": "b", "type": "person", "link": {"conf": "wahrscheinlich", "hls": "010447"}}]
    persons = [{"key": "haller", "hls_id": "010457", "hls_title": "Berchtold Haller", "label": "Haller", "confirmed": "ja"},
               {"key": "zwingli", "hls_id": "010447", "hls_title": "Huldrych Zwingli", "label": "Zwingli", "confirmed": "ja"}]
    got = akten.linked_persons(register, {"a": entry("23"), "b": entry("24")}, persons)
    assert got == {"haller": {"n": "Berchtold Haller", "nr": ["23"]}}


def test_chapters_only_where_the_name_stands():
    def chapter(no, *lines):
        return {"volume": "ANSHELM_5", "no": no, "title": "Von der disputation", "pdf_pages": [237],
                "text": [{"pdf": 237, "lines": list(lines)}], "apparatus": []}
    chapters = [chapter("1", "Do hat der Bůch-", "stab geredt."), chapter("2", "Wie si heim sind gezogen.")]
    entry = ["Register", "Buchstab, Hans", 0, "", [["Anshelm V, 230–231", "../v/ANSHELM_5/p.html#237"], ["Anshelm I, 3", "../v/ANSHELM_1/p.html#9"]], 1]
    assert akten.chapters_of(entry, chapters, re.compile("buchstab")) == (["anshelm-5-1"], [])
    assert akten.chapters_of(entry, chapters, re.compile("zwingli")) == ([], ["Anshelm V, 230–231 (Bild 237)"])


def test_chronicle_is_whole():
    rows = json.loads((DATA / "anshelm.json").read_text(encoding="utf-8"))
    nos = {r[0] for r in rows}
    assert len(nos) == len(rows) == 412
    assert {r[1] for r in rows} == {str(y) for y in range(1521, 1533)}
    for y in range(1521, 1533):
        texts = json.loads((DATA / f"anshelm-{y}.json").read_text(encoding="utf-8"))
        assert set(texts) == {r[0] for r in rows if r[1] == str(y)}
        assert not re.search(r"[⟦⟧¶]|\^\{", json.dumps(texts, ensure_ascii=False))
    for p in json.loads((DATA / "anshelm-personen.json").read_text(encoding="utf-8")).values():
        assert p["nr"] and set(p["nr"]) <= nos
    acts = {r[0] for r in json.loads((DATA / "index.json").read_text(encoding="utf-8"))}
    cited = json.loads((DATA / "anshelm-zitate.json").read_text(encoding="utf-8"))
    assert cited == akten.citations(akten.CITED)
    assert set(cited) <= acts and {c for cs in cited.values() for c in cs} <= nos


def test_data_is_whole():
    rows = json.loads((DATA / "index.json").read_text(encoding="utf-8"))
    nos = [r[0] for r in rows]
    assert len(nos) == len(set(nos)) > 3200
    texts = {}
    for y in {r[1][:4] for r in rows}:
        assert "1521" <= y <= "1532"
        texts[y] = json.loads((DATA / f"{y}.json").read_text(encoding="utf-8"))
    assert all(r[0] in texts[r[1][:4]] for r in rows)
    assert sum(len(t) for t in texts.values()) == len(rows)
    for p in json.loads((DATA / "personen.json").read_text(encoding="utf-8")).values():
        assert set(p["nr"]) <= set(nos)


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_javascript_helpers():
    code = """
      const A = require('./js/akten.js'), eq = require('assert').deepStrictEqual;
      eq(A.dateLabel('1528-01-07', 'Januar 7', 1), '7. Januar 1528');
      eq(A.dateLabel('1528', 'Ohne Datum', 0), 'Ohne Datum [1528]');
      eq(A.dateLabel('1528-01-07', 'Januar 7?', 0), '7. Januar 1528 (?)');
      eq(A.parseExtra('1465'), { no: '1465' });
      eq(A.parseExtra('jahr-1528'), { year: '1528' });
      eq(A.parseExtra('suche/der rat'), { query: 'der rat' });
      eq(A.parseExtra('unsinn'), {});
      eq(A.parseExtra('anshelm-5-125'), { no: 'anshelm-5-125' });
      eq(A.parseExtra('quelle-anshelm'), { source: 'anshelm' });
      const both = A.mergeRows([['1', '1527-01-01'], ['2', '1528-01-01'], ['3', '1528']], [['anshelm-5-124', '1528'], ['anshelm-5-125', '1528']]);
      eq(both.map((r) => r[0]), ['1', 'anshelm-5-124', 'anshelm-5-125', '2', '3']);
      eq(A.filterRows(both, { source: 'anshelm' }).length, 2);
      eq(A.mergePersons({ a: { n: 'A', nr: ['1'] } }, { a: { n: 'A', nr: ['anshelm-5-125'] }, b: { n: 'B', nr: ['anshelm-5-124'] } }),
        { a: { n: 'A', nr: ['1'], an: ['anshelm-5-125'] }, b: { n: 'B', nr: [], an: ['anshelm-5-124'] } });
      const rows = [['1', '1527-01-01', '', 'a', 0, 1], ['2', '1528-01-01', '', 'b', 1, 1]];
      eq(A.filterRows(rows, { year: '1528' }).length, 1);
      eq(A.filterRows(rows, { only: true }, new Set(['1'])).length, 0);
    """
    subprocess.run(["node", "-e", code], cwd=ROOT, check=True)
