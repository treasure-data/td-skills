# CLTV — Customer Agent Setup

CLTV specifics for `../../shared/customer_agent_pattern.md` (agent name, staging build, install, verify). Template: `<solution_dir>/project_templates/agent_template/`. Agent name: `<project_slug>-agent` (`cltv-agent` by default).

## What the agent does

Answers questions about the deployed CLTV forecast — who the high-value customers are, how the values are spread, how the churn probability is distributed (probabilistic model), how good the holdout metrics are, which settings the latest run used, how the run compares with earlier ones, and "how was it built" — by querying the `cltv_*` tables in the sink database and charting the answers in chat with `render_chart`. The reusable offline dashboard is built separately into the engagement directory using `dashboard-setup.md`; it does not put customer config or data in the installed agent or public template.

## Placeholders

Standard placeholders plus the CLTV ones, all in `.md` files:

| Placeholder | Value | Used in |
|---|---|---|
| `{{agent_name}}` | Confirmed agent name | `SKILL.md` frontmatter |
| `{{project_name}}` | Project display name (e.g. `Customer Value CLTV`) | `SKILL.md` description and intro, `business-context.template.md` |
| `{{project_slug}}` | Project slug (e.g. `retail-cltv`) | Standard; not used in the template files |
| `{{sink_database}}` | Confirmed sink database | `SKILL.md`, `references/data-dictionary.md` |
| `{{engagement_dir}}` | `agent_outputs/<project_slug>` | `SKILL.md` |
| `{{model_name}}` | `model_name` from the deployed config | `SKILL.md`, `references/data-dictionary.md` |
| `{{model_type}}` | `model_type` from the deployed config (`bggg` or `flaml`) | `SKILL.md`, `references/data-dictionary.md` |
| `{{prediction_period}}` | `prediction_period` from the deployed config (the `<n>` in every value column name) | `SKILL.md`, `references/data-dictionary.md` |
| `{{transactions_table}}` | `transactions_table` from the deployed config | `SKILL.md`, `references/data-dictionary.md` |
| `{{predictions_table}}` | `pred_output_table` from the deployed config | `SKILL.md`, `references/data-dictionary.md` |
| `{{metrics_table}}` | `train_output_table` from the deployed config | `SKILL.md`, `references/data-dictionary.md` |
| `{{user_column}}` | `user_column` from the deployed config | `SKILL.md`, `references/data-dictionary.md` |
| `{{amount_column}}` | `amount_column` from the deployed config | `SKILL.md`, `references/data-dictionary.md` |
| `{{timestamp_column}}` | `timestamp_column` from the deployed config | `references/data-dictionary.md` |

Two files are copied in at every build (`../../shared/customer_agent_pattern.md` Step 2): the engagement's `business-context.md` (drafted from `references/business-context.template.md` in Phase 1 — the skeleton itself is never installed) and `<solution_dir>/references/ai-signals-guide.md`, unchanged.

`references/workflow-guide.template.md` and `references/model-setup-walkthrough.template.md` are **guide skeletons**: removed from every build and filled only when the user chose the guides — interim in Phase 4, final in Phase 5 (Guides, below).

**Rebuild the agent** when the horizon (`prediction_period`), `model_type`, `model_name` or any table name changes: the agent's value-column names depend on them.

## Agent files

Show this table to the user after every build (`../../shared/customer_agent_pattern.md` Step 6), with only the files the build contains, then a starter prompt.

| File | What it is for | Ask it, for example |
|---|---|---|
| `SKILL.md` | The agent's instructions: what it answers, which tables it queries, its accuracy rules | "What can you help me with?" |
| `references/business-context.md` | Your business knowledge — what a purchase and its value are, which refunds are netted, how the customer groups are named, the goals. Keep adding to it while you test | "Which of our definitions of value are still unconfirmed?" |
| `references/ai-signals-guide.md` | How the CLTV model works: the two model types, the horizon limits, how to read the metrics, how to change the input | "What is the difference between bggg and flaml?" |
| `references/data-dictionary.md` | Every table and column, the percentile tiers, the churn probability and the metrics | "What does the percentile mean?" |
| `references/workflow-guide.md` (if built) | The deployed workflow end to end: the purchase SQL, the config values, the output tables | "How is a purchase defined in our data?" |
| `references/model-setup-walkthrough.md` (if built) | What was decided during setup and why: the horizon, the model type, the validation baseline, accuracy rules | "Why did we choose a 6-month horizon?" |
| `references/runbook.md` (Phase 5) | Operating the production workflow | "How do I retrain the model?" |

## Build checks (Phase 4 Part A)

After installing, from the Work Folder root:

1. `tdx query -d <sink_database> "SELECT COUNT(*) AS customers FROM {{predictions_table}}"` returns the scored customers (more than zero).
2. `tdx query -d <sink_database> "SELECT normalized_gini, rmse, mae FROM {{metrics_table}}"` returns one row for the validated run.

When the dashboard was requested, also complete `dashboard-setup.md` and show the engagement's `dashboard-report-<snapshot>/dashboard.html` and `analysis.md` paths alongside the agent files. Keep the collector config and data snapshots under the engagement directory, not in the installed agent. The dashboard does not require screenshots, browser automation, or another model run.

## Guides (Phase 4 interim, Phase 5 final)

Built only when the user chose them (Phase 3 end question for interim, Phase 5 question for final) — mechanics and the Interim / Final status line in `../../shared/customer_agent_pattern.md` Step 4:

| File | Content |
|---|---|
| `workflow-guide.md` | Fill `<solution_dir>/project_templates/agent_template/references/workflow-guide.template.md` — the as-built workflow: pipeline, purchase SQL, config values, output tables. Follow the skeleton's build instructions |
| `model-setup-walkthrough.md` | Fill `<solution_dir>/project_templates/agent_template/references/model-setup-walkthrough.template.md` — discovery, requirements, decision log, the purchase rule, runs and validation baseline, downstream use, accuracy rules. Follow the skeleton's build instructions |

Interim guides describe the setup deployed so far — assumed defaults marked "to confirm", downstream-use sections "Not done yet — Phase 5". They are already routed by the **How It Was Built** section of `SKILL.md`.

## Finalize (Phase 5)

Rebuild with the confirmed `business-context.md` (playbook Phase 5 step 3; Step 2 copies it), then add to the staging folder's `references/`:

| File | Content |
|---|---|
| `runbook.md` | Copy of `docs/runbook.md` |

Add `runbook.md` to the **Initialization** list in the staging `SKILL.md` as "read only for operations questions"; then ask about the final guides (Guides, above). Add one line under **Query Rules**: "When `workflow-guide.md` and the tables disagree (for example, the horizon in the value column names), report the difference — the guide describes the deployed setup; the tables reflect what actually ran." Run the placeholder check in `../../shared/customer_agent_pattern.md` Step 2 before installing.
