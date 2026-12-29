#!/usr/bin/env python3
"""Tests for the comparison of running texts and the course of the pairs."""
from __future__ import annotations
import csv, json, sys, unittest
from collections import Counter
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import running_comparison as rc  # noqa: E402
from build_verlauf import JUDGEMENTS, key_of, tags  # noqa: E402

VERLAUF = ROOT / "data" / "comparison" / "verlauf"
JUDGED = {"erkennungsfehler", "schreibung", "paratext", "zusatz_im_satz", "auslassung_im_satz",
          "ersetzung", "umformulierung", "echter_inhalt", "unklar"}


class CleanLinesTest(unittest.TestCase):
    def test_running_heads_are_recognised(self):
        for line in ("Die vierdt Schlußred", "119 Die Erſte Schlußred", "xxvij", "304"):
            self.assertTrue(rc.is_head(line), line)

    def test_text_is_not_a_running_head(self):
        for line in ("die erste kilch hat das nit gehebt", "Berchtoldus Haller", "ist das wort Gottes"):
            self.assertFalse(rc.is_head(line), line)

    def test_signature_and_catchword_at_the_foot_are_dropped(self):
        pages = {1: ["eins zwey dry", "vier fünff", "Aa ij der"], 2: ["der herr sprach", "aber"]}
        self.assertEqual(rc.clean_lines(pages)[1], ["eins zwey dry", "vier fünff"])

    def test_last_line_of_text_stays(self):
        pages = {1: ["eins zwey dry", "sprach der herr"], 2: ["vnd aber"]}
        self.assertEqual(rc.clean_lines(pages)[1][-1], "sprach der herr")

    def test_marginal_notes_are_left_out(self):
        self.assertEqual(rc.clean_lines({1: ["ein wort hie", "## Marginalien", "Matth"]})[1], ["ein wort hie"])

    def test_pages_that_are_no_text(self):
        self.assertNotIn(70, {w.page for w in rc.text("druck_1528")})
        self.assertNotIn(1, {w.page for w in rc.text("a_v_1447_schlussredaktion")})


    def test_faults_of_the_digital_copies(self):
        pages = list(dict.fromkeys(w.page for w in rc.text("druck_1608_zuerich")))
        self.assertEqual([p for p in pages if 11 <= p <= 14], [11, 13, 12, 14])
        at = next(i for i, w in enumerate(rc.text("druck_1701")) if w.page == 68)
        self.assertTrue(rc.is_lost(rc.text("druck_1528")[:20], "druck_1701", at))
        self.assertFalse(rc.is_lost(rc.text("druck_1528")[:20], "druck_1701", at + 2000))


class CountingTest(unittest.TestCase):
    def test_gaps_of_the_reading_do_not_count(self):
        self.assertEqual(rc.similarity(Counter(same=80, form=10, only_a=10, gap=900)), 0.9)

    def test_nothing_in_common_is_no_value(self):
        self.assertIsNone(rc.similarity(Counter(gap=5)))

    def test_pages_add_up_to_the_whole(self):
        stretches = rc.compare("druck_1608_bern", "druck_1608_zuerich")
        whole = rc.count(stretches)
        by_page = sum((rc.count(s) for s in rc.by_page("druck_1608_bern", stretches).values()), Counter())
        self.assertEqual(whole, by_page)
        # Two copies of one edition: what is left is the noise of the reading.
        self.assertGreater(rc.similarity(whole), 0.99)


class PublishedCourseTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pairs = {f.stem: json.loads(f.read_text(encoding="utf-8")) for f in VERLAUF.glob("*__*.json")}
        with JUDGEMENTS.open(encoding="utf-8", newline="") as fh:
            cls.rows = list(csv.DictReader(fh, delimiter="\t", quoting=csv.QUOTE_NONE))

    def test_all_pairs(self):
        self.assertEqual(len(self.pairs), 45)

    def test_columns_add_up_to_the_counts(self):
        for name, d in self.pairs.items():
            for kind in rc.KINDS:
                at = d["columns"].index(kind)
                self.assertEqual(sum(row[at] for row in d["pages"]), d["counts"][kind], f"{name} {kind}")

    def test_similarity_follows_from_the_counts(self):
        matrix = json.loads((ROOT / "data/comparison/similarity_matrix.json").read_text(encoding="utf-8"))
        for name, d in self.pairs.items():
            self.assertAlmostEqual(d["similarity"], rc.similarity(Counter(d["counts"])), places=3, msg=name)
        self.assertEqual(len(matrix["witnesses"]), 10)

    def test_judgements_are_known_and_unique(self):
        self.assertTrue({r["urteil"] for r in self.rows} <= JUDGED)
        keys = [(r["paar"], key_of(r["a"], r["b"])) for r in self.rows]
        self.assertEqual(len(keys), len(set(keys)))

    def test_judgements_reach_their_places(self):
        """A text may change and leave some judgement behind, but not most of them."""
        for pair in {r["paar"] for r in self.rows}:
            real = [p for p in self.pairs[pair]["places"] if p["k"] != "gap"]
            self.assertGreater(sum("u" in p for p in real) / len(real), 0.8, pair)

    def test_negation_is_a_feature(self):
        self.assertIn("verneinung", tags(["das", "ist", "nit", "war"], ["das", "ist", "war"]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
