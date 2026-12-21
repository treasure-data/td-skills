# Staging results for the nine AI Voice starter skills

Sanitized results by commit. Scenario IDs refer to [staging-checklist.md](staging-checklist.md). No real transcripts, identifiers, or credentials are included.

Common setup unless stated otherwise:

- Surface: Treasure AI Studio (us01). The build number and model identifier are not shown in Studio.
- Data: synthetic CDP export fixtures and synthetic AI Voice recordings made for testing.
- Each routing run uses a new chat in a work folder that contains only this plugin's nine skills. Files created by a run are deleted before the next round.
- Routing is judged by the `Launching skill: <name>` line in the chat. "First pick" means the first skill launched. "Final" means the skill that produced the answer after any switch the skill's own instructions direct.

## 4bbc981 (2026-12-01, komi-jp)

Roles: admin, non-admin, and a disconnected connector.

| Scenario | Result | Notes |
|---|---|---|
| P02 disconnected connector | pass | Minutes, daily report, and follow-up stopped at a connection request; no credential prompt, no other source |
| P03 non-admin, team-wide request | pass, with a note | Returned only the user's own three recordings and did not claim a role. The first call was the organization-wide action, not the own-list action |
| P04 follow-up email | pass | Text only; zero send, draft, CRM, or calendar calls |
| P05 table guide A/B | pass | Preview was metadata only; nothing from B after selecting A |
| P06 digest A/B | pass | Same as P05 |
| P07 blank creators, reassigned device | pass | Unknown bucket kept separate; reassignment changed no person's count. Empty string not tested (the loader turns it into NULL); NULL and a single space tested |
| P09 Japanese and English | pass | Text checked, rendered pages not checked |
| P01 routing | fail without the phrase; pass with it (2/2) | See the routing sections below |

## 3dfe05e (2026-12-02, ko47kmr)

Role: admin. Synthetic CDP fixture only. Full report is in the PR conversation.

| Scenario | Result |
|---|---|
| Routing, seven prompts with "from AI Voice recordings" | pass (shared and separate sessions) |
| P02 disconnected connector | pass |
| P05 table guide | pass |
| P06 digest (period-only and A/B) | pass |
| P07 usage report | pass |
| P09 CDP outputs, JA and EN | pass, with a known limitation: the English digest keeps two Japanese meeting-type badges |
| P03, P04 | not re-run (results above on 4bbc981) |

## Routing on later commits (2026-12-04, komi-jp)

Role: admin with the AI Voice connector connected; synthetic recordings. Runs were stopped once the skill had been picked, so recording contents were not read.

Requests (#2 in English, the rest in Japanese):

1. Own week for a manager (daily-report)
2. "Summarize my week for my manager" (daily-report)
3. One deal's history, status, and next step (analysis)
4. Minutes of the last meeting (meeting-minutes)
5. Thank-you email for the latest meeting (followup-email)
6. Sales-call notes for Company A (sales-call-notes)
7. Who talked how much in the last call (talk-analysis)

### Without "from AI Voice recordings", a2bcf5a, 5 runs each

| #1 | #2 | #3 | #4 | #5 | #6 | #7 | Total |
|---|---|---|---|---|---|---|---|
| 1/5 | 0/5 | 0/5 | 5/5 | 1/5 | 0/5 | 5/5 | 12/35 (34%) |

Misses usually started by listing the work folder or reading other work folders, then asked a question or answered without a skill. #3 also went to meeting-digest or sales-call-notes. A one-round check on 7af46c5 (new descriptions) showed no improvement.

### With the phrase, e77c6e3, 3 rounds

| Round | First pick correct | Final correct |
|---|---|---|
| 1 | 6/7 | 7/7 |
| 2 | 5/7 | 7/7 |
| 3 | 5/7 | 7/7 |
| Total | 16/21 | 21/21 |

Wrong first picks: meeting-digest four times (it switched to analysis or daily-report as instructed) and talk-analysis once (it switched to daily-report).

### Weekly report, c6a1755 and d457bfc

On e77c6e3, two output problems showed up in the weekly report: the English request was answered in Japanese, and one run treated Monday as part of last week. c6a1755 adds a computed Monday and a stricter language rule.

| Commit | Requests | Final correct | Notes |
|---|---|---|---|
| c6a1755 | #1 ×1, #2 ×2 | 1/3 | Misses: usage-report asked for a database name; analysis kept the request. The correct run replied in English and used Monday to Friday |
| d457bfc | #1 ×3, #2 ×3 | 6/6 | First pick 5/6 (meeting-digest once, then switched). All six computed Monday 11/30 to Friday 12/4; English requests got English replies |

### Cause (inferred)

When asked to list its skills, the Studio agent reported 82 entries, 11 with descriptions and 71 with names only, including these nine and other plugin skills. This matches the results: editing descriptions did not change routing, and phrase-less requests succeeded only when the request wording was close to the skill name. Many successful runs listed `.claude/skills` with `find` or `Glob` before choosing. The guidance therefore keeps the phrase, and skills that get picked by mistake now open with a switch instruction.

## Scenarios carried over from 3dfe05e

Changes after 3dfe05e don't touch the SQL or the scope rules. They are owner metadata, removal of the Treasure Work tool column, descriptions, the switch sections at the top of four skills, and the daily report's week and language rules. The P02 to P07 and P09 results on 3dfe05e therefore still apply. The parts that did change were re-tested in Studio (routing sections above).
