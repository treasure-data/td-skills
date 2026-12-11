---
name: fde-cltv
description: Use when setting up, configuring, changing, retraining or resuming AI Signals CLTV customer lifetime value forecasting on Treasure Data, including bggg or flaml setup, forecast horizons, the purchase workflow, project analysis agent and reusable CLTV dashboard. Builds transaction, holdout-metric and predicted-value outputs for repeat customers. Questions about an installed project's forecasts and metrics go to its project agent.
---

# Customer Lifetime Value (CLTV)

Forecasts how much each existing repeat customer will spend over the next few months, ranks them by a percentile and, with the probabilistic model, estimates the chance they stop buying. The AI Signals CLTV model reads the transaction history directly; the result is one row per customer, added to a Parent Segment for Audience Studio segmentation and activation.

## How to Start

Read `../shared/playbook.md` — it defines the entry point (new vs. resume), the phase sequence, the name gates and when to read each shared pattern. Follow that flow. Read each referenced file once per conversation: when this skill is invoked again later in the same conversation, the playbook and any reference files already read are still in context — don't read them again; in a new session, read `project_state.md` to pick up. This file provides the CLTV-specific context for each phase.

**AI Signals model questions:** when the user asks how the CLTV model works, the difference between `bggg` and `flaml`, how the horizon is chosen, how to read the metrics, or wants to change the input or the output tables, read `references/ai-signals-guide.md` first, and end the answer with the public documentation link at its top. It is not needed for the standard setup steps (Phases 1–3) — `references/workflow-setup.md` covers those.

**Exception to the standard flow** (`../shared/solution_standard.md` §5): Phase 3 writes the project's transaction SQL (`sql/transactions.sql`) in the workflow copy, besides the config. The agent and dashboard follow the shared pattern: the agent blueprint includes `references/generate-data.js`, `dashboard_template.html`, `dashboard_template.md` and `visualization-instructions.md`, copied unchanged except for Markdown build placeholders.

**Setup skill vs. project agent:** this skill sets up, changes and rebuilds the solution; it is the same for every project. Once the project's own agent is installed in `.claude/skills/` (`<project_slug>-agent`), questions about its forecast and metrics are answered by that agent. If this skill is invoked with such a question, read the installed agent's `SKILL.md` and answer by its rules (or tell the user to ask the agent in a new chat); if no agent is installed yet, say so and offer the setup.

**Treasure AI Studio questions:** when the user asks how Treasure AI Studio works — Work Folders, permissions and access, sharing skills or agents, plugins and marketplaces, or where to find Studio documentation — answer from what you know, then share the official documentation: https://docs.treasure.ai/products/ai-studio/overview

## Phase Summary

| Phase | Stage | What happens |
|---|---|---|
| Phase 1 | DEV | Data exploration — find the purchase table, confirm it, check the history span, repeat buyers and amounts; draft `business-context.md` and review it with the user |
| Phase 2 | DEV | `requirements.md`, ending with the open business-context questions — then continue without waiting |
| Phase 3 | DEV | Copy the workflow template, write the purchase SQL and the config from Phase 1, push, train, score, validate; ask which hands-on kit to build |
| Phase 4 | DEV | Hands-on kit (customer agent, dashboard, interim guides); apply the customer's requirements in rounds, including a model-type comparison if useful |
| Phase 5 | PROD — only when you say the forecast is ready | Parent Segment attributes + example audiences, documentation set, finalize the customer agent, offer the final guides |

---

## CLTV-Specific Context by Phase

### Phase 1: Data Exploration

Use `tdx-skills:tdx-basic` (`tdx-skills:parent-segment-analysis` for a Parent Segment). Do not search by table-name patterns.

1. **List every table** in each database the user names: `tdx tables "<database>.*"`. For a Parent Segment, bootstrap `agent_outputs/` first (`../shared/local_outputs.md` Step 1), then `tdx ps desc "<name>" -o agent_outputs/<project_slug>/ps_schema.json`.
2. **Classify each table** from one column query covering all databases — not a `tdx describe` per table:
   `SELECT table_schema, table_name, column_name, data_type FROM information_schema.columns WHERE table_schema IN ('<db1>', '<db2>') ORDER BY 1, 2, ordinal_position`

   | Bucket | Criteria |
   |---|---|
   | Purchase source | One row per order or order line, with a customer ID, an amount, a time and usually a status. The one the model learns from |
   | Customer master | One row per customer (profile, tier, status). Not a source; use it for exclusions (test, employee, reseller accounts) |
   | Behaviour | Page views, e-mail, sessions, support. Not used: the CLTV model reads purchases only |
   | System / output | Workflow outputs, ML results, aggregates. Not a source |

