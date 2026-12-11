# Reusable CLTV output analysis and dashboard

Prepared with Treasure Work.

A read-only collector turns CLTV outputs into an aggregate JSON bundle, then a portable renderer creates a self-contained offline HTML dashboard and Markdown analysis. Reuse it with BGGG or FLAML outputs by changing configuration rather than code. No packages, JavaScript, hosted assets or server are required.

The dashboard contains four sections: **Overview**, **Value & concentration**, **Churn & review cohorts** (BGGG), and **Coverage, quality & provenance**. It includes configurable value bands, exact-rank concentration, service percentile deciles, coverage by distinct purchase days, all holdout metrics, data-quality checks and query-job provenance. It deliberately does not manufacture trends, causal lift, forecast anchors or currency labels.

## Safety properties

- Uses only the active `tdx` session. The collector passes no profile, site, credential or context override.
- Issues only `tdx describe` and `tdx query` (SELECT/WITH). It rejects any generated statement containing a write keyword.
- Outputs are aggregates only. It never exports per-customer IDs, names, emails or profile fields.
- Every query runs with the job ID, SQL, result and stderr log kept in the output directory.
- The output directory must be new and must be outside this template directory.

## Files

| File | Purpose |
|---|---|
| `collect_cltv.py` | CLI: validates config, checks schemas, runs aggregate queries, writes `analysis.json` |
| `config.example.json` | Neutral example config with placeholder names |
| `sql/*.sql` | Parameterised SELECT templates, one per analysis |
| `test_collector.py` | Offline unit tests; `tdx` is mocked and no data is queried |
| `render_dashboard.py` | Renderer for the bundle (see Rendering below) |
| `test_renderer.py` | Renderer tests |

## Config

Copy `config.example.json` and edit it. Unknown fields are rejected.

| Field | Meaning |
|---|---|
| `title` | Optional dashboard title (`null` to use the renderer default) |
| `database` | Database holding the three tables (simple SQL identifier) |
| `tables.transactions`, `tables.metrics`, `tables.predictions` | Table names; must be distinct |
| `columns.user`, `columns.amount`, `columns.timestamp` | Input column names (`columns.user` is also the prediction customer ID) |
| `horizon_months` | Integer 1–120; selects `pcltv_<n>month`, `pcltv_<n>month_pctile`, `pchurn_<n>month` |
| `model_type` | `bggg` (includes churn analyses) or `flaml` (value analyses only; no churn columns are referenced) |
| `model_name`, `currency` | Optional display labels. `currency: null` means unknown; monetary values use source units |
| `run_context` | Optional object of display-only labels. It is not verified lineage |
| `thresholds.value_low_percentile`, `value_high_percentile` | Value tiers on the percentile scale (0 < low < high < 100) |
| `thresholds.churn_low`, `churn_high` | Churn tiers (0 < low < high < 1), BGGG only |
| `thresholds.freshness_warning_days` | Warn when the latest purchase is older than this many days (≥ 0) |
| `value_bin_edges` | Fixed value bins: starts at `0`, strictly increasing, 2–20 values. The last bin is open-ended |

## CLI

First verify the intended account and region with `tdx status`; never switch or override a Treasure Work profile. Run from this directory, or use an absolute script path:

```bash
# Render SQL only; no tdx calls, no data access (use a different output dir for live collection)
python3 -I collect_cltv.py --config /path/to/config.json --output-dir /path/to/NEW_PREVIEW --dry-run

# Collect (requires the intended active tdx session)
python3 -I collect_cltv.py --config /path/to/config.json --output-dir /path/to/NEW_OUTPUT --workers 3
```

`--workers` accepts 1–4. Collection executes up to nine aggregate SELECTs plus three schema lookups, which consume query resources but do not modify TD data. Keep the tables unchanged during collection; separate queries are not an atomic snapshot. Preserve one output directory per run if you want future run-to-run comparisons.

`--output-dir` must not exist. Keep it outside this template directory.

Offline tests (no tdx needed):

```bash
python3 -I -B test_collector.py
python3 -I -B test_renderer.py
```

## Output directory

