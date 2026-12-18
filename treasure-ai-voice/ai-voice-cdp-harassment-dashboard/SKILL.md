---
name: ai-voice-cdp-harassment-dashboard
description: "Review suspected customer harassment (カスハラ) in AI Voice recordings exported to Treasure Data CDP across stores, service desks, call centers, and B2B sales. Use for a reported interaction or screening a requested collection, such as customer harassment last month, カスハラの疑いがある録音を探して, コールセンターの問い合わせを確認して, or 法人商談で威圧的な発言がなかったか確認して. Preview recording metadata and confirm all or part of the list before reading content. The agent judges bounded candidate excerpts and creates an HTML report with recorder names, minimized evidence, severity, counts, and a daily trend. Results are suspicions, not legal findings or employee-performance scores. Requires CDP read access; does not change permissions or write to CDP."
owner: kentaro.omi@treasure.ai (JP CSE team)
tier: 1
classification: product
---

# AI Voice CDP Harassment Dashboard

Review suspected customer harassment (カスハラ) in customer-facing work across stores, service desks, call centers, and B2B sales, using AI Voice data exported to Treasure Data CDP. Readers are people responsible for reviewing the selected interactions, not necessarily store managers or technical users. Run the queries yourself, and show numbers and plain conclusions, not SQL. For what each table means, see ai-voice-cdp-table-guide.

Reference: the definition and the examples of behavior follow the MHLW manual 「カスタマーハラスメント対策企業マニュアル」(厚生労働省, 令和8年度改訂版, September 2026; the 2022 edition for the older wording). The law that makes countermeasures an employer's duty (改正労働施策総合推進法) takes effect on 2026-10-01.

The result is a **suspicion**, never a verdict. It can miss cases (some phrasings are in no dictionary), so never say "no harassment happened".

## Before you start

- AI Voice's CDP export must be enabled (an AI Voice admin turns it on under Export in the AI Voice Console). If the tables cannot be found, tell the user exactly that and stop.
- Permission: this skill reads the export database, so the user needs read permission on that database. The scope follows that database permission, not the AI Voice permission on each recording. If the user cannot read it, tell them to ask an AI Voice administrator, and stop.
- Whose recordings: establish the requested database, organization, period, and any site, inquiry, account, deal, or recording selection. Preview metadata only, then ask once whether to analyze all previewed recordings or a selected subset; wait before reading content. Follow [recording selection](references/recording-selection.md). This confirms the request's population, not a manager role or new access permission. Do not broaden an unresolved store or deal selection to the organization.
- Read only toward CDP. Do not create tables, write results to CDP, or schedule workflows. Query JSONL, the renderer input, and the report are local files; they persist until removed under the host's retention policy. Tool responses and chat/query history follow host retention too. Do not claim that only the final report is saved or that raw data is automatically erased.
- Language: write the reply in the language the user writes in, or in the language the user asks for. The report page supports only Japanese and English: set `lang` to `ja` when the reply is in Japanese and to `en` otherwise.
- Time zone: `{tz}` in the queries defaults to Asia/Tokyo. If the user names another time zone, use its IANA name (for example UTC, America/Los_Angeles) everywhere `{tz}` appears and keep it for the rest of the conversation.
- You need to write files and run `python3` (the report numbers come from `scripts/harassment_report.py`). If you cannot, tell the user that this skill needs it and stop.
- Do not show the SQL unless asked. Request command approval for a bounded batch when needed, explaining whether it is metadata preview or selected content. Command approval does not replace recording selection.
- Use the queries below with the fixed period and confirmed recording keys from [recording selection](references/recording-selection.md). Verify the export organization from the approved source; database access alone is not proof of organization membership. Escape literal values and validate identifiers. Never switch TD profiles. Default to the last 30 days and resolve it to fixed epoch bounds once, rather than moving `now` between queries.
- Never run `select *` or print rows of the tables. Read recordings only through the queries below.

## Step 1: Find the AI Voice tables (do not ask the user first)

If the user gave a name (for example 「`aiv_export` にエクスポート済み」), treat it as a CDP database name, not a work folder, and use it as is without searching (do not run `tdx tables`). If no name was given, search:

```bash
tdx tables "*.transcript_segments"
```

