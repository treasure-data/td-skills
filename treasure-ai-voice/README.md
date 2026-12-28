# Treasure AI Voice Starter Skills

Eleven skills for already-recorded Treasure AI Voice conversations and the AI Voice data exported to Treasure Data CDP, including a review of suspected customer harassment across stores, service desks, call centers, and B2B sales, for authorized CDP exports.

## Install

```
/plugin marketplace add https://github.com/treasure-data/td-skills
/plugin install treasure-ai-voice@td-skills
```

Treasure AI Studio picks up changes from `main` when it refreshes the Marketplace.

## Skills and access paths

Connector skills use the connected user's AI Voice access. The uploader, participant, customer owner, and action owner need not be the same person.

| Connector skill | Purpose |
|---|---|
| `ai-voice-analysis` | Default connector discovery/evidence rules; customer/deal histories, project status, product feedback, and reports without a dedicated deliverable skill |
| `ai-voice-meeting-minutes` | Minutes of one meeting, decisions, actions, and unresolved questions |
| `ai-voice-sales-call-notes` | Text notes for sales calls or customer service, reviewed before manual CRM entry |
| `ai-voice-followup-email` | Thank-you/follow-up subject and body only; never sends or creates a Gmail draft |
| `ai-voice-daily-report` | Daily/weekly activity from the user's own recordings, including a personal activity report for a manager |
| `ai-voice-talk-analysis` | Talk share, silence, overlap, and back-and-forth visualization for one call, after speaker-side confirmation |
| `ai-voice-graphic-recording` | One hand-drawn style image of a meeting (グラレコ) from a recording or pasted notes, after the user approves the text |

CDP skills require source database/organization access. That access is not a replacement for establishing the permitted recording population or confirming the requested selection before content reads.

| CDP skill | Purpose |
|---|---|
| `ai-voice-cdp-table-guide` | Explain exported tables and run scoped queries; metadata-only previews precede applicable content reads |
| `ai-voice-cdp-meeting-digest` | Explicit CDP/export or multi-user meeting digest; confirm exact organization/recording keys before summaries, actions, or transcripts |
| `ai-voice-cdp-usage-report` | Metadata-only usage by creator and device; unknown creators are separate from identified people |

One skill works on either access path. It chooses the connector or CDP from the request and what is available, and never switches silently.

| Skill on both paths | Purpose |
|---|---|
| `ai-voice-harassment-dashboard` | Review suspected customer harassment (カスハラ): through the connector, every transcript of a confirmed period is read in full (up to about 50 recordings); from CDP, an authorized, scoped set is narrowed by SQL and judged from excerpts. Either way, one HTML page with severity, a short quote with the lines around it, counts by type, and a daily trend |

### How to ask in Treasure AI Studio

Start the request with "from my AI Voice recordings" (「AI Voiceの録音から、〜」). Without it, Studio often searches the work folder or asks a question instead of picking a skill (see Known limitations).

| Request | Skill |
|---|---|
| 「AI Voiceの録音から、今週の自分の活動を上長に報告できる形でまとめて」 / "Summarize my week for my manager from my AI Voice recordings" | `ai-voice-daily-report` |
| 「AI Voiceの録音から、A社との商談がこれまでどう進んできたか、今の状況と次の一手をまとめて」 | `ai-voice-analysis` |
| 「AI Voiceの録音から、さっきの会議の議事録を作って」 | `ai-voice-meeting-minutes` |
| 「AI Voiceの録音から、直近の打ち合わせのお礼メールを書いて」 | `ai-voice-followup-email` |
| 「AI Voiceの録音から、A社との商談メモを作って」 | `ai-voice-sales-call-notes` |
| 「AI Voiceの録音から、さっきの商談で誰がどれだけ話したかを見せて」 | `ai-voice-talk-analysis` |
| 「AI Voiceの録音から、さっきの会議のグラレコを作って」 | `ai-voice-graphic-recording` |

Naming the skill (for example `/ai-voice-meeting-minutes`) also works.

For manager-facing requests, route by subject: personal activity goes to daily-report; customer/deal/project status goes to analysis. Wording such as "for managers" or a week/month alone is not a reason to switch to CDP. A CDP alternative is an explicit source change with its own access and scope checks, not a silent fallback after a connector denial.

## Requirements and preserved behavior

- Supported surface: Treasure AI Studio. Treasure Work is not covered by this release.
- The AI Voice connector is connected for connector skills. CDP skills need an enabled export, an approved database/organization, read permission, and `tdx`. Do not switch TD profiles.
- Talk analysis and the harassment dashboard use Python 3.8+ and the standard library. The synthetic SQL regression tests use Python 3.9+ because their time-zone stand-ins use `zoneinfo`.
- Graphic recording uses the built-in image generation in Treasure AI Studio (`tas-imggen`, backed by OpenAI). It is not available on free accounts or where the account has turned it off. The approved text is sent to the image model, and each image uses credits.
- Use the user's own recordings by default. Other-owner full content requires established access and the applicable selection confirmation. A role assertion or confirmation does not grant access.
- CDP table-guide/digest content reads use frozen organization/recording pairs. Preview returns no transcript, summary, action-item, or inferred-title fields. Missing metadata does not authorize orphan summaries/segments.
- Creator email, not current device assignment, identifies personal usage. Null, empty, and whitespace-only creators form an unknown-creator bucket: included in total recordings/hours, excluded from identified-person counts. Current device assignment is shown only in the device view.
- Harassment results are suspicions, never verdicts. The dashboard previews recording metadata, asks the user to confirm all or part of the set, and reads content only for the confirmed recordings. Confirming the set is a request-scope step, not a permission grant. Names, phone numbers, and addresses are masked in evidence fields; the recorder's name is shown in its own field. The dashboard says that unusual phrasings can be missed, does not rank staff, and adds the line about evaluation. When the transcript does not show who is staff and who is the customer (one speaker, no staff phrases, or a tie), the speaker roles stay unknown instead of being guessed. The recorder is the recording's creator, not the current device assignee. Definitions follow the MHLW manual 「カスタマーハラスメント対策企業マニュアル」.
- `team_id` is not populated and is not used for grouping, filtering, or implied team permissions.
- Default time zone is `Asia/Tokyo`; use a requested IANA zone consistently. Freeze explicit periods instead of moving `now` between related queries. Segment time includes the utterance offset, so approved calls crossing midnight need duration-backed segment bounds.
- Output is in the user's language unless another is requested. Follow-up email drafts use the meeting language unless explicitly overridden. The talk-analysis and harassment HTML pages support Japanese and English; explain the page-language limitation for other languages. Japanese trigger examples and output labels remain Japanese; developer comments are English.
- The skills do not automatically send messages/files, create calendar entries, publish reports, or write CRM records. Usage/talk metrics are not employee-performance grades.

