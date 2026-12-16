# CLTV — Requirements Doc Body

Phase 2 body for `agent_outputs/<project_slug>/requirements.md` (title `<Project Name> Requirements`). Mechanics — writing, hand-off, reading it back — are in `../../shared/playbook.md` (Phase 2 and Phase 4).

Write the doc for the customer to fill in: one `> _Your answer:_` line under each question, Phase 1 findings (purchase table, purchase rule, history span) pre-filled and marked `[INFERRED — please confirm]`, open questions marked `[NEEDS YOUR INPUT]`. Do not include config parameter names in the customer-facing doc — the mapping table at the end of this file is for you.

> **How to ask (when the user answers in chat instead of the doc):** always use `AskUserQuestion`, never a plain-text list. Batches of up to 4 questions per call; 2–4 options per question with the recommended default marked `(Recommended)`; the implicit "Other" lets the user type their own answer.

Not asked here — confirmed in Phase 3: the output (sink) database, the workflow project name and the model name.

---

## Doc body

Title, one-line purpose ("These answers let us forecast how much each repeat customer will spend over the next <N> months, and rank them by that value"), a target return date, then these sections:

### 1. Use case and audience

1. What decisions will the forecast drive: acquisition or retention budget, VIP and loyalty treatment, suppression of low-value contacts, win-back, revenue planning? Pre-fill from the Phase 1 findings.
2. Do you need a ranking of customers (who is worth more), a value forecast (how much revenue to plan for), or both?
3. Do you need a churn probability alongside the value (who is about to stop buying)?
4. Who will use the scores and the agent (marketing, CRM, finance, analytics)?
5. Which Parent Segment should receive the values as attributes?

### 2. Who is scored

6. Which customers should be scored: all repeat customers, customers in one brand, region or channel? Pre-fill the population from Phase 1.
7. Which records must be excluded (test and internal accounts, employees, partners, B2B accounts bought through a reseller)?
8. Which ID identifies a customer across your tables (the one your Parent Segment joins on)? Pre-fill from Phase 1.

### 3. What counts as a purchase and as value

9. Confirm the purchase rule: which orders or transactions count (status values, channels, paid orders only), and whether an order is one row or one line. Pre-fill from Phase 1.
10. How should refunds, cancellations, returns, vouchers and discounts be treated (net them out, or exclude the order)? Pre-fill the refund rule found in the data.
11. Which currency and which amount is value: gross, net of discounts, net of refunds? Pre-fill the amount column found in Phase 1.
12. Are there purchases to ignore for the forecast (one-off bulk orders, gift cards, subscriptions billed separately, marketplace sales)?

### 4. History and horizon

13. How much history is available and should be used (for example, the last 24 or 36 months)? Pre-fill the span found in Phase 1. (Recommended: all available history. An AutoML model needs room for two label windows; preserving 24 months of fitting history with a 6-month horizon takes about 36 months in total. This is a planning recommendation, not a hard service minimum.)
14. Which planning horizon do you budget on: 3, 6 or 12 months? (Recommended: 6 months. Longer horizons are less certain.)
15. Do customers who bought only once matter for the decision? (Recommended: no: the model needs repeat purchases, and one-time buyers are not scored.)

### 5. Model choice and use of the scores

16. Should the forecast favour an accurate ranking of customers (recommended for picking top customers) or accurate amounts (for revenue planning)? (Recommended: ranking, unless you plan revenue or budgets.)
17. Is a churn probability needed? (Recommended if you run win-back campaigns.)
18. Which segments do you want (for example, very high value, VIP, high value at risk of churn, low value)? Confirm the proposed four for the probabilistic model, or three without the churn audience for AutoML, in Phase 5.

### 6. Schedule and notifications

19. **Scoring schedule** — how often should values refresh? (Recommended: match the campaign cadence: weekly or monthly.)
20. **Retraining schedule** — how often should the model be retrained? (Recommended: monthly or quarterly, or when the pricing or range changes.)
21. Which email address should receive workflow failure alerts?

### 7. Business context

The questions still marked `[NEEDS YOUR INPUT]` in `business-context.md` that sections 1–6 don't already ask, grouped under that file's headings (playbook Phase 2 step 4). Omit the section if none are left.

Close with: "When done, save this file and send it back to the person who shared it with you."

---

## Answer → config mapping (for Phase 4)

Parameter meanings are in the template `README.md` (Configuration); choosing rules in `workflow-setup.md` §2 and the model guide §7.

| Question | Sets |
|---|---|
| 1, 2, 3 | `model_type` (3 for churn: `bggg`); `optimization_goal` (2); the Phase 5 attributes (`references/parent_segment.md`) |
| 4, 5 | Who reads the agent; Parent Segment used in Phase 5 |
| 6, 7 | Population filters in `sql/transactions.sql` |
| 8 | `user_column` (and the customer column in the SQL) |
| 9, 10, 11, 12 | `sql/transactions.sql`: purchase rule, refund netting, grain, amount column, excluded purchases; `amount_column` if the amount changes |
| 13 | Date filter in `sql/transactions.sql`; check against the model guide §7 |
| 14 | `prediction_period` (and a new `model_name`) |
| 15 | `min_transactions` stays at the floor (3): one-time buyers cannot be scored, so say so in the summary and the documentation |
| 16 | `model_type` and `optimization_goal` (`flaml` for a tuned ranking or value model) |
| 17 | `model_type: bggg` (churn output exists only for bggg) |
| 19, 20 | Schedule in `cltv_launch.dig` (retrain and score together) or in `train.dig` and `predict.dig` for separate cadences |
| 21 | `_error` → `to:` in `cltv_launch.dig` |

Questions 1–3, 9–11, 17 and every section 7 answer also go into `business-context.md` (playbook Phase 4 Part B step 4); questions 1–3 feed the documentation set.

Before editing in Phase 4, show the user a summary of the planned changes (population, purchase rule, refund rule, history window, horizon, model type and name, goal, min transactions, schedules, alert e-mail) and wait for approval.