- Exactly one match: use that database (`recordings` should be in the same place).
- Several matches: show them as a numbered list and ask which one.
- No match: ask which database AI Voice exports to (it is shown in the Settings tab of the Export page in the AI Voice Console).

## Check the columns once

Run `tdx describe {database}.recordings` and `tdx describe {database}.transcript_segments` once per conversation, and check that the columns used below exist (both tables: `organization_id`, `time`, `unique_id`, `updated_at`; `recordings`: `id`, `status`, `duration_seconds`, `inferred_name`, `user_name`; `transcript_segments`: `recording_id`, `speaker_id`, `start_ms`, `end_ms`, `text`). If a column is missing or renamed, tell the user which one and do not run the queries. `team_id` is not populated yet, so do not group, filter, or show by team.

## Rules for every query

- **Remove duplicates.** Repeated exports append the same record again with the same `unique_id`. Keep the latest row per `(organization_id, unique_id)`. For segments, also keep only the newest `updated_at` batch per recording before matching the lexicon or computing speaker time. This drops old-only segments after a shorter re-transcription.
- **One confirmed population.** Filter every source by organization and time, and join both metadata and segment content to the frozen organization/recording keys. Query 0 must reconcile with the confirmed count before Query A.
- **Filter by time.** Use the fixed half-open epoch bounds for recordings. For segments, derive `{segment_end_epoch}` as the latest completed selected call's start plus duration plus one second; also enforce each call's own bounds. `transcript_segments.time` already includes the utterance offset.
- **Only `COMPLETED` recordings are judged.** Count `FAILED` and in-progress recordings separately (Query 0) and report them as excluded.
- **Speaker roles require a verified mapping.** Greeting phrases, speaking order, and politeness do not establish who is the customer in a store, call center, or B2B call. `{verified_role_values}` contains `(recording_id, speaker_id, side)` only from user-confirmed speaker information or an established mapping for the selected recordings: `C` for 顧客側, `S` for 対応者側. With no mapping, use `(cast(null as varchar), cast(null as varchar), cast(null as varchar))`. Do not query more content merely to invent a mapping. Unmapped or conflicting roles remain 不明. The customer talk ratio is used only when all speakers are mapped and both sides are present; otherwise it is null. Without it, a long call where one of two or more speakers does most of the talking (`top_speaker_ratio`) is still a candidate, with the roles left 不明: this keeps long holding and repeated questions in scope without deciding who the customer is.
- **Identify the recorder by the recording's creator** (`recordings.user_name`). Do not use the device's current assignment: a device can be handed to another person, and its old recordings would then be shown under the new holder. If the creator is null or blank, show 「(不明)」.
- Write each query to a file and save its result as JSON Lines: `tdx query -f query-a.sql --jsonl --output query-a.jsonl`. Do not use `-o` or redirect the screen output: the screen shows a table that cuts long values such as the excerpt. Long SQL passed as an argument can fail, which is another reason to use `-f`.
- Read the Query A result with `python3`, one candidate at a time, printing the header fields and then the excerpt split into lines (for example `json.loads` each line and `print(r["excerpt"])`). The Read tool cuts long lines, so do not read the raw JSONL with it.
- Judge only from the excerpt. Do not write extra queries to read whole transcripts.

## Step 2: Preview, confirm, then narrow candidates

Run the metadata-only preview in [recording selection](references/recording-selection.md). Stop for the user's confirmation of all or part of the list, then freeze the selected keys. Do not read transcript, summary, or inferred-title fields beforehand.

### Query 0: counts for the confirmed selection

Prepend the shared selection SQL from that reference. Compare the total with the confirmed key count; on any mismatch refresh the preview before reading content.

<!-- sql:counts -->
```sql
select status, count(*) as n
from selected
group by 1
```

### Query A: candidate recordings with a short excerpt

Prepend the same shared selection SQL, then a comma, then `references/lexicon.sql` (`lexicon as (...)`, 162 patterns), then a comma, then this block. A recording is a candidate when a verified customer talks most of the time in a long recording (ratio 0.72 or more and 15 minutes or longer), **or**, when roles are not verified, one of two or more speakers talks most of the time in a long recording (`top_speaker_ratio` 0.72 or more and 15 minutes or longer), **or** at least one lexicon pattern is found. A single-speaker recording (no diarization) does not qualify through talk share. Skip Query A if no completed recordings remain. Use an empty role mapping when speaker roles are unverified.

