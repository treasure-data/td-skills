# CLTV — Reusable Dashboard Setup

Use in Phase 4 when the user chooses the dashboard, on an explicit dashboard request, and when refreshing a previously built hands-on kit. The reusable code and config contract live in `../project_templates/dashboard_template/README.md`; read it before collecting data. This is a local, aggregate-only snapshot, not a scheduled model run or a hosted BI application.

## Build the project copy

1. Verify the intended account and region with `tdx status`. Never switch or override a Treasure Work profile. Confirm that `project_state.md` and the workflow working copy identify the intended deployed outputs. Do not start or retrain a workflow to populate a dashboard without explicit execution approval.
2. Copy `project_templates/dashboard_template/` to `agent_outputs/<project_slug>/dashboard_tool/`. Keep the source template account-neutral. If the destination already exists, inspect it and preserve project customizations; do not overwrite it blindly.
3. Create `agent_outputs/<project_slug>/dashboard-config.json` from `config.example.json` in that copy. Map from the actual workflow configuration:

   | Dashboard field | Workflow setting |
   |---|---|
   | `database` | `sink_database` |
   | `tables.transactions` | `transactions_table` |
   | `tables.metrics` | `train_output_table` |
   | `tables.predictions` | `pred_output_table` |
   | `columns.user`, `.amount`, `.timestamp` | `user_column`, `amount_column`, `timestamp_column` |
   | `horizon_months` | `prediction_period` as an integer |
   | `model_type`, `model_name` | Same-named settings |

   Use the project display name as `title`. Leave `currency` null unless confirmed in `business-context.md`. Review the configured value/risk thresholds and amount-bin edges; defaults are descriptive, not validated campaign policies. Optional `run_context` stores display labels such as a verified workflow attempt and its as-of date, not proof that the tables still belong to that run.
4. Run the collector's `--dry-run` into a new preview directory under the engagement directory, then collect into a different new snapshot directory. Schema checks precede data queries. The live collection performs only SELECTs and schema reads; it never writes TD data, reads customer profiles, or exports customer IDs. Keep the output tables stable while the queries run; they are not an atomic database snapshot.

   From the Work Folder root (replace `<project_slug>` and `<snapshot>`):

   ```bash
   python3 -I agent_outputs/<project_slug>/dashboard_tool/collect_cltv.py --config agent_outputs/<project_slug>/dashboard-config.json --output-dir agent_outputs/<project_slug>/dashboard-preview-<snapshot> --dry-run
   python3 -I agent_outputs/<project_slug>/dashboard_tool/collect_cltv.py --config agent_outputs/<project_slug>/dashboard-config.json --output-dir agent_outputs/<project_slug>/dashboard-data-<snapshot>
   python3 -I agent_outputs/<project_slug>/dashboard_tool/render_dashboard.py --input agent_outputs/<project_slug>/dashboard-data-<snapshot>/analysis.json --output-dir agent_outputs/<project_slug>/dashboard-report-<snapshot>
   ```

   Use a new snapshot suffix each time. Collection requires a new output directory; rendering requires a new or empty one. Do not erase or overwrite prior snapshots to refresh the dashboard.
5. Inspect the bundle's warnings and the rendered `analysis.md`; flag invalid/duplicate predictions, stale input, unknown currency, weak holdout performance and coverage gaps rather than silently presenting a healthy dashboard. Verify that count and predicted-value totals reconcile across distributions. BGGG has churn analyses; FLAML intentionally does not.
6. Open `dashboard-report-<snapshot>/dashboard.html` with the document-preview tool if available, otherwise provide its absolute local path. Keep all project configs, bundles, SQL/logs and reports under the engagement directory; do not commit them to this public skill, publish, email, activate, or upload them without separate approval.
7. Record the config, data snapshot and rendered report paths, as-of date and caveats in `project_state.md`. Tell the user the dashboard is a static snapshot; a refreshed file does not refresh the model or its underlying purchase history.

## Refresh and interpretation

- On a dashboard request, the project agent can reuse the recorded `dashboard_tool/` and config; if missing, route to the setup skill to build them. Reconcile the config with current deployed table and column names before querying.
- Regenerate only the analysis snapshot after a new approved model run. Change the dashboard config if database, table/column names, horizon or model type changed. Retain earlier bundles for comparisons; latest-output tables alone cannot establish improvement over time.
- Distinguish service percentile bands from exact top-N% cohorts: the collector uses deterministic ranking for concentration, not a rounded percentile shortcut.
- Report excluded customers separately; missing CLTV is not zero. Purchase-day coverage is empirical, not a universal eligibility claim.
- TD output `time` is a table-write timestamp, not a verified forecast anchor. Never infer future calendar forecast windows from it.
- Predicted value concentration is not treatment lift or observed revenue. A value × churn cell is a review cohort, not expected lost revenue or a validated retention ROI calculation.
