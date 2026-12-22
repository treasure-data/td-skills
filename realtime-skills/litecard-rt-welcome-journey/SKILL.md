---
name: litecard-rt-welcome-journey
description: Use when a customer (or demo) needs a real-time wallet welcome flow with Litecard and Treasure Data / Treasure AI CDP — member adds a Litecard Apple/Google Wallet pass → Litecard webhook → Postback API → ID stitching (externalId = member ID) → RT 2.0 journey → welcome email via Engage + wallet push via the Litecard Inbound Listener (RT webhook). Triggers on "Litecard welcome journey", "wallet pass welcome", "card add triggers email/push", "Litecard webhook to TD", "Litecard RT journey", "wallet push from CDP", "Litecard Inbound Listener", "set up Litecard with Treasure Data". Real-time welcome flow only.
owner: asaka.robert@treasure.ai
tier: 1
classification: product
known-limitations: |
  Regions: us01 and ap01 only (fixed host map in scripts/tdapi.py); other sites fail fast.
  Scripts need python3, tdx and a TD OAuth session token file (TDX_ACCESS_TOKEN_FILE).
  Requires RT 2.0 enabled on the parent segment (TD Ops) and Litecard passes issued with externalId = CRM member ID.
  The RT entry profile-criteria shape isn't in the API docs; assets/entry_profile_criteria.example.json is the shape the journey
  editor writes (Dec 2026). Verify any entry filter with `build_welcome_journey.py check` before launch.
---

# Litecard wallet pass → Treasure AI RT welcome journey

Build the real-time welcome flow on a customer's existing parent segment (PS):

```
member adds the pass ──► Litecard CARD_DOWNLOAD webhook (externalId = member ID, ~60–70 s Litecard queue)
  ──► Postback API v2 → <db>.litecard_events ──► RT 2.0: externalId stitched to the member profile (WALLET_LINK bridge)
  ──► RT journey (entry CARD_DOWNLOAD, exit CARD_REMOVE) ──► Engage welcome email + Litecard wallet push   ≈ 1.5 min end to end
```

The flow was built and run end to end on a us01 and an ap01 account (Dec 2026). Validation evidence for this version
of the scripts (commit, tdx version, region, results) is linked from the PR; `test.yml` lists the behavior scenarios.
**Read `references/gotchas.md` before each phase**: every item there cost hours. `references/handoffs.md` has the exact
texts/steps for what only the customer, TD Ops or the Litecard admin can do (H1–H5).

## Rules
- Never switch the tdx profile. Confirm the account/site first (`tdx status`) and stop if it's not the target.
- Confirm with the user before every outward step: registering the Litecard webhook, launching the always-on campaign,
  launching the journey, **resuming activations**, `tdx wf run` (dry-run first and explain). Keep activations paused when not testing.
- **Entry filters first.** A launched journey sends as soon as its activations are live, and a later pause can't undo a send.
  The journey's entry must filter on consent (and, while testing, on a restricted test population) BEFORE launch;
  `build_welcome_journey.py check` must PASS, and `launch` refuses otherwise.
- Recipient = the customer's **consented send-address column**. Test with dedicated synthetic test members only.
- Secrets (write-only key, listener key, p13n token) go into workflow secrets / authentications only, never into files or summaries.
- Record every id you create in `BUILD-STATE.md` in the working folder (table: item → id → notes), as you go.

## Phase 0: Discover and decide (ask, don't assume)
1. Site/account, the PS id, its master table, and these master columns: **master key** (e.g. `email`, = RT lookup key), **member-id
   column** (the value Litecard uses as `externalId`), name, send address + consent, any attributes the email shows.
