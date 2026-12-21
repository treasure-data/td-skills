# CLTV — Workflow Guide ({{project_name}})

Use this document to answer questions about how **this customer's deployed** CLTV workflow works end to end: its structure, the purchase definition, the configuration, the model settings, the customizations and the tables each step writes. For how the model works, see `ai-signals-guide.md`; for this customer's business definitions, see `business-context.md`; for table columns, see `data-dictionary.md`.

<!-- Build instructions (Phase 4 interim or Phase 5 final — remove this comment and every `fill` block when done):
- Interim (Phase 4): describe the setup deployed so far; mark assumed defaults "to confirm"; sections with nothing yet
  (e.g. Parent Segment) say "Not done yet — Phase 5". Final (Phase 5): update the interim file in place, keep the history.
- Save the filled copy as references/workflow-guide.md in the agent staging folder. Never install this .template.md file.
- Sources, in priority order: the deployed working copy (workflow/config.yml, workflow/sql/transactions.sql — always read,
  it is project code — and workflow/*.dig: cltv_launch.dig, train.dig, predict.dig), project_state.md, docs/architecture.md,
  the latest validated run (the metrics and predictions tables). Describe what is DEPLOYED, never template defaults.
- Explain parameters in plain words (meanings from workflow/README.md) and quote exact values and expressions in backticks.
  No YAML blocks, no secrets, no personal names or e-mail addresses (write the role or "alert recipient").
- Record "as of" dates. Refresh this file whenever the workflow config, the purchase SQL or the .dig files change.
-->

**Status:** <Interim — pre-production | Final — production>  ·  **As of:** <date of the deployed revision this guide describes>

---

## Workflow Overview

<!-- fill:
- One paragraph: what the workflow forecasts for this customer (predicted spend over the horizon, the percentile, the churn
  probability if bggg), the population scored and how the values are used
-->

## Purchase Definition

<!-- fill:
- The purchase rule as deployed, from workflow/sql/transactions.sql: source table(s), status and channel filters, refund and
  voucher treatment, grain (order or line), the amount column, the time window
- The population excluded (test, internal, reseller accounts) and where that is done
-->

## End-to-End Pipeline

<!-- fill:
- The three steps in order, with the table each writes: transactions table (cltv_launch), metrics table (train),
  predictions table (predict). Guards: non-empty transactions, the horizon against the history span, a non-empty predictions table
-->

## Model Settings as Deployed

<!-- fill:
- A table: model type, model name, prediction period (horizon), minimum purchases, and — for flaml only — optimization goal
  and time budget. Note the date of the run each setting was first validated
-->

## Step-by-Step Reference

<!-- fill:
- The three .dig files, one line each: what the step does, the wait, and the failure it raises
- How to run each on its own (retrain only, rescore only)
-->

## Customizations Beyond the Template

<!-- fill:
- Every change made beyond the config values (SQL edits, schedules, alert e-mail, copies of output tables), with dates
- "None" if the working copy matches the template apart from the config
-->

## Output Tables

<!-- fill:
- The transactions, metrics and predictions tables: grain, replaced on each run, who reads them (the Parent Segment, the agent)
- The Parent Segment attributes built from the predictions table, if Phase 5 is done ("Not done yet — Phase 5" otherwise)
-->

## Changing or Re-running the Workflow

<!-- fill:
- Changing the purchase rule: edit sql/transactions.sql, re-push, re-run cltv_launch, re-validate
- Changing the horizon or model type: new model_name, re-run, record the previous metrics first (tables are replaced)
- Retrain only (tdx wf run <project>.train) versus rescore (tdx wf run <project>.predict)
-->
