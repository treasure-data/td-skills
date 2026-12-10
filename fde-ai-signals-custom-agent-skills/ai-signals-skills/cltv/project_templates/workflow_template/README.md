# CLTV (Customer Lifetime Value) — Workflow Template

## Overview

Forecasts how much each existing repeat customer will spend over the next `prediction_period` months, ranks them by a percentile, and (with the probabilistic model) estimates the probability that they stop purchasing in that window. It reads transaction history directly, so there is no pre-aggregation: `sql/transactions.sql` builds one row per positive purchase, the AI Signals CLTV service trains and evaluates a model on that table, then scores every customer.

Two runs, one entry point: `cltv_launch.dig` builds the transactions table, checks it, trains (`train.dig`) and then scores (`predict.dig`). Each sub-workflow can also run alone.

## Workflow Structure

Run order, starting from `cltv_launch.dig` (the entry point):

| File | What it does |
|---|---|
| `cltv_launch.dig` | Entry point. Builds the transactions table from `sql/transactions.sql`, guards it (not empty; the horizon fits the history), then calls `train.dig` and `predict.dig` |
| `sql/transactions.sql` | The project's transaction definition: source tables, purchase rule, refunds, grain. Rewritten per project in Phase 3 |
| `train.dig` | Drops the metrics table, submits `cltv_train` to the ml-batch-api, polls until finished, fails on error |
| `predict.dig` | Drops the predictions table, submits `cltv_predict`, polls until finished, checks the table is not empty |
| `config.yml` | Every parameter of the workflow (see Configuration) |
| `body.txt` | Error e-mail body, used by the commented `_error` blocks |
| `tdx.json` | Default workflow project name |

Do not edit anything else. The API calls are in the `.dig` files; the model logic is in the AI Signals service.

## Configuration

Edited in `config.yml`. One row per parameter: what it does and how to choose it.

