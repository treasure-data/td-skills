# CLTV — Workflow Setup

Start with `project_templates/workflow_template/README.md` (structure, what each parameter means, outputs) and `config.yml` (exact names and syntax). This file covers only what the template cannot: how to choose values from the customer's data, the deploy details, and the validation checks. Model mechanics and API limits: `references/ai-signals-guide.md`.

## 1. Discovery queries (Phase 1, and before writing the config)

Run these in one shell command, `tdx query -d <database> "…"`. Replace `<database>.<table>`, `<purchase filter>` (found in Phase 1) and the example column names (`customer_id`, `order_amount`, `time`) with the source's names. TD's `time` column is epoch seconds; if the source timestamp is already a TIMESTAMP, drop `from_unixtime`.

```sql
-- A. Shape: purchases, customers, span in months, non-positive amounts
SELECT COUNT(*) AS purchases,
       COUNT(DISTINCT customer_id) AS customers,
       from_unixtime(MIN(time)) AS first_at,
       from_unixtime(MAX(time)) AS last_at,
       DATE_DIFF('month', from_unixtime(MIN(time)), from_unixtime(MAX(time))) AS span_months,
       COUNT_IF(order_amount <= 0) AS non_positive_amount,
       COUNT_IF(order_amount IS NULL) AS null_amount
FROM <database>.<table>
WHERE <purchase filter>;

-- B. Repeat purchasing: discovery counts, not an exact scoring eligibility rule
SELECT COUNT(*) AS customers,
       COUNT_IF(n >= 2) AS repeat_buyers,
       COUNT_IF(n >= 3) AS with_3_plus_purchases,
       ROUND(AVG(n), 2) AS avg_purchases
FROM (SELECT customer_id, COUNT(*) AS n
      FROM <database>.<table>
      WHERE <purchase filter> AND order_amount > 0
      GROUP BY customer_id);

-- C. Freshness: how recent is the last purchase
SELECT from_unixtime(MAX(time)) AS last_at,
       DATE_DIFF('day', from_unixtime(MAX(time)), CURRENT_TIMESTAMP) AS days_since_last
FROM <database>.<table>
WHERE <purchase filter>;
```

Record in `project_state.md`: the source table and columns, the purchase rule, span in months, first and last purchase, customers, repeat buyers and customers with 3+ purchases, non-positive and null amounts, days since the last purchase, and the currency.

## 2. Choosing the config values

| Parameter | How to choose it from the data |
|---|---|
| `source_table` | The purchase table from Phase 1 (`database.table`). If purchases live in several tables, write a `UNION ALL` in `sql/transactions.sql` and keep `source_table` pointing at the main table |
| `sql/transactions.sql` | One row per positive purchase. Filter the purchase rule (order status, channel), net refunds and voids, drop null customer IDs. Grain: one row per order; combine order lines before counting purchases. Store the purchase time as a UTC date-time string (`td_time_format` for epoch input); TD tables cannot persist native Trino TIMESTAMP columns. Cast strings to TIMESTAMP only inside discovery and validation queries |
| `user_column`, `amount_column`, `timestamp_column` | Keep the template names unless the customer already uses them in the output. The SQL aliases must match |
| `model_type` | `bggg` when repeat purchasing is regular and the history is shorter; `flaml` when history supports fitting plus two label windows and a tuned ranking or value model is worth the search. Preserving 24 fitting months at a 6-month horizon takes about 36 months total, a practical target rather than a hard service minimum. Start with `bggg` when the requirements do not say |
| `prediction_period` | The planning horizon the business budgets on, within the limits in the model guide §7. Rules of thumb (ours, not the public docs): 3 months when the span is under 12 months; 6 months when it is 12 months or more; 12 months only when the span is at least 36 months, and say the 12-month forecast is directional. For `flaml`, the span must allow two periods of label windows (§7 of the model guide) |
| `min_transactions` | Keep the floor (3) for this service/model repeat-purchase eligibility parameter. Training uses calibration history; validate actual prediction coverage against the full input, not a raw-row estimate. Raise it only if the requirements exclude occasional buyers, and say so in the requirements |
| `model_name` | `cltv_<model_type>_<n>m` (for example `cltv_bggg_6m`), with the project prefix in place of `cltv` when there is one (`-` → `_`). Unique per account: a retrain under the same name replaces that model, so never reuse a name from another project |
| `optimization_goal` (flaml) | `ranking` when the use is picking top customers; `value` when forecasting revenue or budgets |
| `time_budget` (flaml) | Keep the template value for the first pass. Longer budgets are a Phase 4 test |
| `sink_database` | Name gate: the database must hold no `cltv_*` tables from another project (the output names are fixed). Otherwise use `cltv_<prefix>` as the database |
| `ml_batch_api_endpoint` | The account's region (`tdx status`); the regional endpoints are in the workflow README |

## 3. Deploy details

