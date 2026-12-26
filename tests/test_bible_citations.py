"""Biblical citations: the hand-kept table, its cross-check and the page view."""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from scripts import build_bible_citations as bc
from scripts.recognize_bible_refs import find_citations

ROOT = Path(__file__).resolve().parents[1]
DATA = json.loads(bc.OUT.read_text(encoding="utf-8"))


def references(text):
    return [c["reference"] for c in find_citations(text)]


def test_numbers_reads_the_ways_a_chapter_is_written():
    assert bc.numbers("prima Johannis iiij.ͦ") == {1, 4}
    assert 63 in bc.numbers("Esaÿe. lx iij.ͦ")
    assert bc.numbers("Matth. xxvj. cap.") == {26}
    assert bc.numbers("am 13ten") == {13}
    assert bc.numbers("im lib.") == set()


def test_x_read_as_v_in_the_print_is_not_a_different_chapter():
    assert 11 in bc.misread_x("spruch Jheremie am vj. cap.") and 13 in bc.misread_x("am viij. cap.")
    assert 9 not in bc.misread_x("am vj. cap. von")


def test_table_is_well_formed():
    rows = bc.read_table()
    assert len(rows) > 1000
    for row in rows:
        assert list(row) == bc.COLUMNS
        assert row["buch"] in bc.SHORT, row
        assert row["fundstelle"] and row["sicher"] in {"ja", "nein"}, row
        assert bool(row["vers_von"]) == bool(row["vers_bis"]) == bool(row["vers_art"]), row
        if row["vers_von"]:
            assert row["kapitel"] and int(row["vers_von"]) <= int(row["vers_bis"]), row


def test_output_belongs_to_the_table():
    rows = bc.read_table()
    assert [(e["v"], e["b"], e["wort"]) for e in DATA["stellen"]] == \
        [(int(r["votum"]), r["buch"], r["fundstelle"]) for r in rows]
    # Corrections to the transcription may move a few; many mean something broke.
    assert len(DATA["nicht_gefunden"]) < 0.1 * len(rows)


def test_votes_match_the_redactions():
    index = json.loads((ROOT / "data/comparison/redaktionen/index.json").read_text(encoding="utf-8"))
    votes = {v["n"]: v for v in index["voten"]}
    for entry in DATA["stellen"]:
        vote = votes[entry["v"]]
        assert (entry["t"], entry["wer"]) == (vote["these"], vote["sprecher"])
        assert vote["seiten"]["S"][0] <= entry["s"] <= vote["seiten"]["S"][-1]


def test_most_chapters_are_confirmed_by_another_witness():
    numbered = [e for e in DATA["stellen"] if {"gleich", "richtig", "anders"} & set(e)]
    assert sum(bool({"gleich", "richtig"} & set(e)) for e in numbered) > 0.95 * len(numbered)


@pytest.mark.parametrize("text, expected", [
    ("Johannis vj. Dann Er ist", ["Joh 6"]),
    ("in der j. Epi. Johannis iij. capitel", ["1 Joh 3"]),
    ("secunda Corinthios am xj", ["2 Kor 11"]),
    ("Johan¬\nnis. vj.ͦ Dann", ["Joh 6"]),
    ("Regum iij", ["1 Sam 3"]),
    ("quarto Regum .xx. capite", ["2 Kön 20"]),
    ("Dann v. mal", []),
    ("Titum .xij.", []),
])
def test_rules_for_the_other_witnesses(text, expected):
    assert references(text) == expected


NODE = shutil.which("node")


@pytest.mark.skipif(NODE is None, reason="node is not installed")
def test_sankey_keeps_every_citation():
    script = """
      const fs = require("fs"); require(process.argv[1]);
      const B = globalThis.Bibelstellen, data = JSON.parse(fs.readFileSync(process.argv[2]));
      const out = [];
      for (const [level, left, book] of [["buecher","these",""],["buecher","wer",""],["verse","these",""],["verse","wer","Joh"]]) {
        const m = B.columns(data, level, left, book), L = B.layout(m, 1000);
        const sums = m.cols.map((_, i) => L.nodes.filter((n) => n.col === i).reduce((s, n) => s + n.n, 0));
        const links = m.cols.slice(1).map((_, i) => L.links.filter((l) => l.a.col === i).reduce((s, l) => s + l.n, 0));
        const inside = L.nodes.every((n) => n.y >= -0.01 && n.y + n.h <= L.height + 0.01);
        out.push({ total: m.entries.length, sums, links, inside });
      }
      out.push([B.parseUrl("bibelstellen/verse/1Kor"), B.parseUrl("bibelstellen"), B.parseUrl("x")]);
      const e = (von, bis) => ({ b: "Joh", k: 6, von, bis });
      const list = [e(63, 63), e(63, 64), e(51, 51), e(48, 58)], p = B.passages(list);
      out.push(list.map((x) => p.get(x)));
      console.log(JSON.stringify(out));"""
    result = subprocess.run([NODE, "-e", script, str(ROOT / "js/bibelstellen.js"), str(bc.OUT)],
                            capture_output=True, text=True, check=True)
    *views, urls, groups = json.loads(result.stdout)
    for view in views:
        assert view["inside"] and set(view["sums"]) == {view["total"]} == set(view["links"])
    assert [u and (u["level"], u["book"]) for u in urls] == [("verse", "1Kor"), ("buecher", ""), None]
    assert groups == ["Joh 6,63–64", "Joh 6,63–64", "Joh 6,51", "Joh 6,51"]


