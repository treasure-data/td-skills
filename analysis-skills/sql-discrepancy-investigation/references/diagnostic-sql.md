# Diagnostic SQL (Trino)

Read-only templates. Replace every `<placeholder>`. Keep the `td_time_range` filter and pass the business time zone (for example `'JST'`, `'Asia/Tokyo'` or `'UTC'`); TD time functions use UTC when it's omitted, and the end date is excluded. Run one statement per file:

```bash
tdx query -f d1.sql --json
```

The JSON array follows progress lines on stdout, so parse from the first `[`. Each template returns aggregates, so its result can be shared. Where a template lists keys (D3b), they are dimension codes, not customer identifiers.

If `time` is the load time rather than the business date (D10 tells you), filter on the business date column and widen the `td_time_range` so the load dates are covered.

## D1. Duplicates by business key

```sql
with k as (
  select <key columns>,
         count(*) as row_count,
         count(distinct time) as load_times,
         sum(<amount>) as total_amount,
         max(<amount>) as one_row_amount
  from <db>.<table>
  where td_time_range(time, '<start>', '<end>', '<tz>')
  group by <key columns>
)
select count(*) as keys,
       count_if(row_count > 1) as duplicated_keys,
       sum(row_count) - count(*) as extra_rows,
       count_if(load_times > 1) as keys_loaded_more_than_once,
       sum(if(row_count > 1, total_amount - one_row_amount, 0)) as extra_amount_if_identical_copies
from k
```

- `keys_loaded_more_than_once` > 0 points at duplicate loads (retried `insert into`, re-imported files). Duplicates within a single load point at the source grain (status history, line items, payment attempts).
- `extra_amount_if_identical_copies` assumes the duplicates are copies. Check a few keys before relying on it.

## D2. Join coverage (rows lost on an inner join)

```sql
with d as (
  select distinct <dim key> as k from <db>.<dimension table>
),
dn as (
  select distinct lower(trim(cast(<dim key> as varchar))) as k from <db>.<dimension table>
)
select if(d.k is null, 'unmatched', 'matched') as join_status,
       count(*) as row_count,
       sum(f.<amount>) as amount,
       count_if(d.k is null and dn.k is not null) as matches_after_trim_lower
from <db>.<fact table> f
left join d on d.k = f.<fact key>
left join dn on dn.k = lower(trim(cast(f.<fact key> as varchar)))
where td_time_range(f.time, '<start>', '<end>', '<tz>')
group by 1
order by 1
```

`matches_after_trim_lower` > 0 means keys differ only in case, spaces or type.

## D3. Join fan-out (rows multiplied by a join)

```sql
with d as (
  select <dim key> as k, count(*) as dim_rows
  from <db>.<dimension table>
  group by 1
)
select count(*) as fact_rows,
       sum(coalesce(d.dim_rows, 0)) as rows_after_inner_join,
       count_if(d.dim_rows > 1) as fact_rows_with_multiple_matches,
       sum(if(d.dim_rows > 1, f.<amount> * (d.dim_rows - 1), 0)) as extra_amount_from_fanout
from <db>.<fact table> f
left join d on d.k = f.<fact key>
where td_time_range(f.time, '<start>', '<end>', '<tz>')
```

**D3b.** Which keys fan out:

```sql
select <dim key> as k, count(*) as dim_rows
from <db>.<dimension table>
group by 1
having count(*) > 1
order by 2 desc
limit 50
```

If the dimension has validity dates (price or plan history), the join needs the date condition too, and D3 should count matches with that condition.

## D4. Step-by-step waterfall

Paste the investigated query's CTEs unchanged, then count each step. Use the step's own grain for `<entity>` (order, member, payment).

```sql
with
step1 as (<CTE 1 from the investigated SQL>),
step2 as (<CTE 2>),
step3 as (<CTE 3>)
select 1 as step_no, 'step1: <what it holds>' as step, count(*) as row_count, count(distinct <entity>) as entities, sum(<amount>) as amount from step1
union all
select 2, 'step2: <what it holds>', count(*), count(distinct <entity>), sum(<amount>) from step2
union all
select 3, 'step3: <what it holds>', count(*), count(distinct <entity>), sum(<amount>) from step3
order by 1
```

- Rows rising after a join: fan-out (D3). Falling after a join: lost keys (D2). Falling after a filter: check that the filter matches the actual's definition (D6).
- For a chain of separate queries, count each query's output table the same way, with the same period filter.
- Add `group by` on day or dimension to see where a step changes.

