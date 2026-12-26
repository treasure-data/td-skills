---
name: message-impact-measurement
description: Use when asked whether a message, campaign, journey step, email, push, SMS or LINE/WhatsApp send changed customer behavior — incrementality, uplift, lift, holdout or control-group analysis, A/B test readout against a control, causal impact, "did the campaign work", "would they have bought anyway", sample ratio mismatch, CUPED, difference-in-differences, sample size or holdout size for the next send, attribution vs incrementality, or a campaign impact scorecard on Treasure Data tables (including CDP journey A/B test steps with a Control variant). Not for multi-touch attribution modelling (fde-mta) or journey funnel and stage reporting (journey).
owner: robert.asaka@treasure.ai
tier: 1
classification: product
compatibility: Requires running python3 (3.8 or later, standard library only) and read-only tdx query access.
last-validated: 2026-12-24
known-limitations: |
  Read-only: it runs SELECT queries and local statistics. It never creates tables, segments or holdouts.
  Needs a randomized holdout (or a documented fallback, labelled "estimated, not proven"). Without assignment data for the control group it cannot measure incrementality.
  Statistics use normal approximations: z-test and Wald CI for binary KPIs, switching to Fisher exact and the Newcombe score CI for small counts or 0%/100% rates; Welch for means. Units that share a customer are treated as independent, so borderline results with many multi-unit customers need care.
  The journey mapping was checked on live ap01 journey tables with A/B steps; outcome SQL was checked on synthetic data generated in Trino, not on a customer dataset.
---

# Message Impact Measurement

Decide whether a message **changed behavior**: did people do something they would not have done without it? Report how big the change was and how sure we are. The answer always compares the people who were **assigned** to get the message with a comparable randomized group who were **not**.

Not this skill: crediting conversions across many touchpoints (multi-touch attribution, `fde-mta`), or journey stage, funnel and Sankey reporting (`journey`). Use this skill when the question is "what did this send cause?".

Bundled files (paths relative to this skill's base directory, shown when the skill loads; if you can't see it, find the script with the Glob pattern `**/message-impact-measurement/scripts/uplift_stats.py`):
- `references/data-mapping.md`: the three inputs every analysis needs (`assign`, `outcome`, optional `msg`) and how to build them from a campaign table, a **CDP journey A/B test step**, parent segment behaviors or any event table. Read it first.
- `references/sql-templates.md`: tested Trino templates T0–T6 that run on those inputs.
- `scripts/uplift_stats.py`: all statistics. **Never compute p-values, CIs, MDE or sample sizes by hand.**

```bash
python3 -I <skill dir>/scripts/uplift_stats.py --json '{"type":"binary","n_t":587,"x_t":236,"n_c":131,"x_c":9,"min_meaningful_pp":3}'
```

Types: `binary` (conversion rate), `continuous` (per-unit mean, e.g. revenue), `srm` (sample-ratio check), `sample_size` (planning). Pass a JSON list to run several at once; `label` is echoed back. Numbers may be passed as strings (as `tdx query --json` returns doubles). Bad input exits 2 with an `error:` line. If a result has a `warning`, report it before any verdict.

## Workflow

1. **Pin down the question.** Get the campaign or journey step, the target behavior (KPI) and how it is counted, the unit that was randomized (customer, device, account), the measurement window, and the planned holdout share. Agree a **minimum meaningful effect** (for example +2 pp, or ¥150 per customer) before looking at results. If the user has no view, propose one from the business case.
2. **Map the data** into `assign` and `outcome` (and `msg` if engagement data exists) with `references/data-mapping.md`. Confirm the mapping with the user when column meaning is a guess. Never treat "received / opened" as the treatment group: treatment is everyone **assigned** to it.
3. **Check the design before looking at results** (T0, T4):
   - **One row per unit per campaign.** Duplicates (re-entry, several devices) must be resolved first.
   - **Sample-ratio check:** run `{"type":"srm", ...}` on the T0 counts against the planned control share. If it is flagged (p < 0.001), stop and investigate the assignment. Mention it when p < 0.05.
   - **Balance:** compare pre-period behavior and profile mix by group. Groups should differ only by noise.
   - **Window complete?** If `start + window > data as-of`, the result is provisional. Pass `"window_complete": false`.
4. **Measure the primary effect: intention-to-treat (ITT).** Everyone assigned to treatment vs everyone in control (T1 for binary KPIs, T3 for continuous ones). This is the headline number.
5. **Run the stats** with `uplift_stats.py`. It returns the difference, relative lift, 95% CI, p-value, MDE at 80% power, incremental conversions and a verdict hint. Pass `delivered_share` (from T2) for the treatment-on-treated estimate, the effect per person actually reached.
6. **Explain what's behind it:**
   - **Engagement trap** (T2): show openers/clickers vs the rest *only* to explain why that comparison is biased.
   - **Who responded:** split by **pre-treatment** attributes only (segment, region, tier). Run the stats per subgroup and warn that many small subgroups produce false positives. Label it exploratory.
   - **Attribution vs incrementality** (T5): compare credited conversions with incremental conversions.
   - **Money** (T3 with revenue as the value): incremental revenue per assigned unit and in total.
