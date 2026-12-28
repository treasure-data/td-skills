---
name: engage-landing-page
description: Use when the user wants to build, rebuild, migrate, clone, package, zip, test, push, or publish a Treasure Engage Studio Landing Page (static LP), or asks for a form, survey, sign-up, consent, interest, or lead page that writes to a Treasure Data table or triggers an RT 2.0 real-time journey or email. Also covers SFMC CloudPage / Smart Capture migration, multi-language drop-downs, thank-you pages, `tdx engage landing-page` and `tdx engage domain` commands, and LP gotchas (relative paths, 404 subpages, write-only key, records.in vs p13n endpoint, CORS).
owner: robert.asaka@treasure.ai
tier: 1
classification: product
last-validated: 2026-12-22
known-limitations: |
  Static Landing Pages only. In-app messages (including the in-app "landing page" layout) belong to the engage skill.
  The scripts need python3, zip and Google Chrome or Chromium; test_form.sh mocks fetch, so it never proves a live write.
  Live browser sends were verified on us01 (ingest and p13n) and ap01 (ingest). Other region/mode pairs use the same host pattern but were not tested from an LP.
  Landing Pages and Web Domains must be available on the account; a new domain needs DNS set up before pages can be published.
---

# Engage Studio Landing Pages

Engage Studio Landing Pages host a **static ZIP package** (HTML/CSS/JS/images/fonts) on a custom subdomain at `https://<domain>/<slug>`. There is no page builder, no server code, no Liquid and no native form handling. Forms post to Treasure Data from browser JavaScript using a **write-only API key**. This skill ships a tested starter kit and scripts. Start from them instead of writing a page from scratch.

Not this skill: Engage **in-app messages** (modal, banner, or the in-app "landing page" layout) and email templates/campaigns. Use the `engage` skill for those.

Bundled files (paths relative to this skill folder):
- `assets/starter/` — form page (`index.html`, `style.css`), `config.js` (the only per-account file), `i18n.js` (language table), `form.js` (validation, row building, send, thank-you redirect), `thankyou/index.html`
- `scripts/check_site.py <site_dir>` — package rules check
- `scripts/build_zip.sh <site_dir> <out.zip>` — check + ZIP with `index.html` at the ZIP root
- `scripts/test_form.sh <site_dir> <fill.json> [query]` — headless Chrome submit test with `fetch` mocked (nothing reaches TD)
- `references/gotchas.md` — verified platform behaviour; read it before promising RT behaviour or pushing with tdx

## 1. Pin down the brief

Settle these from the request or context, and ask only for what is missing:
- **Delivery**: a ZIP the user uploads in the Engage UI (default when they mention "upload", "zip" or another TD instance), or `tdx engage landing-page push` into the current account. Never create TD objects (databases, tables, pages, domains) in an account the user said not to touch.
- **Destination**: region (us01/eu01/ap01/ap02/ap03), `database.table`, write-only key (often a placeholder for the user to fill in).
- **Does the submission need to fire a real-time journey/email?** This decides the send mode (section 3).
- **Fields and languages**, and whether this rebuilds an existing page (section 5).

## 2. Build

1. Copy `assets/starter/` to `<workspace>/<project>/site/` (keep sources in the workspace, not in /tmp).
2. Edit `index.html`. Every named control inside `#lp-form` becomes a column: `name` is lowercased and other characters become `_`. Checkboxes → `"true"`/`"false"`, radios → the checked value, multi-selects → comma-joined. Add `data-skip` to keep a control out of the row. Use `required`, `type="email"` and `pattern` for validation, and `data-msg="<i18n key>"` for a translated message.
3. Put all visible text in `i18n.js` (`data-i18n`, `data-i18n-html` for links, `data-i18n-placeholder`). The `<select id="lang">` options must match its language codes. The language comes from `?lang=` or `#lang=`, then the browser language, then `default_lang`. The thank-you page text is the `ty.*` keys; `form.js` passes `?lang=` to it.
4. Fill `config.js`: `mode`, `region`, `database`, `table`, `write_key` (the key only; `form.js` adds `TD1 ` and also strips one that was pasted in), `p13n_token` for p13n mode, `form_id`.
5. Every row also gets `time` and `submitted_date` (Unix seconds), `form_id`, `language`, `utm_*`/`cid` from the URL, `page_url` and `referrer`. Email is lowercased so it works as an RT stitching key. Rename or add columns in `buildRecord()` if the user names specific ones.

Keep these package rules (`check_site.py` checks them):
- `index.html` at the ZIP root. Each extra page is a **folder with its own `index.html`** (`thankyou/index.html`). A folder URL without one returns 404.
- **Relative paths only** (`style.css`, `../style.css`). `/style.css` resolves to the domain root, not the slug. External `https://` URLs are fine. `http://` assets are mixed content.
- The published URL may be `/slug` with no trailing slash, so build navigation with code (see `thankYouUrl()` in `form.js`) rather than `href="thankyou/"`.
- Limits: 1,000 files, 20 MB per file, 100 MB total. Allowed types: HTML, CSS, JS, JSON, text, XML, web manifest, common image and font files.
- Use only a write-only key. It is visible in the page source.

## 3. Choose the send mode

| `mode` | Endpoint | Stores row | Fires RT 2.0 journeys | Needs |
|---|---|---|---|---|
| `ingest` | `https://<region>.records.in.treasuredata.com/<db>/<table>` | yes | **no** | write-only key |
| `p13n` | `https://<region>.p13n.in.treasuredata.com/public/<db>/<table>` | yes | **yes** (seconds) | write-only key + public personalization token (`WP13n-Token`) of an RT-enabled parent segment whose event table is `<db>.<table>` |

