#!/usr/bin/env python3
"""Tests for the lines of each vote and the references between votes."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import build_vote_references as build  # noqa: E402
from align_redaktionen import Word, page_lines  # noqa: E402
from build_redaktionen import WITNESSES, line_spans  # noqa: E402

INDEX = json.loads((ROOT / "data/comparison/redaktionen/index.json").read_text(encoding="utf-8"))["voten"]
LINES = json.loads((ROOT / "data/comparison/redaktionen/zeilen.json").read_text(encoding="utf-8"))
DATA = json.loads((ROOT / "data/register/vote_references.json").read_text(encoding="utf-8"))


def node(script: str):
    if not shutil.which("node"):
        pytest.skip("node is not installed")
    done = subprocess.run(["node", "-e", script], cwd=ROOT, capture_output=True, text=True, check=True)
    return json.loads(done.stdout)


def test_every_vote_has_its_lines_in_every_witness_that_has_it():
    for key in WITNESSES:
        spans = {s[0]: s for s in LINES[key]}
        assert set(spans) == {v["n"] for v in INDEX if key in v["seiten"]}
        for number, page, line, last_page, last_line in LINES[key]:
            assert (page, line) <= (last_page, last_line), (key, number)


def test_line_numbers_exist_on_the_page():
    for key, name in WITNESSES.items():
        pages = page_lines(name)
        for _, page, line, last_page, last_line in LINES[key]:
            assert line < len(pages[page]) and last_line < len(pages[last_page])


def word(page, line):
    return Word("a", "a", page, line, 0, 1)


def test_line_spans_close_small_gaps_only():
    ws = [word(1, i // 4) for i in range(40)]
    assert line_spans(ws, [(1, 0, 10, False), (2, 12, 40, False)]) == [[1, 1, 0, 1, 2], [2, 1, 3, 1, 9]]
    # Twelve words between two votes are a note of the scribe.
    assert line_spans(ws, [(1, 0, 8, False), (2, 20, 40, False)])[0] == [1, 1, 0, 1, 1]
    # A shared line belongs to the vote that begins on it.
    assert line_spans(ws, [(1, 0, 10, False), (2, 10, 40, False)]) == [[1, 1, 0, 1, 1], [2, 1, 2, 1, 9]]


def test_pages_that_are_no_part_of_the_vote():
    # Page 36 of the final redaction: pen trials in the middle of vote 7.
    assert {36, 398, 422, 520} <= set(LINES["fremd"]["S"]) and LINES["fremd"]["D"] == []
    assert sum(map(len, LINES["fremd"].values())) < 45
    # Short, but written.
    assert not {124, 225} & set(LINES["fremd"]["H"]) and 543 not in LINES["fremd"]["R"]


def test_table_is_sound():
    rows = build.read(build.TABLE)
    pairs = [(r["von"], r["auf"]) for r in rows if r["auf"]]
    assert len(pairs) == len(set(pairs))
    for row in rows:
        assert row["art"] in build.KINDS and row["sicher"] in "01" and row["beleg"] and row["was"]
        assert 1 <= int(row["von"]) <= len(INDEX)
        assert (1 <= int(row["auf"]) < int(row["von"])) if row["auf"] else row["ziel"]


def test_quotations_are_in_the_text():
    # A corrected transcription may lose a few; many lost means shifted votes.
    assert len(DATA["nicht_gefunden"]) <= len(DATA["verweise"]) * 0.03


def test_own_votes_have_the_same_speaker():
    wrong = [(e["von"], e["auf"]) for e in DATA["verweise"] if "auf" in e
             and (e["art"] == "eigen") != (INDEX[e["von"] - 1]["sprecher"] == INDEX[e["auf"] - 1]["sprecher"])]
    # Votes given by two persons together.
    assert wrong == [(56, 51), (276, 274)]


def test_margins_of_the_print():
    assert build.leaf_pages(1) == (17, 18) and build.leaf_pages(63) == (141, 142)
    for margin in DATA["rand"]:
        spans = [s for s in LINES["D"] if s[0] == margin["von"]]
        assert spans[0][1] <= margin["seite"] <= spans[0][3], margin
        assert all(margin["von"] not in there for _, there in margin["blatt"])


def test_readable_joins_broken_words():
    assert build.readable("Inge// fuͤrt vnd vnuͤberwindt // lich  ist") == "Ingefuͤrt vnd vnuͤberwindtlich ist"


def test_votes_of_a_page_in_the_viewer():
    out = node("""require('./js/voten.js'); const V = globalThis.Voten;
      const spans = [[1, 5, 3, 6, 1], [2, 6, 2, 6, 3], [3, 6, 5, 7, 0]];
      console.log(JSON.stringify([V.votesOfPage(spans, 6, 7), V.votesOfPage(spans, 5, 5), V.votesOfPage(spans, 8, 2),
        V.printLines('# Seite 120\\n\\n<div align="center">\\n\\n**Die erst**\\n</div>\\n\\nals er\\n'), V.sigil('a-v-1444'), V.sigil('druck-1701')]));""")
    assert out == [[1, 1, 2, 2, 0, 3, 3], [0, 0, 0, 1, 1], [0, 0], ["Die erst", "als er"], "C", ""]


def test_viewer_counts_the_lines_of_the_print_as_the_scripts_do():
    pages = page_lines(WITNESSES["D"])
    out = node("""require('./js/voten.js'); const fs = require('fs'), out = {};
      for (let p = 17; p < 490; p += 7) out[p] = globalThis.Voten.printLines(fs.readFileSync(
        `data/disputation/druck_1528/transcriptions/page_${p}.md`, 'utf8')).length;
      console.log(JSON.stringify(out));""")
    assert out == {p: len(pages.get(int(p), [])) for p in out}


def test_addresses_and_filters_of_the_overview():
    out = node("""require('./js/fuzzy_search.js'); require('./js/bibelstellen.js'); require('./js/voten.js'); require('./js/verweise.js');
      const R = globalThis.Verweise, votes = [['A', '1'], ['B', '1'], ['A', '2']].map(([sprecher, these]) => ({ sprecher, these }));
      const e = [{ von: 2, auf: 1, art: 'antwort', beleg: 'x', was: '' }, { von: 3, auf: 1, art: 'eigen', beleg: 'y', was: '' }, { von: 3, art: 'eigen', beleg: 'z', was: '' }];
      const f = (o) => R.filterEntries(e, { votum: '', von: '', auf: '', these: '', art: '', ...o }, '', votes, null).map((x) => e.indexOf(x));
      const address = '#/ressourcen/verweise/verweisend?votum=184&von=Johannes%20Buchstab&ordnung=anzahl&q=Messe';
      console.log(JSON.stringify([R.buildUrl(R.parseUrl(decodeURIComponent(address.slice(13)))) === address, R.parseUrl('bibelstellen'),
        R.parseUrl('verweise/rand').view, f({}), f({ von: 'A' }), f({ auf: 'A' }), f({ votum: '1-2' }), f({ these: '2', art: 'eigen' }), R.matrix(e, votes)]));""")
    assert out[:8] == [True, None, "rand", [0, 1, 2], [1, 2], [0, 1], [0, 1], [1, 2]]
    assert out[8] == {"names": ["A", "B"], "cells": [[1, 0], [1, 0]]}
