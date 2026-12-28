# Cause catalog

Where SQL-vs-actual gaps come from. For each cause: the **direction** it pushes the SQL result (↑ too high, ↓ too low, ↕ either), how it shows up, and the diagnostic that confirms or rules it out (`diagnostic-sql.md`).

Start with the direction and size of the gap, and check causes that push that way first. Keep the others on the list: the gap is the net of every cause, and a cause in the opposite direction hides part of the rest.

## 1. Time and time zones

| Cause | Dir. | Shows up as | Check |
|---|---|---|---|
| **UTC vs business time zone.** TD time functions (`td_time_range`, `td_time_string`, `td_interval`) use UTC unless you pass a time zone, so an October filter in UTC is 09:00 Oct 1 → 09:00 Nov 1 in Japan | ↕ | Gap concentrated at month or day edges; differs month to month | D5 |
| **End-date handling.** `td_time_range(time, '2026-10-01', '2026-10-31')` excludes Oct 31 (the end is exclusive). `between` on timestamps drops the last day after 00:00 | ↓ | Last day of the period missing | D5, D4 by day |
| **Wrong date column.** `time` is often the load or import time, not the order, billing or settlement date. Different tables may use different dates for "October" | ↕ | Rows near period edges move between months; a backfill lands in one day | D5, D10 |
| **Date stored as varchar.** `'2026-10-9' < '2026-10-10'` is false as text, and formats can mix | ↕ | Some days missing or extra | D4 by day |
| **Unused or mislabelled date variables.** A `${target_month}` parameter that isn't actually used, or a column named `billing_date` that holds the order date | ↕ | Same result for every month, or one month shifted | Read the SQL; D4 by day |

## 2. Duplicates and missing rows

| Cause | Dir. | Shows up as | Check |
|---|---|---|---|
| **Duplicate loads.** A non-idempotent `insert into` re-run after a workflow retry, an append-mode connector that re-imports a file, or streaming events that are re-sent | ↑ | The same business key appears in several load times | D1, D10 |
| **Duplicate source rows by design.** Status-history tables (one row per status change), several line items per order, or one row per payment attempt | ↑ | Rows per key > 1 with different statuses or attempts | D1, D6 |
| **Dedup picks the wrong row.** `row_number()` with ties or the wrong `order by` keeps an old status | ↕ | Counts are right but amounts or statuses are off | D1 with the dedup key |
| **Late or missing data.** The actual includes data that hadn't arrived when the SQL ran (late files, streaming delay), or a load failed for a day | ↓ | Recent days low; one day near zero | D4 by day, D10 |

## 3. Joins

| Cause | Dir. | Shows up as | Check |
|---|---|---|---|
| **Fan-out.** The right-hand table has several rows per join key (plan history, several addresses, a mapping table with duplicates), so amounts are multiplied | ↑ | Rows after the join > rows before | D3, D4 |
| **Lost rows on an inner join.** Keys missing in the dimension table (new plans, deleted members, keys with different case, spaces or types) drop out | ↓ | Matched share < 100% | D2 |
| **Grain mismatch across steps.** Joining a monthly table to a daily one, or a member-level table to a payment-level one | ↑ | Fan-out between two specific steps of a chain | D3, D4 |
| **`not in` with NULLs.** `x not in (select y ...)` returns nothing if `y` has a NULL | ↓ | An exclusion step removes everything or a whole segment | D2 on the subquery |

## 4. Filters, statuses and scope

| Cause | Dir. | Shows up as | Check |
|---|---|---|---|
| **Status handling.** Failed, refunded, cancelled, charged-back, retried or test transactions are counted on one side but not the other | ↕ | Gap matches the sum of one status | D6 |
| **Scope mismatch.** Site, service, brand, country or payment-method filters differ between the SQL and the actual (for example the SQL excludes a site the actual includes) | ↕ | Gap concentrated in one dimension value | D9 |
| **Different filters per branch.** A `union` where each branch (one per carrier or payment method) filters dates or statuses differently | ↕ | Gap concentrated in one branch | D9, D4 per branch |
| **A final `where` drops rows the actual keeps.** Often NULL handling: `where col <> 'x'` also drops NULLs | ↓ | Count of rows with NULL in the filtered column | D6 with `coalesce` |

## 5. Arithmetic and types

| Cause | Dir. | Shows up as | Check |
|---|---|---|---|
| **Integer division.** In Trino, `bigint / bigint` truncates: `7 / 2 = 3`. `amount * 100 / 110` on bigint loses the remainder on every row | ↓ | Small, steady shortfall that grows with row count | D7 |
| **Rounding per row vs on the total.** Rounding or tax conversion (`ceiling`, `floor`, `round`, `cast`) row by row vs once on the sum; Trino `round` is half away from zero | ↕ | Gap of about 0.5 per row × rows | D7 |
| **Tax-inclusive vs tax-exclusive.** One side includes tax, the other doesn't, or a rate changed in the period | ↕ | Gap ≈ tax rate × amount | D9 by tax flag |
| **Approximate functions.** `approx_distinct` has a 2.3% standard error by default, and `approx_percentile` is approximate | ↕ | Counts off by 1–3% | D8 |
| **`count(*)` vs `count(distinct ...)` vs `count(col)`.** Rows, unique entities and non-NULL values are three different numbers | ↕ | Ratio of the two numbers ≈ rows per entity | D1, D8 |
| **Double and float sums.** Floating-point sums of money drift slightly and depend on order | ↕ | Gap of a few units in very large sums | `sum(cast(x as decimal(38, 2)))` |

## 6. Business definitions

| Cause | Dir. | Shows up as | Check |
|---|---|---|---|
| **Different metric.** Active members vs billed members vs successful payments vs settled amount vs recognized revenue | ↕ | Gap is structural and similar every month | Write both definitions down |
| **Billing-cycle differences.** Payment methods can bill and settle on different cycles: carrier billing, for example, may charge for the usage month and pay out one or two months later, while card or PSP billing may charge on each member's signup anniversary. Check the actual cycle for each method with the customer. Pro-rating, free trials and plan changes inside the month add more | ↕ | Gap moves when you shift the month for one payment method | D9 by payment method and month |
| **Price changes and historical prices.** The SQL uses the current price list and the actual uses the price at the time | ↕ | Gap concentrated in plans whose price changed | D9 by plan |

## 7. Pipelines and freshness (chains of queries)

| Cause | Dir. | Shows up as | Check |
|---|---|---|---|
| **Wrong run order.** A step reads a table that the previous step hadn't refreshed yet | ↕ | Intermediate table's latest data is older than its input's | D10 |
| **Stale or wrong-month intermediate table.** A step reads last month's output, or a table another workflow overwrote | ↕ | Intermediate row counts don't change between months | D10, D4 |
| **Partial overwrite.** `insert overwrite` or delete-then-insert covers only some partitions or sites | ↕ | Some days or sites match and others don't | D9 by day and site |
| **Different engine.** The same SQL run on Hive and on Trino can differ (division, string-to-date casts, NULL handling) | ↕ | The two engines return different numbers on the same data | Run both and compare |
