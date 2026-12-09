-- Model input table, written to ${train_input_table} (mode = train) or ${pred_input_table}
-- (mode = pred) by data_prep.dig, from the sequential touchpoints in ${touchpoints_table}.
-- The action follows nba_type (config.yml):
--   channel   the touch's channel (email, paid_search, social, app, direct, ...)
--   time      the local time slot of the touch (time_grain: daypart | hour | dow_daypart)
--   campaign  the touch's campaign
--   custom    the touch's action_label (offer, treatment, content ...)
-- EXAMPLE STRUCTURE for the context features — keep the anchors, reward and output contract;
-- set the per-channel feature columns to the top channels from discovery (sql/README.md):
--   session_id, ${user_column}, ${action_column}, ${reward_column}, ${timestamp_column}, features
-- Variables: mode, run_date, train_start, train_end, scan_start, scan_end, nba_type, time_grain,
-- local_timezone, action_sources, reward_window_days, reward_attribution, reward_type,
-- min_action_share, feature_lookback_days (config.yml, data_prep.dig)

with bounds as (
  select to_unixtime(cast(date '${run_date}' as timestamp))    as run_ts,
         to_unixtime(cast(date '${train_start}' as timestamp)) as train_start_ts,
         to_unixtime(cast(date '${train_end}' as timestamp))   as train_end_ts
),

touches as (
  -- Non-conversion touches with their local time slot
  select t.*,
         hour(from_unixtime(t.touch_ts, '${local_timezone}'))        as local_hour,
         day_of_week(from_unixtime(t.touch_ts, '${local_timezone}')) as local_dow,
         case when hour(from_unixtime(t.touch_ts, '${local_timezone}')) between 6 and 11  then 'morning'
              when hour(from_unixtime(t.touch_ts, '${local_timezone}')) between 12 and 17 then 'afternoon'
              when hour(from_unixtime(t.touch_ts, '${local_timezone}')) between 18 and 23 then 'evening'
              else 'overnight' end                                    as daypart
  from ${touchpoints_table} t
  where t.is_conversion = 0
),

conversions as (
  select ${user_column}, touch_ts, conversion_value from ${touchpoints_table} where is_conversion = 1
),

decisions as (
  -- Decision touches: every touch, or only those from action_sources; the next decision of the
  -- same customer bounds the reward window when reward_attribution = next_touch
  select d.*,
         case '${nba_type}'
           when 'channel'  then d.channel
           when 'campaign' then d.campaign
           when 'time'     then case '${time_grain}'
                                  when 'hour'        then lpad(cast(d.local_hour as varchar), 2, '0') || 'h'
                                  when 'dow_daypart' then element_at(array['mon','tue','wed','thu','fri','sat','sun'], d.local_dow) || '_' || d.daypart
                                  else d.daypart end
           else d.action_label
         end                                                            as raw_action,
         lead(d.touch_ts) over (partition by d.${user_column} order by d.touch_ts) as next_decision_ts
  from touches d
  where '${action_sources}' = '' or contains(split('${action_sources}', '|'), d.src_name)
),

train_decisions as (
  select d.* from decisions d cross join bounds b
  where '${mode}' = 'train' and d.raw_action is not null
    and d.touch_ts >= b.train_start_ts and d.touch_ts < b.train_end_ts
),

action_shares as (
  -- Actions below min_action_share of the training rows are grouped as 'other' (not for time)
  select raw_action, count(*) * 1.0 / sum(count(*)) over () as share
  from train_decisions group by raw_action
),

anchors as (
  -- train: one row per decision touch whose reward window ends by the run date
  select d.${user_column},
         if('${nba_type}' <> 'time' and s.share < ${min_action_share}, 'other', d.raw_action) as ${action_column},
         d.touch_ts as anchor_ts,
         least(d.touch_ts + ${reward_window_days} * 86400,
               if('${reward_attribution}' = 'next_touch', coalesce(d.next_decision_ts, 9999999999), 9999999999)) as reward_end_ts
  from train_decisions d
  join action_shares s on s.raw_action = d.raw_action
  union all
  -- pred: every customer with a touch in the context window, once, at the run date
  select distinct t.${user_column}, cast(null as varchar), b.run_ts, b.run_ts
  from touches t cross join bounds b
  where '${mode}' = 'pred'
    and t.touch_ts >= b.run_ts - ${feature_lookback_days} * 86400 and t.touch_ts < b.run_ts
),

anchors_n as (
  -- anchor_id tells repeated decisions of the same customer apart in the joins below
  select *, row_number() over (partition by ${user_column} order by anchor_ts, ${action_column}) as anchor_id
  from anchors
),

