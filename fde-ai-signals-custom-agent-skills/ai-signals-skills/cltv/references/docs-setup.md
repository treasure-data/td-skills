# CLTV — Documentation Set Content

CLTV content for the Phase 5 docs. File names, audience headers, create order and update rules are in `../../shared/customer_docs_pattern.md`. Docs go to `agent_outputs/<project_slug>/docs/`. Doc titles: `# <Project Name> <Doc Name>` (e.g. `# Customer Value CLTV Runbook`).

Sources for every value: `project_state.md`, `requirements.md`, `business-context.md`, the deployed working copy (`workflow/config.yml`, `workflow/sql/transactions.sql`, `workflow/cltv_launch.dig` for the schedule and alert e-mail), and the latest validation results. Describe what is deployed, not template defaults. Parameter meanings come from `workflow/README.md` — reword them for the audience instead of copying config syntax.

## 1. `docs/architecture.md` (customer)

- Data flow: source purchase table → `sql/transactions.sql` → transactions table → AI Signals CLTV training (holdout metrics) → AI Signals CLTV scoring → predictions table → Parent Segment attributes; metrics table → customer agent
- TD workflow project name and entry point (`cltv_launch`), schedule, sink database, and the transactions, metrics and predictions table names
- Model type and horizon in plain words (for example, "a probabilistic model that forecasts the next 6 months")
- Output columns the customer will use: `pcltv_<n>month`, `pcltv_<n>month_pctile`, and `pchurn_<n>month` (probabilistic model only)

## 2. `docs/behavior.md` (customer)

Plain English, no YAML. For this customer:

- **What is a purchase** — the purchase rule, the refund and voucher treatment, the amount used as value, and the history window, from the requirements answers
- **What the forecast means** — predicted spend over the horizon in the amount's unit; the percentile as a rank against all scored customers; the churn probability as the chance of no purchase in the window (probabilistic model only)
- **Who is scored** — the population, the minimum purchases a customer needs, and why one-time buyers are not in the output
- **Limits** — the forecast is directional for long horizons; it applies to existing repeat customers only; stale data pushes values down
- **Using the values** — the Parent Segment attributes and the example audiences built in Phase 5 Step 1

## 3. `docs/eval_results.md` (customer)

- Date and session of the run validated
- Holdout metrics in business terms: ranking quality (the Gini-based measure) for ranking runs; the typical error in the amount's unit against the average predicted value for value runs; churn separation and calibration for the probabilistic model
- Result of each check in the Validate section of `workflow-setup.md` (pass or fail with the numbers): customers, rows written, percentile and churn ranges, scored population against the purchase base
- Known limitations and what would improve them

## 4. `docs/runbook.md` (internal)

- Working copy path and TD project name; re-deploy: edit `workflow/config.yml` or `workflow/sql/transactions.sql` → `( cd workflow && tdx wf push -y )` → `tdx wf run <project>.cltv_launch` → validate
- Monitoring: `tdx wf sessions <project>`, `tdx wf timeline <project>.cltv_launch --follow`, `tdx wf attempt <id> tasks` / `logs +<task>`
- Retraining versus scoring: `tdx wf run <project>.train` retrains only; `tdx wf run <project>.predict` rescores with the registered model
- Schedule and failure-alert recipient (from `cltv_launch.dig`); how to change them (edit the `.dig`, re-push)
- Model: the AI Signals CLTV service, `model_name`, `model_type`, horizon; the API endpoint (region); no secrets to manage
- Changing the horizon or the model type: a new `model_name`, a retrain, and the metrics recorded before the run (the output tables are replaced)
- The troubleshooting tables from `workflow-setup.md` §3 and `ai-signals-guide.md` §12, filtered to what applies to this customer
- The transactions SQL as deployed (path) and every change made beyond the config, with dates
- Rebuilding the customer agent after config or SQL changes (`../../shared/customer_agent_pattern.md`)

## 5. `docs/access_ownership.md` (internal)

Standard content per `../../shared/customer_docs_pattern.md`, plus: TD project name, sink database, transactions, metrics and predictions table names, the Parent Segment name, the customer agent name and path (`.claude/skills/<agent-name>/`).
