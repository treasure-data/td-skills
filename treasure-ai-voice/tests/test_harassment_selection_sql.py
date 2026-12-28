"""Execute the harassment dashboard's selection, Query 0, and Query A SQL on synthetic SQLite data.

The SQL is read from the markers in references/cdp-procedure.md and references/recording-selection.md, so the test
runs the documented text, not a copy. Trino-only functions are replaced by SQLite stand-ins, and
ordered/distinct aggregates are replaced by equivalent custom aggregates. This checks the logic and
the scope gate, NOT Trino syntax, Trino functions, or permissions.
"""
import datetime
import re
import sqlite3
import unittest
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent / "ai-voice-harassment-dashboard"
SKILL = SKILL_DIR / "references" / "cdp-procedure.md"
SELECTION = SKILL_DIR / "references" / "recording-selection.md"
LEXICON = SKILL_DIR / "references" / "lexicon.sql"

BASE = 1793500000
PERIOD_START = BASE
PERIOD_END = BASE + 10000


def block(path, name):
    m = re.search(r"<!-- sql:%s -->\s*```sql\n(.*?)\n```" % re.escape(name),
                  path.read_text(encoding="utf-8"), re.S)
    assert m, "missing sql block: %s" % name
    return m.group(1)


def lexicon_cte():
    text = LEXICON.read_text(encoding="utf-8")
    body = text[text.index("lexicon as ("):].rstrip()
    body = body.replace("lexicon as (\n  select category, pattern from (values",
                        "lexicon(category, pattern) as (values", 1)
    body = body.replace("  ) as t(category, pattern)\n)", ")", 1)
    assert "as t(category" not in body, "lexicon adaptation failed"
    return body


class OrderedJoin:
    def __init__(self):
        self.items = []
        self.sep = "\n"

    def step(self, value, order, sep):
        self.items.append((order, value))
        self.sep = sep

    def finalize(self):
        return self.sep.join(v for _, v in sorted(self.items, key=lambda x: x[0]))


class DistinctJoin:
    def __init__(self):
        self.items = []
        self.sep = ","

    def step(self, value, sep):
        if value is not None and value not in self.items:
            self.items.append(value)
        self.sep = sep

    def finalize(self):
        return self.sep.join(self.items) if self.items else None


def sql_text(name, sql):
    return sql.replace(name, name)


def make_db():
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.create_function("td_time_range", 3, lambda v, s, e: int(s <= v < e))
    db.create_function("strpos", 2, lambda text, pattern: (text or "").find(pattern) + 1)
    db.create_function("chr", 1, lambda n: chr(n))
    db.create_function("greatest", 2, max)
    # Trino's lpad truncates a longer string to the given size; mirror that here.
    db.create_function("lpad", 3, lambda s, n, pad: str(s).rjust(n, pad)[:n])
    db.create_function("from_unixtime", 2, lambda t, tz: datetime.datetime.fromtimestamp(t).strftime("%Y-%m-%d %H:%M:%S"))
    db.create_function("date_format", 2, lambda s, fmt: (s or "")[:10] if fmt == "%Y-%m-%d" else (s or "")[11:16])
    db.create_aggregate("ordered_join", 3, OrderedJoin)
    db.create_aggregate("distinct_join", 2, DistinctJoin)
    db.executescript("""
        create table recordings (
          organization_id text, unique_id text, id text, time integer, duration_seconds integer,
          status text, updated_at integer, user_name text, user_email text, inferred_name text);
        create table transcript_segments (
          organization_id text, unique_id text, recording_id text, time integer, updated_at integer,
          segment_index integer, speaker_id text, start_ms integer, end_ms integer, text text);
    """)
    return db


def add_recording(db, org, rid, when, duration, status="COMPLETED", updated=2, user="Recorder A"):
    db.execute("insert into recordings values (?,?,?,?,?,?,?,?,?,?)",
               (org, "u-" + org + "-" + rid, rid, when, duration, status, updated,
                user, "person@example.com", "Title " + rid))