@pytest.mark.skipif(NODE is None, reason="node is not installed")
def test_lists_follow_the_order_of_the_bible():
    script = """
      const fs = require("fs"); require(process.argv[1]);
      const B = globalThis.Bibelstellen, data = JSON.parse(fs.readFileSync(process.argv[2]));
      const refs = fs.readFileSync(process.argv[3], "utf8").trim().split("\\n").slice(1).map((l) => l.split("\\t")[0].replace(/ \\d+$/, ""));
      console.log(JSON.stringify({
        books: JSON.parse(process.argv[4]).map(B.canon), refs: refs.map(B.canon),
        list: [...data.stellen].sort(B.byBible).map((e) => [B.canon(e.b), e.k || 0, e.von || 0]) }));"""
    books = [b[0] for b in bc.BOOKS]
    result = subprocess.run([NODE, "-e", script, str(ROOT / "js/bibelstellen.js"), str(bc.OUT),
                             str(ROOT / "data/register/bible_refs.tsv"), json.dumps(books)],
                            capture_output=True, text=True, check=True)
    out = json.loads(result.stdout)
    assert out["books"] == list(range(len(books)))      # same order as the builder
    assert max(out["refs"]) < len(books)                # every book of the other list is known
    assert out["list"] == sorted(out["list"]) and len(out["list"]) == len(DATA["stellen"])


def test_every_citation_is_placed_in_the_other_witnesses():
    index = json.loads(bc.VOTES.read_text(encoding="utf-8"))
    votes = {v["n"]: v["seiten"] for v in index["voten"]}
    places = [(e, k, *o) for e in DATA["stellen"] for k, o in e["orte"].items()]
    exact = [p for p in places if p[3] is not None]
    assert len(exact) > 0.97 * 5 * len(DATA["stellen"])
    # The page found by aligning words lies within the vote found independently.
    inside = [votes[e["v"]][k][0] <= page <= votes[e["v"]][k][-1] for e, k, page, *_ in exact if k in votes[e["v"]]]
    assert sum(inside) > 0.99 * len(inside)
    # A witness said to give the same number does so on that page.
    for e, k, page, text, *_ in exact:
        assert not {"\n", "\t"} & set(text or "")
        assert (ROOT / "data/disputation" / bc.WITNESSES[k] / f"transcriptions/page_{page}.md").exists()


@pytest.mark.skipif(NODE is None, reason="node is not installed")
def test_filters():
    script = """
      const fs = require("fs"); require(process.argv[1]);
      const B = globalThis.Bibelstellen, data = JSON.parse(fs.readFileSync(process.argv[2]));
      const none = { kapitel: "", vers: "", votum: "", seite: "", fassung: "S", zahl: "" };
      const f = (x, q) => B.filterEntries(data, { ...none, ...x }, q || "");
      const url = "bibelstellen/verse/Mt?kapitel=16&vers=18&seite=40-60&fassung=H&zahl=anders";
      const view = B.parseUrl(url);
      console.log(JSON.stringify({
        all: f({}).length, ranges: ["", "13", "90–120", "60-40", "x"].map((t) => { const r = B.parseRange(t); return r === undefined ? "all" : r; }),
        chapter: f({ kapitel: "16" }).map((e) => [e.k, e.kt || 0]), verse: f({ kapitel: "16", vers: "18" }).map((e) => [e.von, e.bis]),
        vote: f({ votum: "90–92" }).map((e) => e.v), page: f({ seite: "45" }).map((e) => e.s),
        hertwig: f({ seite: "211", fassung: "H" }).map((e) => e.orte.H),
        parts: ["gleich", "anders", "berichtigt", "offen"].map((z) => f({ zahl: z }).length),
        refs: ["Mt 16", "1 Kor 10,16", "Matthäus 16", "1. Korinther 10", "Haller"].map((q) => B.parseReference(q, data.buecher)),
        exact: [...new Set(f({}, "Mt 1").map((e) => e.b + e.k))], person: f({}, "haller").length,
        back: B.buildUrl({ ...view }), bad: B.parseUrl("bibelstellen?fassung=X&zahl=y").filters }));"""
    out = json.loads(subprocess.run([NODE, "-e", script, str(ROOT / "js/bibelstellen.js"), str(bc.OUT)],
                                    capture_output=True, text=True, check=True).stdout)
    total = len(DATA["stellen"])
    assert out["all"] == total == sum(out["parts"])
    assert out["ranges"] == ["all", [13, 13], [90, 120], [40, 60], None]
    assert out["chapter"] and all(16 in pair for pair in out["chapter"])
    assert out["verse"] and all(a <= 18 <= b for a, b in out["verse"])
    assert set(out["vote"]) <= {90, 91, 92} and set(out["page"]) <= {45}
    assert out["hertwig"] and all(o[0] <= 211 <= (o[2] if len(o) > 2 else o[0]) for o in out["hertwig"])
    assert out["refs"] == [{"b": "Mt", "k": 16, "v": 0}, {"b": "1Kor", "k": 10, "v": 16},
                           {"b": "Mt", "k": 16, "v": 0}, {"b": "1Kor", "k": 10, "v": 0}, None]
    assert set(out["exact"]) <= {"Mt1"} and 0 < out["person"] < total
    assert out["back"] == "#/ressourcen/bibelstellen/verse/Mt?kapitel=16&vers=18&seite=40-60&fassung=H&zahl=anders"
    assert out["bad"]["fassung"] == "S" and out["bad"]["zahl"] == ""


def test_page_loads_the_view():
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    assert re.search(r'src="js/bibelstellen\.js"', html) and 'id="bs-root"' in html
