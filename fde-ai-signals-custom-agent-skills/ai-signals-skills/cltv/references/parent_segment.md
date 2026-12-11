# CLTV — Parent Segment Update Spec

This file is the solution-specific "what" for Phase 5 Step 1. The process (approval gates, push mechanics, section placement rules) is in `../../shared/parent_segment_update.md`. Read both files together before making any changes.

---

## Source Table

**Source table:** `<sink_database>.<pred_output_table>` (default `cltv_predictions`) — written by `predict.dig` on every run: one row per scored customer, replaced each run. It holds no history, so it is safe to join directly.

**Join key:** the customer ID column of the predictions (`user_column`, `user_id` in the template) ↔ the Parent Segment's customer ID.

**Horizon-dependent names.** The value columns are named for the horizon: with `prediction_period` 6 they are `pcltv_6month`, `pcltv_6month_pctile` and `pchurn_6month`. Read `prediction_period` from `workflow/config.yml` and use those names everywhere below. If the horizon changes, the attributes change name: re-run Phase 5 Step 1 for the new names.

## Attribute Block

**Block name:** `Customer Value` (confirm with the user). Use the customer's terms if the business has its own (e.g. `Lifetime Value`).

| Column | Type | Label |
|--------|------|-------|
| `pcltv_<n>month` | number | `<n>-Month Predicted CLTV` (predicted spend over the horizon, in the amount unit) |
| `pcltv_<n>month_pctile` | number | `CLTV Percentile` (0 = lowest, 100 = highest among the scored customers) |
| `pchurn_<n>month` | number | `Churn Probability (<n> months)` — **only when `model_type` is `bggg`** |

> **Default recommendation:** the two value columns. Add the churn column only when the model is `bggg` and the customer will use it (requirements question 17). For `flaml` there is no churn column: leave it out.

---

## Example Audience Folder

**Folder name:** `CLTV Examples` (or the customer's name for the segments, e.g. `Customer Value Examples`).

Confirm this name with the user before creating any segment (per `../../shared/parent_segment_update.md` Step 3a).

---

## Example Segments

Present this full list to the user for approval before creating any YAMLs.

**STOP — before creating any segment YAMLs, load `tdx-skills:segment`.** That skill defines the exact YAML schema (`rule:` not `rules:`, flat `attribute:` string, `operator:` as an object) required by `tdx sg push`. The filter descriptions below are business-logic shorthand — always translate them through `tdx-skills:segment` to produce valid YAML. Never hand-craft segment YAMLs without it.

The default example set is **4 segments for BGGG, or 3 for FLAML** (omit the churn segment). Do not create more unless the user asks. Name them in the customer's terms from `business-context.md`.

| # | Segment name | Filter | Attribute | Operator |
|---|---|---|---|---|
| 1 | `[CLTV] Very High Value` | percentile at or above 80 | `pcltv_<n>month_pctile` | `GreaterEqual` 80 |
| 2 | `[CLTV] VIP` | percentile at or above 99 | `pcltv_<n>month_pctile` | `GreaterEqual` 99 |
| 3 | `[CLTV] High Value, At Risk` | percentile at or above 80 **and** `pchurn_<n>month` at or above the 75th percentile of the latest run (**bggg only**; omit for `flaml`) | `pcltv_<n>month_pctile`, `pchurn_<n>month` | `GreaterEqual` |
| 4 | `[CLTV] Low Value` | percentile below 20 (suppression or low-cost engagement, not paid media) | `pcltv_<n>month_pctile` | `Less` 20 |

Percentile cutoffs are not exact top-20%, top-1% or bottom-20% cohorts because of rounded scores and ties. Report the measured sizes. The risk cutoff is relative to this run, not a validated absolute risk policy; review churn recall and calibration before recommending an audience for production.

Before presenting, query the source table for the sizes. This first query works for either model type:

```sql
SELECT COUNT_IF(pcltv_<n>month_pctile >= 80) AS very_high,
       COUNT_IF(pcltv_<n>month_pctile >= 99) AS vip,
       COUNT_IF(pcltv_<n>month_pctile < 20) AS low,
       COUNT(*) AS scored
FROM <sink_database>.<pred_output_table>;
```

Run this additional query **only for BGGG**; FLAML has no churn column:

```sql
WITH cutoff AS (
  SELECT APPROX_PERCENTILE(pchurn_<n>month, 0.75)
           FILTER (WHERE pchurn_<n>month IS NOT NULL
                     AND is_finite(pchurn_<n>month)
                     AND pchurn_<n>month BETWEEN 0 AND 1) AS churn_p75
  FROM <sink_database>.<pred_output_table>
)
SELECT c.churn_p75,
       COUNT_IF(p.pcltv_<n>month_pctile >= 80
             AND is_finite(p.pchurn_<n>month)
             AND p.pchurn_<n>month BETWEEN 0 AND 1
             AND p.pchurn_<n>month >= c.churn_p75) AS high_value_at_risk
FROM <sink_database>.<pred_output_table> p CROSS JOIN cutoff c
GROUP BY c.churn_p75;
```

> **Note:** preserve the returned churn cutoff's precision in the segment rule; rounding tiny probabilities to two decimals can turn the rule into `>= 0` and select nearly everyone. The displayed value may be abbreviated only if the exact rule value is recorded alongside it. If the cutoff is null or the resulting population is inappropriate, stop and review it rather than creating the segment. Recheck the final combined filter's size using the exact stored cutoff before approval, and say that it is a fixed value from this run: it does not move with later runs. Confirm all segment sizes with the customer before production use. For FLAML, omit segment 3 and explain that no churn probability is available.
