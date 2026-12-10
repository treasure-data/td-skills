# CLTV — Model Setup Walkthrough ({{project_name}})

Use this document to answer questions about **how this customer's CLTV setup was decided and validated**: the discovery, the requirements, the purchase definition, the model type and horizon and why they were chosen, the validation baseline and the lessons learned. For the workflow itself, see `workflow-guide.md`; for the model, see `ai-signals-guide.md`.

<!-- Build instructions (Phase 4 interim or Phase 5 final — remove this comment and every `fill` block when done):
- Interim (Phase 4): the setup so far, with assumed defaults marked "to confirm". Final (Phase 5): update in place and keep the
  Decision Log history; add the production decisions.
- Save the filled copy as references/model-setup-walkthrough.md in the agent staging folder. Never install this .template.md file.
- Sources: project_state.md (Phase log, Key Decisions, Phase 4 iterations, validation results), requirements.md (answers),
  business-context.md, the validation queries' results recorded in project_state.md, and the deployed config (for the values).
- Never invent a metric or a run result: quote the recorded numbers with their run session and date.
- Do not include personal names, e-mail addresses or secrets. Write the role.
- Record "as of" dates. Append to the Decision Log and Accuracy Rules whenever the setup changes or a pitfall is found.
-->

**Status:** <Interim — pre-production | Final — production>  ·  **As of:** <date>

---

## Engagement Summary

<!-- fill:
- Three or four sentences: the business question (value forecast, ranking, churn), the population, the horizon, the model type,
  and the state of the project (DEV iterations so far, or PROD)
-->

## Artifacts

<!-- fill:
- A table: the workflow project and entry point, sink database, model name, the transactions, metrics and predictions tables,
  the Parent Segment (if built), the customer agent name
-->

## Phase 1 — Data Discovery

<!-- fill:
- The source table(s) confirmed, the purchase rule found, the history span, the number of customers, repeat buyers and
  customers with 3+ purchases, the non-positive and null amounts, the days since the last purchase
-->

## Phase 2 — Requirements

<!-- fill:
- The customer's answers that shaped the setup: the decisions the forecast supports, the horizon they budget on, whether
  churn is needed, the ranking or value preference, the schedule
- Questions still open, with their status
-->

## Decision Log

<!-- fill:
- A dated table: decision, options considered, the choice, the reason, who confirmed it
- Include: purchase rule, refund treatment, amount column, model type, prediction period, minimum purchases, optimization goal
  (flaml), model name, schedule, alert recipient (role only)
-->

## Data Quality and Purchase Checks

<!-- fill:
- What the checks found and what was done: non-positive amounts netted or excluded, null customer IDs, time zone handling,
  stale data, duplicate purchases, test or internal accounts
-->

## Runs and Validation

<!-- fill:
- A table of runs: date, session, model type, horizon, the holdout metrics (normalized_gini for ranking; rmse and mae for value;
  churn_auc and calibration for bggg), the validation checks' results (rows written against customers, percentile and churn
  ranges, scored population against the purchase base)
- Iteration rounds from project_state.md, with what changed and the result
-->

## Model Type Comparison

<!-- fill:
- Whether bggg and flaml were both run on the same data and holdout; their metrics side by side; which was chosen and why
- "Not compared" if only one model type was run
-->

## Parent Segment and Activation

<!-- fill:
- The attributes and example audiences built from the predictions table, with the horizon-dependent column names
- "Not done yet — Phase 5" until the Parent Segment step is complete
-->

## Walkthrough Presentation Recipe

<!-- fill:
- How to present the setup to a new reader in five steps: the business question, the purchase rule, the model choice and its
  horizon, the validation result, what the numbers can and cannot be used for
-->

## Accuracy Rules and Lessons Learned

<!-- fill:
- Rules the agent must apply when it presents this customer's results (for example: a forecast is not revenue; judge by the
  metric optimised; compare model types only on the same holdout; flaml single-cutoff figures are inflated by leakage)
- Pitfalls found during setup, each with the fix that worked
-->

## Open Items and Limitations

<!-- fill:
- Open questions and their owners; known limits of the data (history length, refunds not in the source, currency mix); what
  would improve the forecast
-->
