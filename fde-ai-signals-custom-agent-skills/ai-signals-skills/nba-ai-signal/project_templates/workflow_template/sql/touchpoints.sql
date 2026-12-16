-- Sequential touchpoints, written to ${touchpoints_table} by data_prep.dig (both modes).
-- FIXED LOGIC — reads ${touchpoints_table}_raw (sql/touchpoints_union.sql). Edit only the
-- channel rules below, to map customer-specific UTM values (sql/README.md):
--   1. channel per event: channel_hint → UTM medium / source → external referrer host
--   2. events without a signal inherit the latest signal of their source session (internal
--      pageviews keep the landing page's channel); a session without any signal → 'direct'
--   3. all sources ordered by time per customer; consecutive events in the same channel within
--      session_gap_minutes collapse into one touch; a channel change or a longer gap starts a new one
--   4. conversions are kept as their own rows (is_conversion = 1) and never merged into touches
-- Output: one row per touch or conversion — ${user_column}, touch_ts, touch_end_ts, channel,
-- campaign, action_label, src_name, event_type, events_in_touch, is_conversion, conversion_value

with raw as (
  select r.*,
         regexp_replace(lower(try(url_extract_host(r.url))), '^www\.', '')      as url_host,
         regexp_replace(lower(try(url_extract_host(r.referrer))), '^www\.', '') as ref_host
  from ${touchpoints_table}_raw r
  where r.${user_column} is not null and r.event_ts is not null
),

src_sessions as (
  -- Sessions per customer and source: a gap above session_gap_minutes starts a new one
  select raw.*,
         if(coalesce(event_ts - lag(event_ts) over (partition by ${user_column}, src_name order by event_ts),
                     ${session_gap_minutes} * 60 + 1) > ${session_gap_minutes} * 60, 1, 0) as session_start
  from raw
  where is_conversion = 0
),

signals as (
  select s.*,
         sum(session_start) over (partition by ${user_column}, src_name order by event_ts
                                  rows between unbounded preceding and current row) as src_session,
         coalesce(
           nullif(lower(trim(channel_hint)), ''),
           -- UTM / traffic-source rules — extend with the customer's own medium and source values
           case
             when coalesce(utm_medium, utm_source) is null then null
             when regexp_like(coalesce(utm_medium, ''), 'e-?mail|newsletter|crm')
               or regexp_like(coalesce(utm_source, ''), 'sfmc|braze|klaviyo|mailchimp|sendgrid|newsletter') then 'email'
             when regexp_like(coalesce(utm_medium, ''), '^sms$|text') then 'sms'
             when regexp_like(coalesce(utm_medium, ''), 'push|notification') then 'push'
             when regexp_like(coalesce(utm_medium, ''), 'affiliate|partner') then 'affiliate'
             when regexp_like(coalesce(utm_medium, '') || ' ' || coalesce(utm_source, ''), 'facebook|instagram|meta|tiktok|linkedin|twitter|pinterest|snapchat|youtube|social|reddit')
               then if(regexp_like(coalesce(utm_medium, ''), 'cpc|ppc|cpm|paid'), 'paid_social', 'social')
             when regexp_like(coalesce(utm_medium, ''), 'cpc|ppc|paid_?search|sem|paidsearch') then 'paid_search'
             when regexp_like(coalesce(utm_medium, ''), 'display|banner|cpm|programmatic|dsp|rtb|video') then 'display'
             when regexp_like(coalesce(utm_medium, ''), 'referral') then 'referral'
             when regexp_like(coalesce(utm_medium, ''), 'organic') then 'organic_search'
             when utm_medium is not null then regexp_replace(utm_medium, '[^a-z0-9]+', '_')
             else regexp_replace(utm_source, '[^a-z0-9]+', '_')
           end,
           -- An external referrer (a new entry to the site); a self-referral (internal navigation) is no signal
           if(ref_host is not null and ref_host <> coalesce(url_host, ''),
              case
                -- webmail before search: mail.google.com is an email click, not a search
                when regexp_like(ref_host, '(^|\.)(mail\.|outlook\.|gmail)') then 'email'
                when regexp_like(ref_host, '(^|\.)(google|bing|yahoo|duckduckgo|baidu|yandex|ecosia|naver)\.') then 'organic_search'
                when regexp_like(ref_host, '(^|\.)(facebook|instagram|t\.co|twitter|x\.com|linkedin|pinterest|tiktok|youtube|reddit|snapchat)') then 'social'
                else 'referral'
              end)
         ) as channel_signal
  from src_sessions s
),

events as (
  -- Every event takes the latest channel signal of its source session (the landing page's UTM
  -- or referrer for web); a session without any signal is 'direct'
  select ${user_column}, event_ts, src_name, event_type, campaign, action_label,
         coalesce(last_value(channel_signal) ignore nulls over (
                    partition by ${user_column}, src_name, src_session order by event_ts
                    rows between unbounded preceding and current row), 'direct') as channel
  from signals
),

sequenced as (
  -- All sources in time order: a new touch starts on a channel change or a gap above session_gap_minutes
  select e.*,
         if(lag(channel) over (partition by ${user_column} order by event_ts, src_name) is null
            or lag(channel) over (partition by ${user_column} order by event_ts, src_name) <> channel
            or event_ts - lag(event_ts) over (partition by ${user_column} order by event_ts, src_name) > ${session_gap_minutes} * 60,
            1, 0) as new_touch
  from events e
),

numbered as (
  select sequenced.*,
         sum(new_touch) over (partition by ${user_column} order by event_ts, src_name
                              rows between unbounded preceding and current row) as touch_seq
  from sequenced
)

select ${user_column},
       min(event_ts)                                                                as touch_ts,
       max(event_ts)                                                                as touch_end_ts,
       arbitrary(channel)                                                           as channel,
       element_at(array_agg(campaign order by event_ts) filter (where campaign is not null), 1)         as campaign,
       element_at(array_agg(action_label order by event_ts) filter (where action_label is not null), 1) as action_label,
       element_at(array_agg(src_name order by event_ts), 1)                         as src_name,
       element_at(array_agg(event_type order by event_ts), 1)                       as event_type,
       count(*)                                                                     as events_in_touch,
       0                                                                            as is_conversion,
       cast(null as double)                                                         as conversion_value
from numbered
group by ${user_column}, touch_seq

union all

select ${user_column}, event_ts, event_ts, cast(null as varchar), campaign, action_label, src_name, event_type,
       1, 1, conversion_value
from raw
where is_conversion = 1
