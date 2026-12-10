"""Offline renderer tests. Run: python3 -I test_renderer.py"""
import importlib.util
import json
from pathlib import Path
import tempfile
import subprocess
import sys
import unittest
from html.parser import HTMLParser

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("render_dashboard", HERE / "render_dashboard.py")
renderer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(renderer)


def example(model="bggg"):
    return {"schema_version": 1, "generated_at": "2026-01-01T00:00:00Z",
            "config": {"database": "example", "model_type": model, "horizon_months": 6,
                       "model_name": "example_model", "currency": None,
                       "thresholds": {"churn_low": .1, "churn_high": .5},
                       "run_context": {"label": "test"}},
            "queries": {"overview": [{"scored_customers": 100, "customers_in_transactions": 250,
                                      "coverage_pct": 40, "total_predicted_value": 10000,
                                      "mean_cltv": 100, "days_since_last_purchase": 90,
                                      "last_purchase_utc": "2025-10-01", "prediction_rows": 100}],
                        "quantiles": [{"p50": 50, "p99": 400}],
                        "metrics": [{"normalized_gini": .75, "churn_recall": .00025}],
                        "concentration": [{"top_pct": 10, "customers": 10,
                                           "value_share_pct": 60, "predicted_value": 6000}],
                        "risk_distribution": [{"risk_band": "High", "customers": 1,
                                               "total_predicted_value": 200, "mean_churn": .6}],
                        "value_risk": [{"value_band": "High", "risk_band": "High",
                                        "customers": 1, "total_predicted_value": 200}]},
            "warnings": [], "query_log": []}


class RendererTests(unittest.TestCase):
    def test_complete_html(self):
        output = renderer.render_html(example())
        HTMLParser().feed(output)
        self.assertIn("<!doctype html>", output)
        for section in ["overview", "value", "risk", "quality"]:
            self.assertIn(f"id='{section}'", output)
        self.assertIn("0.0250%", output)
        self.assertIn("60.00%", output)
        self.assertIn("currency unconfirmed", output)
        self.assertIn("not forecast anchor", output)
        self.assertNotIn("<script", output)
        self.assertNotIn("<iframe", output)

    def test_escape_all_labels(self):
        data = example()
        data["config"]["title"] = "<script>alert('x')</script>"
        data["config"]["run_context"] = {"label": "<img src=x onerror=alert(1)>"}
        data["warnings"] = [{"severity": "warning", "code": "X", "message": "<svg onload=evil()>"}]
        output = renderer.render_html(data)
        self.assertNotIn("<script>", output)
        self.assertNotIn("<img src", output)
        self.assertNotIn("<svg onload", output)
        self.assertIn("&lt;script&gt;", output)

    def test_flaml_has_no_churn_matrix(self):
        data = example("flaml")
        data["queries"]["metrics"] = [{"rmse": 12, "normalized_gini": .7}]
        data["queries"]["risk_distribution"] = []
        data["queries"]["value_risk"] = []
        output = renderer.render_html(data)
        self.assertIn("FLAML does not provide churn probabilities", output)
        self.assertNotIn("Value × churn review matrix", output)
        self.assertNotIn("Holdout churn diagnostics", output)

    def test_zero_total_and_empty_bins(self):
        data = example()
        data["queries"]["overview"][0].update(scored_customers=0, total_predicted_value=0, coverage_pct=0)
        data["queries"]["concentration"] = []
        output = renderer.render_html(data)
        self.assertIn("No valid observations available", output)
        self.assertNotRegex(output, r">(?:NaN|Infinity|-Infinity)<")

    def test_nonfinite_numeric_formatting(self):
        for value in [None, "NaN", "Infinity", float("-inf"), True, "not numeric"]:
            self.assertIsNone(renderer.num(value))
        self.assertEqual(renderer.fmt("1234.5", 2), "1,234.50")

    def test_reject_unknown_bundle(self):
        with self.assertRaises(ValueError):
            renderer.render_html({"schema_version": 2})

    def test_no_overwrite_cli(self):
        with tempfile.TemporaryDirectory() as d:
            directory = Path(d)
            source = directory / "input.json"
            source.write_text(json.dumps(example()))
            output = directory / "output"
            args = [sys.executable, "-I", str(HERE/"render_dashboard.py"), "--input", str(source), "--output-dir", str(output)]
            p = subprocess.run(args, text=True, capture_output=True)
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertTrue((output/"dashboard.html").exists())
            self.assertTrue((output/"analysis.md").exists())
            p = subprocess.run(args, text=True, capture_output=True)
            self.assertNotEqual(p.returncode, 0)
            self.assertIn("not overwritten", p.stderr)


if __name__ == "__main__":
    unittest.main()
