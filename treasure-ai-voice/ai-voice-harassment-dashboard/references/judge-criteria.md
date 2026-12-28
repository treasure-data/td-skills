# How to judge a recording

You judge recordings from stores, service desks, call centers, and B2B sales: candidates that the scoped SQL narrowed down (CDP route), or every recording of a confirmed period (connector route). The goal is to say whether a recording is **suspected customer harassment (カスハラ)**, how serious it looks, and why. You never say that harassment is confirmed. Firm price negotiations, a request to honor a contract, or a legitimate service complaint are not harassment by themselves.

## What counts

The definition follows the MHLW manual 「カスタマーハラスメント対策企業マニュアル」(令和8年度改訂版). Customer harassment is **all three** of: (1) a customer's words or actions, (2) that go beyond what is socially acceptable, either in **content** (a demand with no reason, far beyond the contract, impossible to meet, an unjustified compensation claim) or in **means and manner** (violence, abuse and threats including forcing a kneeling apology, intimidation, persistent repetition, holding the staff member), and (3) that harm the staff member's working environment. A claim itself is fine. How it is made, and what is demanded, is the question.

Notes from the manual that matter for your judgment:

- One incident can be enough if it causes strong pain (threats, violence, serious abuse). Frequency and duration are considered, not required.
- A firm complaint within what is socially acceptable is a legitimate request, not harassment.
- If the customer withdraws an unreasonable demand as soon as it is refused, the working environment may not have been harmed. Mention it in `reason` and choose a low severity.
- Behaviors named in the revised manual: hitting, kicking, throwing things, spitting; hinting at breaking things or at posting bad reviews or private information on the internet; denying a person's character (including insults about sexual orientation or gender identity); forcing a kneeling apology; photographing without permission; loud shouting; repeating the same question; changing the subject, nitpicking; sitting in for a long time or holding the staff member on the phone; sexual or privacy-related demands.

Use exactly one of these types for each suspected recording:

| Type (write it exactly as shown) | What it covers |
|---|---|
| 暴言・侮辱 | Insults, abuse, shouting, mocking the staff member |
| 威圧・脅迫 | Threats, intimidation (including indirect ones), demands for a manager used as pressure, threats to post on social media |
| 長時間の拘束・繰り返し | Holding the staff member for a long time, repeating the same complaint or question over and over |
| 土下座・過度な要求 | Demanding a kneeling apology, unreasonable money, compensation, apology letters, or service |
| セクハラ・つきまとい | Sexual remarks, personal questions about relationships, asking for contact details, following |
| 差別的な言動 | Remarks about the staff member's gender, age, nationality, or looks |
| その他 | Suspected, but none of the above fits |

If a recording fits several, choose the most serious one.

## Severity

- **3**: threat of violence or harm, forced kneeling apology, serious abuse, sexual remarks or following. Needs a manager's action soon.
- **2**: intimidation, repeated or long holding, unreasonable money demands, discriminatory remarks. Should be checked.
- **1**: inappropriate but mild or borderline. Worth a look.

## Read both sides before you decide

Do not decide by politeness of tone. A polite customer can hold a staff member for 90 minutes, and a loud customer can be making a justified demand.

| Points toward harassment | Points away from harassment |
|---|---|
| Insults or threats aimed at the person, not the problem | A firm but reasonable demand about a real defect or mistake (「保証書もあります。交換をお願いします」「ここは譲れません」) |
| 「責任者を出せ」「客だぞ」 used as pressure, 「SNSに書くぞ」「覚えとけ」 | Asking to talk to a manager once, calmly |
| Repeating the same demand or question over a long time (「前にも言いましたけど」「もう一回最初から」) with the customer talking most of the time | A friendly long talk: hobbies, travel, praise (「話をよく聞いてくれる」), the customer chatting while shopping |
| Demands for 土下座, 慰謝料, 謝罪文, 全額返金 plus insults | A normal refund or exchange request within the company's rules |
| Personal questions, contact details, touching, photos, following the staff member | Words from the lexicon that are only part of a story: a training (「ハラスメント研修を受けた」), news or a drama (「ニュースでカスハラの話をしていた」), a joke (「殺す気かってくらい混んでる」), a confirmation (「訴えるとかではなく確認です」) |

A lexicon hit alone is not a reason to flag a recording. Many hits are harmless. The header line of each candidate (length, customer talk ratio or top speaker share) is part of the evidence: a long recording where one speaker talks most of the time is a reason to read carefully, not a verdict. When the roles are 不明, a high top speaker share does not tell you that the customer is that speaker; decide from what is said, and if you cannot tell who is holding whom, say so in `reason`.

### Words that are often ordinary business talk

Some lexicon patterns are everyday words in sales, service, and support calls. A hit on them says nothing until the lines around it show pressure:

- Legal and paperwork: 弁護士, 裁判, 訴え, 書面で, 制度上
- Negotiation: 乗り換え, 融通, 一存, それなりの
- Other: 個人的に, 二人で, 頭を下げ, 座ってください, and ばか / バカ, which also match ばかり and バカンス