def add_segment(db, org, rid, rec_time, index, start_s, end_s, speaker, text, updated=2, unique=None):
    db.execute("insert into transcript_segments values (?,?,?,?,?,?,?,?,?,?)",
               (org, unique or "s-%s-%s-%s" % (org, rid, index), rid, rec_time + start_s, updated,
                index, speaker, start_s * 1000, end_s * 1000, text))


def render(sql, **values):
    return sql.format_map(values)


class HarassmentSelectionSQLTest(unittest.TestCase):
    def setUp(self):
        self.db = make_db()
        self.addCleanup(self.db.close)
        # Organization A: r1 has a lexicon hit and no role mapping; a stale tail from an older batch.
        add_recording(self.db, "org-a", "r1", BASE + 100, 1000, updated=2)
        add_segment(self.db, "org-a", "r1", BASE + 100, 0, 0, 60, "S1", "ふざけるな", updated=2)
        add_segment(self.db, "org-a", "r1", BASE + 100, 1, 60, 120, "S2", "お客様、落ち着いてください", updated=2)
        add_segment(self.db, "org-a", "r1", BASE + 100, 2, 120, 180, "S1", "もう一回説明して", updated=2)
        add_segment(self.db, "org-a", "r1", BASE + 100, 9, 500, 510, "S1", "OLD_TAIL 土下座しろ",
                    updated=1, unique="stale-r1-9")
        # r2 failed: confirmed but not judged.
        add_recording(self.db, "org-a", "r2", BASE + 200, 600, status="FAILED", updated=1)
        add_segment(self.db, "org-a", "r2", BASE + 200, 0, 0, 60, "S1", "ふざけるな FAILED_CONTENT", updated=1)
        # r3 has a verified mapping and a customer talk ratio of 0.76 over 1000 seconds.
        add_recording(self.db, "org-a", "r3", BASE + 300, 1000, updated=1)
        add_segment(self.db, "org-a", "r3", BASE + 300, 0, 0, 240, "A", "恐れ入ります", updated=1)
        add_segment(self.db, "org-a", "r3", BASE + 300, 1, 240, 1000, "B", "説明が違います", updated=1)
        # r4 exists but is not confirmed; it contains a hit that must never appear.
        add_recording(self.db, "org-a", "r4", BASE + 400, 1000, updated=1)
        add_segment(self.db, "org-a", "r4", BASE + 400, 0, 0, 60, "S1", "ふざけるな PRIVATE_UNCONFIRMED", updated=1)
        # Another organization with the same recording ID.
        add_recording(self.db, "org-b", "r1", BASE + 100, 1000, updated=2, user="Other Recorder")
        add_segment(self.db, "org-b", "r1", BASE + 100, 0, 0, 60, "S1", "PRIVATE_OTHER_ORG ふざけるな", updated=2)
        self.db.commit()

        self.confirmed = [
            ("org-a", "r1", BASE + 100, 1000, 2, "COMPLETED"),
            ("org-a", "r2", BASE + 200, 600, 1, "FAILED"),
            ("org-a", "r3", BASE + 300, 1000, 1, "COMPLETED"),
        ]
        self.mapping = [("r3", "A", "S"), ("r3", "B", "C")]

    def values_rows(self, rows, render_row):
        return ",\n  ".join(render_row(r) for r in rows)

    def selection_cte(self, confirmed=None):
        """The shared selection CTEs (confirmed, metadata_ranked, selected), without the leading WITH."""
        confirmed = self.confirmed if confirmed is None else confirmed
        body = block(SELECTION, "selection")
        assert body.startswith("with ")
        confirmed_rows = self.values_rows(confirmed, lambda r: "('%s', '%s', %d, %d, %d, '%s')" % r)
        return render(body[len("with "):], database="main", organization_id="org-a",
                      period_start_epoch=PERIOD_START, period_end_epoch=PERIOD_END,
                      confirmed_recording_values=confirmed_rows)

    def selection_sql(self, confirmed=None):
        """Standalone statement prefix: WITH + selection CTEs; append a SELECT over `selected`."""
        return "with " + self.selection_cte(confirmed) + "\n"

    def candidate_sql(self, confirmed=None, mapping=None):
        selection = "with " + self.selection_cte(confirmed)
        mapping = self.mapping if mapping is None else mapping
        rows = self.values_rows(mapping, lambda r: "('%s', '%s', '%s')" % r)
        if not rows:
            rows = "(cast(null as varchar), cast(null as varchar), cast(null as varchar))"
        cand = block(SKILL, "candidates")
        cand = render(cand, database="main", organization_id="org-a",
                      period_start_epoch=PERIOD_START, period_end_epoch=PERIOD_END,
                      segment_end_epoch=BASE + 10001, tz="Asia/Tokyo",
                      verified_role_values=rows)
        # SQLite stand-ins for the ordered and distinct aggregates in the excerpt and hit categories.
        cand = cand.replace("array_join(array_agg(", "ordered_join(", 1)
        cand = cand.replace(" order by start_ms, seg_id), chr(10)) as excerpt", ", start_ms, chr(10)) as excerpt", 1)
        cand = cand.replace("array_join(array_distinct(array_agg(category)), ',')", "distinct_join(category, ',')", 1)
        assert "array_agg" not in cand and "array_join" not in cand
        return selection + ",\n" + lexicon_cte() + ",\n" + cand

    def test_preview_reads_metadata_columns_only(self):
        sql = render(block(SELECTION, "preview"), database="main", organization_id="org-a",
                     period_start_epoch=PERIOD_START, period_end_epoch=PERIOD_END,
                     metadata_filter="1 = 1")
        for forbidden in ("inferred_name", "transcription", "summary", "action", "text"):
            self.assertNotIn(forbidden, sql.lower().replace("user_name", "").replace("user_email", ""))
        rows = [dict(r) for r in self.db.execute(sql).fetchall()]
        self.assertEqual({r["id"] for r in rows}, {"r1", "r2", "r3", "r4"})
        self.assertTrue(all(r["organization_id"] == "org-a" for r in rows))

    def test_query_zero_counts_only_confirmed_keys(self):
        sql = self.selection_sql() + "select status, count(*) as n from selected group by 1 order by 1"
        counts = {r["status"]: r["n"] for r in self.db.execute(sql).fetchall()}
        self.assertEqual(counts, {"COMPLETED": 2, "FAILED": 1})

    def test_candidates_are_confirmed_completed_and_same_organization_only(self):
        rows = [dict(r) for r in self.db.execute(self.candidate_sql()).fetchall()]
        ids = {r["recording_id"] for r in rows}
        self.assertEqual(ids, {"r1", "r3"})
        text = str(rows)
        self.assertNotIn("PRIVATE", text)

    def test_unverified_roles_stay_unknown_and_are_labelled_unknown(self):
        rows = {r["recording_id"]: dict(r) for r in self.db.execute(
            self.candidate_sql(mapping=[])).fetchall()}
        self.assertEqual(rows["r1"]["speaker_roles"], "unknown")
        self.assertIsNone(rows["r1"]["cust_ratio"])
        self.assertIn("不明: ふざけるな", rows["r1"]["excerpt"])
        self.assertNotIn("顧客側", rows["r1"]["excerpt"])
        self.assertNotIn("対応者側", rows["r1"]["excerpt"])

    def test_verified_mapping_gives_known_roles_and_ratio(self):
        rows = {r["recording_id"]: dict(r) for r in self.db.execute(self.candidate_sql()).fetchall()}
        self.assertEqual(rows["r3"]["speaker_roles"], "known")
        self.assertAlmostEqual(rows["r3"]["cust_ratio"], 0.76, places=2)
        self.assertIn("顧客側: 説明が違います", rows["r3"]["excerpt"])
        self.assertIn("対応者側: 恐れ入ります", rows["r3"]["excerpt"])

    def test_long_call_dominated_by_one_unmapped_speaker_is_a_candidate(self):
        # r5: two unmapped speakers, no lexicon hit, 1000 s, one speaker talks 80%.
        add_recording(self.db, "org-a", "r5", BASE + 500, 1000, updated=1)
        add_segment(self.db, "org-a", "r5", BASE + 500, 0, 0, 800, "S1", "保証の期間をもう一度最初から説明して", updated=1)
        add_segment(self.db, "org-a", "r5", BASE + 500, 1, 800, 1000, "S2", "はい、ご説明します", updated=1)
        # r6: one speaker only (no diarization), no lexicon hit: never a talk-share candidate.
        add_recording(self.db, "org-a", "r6", BASE + 600, 1000, updated=1)
        add_segment(self.db, "org-a", "r6", BASE + 600, 0, 0, 1000, "S1", "本日の打ち合わせを始めます", updated=1)
        self.db.commit()
        confirmed = self.confirmed + [("org-a", "r5", BASE + 500, 1000, 1, "COMPLETED"),
                                      ("org-a", "r6", BASE + 600, 1000, 1, "COMPLETED")]
        rows = {r["recording_id"]: dict(r) for r in self.db.execute(
            self.candidate_sql(confirmed=confirmed, mapping=[])).fetchall()}
        self.assertIn("r5", rows)
        self.assertNotIn("r6", rows)
        self.assertEqual(rows["r5"]["speaker_roles"], "unknown")
        self.assertIsNone(rows["r5"]["cust_ratio"])
        self.assertAlmostEqual(rows["r5"]["top_speaker_ratio"], 0.8, places=2)
        self.assertNotIn("顧客側", rows["r5"]["excerpt"])

    def test_stale_segments_from_older_batch_are_never_in_excerpt_or_hits(self):
        rows = {r["recording_id"]: dict(r) for r in self.db.execute(self.candidate_sql()).fetchall()}
        excerpt = rows["r1"]["excerpt"]
        self.assertNotIn("OLD_TAIL", excerpt)
        self.assertNotIn("土下座", excerpt)
        self.assertNotIn("土下座", rows["r1"]["hit_categories"] or "")
        self.assertEqual(rows["r1"]["hit_segments"], 1)

    def test_recorder_is_the_creator_and_is_shown(self):
        rows = {r["recording_id"]: dict(r) for r in self.db.execute(self.candidate_sql()).fetchall()}
        self.assertEqual(rows["r1"]["recorder"], "Recorder A")
        self.assertEqual(rows["r1"]["title"], "Title r1")

    def test_drifted_metadata_is_not_selected(self):
        stale = [("org-a", "r1", BASE + 100, 1000, 1, "COMPLETED")] + self.confirmed[1:]
        sql = self.selection_sql(confirmed=stale) + "select count(*) as n from selected"
        self.assertEqual(self.db.execute(sql).fetchone()["n"], 2)
        self.assertNotIn("r1", {r["recording_id"] for r in self.db.execute(
            self.candidate_sql(confirmed=stale)).fetchall()})

    def test_confirmed_key_outside_the_period_is_not_selected(self):
        add_recording(self.db, "org-a", "r5", BASE - 5000, 1000, updated=1)
        confirmed = self.confirmed + [("org-a", "r5", BASE - 5000, 1000, 1, "COMPLETED")]
        n = self.db.execute(self.selection_sql(confirmed=confirmed) + "select count(*) as n from selected").fetchone()["n"]
        self.assertEqual(n, 3)

    def test_match_after_140_characters_is_kept_in_the_excerpt(self):
        # r7: one long unmapped segment; the neutral inquiry fills the first 150 characters,
        # and the threat comes after it. The excerpt must keep the matched words and some context.
        neutral = "先日購入した商品の保証について確認したいのですが" * 7
        self.assertGreater(len(neutral), 140)
        add_recording(self.db, "org-a", "r7", BASE + 700, 300, updated=1)
        add_segment(self.db, "org-a", "r7", BASE + 700, 0, 0, 200, "S1",
                    neutral + "誠意を見せないならSNSに晒すぞ", updated=1)
        add_segment(self.db, "org-a", "r7", BASE + 700, 1, 200, 300, "S2", "確認いたします", updated=1)
        self.db.commit()
        confirmed = self.confirmed + [("org-a", "r7", BASE + 700, 300, 1, "COMPLETED")]
        rows = {r["recording_id"]: dict(r) for r in self.db.execute(
            self.candidate_sql(confirmed=confirmed, mapping=[])).fetchall()}
        self.assertIn("r7", rows)
        excerpt = rows["r7"]["excerpt"]
        self.assertIn("晒す", excerpt)
        self.assertIn("誠意を見せないならSNSに晒すぞ", excerpt)
        self.assertIn("不明: …", excerpt)
        self.assertIn("確認したいのですが", excerpt)

    def test_segments_without_speaker_id_stay_in_the_excerpt_as_unknown(self):
        # r9: the threat has no speaker_id (null), another line has an empty one.
        add_recording(self.db, "org-a", "r9", BASE + 900, 1000, updated=1)
        add_segment(self.db, "org-a", "r9", BASE + 900, 0, 0, 100, "S1", "ご用件をお伺いします", updated=1)
        add_segment(self.db, "org-a", "r9", BASE + 900, 1, 100, 900, None, "ふざけるな NO_SPEAKER", updated=1)
        add_segment(self.db, "org-a", "r9", BASE + 900, 2, 900, 1000, "", "EMPTY_SPEAKER です", updated=1)
        self.db.commit()
        confirmed = self.confirmed + [("org-a", "r9", BASE + 900, 1000, 1, "COMPLETED")]
        # Even a mapping that names every real speaker leaves the ratio empty.
        rows = {r["recording_id"]: dict(r) for r in self.db.execute(
            self.candidate_sql(confirmed=confirmed, mapping=self.mapping + [("r9", "S1", "S")])).fetchall()}
        r9 = rows["r9"]
        self.assertIn("不明: ふざけるな NO_SPEAKER", r9["excerpt"])
        self.assertIn("不明: EMPTY_SPEAKER です", r9["excerpt"])
        self.assertEqual(r9["hit_segments"], 1)
        self.assertIsNone(r9["cust_ratio"])
        self.assertEqual(r9["speaker_roles"], "unknown")
        # The unattributed 900 seconds do not count as one dominant speaker.
        self.assertEqual(r9["top_speaker_ratio"], 1.0)


    def test_timestamps_after_99_minutes_are_not_truncated(self):
        # r8: a long call with lines at minute 5, 99, 100, and 120.
        add_recording(self.db, "org-a", "r8", BASE + 800, 7500, updated=1)
        for i, start in enumerate((300, 5940, 6000, 7205)):
            add_segment(self.db, "org-a", "r8", BASE + 800, i, start, start + 10, "S1",
                        "ふざけるな %d" % i, updated=1)
        self.db.commit()
        confirmed = self.confirmed + [("org-a", "r8", BASE + 800, 7500, 1, "COMPLETED")]
        rows = {r["recording_id"]: dict(r) for r in self.db.execute(
            self.candidate_sql(confirmed=confirmed, mapping=[])).fetchall()}
        excerpt = rows["r8"]["excerpt"]
        for stamp in ("[05:00]", "[99:00]", "[100:00]", "[120:05]"):
            self.assertIn(stamp, excerpt)
        self.assertNotIn("[10:00]", excerpt)
        self.assertNotIn("[12:00]", excerpt)


    def test_segments_starting_at_the_same_moment_are_kept_apart(self):
        # r10: two speakers start at the same millisecond. Only S1's line is a hit, late in the line.
        neutral = "先日購入した商品の保証について確認したいのですが" * 7
        add_recording(self.db, "org-a", "r10", BASE + 1000, 600, updated=1)
        add_segment(self.db, "org-a", "r10", BASE + 1000, 0, 60, 120, "S1", neutral + "ふざけるな", updated=1)
        add_segment(self.db, "org-a", "r10", BASE + 1000, 1, 60, 120, "S2", "OTHER_LINE " + neutral, updated=1)
        add_segment(self.db, "org-a", "r10", BASE + 1000, 2, 200, 260, "S2", "土下座しろ", updated=1)
        self.db.commit()
        confirmed = self.confirmed + [("org-a", "r10", BASE + 1000, 600, 1, "COMPLETED")]
        rows = {r["recording_id"]: dict(r) for r in self.db.execute(
            self.candidate_sql(confirmed=confirmed, mapping=[])).fetchall()}
        r10 = rows["r10"]
        self.assertEqual(r10["hit_segments"], 2)
        # The other speaker's line is not cut at S1's match position.
        self.assertIn("不明: OTHER_LINE", r10["excerpt"])
        self.assertIn("ふざけるな", r10["excerpt"])


    def test_first_and_last_match_in_one_long_line_are_both_kept(self):
        # r11: one match early, a long neutral middle, then a threat at the end of the same line.
        neutral = "先日購入した商品の保証について確認したいのですが" * 12
        add_recording(self.db, "org-a", "r11", BASE + 1100, 300, updated=1)
        add_segment(self.db, "org-a", "r11", BASE + 1100, 0, 0, 200, "S1",
                    "ふざけるな。" + neutral + "誠意がないならSNSに晒すぞ", updated=1)
        self.db.commit()
        confirmed = self.confirmed + [("org-a", "r11", BASE + 1100, 300, 1, "COMPLETED")]
        rows = {r["recording_id"]: dict(r) for r in self.db.execute(
            self.candidate_sql(confirmed=confirmed, mapping=[])).fetchall()}
        excerpt = rows["r11"]["excerpt"]
        self.assertIn("不明: ふざけるな。", excerpt)
        self.assertIn("SNSに晒すぞ", excerpt)
        self.assertIn("…", excerpt)
        self.assertLess(len(excerpt), 260)


    def test_late_hit_lines_survive_the_100_line_cap(self):
        # r12: 20 hit lines, each with 6 neutral lines after it, so the lines near a hit exceed 100.
        add_recording(self.db, "org-a", "r12", BASE + 1200, 3000, updated=1)
        i = 0
        for k in range(20):
            add_segment(self.db, "org-a", "r12", BASE + 1200, i, i * 10, i * 10 + 5, "S1",
                        "ふざけるな HIT_%02d" % k, updated=1)
            i += 1
            for _ in range(6):
                add_segment(self.db, "org-a", "r12", BASE + 1200, i, i * 10, i * 10 + 5, "S1", "確認します", updated=1)
                i += 1
        self.db.commit()
        confirmed = self.confirmed + [("org-a", "r12", BASE + 1200, 3000, 1, "COMPLETED")]
        rows = {r["recording_id"]: dict(r) for r in self.db.execute(
            self.candidate_sql(confirmed=confirmed, mapping=[])).fetchall()}
        excerpt = rows["r12"]["excerpt"]
        self.assertEqual(len(excerpt.split("\n")), 100)
        for k in range(20):
            self.assertIn("HIT_%02d" % k, excerpt)

    def test_long_call_without_hits_is_sampled_across_the_whole_call(self):
        # r13: 300 lines, no lexicon hit, one speaker talks most of the 3000 seconds.
        add_recording(self.db, "org-a", "r13", BASE + 1300, 3000, updated=1)
        for i in range(300):
            spk = "S2" if i % 10 == 0 else "S1"
            add_segment(self.db, "org-a", "r13", BASE + 1300, i, i * 10, i * 10 + 9, spk,
                        "LINE_%03d 保証の期間をもう一度説明して" % i, updated=1)
        self.db.commit()
        confirmed = self.confirmed + [("org-a", "r13", BASE + 1300, 3000, 1, "COMPLETED")]
        rows = {r["recording_id"]: dict(r) for r in self.db.execute(
            self.candidate_sql(confirmed=confirmed, mapping=[])).fetchall()}
        excerpt = rows["r13"]["excerpt"]
        self.assertEqual(rows["r13"]["hit_segments"], 0)
        self.assertEqual(len(excerpt.split("\n")), 100)
        self.assertIn("LINE_000", excerpt)
        # the last minutes of the call are represented, not only the opening
        self.assertTrue(any("LINE_%03d" % i in excerpt for i in range(270, 300)))

    def test_unconfirmed_recording_is_never_read(self):
        rows = [dict(r) for r in self.db.execute(self.candidate_sql()).fetchall()]
        self.assertNotIn("r4", {r["recording_id"] for r in rows})


if __name__ == "__main__":
    unittest.main()
