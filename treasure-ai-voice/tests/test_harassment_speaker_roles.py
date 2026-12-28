"""Speaker roles in the harassment dashboard stay unknown unless a verified mapping exists.

Runs the role CTEs (verified_role_values, role_map, side, agg) copied from references/cdp-procedure.md on SQLite
with synthetic speakers. Greeting phrases and speaking order are NOT evidence of roles.
SQLite stands in for Trino here; this checks the logic, not Trino syntax.
"""
import re
import sqlite3
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent / "ai-voice-harassment-dashboard" / "references" / "cdp-procedure.md"


def role_ctes():
    text = SKILL.read_text(encoding="utf-8")
    m = re.search(r"(verified_role_values\(recording_id, speaker_id, side\) as \(.*?\n\)),\n"
                  r"role_map as \(.*?\n\),\n"
                  r"side as \(.*?\n\),\n"
                  r"agg as \(.*?\n\)", text, re.S)
    assert m, "role CTEs not found in references/cdp-procedure.md"
    return m.group(0)


def run(speakers, mapping):
    """speakers: (recording_id, speaker_id, ms) rows of the spk CTE
    mapping: (recording_id, speaker_id, side) rows of the verified role mapping; side is S or C"""
    con = sqlite3.connect(":memory:")
    con.execute("create table spk (recording_id, speaker_id, ms)")
    con.executemany("insert into spk values (?, ?, ?)", speakers)
    if mapping:
        rows = ", ".join("(?, ?, ?)" for _ in mapping)
        mapping_cte = "verified_role_values(recording_id, speaker_id, side) as (values %s)" % rows
        params = [v for row in mapping for v in row]
    else:
        mapping_cte = "verified_role_values(recording_id, speaker_id, side) as (select null, null, null where 0)"
        params = []
    original = role_ctes()
    placeholder = "verified_role_values(recording_id, speaker_id, side) as (\n  values {verified_role_values}\n)"
    assert original.count(placeholder) == 1, "placeholder not found in references/cdp-procedure.md"
    cte = original.replace(placeholder, mapping_cte)
    sql = "with " + cte + " select s.recording_id, s.speaker_id, s.side, a.cust_ratio " \
          "from side s join agg a using (recording_id) order by 1, 2"
    return {(r, sp): (side, ratio) for r, sp, side, ratio in con.execute(sql, params)}


class SpeakerRoleTest(unittest.TestCase):
    def test_no_mapping_keeps_every_speaker_unknown(self):
        out = run([("r1", "A", 300), ("r1", "B", 100)], mapping=[])
        self.assertEqual({v for v in out.values()}, {("U", None)})

    def test_verified_two_sided_mapping_gives_known_roles_and_ratio(self):
        out = run([("r1", "A", 100), ("r1", "B", 300)],
                  mapping=[("r1", "A", "S"), ("r1", "B", "C")])
        self.assertEqual(out[("r1", "A")], ("S", 0.75))
        self.assertEqual(out[("r1", "B")], ("C", 0.75))

    def test_single_side_mapping_leaves_ratio_empty(self):
        out = run([("r1", "A", 100), ("r1", "B", 300)], mapping=[("r1", "A", "S")])
        self.assertEqual(out[("r1", "B")], ("U", None))
        self.assertEqual(out[("r1", "A")], ("S", None))

    def test_partial_mapping_keeps_unmapped_speaker_unknown_and_ratio_empty(self):
        out = run([("r1", "A", 100), ("r1", "B", 200), ("r1", "C", 100)],
                  mapping=[("r1", "A", "S"), ("r1", "B", "C")])
        self.assertEqual(out[("r1", "C")], ("U", None))
        self.assertEqual(out[("r1", "A")][1], None)

    def test_conflicting_mapping_for_one_speaker_is_ignored(self):
        out = run([("r1", "A", 100), ("r1", "B", 300)],
                  mapping=[("r1", "A", "S"), ("r1", "A", "C"), ("r1", "B", "C")])
        self.assertEqual(out[("r1", "A")], ("U", None))

    def test_mappings_are_per_recording(self):
        out = run([("r1", "A", 100), ("r1", "B", 300), ("r2", "A", 100)],
                  mapping=[("r1", "A", "S"), ("r1", "B", "C")])
        self.assertEqual(out[("r2", "A")], ("U", None))


if __name__ == "__main__":
    unittest.main()
