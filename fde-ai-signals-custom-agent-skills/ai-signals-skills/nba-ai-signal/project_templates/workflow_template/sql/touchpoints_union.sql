-- Touchpoint union, written to ${touchpoints_table}_raw by data_prep.dig (both modes).
-- EXAMPLE STRUCTURE — one UNION ALL block per source table found in Phase 1; replace every
-- <...> placeholder and delete the blocks that don't apply (sql/README.md). Every block
-- returns exactly these columns, in this order:
--   ${user_column}     customer ID (same ID in every block — join through a lookup table if not)
--   event_ts           UNIX seconds BIGINT of the event
--   src_name           short source label ('web', 'email', 'app', 'orders', ...) — used by action_sources
--   event_type         what happened ('pageview', 'email_open', 'app_session', 'order', ...)
--   url, referrer      page URL and referrer (web only, else NULL)
--   utm_medium, utm_source, utm_campaign   extracted UTM / traffic-source values (else NULL)
--   channel_hint       the channel when the source itself is one ('email', 'app', 'sms', ...); NULL for web
--   campaign           campaign / content name of the touch (utm_campaign, email campaign, ...) or NULL
--   action_label       label for nba_type = custom (offer, treatment, content ...) or NULL
--   is_conversion      1 for conversion events (orders, sign-ups) — they become the reward, never an action
--   conversion_value   value of a conversion (order total) or NULL
-- Variables: scan_start, scan_end (data_prep.dig)

-- Web: channel comes from UTM parameters on the landing URL (fallback: the referrer URL),
-- or an explicit traffic-source column; sessions without either are classified from the
-- referrer host in touchpoints.sql
select w.<id_col>                                                   as ${user_column},
       cast(w.<event_time_col> as bigint)                           as event_ts,
       'web'                                                        as src_name,
       'pageview'                                                   as event_type,
       w.<url_col>                                                  as url,
       w.<referrer_col>                                             as referrer,
       lower(trim(coalesce(try(url_extract_parameter(w.<url_col>, 'utm_medium')),
                           try(url_extract_parameter(w.<referrer_col>, 'utm_medium')))))   as utm_medium,
       lower(trim(coalesce(try(url_extract_parameter(w.<url_col>, 'utm_source')),
                           try(url_extract_parameter(w.<referrer_col>, 'utm_source')))))   as utm_source,
       lower(trim(coalesce(try(url_extract_parameter(w.<url_col>, 'utm_campaign')),
                           try(url_extract_parameter(w.<referrer_col>, 'utm_campaign'))))) as utm_campaign,
       cast(null as varchar)                                        as channel_hint,
       lower(trim(try(url_extract_parameter(w.<url_col>, 'utm_campaign'))))              as campaign,
       cast(null as varchar)                                        as action_label,
       0                                                            as is_conversion,
       cast(null as double)                                         as conversion_value
from <source_database>.<pageview_table> w
where td_time_range(w.<event_time_col>, '${scan_start}', '${scan_end}')
  and w.<id_col> is not null

union all
-- Email: customer engagement (opens, clicks) — or sends, when the decision is what to send
select e.<id_col>, cast(e.<event_time_col> as bigint), 'email', lower(e.<event_type_col>),
       cast(null as varchar), cast(null as varchar),
       'email', lower(e.<esp_col>), lower(e.<campaign_col>),
       'email', lower(e.<campaign_col>), cast(null as varchar),
       0, cast(null as double)
from <source_database>.<email_events_table> e
where td_time_range(e.<event_time_col>, '${scan_start}', '${scan_end}')
  and e.<id_col> is not null
  and lower(e.<event_type_col>) in ('<open>', '<click>')

union all
-- Email sends: the business decisions for nba_type time / campaign (action_sources: 'email_send');
-- delete this block for channel decisions. A send and the opens / clicks after it share the
-- email channel, so they collapse into one touch whose src_name is email_send
select s.<id_col>, cast(s.<send_time_col> as bigint), 'email_send', 'email_send',
       cast(null as varchar), cast(null as varchar),
       'email', lower(s.<esp_col>), lower(s.<campaign_col>),
       'email', lower(s.<campaign_col>), cast(null as varchar),
       0, cast(null as double)
from <source_database>.<email_sends_table> s
where td_time_range(s.<send_time_col>, '${scan_start}', '${scan_end}')
  and s.<id_col> is not null

union all
-- App: sessions or in-app events; push opens could be a separate block with channel_hint 'push'
select a.<id_col>, cast(a.<event_time_col> as bigint), 'app', lower(a.<event_name_col>),
       cast(null as varchar), cast(null as varchar),
       cast(null as varchar), cast(null as varchar), cast(null as varchar),
       'app', cast(null as varchar), cast(null as varchar),
       0, cast(null as double)
from <source_database>.<app_events_table> a
where td_time_range(a.<event_time_col>, '${scan_start}', '${scan_end}')
  and a.<id_col> is not null

union all
-- Conversions: one row per order / sign-up; is_conversion = 1, the value feeds reward_type = value
select o.<id_col>, cast(o.<order_time_col> as bigint), 'orders', 'order',
       cast(null as varchar), cast(null as varchar),
       cast(null as varchar), cast(null as varchar), cast(null as varchar),
       cast(null as varchar), cast(null as varchar), cast(null as varchar),
       1, cast(o.<order_amount_col> as double)
from <source_database>.<orders_table> o
where td_time_range(o.<order_time_col>, '${scan_start}', '${scan_end}')
  and o.<id_col> is not null
  and o.<status_col> not in ('<cancelled>', '<refunded>')