<!-- sql:candidates -->
```sql
r as (
  select distinct a.organization_id, a.id, a.time, a.duration_seconds,
         a.user_name, p.inferred_name
  from {database}.recordings p
  join selected a
    on a.organization_id = p.organization_id and a.id = p.id
   and a.updated_at = p.updated_at and a.time = p.time
  where a.status = 'COMPLETED'
    and p.organization_id = '{organization_id}'
    and td_time_range(p.time, {period_start_epoch}, {period_end_epoch})
),
segment_ranked as (
  select t.organization_id, t.recording_id, t.unique_id, t.speaker_id,
         t.start_ms, t.end_ms, t.text, t.updated_at,
         row_number() over (
           partition by t.organization_id, t.unique_id order by t.updated_at desc
         ) as rn,
         max(t.updated_at) over (
           partition by t.organization_id, t.recording_id
         ) as latest_updated_at
  from {database}.transcript_segments t
  join r on r.organization_id = t.organization_id and r.id = t.recording_id
  where t.organization_id = '{organization_id}'
    and td_time_range(t.time, {period_start_epoch}, {segment_end_epoch})
    and t.time >= r.time and t.time < r.time + r.duration_seconds + 1
),
s as (
  select recording_id, unique_id as seg_id, speaker_id, start_ms, end_ms, text
  from segment_ranked
  where rn = 1 and updated_at = latest_updated_at
    and text is not null and start_ms >= 0 and end_ms >= start_ms
),
-- a segment with no speaker_id keeps a placeholder: it stays in the excerpt as 不明
-- and is left out of the talk share
marked as (
  select recording_id, seg_id, coalesce(nullif(speaker_id, ''), '(no speaker)') as speaker_id,
         start_ms, end_ms, text
  from s
),
spk as (
  select recording_id, speaker_id, sum(end_ms - start_ms) as ms
  from marked group by 1, 2
),
verified_role_values(recording_id, speaker_id, side) as (
  values {verified_role_values}
),
role_map as (
  select recording_id, speaker_id, max(side) as side
  from verified_role_values
  where speaker_id <> '(no speaker)'
  group by recording_id, speaker_id
  having count(distinct side) = 1 and min(side) in ('S', 'C')
),
side as (
  select p.recording_id, p.speaker_id, p.ms, coalesce(v.side, 'U') as side
  from spk p
  left join role_map v
    on v.recording_id = p.recording_id and v.speaker_id = p.speaker_id
),
agg as (
  select recording_id,
         case when max(case when side = 'U' then 1 else 0 end) = 1
                   or sum(case when side = 'C' then 1 else 0 end) = 0
                   or sum(case when side = 'S' then 1 else 0 end) = 0 then null
              else sum(case when side = 'C' then ms else 0 end) * 1.0 / nullif(sum(ms), 0) end as cust_ratio,
         -- share of the most talkative speaker, needs no roles
         max(case when speaker_id <> '(no speaker)' then ms end) * 1.0
           / nullif(sum(case when speaker_id <> '(no speaker)' then ms else 0 end), 0) as top_speaker_ratio,
         sum(case when speaker_id <> '(no speaker)' then 1 else 0 end) as n_speakers
  from side group by 1
),
-- hits are keyed by segment, not by start time: two speakers can start at the same moment
hitc as (
  select m.recording_id, m.seg_id, l.category
  from marked m join lexicon l on strpos(m.text, l.pattern) > 0
  group by 1, 2, 3
),
-- where the first and the last lexicon matches start in each hit segment, so the excerpt keeps them
hitseg as (
  select m.recording_id, m.seg_id, min(strpos(m.text, l.pattern)) as hit_pos,
         max(strpos(m.text, l.pattern)) as hit_last
  from marked m join lexicon l on strpos(m.text, l.pattern) > 0
  group by 1, 2
),
hitrec as (
  select recording_id, count(distinct seg_id) as hit_segments,
         array_join(array_distinct(array_agg(category)), ',') as hit_categories
  from hitc group by 1
),
lines0 as (
  select m.recording_id, m.seg_id, m.start_ms, ro.side, m.text,
         case when h.seg_id is not null then 1 else 0 end as is_hit,
         -- a long hit line is cut around the first match (60 characters before it, 30 for 対応者側)
         h.hit_last,
         case when ro.side = 'S' then 80 else 140 end as w,
         case when h.hit_pos is null then 1
              when ro.side = 'S' then greatest(1, h.hit_pos - 30)
              else greatest(1, h.hit_pos - 60) end as cut_from,
         row_number() over (partition by m.recording_id order by m.start_ms, m.seg_id) as ord
  from marked m
  join side ro on ro.recording_id = m.recording_id and ro.speaker_id = m.speaker_id
  left join hitseg h on h.recording_id = m.recording_id and h.seg_id = m.seg_id
),
lines as (
  select recording_id, seg_id, start_ms, side, text, is_hit, cut_from, w,
         -- a later match outside the first window gets a second, 60-character window
         -- (8 is the longest pattern)
         case when hit_last + 8 > cut_from + w then greatest(cut_from + w, hit_last - 30) end as cut2,
         max(is_hit) over (partition by recording_id order by ord
                           rows between 3 preceding and 3 following) as near_hit,
         -- 100 equal slices of the call, so lines far from any hit are spread over the whole call
         (ord - 1) * 100 / count(*) over (partition by recording_id) as slice
  from lines0
),
sliced as (
  select *, row_number() over (
           partition by recording_id, slice
           order by case when side in ('C', 'U') then 0 else 1 end, start_ms, seg_id) as in_slice
  from lines
),
ranked as (
  select *, row_number() over (
           partition by recording_id
           -- hit lines first, then the lines around them, so a late hit is not pushed out by neighbours
           order by case when is_hit = 1 then 0 when near_hit = 1 then 1 else 2 end,
                    in_slice, case when side in ('C', 'U') then 0 else 1 end, start_ms, seg_id) as pr
  from sliced
),
excerpt as (
  select recording_id,
         array_join(array_agg(
           -- no lpad on minutes: Trino's lpad truncates, so minute 100 would become 10
           '[' || case when start_ms < 600000 then '0' else '' end
               || cast(start_ms / 60000 as varchar) || ':'
               || lpad(cast((start_ms / 1000) % 60 as varchar), 2, '0') || '] '
               || case when side = 'C' then '顧客側: ' else case when side = 'U' then '不明: ' else '対応者側: ' end end
               || case when cut_from > 1 then '…' else '' end
               || substr(text, cut_from, w)
               || case when cut2 is not null
                       then case when cut2 > cut_from + w then '…' else '' end
                            || substr(text, cut2, 60)
                            || case when length(text) >= cut2 + 60 then '…' else '' end
                       when length(text) >= cut_from + w then '…' else '' end
           order by start_ms, seg_id), chr(10)) as excerpt
  from ranked where pr <= 100 group by 1
)
select r.id as recording_id,
       date_format(from_unixtime(r.time, '{tz}'), '%Y-%m-%d') as recorded_date,
       date_format(from_unixtime(r.time, '{tz}'), '%H:%i') as recorded_time,
       coalesce(nullif(trim(r.user_name), ''), '(不明)') as recorder,
       r.inferred_name as title,
       round(r.duration_seconds / 60.0, 0) as minutes,
       round(a.cust_ratio, 2) as cust_ratio,
       round(a.top_speaker_ratio, 2) as top_speaker_ratio,
       case when a.cust_ratio is null then 'unknown' else 'known' end as speaker_roles,
       coalesce(h.hit_segments, 0) as hit_segments,
       h.hit_categories,
       e.excerpt
from r
join agg a on a.recording_id = r.id
join excerpt e on e.recording_id = r.id
left join hitrec h on h.recording_id = r.id
where (a.cust_ratio >= 0.72 and r.duration_seconds >= 900)
   or (a.cust_ratio is null and a.n_speakers >= 2 and a.top_speaker_ratio >= 0.72 and r.duration_seconds >= 900)
   or coalesce(h.hit_segments, 0) >= 1
order by coalesce(h.hit_segments, 0) desc, a.cust_ratio desc, a.top_speaker_ratio desc
```

