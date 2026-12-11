# AI Signals CLTV — Model Guide

Read this for any task about the AI Signals CLTV model: how it works, what the API accepts, how to choose the model type and horizon, how to read the metrics, or how to change the input or output tables. The workflow template (`config.yml`, `train.dig`, `predict.dig`) is the source of truth for what this setup sends today; this guide covers what the API accepts and how the model behaves.

**Public documentation:** https://docs.treasure.ai/products/customer-data-platform/machine-learning/ai-signals/cltv-ai-signals — after answering a question about the model from this guide, share this link and tell the user they can find more detail in the public AI Signals documentation.

## 1. What it does

Forecasts how much each existing repeat customer will spend over a future window — the **horizon**, `prediction_period` months (typically 3, 6 or 12). It reads the transaction history directly, with no pre-aggregation, and returns per customer:

- a **predicted CLTV** over the horizon (`pcltv_<n>month`), in the unit of the amount column,
- a **percentile rank** against all scored customers (`pcltv_<n>month_pctile`, 0–100),
- a **churn probability** for the same window (`pchurn_<n>month`, 0–1) — probabilistic model only.

It is for **existing repeat customers**. Prospects with no purchase history are not scored; that needs other signals (ad clicks, page views, cart activity) and separate models.

## 2. Model types

| `model_type` | Approach | Best for | Produces churn | Main trade-off |
|---|---|---|---|---|
| `bggg` (default) | Probabilistic: BG/NBD for purchase frequency and recency, Gamma-Gamma for spend | Steady repeat-purchase patterns, shorter histories, interpretable parameters | Yes | Assumes regular purchase behaviour |
| `flaml` | AutoML: searches model configurations for the chosen goal | Rich transaction history; tuning toward a goal | No | Needs a longer history: dual cutoff shortens the training window |

- **`bggg` first.** It is the default and the one with churn output. Move to `flaml` when the history supports it and a tuned value or ranking model is worth the cost.
- **`flaml` goals** (`optimization_goal`): `ranking` maximises the Gini coefficient and orders the top customers correctly (use it to pick top customers); `value` minimises the prediction error, RMSE (use it when forecasting revenue or budgets). `time_budget` is the number of seconds of search (default 60): longer budgets try more configurations.
- The two types are evaluated on the same holdout metrics, so running both on the same data is a fair comparison. Each run needs its own `model_name`.

## 3. Input table

One row per purchase. The column names are set by the parameters below; the template maps them in `sql/transactions.sql`.

| Column (parameter) | Default name | Requirement |
|---|---|---|
| customer ID (`user_column`) | `user_id` | Identifies the customer; must not be null |
| amount (`amount_column`) | `amount` | **Positive.** Negative or zero amounts produce errors |
| timestamp (`timestamp_column`) | `timestamp` | UTC purchase date-time stored as a parseable string. Native Trino TIMESTAMP columns cannot be persisted in a TD table; use casts only inside queries. Mixed time zones shift recency, which both models depend on |

Rules that matter in practice:

- **Repeat-purchase eligibility:** `min_transactions` is a service/model eligibility parameter (floor 3). Training eligibility uses calibration history; the prediction cohort must be checked against the full scoring input rather than inferred from a raw-row calibration count. In one BGGG integration test with `min_transactions: 3`, predictions exactly matched customers with at least four distinct purchase days over full history, consistent with three repeat purchase days after the first. That observation is not a universal implementation contract. Report empirical coverage; unscored customers are not zero-value customers.
- **Net out refunds, voids and promotional credits upstream**, so every row is a positive purchase value.
- **Freshness.** Stale data makes every customer look inactive, which biases predictions downward and inflates apparent churn. Match the refresh cadence to the campaign cadence.
- **Length of history.** Allow fitting history plus both label windows for `flaml` (§7). For example, keeping 24 months for fitting with a 6-month horizon takes about 36 months total; this is a practical planning target, not a hard service minimum. `bggg` works with shorter histories, provided the holdout leaves enough calibration data.

