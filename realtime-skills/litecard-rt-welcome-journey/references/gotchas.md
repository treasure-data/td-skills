# Gotchas (verified on us01 and ap01 accounts, Dec 2026). Read before each phase.

## Litecard
- `CARD_DOWNLOAD` carries only `event, cardId, timestamp, deviceType, status, externalId, eventId`. No email, no member fields.
  That's why the pass `externalId` must be the CRM member ID and TD needs the WALLET_LINK bridge.
- Outbound webhook: ONE auth header only, always `application/json`, keys can't be added or renamed. Registration sends a
  `REGISTER_WEBHOOK` handshake and fails unless TD answers 2xx (Postback does). Litecard's own queue adds ~60–70 s per event.
- **Webhooks can arrive out of order**: queue delay varies 32–79 s. A remove + re-add 38 s apart arrived re-add first, so RT saw
  the add while the member was still in the journey (no send), then exited him. Two events in the same second can also be
  applied in reverse. Any "latest wallet event" logic must order by Litecard `timestamp`, not TD `time`.
- Inbound Listener (push): `POST <listener URL>`, header `x-api-key`, body `{externalId, memberId, $pnTitle, $pnMessage, $pnBatch:false}`.
  - Always 200 `{"success":true}`, even for an externalId with no pass, and even with a wrong path. A wrong key gives
    `{"success":false,...}`. Litecard "Sent" in Notification History = processed, not shown.
  - `$pnBatch:false` is immediate only if the payload also sets a mapped field: send `memberId` with its CURRENT value.
  - Never send other data fields: "the first event for an externalId creates a pass" if it carries fields.
  - **A push whose text equals the previous push on that pass is silently not shown.** Make every text unique
    (`（No.{{meta.time}}）` suffix, added by build_welcome_journey.py).
- iPhone: Settings → Notifications → Wallet must be ON. **Recording the iPhone through QuickTime (USB) hides the banner** (the pass
  back still shows the new text). Film with the phone's own screen recording or a camera.

## TD ingest
- TD Ingest API (`records.in/<db>/<table>`) rejects `application/json` (415). Use **Postback API v2**
  `https://<site>.records.in.treasuredata.com/postback/v3/event/<db>/<table>`, header `X-TD-Write-Key: <write-only key>` (bare key).
  A bad key gives 401. Rows are queryable ~1–2 min later.
- Table schema entries are `[raw_key, type, sql_alias]`, alias lower case. Set it BEFORE the first event (rt_setup.py `table`).
- On one account Postback events didn't reach RT at all (account-level routing), and ~40 % were still lost after a fix, while
  another account delivered 10/10. **Always run the reliability test** before building on Postback → RT.

## RT 2.0
- RT reads **RAW JSON keys**, not TD aliases: stitching keys and key-event filters use `externalId`, `email`.
- extLookupKey must equal a stitching-key name AND a PS master column name. Columns are lower case, so `externalId` can never be
  the lookup key → keys `[<master key>, externalId]`, lookup = master key, plus one WALLET_LINK `{<master key>, externalId}` key event
  per member. After that, externalId-only events resolve to the member (imported attributes included) within ~15 s.
- The link must be a **key event**; a non-key event never merges.
- Creating a key event does NOT redeploy RT: re-PATCH the unchanged realtime_setting (rt_setup.py `redeploy`, ~2 min).
- New PS: RT must be enabled by TD Ops (`GET .../realtime_setting` → 400 NOT_CONFIGURED until then; `not_initialized` = ready).
  Run the PS once before adding imported attributes. Event tables and stitching keys can't be deleted after launch.
- The probe personalization exposes its payload attributes to anyone holding a service token AND a write-only key. Tokens are
  service-wide (a second token doesn't isolate the probe). Keep it to the member id and retire it after testing: deleting the
  personalization/token only takes effect after an RT redeploy (until then it still answers, even for the deleted token).
- p13n: public tokens need `/public/<db>/<table>` (else 403 3006). Headers `Authorization: TD1 <write-only key>`,
  `WP13n-Token: <account>/<instance>/<token>`, `application/vnd.treasuredata.v1+json`. A service's public/private can't change.
- RT authentications (`engage_out`, `td_webhook_out`) are invisible to every API: get their UUIDs from the console URL.
- Journey API: POST needs `segmentFolderId` + `relationships.parentFolder`. Activations need `stepUuid`, then PATCH the steps'
  `journeyActivationStepId`. Launch PATCH needs the full attributes + `state` ("stages can't be blank" otherwise).
  `pause_activations` fails on a draft and only works after launch, so a pause can never prevent the first sends.
  Control who can enter with entry profile criteria (consent, test population) BEFORE launch; treat the pause as extra.
- A launched journey's entry key event and exits can't be changed: build a new journey, pause the old one.
- `{{meta.time}}` = activation time in **milliseconds** (`| divided_by: 1000` in Liquid; string-vs-number comparisons fail silently).
- `acceptUnknownProfiles: false` drops profiles with no batch data: an add whose externalId isn't linked yet never enters.
- Diagnose with `cdp_audience_<ps>_rt.attribute_changes` (`set_rule` = `key_event_<id>`, entries have `journey_stage_name`):
  usually seconds late, sometimes > 1 min. `activations` (status, response) lags ~0.5–3 min. A brand-new RT log table shows only
  `time` in Trino for a few minutes (Hive sees the columns).
- **Resume takes effect with a delay.** An add posted ~2 s after `resume_activations` was entered (attribute_changes) but
  nothing was sent; adds 2+ min after a resume always sent. Wait ~2 min after resuming before testing. (`tdx ps rt
  configuration_versions` showing `queued` is not a reliable indicator: it also shows for long-applied versions.)
- `td_interval(time, '-1h')` is the previous whole hour, not the last 60 minutes: use `'-1h/now'` for monitoring.
- An account IP allowlist blocks RT webhook egress (check `activations.response`); listing entries needs a superuser session.

## Engage
- RT email = Treasure Engage Streaming auth (`engage_out`) + an **always-on campaign** (must be LIVE before activations resume).
  exportJson `{"campaign_type":"email","workspace_id","campaign_id","custom_event_id":null,"recipient":"{{imported.<send col>}}",
  "profile":[{key,value}]}`; content uses `{{ profile.<key> }}`.
- `tdx engage always-on-campaign push` is broken (empty sourceEmailTemplateId → 422): create + PATCH (always_on_campaign.py).
  The PATCH needs `audienceId` and `audienceName`.
- Engage silently skips identical address+subject+body within 24 h: keep `added_at` in the content.
- `tdx engage template push <yaml>` needs `--workspace "<name>"` (or a tdx.json) and `-y` when non-interactive. Quote workspace
  names in YAML (`[TEST] ...` breaks unquoted). **Liquid braces inside HTML comments are parsed too** → 422 "Expected id but found
  comparison": never put them in comments.
