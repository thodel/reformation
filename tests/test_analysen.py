#!/usr/bin/env python3
"""Tests for the signatures of 1528 and the analyses of the votes."""
from __future__ import annotations
import csv, json, re, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_analysen as build  # noqa: E402
from align_redaktionen import WORD_RE, fold, page_lines, words  # noqa: E402
from build_redaktionen import WITNESSES  # noqa: E402

DATA = ROOT / "data" / "analyse"


def rows(name: str) -> list[dict[str, str]]:
    with (DATA / name).open(encoding="utf-8", newline="") as handle:
        table = list(csv.DictReader(handle, delimiter="\t", quoting=csv.QUOTE_NONE))
    assert all(None not in r and None not in r.values() for r in table), name
    return table


def pieces() -> dict[str, str]:
    out = {}
    for year in range(1528, 1533):
        for number, piece in json.loads((ROOT / f"data/akten/{year}.json").read_text(encoding="utf-8")).items():
            out[number] = " ".join(piece["p"])
    return out


class SignaturesTest(unittest.TestCase):
    def test_names_and_places_stand_in_the_source(self):
        source = pieces()["1465"]
        for r in rows("unterschriften.tsv"):
            for word in re.findall(r"[^\W\d_]{4,}", f"{r['name']} {r['ort']}"):
                self.assertIn(word, source, r["name"])

    def test_values(self):
        table = rows("unterschriften.tsv")
        self.assertEqual([r["id"] for r in table], [str(i) for i in range(1, len(table) + 1)])
        view = (ROOT / "js/unterschriften.js").read_text(encoding="utf-8")
        for r in table:
            self.assertIn(r["haltung"], "ztwgk")
            self.assertEqual(r["haltung"] == "t", bool(r["abgelehnt"]), r["name"])
            self.assertIn(f'{r["amtsgruppe"]}: "', view)
            if r["region"]:
                self.assertIn(f'"{r["region"]}"', view)
            self.assertEqual(bool(r["ort_heute"]), bool(r["lat"]), r["name"])
            if r["lat"]:
                self.assertTrue(45.8 < float(r["lat"]) < 48 and 6.5 < float(r["lon"]) < 10.2, r["ort_heute"])

    def test_traces_quote_their_source(self):
        names, akten = {r["id"]: r["name"] for r in rows("unterschriften.tsv")}, pieces()
        for t in rows("unterschriften_spuren.tsv"):
            self.assertEqual(names[t["id"]], t["name"])
            if t["quelle"] == "akten":
                for quote in re.findall("«(.*?)»", t["was"]):
                    self.assertIn(quote, akten[t["nummer"]], t["name"])
            else:
                self.assertRegex(t["nummer"], r"^person\d+$")


class VotesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.votes = json.loads(build.INDEX.read_text(encoding="utf-8"))["voten"]
        cls.result = json.loads(build.OUT.read_text(encoding="utf-8"))

    def test_result_is_fresh(self):
        self.assertEqual(self.result["stand"], build.state())

    def test_every_speaker_has_a_party(self):
        party = {r["sprecher"]: r["lager"] for r in rows("lager.tsv")}
        self.assertEqual(set(party), {v["sprecher"] for v in self.votes})
        self.assertLessEqual(set(party.values()), set(build.PARTIES))
        self.assertTrue(all(r["beleg"] for r in rows("lager.tsv")))

    def test_shares_add_up(self):
        words_ = sum(v["woerter"]["S"] for v in self.votes if v["sprecher"] != "An den Leser")
        shares = self.result["anteile"]
        self.assertEqual(sum(s["woerter"] for s in shares["redner"]), words_)
        self.assertEqual(sum(n for t in shares["thesen"] for k, n in t.items() if k != "these"), words_)

    def test_answers_look_back_and_never_to_oneself(self):
        for pair in self.result["antworten"]["paare"]:
            self.assertNotEqual(pair["von"], pair["auf"])
            for a, b in pair["stellen"]:
                self.assertGreater(a, b)
                self.assertEqual(self.votes[a - 1]["sprecher"], pair["von"])
                self.assertEqual(self.votes[b - 1]["sprecher"], pair["auf"])

    def test_lost_passages_stand_in_the_protocol_and_not_in_the_final_redaction(self):
        pages = {k: page_lines(WITNESSES[k]) for k in "SHC"}
        final = " ".join(w.key for w in words(pages["S"]))
        for r in rows("weggefallen.tsv"):
            page = int(r["seite"])
            text = " ".join(w.key for w in words({p: pages[r["zeuge"]][p] for p in (page, page + 1) if p in pages[r["zeuge"]]}))
            quote = " ".join(k for k in (fold(w) for w in WORD_RE.findall(r["wortlaut"])) if k)
            self.assertIn(quote, text, r["erklaerung"])
            self.assertNotIn(quote, final, r["erklaerung"])
            self.assertIn(int(r["seite_s"]), range(self.votes[int(r["votum"]) - 1]["seiten"]["S"][0], self.votes[int(r["votum"]) - 1]["seiten"]["S"][1] + 1))

    def test_permutation_exchanges_speakers(self):
        same = {name: [0.0, 0.1] for name in "abcdef"}
        seen, p = build.permutation(same, {"a", "b"}, 200)
        self.assertAlmostEqual(seen, 0)
        self.assertAlmostEqual(p, 1)
        apart = {**{f"o{i}": [-1.0] * 3 for i in range(6)}, **{f"n{i}": [1.0] * 3 for i in range(6)}}
        seen, p = build.permutation(apart, {f"o{i}" for i in range(6)}, 2000)
        self.assertAlmostEqual(seen, -2)
        self.assertLess(p, 0.02)


if __name__ == "__main__":
    unittest.main()