## 4. Parameters

The workflow template's `config.yml` is the source of truth for what this setup sends. The API parameters:

**Training (`solution_name: cltv_train`)** — output is the metrics table.

| Parameter | Type | Default | Notes |
|---|---|---|---|
| `input_table` | string | — | Transactions table, `db.table` |
| `output_table` | string | — | Metrics table |
| `model_name` | string | — | Name to register the model under; the same name loads it at prediction. Unique per account |
| `model_type` | string | `bggg` | `bggg` or `flaml` |
| `user_column` | string | `user_id` | Customer ID column |
| `amount_column` | string | `amount` | Positive purchase amount |
| `timestamp_column` | string | `timestamp` | Purchase time |
| `prediction_period` | int | 3 | Horizon in months. Set at training only |
| `min_transactions` | int | 3 | Floor 3 |
| `split_strategy` | string | auto | Leave unset: it binds to the right strategy for the model type |
| `optimization_goal` | string | `ranking` | flaml only; ignored by bggg |
| `time_budget` | int | 60 | flaml only, seconds; ignored by bggg |

**Prediction (`solution_name: cltv_predict`)** — output is one row per customer.

| Parameter | Notes |
|---|---|
| `input_table`, `output_table` | As above |
| `model_name`, `model_type` | Must match the training run |
| `user_column`, `amount_column`, `timestamp_column` | As above |

The horizon is **not** a prediction parameter: `cltv_predict` inherits `prediction_period` from the registered model. A different horizon needs a new training run under a new `model_name`.

## 5. Workflow calls

Each step is an HTTP call to the ml-batch-api. Regional endpoints: the workflow README's Configuration section.

```yaml
+train_cltv:
  http>: ${ml_batch_api_endpoint}/v1/runs
  method: POST
  headers:
    - authorization: ${secret:td.apikey}
    - X-TD-ML-SESSION-ID: ${session_id}
    - X-TD-ML-ATTEMPT-ID: ${attempt_id}
  store_content: true          # the poll reads the run id from this response
  content:
    input_table: ${sink_database}.${transactions_table}
    output_table: ${sink_database}.${train_output_table}
    solution_name: cltv_train
    solution_arguments: { model_name: ..., model_type: ..., prediction_period: 6, ... }

+wait_for_training:            # 408 while RUNNING; the retry waits for 200
  http>: ${ml_batch_api_endpoint}/v1/runs/${JSON.parse(http.last_content)['id']}/status
  method: GET
  headers:
    - authorization: ${secret:td.apikey}
```

Keep the poll directly after the submit. Pass the workflow-injected `${secret:td.apikey}` unchanged: no manual secret setup and no added `TD1 ` prefix. The CLTV public quick start shows an explicit prefix, but adding it to the injected workflow value failed authentication in the integration test; passing the value unchanged reached the account enablement check.

## 6. How it works

**Single cutoff (`bggg`).** The timeline is split once. The **calibration** period fits the behavioural parameters; the **holdout**, the last prediction period, is used to evaluate predictions. A probabilistic model needs no labelled examples, so one split is enough.

**Dual cutoff (`flaml`).** The timeline is split at two points, T1 and T2. Features are computed up to T1 and labels come from the window after it, to train the model as it would have run at T1; features up to T2 and the window after T2 evaluate it. This stops the model seeing outcomes it could not have known, so the evaluation is honest.

Worked example: a 36-month history (Jan 2022 – Dec 2024) with a 6-month horizon.

| Strategy | Window | Range |
|---|---|---|
| Single cutoff (`bggg`) | Calibration | Jan 2022 – Jun 2024 (30 months) |
| Single cutoff (`bggg`) | Holdout | Jul 2024 – Dec 2024 |
| Dual cutoff (`flaml`) | Training features (to T1) | Jan 2022 – Dec 2023 (24 months) |
| Dual cutoff (`flaml`) | Training labels (T1 to T2) | Jan 2024 – Jun 2024 |
| Dual cutoff (`flaml`) | Evaluation features (to T2) | Jan 2022 – Jun 2024 |
| Dual cutoff (`flaml`) | Evaluation labels (after T2) | Jul 2024 – Dec 2024 |

