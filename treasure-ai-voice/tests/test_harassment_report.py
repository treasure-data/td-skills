"""Unit tests for ai-voice-harassment-dashboard/scripts/harassment_report.py.

The input is made-up detection results. The tests check the counts and the input validation.
Run from the treasure-ai-voice folder: python3 -m unittest discover -s tests -v
"""
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

SCRIPT = (
    Path(__file__).resolve().parent.parent
    / "ai-voice-harassment-dashboard" / "scripts" / "harassment_report.py"
)

# Made-up results: 4 of 5 candidates were judged, and 3 of them were marked suspected.
# The 1 candidate not judged is 5 - 4 = 1. 1 failed + 2 in progress = 3 excluded.
# Type values and neutral context roles are fixed Japanese values in either output language.
BASE = {
    "lang": "ja",
    "period_start": "2026-11-01",
    "period_end": "2026-11-07",
    "totals": {"recordings": 20, "candidates": 5, "judged": 4, "failed": 1, "in_progress": 2},
    "findings": [
        {
            "recording_id": "r1", "date": "2026-11-02", "time": "18:03",
            "recorder": "Recorder A", "title": "Evening service", "minutes": 4.4,
            "type": "暴言・侮辱", "severity": 3,
            "quote": "Are you serious?", "reason": "Repeated insults toward the staff member",
            "context": [
                {"t": "03:12", "who": "顧客側", "text": "Are you serious? Get me the manager."},
                {"t": "03:14", "who": "対応者側", "text": "I am sorry for the trouble."},
            ],
        },
        {
            "recording_id": "r2", "date": "2026-11-02", "time": "10:00",
            "recorder": "Recorder B", "title": "", "minutes": 10,
            "type": "長時間の拘束・繰り返し", "severity": 1,
            "quote": "Explain it to me one more time", "reason": "Asking the same question again and again",
        },
        {
            "recording_id": "r3", "date": "2026-11-05", "time": "12:00",
            "recorder": "Recorder C", "title": "Register area", "minutes": 2,
            "type": "暴言・侮辱", "severity": 2,
            "quote": "Are you making fun of me?", "reason": "Repeated mocking remarks",
        },
    ],
}


