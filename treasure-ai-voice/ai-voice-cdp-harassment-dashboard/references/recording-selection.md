# Select recordings before reading content

This is a user-selection step, not a new permission system. The caller still needs access to the chosen CDP database and organization. The skill cannot enforce database permissions.

## 1. Fix the requested population

Resolve `{database}`, `{organization_id}`, `{period_start_epoch}`, and `{period_end_epoch}` once. The period is half-open, in epoch seconds. Default to the last 30 days in the requested timezone, then keep the same bounds for every query. Validate database identifiers and escape SQL string literals by doubling single quotes.

Use a dedicated dataset or verified metadata to identify a requested store, call-center inquiry, account, or deal. If the mapping is unavailable, ask for recording IDs or a different dataset; do not broaden to the organization. Do not invent a store column, use the unpopulated `team_id`, or infer scope from transcript text or current device assignment.

## 2. Preview metadata only

Replace `{metadata_filter}` with the requested predicate over the deduplicated metadata below (for example `user_email = 'person@example.com'` or an exact ID list). Use `1 = 1` only when the requested population is all recordings in this organization and period, or the supplied dataset already represents the requested population. Never interpolate an unvalidated user-supplied SQL predicate.

<!-- sql:preview -->
```sql
with metadata_ranked as (
  select organization_id, id, time, duration_seconds, status, updated_at,
         user_name, user_email,
         row_number() over (
           partition by organization_id, unique_id order by updated_at desc
         ) as rn
  from {database}.recordings
  where organization_id = '{organization_id}'
    and td_time_range(time, {period_start_epoch}, {period_end_epoch})
)
select organization_id, id, time, duration_seconds, status, updated_at,
       user_name, user_email
from metadata_ranked
where rn = 1 and ({metadata_filter})
order by time, id
```

Do not read inferred titles, summaries, action items, transcript text, or segments in this step. Retrieve the complete metadata preview with an explicit sufficient `tdx query --limit`, or narrow it; do not describe a truncated first page as the complete population.

Show the dates, recorders, durations, statuses, and counts. Ask once: for example, 「指定期間の26件のうち、分析できる録音は24件です。この24件すべてを対象に進めてよいですか？」. Wait for the user's answer. They can confirm the whole list in one answer or select a subset; they do not need to approve each recording separately.

## 3. Freeze the confirmed keys

Build `{confirmed_recording_values}` only from the confirmed preview rows, with columns `(organization_id, recording_id, recorded_time, duration_seconds, metadata_updated_at, status)`. For example:

```text
('org-a', 'recording-a', 1793491200, 900, 1793492200, 'COMPLETED')
```

Do not widen this set later. An empty selection means stop, not omit the filter. Unknown or invalid duration on a completed recording prevents a bounded segment read; narrow or refresh the selection first. A different period or population requires a new preview and confirmation.

Prepend this shared SQL to Query 0 and Query A in SKILL.md. It rechecks recording-time metadata against the preview before content reads.

<!-- sql:selection -->
```sql
with confirmed(organization_id, recording_id, recorded_time, duration_seconds,
               metadata_updated_at, status) as (
  values {confirmed_recording_values}
),
metadata_ranked as (
  select r.organization_id, r.id, r.time, r.duration_seconds, r.status,
         r.updated_at, r.user_name,
         row_number() over (
           partition by r.organization_id, r.unique_id order by r.updated_at desc
         ) as rn
  from {database}.recordings r
  join confirmed c
    on c.organization_id = r.organization_id and c.recording_id = r.id
  where r.organization_id = '{organization_id}'
    and td_time_range(r.time, {period_start_epoch}, {period_end_epoch})
),
selected as (
  select r.organization_id, r.id, r.time, r.duration_seconds, r.status,
         r.updated_at, r.user_name
  from metadata_ranked r
  join confirmed c
    on c.organization_id = r.organization_id and c.recording_id = r.id
   and c.recorded_time = r.time and c.metadata_updated_at = r.updated_at
   and c.status = r.status
   and (c.duration_seconds = r.duration_seconds
        or (c.duration_seconds is null and r.duration_seconds is null))
  where r.rn = 1
)
```

Run Query 0 first and compare the summed count with the number of unique confirmed keys. If any key is missing or its metadata changed, stop before Query A and refresh the preview. Keep the same organization/recording joins at every content source. A SQL limit, user confirmation, or prompt is not an access-control guarantee.
