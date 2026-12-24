---
name: sql-discrepancy-investigation
description: Use when a SQL result doesn't match an actual or reference number and someone needs to know why — estimated vs actual revenue or billing, subscription or member counts, LTV, payment or settlement reconciliation (card, PSP, carrier billing), dashboard vs finance figures, or "which query, or which part of the query, causes the gap". Reviews Treasure Data Trino/Hive SQL for reconciliation bugs, ranks candidate causes, writes read-only diagnostic SQL, plans the run-and-feed-back loop, and drafts a customer-facing investigation report or runbook. Not for slow or failing queries (trino-optimizer, trino) or plain query explanations.
owner: robert.asaka@treasure.ai
tier: 1
classification: product
compatibility: Works from SQL text alone. Running diagnostics needs read-only tdx query access to the account (or the customer runs them).
last-validated: 2026-12-24
known-limitations: |
  Without data access the result is a static review: ranked candidate causes and diagnostic SQL, never a confirmed cause.
  Diagnostics are read-only SELECT templates; the skill never fixes tables, re-runs workflows or changes customer SQL in place.
  The cause catalog covers common SQL, Treasure Data and billing pitfalls; business rules specific to a customer (contract terms, settlement files) must come from the customer.
  Diagnostic templates were checked on synthetic Trino data with planted causes, not on a customer dataset.
---

# SQL Discrepancy Investigation

Find out why a SQL aggregate differs from the number it should match (actual sales, billed amount, settlement, finance report). The job is to **narrow the gap down to specific queries, lines and rows**, fast, with evidence.

**The default output is candidate causes, not a verdict.** Until the diagnostic queries have run on real data and explain the gap, say "candidate cause", "could explain", "check first", and "needs confirmation on the data". Never say a cause is confirmed without numbers that account for it.

Not this skill: slow, failing or out-of-memory queries (`trino-optimizer`, `trino`, `trino-to-hive-migration`), or explaining what a query does when nothing is wrong.

Bundled references (relative to this skill's base directory, shown when the skill loads):
- `references/cause-catalog.md`: where gaps come from (time and time zones, duplicates, joins, filters and statuses, arithmetic, definitions, pipelines and freshness), each with how it shows up and how to confirm or rule it out.
- `references/diagnostic-sql.md`: tested read-only Trino templates D1–D10 (lowercase, partition-pruned).
- `references/report-template.md`: the investigation report and runbook structure, and a prompt for iterating in Treasure AI Studio or any chat.

## Workflow

1. **Pin down the gap.** Get:
   - the metric and both numbers (SQL result vs reference) with the difference, as an amount and a %
   - the period, the time zone the business uses, and which side is the source of truth
   - where the gap is largest, if known (a month, a site, a payment method)
   - the SQL: every query in the chain, in run order, with the input and output table of each
   - whether you can run queries on the account, or the customer must

   Ask only for what's missing. If the user names a customer, use the customer's name in the deliverables instead of "the customer".
2. **Explain the SQL in business terms.** For each CTE or step, say what it produces (orders, billable members, settled payments...), its grain (one row per what), and its filters. Map the lineage from source tables to the final number. For a chain of queries, list each step's inputs, outputs and dependencies, and check the run order.
3. **Compare definitions before code.** Many gaps are two correct numbers for different things: active members vs billed members vs settled payments, gross vs net of tax, order date vs billing or settlement date, ordered vs shipped. Write down both definitions side by side.
4. **List candidate causes** from `references/cause-catalog.md`. Point each one at the exact place in the SQL (CTE name, line, condition), and say which **direction** it pushes the number. Rank causes that push in the gap's direction first, but don't discard the others: the gap is the **net** of all causes, and causes in the opposite direction hide part of the rest (a +¥1.2M fan-out and a −¥0.2M lost join show up as a +¥1.0M gap). **Every join gets two candidates**: fan-out (D3) and lost rows on an inner join (D2), even when the user only mentions one.
5. **Rank them** High / Medium / Low, by how likely they are and how much of the gap they could explain. For each, write what result would support it and what would rule it out.
6. **Write diagnostic SQL** from `references/diagnostic-sql.md` for the top candidates. Use read-only SELECTs with placeholders for tables, columns and dates, and always a time filter (`td_time_range`) in the business time zone. Prefer:
   - a step-by-step waterfall (D4)
   - a breakdown of the gap by dimension (D9), which tells you where to look
   - targeted checks: duplicates, join coverage and fan-out, time zone edges, statuses
7. **Run, or hand over, and iterate.** If you have access, run the diagnostics with `tdx query -f <file> --json` and read the results. If the customer runs them, give the queries and the exact numbers to send back. Either way, re-rank the candidates with the results, and repeat with narrower queries until the sum of explained differences covers the gap. Keep a running table: cause → amount explained → evidence.
8. **Report.** Use `references/report-template.md`. Separate what is confirmed (with numbers) from what is still a candidate. Write it in the language the customer uses.

## Rules

- **Read-only.** Diagnostics are SELECTs. Don't fix tables, re-run workflows or edit the customer's SQL in place. Propose the corrected SQL as a separate query and show its result next to the original.
- **Always filter by time** with `td_time_range(time, '<start>', '<end>', '<tz>')`. The end date is excluded, and TD time functions use UTC unless you pass a time zone.
- **Share aggregates only.** Results that leave the account should hold counts and sums, not customer IDs, contract or payment IDs, emails or phone numbers. If a row-level example is needed, mask or hash the identifiers.
- **Account for the whole gap, with signs.** Fix causes one at a time and record how much each fix moves the result. Stop when the signed amounts add up to the difference (within rounding), or say clearly how much is still unexplained. When causes interact (a fan-out on duplicated rows), each amount depends on the order of the fixes, so report the order.
- **Don't over-claim.** One diagnostic that "looks off" is a lead, not a cause. A cause is confirmed when a diagnostic quantifies it and correcting it moves the SQL result by that amount.
- Write SQL in lowercase, like the rest of this Marketplace.

## Tone for customer-facing text

- Say "this needs checking", "this could explain part of the gap", "we recommend verifying this first", not "this is wrong".
- If there was no data access, state it: "Confirming the cause requires running these checks on the data."
- Present the AI's value as speed in finding what to check and producing the diagnostic SQL, not as a one-shot answer.

## Example

**Input:** "Our SQL says October subscription revenue is ¥12.84M but finance booked ¥12.31M. Here are the three queries we run in order."
**Do:**
1. Summarize each query and the lineage. Note that the gap is +¥530K (4.3%), so the SQL is too high: look for causes that inflate.
2. Candidates:
   - **High:** `join plans` on `plan_code` may fan out if the plan table has several rows per code (D3).
   - **High:** a UTC month filter includes Nov 1 00:00–08:59 JST and excludes the same hours of Oct 1 (D5).
   - **Medium:** refunds aren't excluded (D6).
3. Give D3, D5, D6 and the D4 waterfall with the October JST range.
4. After the results come back: the fan-out explains ¥410K, the time zone ¥90K, refunds ¥30K. That's ¥530K, the whole gap. Report those three as confirmed, with the corrected query.
