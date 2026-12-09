"""Speaker roles in the harassment dashboard's Query A stay unknown when the evidence is not enough.

Runs the role CTEs (spk_ranked, side, agg) copied from SKILL.md on SQLite with made-up speakers.
SQLite stands in for Trino here; this checks the logic, not Trino syntax.
"""
import re
import sqlite3
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent / "ai-voice-cdp-harassment-dashboard" / "SKILL.md"


def role_ctes():
    text = SKILL.read_text(encoding="utf-8")
    m = re.search(r"(spk_ranked as \(.*?\n\)),\nhitc as \(", text, re.S)
    assert m, "role CTEs not found in SKILL.md"
    return m.group(1)


def run(speakers):
    """speakers: (recording_id, speaker_id, ms, rate, first_ms) rows of the spk CTE"""
    con = sqlite3.connect(":memory:")
    con.execute("create table spk (recording_id, speaker_id, ms, rate, first_ms)")
    con.executemany("insert into spk values (?, ?, ?, ?, ?)", speakers)
    sql = "with " + role_ctes() + " select s.recording_id, s.speaker_id, s.side, a.cust_ratio " \
          "from side s join agg a using (recording_id) order by 1, 2"
    return {(r, sp): (side, ratio) for r, sp, side, ratio in con.execute(sql)}


class SpeakerRoleTest(unittest.TestCase):
    def test_clear_staff_speaker_gives_known_roles(self):
        out = run([("r1", "A", 100, 0.5, 0), ("r1", "B", 300, 0.0, 10)])
        self.assertEqual(out[("r1", "A")], ("S", 0.75))
        self.assertEqual(out[("r1", "B")], ("C", 0.75))

    def test_one_speaker_stays_unknown(self):
        out = run([("r1", "A", 400, 0.4, 0)])
        self.assertEqual(out[("r1", "A")], ("U", None))

    def test_no_staff_phrases_stays_unknown(self):
        out = run([("r1", "A", 100, 0.0, 0), ("r1", "B", 300, 0.0, 10)])
        self.assertEqual({v for v in out.values()}, {("U", None)})

    def test_tie_at_the_top_stays_unknown_instead_of_using_speaking_order(self):
        out = run([("r1", "A", 100, 0.3, 0), ("r1", "B", 300, 0.3, 10), ("r1", "C", 50, 0.0, 20)])
        self.assertEqual({v for v in out.values()}, {("U", None)})

    def test_recordings_are_decided_separately(self):
        out = run([("r1", "A", 100, 0.5, 0), ("r1", "B", 100, 0.0, 10), ("r2", "A", 100, 0.0, 0)])
        self.assertEqual(out[("r1", "B")], ("C", 0.5))
        self.assertEqual(out[("r2", "A")], ("U", None))


if __name__ == "__main__":
    unittest.main()