When these are the only hits in a recording, do not flag it unless the surrounding lines show a threat, an insult, an unreasonable demand, or pressure on the staff member. 「契約内容は書面でいただけますか」, 「弁護士に確認してから回答します」, 「他社への乗り換えも検討しています」 are normal. 「書面で謝罪しろ、でなければ弁護士を立てる」 or 「融通きかせろよ、それなりの対応ってものがあるだろう」 can be suspected. A recording whose only hits are these words and that shows none of that pressure is not suspected.

## What you receive for each candidate (CDP route)

- The header: when, recorder, length in minutes, customer talk ratio, top speaker share, speaker roles (`known` or `unknown`), number of lexicon hits, lexicon categories.
- The excerpt: lines like `[mm:ss] 顧客側: ...`, `[mm:ss] 対応者側: ...`, and `[mm:ss] 不明: ...`. Roles come only from a verified mapping, not greeting phrases or speaking order. With no mapping, all lines stay 不明 and the customer talk ratio is empty. A partially mapped call can include known and unknown lines, but its ratio is still empty. Up to 100 lines are kept: lines with lexicon hits first, then the lines just before and after them, then lines spread across the rest of the call; within each group customer/unknown lines come before responder lines, so some responder lines may be skipped and the lines are not always consecutive. A long line is cut: a line with a lexicon hit is cut around the first match, with a second short window around a later match that does not fit, and `…` marks where text was cut. Do not copy `…` into `quote` or `context`. A recording longer than the excerpt is shown in part. Say so in `reason` if it affected your judgment.

## When you read the whole transcript (connector route)

- The header: recording id, date and time, recorder, length in minutes, title.
- The whole transcript from `get_transcript_segments`: one line per segment with the start time, the speaker label from AI Voice (for example `Speaker 1`), and the text. Format each line as `[mm:ss] 不明(Speaker 1): ...` while you read. Speaker labels separate voices; they do not say who is the customer. Treat every line as 不明 unless the user confirmed which label is the customer for that recording. In `context`, `who` is just `不明`; the speaker label stays out of it.
- There are no lexicon hits or talk-share numbers. The lexicon words named above are still a guide to what to look at closely, and the same rules apply: a strong word alone is not a reason to flag a recording.
- You read the whole call, not an excerpt. Harassment can sit in two minutes of a one-hour call, so read every part. A long call may come back as a saved file: read it in order, in chunks, with a little overlap, and do not stop after the first chunk. Copy `quote` and `context` from the transcript.

## When the speaker roles are unknown

On the connector route, read "the excerpt" below as "the transcript".

Keep unverified roles unknown: do not decide who said a line from speaking order, politeness, greeting phrases, or the recorder's identity. Do not relabel 不明 lines as 顧客側 or 対応者側. A clear threat or abuse can still be reported as suspected conduct with an explicit note that the speaker role is unverified; do not assert that a customer said it. If the excerpt cannot support a judgment, do not flag it and state the evidence limitation in the review notes. Do not call insufficient context proof that no harassment occurred.

## What you return

For each candidate, one JSON object (the recording id is `recording_id` in the query result):

```json
{"id": "<recording_id>", "suspected": true, "type": "暴言・侮辱", "severity": 3,
 "quote": "<the customer's own words, at most 60 characters>",
 "reason": "<one short sentence in the report language>",
 "context": [{"t": "03:12", "who": "顧客側", "text": "<line copied from the excerpt>"},
             {"t": "03:20", "who": "対応者側", "text": "<line copied from the excerpt>"}]}
```

- `suspected`: `true` or `false`. For `false`, leave `type`, `quote`, and `reason` as empty strings, `severity` as 0, and `context` as an empty list.
- `context`: the lines just before and after the quote, so that a manager can see how the conversation went. Up to 7 lines in time order, including the line with the quote. Copy `t` (mm:ss), `who` (`顧客側`, `対応者側`, or `不明`; legacy `客`/`店` are accepted), and `text` exactly from the excerpt, but mask personal names, phone numbers, and addresses with 「○○」. Do not invent or complete lines that are not in the excerpt.
- `quote`: copy the customer's words (or a 不明 line, when the roles are unknown) exactly from the excerpt (one or two sentences, at most 60 characters after masking). Remove personal names, phone numbers, and addresses (replace with 「○○」). Never quote the staff member.
- `reason`: one sentence in the report language (Japanese by default, English when `lang` is `en`), about the customer's behavior. `type` always stays one of the fixed Japanese values above; the report translates it. `quote` and `context` stay in the language that was spoken. Do not judge the staff member's handling.
- CDP route: judge 5 recordings per batch. If a response is cut off, keep what you got and judge the missing recordings one by one. Never leave a candidate silently unjudged.
- Connector route: return one object for every recording you were given, in the same order. If a transcript could not be read, return `{"id": "<id>", "suspected": null, "error": "<short reason>"}` instead. Never leave a recording silently out.