touch_features as (
  -- Touch history in [anchor_ts - feature_lookback_days, anchor_ts)
  select an.${user_column}, an.anchor_id,
         count(*)                                                     as touches_cnt,
         count_if(t.touch_ts >= an.anchor_ts - 30 * 86400)            as touches_30d,
         count(distinct td_time_format(t.touch_ts, 'yyyy-MM-dd'))     as active_days,
         count(distinct t.channel)                                    as distinct_channels,
         (an.anchor_ts - max(t.touch_ts)) / 86400                     as days_since_last_touch,
         -- per-channel counts: one column per top channel from discovery (names must be literal)
         count_if(t.channel = 'email')                                as touches_email,
         count_if(t.channel = 'paid_search')                          as touches_paid_search,
         count_if(t.channel = 'social')                               as touches_social,
         count_if(t.channel = 'direct')                               as touches_direct,
         count_if(t.channel = 'app')                                  as touches_app,
         -- time-of-day profile (shares of touches per daypart)
         avg(if(t.daypart = 'morning', 1.0, 0.0))                     as share_morning,
         avg(if(t.daypart = 'afternoon', 1.0, 0.0))                   as share_afternoon,
         avg(if(t.daypart = 'evening', 1.0, 0.0))                     as share_evening,
         avg(if(t.local_dow in (6, 7), 1.0, 0.0))                     as share_weekend
  from anchors_n an
  join touches t
    on t.${user_column} = an.${user_column}
   and t.touch_ts >= an.anchor_ts - ${feature_lookback_days} * 86400
   and t.touch_ts <  an.anchor_ts
  group by an.${user_column}, an.anchor_id, an.anchor_ts
),

conversion_features as (
  -- Conversion history in the same window
  select an.${user_column}, an.anchor_id,
         count(*)                                       as conversions_cnt,
         sum(coalesce(c.conversion_value, 0))           as conversion_value_sum,
         (an.anchor_ts - max(c.touch_ts)) / 86400       as days_since_last_conversion
  from anchors_n an
  join conversions c
    on c.${user_column} = an.${user_column}
   and c.touch_ts >= an.anchor_ts - ${feature_lookback_days} * 86400
   and c.touch_ts <  an.anchor_ts
  group by an.${user_column}, an.anchor_id, an.anchor_ts
),

prior_decisions as (
  -- Contact pressure: decision touches the customer had in the 30 days before
  select an.${user_column}, an.anchor_id, count(*) as decisions_30d
  from anchors_n an
  join decisions d
    on d.${user_column} = an.${user_column}
   and d.touch_ts >= an.anchor_ts - 30 * 86400
   and d.touch_ts <  an.anchor_ts
  group by an.${user_column}, an.anchor_id
),

reward as (
  -- Outcome in [anchor_ts, reward_end_ts): 1 if the customer converted (reward_type = binary)
  -- or the converted value (reward_type = value) — training only
  select an.${user_column}, an.anchor_id,
         if('${reward_type}' = 'value', sum(coalesce(c.conversion_value, 0)), 1.0) as ${reward_column}
  from anchors_n an
  join conversions c
    on c.${user_column} = an.${user_column}
   and c.touch_ts >= an.anchor_ts
   and c.touch_ts <  an.reward_end_ts
  where '${mode}' = 'train'
  group by an.${user_column}, an.anchor_id
)

select '${session_id}'                                             as session_id,
       an.${user_column},
       an.${action_column},
       if('${mode}' = 'train', coalesce(r.${reward_column}, 0.0))  as ${reward_column},
       cast(an.anchor_ts as bigint)                                as ${timestamp_column},
       coalesce(f.touches_cnt, 0)                                  as touches_cnt,
       coalesce(f.touches_30d, 0)                                  as touches_30d,
       coalesce(f.active_days, 0)                                  as active_days,
       coalesce(f.distinct_channels, 0)                            as distinct_channels,
       f.days_since_last_touch,
       coalesce(f.touches_email, 0)                                as touches_email,
       coalesce(f.touches_paid_search, 0)                          as touches_paid_search,
       coalesce(f.touches_social, 0)                               as touches_social,
       coalesce(f.touches_direct, 0)                               as touches_direct,
       coalesce(f.touches_app, 0)                                  as touches_app,
       f.share_morning, f.share_afternoon, f.share_evening, f.share_weekend,
       coalesce(cf.conversions_cnt, 0)                             as conversions_cnt,
       coalesce(cf.conversion_value_sum, 0)                        as conversion_value_sum,
       cf.days_since_last_conversion,
       coalesce(pd.decisions_30d, 0)                               as decisions_30d
from anchors_n an
left join touch_features f       on f.${user_column} = an.${user_column}  and f.anchor_id = an.anchor_id
left join conversion_features cf on cf.${user_column} = an.${user_column} and cf.anchor_id = an.anchor_id
left join prior_decisions pd     on pd.${user_column} = an.${user_column} and pd.anchor_id = an.anchor_id
left join reward r               on r.${user_column} = an.${user_column}  and r.anchor_id = an.anchor_id