Notes:

- The dictionary has 162 patterns taken from the MHLW manual (see Reference above). It can miss phrasings, especially outside its Japanese service-interaction examples. The talk share is the second net: the customer talk ratio when both sides are verified, otherwise the top speaker's share, which says nothing about who that speaker is. State this coverage limit; do not guess roles or claim complete multilingual detection.
- A segment with no `speaker_id` is still searched and shown as 不明. It is left out of the talk share, and its recording has no customer talk ratio.
- Recordings longer than about 3 hours may be missing from `recordings`. They are not covered. Do not guess.

## Step 3: Judge the candidates

Read `references/judge-criteria.md` and follow it. In short:

- Judge the candidates yourself, 5 recordings per batch, from the header fields and the `excerpt`. Judge at most 40 candidates in total. If there are more, take the first 40 in the order of the query result and count the rest as unjudged (they are reported as 未判定).
- Each judgment is `suspected`, a `type` (one of the fixed types), a `severity` from 1 to 3, a short `quote` of the customer's own words (or of a 不明 line when the roles are unknown) (at most 60 characters, with names and phone numbers masked), a one-sentence `reason`, and `context`: the lines just before and after the quote (up to 7 lines in time order, copied from the excerpt, with names and phone numbers masked).
- A lexicon hit alone is not enough. Training talk, news, jokes, and calm confirmations are not harassment. A firm but reasonable demand is not harassment. Do not decide by politeness.
- Do not judge or comment on how the staff member handled it.

