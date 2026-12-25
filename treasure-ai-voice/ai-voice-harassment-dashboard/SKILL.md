---
name: ai-voice-harassment-dashboard
description: "Review suspected customer harassment (カスハラ) in AI Voice recordings across stores, service desks, call centers, and B2B sales, either through the AI Voice connector or from recordings exported to Treasure Data CDP. Use for a reported interaction or screening a period, such as 先週の録音でカスハラの疑いを確認して, customer harassment last month, カスハラの疑いがある録音を探して, コールセンターの問い合わせを確認して, or 法人商談で威圧的な発言がなかったか確認して. The agent confirms the recordings once before reading content: through the connector it reads every transcript of the period in full (small screenings, up to about 50 recordings); from CDP it narrows candidates with SQL and judges bounded excerpts (larger, organization-wide reviews). It creates an HTML report with recorder names, minimized evidence, severity, counts, and a daily trend. Results are suspicions, not legal findings or employee-performance scores. Read only."
owner: kentaro.omi@treasure.ai (JP CSE team)
tier: 1
classification: product
---

# AI Voice Harassment Dashboard

Review suspected customer harassment (カスハラ) in customer-facing work across stores, service desks, call centers, and B2B sales. Readers are people responsible for reviewing the selected interactions, not necessarily store managers or technical users. Run the tools yourself, and show numbers and plain conclusions, not SQL or tool logs.

Reference: the definition and the examples of behavior follow the MHLW manual 「カスタマーハラスメント対策企業マニュアル」(厚生労働省, 令和8年度改訂版, September 2026; the 2022 edition for the older wording). The law that makes countermeasures an employer's duty (改正労働施策総合推進法) takes effect on 2026-10-01.

The result is a **suspicion**, never a verdict. It can miss cases, so never say "no harassment happened".

## Choose the route

There are two ways to read the recordings. Choose one before reading anything, then read only that route's reference file.

| Route | Reads | Fits | Reference |
|---|---|---|---|
| Connector | Every transcript of a period, in full, through the AI Voice connector | A week or a month of one person or a small team, up to about 50 recordings | [connector-procedure.md](references/connector-procedure.md) |
| CDP | Candidates narrowed by SQL over the CDP export, as bounded excerpts | Organization-wide or larger reviews; needs read permission on the export database | [cdp-procedure.md](references/cdp-procedure.md) |

1. If the user mentions CDP, the export, an export database name, or the exported tables, use the CDP route.
2. Otherwise, check whether the AI Voice connector can be used: look for its list-recordings action (for example search the available actions for "AI Voice list recordings"). The connector is available when that action is found. An empty result from a connection listing filtered by a guessed service name does not prove that it is missing. If the action is found, use the connector route.
3. If the action is not found, say that the AI Voice connector was not found and ask whether to use the CDP export instead. Do not start the CDP route without that answer.
4. If both are clearly possible and the request is for an organization-wide review of a month or more, ask once which to use, with the trade-off in one line: the connector reads everything but suits up to about 50 recordings; CDP covers more but reads only excerpts of narrowed candidates.

Do not switch routes silently. If the chosen route is refused or unavailable, say so and offer the other route as a choice.

## Before you start (both routes)

- Language: write the reply in the language the user writes in, or in the language the user asks for. The report page supports only Japanese and English: set `lang` to `ja` when the reply is in Japanese and to `en` otherwise.
- Time zone: Asia/Tokyo unless the user names another time zone. Use its IANA name (for example UTC, America/Los_Angeles) and keep it for the rest of the conversation.
- You need to write files and run `python3` (the report numbers come from `scripts/harassment_report.py`). If you cannot, tell the user that this skill needs it and stop.
- Read only. Do not change AI Voice recordings or tags, write to CDP, create tables, or schedule workflows. Do not send or post the report.
- Local files (query results, the renderer input, and the report) persist until removed under the host's retention policy. Tool responses and chat history follow host retention too. Do not claim that only the final report is saved or that raw data is automatically erased.
- Confirm the recordings once before reading any content, as the route's reference describes. That confirmation sets the scope of the request; it does not grant access.

## Steps

1. Follow the chosen route's reference file to fix the recordings, confirm once, and judge them with [judge-criteria.md](references/judge-criteria.md).
2. Fill `harassment-input.json` as that reference's "Report input" section says.
3. Build the report and reply as below.

## Build the report

1. Write `harassment-input.json` (see the top of `scripts/harassment_report.py` for the exact fields). Set `mode` as the route's reference says.
2. Run `python3 scripts/harassment_report.py harassment-input.json harassment-report-<today's date>.html` (use the real path of the `scripts` folder). It writes the page and prints the counts as JSON. If it prints an error, fix the input file as the message says and run it again.
3. Do not edit the generated HTML, its colors, or its numbers. Never count the findings by hand.

## Reply

Tell the user the file location and write at most 5 lines in the user's language, only in this form:

```
<file name or path>
録音 N件のうち、カスハラの疑い M件(深刻度3が K件)
いちばん多い類型:<type> X件
```

Add any line the route's reference asks for. Then add this one line (do not write it from the second time on in the same conversation): 「これは AI が録音の内容から付けた『疑い』で、確定ではありません。見逃しをゼロにはできません。従業員の評価に使う場合は、社内での取り決めが別途必要です。」 Do not write it inside the page.

If no recording was suspected, say so in one line and still give the file. Do not add advice, legal conclusions, or praise. The user shares the file.

## Do not

- Do not call anyone guilty. Keep the recorder's name in its dedicated field so reviewers can identify the recording; it is not proof of who said a line. Do not rank staff members.
- Show only a short quote and the few lines around it (`context`, up to 7 lines) for each suspected recording, and only in the report. Do not put full transcripts in the chat. Mask personal identifiers in evidence fields; the dedicated recorder field is the explicit exception. Do not promise that arbitrary names or addresses are detected automatically.
- Do not judge from summaries or previews. On the connector route every confirmed recording is read in full or counted as not judged.
- Do not use these results to evaluate employees. If the user asks whether they can, say that it needs a separate agreement inside the company, and do not decide for them.