3. **Confirm the purchase source with `AskUserQuestion`** — first show a markdown table of the candidate purchase tables (table, customer ID, amount, time, status column, one-line reason), then ask one short question ("Confirm as listed" / "Change the source"). Do not put the table inside the question. Do not ask model or horizon questions here; those are defaults until Phase 2 answers.
4. **Run the discovery queries** in `references/workflow-setup.md` §1 yourself, all in one shell command (no subagents): shape and span, repeat purchasing, freshness. Record caveats — non-positive amounts, nulls, a short history — and do not investigate them further.
5. **Record** in `project_state.md`: source table and columns, purchase rule (as found), history span in months, first and last purchase, customers, repeat buyers and customers with 3+ purchases, non-positive and null amounts, days since the last purchase, currency.
6. **Business context** — playbook Phase 1 "Business context draft and review": copy `project_templates/agent_template/references/business-context.template.md`, answer what steps 1–5 showed (what counts as a purchase, refund and voucher treatment, the amount's currency and meaning, customer groups the business uses, the horizon it plans on as an inference), review it with the user, continue to Phase 2.

**Solution slug:** `cltv` — all engagement files live in `agent_outputs/<project_slug>/` (`cltv` by default, `<prefix>-cltv` with a project prefix — `../shared/local_outputs.md` Step 2).

### Phase 2: Requirements Doc

- Title: `<Project Name> Requirements`
- File: `agent_outputs/<project_slug>/requirements.md`
- Body: `references/requirements_doc.md` (pre-fill from Phase 1)

Tell the user its path in one line (playbook Phase 2 step 5) and continue to Phase 3.

### Phase 3: Minimal Workflow

1. Read `../shared/push_pattern_td_workflows.md`, `references/workflow-setup.md` §2–§4 and the model guide §7 (horizon limits).
2. Copy `project_templates/workflow_template/` to `agent_outputs/<project_slug>/workflow/` and read its `README.md`.
3. **Name checks** — one command:
   - Sink database: default `td_agents`; it must hold no `cltv_*` tables (the output names are fixed, so one project per database). Taken → `cltv_<project_prefix>`. Created by the first run.
   - Workflow project: default `cltv_ais`; it must not exist yet (`tdx wf projects cltv_ais`).
   - `model_name`: `cltv_<model_type>_<n>m` with the project prefix in place of `cltv` (`-` → `_`). A retrain under the same name replaces that model, so confirm with the user that no other project uses it.
4. **Purchase SQL** — rewrite `workflow/sql/transactions.sql` from the Phase 1 findings, following `references/workflow-setup.md` §2: positive amounts, the purchase rule, refunds netted, null customer IDs dropped, epoch `time` formatted as a UTC date-time string (native TIMESTAMP columns cannot be stored in TD tables). Keep the three column aliases (`user_column`, `amount_column`, `timestamp_column`). Do not review the `.dig` files.
5. **Config** — edit `workflow/config.yml` in place: `sink_database`, `ml_batch_api_endpoint` (region), `source_table`, the three column names if the template names change, `model_name`, `model_type` and `prediction_period` (from the history span and the model guide §7), `min_transactions` (keep the floor), and the flaml settings only when `model_type` is `flaml`. Schedule and failure e-mail stay commented unless asked. No local validation.
6. **Approve, push, run** — `../shared/push_pattern_td_workflows.md` Step 5: show the config values that changed, the purchase SQL summary and both names; ask once to push, run and validate (Recommended); then push, tell the user the run takes minutes (bggg) or about the time budget plus overhead (flaml), run `cltv_launch`, and monitor. Never ask for a key: the AI Signals service provides it.
7. **Validate** — `references/workflow-setup.md` §4. A guard failure (empty transactions, horizon too long) → fix the SQL or the horizon, re-push, re-run.
8. Update `project_state.md`: names, model name and type, horizon, purchase-SQL summary, assumed defaults, validation results.
9. **Hands-on kit question** — playbook Phase 3 step 4: summarize the validated run, then ask with `AskUserQuestion` whether to build agent + dashboard + guides (Recommended), agent + dashboard, or nothing yet. Continue with Phase 4 Part A.

### Phase 4: Hands-on Testing and Customer Requirements

**Part A — Hands-on kit** (per the Phase 3 answer, or whenever the user asks):

1. **Agent** `<project_slug>-agent` (asked only if taken) — build and install it: `../shared/customer_agent_pattern.md` Steps 1–3 + `references/agent-setup.md`.
2. **Dashboard** — generate it with the command in the installed agent's `SKILL.md` and complete the build checks in `references/agent-setup.md`. The installed `references/generate-data.js` reads aggregate outputs and fills the adjacent HTML template. Never publish a dashboard or run a model to refresh it without separate approval.
3. If the guides were chosen: fill `workflow-guide.md` and `model-setup-walkthrough.md` as **interim** guides (`../shared/customer_agent_pattern.md` Step 4) and reinstall the agent.
4. Tell the user what was built and that testers can use the agent in new chats in this folder; show the **agent files** table from `references/agent-setup.md`, the rendered dashboard path and a starter prompt; update `project_state.md`.

**Part B — Customer requirements and model testing** (when `requirements.md` comes back; repeat as testing needs):

1. Read `project_state.md`, then the filled `requirements.md`.
2. Map the answers with the table at the end of `references/requirements_doc.md`; choose values with `references/workflow-setup.md` §2 and the model guide §7.
3. **Model-type test (when useful).** To compare `bggg` with `flaml`: record the current metrics in `project_state.md` first (the output tables are replaced by each run), then change `model_type` and `model_name` (a new name, so the earlier model stays registered), re-run, record the new metrics, and say which one is better for the decision, on the same holdout. Dual-cutoff `flaml` metrics are the honest ones.
4. Present the planned changes (purchase SQL, config values, schedules, alert e-mail); wait for approval.
5. Edit `workflow/sql/transactions.sql` and `workflow/config.yml` (and `cltv_launch.dig` for the schedule or alert e-mail), re-push, re-run, re-validate (`references/workflow-setup.md` §4). Compare with the previous run in `project_state.md`.
6. Merge the business answers into `business-context.md` (playbook Phase 4 Part B step 4).
7. Refresh the kit if it exists: rebuild the agent if the horizon, model type, model name or a table/column name changed (its column names and dashboard command depend on them); regenerate the dashboard using a new output path to preserve earlier snapshots; refresh the interim guides. Add the round to **Phase 4 iterations** in `project_state.md` and offer another round — not Phase 5 (playbook Phase 4, DEV → PROD).

### Phase 5: Parent Segment, Documentation, Final Agent

Only after the user says the forecast is ready and confirms the move (playbook Phase 4, DEV → PROD).

1. **Parent Segment** — `../shared/parent_segment_update.md` for the process; `references/parent_segment.md` for the attributes and example audiences — read it only after the user approves the plan. The attribute names carry the horizon; the churn attribute exists only for `bggg`.
2. **Documentation** — `../shared/customer_docs_pattern.md` + `references/docs-setup.md` → `docs/`.
3. **Confirm the business context** — playbook Phase 5 step 3.
4. **Finalize the agent** — `../shared/customer_agent_pattern.md` Step 5 + `references/agent-setup.md` (Finalize). If Phase 4 Part A was skipped, build the agent first (Steps 1–3).
5. **Final guides question** — ask whether to update `workflow-guide.md` and `model-setup-walkthrough.md` with the final production setup (Recommended), or create them if they were never built; on yes, `../shared/customer_agent_pattern.md` Step 4 (final) and reinstall.
6. Update `project_state.md` → "complete — engagement live".

---

## How It Works

| Step | What happens |
|---|---|
| Transactions | `sql/transactions.sql` builds `<transactions_table>`: one row per positive purchase with the customer ID, amount and timestamp. Guards: not empty; the horizon fits the history span (`bggg`: horizon below the span; `flaml`: at most half the span) |
| Train | `cltv_train`: `bggg` splits the timeline once (calibration, holdout); `flaml` splits it twice (dual cutoff) and searches models for `optimization_goal`. The holdout metrics go to `<train_output_table>`, and the model is registered under `model_name` |
| Predict | `cltv_predict` loads the registered model and writes one row per scored customer to `<pred_output_table>`: `pcltv_<n>month`, `pcltv_<n>month_pctile`, and `pchurn_<n>month` (bggg). The horizon comes from the model |
| Explain | The project agent reads the metrics and predictions; the guides describe the setup |

## Quick Reference

| Item | Value |
|---|---|
| Solution slug / short name | `cltv` / `CLTV` (e.g. `Loyalty CLTV`) |
| Workflow template | `project_templates/workflow_template/` → `agent_outputs/<project_slug>/workflow/` |
| Agent template | `project_templates/agent_template/` → `.claude/skills/<agent-name>/` |
| Dashboard | Agent `references/dashboard_template.html` + `generate-data.js`; build guide in `references/dashboard_template.md`; output `agent_outputs/<project_slug>/dashboards/cltv_summary_dashboard.html` |
| Workflow project / entry point | `cltv_ais` / `cltv_launch.dig` (transactions → train → predict); `train.dig` and `predict.dig` run alone |
| Config / project code | `config.yml` / `sql/transactions.sql` (rewritten per project) |
| Model | AI Signals `cltv_train` / `cltv_predict`, `bggg` (default) or `flaml` |
| Key outputs | `cltv_predictions` (Parent Segment), `cltv_metrics` (holdout), `cltv_transactions` (model input) |
| Agent name | `<project_slug>-agent` (`cltv-agent` by default) |
| Secrets | None to set — pass the injected `${secret:td.apikey}` unchanged; do not prepend `TD1 ` |
| API endpoint | `ml_batch_api_endpoint` — US by default; regions in the workflow README |
