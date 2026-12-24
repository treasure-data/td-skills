# Connector route

Use this route when the recordings are read through the AI Voice connector, without CDP. The user names a period; you show only the count and total hours, ask once, then read every transcript in full. Nothing is narrowed down by keywords or summaries beforehand: harassment can sit in two minutes of a one-hour call, and summaries miss it. Meant for up to about 50 recordings per run.

## Before you start (connector)

- The AI Voice connector must be connected. If no AI Voice tool is available, say so and stop.
- Whose recordings: by default only the user's own recordings (`ai_voice.list_my_recordings`). Use `ai_voice.list_organization_recordings` only when the user asks for other people's recordings; it works only for an AI Voice ENTERPRISE_ADMIN. If it is refused, say so and offer the user's own recordings. Do not switch to CDP silently.
- Read only. Do not change tags, recordings, or anything else in AI Voice.

## Connector step 1: Fix the period

Turn the user's words into fixed dates in the time zone: 「先週」 is last Monday to Sunday, 「今月」 is the 1st to today, 「直近1週間」 is the 7 days ending today (today and the 6 days before it), 「直近1か月」 is the 30 days ending today. With no period, use the last 7 days ending today. Compute the dates and weekdays with `python3` or `date`, not in your head, and show the first and last day exactly as you will filter them. Keep the period as a half-open range `[start, end)` in local time and convert `recordedAt` into the same time zone before comparing.

## Connector step 2: List the period and confirm once

1. Call the list tool with `limit` 100 and follow `nextToken`. Do not set `q`, `tag`, or `status`. Keep only these fields from each item: `id`, `recordedAt`, `durationSeconds`, `status`, `userName`, `userEmail`, `inferredName`. Do not read `summaryText`, `transcriptionPreview`, or other content fields, and do not print raw responses.
2. Keep the items whose `recordedAt` falls in the period. Stop paging when a page has only items older than the period start and the items so far came newest first; if the order is not newest first, page to the end. Stop at 500 listed items in any case and say that the listing was cut there.
3. Count by status. Only `COMPLETED` recordings are read; count the others as failed (`FAILED`) or in progress (anything else).
4. Show the user, without titles or content, in this form (keep every line; write 0 when a count is zero):
   ```
   期間: <first day>(<weekday>) 〜 <last day>(<weekday>)
   読む録音: N件、合計 H時間
   録音者ごと: <name or email> N件 / <name or email> N件 / ...
   除外: 失敗 N件・処理中 N件
   ```
   The 録音者ごと line is required whenever you used `list_organization_recordings`, even if only one recorder appears. Then ask once: 「全件の文字起こしを読みます。よろしいですか」. This single confirmation covers opening other people's recordings for this period. Wait for the answer.
5. If there are more than 50 `COMPLETED` recordings, say how long it may take (about 1 minute per 3 recordings of 30 minutes when subagents run in parallel) and ask whether to split the period by week or read all. Read all only when the user says so.
6. If the user removes recorders or dates, apply it to the list and do not ask again. Freeze the final list of IDs.

## Connector step 3: Read and judge every recording

Read `references/judge-criteria.md` once yourself. Then judge every frozen recording with it.

### With subagents (preferred)

If you can start subagents (for example an Agent or Task tool), give them the reading. Send batches of 3 recordings per subagent, up to 5 subagents at a time, with `model: "haiku"`. If the model argument is refused, start them without it. Give each subagent this brief, filled in:

```
Read-only. Do not change anything in AI Voice. Do not probe the network or use tokens from environment variables.
Goal: judge whether each recording below is suspected customer harassment.
Recordings (id, date, time, recorder, minutes, title):
<one line per recording>
For each id, call ai_voice.get_transcript_segments with recordingId=<id> and maxSegments=5000.
If the result is saved to a file instead of returned, read that file with python3 in order, in chunks of about 20,000 characters with a little overlap, until the end.
Read the whole transcript. Do not stop after the first part.
Judge with the rules in <absolute path of references/judge-criteria.md>, using "When you read the whole transcript". Speaker labels do not say who is the customer: use 不明.
Return only a JSON array, one object per recording in the same order, in the format of "What you return" in that file. Add "minutes_read": the last timestamp you read, as mm:ss.
If a transcript cannot be read, return {"id": "<id>", "suspected": null, "error": "<short reason>"}.
Do not return the transcript. Mask names, phone numbers, and addresses in quote and context with ○○.
```

When the subagents return:

- Check that every frozen ID came back exactly once. Start a new subagent for any missing ID.
- Retry each `error` once. If it fails again, count it as not judged (未判定) and name it in the reply.
- Check `minutes_read` against the recording length. If it stops well before the end, have that recording read again.
- For each `suspected` result, open the transcript around the quote yourself (only that part; reuse a file the subagent saved when one exists, otherwise fetch the transcript once more) and check that the quote and the context lines are really there. Drop or fix a result whose quote is not in the transcript.

### Without subagents

Read the recordings yourself, one at a time, with the same steps and rules. Keep only the JSON result for each recording and drop the transcript before the next one. After 10 recordings, report progress and ask whether to continue.

## Report input (connector)

Fill `harassment-input.json` as follows, then continue with "Build the report" in SKILL.md.

- `mode` is `"full_read"`. `period_start` and `period_end` are the first and last day of the period. `totals.recordings` and `totals.candidates` are both the number of frozen `COMPLETED` recordings, `totals.judged` is the number judged without error, and `failed` / `in_progress` come from connector step 2. `findings` has only the recordings judged `suspected`; `date`, `time`, `recorder`, `title`, and `minutes` come from the list in connector step 2 (`recorder` is `userName`, or `userEmail` when the name is blank, or 「(不明)」). Mask personal names, phone numbers, email addresses, and addresses in `title`, `quote`, `reason`, and `context`. Set `redact_terms` to known literal names that need masking.
- In the reply, add 「読めなかった録音: <count>件」 when any recording was not judged.
