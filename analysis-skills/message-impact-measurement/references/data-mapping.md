# Data mapping: assign, outcome, msg

Every template in `sql-templates.md` reads up to three CTEs. Build them once per analysis, confirm them with the user, then paste them into the templates in place of `{{assign}}`, `{{outcome}}` and `{{msg}}` (each placeholder is a complete `name as (...)` CTE).

Use one business time zone for every date (for example `'Asia/Tokyo'` or `'UTC'`). `td_time_string(<unix seconds>, 'd!', '<tz>')` returns `yyyy-MM-dd`.

## assign (required): one row per randomized unit per campaign

| Column | Type | Meaning |
|---|---|---|
| `campaign_id` | varchar | campaign, send or journey step being measured |
| `unit_id` | varchar | the unit that was randomized (customer, device, account). Same key as `outcome.unit_id` |
| `customer_id` | varchar | key for profile attributes (equal to `unit_id` for customer-level tests) |
| `assignment_group` | varchar | `'treatment'` or `'control'` (or variant labels such as `'A'`, `'B'`, `'control'`) |
| `start_d` | date | when this unit's measurement window starts: send date, or the unit's step-entry date |
| `window_days` | integer | measurement window agreed before launch |
| `planned_control_share` | double | planned holdout share, for the sample-ratio check |

- Include **every** assigned unit: treatment units whether or not the message was delivered, and all control units. Never build treatment from delivery or open logs.
- One row per unit per campaign. T0 reports duplicates and units that appear in both groups; resolve them before measuring.

### A1. From an assignment or campaign table

```sql
assign as (
  select campaign_id,
         cast(<unit column> as varchar) as unit_id,
         cast(<customer column> as varchar) as customer_id,
         if(<group column> = '<control value>', 'control', 'treatment') as assignment_group,
         date(td_time_string(<assigned unix time>, 'd!', '<tz>')) as start_d,
         14 as window_days,
         0.15 as planned_control_share
  from <db>.<assignment table>
  where campaign_id = '<campaign id>'
)
```

If the table only has a send date, use `date(<send date column>) as start_d`. Remove the `campaign_id` filter to build a scorecard across campaigns; take `window_days` and `planned_control_share` from the campaign table with a join.

### A2. From a CDP journey A/B test step with a Control variant

Journey tables are `cdp_audience_<parent segment id>.journey_<journey id>`. They are a state snapshot with one row per `cdp_customer_id`. An A/B test step writes one entry-time column per variant:

```
intime_stage_<n>_<ab step uuid>_variant_<variant uuid>     -- unix seconds, null if the person never entered that variant
```

Find the column for each variant:

```bash
tdx journey columns "<journey name>" --parent-segment <parent segment id> --json
```

The JSON array follows progress lines on stdout, so parse from the first `[`. Rows with `"category": "variant"` hold the column name in `column`, the A/B step name in `stepName`, and the variant name (for example `Variant A`, `Control`) in `detail`. Confirm with the user that the control variant's path sends nothing. A journey can have several A/B steps (for example one per stage or branch); measure each step separately.

```sql
assign as (
  select '<journey name>: <A/B step name>' as campaign_id,
         j.cdp_customer_id as unit_id,
         j.cdp_customer_id as customer_id,
         v.assignment_group,
         date(td_time_string(v.entered, 'd!', '<tz>')) as start_d,
         14 as window_days,
         0.5 as planned_control_share          -- the Control variant's percentage
  from cdp_audience_<ps id>.journey_<journey id> j
  cross join unnest(array[
    row('treatment', j.<Variant A column>),
    row('control',   j.<Control column>)
  ]) as v(assignment_group, entered)
  where v.entered is not null
)
```

With several variants, label each one (`'A'`, `'B'`, `'control'`) and compare each variant with control.

Journey caveats:
- People who never reached the A/B step are not assigned. That is correct for ITT.
- Entry times differ per person, so each window starts at the person's own entry date.
- The snapshot keeps the latest state. If the journey allows re-entry, earlier entries are in `journey_<journey id>_reentry_history`. Agree with the user whether to measure first entries only.
- A journey goal (`intime_goal`) is the outcome the journey was built for, but it only counts goals inside the journey. Prefer behavior tables (O2) with the same window for both groups.

### A3. Designing the next holdout (hash split)

For a batch send outside journeys, assign with a fixed hash of the unit id and a per-campaign salt, so the split is random, reproducible and auditable:

```sql
if(bitwise_and(from_big_endian_64(xxhash64(to_utf8(concat('<campaign salt>:', unit_id)))), 2147483647) % 100 < 10,
   'control', 'treatment') as assignment_group          -- 10% control
```

Store the group for every eligible unit **before** the send, including control. Size the holdout with `{"type": "sample_size", ...}`. This skill doesn't create tables or segments: hand the expression and the size to whoever builds the audience. In a journey, use an A/B test step with a Control variant instead.

## outcome (required): one row per qualifying event

| Column | Type | Meaning |
|---|---|---|
| `unit_id` | varchar | same key as `assign.unit_id` |
| `event_d` | date | event date in the business time zone |
| `value` | double | `1` for conversion events, or the amount for revenue-type KPIs |

### O1. Any event table

```sql
outcome as (
  select cast(<unit column> as varchar) as unit_id,
         date(td_time_string(time, 'd!', '<tz>')) as event_d,
         cast(<amount column, or 1> as double) as value
  from <db>.<event table>
  where td_time_range(time, '<first start_d minus 90 days>', '<last start_d plus window_days plus 1 day>', '<tz>')
    and <KPI filter, for example order_status = 'completed'>
)
```

The 90 days before the first start are the pre-period used by T3 (CUPED) and T4 (balance). Keep the `td_time_range` filter so the query only scans those partitions.

**Check that `time` is the event time.** In some tables, `time` is when the row was loaded, so every row has the same few dates. Compare `min(time)` and `max(time)` with the event's own timestamp column. If they differ, build `event_d` from the event timestamp, filter the window on it, and keep `td_time_range(time, ...)` only if the load dates fall inside the range (otherwise drop it).

### O2. Parent segment behaviors

`tdx ps desc "<parent segment>" -o schema.json` lists the output database `cdp_audience_<ps id>` with its `customers` table and one `behavior_<name>` table per behavior, keyed by `cdp_customer_id`. Use O1 with `cdp_customer_id` as the unit. This lines up with journey assignments (A2). Profile attributes for subgroups and balance come from `cdp_audience_<ps id>.customers`.

### Several KPIs in one scorecard

Add a `kpi` column to `outcome` (a `union all` of one select per KPI) and to `assign` (each campaign's primary KPI), then add `and o.kpi = a.kpi` to the joins in T1 and T3.

## msg (optional): delivery and engagement per treatment unit

| Column | Type | Meaning |
|---|---|---|
| `campaign_id` | varchar | as in `assign` |
| `unit_id` | varchar | as in `assign` |
| `delivered` | integer | 1 if any message was delivered |
| `engaged` | integer | 1 if the unit opened or clicked |

Used only by T2 and for `delivered_share`. Aggregate to one row per unit:

```sql
msg as (
  select campaign_id,
         cast(<unit column> as varchar) as unit_id,
         max(if(<delivered condition>, 1, 0)) as delivered,
         max(if(<opened condition> or <clicked condition>, 1, 0)) as engaged
  from <db>.<message events table>
  where td_time_range(time, '<first start_d>', '<last start_d plus window_days plus 1 day>', '<tz>')
  group by 1, 2
)
```

SMS has no opens: use clicks only, or skip T2.
