# CLTV Summary Dashboard — Build & Data Guide

A standalone HTML snapshot of the latest CLTV outputs: value distribution and concentration, churn review cohorts for BGGG, purchase-day coverage, model metrics, quality and freshness. The dashboard uses the same installed-agent generator pattern as NBP, NBA AI Signals and RFM.

> **Use as-is.** The generator and HTML template are maintained together. During an engagement, copy both unchanged with the agent blueprint; fill project placeholders only in Markdown files. Generate the dashboard with the command below. Do not edit the generated HTML, redesign it, or run browser/screenshot QA. If the generator fails or the output looks wrong, report it. Without Node.js, chat analysis still works but HTML generation is unavailable.

## 1. Generate with `generate-data.js`

Run from the Work Folder root, after checking the intended active account and region with `tdx status`. Never switch or override the Treasure Work profile.

```bash
node ".claude/skills/{{agent_name}}/references/generate-data.js" "{{sink_database}}" "{{project_slug}}" "{{project_name}}" \
  --horizon {{prediction_period}} --model-type {{model_type}} --model-name "{{model_name}}" \
  --transactions-table "{{transactions_table}}" --metrics-table "{{metrics_table}}" --predictions-table "{{predictions_table}}" \
  --user-column "{{user_column}}" --amount-column "{{amount_column}}" --timestamp-column "{{timestamp_column}}" \
  -o "{{engagement_dir}}/dashboards/cltv_summary_dashboard.html"
```

Add `--currency` only when the amount's currency or unit label is confirmed in `business-context.md`. Otherwise amounts remain source units with no invented currency symbol. Review model type, horizon, table and column arguments against the deployed workflow copy before collecting data.

| Parameter | Default | Meaning |
|---|---|---|
| Argument 1 | Required | Sink database holding input, metrics and predictions |
| Argument 2 | `cltv` | Project slug, used for default output location |
| Argument 3 | Title-cased slug | Project display name |
| `--horizon` | `6` | Integer forecast months, selecting `pcltv_<n>month` columns |
| `--model-type` | `bggg` | `bggg` includes churn analyses; `flaml` does not query churn |
| `--model-name` | Unspecified | Display label only, not verified table-to-model lineage |
| `--transactions-table` | `cltv_transactions` | Purchase input table |
| `--metrics-table` | `cltv_metrics` | Holdout metrics table |
| `--predictions-table` | `cltv_predictions` | Latest scored customer output |
| `--user-column` | `user_id` | Customer ID in input and predictions |
| `--amount-column` | `amount` | Input purchase amount |
| `--timestamp-column` | `timestamp` | Input purchase date-time string |
| `--currency` | Unknown | Confirmed amount-unit label; no currency conversion |
| `-o`, `--output` | `agent_outputs/<project_slug>/dashboards/cltv_summary_dashboard.html` | Rendered HTML path |
| `-t`, `--template` | Adjacent `dashboard_template.html` | Runtime HTML template |
| `--dry-run` | Off | Show SELECT query plan without accessing TD or writing a report |
| `--overwrite` | Off | Explicitly replace an existing output file; preserve it or use a new path unless refresh/replacement is authorized |
| `-v`, `--verbose` | Off | Query progress diagnostics |

The generator validates identifiers and schemas, runs aggregate SELECTs, computes findings and fills the HTML template. It performs no database writes, customer-profile lookups, workflow runs, model training, schedules, activations or publication. Keep tables unchanged while collecting: the separate queries are not an atomic snapshot.

Open the result with Treasure Work's document preview if available, or provide its absolute local path. It is offline HTML; it requires no CDN, external fonts or network requests. Generating a dashboard refreshes only the snapshot, not transaction history or the trained model. An existing report is not replaced unless `--overwrite` is explicitly supplied; prefer a new output filename when keeping earlier runs for comparison.

## 2. Aggregate queries

| Query | Sources | Powers |
|---|---|---|
| Overview | Transactions + predictions | Purchase history/freshness, scoring coverage, invalid IDs/values, duplicates, orphan predictions, score-table write time |
| Quantiles | Predictions | P1, P10, P25, P50, P75, P90, P95, P99 CLTV |
| Concentration | Predictions | Exact-ranked top 1%, 5%, 10%, 20% shares, deterministic tie-breaking |
| Deciles | Predictions | Service percentile bands, counts, mean/sum CLTV |
| Value distribution | Predictions | Descriptive amount bands |
| Coverage | Transactions + predictions | Scoring coverage by distinct purchase days |
| Metrics | Metrics | Applicable finite value and BGGG churn holdout metrics |
| Risk distribution | Predictions, BGGG only | Churn below 10%, 10–<50%, and at least 50% |
| Value × risk | Predictions, BGGG only | Percentile-tier × churn-band counts and predicted value |

Only aggregated results enter the HTML. Customer IDs are used internally for joins and ranking but are not exported. Missing required tables/columns cause an error, not a healthy empty dashboard. Missing/invalid values, duplicates, stale input and weak churn recall must remain visible.

## 3. Sections and interpretation

- **Overview:** scored population, total and median predicted value, normalized Gini, findings, model/config labels and provenance.
- **Value & concentration:** quantiles, amount distribution, exact-ranked shares and service percentile bands. Rounded percentiles and ties mean a cutoff of 80 is not necessarily exactly the top 20%.
- **Churn & review cohorts:** BGGG risk bands and value/risk matrix, with holdout calibration/recall context. FLAML shows an explicit not-applicable note; do not invent probabilities.
- **Coverage, quality & provenance:** excluded customers, purchase-day groups, all applicable metrics, quality/freshness warnings and query-job audit. Unscored customers are not zero value. An observed four-purchase-day scoring threshold is empirical, not a universal eligibility contract.

A total of predicted CLTV is not booked revenue, incremental treatment lift or a full-population revenue commitment. A value/risk cell is a review cohort, not validated lost revenue or retention ROI. Do not multiply churn by CLTV and present the product as causal impact. TD `time` is an output write timestamp, not a verified forecast anchor. Tables hold latest outputs only: do not invent run-to-run improvements or future calendar windows from write time.

The generator also accepts `--data-file <aggregate-bundle.json>` for an offline render from a previously collected compatible snapshot. That mode never queries TD and must be presented with the snapshot's original as-of date, not as refreshed data. Keep all project configs, data and rendered output outside the installed agent/template source; sharing an agent must not share its customer data.