## 7. Choosing the prediction period

`prediction_period` is the setting most often wrong, because its safe range depends on the history span (the number of months the data covers) and on the model type. The workflow's `assert_horizon` guard enforces the hard limits.

| Model | Split | Hard maximum | What the split consumes |
|---|---|---|---|
| `bggg` | Single cutoff | span − 1 month | The holdout takes one period; calibration = span − `prediction_period` |
| `flaml` | Dual cutoff | span / 2 | Training and evaluation labels each take one period; the feature window = span − 2 × `prediction_period` |

For a 36-month span: 35 months for `bggg`, 18 months for `flaml`. The hard maximum leaves almost no data to fit on. Stay well inside it.

**Practical range** (what to plan with):

- `bggg`: the holdout takes one period from the end. A 36-month span with a 12-month period still leaves 24 months to fit on.
- `flaml`: the timeline gives up two periods. A 36-month span with a 12-month period leaves 12 months of fit data, which is thin. A practical target of 24 fitting months plus two 6-month label windows requires about 36 months in total (24 + 2 × 6), not 24. This is a planning recommendation, not a hard service minimum; the workflow guard remains `prediction_period <= span / 2`. For a short history, shorten `prediction_period` rather than override the split.
- Do not override `split_strategy` to `single_cutoff` for `flaml`: it causes temporal leakage and makes the metrics unreliable.
- Longer horizons are less certain. Twelve-month CLTV is harder to predict than three-month CLTV: treat it as directional.

## 8. Reading the metrics

`cltv_train` writes one row to the metrics table, scored on the holdout period.

| Field | Type | Meaning |
|---|---|---|
| `rmse` | DOUBLE | Root mean squared error of CLTV predictions on the holdout, in the amount column's unit |
| `mae` | DOUBLE | Mean absolute error, same unit. A large gap to RMSE means a few customers are badly mispredicted |
| `label_gini` | DOUBLE | Gini of the true holdout values: a ceiling on how rankable the base is |
| `model_gini` | DOUBLE | Gini of the model's predictions |
| `normalized_gini` | DOUBLE | `model_gini` / `label_gini`. Closer to 1.0 is better ranking |
| `churn_auc` | DOUBLE | **bggg only.** Separation of churners from non-churners |
| `churn_precision`, `churn_recall`, `churn_f1` | DOUBLE | **bggg only.** At a fixed 0.5 threshold; say less if you plan to act on another cut-off |
| `churn_brier_score`, `churn_ece` | DOUBLE | **bggg only.** Calibration: lower is better. Does a stated 0.30 mean a 30 % churn rate? |

How to judge:

- **Judge on the goal you optimised.** Ranking (`bggg`, or `flaml` with `ranking`, or picking top customers): `normalized_gini`. Value (`flaml` with `value`, or revenue forecasting): `rmse` and `mae`. A model can rank well and predict amounts poorly, or the reverse.
- **Scale.** Read RMSE and MAE against the average predicted CLTV. An RMSE of 40 is small when the average is 500 and large when it is 50.
- **Check `label_gini`.** If it is low, value is spread evenly and little ranking signal exists, which caps any model.
- **Churn (bggg).** `churn_auc` for ranking by risk; Brier and ECE for whether the probabilities are calibrated.
- **Comparing models.** Compare `bggg` and `flaml` on the same data and holdout. Dual-cutoff `flaml` metrics are the more honest ones; a single-cutoff `flaml` run looks better only because of leakage.

## 9. Interpret and use