## Known limitations

- Studio action availability/schema must be checked. The documented list actions are `ai_voice.list_my_recordings` and the admin-only `ai_voice.list_organization_recordings`; a non-admin organization-list response may silently contain only own recordings, not prove organization-wide access.
- Connector list responses can themselves include summaries/previews. Project fields where supported and record the actual response contract; do not claim an unprojected response was metadata-only. Listing supports `q`, `tag`, `status`, and device filters; date filtering is client-side. With `tag`, the API ignores `q` and `status` and does not date-sort results; filter and sort collected results client-side and state incomplete coverage when the discovery budget is reached.
- The Studio connector does not expose `externalMetadata`, so metadata-key matching is unavailable through it. The CDP export's `external_metadata` is a separate source, requiring explicit user choice and its own access and scope checks.
- Deletion is managed independently in AI Voice and Treasure Data CDP. Data deleted in one system may remain in the other. CDP queries and reports use the data retained in CDP.
- In Treasure AI Studio, routing is reliable only when the request names AI Voice recordings. Without the phrase, 12 of 35 runs (34%) picked the expected skill; only minutes and talk analysis were stable. With the phrase, all 21 runs of the seven requests reached the expected skill (16 on the first pick, 5 after switching from another skill as its instructions direct). Three more weekly-report runs then had two misses (usage report and analysis kept the request); after the same switch instructions were added to those skills, 6 of 6 weekly-report runs reached daily-report. Some runs still list the work folder before picking a skill. Editing descriptions did not change the phrase-less rate. Our inference, from asking the Studio agent to list its skills: most entries in Studio's skill list, including these nine and other plugin skills, reach the model as names without descriptions, so the model matches on the skill name. The phrase stays in the guidance until that changes. Details are in [staging results](validation/staging-results.md).
- The export can omit a whole `recordings` row when a long transcript exceeds the event-size limit, even while summaries/segments exist. Content workflows conservatively exclude those rows without an independently reviewed mapping.
- Query examples assume stable source keys and recording timestamps across versions. Conflicting latest rows, changed metadata, unknown duration, or uncertain authorization require stopping/refreshing scope, not widening a query.
- Database query plans, host retention, and actual access enforcement are not established by local SQLite tests. Local temporary-file deletion does not erase tool responses, chat history, query/job results, logs, or backups.
- Installed skills from another plugin can compete with this plugin. Use an isolated configuration for routing classification, while preserving a valid authenticated CLI environment. Do not delete a user's installed skills for a test.

## Validation

Every skill includes `owner`, `tier: 1`, `classification: product`, and a `test.yml` with measurable synthetic behavior specifications. A scenario file is not an executed test result.

From the repository root:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest discover -s treasure-ai-voice/tests -v
claude plugin validate .
```

The local suite covers the talk renderer/language behavior, scoped table-guide/digest queries, and unknown-creator/device-reassignment attribution. SQL checks execute the documented queries using explicit SQLite adaptations. They are not native Trino syntax/partition-plan proof or Studio permission tests.

Routing cases live in repository-root `tests/trigger-tests.yml`. `./tests/run-tests.sh --verbose` requires `claude` and `yq`. Use a fresh configuration if the CLI loads competing installed skills; do not discard required authentication or override an existing TD profile. Classification does not execute connector tools.

The manual `evals/japanese_output/run_eval.py` uses synthetic evidence and tools-disabled model calls to inspect Japanese output plus English controls (11 calls). Outputs are git-ignored. This does not replace tool-enabled host validation, and errors/empty responses must not be recorded as passes.

The [staging checklist](validation/staging-checklist.md) records the remaining updated-commit platform scenarios. Public results must include the exact commit, test surface/build, role, scenario, actual outcome, and sanitized trace. Never publish real transcripts, identifiers, or credentials.

## Maintenance

The maintenance owner is **kentaro.omi@treasure.ai** (JP CSE team), who answers for these skills when connector or export behavior changes. Public bug and request contact is [GitHub Issues in this repository](https://github.com/treasure-data/td-skills/issues).

When connector operations/responses change, update the analysis tool table and `reference/tool-notes.md`, then exercise every connector skill in Treasure AI Studio. When the MHLW customer harassment manual is revised, update `ai-voice-harassment-dashboard/references/judge-criteria.md` and `lexicon.sql`. When export columns or timestamp semantics change, update the table guide and all affected CDP queries and revalidate scope and attribution. Keep test specifications and observed results distinct.
