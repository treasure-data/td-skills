import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest import mock

import importlib.util

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("collect_cltv", HERE / "collect_cltv.py")
c = importlib.util.module_from_spec(spec)
spec.loader.exec_module(c)


def config(**changes):
    raw = json.loads((HERE / "config.example.json").read_text())
    raw.update(changes)
    return c.normalize_config(raw)


class ConfigTests(unittest.TestCase):
    def test_example_is_valid_and_neutral(self):
        cfg = config()
        self.assertEqual(cfg["database"], "example_cltv")
        text = (HERE / "config.example.json").read_text() + (HERE / "README.md").read_text()
        self.assertNotRegex(text, r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")

    def test_rejects_unsafe_identifiers_and_unknown_fields(self):
        for bad in ("db.table", "x;drop", "1name", "name-with-dash", "", None):
            with self.assertRaises(ValueError):
                config(database=bad)
        with self.assertRaises(ValueError):
            config(columns={"user": "user id"})
        with self.assertRaises(ValueError):
            config(extra=True)

    def test_validates_horizon_thresholds_and_bins(self):
        for bad in (0, 121, 6.0, True, "6"):
            with self.assertRaises(ValueError):
                config(horizon_months=bad)
        with self.assertRaises(ValueError):
            config(thresholds={"churn_low": .6, "churn_high": .5})
        with self.assertRaises(ValueError):
            config(thresholds={"value_low_percentile": 90, "value_high_percentile": 80})
        for edges in ([1, 2], [0, 5, 5], [0], [0, float("nan")]):
            with self.assertRaises(ValueError):
                config(value_bin_edges=edges)


class SqlTests(unittest.TestCase):
    def test_bggg_queries_are_selects_with_dynamic_columns(self):
        sql = c.build_queries(config(horizon_months=3))
        self.assertIn("risk_distribution", sql)
        self.assertIn('"pchurn_3month"', sql["value_risk"])
        self.assertIn('"pcltv_3month_pctile"', sql["deciles"])
        for text in sql.values():
            self.assertRegex(text, r"^(SELECT|WITH)\b")
            self.assertNotRegex(text.upper(), r"\b(INSERT|UPDATE|DELETE|DROP|CREATE|ALTER|TRUNCATE)\b")

    def test_flaml_never_references_churn(self):
        sql = c.build_queries(config(model_type="flaml"))
        self.assertNotIn("risk_distribution", sql)
        self.assertNotIn("value_risk", sql)
        self.assertNotIn("pchurn", "".join(sql.values()))
        self.assertNotIn("churn_", sql["metrics"])

    def test_concentration_uses_exact_deterministic_rank(self):
        sql = c.build_queries(config())["concentration"]
        self.assertIn("ROW_NUMBER() OVER (ORDER BY", sql)
        self.assertIn('CAST("user_id" AS VARCHAR) ASC', sql)
        self.assertIn("CEIL(r.n * c.top_pct / 100.0)", sql)
        self.assertNotIn(">= 99", sql)

    def test_explicit_bands_and_decile_formula(self):
        sql = c.build_queries(config())
        self.assertIn("LEAST(FLOOR(", sql["deciles"])
        self.assertIn("< 20 THEN 'Low'", sql["value_risk"])
        self.assertIn("< 0.5 THEN 'Medium'", sql["risk_distribution"])
        self.assertIn("'0–<100'", sql["value_distribution"])
        self.assertIn("'10000+'", sql["value_distribution"])
        self.assertIn("purchase_days", sql["coverage"])

    def test_metrics_query_selects_only_metric_columns(self):
        sql = c.build_queries(config())["metrics"]
        self.assertNotIn('"user_id"', sql)
        self.assertIn('"rmse"', sql)

    def test_title_and_output_guards(self):
        with self.assertRaises(ValueError):
            config(title="x" * 201)
        self.assertEqual(config(title="Demo")["title"], "Demo")
        with self.assertRaises(ValueError):
            c.collect(config(), HERE / "must-not-be-created", dry_run=True)
        self.assertFalse((HERE / "must-not-be-created").exists())

    def test_empty_stdout_is_no_rows(self):
        self.assertEqual(c.parse_result("", "x"), ([], []))


class ResultTests(unittest.TestCase):
    def test_normalizes_tdx_numeric_strings_and_nan(self):
        rows, issues = c.parse_result('[{"a":"2.5","b":"3","c":"NaN","d":"1E-3","bin_label":"10000+"}]', "x")
        self.assertEqual(rows, [{"a": 2.5, "b": 3, "c": None, "d": .001, "bin_label": "10000+"}])
        self.assertEqual(issues, ["x[0].c"])

    def test_rejects_non_row_output(self):
        for text in ("{}", "[1]", "not json"):
            with self.assertRaises(ValueError):
                c.parse_result(text, "x")

    def test_warnings_flag_quality_staleness_and_low_recall(self):
        queries = {"overview": [{"purchases": 10, "prediction_rows": 3, "duplicate_prediction_rows": 1,
                                 "days_since_last_purchase": 45, "total_predicted_value": 0}],
                   "metrics": [{"rmse": 1.0, "churn_recall": .001}]}
        codes = {w["code"] for w in c.derive_warnings(config(), queries, ["x"])}
        self.assertTrue({"quality_duplicate_prediction_rows", "stale_input", "zero_predicted_total",
                         "low_churn_recall", "non_finite_values", "forecast_anchor_unverified"} <= codes)


def schema(names):
    return json.dumps([{"column_name": n, "data_type": "varchar" if n in ("user_id", "timestamp") else "double"} for n in names])


class CollectorTests(unittest.TestCase):
    def test_dry_run_calls_no_tdx(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(c, "run_tdx") as run:
            path = c.collect(config(), Path(tmp) / "out", dry_run=True)
            self.assertTrue(path.exists())
            run.assert_not_called()

    def test_missing_columns_fail_before_queries(self):
        responses = [subprocess.CompletedProcess([], 0, schema(["user_id", "amount"]), "")]
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(c, "run_tdx", side_effect=responses):
            with self.assertRaisesRegex(ValueError, "missing required columns: timestamp"):
                c.collect(config(), Path(tmp) / "out")

    def test_collects_bundle_and_job_logs_with_mocked_tdx(self):
        cfg = config(model_type="flaml")
        schemas = [schema(["user_id", "amount", "timestamp"]),
                   schema(["user_id", "pcltv_6month", "pcltv_6month_pctile", "time"]),
                   schema(c.VALUE_METRICS + ["time"])]
        responses = [subprocess.CompletedProcess([], 0, s, "") for s in schemas]
        responses += [subprocess.CompletedProcess([], 0, '[{"value":"1"}]', f"Job ID: {i}") for i in range(7)]
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(c, "run_tdx", side_effect=responses) as run:
            path = c.collect(cfg, Path(tmp) / "out", workers=1)
            bundle = json.loads(path.read_text())
            self.assertEqual(bundle["schema_version"], 1)
            self.assertEqual(bundle["queries"]["risk_distribution"], [])
            self.assertEqual(len(bundle["query_log"]), 7)
            self.assertTrue(all(x["job_id"] is not None for x in bundle["query_log"]))
            commands = [call.args[0][0] for call in run.call_args_list]
            self.assertEqual(set(commands), {"describe", "query"})
            self.assertTrue(all("--profile" not in call.args[0] and "--site" not in call.args[0] for call in run.call_args_list))

    def test_output_directory_must_be_new(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(FileExistsError):
                c.collect(config(), Path(tmp), dry_run=True)


if __name__ == "__main__":
    unittest.main()
