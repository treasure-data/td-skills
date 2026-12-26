# Steps only the customer / user can do (give exact instructions, wait for "done")

## H1. RT 2.0 enablement (TD Ops), if `GET /audiences/<ps>/realtime_setting` → 400 NOT_CONFIGURED
> Hi team, please enable Real-Time 2.0 (RT journeys + Personalization) on parent segment `<id>` "<name>" (site/account `<site>:<account>`).
> Use: Litecard wallet webhooks arrive via the Postback API v2 into `<db>.<table>` and must trigger RT journeys every time.
> Please confirm Postback/Ingest events reach RT reliably on this account.
Took about a day on past accounts. Check again with the GET (`status: not_initialized` = ready).

## H2. Authentications (Integrations Hub, console of the target site)
| Need | Catalog type | Settings |
|---|---|---|
| Welcome email | **Treasure Engage Streaming** (`engage_out`) | default (master key) |
| Wallet push | **Realtime Webhook Activation** (`td_webhook_out`, NOT "Secure Signed") | URL prefix = Litecard listener host (e.g. `https://bff-api.demo.litecard.io`), API key = listener key |
Then ask for both **UUIDs from the console page URL**: RT authentications aren't visible in any API.

## H3. Engage workspace + sender
A workspace attached to the PS with a verified sending domain (reuse one if possible; `tdx engage workspace create`,
`... parent-segment attach`, `... email-domain attach`). Sender: `POST https://delivery-api.us01.treasuredata.com/api/email_senders` (ap01: `delivery-api.treasuredata.co.jp`)
(JSON:API, Bearer; display names reject parentheses).

## H4. Litecard side (customer's Litecard admin)
1. **Pass template**: passes must be issued with `externalId` = the CRM member ID (the value in the PS master's member-id column).
2. **Inbound Listener**: template → integrations → LC Inbound Listener → **Enable**, map nothing beyond `externalId`, copy the
   listener URL + API key (key → H2 authentication + workflow secret only, never into files).
3. **Outbound webhook** (Swagger `<litecard host>/api/v1/swagger`): `POST /api/v1/token` → Authorize →
   **`POST /api/v1/webhook/external`** (NOT `/api/v1/inbound-webhooks`):
```json
{ "webhookUrl": "https://<site>.records.in.treasuredata.com/postback/v3/event/<db>/<table>",
  "method": "POST", "authType": "API_KEY",
  "authConfig": { "securityHeader": "X-TD-Write-Key", "apiKey": "<account>/<write-only key>" },
  "events": ["REGISTER_WEBHOOK", "CARD_CREATE", "CARD_DOWNLOAD", "CARD_REMOVE"],
  "templateIds": ["<template id>"] }
```
   Expect 201, then verify the `REGISTER_WEBHOOK` row in `<db>.<table>` (~1–2 min). List / delete: `GET` / `DELETE
   /api/v1/webhook/external?webhookId=<id>`. Delete older webhooks for the same template that point elsewhere (e.g. a
   test account), or every event goes to both.
4. **Existing passes** (issued before the webhook): get their externalIds from Litecard and load them into
   `<db>.litecard_pass_backfill(external_id)` so the link workflow covers them.

## H5. Live test (dedicated test member with a real pass and inbox, journey restricted to the test population)
iPhone/Android with Wallet notifications ON. Remove the pass if present, wait for your "go" (the remove must have landed),
add it, report the time. Check inbox + lock screen (and the pass back, which shows the push text even if no banner).
