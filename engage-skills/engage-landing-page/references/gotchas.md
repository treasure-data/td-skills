# Engage Landing Page gotchas (observed on live pages)

## Real-time / RT 2.0
- Rows posted to the streaming ingest endpoint (`records.in`, `application/vnd.treasuredata.v1.single+json`) are stored but **don't trigger RT journeys**. The same event sent through the p13n API `/public/{db}/{table}` is stored and triggers in about 7-30 s, including for brand-new profiles.
- p13n API with a public token on the non-public path `/{db}/{table}` returns 403 `{"code":3006,"message":"Invalid token type"}`. Browsers must use `/public/{db}/{table}`.
- p13n headers: `Content-Type` and `Accept: application/vnd.treasuredata.v1+json`, `Authorization: TD1 <write-only key>`, `WP13n-Token: <account>/<instance>/<token>`. The response is `{"offers":{...}}`, one offer per personalization section.
- p13n CORS allows only registered web domains (`http://localhost` → 3007 Invalid or missing Origin). Test the real send from the live LP domain.
- The first p13n call after idle takes about 3-4 s, later calls about 0.3-0.9 s. Keep the submit button disabled while it runs.
- Brand-new submitters: an RT journey with `acceptUnknownProfiles: false` excludes profiles that have no batch data, even with no batch conditions. Add a batch condition (e.g. email not null) and tick "Include profiles with no batch data".
- Activation payloads can't read raw event columns. Each value must be a **single** RT attribute on the trigger key event (`{{single.<attr>}}`), which the trigger event updates before the activation reads it. Attributes fill only from events that arrive after they are created; there is no backfill.
- A public personalization service must be created as public (`POST .../realtime_personalization_services {"name","public":true}`, then a token). Services from `tdx ps push` YAML are private, and this can't be changed later. A new parent segment needs RT 2.0 enabled first.
- The RT activations log appears a few minutes after the send. For RT setup, re-entry and activation details, use `realtime-skills`.

## Ingestion API
- Hosts: `<region>.records.in.treasuredata.com` for us01/eu01/ap01/ap02/ap03. Columns not yet in the table are added on ingest. Create the database (and ideally the table) before the page goes live.
- `time` must be Unix seconds (not ms). Column names should be lowercase snake_case.
- CORS pre-check allows any Origin with `Authorization, Content-Type`.
- Rows show up in queries about 2-3 min after the POST. On a brand-new table the row count and `time` appear first, and queries that name the new columns fail with `COLUMN_NOT_FOUND` for a few more minutes (about 3-4 min after the POST in total). Wait for `tdx describe` to list the columns before checking values.
- A 401 usually means a doubled prefix (`TD1 TD1 <key>`), or a key from another account/region.

## Hosting / packaging
- Static only: no Liquid, no server code, no native forms. Landing Pages and Web Domains may need to be enabled for the account, and the customer must add DNS records.
- A Web Domain needs its DNS records within the verification window (72 h), otherwise it shows Suspended. Fix the records, then `tdx engage domain deploy <domain>`.
- A first publish served within about 10 s; republishing over an existing version has taken about 60-70 s to show. Unpublish/delete can keep serving cached files for a few seconds. The CDN ignores query strings for caching.
- `https://<domain>/<slug>` (no trailing slash) returns 302 to `/<slug>/`; `/<slug>/thankyou` likewise redirects to `/<slug>/thankyou/`.
- `tdx engage landing-page delete` only deletes drafts: unpublish first.
- The LP domain's WAF can return 403 for `<script>` in a query string, so don't put HTML in URL parameters.
- The TD Web SDK stores the full page URL (`td_url`), so never put personal data in query strings.
- Some brand CDNs return 403 to curl and headless Chrome. Bundle or inline images where you can, and add an `onerror` fallback for hotlinked ones.

## tdx
- `tdx engage landing-page push/publish` find the page by the YAML `name:`, not slug or id. If someone renamed it in the UI, push tries to create a new page and fails with 422 "slug has already been taken", and publish by the old name returns NOT_FOUND. `push --dry-run` doesn't catch this: it just plans `action: create`, so treat a `create` plan for a page you expect to exist as a name mismatch. Get the current name from `tdx engage landing-page list --format json`, set `name:`, diff the live files against local (`pull --dir <tmp>`), then push.
- `push` takes `landing-page.yaml`, not a ZIP or an HTML file. Re-pushing replaces the whole draft site, so files generated server-side (e.g. data files uploaded by a workflow) are lost unless they are in `site_dir`.
- `pull` downloads site files only for a **published** page. A draft pulls as configuration only, with an empty `site/`.

## Testing
- Headless Chrome has a minimum window width of about 500 px. `--window-size=390,…` renders at that width and crops, so the page looks like it overflows and `max-width: 480px` media queries don't apply. Screenshot mobile through a 390 px `<iframe>` instead.
- Puppeteer `setViewport({isMobile, hasTouch})` reloads the page and drops form state, so set it before filling.
