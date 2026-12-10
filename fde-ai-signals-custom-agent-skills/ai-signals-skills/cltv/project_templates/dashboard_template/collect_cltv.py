#!/usr/bin/env python3
"""Collect aggregate-only CLTV analytics using the active tdx account (stdlib only)."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import re
from string import Template
import subprocess
import sys
from typing import Any

HERE = Path(__file__).resolve().parent
IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
NUMBER = re.compile(r"^-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?$")
VALUE_METRICS = ["rmse", "mae", "label_gini", "model_gini", "normalized_gini"]
CHURN_METRICS = ["churn_auc", "churn_precision", "churn_recall", "churn_f1", "churn_brier_score", "churn_ece"]
DEFAULTS = {
    "tables": {"transactions": "cltv_transactions", "metrics": "cltv_metrics", "predictions": "cltv_predictions"},
    "columns": {"user": "user_id", "amount": "amount", "timestamp": "timestamp"},
    "title": None, "horizon_months": 6, "model_type": "bggg", "model_name": None, "currency": None,
    "run_context": {},
    "thresholds": {"value_low_percentile": 20, "value_high_percentile": 80,
                   "churn_low": 0.1, "churn_high": 0.5, "freshness_warning_days": 30},
    "value_bin_edges": [0, 100, 500, 1000, 2500, 5000, 10000],
}


def identifier(value: Any) -> str:
    if not isinstance(value, str) or not IDENTIFIER.fullmatch(value):
        raise ValueError(f"Expected a simple SQL identifier, got {value!r}")
    return '"' + value + '"'


def finite_number(value: Any, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number")
    return value


def normalize_config(raw: dict) -> dict:
    if not isinstance(raw, dict):
        raise ValueError("Config must be a JSON object")
    allowed = {"database", *DEFAULTS.keys()}
    unexpected = set(raw) - allowed
    if unexpected:
        raise ValueError("Unknown config fields: " + ", ".join(sorted(unexpected)))
    config = json.loads(json.dumps(DEFAULTS))
    config.update(raw)
    for group in ("tables", "columns", "thresholds"):
        supplied = raw.get(group, {})
        if not isinstance(supplied, dict) or set(supplied) - set(DEFAULTS[group]):
            raise ValueError(f"Unexpected {group} fields")
        config[group] = {**DEFAULTS[group], **supplied}
    identifier(config.get("database"))
    for group in ("tables", "columns"):
        for value in config[group].values():
            identifier(value)
    if len(set(config["tables"].values())) != 3:
        raise ValueError("Transaction, metrics and prediction tables must be distinct")
    horizon = config["horizon_months"]
    if type(horizon) is not int or not 1 <= horizon <= 120:
        raise ValueError("horizon_months must be an integer between 1 and 120")
    if config["model_type"] not in ("bggg", "flaml"):
        raise ValueError("model_type must be bggg or flaml")
    for key in ("title", "model_name", "currency"):
        if config[key] is not None and (not isinstance(config[key], str) or len(config[key]) > 200):
            raise ValueError(f"{key} must be null or a string of at most 200 characters")
    if not isinstance(config["run_context"], dict):
        raise ValueError("run_context must be a JSON object of display-only metadata")
    limits = config["thresholds"]
    for key in limits:
        finite_number(limits[key], key)
    if not 0 < limits["value_low_percentile"] < limits["value_high_percentile"] < 100:
        raise ValueError("Value percentile thresholds must satisfy 0 < low < high < 100")
    if not 0 < limits["churn_low"] < limits["churn_high"] < 1:
        raise ValueError("Churn thresholds must satisfy 0 < low < high < 1")
    if limits["freshness_warning_days"] < 0:
        raise ValueError("freshness_warning_days must be nonnegative")
    edges = config["value_bin_edges"]
    if not isinstance(edges, list) or not 2 <= len(edges) <= 20:
        raise ValueError("value_bin_edges needs 2–20 strictly increasing numbers starting at 0")
    for value in edges:
        finite_number(value, "value_bin_edges")
    if edges[0] != 0 or any(a >= b for a, b in zip(edges, edges[1:])):
        raise ValueError("value_bin_edges must start at 0 and strictly increase")
    return config


def number_literal(value: float) -> str:
    finite_number(value, "SQL numeric literal")
    return str(value)


def query_replacements(config: dict, metric_names: list[str] | None = None) -> dict:
    db = identifier(config["database"])
    horizon = config["horizon_months"]
    user = identifier(config["columns"]["user"])
    cltv = identifier(f"pcltv_{horizon}month")
    percentile = identifier(f"pcltv_{horizon}month_pctile")
    is_bggg = config["model_type"] == "bggg"
    churn = identifier(f"pchurn_{horizon}month") if is_bggg else "CAST(NULL AS DOUBLE)"
    valid_id = f"{user} IS NOT NULL AND TRIM(CAST({user} AS VARCHAR)) <> ''"
    valid_value = f"{valid_id} AND {cltv} IS NOT NULL AND is_finite({cltv}) AND {cltv} >= 0"
    valid_percentile = f"{percentile} IS NOT NULL AND is_finite(CAST({percentile} AS DOUBLE)) AND {percentile} BETWEEN 0 AND 100"
    valid_churn = f"{churn} IS NOT NULL AND is_finite({churn}) AND {churn} BETWEEN 0 AND 1" if is_bggg else "FALSE"
    t = config["thresholds"]
    value_band = (f"CASE WHEN {percentile} < {number_literal(t['value_low_percentile'])} THEN 'Low' "
                  f"WHEN {percentile} < {number_literal(t['value_high_percentile'])} THEN 'Medium' ELSE 'High' END")
    risk_band = (f"CASE WHEN {churn} < {number_literal(t['churn_low'])} THEN 'Low' "
                 f"WHEN {churn} < {number_literal(t['churn_high'])} THEN 'Medium' ELSE 'High' END")
    edges = config["value_bin_edges"]
    bin_index = "CASE " + " ".join(f"WHEN {cltv} < {number_literal(edge)} THEN {i}" for i, edge in enumerate(edges[1:])) + f" ELSE {len(edges)-1} END"
    def fmt_edge(x: float) -> str:
        return str(int(x)) if float(x).is_integer() else str(x)
    labels = []
    for i, edge in enumerate(edges):
        label = f"{fmt_edge(edge)}–<{fmt_edge(edges[i+1])}" if i + 1 < len(edges) else f"{fmt_edge(edge)}+"
        labels.append(f"WHEN {i} THEN '{label}'")
    return {
        **{key + "_table": db + "." + identifier(value) for key, value in config["tables"].items()},
        "user": user, "amount": identifier(config["columns"]["amount"]),
        "timestamp": identifier(config["columns"]["timestamp"]),
        "cltv": cltv, "percentile": percentile, "churn": churn,
        "valid_id": valid_id, "valid_value": valid_value, "valid_percentile": valid_percentile,
        "valid_churn": valid_churn,
        "invalid_churn_count": f"COUNT_IF(NOT ({valid_churn}))" if is_bggg else "CAST(NULL AS BIGINT)",
        "mean_churn": f"AVG({churn}) FILTER (WHERE {valid_churn})" if is_bggg else "CAST(NULL AS DOUBLE)",
        "value_band": value_band, "risk_band": risk_band, "bin_index": bin_index,
        "bin_label": "CASE bin_index " + " ".join(labels) + " END",
        "metric_columns": ", ".join(identifier(x) for x in (metric_names or VALUE_METRICS + (CHURN_METRICS if is_bggg else []))),
    }


def build_queries(config: dict, metric_names: list[str] | None = None) -> dict[str, str]:
    replacements = query_replacements(config, metric_names)
    names = ["overview", "quantiles", "concentration", "deciles", "value_distribution", "coverage", "metrics"]
    if config["model_type"] == "bggg":
        names += ["risk_distribution", "value_risk"]
    queries = {}
    for name in names:
        sql = Template((HERE / "sql" / (name + ".sql")).read_text()).substitute(replacements).strip()
        if not re.match(r"^(SELECT|WITH)\b", sql, re.I) or ";" in sql or re.search(r"\b(INSERT|UPDATE|DELETE|DROP|CREATE|ALTER|TRUNCATE|GRANT|REVOKE|CALL)\b", sql, re.I):
            raise ValueError(f"Query {name} must be one SELECT/WITH statement without writes")
        queries[name] = sql + "\n"
    return queries


def normalize_numbers(value: Any, issues: list[str], path: str = "") -> Any:
    if isinstance(value, dict):
        return {k: normalize_numbers(v, issues, path + "." + k) for k, v in value.items()}
    if isinstance(value, list):
        return [normalize_numbers(v, issues, path + f"[{i}]") for i, v in enumerate(value)]
    if isinstance(value, str):
        if path.rsplit(".", 1)[-1] in {"bin_label", "purchase_day_band", "risk_band", "value_band"}:
            return value
        if value.lower() in ("nan", "infinity", "-infinity", "inf", "-inf"):
            issues.append(path)
            return None
        if NUMBER.fullmatch(value):
            try:
                value = float(value) if any(c in value.lower() for c in ".e") else int(value)
            except (ValueError, OverflowError):
                issues.append(path)
                return None
    if isinstance(value, float) and not math.isfinite(value):
        issues.append(path)
        return None
    return value


def parse_result(text: str, name: str) -> tuple[list[dict], list[str]]:
    if not text.strip():
        return [], []
    try:
        value = json.loads(text)
    except json.JSONDecodeError as error:
        raise ValueError(f"tdx {name} returned non-JSON output: {error}") from error
    if not isinstance(value, list) or any(not isinstance(row, dict) for row in value):
        raise ValueError(f"tdx {name} must return a JSON row array")
    issues: list[str] = []
    return normalize_numbers(value, issues, name), issues


def run_tdx(args: list[str], timeout: int = 1800) -> subprocess.CompletedProcess:
    # No credentials, profile, site, context mutation or shell interpolation.
    return subprocess.run(["tdx", *args], capture_output=True, text=True, timeout=timeout)


def require_success(result: subprocess.CompletedProcess, name: str) -> None:
    if result.returncode:
        raise RuntimeError(f"tdx {name} failed ({result.returncode}): {result.stderr.strip()}")


def required_columns(config: dict) -> dict[str, set[str]]:
    horizon = config["horizon_months"]
    prediction = {config["columns"]["user"], f"pcltv_{horizon}month", f"pcltv_{horizon}month_pctile", "time"}
    metrics = set(VALUE_METRICS)
    if config["model_type"] == "bggg":
        prediction.add(f"pchurn_{horizon}month")
        metrics.update(CHURN_METRICS)
    return {"transactions": set(config["columns"].values()), "predictions": prediction, "metrics": metrics}


def check_schemas(config: dict, output: Path) -> tuple[dict, list[str]]:
    schemas = {}
    required = required_columns(config)
    for key in ("transactions", "predictions", "metrics"):
        table = config["database"] + "." + config["tables"][key]
        result = run_tdx(["describe", table, "--json"])
        (output / (key + "-schema.log")).write_text(result.stderr)
        require_success(result, key + " describe")
        rows, _ = parse_result(result.stdout, key + " schema")
        (output / (key + "-schema.json")).write_text(json.dumps(rows, indent=2) + "\n")
        actual = {row.get("column_name"): row.get("data_type", "") for row in rows}
        missing = required[key] - set(actual)
        if missing:
            raise ValueError(f"{table} is missing required columns: {', '.join(sorted(missing))}")
        numeric = ({config["columns"]["amount"]} if key == "transactions" else
                   required[key] - {config["columns"]["user"], "time"})
        for name in numeric:
            if not re.match(r"^(tinyint|smallint|integer|int|bigint|real|double|float|decimal)", actual[name]):
                raise ValueError(f"{table}.{name} must be numeric; found {actual[name]}")
        schemas[key] = rows
    metric_columns = {row["column_name"] for row in schemas["metrics"]}
    allowed = VALUE_METRICS + (CHURN_METRICS if config["model_type"] == "bggg" else [])
    return schemas, [name for name in allowed if name in metric_columns]


def derive_warnings(config: dict, queries: dict, numeric_issues: list[str]) -> list[dict]:
    warnings = []
    def warn(code: str, message: str, severity: str = "warning") -> None:
        warnings.append({"code": code, "severity": severity, "message": message})
    overview = (queries.get("overview") or [{}])[0]
    for key in ("input_bad_ids", "input_bad_amounts", "input_bad_timestamps", "missing_prediction_ids",
                "duplicate_prediction_rows", "invalid_cltv", "negative_cltv", "invalid_percentiles", "invalid_churn", "orphan_prediction_customers"):
        if overview.get(key):
            warn("quality_" + key, f"{key}: {overview[key]}. Value analyses exclude invalid/negative CLTV and missing IDs; duplicate IDs are not silently deduplicated.", "error")
    age = overview.get("days_since_last_purchase")
    if isinstance(age, (int, float)) and age > config["thresholds"]["freshness_warning_days"]:
        warn("stale_input", f"Latest purchase is {age:g} days before the query date; this is historical/stale input, not automatically a current forecast.")
    if not overview.get("purchases"):
        warn("empty_input", "No transaction rows.", "error")
    if not overview.get("prediction_rows"):
        warn("empty_predictions", "No prediction rows.", "error")
    if (overview.get("total_predicted_value") or 0) <= 0:
        warn("zero_predicted_total", "Total valid nonnegative predicted value is zero; value-share percentages are null.")
    metrics = queries.get("metrics", [])
    if len(metrics) != 1:
        warn("metrics_row_count", f"Expected one metrics row; found {len(metrics)}. No run selection was inferred.", "error")
    if any(value is None for row in metrics for value in row.values()):
        warn("invalid_metrics", "A metrics field is null/non-finite.", "error")
    if any((row.get("churn_recall") is not None and row["churn_recall"] < 0.05) for row in metrics):
        warn("low_churn_recall", "Holdout churn recall is below 5% at the service's operating threshold; do not treat this as a production-ready churn classifier.")
    if numeric_issues:
        warn("non_finite_values", "Non-finite values converted to null at: " + ", ".join(numeric_issues[:20]), "error")
    if config["currency"] is None:
        warn("unknown_currency", "Currency is unspecified; monetary values use source amount units, with no currency symbol.", "info")
    warn("forecast_anchor_unverified", "TD time is output write time, not a verified forecast start date. The service's forecast anchor is not inferred.", "info")
    warn("thresholds_are_configured", "Value/risk bands are descriptive configured thresholds, not validated campaign policies.", "info")
    warn("eligibility_empirical", "Coverage by distinct purchase days is descriptive. Four purchase days matched one BGGG test; it is not a universal eligibility rule.", "info")
    if config.get("model_name") or config.get("run_context"):
        warn("labels_not_identity", "Model name and run context come from config labels, not verified table-to-model lineage.", "info")
    return warnings


def collect(config: dict, output: Path, workers: int = 3, dry_run: bool = False) -> Path:
    if output == HERE or HERE in output.parents:
        raise ValueError("Output directory must be outside the template directory (it holds SQL, logs and results)")
    output.mkdir(parents=True, exist_ok=False)
    schemas, names = ({}, None) if dry_run else check_schemas(config, output)
    sql_queries = build_queries(config, names)
    sql_dir, results_dir = output / "sql", output / "results"
    sql_dir.mkdir()
    results_dir.mkdir()
    for name, sql in sql_queries.items():
        (sql_dir / (name + ".sql")).write_text(sql)
    if dry_run:
        path = output / "query-plan.json"
        path.write_text(json.dumps({"schema_version": 1, "config": config, "queries": list(sql_queries), "note": "No tdx command executed; schema checks deferred."}, indent=2) + "\n")
        return path
    def execute(item: tuple[str, str]) -> tuple[str, list[dict], dict, list[str]]:
        name, _ = item
        path = sql_dir / (name + ".sql")
        result = run_tdx(["query", "-d", config["database"], "-f", str(path), "--limit", "200", "--json"])
        log_path, result_path = results_dir / (name + ".log"), results_dir / (name + ".json")
        log_path.write_text(result.stderr)
        require_success(result, name + " query")
        rows, issues = parse_result(result.stdout, name)
        result_path.write_text(json.dumps(rows, indent=2, allow_nan=False) + "\n")
        match = re.search(r"Job ID:\s*([A-Za-z0-9_-]+)", result.stderr)
        record = {"name": name, "job_id": match.group(1) if match else None,
                  "sql_path": str(path), "result_path": str(result_path), "log_path": str(log_path)}
        return name, rows, record, issues
    queries = {"risk_distribution": [], "value_risk": []}
    query_log, issues = [], []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for name, rows, record, found in pool.map(execute, sql_queries.items()):
            queries[name] = rows
            query_log.append(record)
            issues.extend(found)
    bundle = {"schema_version": 1, "generated_at": datetime.now(timezone.utc).isoformat(),
              "config": config, "queries": queries, "schema": schemas, "query_log": query_log,
              "warnings": derive_warnings(config, queries, issues)}
    path = output / "analysis.json"
    path.write_text(json.dumps(bundle, indent=2, allow_nan=False) + "\n")
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path, help="New output directory; must not exist")
    parser.add_argument("--workers", type=int, choices=(1, 2, 3, 4), default=3)
    parser.add_argument("--dry-run", action="store_true", help="Render SELECT SQL only; do not call tdx")
    args = parser.parse_args(argv)
    try:
        config = normalize_config(json.loads(args.config.read_text()))
        path = collect(config, args.output_dir.resolve(), args.workers, args.dry_run)
    except (ValueError, RuntimeError, OSError, subprocess.TimeoutExpired) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
