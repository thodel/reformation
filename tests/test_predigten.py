#!/usr/bin/env python3
"""Tests for the volume of sermons and its entries in the register."""
from __future__ import annotations
import csv, shutil, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build_person_register import add_sermons  # noqa: E402

PREDIGTEN = ROOT / "data" / "predigten"
REGISTER = ROOT / "data" / "register"


def rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


class SermonsTest(unittest.TestCase):
    def test_every_page_is_there_in_both_texts(self):
        for kind in ("transcriptions", "translations"):
            for page in range(1, 225):
                body = (PREDIGTEN / kind / f"page_{page}.md").read_text(encoding="utf-8")
                self.assertTrue(body.startswith(f"# Seite {page}\n"), f"{kind} {page}")
                self.assertTrue(body.split("\n", 1)[1].strip(), f"{kind} {page}")

    def test_sermons_follow_each_other(self):
        table = rows(PREDIGTEN / "predigten.tsv")
        self.assertEqual(len(table), 10)
        at = 2
        for r in table:
            self.assertEqual(int(r["von"]), at + 1, r["titel"])
            at = int(r["bis"])
        self.assertLessEqual(at, 224)

    def test_preachers_stand_in_the_register(self):
        register = {r["key"]: r for r in rows(REGISTER / "persons.tsv")}
        for r in rows(PREDIGTEN / "predigten.tsv"):
            self.assertIn("predigten:", register[r["key"]]["pages"], r["person"])

    def test_named_persons_are_on_their_page(self):
        import re
        flat = lambda t: re.sub(r"[\s=¬-]+", "", t)
        for r in rows(REGISTER / "predigten_personen.tsv"):
            body = (PREDIGTEN / "transcriptions" / f"page_{r['seite']}.md").read_text(encoding="utf-8")
            self.assertIn(flat(r["form"]), flat(body), f"{r['label']} S. {r['seite']}")

    def test_entering_twice_changes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp) / "persons.tsv"
            shutil.copy(REGISTER / "persons.tsv", copy)
            add_sermons(copy)
            self.assertEqual(copy.read_bytes(), (REGISTER / "persons.tsv").read_bytes())


if __name__ == "__main__":
    unittest.main(verbosity=2)
