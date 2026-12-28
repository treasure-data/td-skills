# SQL templates: message impact (Trino)

Each template starts from the CTEs built in `data-mapping.md`: replace `{{assign}}`, `{{outcome}}` and `{{msg}}` with the full `assign as (...)`, `outcome as (...)` and `msg as (...)` definitions. Run one statement per file, read-only:

```bash
tdx query -f t1.sql --json
```

The JSON array follows progress lines on stdout, so parse from the first `[`. Each template returns counts or means per group. Feed them to `scripts/uplift_stats.py`, and don't do the statistics by hand.

Windows are **half-open**: an event counts if `start_d <= event_d < start_d + window_days`. The pre-period is the 90 days before `start_d`; change `-90` everywhere if you agree a different one.

## T0. Design check: group sizes, duplicates, window status

```sql
with
{{assign}},
{{outcome}},
per_unit as (
  select campaign_id, unit_id, count(*) as row_count, count(distinct assignment_group) as group_count
  from assign
  group by 1, 2
),
dup as (
  select campaign_id, count_if(row_count > 1) as duplicate_units, count_if(group_count > 1) as units_in_both_groups
  from per_unit
  group by 1
),
asof as (
  select max(event_d) as data_asof from outcome
)
select a.campaign_id,
       count(*) as assign_rows,
       count_if(a.assignment_group = 'treatment') as n_treatment,
       count_if(a.assignment_group = 'control') as n_control,
       max(a.planned_control_share) as planned_control_share,
       round(count_if(a.assignment_group = 'control') * 1e0 / count(*), 4) as observed_control_share,
       max(d.duplicate_units) as duplicate_units,
       max(d.units_in_both_groups) as units_in_both_groups,
       min(a.start_d) as first_start,
       max(a.start_d) as last_start,
       max(date_add('day', a.window_days - 1, a.start_d)) as last_window_day,
       max(s.data_asof) as data_asof,
       if(max(date_add('day', a.window_days - 1, a.start_d)) <= max(s.data_asof), 1, 0) as window_complete
from assign a
join dup d on d.campaign_id = a.campaign_id
cross join asof s
group by 1
order by 1
```

- `duplicate_units` and `units_in_both_groups` must be 0 before you measure anything.
- Run `{"type": "srm", "n_t": <n_treatment>, "n_c": <n_control>, "expected_control_share": <planned_control_share>}`.
- `data_asof` is the latest outcome event. For live data that still arrives, use the date the data is complete up to (often yesterday). If `window_complete` is 0, pass `"window_complete": false`.

## T1. Binary KPI per group (ITT, and the scorecard)

```sql
with
{{assign}},
{{outcome}},
y as (
  select a.campaign_id, a.unit_id, a.customer_id, a.assignment_group,
         max(if(o.unit_id is null, 0, 1)) as converted
  from assign a
  left join outcome o
    on o.unit_id = a.unit_id
   and o.event_d >= a.start_d
   and o.event_d < date_add('day', a.window_days, a.start_d)
  group by 1, 2, 3, 4
)
select campaign_id, assignment_group, count(*) as n, sum(converted) as x, round(avg(converted), 4) as rate
from y
group by 1, 2
order by 1, 2
```

- Feed each campaign's two rows to `{"type": "binary", "n_t", "x_t", "n_c", "x_c", "min_meaningful_pp"}`. With several campaigns in `assign`, this is the scorecard: pass a JSON list with a `label` per campaign.
- **Subgroups:** add `left join <attributes table> p on p.<key> = y.customer_id` to the final select and add `p.<attribute>` to the select and `group by`. Use only attributes fixed before the send. Never split by opened or clicked.
- Events on the start date count. If the send went out late in the day and same-day events before the send matter, build `event_d` and `start_d` from timestamps instead.

## T2. The engagement trap (explanation only) and delivered share

```sql
with
{{assign}},
{{outcome}},
{{msg}},
y as (
  select a.campaign_id, a.unit_id, a.assignment_group,
         max(if(o.unit_id is null, 0, 1)) as converted
  from assign a
  left join outcome o
    on o.unit_id = a.unit_id
   and o.event_d >= a.start_d
   and o.event_d < date_add('day', a.window_days, a.start_d)
  group by 1, 2, 3
)
select y.campaign_id,
       case when y.assignment_group = 'control' then '1 control (holdout)'
            when m.engaged = 1 then '3 treatment: opened or clicked'
            when m.delivered = 1 then '2b treatment: delivered, not engaged'
            else '2a treatment: not delivered' end as bucket,
       count(*) as n, sum(y.converted) as x, round(avg(y.converted), 4) as rate
from y
left join msg m on m.campaign_id = y.campaign_id and m.unit_id = y.unit_id
group by 1, 2
order by 1, 2
```