- **Percentile tiers.** A customer at 92 ranks around the 92nd percentile among scored customers. Typical cutoff audiences are very high value at `pctile >= 80`, VIP at `pctile >= 99`, and low value below 20. Rounded percentiles and ties mean these are not exact top-20%, top-1% or bottom-20% cohorts. Use deterministic rank and an explicit cohort size for exact concentration calculations.
- **Value × churn (bggg).** High predicted CLTV with high churn probability is the most urgent win-back target: valuable if kept, at risk of leaving.
- **Segments.** The output table joins to the customer table, so `pcltv_<n>month` and `pcltv_<n>month_pctile` become Parent Segment attributes for segments and activation (Journeys, Triggers, Personalization).
- **Features for other models.** CLTV scores can feed next best action, lookalike and propensity models.
- **Schedule.** Score on the campaign cadence: weekly for fast-moving retail, monthly or quarterly for lower-frequency categories. Retrain when the history changes materially (a new season, a new pricing model).

## 10. Diagnostics and limits

- **Customers missing from the predictions.** Validate service/model repeat eligibility against actual scoring coverage, including distinct purchase-day counts (§3); a raw-row calibration count is not an exact prediction rule. Check exclusions and source filters without assuming a coverage gap proves they are wrong.
- **Negative or zero amounts.** Fail the run. Net out refunds and vouchers in `sql/transactions.sql`.
- **Mixed time zones.** Shift recency. Normalise timestamps upstream.
- **Stale data.** Biases every customer toward inactivity. Check `max(timestamp)` against today before reading the output.
- **Accuracy depends on history.** `bggg` needs enough purchase intervals per customer to estimate its parameters; `flaml` needs the history in §7.
- **Forecast uncertainty.** Less trust in longer horizons. Revisit long-horizon predictions more often.

## 11. Common changes

| Goal | Change |
|---|---|
| Different horizon | New `prediction_period` and a new `model_name` in `config.yml`; retrain (the predict step inherits the horizon from the model) |
| Compare `bggg` and `flaml` | Change `model_type` and `model_name` (new name), re-run; record the first run's metrics first, since the output tables are replaced |
| Churn probability | Use `bggg`. `flaml` produces no churn |
| Optimise for revenue, not ranking | `flaml` with `optimization_goal: value` |
| Shorter or longer history | Filters in `sql/transactions.sql` (date range) and `prediction_period` within the limits in §7 |
| Refunds, cancelled orders, vouchers | `sql/transactions.sql` (net out or exclude before the table is built) |
| Keep metrics or score history | Copy `cltv_metrics` or `cltv_predictions` to a dated table after each run |

## 12. Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| `API Key is invalid` on submit | Header modified, expired credentials, or wrong region | Pass `${secret:td.apikey}` unchanged, check the region, and use Treasure Work Settings → Re-authenticate if credentials need refreshing. Never paste keys into chat or config |
| `Account parameter 'cltv_train' is not enabled` (or `cltv_predict`) | The account lacks that solution entitlement | Stop retries; an account administrator must enable the named solution. Check both train and predict before resuming |
| `Column type: timestamp(3) not supported` during input creation | SQL tries to persist a native Trino TIMESTAMP column | Format the purchase time as a UTC date-time string; cast it back only inside queries |
| `assert_horizon` fails | `prediction_period` too long for the history span | Shorten it, or use `bggg` for a short history (§7) |
| Run fails on the input | Negative or zero amounts, null customer IDs, wrong column names | Fix `sql/transactions.sql` and the three column names in `config.yml` |
| Fewer customers scored than in the source | Service/model repeat-purchase eligibility excludes some customers | Compare actual coverage by purchase days and input exclusions; do not equate an unscored customer with zero value or infer a raw-row eligibility rule |
| Output table missing or not replaced as expected | The API's table handling is not stated in the public docs; the template drops the outputs before each run | Check the first run's output with `tdx describe`; if the API needs the table to exist, remove the reset step in `train.dig` / `predict.dig` |
| Metrics look too good (flaml) | Single-cutoff split used (leakage) | Keep the dual-cutoff default; do not override `split_strategy` |
| Predicted values look too low | Stale data, or refunds not netted | Refresh the input; check `max(timestamp)` and `sql/transactions.sql` |
