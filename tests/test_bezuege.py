#!/usr/bin/env python3
"""Tests for the links to the Rechtsquellen, the Abschiede and other registers."""
from __future__ import annotations
import csv, difflib, re, shutil, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build_parallelstellen import MIN_RUNS, WITNESSES, compare, runs  # noqa: E402
from build_person_register import add_participants  # noqa: E402

BEZUEGE, REGISTER = ROOT / "data" / "bezuege", ROOT / "data" / "register"


def rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as fh:
        table = list(csv.DictReader(fh, delimiter="\t", quoting=csv.QUOTE_NONE))
    assert all(None not in r and None not in r.values() for r in table), path
    return table


def theses(value: str) -> list[int]:
    out: list[int] = []
    for part in filter(None, value.split(",")):
        a, _, b = part.partition("-")
        out += range(int(a), int(b or a) + 1)
    return out


def page_file(place: str) -> Path:
    witness, page = place.strip().split(":")
    return WITNESSES[witness] / "transcriptions" / f"page_{page}.md"


class RechtsquellenTest(unittest.TestCase):
    def test_pieces_are_complete_and_point_to_their_volume(self):
        table = rows(BEZUEGE / "rechtsquellen.tsv")
        self.assertEqual(len({r["id"] for r in table}), len(table))
        phases = set(re.findall(r"^    (\w+): \"", (ROOT / "js/bezuege.js").read_text(encoding="utf-8"), re.M)) \
            | set(re.findall(r"(\w+): \"[A-Z]", (ROOT / "js/bezuege.js").read_text(encoding="utf-8")))
        for r in table:
            volume = re.sub(r"[ /]", "_", r["band"])
            self.assertIn(r["phase"], phases, r["id"])
            self.assertRegex(r["datum"], r"^\d{4}(-\d\d-\d\d)?$", r["id"])
            self.assertTrue(r["url"].endswith(f"/v/{volume}/d/{r['nummer']}.html"), r["id"])
            self.assertTrue(r["url_online"].endswith(f"/online/{volume}/index.html#p_{r['seite']}"), r["id"])
            self.assertLessEqual(len(r["zitat"].split()), 60, r["id"])  # short quotations only
            self.assertTrue(set(theses(r["thesen"])) <= set(range(1, 11)), r["id"])
            for place in filter(None, r["hier"].split(";")):
                self.assertTrue(page_file(place).is_file(), place)

    def test_each_part_is_in_order_of_time(self):
        last: dict[str, str] = {}
        for r in rows(BEZUEGE / "rechtsquellen.tsv"):
            self.assertGreaterEqual(r["datum"], last.get(r["phase"], ""), r["id"])
            last[r["phase"]] = r["datum"]

    def test_echo_of_the_fifth_thesis_is_in_the_print(self):
        # Letters only; the recognised text confuses a few of them.
        letters = lambda t: re.sub(r"[\W\d_]", "", t).lower()  # noqa: E731
        page = letters(page_file("druck_1528:7").read_text(encoding="utf-8"))
        for r in rows(BEZUEGE / "rechtsquellen.tsv"):
            echo = letters(r["anklang"])
            same = sum(m.size for m in difflib.SequenceMatcher(None, echo, page, autojunk=False).get_matching_blocks())
            self.assertGreaterEqual(same, 0.9 * len(echo), r["id"])

    def test_mandate(self):
        for r in rows(BEZUEGE / "reformationsmandat.tsv"):
            self.assertTrue(theses(r["thesen"]), r["artikel"])
            self.assertTrue(339 <= int(r["seite"]) <= 346, r["artikel"])


class ParallelstellenTest(unittest.TestCase):
    def test_table(self):
        table = rows(BEZUEGE / "parallelstellen.tsv")
        for r in table:
            self.assertTrue(page_file(f"{r['witness']}:{r['seite']}").is_file(), r)
            self.assertGreaterEqual(int(r["laeufe"]), MIN_RUNS)
        found = {(r["witness"], r["seite"], r["nummer"], r["seite_dort"]) for r in table}
        self.assertIn(("druck_1528", "7", "487", "1188"), found)
        self.assertIn(("druck_1608_zuerich", "579", "25a", "493"), found)

    def test_a_page_finds_its_own_text(self):
        text = page_file("druck_1528:105").read_text(encoding="utf-8")
        piece = {"werk": "W", "nummer": "1", "seite_dort": "9", "url": "u", "text": text}
        self.assertIn(("druck_1528", 105, len(runs(text))),
                      [(r["witness"], r["seite"], r["laeufe"]) for r in compare([piece])])


class PersonenTest(unittest.TestCase):
    def test_participants_stand_in_the_register(self):
        register = {r["key"]: r for r in csv.DictReader((REGISTER / "persons.tsv").open(encoding="utf-8", newline=""), delimiter="\t")}
        for r in rows(REGISTER / "beteiligte.tsv"):
            self.assertIn(r["key"], register)
            if r["hls_id"]:
                self.assertEqual(register[r["key"]]["hls_id"], r["hls_id"])
            if r["hier"]:
                self.assertTrue(page_file(r["hier"]).is_file(), r["key"])

    def test_register_has_one_line_per_person(self):
        with (REGISTER / "persons.tsv").open(encoding="utf-8", newline="") as fh:
            people = list(csv.DictReader(fh, delimiter="\t"))
        lines = (REGISTER / "persons.tsv").read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), len(people) + 1)  # the website splits at line ends

    def test_links_name_someone_the_register_knows(self):
        register = csv.DictReader((REGISTER / "persons.tsv").open(encoding="utf-8", newline=""), delimiter="\t")
        names = {r["hls_title"] for r in register} | {r["name"] for r in rows(REGISTER / "beteiligte.tsv")}
        for r in rows(REGISTER / "personen_verweise.tsv"):
            self.assertIn(r["name"], names)
            self.assertIn(r["quelle"], ("ssrq", "bullinger", "index"))
            self.assertIn(r["sicher"], ("ja", "nein"))
            self.assertTrue(r["url"].startswith("https://") and r["url"].endswith(r["ziel"]), r["url"])

    def test_entering_twice_changes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            table = Path(tmp) / "persons.tsv"
            shutil.copy(REGISTER / "persons.tsv", table)
            before = table.read_bytes()
            add_participants(table)
            self.assertEqual(table.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