## Step 4: Build the report

1. Write `harassment-input.json` (see the top of `scripts/harassment_report.py` for the exact fields). `lang` is `ja` or `en`, as decided under Language above. `period_start` and `period_end` are the first and last day of the period you read. `totals.recordings` is the number of `COMPLETED` selected recordings from Query 0, `totals.candidates` is the number of rows Query A returned, `totals.judged` is the number you judged, and `failed` / `in_progress` come from Query 0. `findings` has only the recordings you judged `suspected`; `date`, `time`, `recorder`, and `minutes` come from the Query A row. Keep `recorder` visible as the recording's creator. Mask personal names, phone numbers, email addresses, and addresses in `title`, `quote`, `reason`, and `context` before writing this input. Set optional top-level `redact_terms` to known literal names or addresses needing masking; it never masks the separate `recorder` field. The script additionally masks phone/email patterns and these terms as defense in depth, not guaranteed anonymization. It rejects quotes over 60 characters after masking or context over 7 lines; correct the input without silently cutting away meaning.
2. Run `python3 scripts/harassment_report.py harassment-input.json harassment-report-<today's date>.html` (use the real path of the `scripts` folder). It writes the page and prints the counts as JSON. If it prints an error, fix the input file as the message says and run it again.
3. Do not edit the generated HTML, its colors, or its numbers. Never count the findings by hand.

## Step 5: Reply

Tell the user the file location and write at most 5 lines in the user's language, only in this form:

```
<file name or path>
録音 N件のうち、カスハラの疑い M件(深刻度3が K件)
いちばん多い類型:<type> X件
```

Then add this one line (do not write it from the second time on in the same conversation): 「これは AI が録音の内容から付けた『疑い』で、確定ではありません。見逃しをゼロにはできません。従業員の評価に使う場合は、社内での取り決めが別途必要です。」 Do not write it inside the page.

If no recording was suspected, say so in one line and still give the file. Do not add advice, legal conclusions, or praise. Do not send the file or post it anywhere. The user shares it.

## Do not

- Do not call anyone guilty. Keep the recorder's name in its dedicated field so reviewers can identify the recording; it is not proof of who said a line. Do not rank staff members.
- Show only a short quote and the few lines around it (`context`, up to 7 lines) for each suspected recording, and only in the report. Do not put the full transcript in the chat. Mask personal identifiers in evidence fields as described above; the dedicated recorder field is the explicit exception. Do not promise that arbitrary names or addresses are detected automatically.
- Do not write to CDP, create tables, or run workflows.
- Do not use these results to evaluate employees. If the user asks whether they can, say that it needs a separate agreement inside the company, and do not decide for them.
