# Report and runbook templates

Write the report in the customer's language. If the user names the customer, address them by name instead of "the customer". Keep the hedged tone from SKILL.md until a cause is confirmed with numbers.

## Investigation report / runbook

```markdown
# SQL discrepancy investigation: <metric>, <period>

## 1. Purpose
<What we are reconciling, between which two numbers, and why it matters.>

## 2. Assumptions and constraints
- Data access: <we can / cannot run queries on the data; who runs the diagnostics>
- What we can conclude now: <static review only / confirmed with data>
- Time zone and period: <for example JST, 2026-10-01 to 2026-10-31 inclusive>

## 3. Inputs
| Input | Status |
|---|---|
| All SQL, in run order | received / missing |
| Input and output table of each query, and dependencies | |
| Target period | |
| SQL result | |
| Actual (reference) figure and its source | |
| Gap (amount and %) | |
| Table definitions | |
| Intermediate results | |
| Business rules (statuses, billing cycles, tax) | |

## 4. Approach
1. Map the SQL structure and lineage
2. Summarize each CTE and query in business terms
3. Compare metric definitions on both sides
4. List and rank candidate causes
5. Write the diagnostic SQL
6. Run it on the data
7. Feed the results back and re-rank the candidates
8. Repeat until the gap is explained

## 5. Initial review
| Priority | What to check | Where in the SQL | Why it could cause the gap (direction) | How to confirm or rule out |
|---|---|---|---|---|
| High | ... | ... | ... | D3 |

## 6. Diagnostic SQL
<The queries, each with what to send back.>

## 7. Results so far
| Cause | Status | Amount explained | Evidence |
|---|---|---|---|
| ... | confirmed / candidate / ruled out | ... | D4 step 2 → 3 |
| **Unexplained** | | <gap minus the signed sum explained> | |

Amounts are signed (+ inflates the SQL result, − lowers it) and measured by fixing one cause at a time in the order listed.

## 8. Next actions
- [ ] Run the diagnostic SQL (<who>)
- [ ] Send back the results
- [ ] Re-rank the candidates and run follow-up checks
- [ ] Agree the corrected definition or SQL
```

## Prompt for iterating in Treasure AI Studio (or any chat)

Give the customer or colleague this prompt when they will iterate on their side:

```text
The SQL below computes <metric> for <period>. It differs from the actual figure, and we need to find where in the SQL logic the gap could come from.
Don't state a confirmed cause. List candidate causes ranked by priority, say which direction each one moves the result, what to check for each, and the read-only diagnostic SQL to run next.

[SQL, in run order]
...

[Comparison]
Period: ...
SQL result: ...
Actual: ...
Gap: ...

[Business rules]
Statuses counted, tax handling, billing cycles per payment method, time zone: ...
```

After each run, paste the diagnostic results back with: "Here are the results of the diagnostics. Update the ranking, say how much of the gap each confirmed cause explains, and give the next queries."

## Sharing results

Share aggregates only: counts, sums, and dimension codes. Don't send customer IDs, contract or payment IDs, emails or phone numbers outside the account. If a row-level example is unavoidable, mask or hash the identifiers first.
