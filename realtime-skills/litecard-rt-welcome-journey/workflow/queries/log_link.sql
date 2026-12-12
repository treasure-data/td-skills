insert into ${td.database}.litecard_link_log (external_id, member_key, session_id, time)
select '${td.each.external_id}', '${td.each.member_key}', '${session_id}', cast(to_unixtime(now()) as bigint)
