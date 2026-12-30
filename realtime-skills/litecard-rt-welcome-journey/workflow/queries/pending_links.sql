-- Members with a Litecard pass (any CARD_CREATE / CARD_DOWNLOAD with their externalId, or listed in the backfill table)
-- that haven't been linked in RT yet. Original Litecard rows only (forwarded_by null). At most 500 per run.
-- No time filter on purpose: a pass created months ago still needs its one-time link. The tables stay small.
with ext as (
  select distinct external_id
  from ${td.database}.${lc.event_table}
  where event in ('CARD_CREATE', 'CARD_DOWNLOAD') and forwarded_by is null
    and external_id is not null and external_id <> ''
  union
  select external_id from ${td.database}.litecard_pass_backfill where external_id is not null and external_id <> ''
)
select e.external_id, cast(m.${lc.master_key} as varchar) as member_key
from ext e
join ${lc.master_table} m on cast(m.${lc.member_id_col} as varchar) = e.external_id
where m.${lc.master_key} is not null
  and not exists (select 1 from ${td.database}.litecard_link_log l where l.external_id = e.external_id)
limit 500