2. RT status: `GET https://api-cdp.<site host>/audiences/<ps>/realtime_setting`. 400 NOT_CONFIGURED → handoff H1.
   Existing stitching keys other than [master key, externalId] → stop and plan with the user (keys can't be deleted after launch).
3. Litecard: template id, whether passes are issued with `externalId` = member ID (required), the Inbound Listener URL, existing
   passes (→ backfill), and how passes are issued (decides **link timing**, below).
4. Engage workspace + verified domain + sender (H3); RT authentications (H2, get both UUIDs from the console URL).
5. Ask for a **write-only API key** (Postback + p13n) and the **listener key**. Check the account IP allowlist (blocks RT webhooks).

## Link timing (decide with the customer)
`CARD_DOWNLOAD` only carries `externalId`. Until a WALLET_LINK `{<master key>, externalId}` event has stitched that member, an add
can't enter the journey (unknown profile) and **no welcome is sent**. Choose:
- **A. Link at issuance (best):** whatever creates the pass (customer backend, Litecard form flow, TD workflow) also sends the
  WALLET_LINK to the p13n API at that moment. Use the request shape in `workflow/litecard_wallet_link.dig`.
- **B. Scheduled link workflow:** `workflow/` on CARD_CREATE rows every 5–10 min. Fine when members add the pass well after it's
  issued (pass sent by email/SMS). Self-serve "sign up → add now" flows will miss the welcome for some members: use A.
- Always run the workflow once for existing passes (load their externalIds into `litecard_pass_backfill` first).

## Phase 1: RT config (after RT is enabled)
Run from the working folder, with env `SITE PS_ID TD_ACCOUNT DB` (+ `MASTER_KEY`, `IMPORTED_ATTRS`, `PROBE_ATTRS`, see the docstring):
```sh
python3 -I scripts/rt_setup.py table setting keyevents redeploy p13n
```
Creates the event table (raw `externalId` → `external_id`), the link-log + backfill tables, the RT setting, 4 key events
(`litecard_card_download`, `litecard_card_remove`, `wallet_link`, `rt_lookup_probe`), a redeploy, a public p13n service (tokens are service-wide) and a TEMPORARY probe personalization that returns only
`PROBE_ATTRS` (default: the member id). Calling it needs a service token AND a write-only key.
`IMPORTED_ATTRS` must include every value the email/push uses (name, member id, send address).

## Phase 2: Prove Postback → RT (decisive)
```sh
WK=<write-only key> TEST_KEY=<test member's master-key value> python3 -I scripts/reliability_test.py
```
p13n control link, then 10 Postback links, each looked up via the probe. **10/10 → continue.** Fewer → stop, report the lost ids
and times for TD Support (this has happened on one account). Don't build a forwarder/relay without the user's decision.
`TEST_KEY` must be a **dedicated synthetic test member**: the test ids stay stitched to it permanently (see the script header
for the state it leaves). After testing: `WK=... python3 -I scripts/rt_setup.py retire` deletes the probe, redeploys RT (deletions only take effect
after a redeploy) and verifies that the service returns no profile data.

## Phase 3: Link workflow
Copy `workflow/` into a project folder (e.g. `litecard_wallet_link/`), replace the `__PLACEHOLDERS__` (DB, TABLE, MASTER_DB,
MASTER_TABLE, MASTER_KEY, MEMBER_ID_COL, SITE), rename the .dig to the project name, run `tdx wf upload <dir> -y` from the
parent folder (`upload .` names the project "."), set `p13n.write_key` with `tdx wf secrets set`, then
`python3 -I scripts/rt_setup.py secret` (sets `p13n.token`, `LINK_PROJECT` = project name). Dry-run, show the rows
`queries/pending_links.sql` returns, run with the user's go. Verify with a p13n PROBE_LOOKUP `{externalId: <member id>}`
→ the member's attributes. Add the schedule only for option B.

## Phase 4: Litecard webhook (H4, customer's Litecard admin)
Register `POST /api/v1/webhook/external` to the Postback URL (body in handoffs). Verify the `REGISTER_WEBHOOK` row arrives.

## Phase 5: Engage welcome email
1. Adapt `assets/welcome-email.html` (Liquid `{{ profile.<key> }}`; keep `added_at`). Push the source template:
   `tdx engage template push welcome-template.yaml --workspace "<workspace>" -y` (the YAML `workspace:` field alone isn't enough
   without a tdx.json; the printed URL ends with the template id: `/em/<template id>/ce`).
2. Fill `assets/campaign.example.json`, run `python3 -I scripts/always_on_campaign.py campaign.json` (creates the always-on
   campaign and sets its content, DRAFT).
3. With the user's go: `tdx engage always-on-campaign launch <id> --workspace "<name>"`.

## Phase 6: RT welcome journey (test journey first)
1. Fill `assets/journey.example.json`: auth UUIDs, campaign id, `recipient_attr` = consented send-address column, push text,
   `required_entry_attrs` (consent attribute) and `test_population` (dedicated test members only).
2. `python3 -I scripts/build_welcome_journey.py journey.json build` → DRAFT with both activations + CARD_REMOVE exit.
3. Add the entry profile condition: consent attribute = 1 AND master key = each test member — in the journey editor, or via
   `entry_profile_criteria` in journey.json (shape: `assets/entry_profile_criteria.example.json`).
4. `... check <id>` must PASS: entry filters reference the consent attribute and every test member, recipient / member-id
   attributes exist, push URL is an allowlisted https Litecard listener, push body has only externalId/memberId/$pn* keys and a
   unique `{{meta.time}}`, exits include CARD_REMOVE. It also prints the campaign status (must be LIVE before resuming).
5. With the user's go: `... launch <id>` (re-runs check, refuses on any FAIL, then pauses the activations as an extra measure;
   the pause is not a guarantee).

