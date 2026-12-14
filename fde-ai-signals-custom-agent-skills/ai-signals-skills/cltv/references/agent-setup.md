# CLTV — Customer Agent Setup

CLTV specifics for `../../shared/customer_agent_pattern.md` (agent name, staging build, install, verify). Template: `<solution_dir>/project_templates/agent_template/`. Agent name: `<project_slug>-agent` (`cltv-agent` by default).

## What the agent does

Answers questions about the deployed CLTV forecast — customer value, concentration, value tiers, BGGG churn probabilities, holdout quality, coverage, model settings and how it was built — by querying the three configured output/input tables and charting answers in chat. It builds the standalone HTML dashboard with the installed `references/generate-data.js`, like NBP, NBA AI Signals and RFM.

## Placeholders

Standard placeholders plus the CLTV ones, all in `.md` files:

| Placeholder | Value | Used in |
|---|---|---|
| `{{agent_name}}` | Confirmed agent name | `SKILL.md` frontmatter and dashboard generator path |
| `{{project_name}}` | Project display name | Agent description/intro, dashboard command and business-context skeleton |
| `{{project_slug}}` | Project slug | Default dashboard output directory and command |
| `{{sink_database}}` | Confirmed sink database | Agent, dictionary and dashboard command |
| `{{engagement_dir}}` | `agent_outputs/<project_slug>` | Agent and dashboard output path |
| `{{model_name}}` | Deployed `model_name` | Agent, dictionary and dashboard display label |
| `{{model_type}}` | Deployed `model_type` (`bggg` or `flaml`) | Agent, dictionary and generator mode |
| `{{prediction_period}}` | Deployed `prediction_period` | Column names and generator horizon |
| `{{transactions_table}}` | Deployed `transactions_table` | Agent, dictionary and generator input |
| `{{predictions_table}}` | Deployed `pred_output_table` | Agent, dictionary and generator predictions |
| `{{metrics_table}}` | Deployed `train_output_table` | Agent, dictionary and generator metrics |
| `{{user_column}}` | Deployed `user_column` | Agent, dictionary and generator ID column |
| `{{amount_column}}` | Deployed `amount_column` | Agent, dictionary and generator amount column |
| `{{timestamp_column}}` | Deployed `timestamp_column` | Dictionary and generator purchase-time column |

`references/generate-data.js` and `references/dashboard_template.html` are copied unchanged; customer values are command-line arguments and their runtime tokens are filled by the script. Do not edit or replace tokens inside those files during an agent build.

Two files are copied in at every build (`../../shared/customer_agent_pattern.md` Step 2): the engagement's `business-context.md` and `<solution_dir>/references/ai-signals-guide.md`, unchanged. Guide skeletons (`workflow-guide.template.md` and `model-setup-walkthrough.template.md`) are removed from the installed agent and filled only when chosen. The business-context skeleton itself is never installed unfilled.

Rebuild the agent when the horizon, model type, model name, table or column names change: its query examples and dashboard command depend on them. Currency is not inferred from the account; pass a currency label only when confirmed in `business-context.md`.

## Agent files

Show this table after every build, including only files present, then a starter prompt:

| File | What it is for | Ask it, for example |
|---|---|---|
| `SKILL.md` | Agent instructions, table routing and accuracy rules | "What can you help me with?" |
| `references/business-context.md` | Project purchase/value definitions, identity, refunds, goals and exclusions | "Which definitions of value are unconfirmed?" |
| `references/ai-signals-guide.md` | Model mechanics, horizon limits, parameters and metrics | "What is the difference between BGGG and FLAML?" |
| `references/data-dictionary.md` | Tables, columns, tiers and interpretation | "What does the percentile mean?" |
| `references/dashboard_template.md`, `dashboard_template.html`, `generate-data.js`, `visualization-instructions.md` | CLTV Summary dashboard build/data guide, reusable HTML and aggregate generator, chart rules | "Show me the CLTV dashboard" |
| `references/workflow-guide.md` (if built) | As-built workflow, purchase SQL, config and outputs | "How is a purchase defined?" |
| `references/model-setup-walkthrough.md` (if built) | Setup decisions, validation baseline and limitations | "Why did we choose this horizon?" |
| `references/runbook.md` (Phase 5) | Production operating instructions | "How do I retrain the model?" |

## Build checks (Phase 4 Part A)

After installing, from the Work Folder root:

1. Query the configured predictions count (more than zero) and `normalized_gini`, `rmse`, `mae` from the metrics table (one row for the validated run).
2. Generate the dashboard once using the command in the installed `SKILL.md`. Pass = command exits without error and the HTML exists under `agent_outputs/<project_slug>/dashboards/`. If preserving a previous report, use a new output filename; the generator refuses replacement without explicit `--overwrite`.
   - During the engagement, use the validated template unchanged: no browser/screenshot QA, generated-HTML edits, extra validation scripts or other design skills. Report failures or unexpected output rather than silently altering the template.
   - No `node` → chat analysis still works; the HTML dashboard requires Node.js. HTML is offline and needs no CDN.
3. Read the displayed warnings when presenting the dashboard. Do not omit stale input, unknown currency, invalid values or weak churn recall. No new model run or publication is authorized by dashboard generation.

Record the rendered dashboard's path and as-of date in `project_state.md`. Keep generated HTML and data outside the installed agent and public template.

## Guides (Phase 4 interim, Phase 5 final)

Only build when chosen, following `../../shared/customer_agent_pattern.md` Step 4:

| File | Content |
|---|---|
| `workflow-guide.md` | Fill the corresponding agent-template skeleton with the as-built purchase rule, mappings, pipeline, config, outputs and customizations |
| `model-setup-walkthrough.md` | Fill the corresponding skeleton with discovery, requirements, decision log, purchase rule, model/horizon decisions, runs, validation, downstream use and accuracy rules |

Interim guides mark assumptions as "to confirm" and downstream work as "Not done yet — Phase 5". The agent's **How It Was Built** section handles missing guides.

## Finalize (Phase 5)

Rebuild with confirmed business context, add `references/runbook.md` from `docs/runbook.md`, and route operations questions to it in the staging agent's Initialization. Ask about the final guides. Add under Query Rules: when guides and actual output columns/config disagree, report the difference — guides describe the setup and tables reflect actual outputs. Complete the shared placeholder check before installing.