7. **Give a verdict and a recommendation** in the format below. For several campaigns, build a **scorecard** (T1 groups by campaign) and rank by incremental conversions per 1,000 assigned units.

## Verdict vocabulary

| Verdict | When |
|---|---|
| **Changed behavior** | p < 0.05 and the CI excludes 0 in the desired direction |
| **Negative effect** | significant in the wrong direction (check unsubscribes and complaints too) |
| **No meaningful effect** | not significant, and the whole CI is inside ± the minimum meaningful effect |
| **Inconclusive (underpowered)** | not significant, and MDE > minimum meaningful effect. Recommend a bigger holdout or a longer run (`sample_size`) |
| **Provisional** | the measurement window isn't over yet |

Never call a non-significant result "no effect" unless the CI rules out a meaningful effect.

## Rules

- **Compare assigned groups, not engaged people.** Opening is self-selected. Engaged customers are more active anyway, so openers vs non-openers (or openers vs control) inflates the effect.
- **Seasonality hits both groups.** During a holiday sale, the control buys more too. The uplift is treatment minus control, not treatment minus last month.
- **Use the KPI and window defined before launch.** Don't shop for the window or KPI that looks best. Label secondary KPIs exploratory.
- **Keep zero-outcome units.** Revenue or activity per assigned unit includes the units that did nothing. Ratio metrics (per active day, per order) drop units, and the send can change who is left. Report the share of units kept per group if you use one.
- **Same window per unit.** Measure each unit from its own start (send or step-entry time) for the same number of days. For journeys, entry times differ by person.
- **Multiple units per customer** (devices, accounts) share behavior, so the standard error is slightly too small. Say so if the result is borderline, or analyze at customer level.
- **Small controls** (< 100 units) give wide CIs. Always show the CI and MDE next to the point estimate.
- **Several variants against one control** (A, B and Control): compare each variant with control, and warn that the chance of one false positive grows with the number of comparisons.
- Queries are read-only. Filter event tables by time (`td_time_range`) to the analysis period. Share only aggregates; don't put customer IDs or contact details in results or reports.

## No holdout? Use fallbacks, with caveats

1. **Difference-in-differences:** targeted vs similar units that were eligible but not sent (suppressed, no consent, capacity-capped), pre vs post. Check that pre-trends are parallel.
2. **Matched comparison:** match on pre-period behavior and profile, then compare the post-period.
3. **Interrupted time series** on the targeted group, with last year's seasonality.

Label these "estimated, not proven". Recommend a holdout for the next send: in a CDP journey, an A/B test step with a **Control** variant; for other sends, a fixed hash split (`references/data-mapping.md`). Size it with `{"type":"sample_size", ...}`.

## Output format

```
**Did "<campaign>" change behavior?** <Verdict>
- KPI: <definition> within <N> days of <send / step entry>
- Treatment <rate_t> vs control <rate_c> → **<diff> pp** (95% CI <lo> to <hi>, p = <p>), <rel>% relative lift
- ≈ <incremental> extra <customers/devices> did it because of the message (CI <lo>–<hi>), <per 1,000> per 1,000 assigned
- Design checks: holdout <x>% (SRM ok / flagged), groups balanced on <…>, window complete / provisional
- Why not "openers vs non-openers": openers did <a>%, but they were more engaged to begin with
- Who responded most: <subgroup> (exploratory)
- Recommendation: scale / iterate / stop / re-test with a bigger holdout (<n> units for a <mme> effect)
```

For a scorecard, use one table row per campaign: campaign, KPI, n_t / n_c, rate_t, rate_c, diff pp [CI], p, verdict. If the `grid-dashboard` skill is available, it renders this well.

## Example

**Input:** "Did last month's firmware reminder push work? 15% of eligible devices were held out."
**Do:** Map `assign` from the campaign's assignment table (unit = device) and `outcome` from firmware-update events. T0 shows 587 treatment and 131 control devices; run the SRM check against 0.15. Run T1 with a 14-day window, then `uplift_stats.py` binary.
**Answer:** "Changed behavior. 40.2% of reminded devices updated within 14 days vs 6.9% in the holdout: +33 pp (95% CI +27 to +39, p < 0.001), about 196 extra updated devices. The control is 18% of devices vs the planned 15% (SRM p = 0.015, below the p < 0.001 flag), so check the eligibility rule, but it can't explain a 33 pp gap." Add the engagement-trap note, then recommend making the reminder an always-on trigger for each new firmware release.