- **Authentication:** none to set. Send the workflow-injected `${secret:td.apikey}` unchanged. Adding another `TD1 ` prefix caused `API Key is invalid` in the integration test; the unchanged value passed authentication. Never ask the user for a key.
- **Account enablement:** both `cltv_train` and `cltv_predict` must be enabled. A response such as `Account parameter 'cltv_train' is not enabled` is an account entitlement blocker, not a data or credential error. Stop retries and ask an account administrator to enable the named solution.
- **Schedule and failure e-mail:** commented in `cltv_launch.dig`, `train.dig` and `predict.dig`. Leave them commented on the first pass. When the user asks, uncomment one schedule in `cltv_launch.dig` (retrain and score together), or in `train.dig` and `predict.dig` for separate cadences, never both.
- **Run time:** `bggg` takes minutes; `flaml` takes about `time_budget` plus overhead. Tell the user before the run.
- **Push and run:** `../../shared/push_pattern_td_workflows.md`. The entry point is `cltv_launch.dig`; `train.dig` and `predict.dig` can run alone.
- **Output tables are replaced each run.** The workflow drops them before the API writes. If the first run fails on an output table, check it with `tdx describe` and report it; see the troubleshooting table in the model guide.

## 4. Validate

Run after the first run and after every approved re-run. Inspect the output schemas first. Replace `<db>`, `<customer>`, `<timestamp>` and `<n>` with the configured database, customer column, transaction timestamp column and `prediction_period`; use the configured table names if they differ from the defaults below. Run the first block for either model type; the second block is **BGGG only**, because FLAML has no churn columns.

```sql
-- 1. Training: read the metrics and check the five value metrics explicitly
SELECT * FROM <db>.cltv_metrics;
SELECT COUNT(*) AS metric_rows,
       COUNT_IF(rmse IS NULL OR NOT is_finite(rmse)
             OR mae IS NULL OR NOT is_finite(mae)
             OR label_gini IS NULL OR NOT is_finite(label_gini)
             OR model_gini IS NULL OR NOT is_finite(model_gini)
             OR normalized_gini IS NULL OR NOT is_finite(normalized_gini)) AS invalid_metric_rows
FROM <db>.cltv_metrics;

-- 2. Predictions: nonempty, unique customer IDs and finite, in-range values
SELECT COUNT(*) AS rows_written,
       COUNT(DISTINCT <customer>) AS customers,
       COUNT_IF(<customer> IS NULL OR TRIM(CAST(<customer> AS VARCHAR)) = '') AS bad_ids,
       COUNT_IF(pcltv_<n>month IS NULL OR NOT is_finite(pcltv_<n>month)) AS bad_cltv,
       COUNT_IF(pcltv_<n>month_pctile IS NULL
             OR NOT is_finite(CAST(pcltv_<n>month_pctile AS DOUBLE))
             OR pcltv_<n>month_pctile NOT BETWEEN 0 AND 100) AS bad_pctile,
       COUNT_IF(pcltv_<n>month < 0) AS negative_cltv,
       ROUND(AVG(pcltv_<n>month), 2) AS avg_cltv
FROM <db>.cltv_predictions;

-- 3. Coverage: observed distinct purchase days, not an assumed raw-row threshold
WITH purchase_days AS (
  SELECT <customer>, COUNT(DISTINCT CAST(TRY_CAST(<timestamp> AS TIMESTAMP) AS DATE)) AS days
  FROM <db>.cltv_transactions
  WHERE <customer> IS NOT NULL
  GROUP BY <customer>
), scored AS (
  SELECT DISTINCT <customer> FROM <db>.cltv_predictions
)
SELECT b.days, COUNT(*) AS input_customers, COUNT(s.<customer>) AS scored_customers
FROM purchase_days b LEFT JOIN scored s ON b.<customer> = s.<customer>
GROUP BY b.days ORDER BY b.days;
```

```sql
-- BGGG only: do not run either query for FLAML
SELECT COUNT_IF(pchurn_<n>month IS NULL OR NOT is_finite(pchurn_<n>month)
             OR pchurn_<n>month NOT BETWEEN 0 AND 1) AS bad_churn
FROM <db>.cltv_predictions;

SELECT COUNT_IF(churn_auc IS NULL OR NOT is_finite(churn_auc)
             OR churn_precision IS NULL OR NOT is_finite(churn_precision)
             OR churn_recall IS NULL OR NOT is_finite(churn_recall)
             OR churn_f1 IS NULL OR NOT is_finite(churn_f1)
             OR churn_brier_score IS NULL OR NOT is_finite(churn_brier_score)
             OR churn_ece IS NULL OR NOT is_finite(churn_ece)) AS invalid_churn_metric_rows
FROM <db>.cltv_metrics;
```

Pass when:

- metrics contain exactly one row and every applicable metric is nonnull and finite;
- predictions are nonempty, `rows_written = customers`, and invalid IDs, CLTV, percentile and applicable churn counts are zero. Report negative values separately and investigate before accepting them;
- coverage is explained against actual input history and observed purchase-day groups. In one BGGG test with `min_transactions: 3`, the scored cohort exactly matched at least four distinct purchase days over full history; do not assume this is a universal rule. A large gap is not itself proof that source filters are wrong, and unscored customers are not zero-value customers.

Record results, remaining quality limitations and the run's session in `project_state.md`. Technical validity does not establish useful churn recall, calibration or business readiness.

If a check fails, diagnose the cause in the working copy and obtain approval for any changed deployment or re-run. Do not change the output tables by hand.