If the user wants a real-time email or trigger, use `p13n` and tell them what it needs. Rows sent to `records.in` are stored, but RT journeys don't fire; the same event sent through p13n fires in seconds. If they insist on `ingest` "for RT", say so plainly before handing over.

For a real-time email, also tell them that the activation payload can't read raw form columns. Every value the email uses (e.g. `{{single.<attr>}}`) must be an RT **single attribute** on the trigger key event, and attributes fill only from events that arrive after they are created. See `references/gotchas.md`. For the RT side itself (key event, attributes, public personalization service and token, journey), use the `realtime-skills` skills (`rt-config-events`, `rt-config-attributes`, `rt-personalization`, `rt-journey-create`).

## 4. Test before handing over

1. `python3 -I scripts/check_site.py <site>`. Fix every ERROR and explain any WARN you leave (a placeholder key is a normal WARN).
2. Copy the site, put a dummy key in the copy, then run `scripts/test_form.sh <copy> fill.json "lang=<code>&utm_source=test"`. `fill.json` maps control id/name → value (`true`/`false` for checkboxes). Check:
   - the empty submit is blocked
   - the POST URL and headers are right for the mode
   - the row has every expected column
   - the page lands on `/slug/thankyou/`

   Run it once per mode or language you changed.
3. Screenshot desktop and mobile with headless Chrome (`--headless=new --screenshot --window-size=1280,2200`) from a local `python3 -I -m http.server --directory <dir-containing-slug-folder>`. For mobile, screenshot a wrapper page holding `<iframe src="slug/?lang=<code>" width="390">`. Headless Chrome won't go below about 500 px, so `--window-size=390,…` shows false overflow. Look at the images, including the thank-you page in each language.
4. Tell the user that `?dryrun=1` on the live URL validates and logs the row without writing.

The browser's CORS pre-check request writes nothing, so it is a safe way to confirm the endpoint accepts the page's headers:
`curl -s -o /dev/null -D - -X OPTIONS <url> -H "Origin: https://<lp-domain>" -H "Access-Control-Request-Method: POST" -H "Access-Control-Request-Headers: authorization,content-type"`, where `<url>` is the full send URL from the table above (for p13n, include `/public/`). For p13n, CORS allows only registered domains, so localhost fails by design.

## 5. Rebuilding an existing page (migration, e.g. SFMC CloudPage)

Use this when the user or their client owns the page and is moving it to Engage. For a third-party page, confirm the user has the right to reuse it.
1. Fetch the HTML with a browser User-Agent and screenshot the live page as the visual reference.
2. Keep the original markup and CSS (that is what makes it "exactly the same"), the field names and the translation tables. Remove platform code: SFMC Smart Capture loaders, AMPscript (`%%[ ]%%`, `<ctrl:eval>`), tracking tags. Fix malformed meta tags, but keep the layout.
3. Download images into the package or inline small ones as `data:` URIs. Some brand CDNs return 403 to scripts. Then keep the remote `https://` URL, add an `onerror` fallback, and tell the user.
4. Rebuild the original's submit behaviour (validation messages, "Others" toggles, redirect to a thank-you page) in JS, reusing the `form.js` patterns.
5. Compare your screenshot with the reference at the same width, and list every difference you chose to make (bug fixes, extra columns, filled UTMs).

## 6. Deliver

**ZIP for manual upload**: run `scripts/build_zip.sh <site> <project>/dist/<name>.zip`, then copy it to `~/Downloads` if asked (don't overwrite an existing file without checking). Steps for the user in Engage Studio → Landing Pages: create a draft, upload the ZIP, wait for file verification, publish.

**tdx into the current account** (needs an active Web Domain attached to the workspace; check with `tdx engage domain list` and `tdx engage domain show <domain>`). If there isn't one, `tdx engage domain create --domain-name <domain>` prints DNS records the customer must add, then `tdx engage domain attach <domain> --workspace "<ws>"`. Confirm both with the user first; creating a domain is account-wide.
```
tdx engage landing-page pull "<name>" --workspace "<ws>" --dry-run           # start from an existing published page
tdx engage landing-page init "<name>" --domain <domain> --workspace "<ws>"   # landing-page.yaml + tdx.json + site/
tdx engage landing-page validate landing-page.yaml
tdx engage landing-page push landing-page.yaml --workspace "<ws>" --dry-run
tdx engage landing-page push landing-page.yaml --workspace "<ws>" --yes        # draft only
tdx engage landing-page publish "<name>" --workspace "<ws>"                     # goes public
```
`landing-page.yaml` keys: `type: landing_page`, `name`, optional `description`/`slug` (lowercase, `/`-separated), `domain: ref:<domain>`, `site_dir`. Confirm before `publish`, `unpublish`, `delete` and domain changes. They are public-facing, and slugs on a shared domain are unique across workspaces.

## Handover message

Report:
- the ZIP path or the live URL
- the send mode and why
- the full column list
- what the user must fill in (`write_key`, `p13n_token`) and where
- the setup they still need in TD (database/table, RT key event on the table, single attributes for the email payload, public personalization token, journey)
- the test results
- any differences from the brief or the original page

## Example

**Input:** "Make a 3-language event sign-up page that lands in `events.signups` and sends a confirmation email in real time. I'll upload it myself to the client's us01 account."
**Do:**
1. Copy the starter and add the event fields.
2. Fill `i18n.js` with the three languages.
3. Set `mode: "p13n"` and `region: "us01"`, and leave `write_key` and `p13n_token` as placeholders.
4. Run the check and the harness in both languages.
5. Run `build_zip.sh`.
**Reply:** give the ZIP path and the columns. Say that p13n mode needs an RT-enabled parent segment with `events.signups` as its event table plus a public personalization token. Explain that `records.in` would store rows without triggering the journey. List the placeholders to fill in.