def load_module():
    """Load the script as a fresh module, so that LANG and other state are not carried between tests."""
    spec = importlib.util.spec_from_file_location("harassment_report", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class HarassmentTestCase(unittest.TestCase):
    def setUp(self):
        self.mod = load_module()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def write_input(self, data, name="input.json"):
        path = Path(self.tmp.name) / name
        path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        return path

    def data(self, **changes):
        d = json.loads(json.dumps(BASE))
        d.update(changes)
        return d

    def finding(self, index, **changes):
        d = json.loads(json.dumps(BASE))
        d["findings"][index].update(changes)
        return d


class CountTest(HarassmentTestCase):
    def setUp(self):
        super().setUp()
        self.start, self.end, self.totals, self.rows = self.mod.load(self.write_input(BASE))
        self.by_type, self.by_sev, self.by_day = self.mod.count(self.start, self.end, self.totals, self.rows)

    def test_period_is_read_as_dates(self):
        self.assertEqual((self.start, self.end), (date(2026, 11, 1), date(2026, 11, 7)))

    def test_counts_by_type(self):
        self.assertEqual(self.by_type["暴言・侮辱"], 2)
        self.assertEqual(self.by_type["長時間の拘束・繰り返し"], 1)
        self.assertEqual(self.by_type["その他"], 0)

    def test_counts_by_severity(self):
        self.assertEqual(self.by_sev, {1: 1, 2: 1, 3: 1})

    def test_daily_trend_covers_every_day_of_the_period(self):
        self.assertEqual(len(self.by_day), 7)
        self.assertEqual(self.by_day[date(2026, 11, 1)], 0)
        self.assertEqual(self.by_day[date(2026, 11, 2)], 2)
        self.assertEqual(self.by_day[date(2026, 11, 5)], 1)

    def test_minutes_are_rounded_to_whole_minutes(self):
        self.assertEqual(self.rows[0]["minutes"], 4)

    def test_context_lines_are_kept_in_order(self):
        self.assertEqual([c[1] for c in self.rows[0]["context"]], ["顧客側", "対応者側"])

    def test_quote_of_exactly_60_characters_is_kept(self):
        quote = "あ" * 60
        _, _, _, rows = self.mod.load(self.write_input(self.finding(0, quote=quote)))
        self.assertEqual(rows[0]["quote"], quote)

    def test_quote_length_is_checked_after_masking(self):
        data = self.finding(0, quote="a" * 61 + "@example.test")
        _, _, _, rows = self.mod.load(self.write_input(data))
        self.assertEqual(rows[0]["quote"], "***")

    def test_context_of_exactly_7_lines_is_kept(self):
        lines = [{"t": "00:%02d" % i, "who": "顧客側", "text": "line %d" % i} for i in range(7)]
        _, _, _, rows = self.mod.load(self.write_input(self.finding(0, context=lines)))
        self.assertEqual(rows[0]["context"], [(c["t"], c["who"], c["text"]) for c in lines])

    def test_explicit_empty_redact_terms_is_accepted(self):
        _, _, _, rows = self.mod.load(self.write_input(self.data(redact_terms=[])))
        self.assertEqual(rows, self.rows)

    def test_redaction_does_not_change_the_technical_type_enum(self):
        _, _, _, rows = self.mod.load(self.write_input(self.data(redact_terms=["暴言", "侮辱"])))
        self.assertEqual(rows[0]["type"], "暴言・侮辱")
        by_type, _, _ = self.mod.count(self.start, self.end, self.totals, rows)
        self.assertEqual(by_type["暴言・侮辱"], 2)


class MainTest(HarassmentTestCase):
    def run_script(self, data):
        out = Path(self.tmp.name) / "harassment-report.html"
        proc = subprocess.run(
            [sys.executable, "-I", "-B", str(SCRIPT), str(self.write_input(data)), str(out)],
            capture_output=True, text=True, encoding="utf-8",
        )
        return proc, out

    def test_prints_the_counts_as_json(self):
        proc, out = self.run_script(BASE)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        summary = json.loads(proc.stdout)
        self.assertEqual(summary["suspected"], 3)
        self.assertEqual(summary["analyzed"], 20)
        self.assertEqual(summary["severity"], {"1": 1, "2": 1, "3": 1})
        self.assertEqual(summary["by_type"], {"暴言・侮辱": 2, "長時間の拘束・繰り返し": 1})
        self.assertEqual(summary["unjudged"], 1)
        self.assertEqual(summary["excluded"], 3)
        self.assertTrue(out.exists())

    def test_excerpt_mode_is_the_default_and_keeps_the_candidate_labels(self):
        proc, out = self.run_script(BASE)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        page = out.read_text(encoding="utf-8")
        self.assertIn("候補にした録音 5 件", page)
        self.assertIn("判定の上限を超えた候補", page)
        self.assertNotIn("全文を読む対象", page)

    def test_full_read_mode_labels_unjudged_as_unreadable_transcripts(self):
        proc, out = self.run_script(self.data(mode="full_read"))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        page = out.read_text(encoding="utf-8")
        self.assertIn("全文を読む対象 5 件", page)
        self.assertIn("文字起こしを読めなかった録音", page)
        self.assertNotIn("判定の上限を超えた候補", page)
        self.assertEqual(json.loads(proc.stdout)["unjudged"], 1)

    def test_full_read_mode_has_english_labels(self):
        proc, out = self.run_script(self.data(mode="full_read", lang="en"))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        page = out.read_text(encoding="utf-8")
        self.assertIn("5 recordings to read in full", page)
        self.assertIn("Transcripts that could not be read", page)

    def test_unknown_mode_is_rejected(self):
        proc, out = self.run_script(self.data(mode="summary"))
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("mode must be excerpt or full_read", proc.stderr)

    def test_existing_output_is_overwritten(self):
        proc, out = self.run_script(self.finding(0, title="Old recording title"))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        proc, out = self.run_script(self.finding(0, title="New recording title"))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        page = out.read_text(encoding="utf-8")
        self.assertIn("New recording title", page)
        self.assertNotIn("Old recording title", page)

    def test_invalid_quote_fails_without_writing_or_echoing_evidence(self):
        pii_sample = "private@example.test"
        proc, out = self.run_script(self.finding(0, quote=pii_sample + "あ" * 61))
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("60 characters at most after masking", proc.stderr)
        self.assertNotIn(pii_sample, proc.stderr)
        self.assertFalse(out.exists())

    def test_zero_findings_still_writes_the_page(self):
        data = self.data(findings=[], totals={"recordings": 0, "candidates": 0, "judged": 0,
                                              "failed": 0, "in_progress": 0})
        proc, out = self.run_script(data)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(json.loads(proc.stdout)["suspected"], 0)
        # Japanese output text for "no findings" (the default label language is ja)
        self.assertIn("疑いのある録音はありませんでした。", out.read_text(encoding="utf-8"))

    def test_unknown_speaker_lines_are_accepted_and_not_marked_as_customer(self):
        data = self.finding(0, context=[{"t": "00:01", "who": "不明", "text": "ふざけるな"}])
        proc, out = self.run_script(data)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertRegex(out.read_text(encoding="utf-8"),
                         r'<div class="cl( hl)?"><span class="t">00:01</span><span class="w">不明</span>')

    def test_bad_input_exits_with_an_error_message(self):
        proc, _ = self.run_script(self.finding(0, type="unknown"))
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("ERROR:", proc.stderr)


class RenderTest(HarassmentTestCase):
    def render(self, data):
        start, end, totals, rows = self.mod.load(self.write_input(data))
        return self.mod.render(start, end, totals, rows)

    def test_quote_and_context_are_html_escaped(self):
        payload = '<script>alert("x")</script> & \'text\''
        data = self.finding(0, quote=payload, title=payload, reason=payload,
                            context=[{"t": "00:01", "who": "顧客側", "text": payload}])
        html = self.render(data)
        self.assertNotIn(payload, html)
        self.assertNotIn("<script>", html)
        self.assertEqual(html.count("&lt;script&gt;alert(&quot;x&quot;)&lt;/script&gt; &amp; &#x27;text&#x27;"), 4)

    def test_recorder_is_retained_even_when_it_matches_redaction_rules(self):
        recorder = "山田 太郎 <lead> private@example.test 090-1234-5678"
        data = self.finding(0, recorder=recorder, quote="山田 太郎")
        data["redact_terms"] = ["山田 太郎"]
        html = self.render(data)
        self.assertIn("山田 太郎 &lt;lead&gt; private@example.test 090-1234-5678", html)
        self.assertNotIn("<lead>", html)
        self.assertIn('<span class="q">「***」</span>', html)

    def test_phone_email_and_known_terms_are_masked_in_all_evidence_fields(self):
        terms = ["山田 太郎", "東京都千代田区1-2-3"]
        for pii_sample in ["090-1234-5678", "03 (1234) 5678", "+81 90 1234 5678",
                       "09012345678", "contact+tag@example.test"] + terms:
            with self.subTest(pii_sample=pii_sample):
                text = "before " + pii_sample + " after"
                data = self.finding(0, quote=text, title=text, reason=text,
                                    context=[{"t": "00:01", "who": "顧客側", "text": text}])
                data["redact_terms"] = terms
                start, end, totals, rows = self.mod.load(self.write_input(data))
                for field in ("quote", "title", "reason"):
                    self.assertEqual(rows[0][field], "before *** after")
                self.assertEqual(rows[0]["context"][0][2], "before *** after")
                self.assertNotIn(pii_sample, self.mod.render(start, end, totals, rows))

    def test_regex_masking_applies_without_redact_terms(self):
        html = self.render(self.finding(0, quote="電話090-1234-5678", reason="private@example.test"))
        self.assertNotIn("090-1234-5678", html)
        self.assertNotIn("private@example.test", html)
        self.assertIn("電話***", html)

    def test_known_terms_are_literal_and_longest_first(self):
        short = "A.B"
        long = "A.B+[C](D)\\home"
        not_a_match = "AxB+[C](D)\\home"
        data = self.finding(0, quote=long, title=long + " / " + short, reason=not_a_match,
                            context=[{"t": "00:01", "who": "顧客側", "text": long}])
        data["redact_terms"] = [short, long]
        _, _, _, rows = self.mod.load(self.write_input(data))
        self.assertEqual(rows[0]["quote"], "***")
        self.assertEqual(rows[0]["title"], "*** / ***")
        self.assertEqual(rows[0]["context"][0][2], "***")
        self.assertEqual(rows[0]["reason"], not_a_match)

    def test_overlapping_regex_and_literal_matches_do_not_leave_fragments(self):
        for term in ("private", "private@example.test (known contact)"):
            with self.subTest(term=term):
                data = self.finding(0, quote="private@example.test (known contact)")
                data["redact_terms"] = [term]
                _, _, _, rows = self.mod.load(self.write_input(data))
                self.assertEqual(rows[0]["quote"], "*** (known contact)" if term == "private" else "***")

    def test_new_and_legacy_roles_are_displayed_as_neutral_roles(self):
        roles = ["顧客側", "対応者側", "不明", "客", "店"]
        lines = [{"t": "00:%02d" % i, "who": role, "text": "context"} for i, role in enumerate(roles)]
        data = self.finding(0, context=lines)
        start, end, totals, rows = self.mod.load(self.write_input(data))
        self.assertEqual([c[1] for c in rows[0]["context"]], ["顧客側", "対応者側", "不明", "顧客側", "対応者側"])
        html = self.mod.render(start, end, totals, rows)
        self.assertEqual(html.count('<span class="w">顧客側</span>'), 2)
        self.assertEqual(html.count('<span class="w">対応者側</span>'), 2)
        self.assertEqual(html.count('<span class="w">不明</span>'), 1)
        self.assertNotIn('<span class="w">客</span>', html)
        self.assertNotIn('<span class="w">店</span>', html)
        self.assertEqual(html.count('<div class="cl k">'), 2)

    def test_english_context_roles_are_neutral_for_new_and_legacy_inputs(self):
        data = self.finding(0, context=[{"t": "00:01", "who": who, "text": "context"}
                                        for who in ("顧客側", "対応者側", "不明", "客", "店")])
        data["lang"] = "en"
        html = self.render(data)
        self.assertEqual(html.count('<span class="w">Customer side</span>'), 2)
        self.assertEqual(html.count('<span class="w">Responding side</span>'), 2)
        self.assertEqual(html.count('<span class="w">Unknown speaker</span>'), 1)
        self.assertNotIn('<span class="w">Staff</span>', html)

    def test_untitled_recording_is_labelled(self):
        html = self.render(BASE)
        # Japanese output label for an untitled recording (the default label language is ja)
        self.assertIn("(無題)", html)

    def test_english_labels_when_lang_is_en(self):
        start, end, totals, rows = self.mod.load(self.write_input(self.data(lang="en")))
        html = self.mod.render(start, end, totals, rows)
        self.assertIn(self.mod.EN["カスハラ検知レポート"], html)
        self.assertNotIn("カスハラ検知レポート", html)


class InputErrorTest(HarassmentTestCase):
    def assert_rejected(self, data, message):
        with self.assertRaisesRegex(SystemExit, message):
            self.mod.load(self.write_input(data))

    def test_period_dates_must_be_yyyy_mm_dd(self):
        self.assert_rejected(self.data(period_start="2026/11/01"), "YYYY-MM-DD")

    def test_period_end_must_not_be_before_start(self):
        self.assert_rejected(self.data(period_start="2026-11-07", period_end="2026-11-01"), "before")

    def test_period_is_at_most_400_days(self):
        self.assert_rejected(self.data(period_end="2028-01-01"), "400 days")

    def test_lang_must_be_ja_or_en(self):
        self.assert_rejected(self.data(lang="fr"), "lang must be ja or en")

    def test_type_must_be_one_of_the_fixed_types(self):
        self.assert_rejected(self.finding(0, type="unknown"), "type must be one of")

    def test_severity_must_be_1_2_or_3(self):
        self.assert_rejected(self.finding(0, severity=4), "severity")

    def test_severity_as_a_string_is_rejected(self):
        self.assert_rejected(self.finding(0, severity="3"), "severity")

    def test_finding_date_must_be_inside_the_period(self):
        self.assert_rejected(self.finding(0, date="2026-12-01"), "outside the period")

    def test_recording_id_must_be_unique(self):
        data = self.data()
        data["findings"][1]["recording_id"] = "r1"
        self.assert_rejected(data, "duplicated")

    def test_judged_cannot_exceed_candidates(self):
        data = self.data(totals={"recordings": 20, "candidates": 3, "judged": 4,
                                 "failed": 0, "in_progress": 0})
        self.assert_rejected(data, "judged is larger than candidates")

    def test_findings_cannot_exceed_judged(self):
        data = self.data(totals={"recordings": 20, "candidates": 5, "judged": 2,
                                 "failed": 0, "in_progress": 0})
        self.assert_rejected(data, "larger than judged")

    def test_context_speaker_must_be_a_neutral_role_or_legacy_alias(self):
        for who in ("customer", "private@example.test", [], {}):
            with self.subTest(who=who):
                data = self.finding(0, context=[{"t": "00:01", "who": who, "text": "..."}])
                self.assert_rejected(data, "who must be 顧客側, 対応者側 or 不明")

    def test_context_is_at_most_7_lines(self):
        lines = [{"t": "00:01", "who": "顧客側", "text": "..."}] * 8
        self.assert_rejected(self.finding(0, context=lines), "7 lines at most")

    def test_context_must_be_a_list(self):
        for context in ({}, "", None, False):
            with self.subTest(context=context):
                self.assert_rejected(self.finding(0, context=context), "context must be a list")

    def test_quote_of_61_characters_is_rejected(self):
        self.assert_rejected(self.finding(0, quote="あ" * 61), "60 characters at most after masking")

    def test_redact_terms_must_be_a_list_of_nonempty_strings(self):
        for terms in (None, "private@example.test", {}, False, [""], [" \t"], [None], [123], [[]], [{}]):
            with self.subTest(terms=terms):
                self.assert_rejected(self.data(redact_terms=terms), "redact_terms.*nonempty string")

    def test_validation_errors_do_not_echo_input_values(self):
        pii_sample = "private@example.test"
        cases = [self.data(lang=pii_sample), self.data(period_start=pii_sample),
                 self.data(totals={"recordings": pii_sample}), self.data(redact_terms={pii_sample: True}),
                 self.finding(0, type=pii_sample), self.finding(0, severity=pii_sample),
                 self.finding(0, context=[{"who": pii_sample, "text": pii_sample}]),
                 self.finding(0, quote=pii_sample + "あ" * 61)]
        duplicate = self.data()
        duplicate["findings"][0]["recording_id"] = pii_sample
        duplicate["findings"][1]["recording_id"] = pii_sample
        cases.append(duplicate)
        for data in cases:
            with self.subTest(data=data):
                with self.assertRaises(SystemExit) as error:
                    self.mod.load(self.write_input(data))
                self.assertIn("ERROR:", str(error.exception))
                self.assertNotIn(pii_sample, str(error.exception))

    def test_negative_counts_are_rejected(self):
        data = self.data(totals={"recordings": -1, "candidates": 0, "judged": 0,
                                 "failed": 0, "in_progress": 0})
        self.assert_rejected(data, "0 or more")


if __name__ == "__main__":
    unittest.main()