```text
analysis.json            the bundle (below)
sql/<name>.sql           exact SQL executed
results/<name>.json      query rows
results/<name>.log       stderr, including the TD job ID
<table>-schema.json      describe output for each table
<table>-schema.log
query-plan.json          dry-run only
```

## Bundle schema (`analysis.json`, schema_version 1)

- `schema_version`, `generated_at` (UTC ISO timestamp)
- `config`: normalised config
- `queries`:
  - `overview` (1 row): `purchases`, `customers_in_transactions`, `first_purchase_utc`, `last_purchase_utc`, `history_months`, `days_since_last_purchase`, `checked_date`, `input_bad_ids`, `input_bad_amounts`, `input_bad_timestamps`, `prediction_rows`, `scored_customers`, `valid_value_rows`, `missing_prediction_ids`, `duplicate_prediction_rows`, `invalid_cltv`, `negative_cltv`, `invalid_percentiles`, `invalid_churn` (null for flaml), `total_predicted_value`, `mean_cltv`, `min_cltv`, `max_cltv`, `score_write_time_min_utc`, `score_write_time_max_utc`, `coverage_pct`, `orphan_prediction_customers`
  - `quantiles` (1 row): `p1`, `p10`, `p25`, `p50`, `p75`, `p90`, `p95`, `p99`
  - `concentration` (rows for 1, 5, 10, 20): `top_pct`, `customers`, `predicted_value`, `value_share_pct`. Ranking is exact and tie-broken by customer ID.
  - `deciles` (1–10, low to high): `decile`, `customers`, `mean_cltv`, `total_predicted_value`, `mean_churn`
  - `value_distribution` (one row per configured bin): `bin_index`, `bin_label`, `customers`, `total_predicted_value`
  - `risk_distribution` (Low/Medium/High; `[]` for flaml): `risk_band`, `customers`, `total_predicted_value`, `mean_churn`
  - `value_risk` (3×3 grid; `[]` for flaml): `value_band`, `risk_band`, `customers`, `total_predicted_value`, `mean_cltv`, `mean_churn`
  - `coverage` (purchase-day bands `1`, `2`, `3`, `4–5`, `6–10`, `11+`): `purchase_day_band`, `customers`, `scored_customers`, `coverage_pct`
  - `metrics` (1 row): every service metric present in the metrics table. FLAML reports value metrics only.
- `schema`: `transactions`, `predictions`, `metrics`, each the `tdx describe` rows
- `query_log`: `name`, `job_id`, `sql_path`, `result_path`, `log_path` per query
- `warnings`: `code`, `severity` (`info`/`warning`/`error`), `message`

Non-finite values become `null` with a warning. Numeric strings from `tdx` are converted to numbers. Band labels stay text.

## Rendering

Create a bundle with the collector, then render it into a new empty folder:

```bash
python3 -I render_dashboard.py --input /path/to/NEW_OUTPUT/analysis.json --output-dir /path/to/NEW_RENDER_DIR
```

This writes `dashboard.html` (offline, escaped content, responsive layout, print styles, local section navigation) and `analysis.md`, and refuses to overwrite existing files. Open the HTML in a browser or with Treasure Work's document preview. The HTML is a static snapshot, not a live database connection. The Markdown provides a concise interpretation; the HTML includes the complete aggregate breakdowns and audit trail. No report is published or uploaded automatically.

The renderer is not a prerequisite for another dashboard system: `analysis.json` is a documented, platform-independent aggregate bundle. Configure `model_type: "flaml"` to omit churn queries and show an explicit not-applicable explanation rather than invented probabilities. Currency, model name and run context are display labels, not verified model lineage.

Keep customer-specific configs, data bundles and generated reports outside this public template (and out of normal commits). `config.example.json` contains no account-specific values.

## Interpretation limits

- TD `time` values are write times for scored rows. They are not verified forecast-anchor dates.
- Value and risk bands are descriptive configured thresholds, not validated policies.
- Coverage by purchase days is descriptive. It does not establish a universal eligibility rule.
- Churn metrics are service holdout figures. Check calibration and recall before using churn scores operationally.
- Stale input, unverified currency and labels that are not lineage are all surfaced as warnings. They are not corrected automatically.