## D5. Time zone edges

```sql
select td_time_string(time, 'M!', 'UTC') as month_utc,
       td_time_string(time, 'M!', '<tz>') as month_local,
       count(*) as row_count,
       sum(<amount>) as amount
from <db>.<table>
where td_time_range(time, '<start minus 1 day>', '<end plus 1 day>', 'UTC')
group by 1, 2
order by 1, 2
```

Rows where `month_utc` ≠ `month_local` are counted in a different month depending on the time zone. Use `'d!'` instead of `'M!'` for day-level reports. The same check works on a business date column if it's a unix time.

## D6. Status, type and flag breakdown

```sql
select coalesce(cast(<status column> as varchar), '(null)') as status,
       coalesce(cast(<flag column, e.g. test or refund flag> as varchar), '(null)') as flag,
       count(*) as row_count,
       count(distinct <key>) as keys,
       sum(<amount>) as amount
from <db>.<table>
where td_time_range(time, '<start>', '<end>', '<tz>')
group by 1, 2
order by amount desc
```

Compare each status's amount with the gap. A gap that equals one status's total (refunds, failed retries, test orders) is a strong lead. `(null)` rows are what `where status <> 'x'` silently drops.

## D7. Integer division and rounding

```sql
select count(*) as row_count,
       sum(<expression exactly as written in the SQL>) as as_written,
       sum(<the same expression with one operand as double, e.g. amount * 100e0 / 110>) as exact,
       sum(round(<the double expression>)) as rounded_per_row,
       round(sum(<the double expression>)) as rounded_on_total,
       sum(floor(<the double expression>)) as floored_per_row,
       sum(ceiling(<the double expression>)) as ceiling_per_row
from <db>.<table>
where td_time_range(time, '<start>', '<end>', '<tz>')
```

`as_written` < `exact` with bigint inputs means integer division (`7 / 2 = 3` in Trino). Compare the rounding variants with how the actual is computed (per invoice, per line, or on the total).

## D8. Counting variants

```sql
select count(*) as row_count,
       count(<entity>) as non_null_values,
       count_if(<entity> is null) as null_values,
       count(distinct <entity>) as distinct_exact,
       approx_distinct(<entity>) as distinct_approx
from <db>.<table>
where td_time_range(time, '<start>', '<end>', '<tz>')
```

Rows, non-NULL values and distinct entities are different numbers. `approx_distinct` has a 2.3% standard error by default; use the exact count for reconciliation.

## D9. Where the gap is: SQL result vs actual by dimension

```sql
with est as (
  -- the investigated query's final result, grouped by the dimension
  select cast(<dimension> as varchar) as dim, sum(<amount>) as sql_amount
  from <final step or output table>
  group by 1
),
act as (
  -- actual figures: a table, or values typed in from the finance report
  select dim, actual_amount
  from (values ('<dimension value 1>', <actual 1>), ('<dimension value 2>', <actual 2>)) as t(dim, actual_amount)
),
g as (
  select coalesce(e.dim, a.dim) as dim,
         coalesce(e.sql_amount, 0) as sql_amount,
         coalesce(a.actual_amount, 0) as actual_amount,
         coalesce(e.sql_amount, 0) - coalesce(a.actual_amount, 0) as gap
  from est e
  full outer join act a on a.dim = e.dim
)
select dim, sql_amount, actual_amount, gap,
       round(gap * 1e0 / nullif(sum(gap) over (), 0), 3) as share_of_total_gap
from g
order by abs(gap) desc
```

Run it by day, site, payment method, plan or status. A gap that sits in one value tells you which branch, filter or source to read. A gap spread evenly across values points at a global cause (time zone, tax, rounding, a join used everywhere).

## D10. Load times and freshness

```sql
select '<db>.<table>' as table_name,
       count(*) as row_count,
       td_time_string(min(time), 's!', '<tz>') as min_time,
       td_time_string(max(time), 's!', '<tz>') as max_time,
       count(distinct td_time_string(time, 'd!', '<tz>')) as distinct_time_days,
       min(<business date column>) as min_business_date,
       max(<business date column>) as max_business_date
from <db>.<table>
where td_time_range(time, '<start minus some days>', null, '<tz>')
-- union all: the same select for every table in the chain
```

- Few `distinct_time_days` with a wide business-date range means `time` is the load time: filter on the business date instead.
- In a chain, each output table's `max_time` should be later than its inputs'. If not, a step ran before its input was refreshed, or it reads a stale table.