## Phase 7: Restricted test, then production
1. Resume activations with the user's go (`tdx ps rt jn resume_activations <id>`), then **wait ~2 min**: an add seconds after a resume
   was entered but not sent (the resume hadn't taken effect). Only test members can enter. Per add, check:
   row in `<db>.litecard_events`, entry in `cdp_audience_<ps>_rt.attribute_changes` (`key_event_<download id>`), sends in
   `cdp_audience_<ps>_rt.activations` (push 200 `{"success":true}`, email 202), inbox, phone. Also confirm a non-consented
   synthetic member is filtered at entry. Test remove + re-add once (wait for the remove to land first). Pause afterwards.
2. Production: build a NEW journey with the consent filter and without `test_population`, `check` it, and launch it only with the
   customer's sign-off. Pause the test journey and run `rt_setup.py retire`. Hand over `BUILD-STATE.md` + the monitoring queries.

## Troubleshooting
| Symptom | Check / cause |
|---|---|
| Row in litecard_events, no journey entry | not linked yet (PROBE_LOOKUP by externalId is `{}`), member already in the journey (duplicate add), or Postback lost (rerun Phase 2) |
| Re-add sends nothing | still in the journey: the remove arrived late / out of order. Wait for the exit, or the stale exit |
| Push 200 but nothing on the phone | identical text to the last push, Wallet notifications off, QuickTime recording, or pass back shows it but no banner |
| Email "sent" but not received | 24 h identical-content dedupe, recipient empty (imported attr missing), campaign not LIVE |
| activations 401 "IP whitelist" | account IP allowlist: add the RT webhook egress IPs |

Monitoring (Trino, replace `<ps>`):
```sql
select td_time_string(time, 's!', 'UTC') as t, set_rule, journey_stage_name
from cdp_audience_<ps>_rt.attribute_changes where td_interval(time, '-1h/now') order by time desc limit 20

select td_time_string(time, 's!', 'UTC') as t, activation_name, status, response
from cdp_audience_<ps>_rt.activations where td_interval(time, '-1h/now') order by time desc limit 20
```

## Reporting
After each phase tell the user in 3–6 plain lines: what's done, ids, what's next, what they must do.
If something behaves differently from `references/gotchas.md`, say so and record it in `BUILD-STATE.md`.