| Parameter | What it does | How to choose it |
|---|---|---|
| `sink_database` | Database that holds the transactions, metrics and predictions tables | An empty database, or one without other CLTV projects' tables (see the name gate in the skill) |
| `ml_batch_api_endpoint` | Base URL of the ml-batch-api the workflow calls | The region of the account (`tdx status`); table below |
| `source_table` | The table `sql/transactions.sql` reads the purchases from | The purchase table found in Phase 1 (`database.table`) |
| `transactions_table` | Name of the transactions table the model reads (written in `sink_database`) | Keep `cltv_transactions` unless another project uses it |
| `user_column` | Name of the customer ID column in the transactions table, and in the output | Keep `user_id`, or use the customer ID name of the source |
| `amount_column` | Name of the purchase amount column (positive values, in the account's currency) | Keep `amount`; the model reports values in this unit |
| `timestamp_column` | Name of the purchase time column, stored as UTC date-time strings | Keep `timestamp`; use a parseable UTC string, not a native Trino TIMESTAMP column (unsupported in TD tables) |
| `model_name` | Name the trained model is registered under; scoring loads it by this name | `cltv_<model_type>_<n>m` with the project prefix. Unique per account: a retrain under the same name replaces that model |
| `model_type` | `bggg` (probabilistic, produces churn) or `flaml` (AutoML, value or ranking) | `bggg` for steady repeat buyers and shorter histories; `flaml` when history is long and you need a tuned value or ranking model (see the skill's Phase 1–4 guidance) |
| `prediction_period` | Forecast horizon in months. Sets the calibration and holdout split and the names of the output columns | From the history span and the planning horizon; the model guide's limits apply |
| `min_transactions` | Service/model repeat-purchase eligibility parameter; training eligibility uses calibration history, while scoring coverage must be checked against the full input | Keep the floor, 3, unless the requirements say otherwise; do not assume it counts raw transaction rows |
| `optimization_goal` | flaml only: `ranking` maximises the Gini (order of customers), `value` minimises the prediction error | `ranking` when the use is picking top customers; `value` when forecasting revenue. Ignored by bggg |
| `time_budget` | flaml only: seconds of AutoML search | Longer searches try more models. Ignored by bggg |
| `train_output_table` | Holdout metrics of the latest training run | Keep `cltv_metrics` |
| `pred_output_table` | One row per scored customer, the Parent Segment source | Keep `cltv_predictions` |

**Region endpoints** (`ml_batch_api_endpoint`). The same ml-batch-api endpoints as the other AI Signals solutions:

| Region | Endpoint |
|---|---|
| US (us01) | `https://ml-batch-api.treasuredata.com` |
| Japan (Tokyo) | `https://ml-batch-api.treasuredata.co.jp` |
| EU (eu01) | `https://ml-batch-api.eu01.treasuredata.com` |
| AP (ap02) | `https://ml-batch-api.ap02.treasuredata.com` |
| AP (ap03) | `https://ml-batch-api.ap03.treasuredata.com` |

## Outputs

All tables are in `sink_database`. Each run replaces them.

| Table | Written by | Contents |
|---|---|---|
| `<transactions_table>` | `cltv_launch.dig` | The transactions the model reads: customer ID, amount, timestamp |
| `<train_output_table>` (`cltv_metrics`) | `train.dig` | One row of holdout metrics: `rmse`, `mae`, `label_gini`, `model_gini`, `normalized_gini`; six `churn_*` metrics when `model_type` is `bggg` |
| `<pred_output_table>` (`cltv_predictions`) | `predict.dig` | One row per scored customer: the customer ID, `pcltv_<n>month`, `pcltv_<n>month_pctile`, and `pchurn_<n>month` (bggg only). `<n>` is `prediction_period` |

The trained model is stored by the AI Signals service under `model_name`, not in TD. Column meanings: the skill's `references/ai-signals-guide.md` and the agent's `data-dictionary.md`.

## Secrets & Requirements

- **Secrets:** none to set. Pass the workflow-injected `${secret:td.apikey}` unchanged; do not add another `TD1 ` prefix. In the integration test, adding the prefix caused `API Key is invalid`; the unchanged value passed authentication.
- **Account:** AI Signals CLTV enabled for `cltv_train` and `cltv_predict`.
- **Data:** enough history for fitting plus the model's holdout windows. For `flaml`, preserving 24 months of fitting history plus two 6-month label windows takes about 36 months total; that is a planning recommendation, not a hard service minimum (the workflow guard remains `prediction_period <= span / 2`). `min_transactions` controls service/model repeat-purchase eligibility, not a guaranteed raw-row scoring count. In one BGGG test with the value 3, scoring exactly matched customers with at least four distinct purchase days over full history; validate actual coverage rather than assuming this is universal. Negative or zero amounts fail: net refunds and vouchers out in `sql/transactions.sql`.
- **Permissions:** create the sink database and tables; read the `source_table`.
- **Failure e-mail and schedule:** commented placeholders in `cltv_launch.dig`, `train.dig` and `predict.dig`. Uncomment one schedule in `cltv_launch.dig` to retrain and score together, or in `train.dig` and `predict.dig` for separate cadences. Never both.

## Customization Points

| Change | Where |
|---|---|
| Purchase definition, source tables, refunds, grain | `sql/transactions.sql` (keep the three column aliases) |
| Horizon, model type, minimum purchases, flaml search | `config.yml` (`prediction_period`, `model_type`, `min_transactions`, `optimization_goal`, `time_budget`) |
| Keep metrics or scores history | Copy `<train_output_table>` or `<pred_output_table>` to a dated table after each run (the workflow replaces them each run) |
| Schedule or failure e-mail | Commented blocks in `cltv_launch.dig`, `train.dig`, `predict.dig` |
| Compare model types | Change `model_type` and `model_name` (a new name) and re-run. Record the metrics before the re-run, since the output tables are replaced |
