#!/usr/bin/env python3
"""Tests for transcript selection.

Most of the regressions these cover do not exist in the current Transkribus
data, so without them the selection rule would only be exercised by data that
cannot fail. The exception is the reopened page: A V 1447, pages 3, 5 and 148
were saved again by a person after they had been set to DONE.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from sync_disputation_transkribus import (  # noqa: E402
    DEFAULT_STATUS_PREFERENCE,
    pick_latest_transcript,
    status_rank,
)

PREF = DEFAULT_STATUS_PREFERENCE


HTR = "TrHtr recognition 2.50.0 - Model: 265149"
READING = "agentic_historian reading lesung-1"


def ts(ts_id, status, timestamp, lines=10, chars=100, tool=None):
    """A version as fulldoc lists it; without ``tool`` it is a person's save."""
    return {
        "toolName": tool,
        "tsId": ts_id,
        "status": status,
        "timestamp": timestamp,
        "nrOfTranscribedLines": lines,
        "nrOfCharsInLines": chars,
    }


def page(*transcripts):
    return {"tsList": {"transcripts": list(transcripts)}}


class StatusRankTest(unittest.TestCase):
    def test_orders_by_preference(self):
        ranks = [status_rank(s, PREF) for s in PREF]
        self.assertEqual(ranks, sorted(ranks, reverse=True))

    def test_unknown_status_ranks_below_everything(self):
        self.assertLess(status_rank("SOMETHING_ELSE", PREF), status_rank("NEW", PREF))

    def test_is_case_insensitive(self):
        self.assertEqual(status_rank("done", PREF), status_rank("DONE", PREF))


class PickLatestTranscriptTest(unittest.TestCase):
    def test_returns_none_without_transcripts(self):
        self.assertIsNone(pick_latest_transcript(page(), PREF))
        self.assertIsNone(pick_latest_transcript({}, PREF))

    def test_prefers_newer_transcript_at_equal_status(self):
        old = ts(1, "IN_PROGRESS", 1000)
        new = ts(2, "IN_PROGRESS", 2000)
        self.assertEqual(pick_latest_transcript(page(old, new), PREF)["tsId"], 2)

    def test_resegmentation_does_not_supersede_reviewed_work(self):
        """A NEW transcript written after a DONE one must not win on recency."""
        done = ts(1, "DONE", 1000)
        resegmented = ts(2, "NEW", 5000, lines=0, chars=0)
        self.assertEqual(pick_latest_transcript(page(done, resegmented), PREF)["tsId"], 1)

    def test_later_machine_version_does_not_supersede_done(self):
        done = ts(1, "DONE", 1000)
        for tool in (HTR, READING, "PyLaia decoding 2.43.0", "agentic_historian ruemlang"):
            later = ts(2, "IN_PROGRESS", 5000, tool=tool)
            self.assertEqual(pick_latest_transcript(page(done, later), PREF)["tsId"], 1, tool)

    def test_a_person_reopening_a_page_supersedes_done(self):
        done = ts(1, "DONE", 1000)
        for tool in (None, "", "agentic_historian korrektur tei"):
            again = ts(2, "IN_PROGRESS", 5000, tool=tool)
            self.assertEqual(pick_latest_transcript(page(done, again), PREF)["tsId"], 2, tool)

    def test_after_reopening_the_newest_version_counts(self):
        """A V 1447, p. 3: DONE in March, saved again in November, read again in December."""
        done = ts(1, "DONE", 1000)
        again = ts(2, "IN_PROGRESS", 5000)
        reading = ts(3, "IN_PROGRESS", 9000, tool=READING)
        self.assertEqual(pick_latest_transcript(page(done, again, reading), PREF)["tsId"], 3)

    def test_done_again_after_reopening_holds_against_machines(self):
        versions = [ts(1, "DONE", 1000), ts(2, "IN_PROGRESS", 5000), ts(3, "DONE", 6000),
                    ts(4, "IN_PROGRESS", 9000, tool=HTR)]
        self.assertEqual(pick_latest_transcript(page(*versions), PREF)["tsId"], 3)

    def test_a_person_saving_an_empty_page_reopens_nothing(self):
        done = ts(1, "DONE", 1000)
        emptied = ts(2, "IN_PROGRESS", 5000, lines=0, chars=0)
        self.assertEqual(pick_latest_transcript(page(done, emptied), PREF)["tsId"], 1)

    def test_newest_done_wins_among_several_done(self):
        chosen = pick_latest_transcript(
            page(ts(1, "DONE", 1000), ts(2, "DONE", 3000), ts(3, "IN_PROGRESS", 9000, tool=HTR)), PREF
        )
        self.assertEqual(chosen["tsId"], 2)

    def test_empty_transcript_never_beats_one_with_text(self):
        with_text = ts(1, "IN_PROGRESS", 1000, lines=40)
        empty = ts(2, "DONE", 2000, lines=0, chars=0)
        self.assertEqual(pick_latest_transcript(page(with_text, empty), PREF)["tsId"], 1)

    def test_falls_back_to_empty_when_page_has_nothing_else(self):
        only = ts(1, "NEW", 1000, lines=0, chars=0)
        self.assertEqual(pick_latest_transcript(page(only), PREF)["tsId"], 1)

    def test_empty_preference_uses_the_default_order(self):
        done = ts(1, "DONE", 1000)
        later = ts(2, "IN_PROGRESS", 5000, tool=HTR)
        self.assertEqual(pick_latest_transcript(page(done, later), [])["tsId"], 1)

    def test_custom_preference_is_respected(self):
        """A project that trusts recency over status can invert the ranking."""
        done = ts(1, "DONE", 1000)
        later = ts(2, "IN_PROGRESS", 5000, tool=HTR)
        flat = ["DONE", "IN_PROGRESS"]
        self.assertEqual(pick_latest_transcript(page(done, later), flat)["tsId"], 1)
        inverted = ["IN_PROGRESS", "DONE"]
        self.assertEqual(pick_latest_transcript(page(done, later), inverted)["tsId"], 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
