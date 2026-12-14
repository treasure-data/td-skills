# CLTV Visualization Instructions

## Dashboard and chat

For the standalone summary dashboard, follow `dashboard_template.md` and run the adjacent `generate-data.js` unchanged. Do not hand-edit the generated HTML or start a workflow to refresh the dashboard. Use the document-preview tool to display it when available.

For individual questions, use `render_chart` when it adds meaning: bar or horizontal-bar for value distributions and concentration, stacked-bar for value/risk cohorts, and a table for precise model metrics. Use separate charts rather than subplots. Prefer 3–5 charts for a broad analysis, fewer for a focused question. Only use an interactive React dashboard if the user specifically requests that format.

## Standards

- State the model type, horizon, scored population and as-of date.
- Use thousands separators for counts and two decimals for amount units. Do not invent a currency symbol when currency is unknown.
- Show churn as percentages, using enough decimals for very small values; do not round a small cutoff to zero. Counts of high-risk customers must come from the exact rule.
- Value tiers use service percentile cutoffs, not guaranteed population shares. Use deterministic CLTV ranking and an explicit rounded-up cohort size for exact top-N% concentration.
- Concentration cohorts are nested: top-1%, top-5%, top-10% and top-20% shares must not be summed or plotted as disjoint slices.
- Predicted CLTV is a forecast, not observed revenue or campaign lift. Risk bands are descriptive rules, not validated targeting policies.
- Compare value errors against their units and context. Normalized Gini is a ranking metric, not a prediction-accuracy percentage.
- Show calibration and recall alongside churn separation. A nearly empty high-risk cohort or compressed probabilities does not prove low business risk.
- Do not classify missing predictions as zero value. Show input and scored population together and explain observed purchase-day coverage.
- A score-table write date does not establish the forecast's calendar start date. Warn on stale transaction input even when scores were written recently.
- No time-series chart without archived run observations. Latest-output tables alone cannot establish improvement or drift.
- BGGG has churn; FLAML does not. Omit unavailable analyses explicitly instead of filling with zeros.
- Display invalid/duplicate/null values as a data-quality issue rather than silently presenting a healthy chart.

## Palette

Use the shared TD palette for chart series, in order:

```text
#B4E3E3, #ABB3DB, #D9BFDF, #F8E1B0, #8FD6D4, #828DCA
```

Use clear axis labels in business terms, legends for multiple series, and bold key numbers in the written interpretation. Avoid raw JSON in user-facing analysis. The reusable HTML may use a single sequential hue for value bars; color alone must not imply calibrated risk or production readiness.
