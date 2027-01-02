#!/usr/bin/env python3
"""Tests for the Bible profiles of the speakers and the chapters both sides claimed."""
from __future__ import annotations
import json, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_bibelprofile as build  # noqa: E402
from build_analysen import DATA, table  # noqa: E402
from build_bible_citations import BOOKS  # noqa: E402

CITATIONS = json.loads(build.CITATIONS.read_text(encoding="utf-8"))["stellen"]
PARTY = {r["sprecher"]: r["lager"] for r in table(DATA / "lager.tsv")}


class ProfilesTest(unittest.TestCase):
    def test_every_book_has_one_group(self):
        listed = [b for g in build.GROUPS for b in g[2].split()]
        self.assertEqual(len(listed), len(set(listed)))
        self.assertEqual(set(listed), {b[0] for b in BOOKS})

    def test_expected_leaves_out_the_speaker(self):
        a, b = [0] * len(build.KEYS), [0] * len(build.KEYS)
        a[0], b[0], b[1] = 4, 1, 3
        found = build.compare({"1": [("A", a), ("B", b)], "2": [("A", a)]}, ["A"])
        self.assertEqual(found["A"][0][:2], [8, 0])
        self.assertEqual(found["A"][1][:2], [1 + 4, 3])  # thesis 1 as B cites, thesis 2 alone

    def test_profiles_add_up(self):
        found = build.build(rounds=20)
        self.assertEqual(sum(found["alle"]), len(CITATIONS))
        self.assertEqual(sum(r["nennungen"] for r in found["redner"]) + found["uebrige"]["nennungen"], len(CITATIONS))
        for r in found["redner"]:
            self.assertEqual(sum(r["gruppen"]), r["nennungen"])
            self.assertAlmostEqual(sum(r["erwartet"]), r["nennungen"], delta=0.5)
            self.assertLessEqual(r["voten_mit"], r["voten"])
        self.assertEqual(sum(sum(c[2:]) for c in found["kapitel"]), sum(1 for e in CITATIONS if e.get("k")))

    def test_bucer_and_paul_even_with_hebrews(self):
        # The page says so; if a new reading changes it, the sentence has to go.
        speakers = json.loads(build.OUT.read_text(encoding="utf-8"))["redner"]
        names = [r["name"] for r in speakers]
        paul = build.KEYS.index("paulus")
        self.assertIn(paul, next(r for r in speakers if r["name"] == "Martin Bucer")["fest"])
        grouped = build.bundles(CITATIONS, {**build.GROUP_OF, "Hebr": paul})
        seen, expected = build.compare(grouped, names)["Martin Bucer"]
        self.assertGreater(seen[paul], 1.5 * expected[paul])
        self.assertLess(build.chance(grouped, names, 1000)["Martin Bucer"][paul], 0.01)

    def test_readings_rest_on_the_votes(self):
        rows = table(DATA / "bibelstellen_streit.tsv")
        self.assertTrue(all(None not in r and None not in r.values() for r in rows))
        for r in rows:
            speakers = set()
            for n in map(int, r["voten"].split()):
                hits = [e for e in CITATIONS if e["v"] == n and e["b"] == r["buch"] and e.get("k") == int(r["kapitel"])]
                self.assertTrue(hits, f"{r['buch']} {r['kapitel']}: Votum {n}")
                speakers |= {e["wer"] for e in hits}
            for column, parties in (("reformiert", {"reformiert"}), ("gegenseite", {"altglaeubig", "gegen4"})):
                named = {s for s in PARTY if s.split()[-1] in r[column]} & speakers
                self.assertTrue(named, f"{r['buch']} {r['kapitel']}: {column}")
                self.assertLessEqual({PARTY[s] for s in named}, parties)
            self.assertEqual(speakers, {s for s in speakers if s.split()[-1] in r["reformiert"] + r["gegenseite"]})


if __name__ == "__main__":
    unittest.main()
