#!/usr/bin/env python3
"""Tests for the word view of the witness comparison."""
from __future__ import annotations
import json, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import compare_witnesses as cw  # noqa: E402

OPS = {"equal", "form", "replace", "delete", "insert", "moved", "gap"}


class PublishedPairsTest(unittest.TestCase):
    """The published files agree with the method and with the texts they show."""

    @classmethod
    def setUpClass(cls):
        cls.dirs = sorted(d for d in cw.OUT_DIR.glob("*__*") if d.is_dir())

    def test_curated_pairs_are_there(self):
        self.assertEqual(len(self.dirs), 10)

    def test_every_index_carries_the_current_method(self):
        for d in self.dirs:
            index = json.loads((d / "index.json").read_text(encoding="utf-8"))
            self.assertEqual(index["method"], cw.METHOD, d.name)

    def test_units_name_existing_files_and_known_operations(self):
        for d in self.dirs:
            index = json.loads((d / "index.json").read_text(encoding="utf-8"))
            for unit in index["units"][::40]:
                body = json.loads(next(d.glob(f"unit_*{unit['unit']}.json")).read_text(encoding="utf-8"))
                self.assertTrue({s["op"] for s in body["fine"]["segments"]} <= OPS, d.name)

    def test_repeated_page_of_the_1528_print_is_left_out(self):
        for d in self.dirs:
            if d.name.startswith("druck_1528__"):
                index = json.loads((d / "index.json").read_text(encoding="utf-8"))
                self.assertNotIn(70, [u["pages"]["druck_1528"][0] for u in index["units"]], d.name)


if __name__ == "__main__":
    unittest.main(verbosity=2)