- `delivered_share` = (2b + 3) / all treatment units. Pass it to the binary or continuous test for the treatment-on-treated estimate.
- Show bucket 3 vs the rest only to explain why it overstates the effect: engaged people would have converted more anyway. The honest number is T1.

## T3. Continuous KPI per group, with pre-period adjustment (CUPED)

```sql
with
{{assign}},
{{outcome}},
m as (
  select a.campaign_id, a.unit_id, a.assignment_group,
         coalesce(sum(if(o.event_d >= a.start_d and o.event_d < date_add('day', a.window_days, a.start_d), o.value)), 0) as y,
         coalesce(sum(if(o.event_d >= date_add('day', -90, a.start_d) and o.event_d < a.start_d, o.value)), 0) as x
  from assign a
  left join outcome o on o.unit_id = a.unit_id
  group by 1, 2, 3
),
theta as (
  select campaign_id, covar_samp(y, x) / nullif(var_samp(x), 0) as th, avg(x) as mx
  from m
  group by 1
)
select m.campaign_id, m.assignment_group, count(*) as n,
       avg(m.y) as mean_raw, stddev_samp(m.y) as sd_raw,
       avg(m.y - coalesce(t.th, 0) * (m.x - t.mx)) as mean_cuped,
       stddev_samp(m.y - coalesce(t.th, 0) * (m.x - t.mx)) as sd_cuped
from m
join theta t on t.campaign_id = m.campaign_id
group by 1, 2
order by 1, 2
```

- Every assigned unit counts, with 0 when it did nothing. Don't filter to active units.
- Feed `mean_cuped` and `sd_cuped` to `{"type": "continuous", ...}` as the headline, and show the raw result next to it. CUPED removes noise explained by the pre-period, so its CI is narrower; the estimate itself should be close to the raw one. If the pre-period falls before the data starts, `theta` is 0 and both match.
- **Revenue:** use the order amount as `value`. `total_incremental_in_treatment` from the script is the incremental revenue across the treatment group.

## T4. Balance check: pre-period behavior by group

```sql
with
{{assign}},
{{outcome}},
pre as (
  select a.campaign_id, a.unit_id, a.customer_id, a.assignment_group,
         count(o.unit_id) as pre_events,
         coalesce(sum(o.value), 0) as pre_value
  from assign a
  left join outcome o
    on o.unit_id = a.unit_id
   and o.event_d >= date_add('day', -90, a.start_d)
   and o.event_d < a.start_d
  group by 1, 2, 3, 4
)
select campaign_id, assignment_group, count(*) as n,
       count_if(pre_events > 0) as active_pre90,
       round(avg(if(pre_events > 0, 1e0, 0e0)), 4) as share_active_pre90,
       avg(pre_events) as avg_events_pre90,
       avg(pre_value) as avg_value_pre90
from pre
group by 1, 2
order by 1, 2
```

- Run the binary test on `active_pre90` per group: after randomization, a "significant" pre-period difference is a warning sign, not a finding.
- For profile mix, join the attributes table on `customer_id` and add `avg(if(p.<attribute> = '<value>', 1e0, 0e0))` columns.

## T5. Attribution vs incrementality

```sql
select count(distinct <order id column>) as credited_conversions,
       sum(<amount column>) as credited_revenue
from <db>.<orders table>
where td_time_range(time, '<first start_d>', '<last start_d plus window_days plus 1 day>', '<tz>')
  and <attribution column> = '<campaign id>'
```

Compare with `incremental_conversions_in_treatment` from the binary test (T1). Credit is not incrementality, and it can be wrong in either direction:
- It **overstates** impact when it credits buyers who would have bought anyway.
- It **understates** impact when people act without clicking, for example they read the message and later buy in a store or on a marketplace.

## T6. Sizing the next holdout

No SQL needed beyond a baseline. Take the control rate (T1) or the control mean and sd (T3), then:

```bash
python3 -I <skill dir>/scripts/uplift_stats.py --json '{"type": "sample_size", "baseline_rate": 0.07, "min_meaningful_pp": 2, "control_share": 0.10}'
```

If the eligible audience is smaller than `n_total`, raise the control share, extend the window, run the test over several sends, or agree a larger minimum meaningful effect.
