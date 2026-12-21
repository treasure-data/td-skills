# {{project_name}} — Data Dictionary

Every table the agent queries, with its grain, columns and how to read them. Sink database: `{{sink_database}}`. Model: `{{model_type}}`, model name `{{model_name}}`, horizon `{{prediction_period}}` months.

The value column names carry the horizon: `pcltv_{{prediction_period}}month`, `pcltv_{{prediction_period}}month_pctile`, `pchurn_{{prediction_period}}month`. If the horizon of the deployed config is different, the agent needs a rebuild.

## `{{predictions_table}}` — the forecast, one row per scored customer

Replaced on every run. Holds the latest run only.

| Column | Type | Meaning |
|---|---|---|
| `{{user_column}}` | string | Customer ID, carried from the purchase table. Use it for lists and joins; never as a value |
| `pcltv_{{prediction_period}}month` | double | Predicted spend over the next {{prediction_period}} months, in the unit of `{{amount_column}}` (the account's currency). A forecast, not booked revenue |
| `pcltv_{{prediction_period}}month_pctile` | bigint | Percentile rank among all scored customers, 0–100. 92 means the customer is predicted to spend more than 92 % of the scored customers |
| `pchurn_{{prediction_period}}month` | double | Probability that the customer stops purchasing within the next {{prediction_period}} months, 0–1. **Only when the model type is `bggg`** |

Scoring is limited to customers meeting the service/model repeat-purchase eligibility rule. Training eligibility is assessed on calibration history; do not infer the exact prediction cohort from a raw-row calibration count. In one BGGG integration test with `min_transactions: 3`, scored customers exactly matched those with at least four distinct purchase days over the full input history, consistent with repeat purchases after the first. This is an empirical observation, not a universal implementation contract. Verify actual coverage for this project; an unscored customer is not a zero-value customer.

### Value tiers used in the agent

| Tier | Percentile | Typical use |
|---|---|---|
| VIP | 99 and above | Personal service, exclusive offers |
| Very high value | 80 and above | Retention and loyalty priority |
| Middle | 20 to below 80 | Standard journeys |
| Low value | below 20 | Low-cost engagement, not paid media |

These are percentile-cutoff audiences, not exact population shares: rounded percentiles and ties can change their sizes. VIP is a subset of the very-high-value audience; a mutually exclusive tier report assigns VIP first. For an exact top 1%, 10% or 20% concentration calculation, rank by predicted CLTV with deterministic customer-ID tie-breaking and round the requested cohort size up. Tier names are the project's (see `business-context.md`); the cut-offs above are the ones the parent-segment spec uses.

### Churn probability (bggg only)

The chance that the customer makes no purchase in the next {{prediction_period}} months. A customer with high predicted value and high churn probability is the most urgent win-back target: valuable if kept, at risk of leaving. Read the churn metrics before acting on the probabilities: calibration says whether a stated 0.30 corresponds to a 30 % churn rate.

## `{{metrics_table}}` — holdout accuracy of the latest training run

One row, replaced on every training run. Scored on the holdout period: the last {{prediction_period}} months, withheld from training.

| Column | Type | Meaning | Good when |
|---|---|---|---|
| `rmse` | double | Root mean squared error of the predicted CLTV, in the unit of the amount | Small against the average predicted CLTV |
| `mae` | double | Mean absolute error, same unit | Small against the average predicted CLTV; close to `rmse` means few large misses |
| `label_gini` | double | Gini of the true holdout values: how rankable the base is at most | High means value is concentrated and there is ranking signal |
| `model_gini` | double | Gini of the model's predictions | — |
| `normalized_gini` | double | `model_gini` / `label_gini` | Close to 1.0 |
| `churn_auc` | double | **bggg only.** Separation of churners from non-churners | Close to 1.0 |
| `churn_precision`, `churn_recall`, `churn_f1` | double | **bggg only.** At a fixed 0.5 threshold | Depends on the action; say so |
| `churn_brier_score`, `churn_ece` | double | **bggg only.** Calibration of the probabilities | Lower is better |

### Reading the metrics

- **Judge on the metric the run optimised.** Ranking runs (bggg; flaml with `ranking`): `normalized_gini`. Value runs (flaml with `value`, or revenue planning): `rmse` and `mae`. A model can rank well and predict amounts poorly, or the reverse.
- **Scale.** Read RMSE and MAE against the average predicted CLTV of the predictions table. An RMSE of 40 is small when the average is 500 and large when it is 50.
- **Label Gini.** A low `label_gini` means value is spread evenly across the base, so there is little for any ranking to exploit.
- **Model types.** Both types are evaluated the same way. Dual-cutoff `flaml` metrics are the honest ones; a single-cutoff comparison can look better because of leakage.

## `{{transactions_table}}` — purchases the model learned from

One row per positive purchase, built by the workflow from the source purchase table on every run.

| Column | Type | Meaning |
|---|---|---|
| `{{user_column}}` | string | Customer ID |
| `{{amount_column}}` | double | Positive purchase amount, after the refund and voucher rules in `business-context.md` |
| `{{timestamp_column}}` | string | UTC purchase date-time; cast to TIMESTAMP in queries when needed. Native Trino TIMESTAMP columns cannot be persisted in a TD table |

Aggregates only in answers: counts, date range, spend totals. Never list individual purchases.

## Picking a run

Both output tables hold the latest run only. Questions about change over time ("is the forecast higher than last quarter?") need the run history in `{{engagement_dir}}/project_state.md` (the Phase 4 iteration log) and the workflow guide. Say which run the numbers come from.
