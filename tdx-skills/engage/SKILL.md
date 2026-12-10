---
name: engage
description: Manage Treasure Engage email templates, campaigns, in-app messages, workspaces, and DAM media using `tdx engage` commands. Use when creating, editing, previewing, validating, or deploying email templates, email/push campaigns, or in-app messages (modal, banner, landing page), managing workspaces, or locating Engage media assets — even for "create an email", "build an HTML email", or "edit an in-app message". Use YAML with companion HTML; preserve synchronized Beefree JSON for in-app content.
---

# tdx Engage

## First: What Are You Building?

| User says... | Write this | Reference to read first |
|---|---|---|
| "create an email template", "build an email" | `type: template` YAML + HTML | `references/template-yaml.md` |
| "create a campaign", "set up an email send" | `type: campaign` YAML + HTML | `references/campaign-yaml.md` |
| "edit an in-app message", "create an in-app modal/banner/landing-page message" | `type: in_app_message` YAML + synchronized HTML and Beefree JSON when using designed content | `references/in-app-message-yaml.md` |
| "copy", "duplicate", or "clone" an existing template or campaign | Nothing new. Read **Copying Existing Content** first | — |

Use a **YAML definition**, not raw HTML, as the push target. For email templates/campaigns, write YAML + HTML together. For in-app messages, preserve the pulled YAML and companion HTML + Beefree JSON; an external landing page can use `lp_url` instead. Read the in-app reference before editing — the email `grapesjs` workflow does not apply.

## Validation and Push Scope

For email templates/campaigns, execute validate → fix errors → push `--dry-run` → push `--yes` within the user's approved scope. Resolve the intended workspace before pushing; ask if it is ambiguous.

For in-app messages, follow **In-App Message Workflow** below instead of automatically pushing. Approval to edit or push content is not approval to launch or pause. Before either lifecycle action, run its `--dry-run`, explain the exact workspace/message and delivery impact, and obtain explicit user approval. `--yes` only skips the CLI prompt; it is not user approval.

For popups that an AI created or updated, follow **AI-Managed Popups** in the in-app reference. Those popups are updated through HTML, with the stored Beefree JSON kept as the base, and must not be edited or saved in the visual editor. This rule overrides the synchronized-JSON rule for them.

## Commands

```bash
# Workspace
tdx engage workspaces
tdx engage workspace show "Name" --full --json  # Shows applicable parent segments
tdx engage workspace use "Name"

# Templates — YAML-based workflow
tdx engage template pull "Workspace" --yes      # Pull to YAML+HTML
tdx engage template validate path/to.yaml       # Local schema check
tdx engage template push path/to.yaml --dry-run # API validation
tdx engage template push path/to.yaml --yes     # Push

# Campaigns — YAML-based workflow
tdx engage campaign pull "Workspace" --yes
tdx engage campaign validate path/to.yaml
tdx engage campaign push path/to.yaml --dry-run
tdx engage campaign push path/to.yaml --yes
tdx engage campaign launch "Name"
tdx engage campaign pause "Name"

# In-app messages — content workflow; push never changes delivery state
tdx engage in-app-message list --workspace "Workspace"
tdx engage in-app-message show "Name" --workspace "Workspace" --json
tdx engage in-app-message pull "Workspace" --name "Name" --dir ./in-app-messages --dry-run
tdx engage in-app-message pull "Workspace" --name "Name" --dir ./in-app-messages -y
tdx engage in-app-message validate path/to/in-app-message.yaml  # Offline; file or directory
tdx engage in-app-message push path/to/in-app-message.yaml --workspace "Workspace" --dry-run
# After content-push approval, repeat the push with -y instead of --dry-run.

# Discovery
tdx engage templates                            # List templates
tdx engage campaigns                            # List campaigns
tdx delivery senders --workspace "Name"          # List email senders
```

## DAM Media Discovery

Use DAM listing before selecting image assets for Engage content. Filter server-side instead of fetching an unbounded directory.

```bash
# List a directory or find a recent matching image
# Use --sort=-updatedAt when the sort value begins with a hyphen.
tdx engage media ls campaigns/images --name hero --node-type media_file --date-range last_30_days --sort=-updatedAt

# Page through files uploaded by a specific user
# --limit is global and must be between 1 and 100.
tdx engage media ls --uploaded-by "Admin User" --limit 20 --offset 20 --json
```

| Option | Accepted values / behavior |
|---|---|
| `--name <text>` | Case-insensitive partial name match. |
| `--node-type <type>` | `media_file` or `media_folder`. |
| `--uploaded-by <name>` | Case-insensitive uploader match; returns files only. |
| `--date-range <range>` | `last_7_days`, `last_30_days`, or `all`. |
| `--sort <order>` | `updatedAt`, `-updatedAt`, `name`, or `-name`. |
| `--limit <number>` | Global option; integer from 1 through 100. |
| `--offset <number>` | Non-negative number of matching items to skip. |

JSON and JSONL output preserve the API pagination metadata and navigation links with the listed directory data.

## Workspace Discovery

```bash
tdx engage workspace show "Marketing Team" --full --json
```

The `applicableParentSegments` field tells you which parent segments (and therefore which audience attributes) are available:

```bash
tdx ps desc <parent_segment> -o   # Output columns + non-null rates
```

Non-null rates matter because they determine whether template variables need `default_value` — see the template workflow below.

## Template Workflow

Read `references/template-yaml.md` before writing template YAML.

### 1. Check parent segment attributes

```bash
tdx ps desc <parent_segment> -o
```

This shows output columns and non-null rates. You need this to write correct `variables`.

### 2. Write YAML + HTML

```
my-template.yaml    # type: template
my-template.html    # HTML content
```

For new HTML you write, always set `editor_type: grapesjs`. The `beefree` editor uses a proprietary JSON format that can't be generated from HTML — `grapesjs` works directly with the HTML you write. Copies keep their source editor type; see **Copying Existing Content**.

**Variables:** every `{{profile.<name>}}` in HTML or subject needs a `variables` entry.

- `preview_value`: set to the Liquid tag itself (`"{{profile.first_name}}"`)
- `default_value`: set this when the attribute's non-null rate is below 100% — without it, recipients with null values see blank text
- `{{sender.email}}` is special (comes from workspace sender, not parent segment) and doesn't need a variable entry

### 3. Validate, preview, push

Execute these yourself immediately after writing the files — don't ask the user to run them:

```bash
tdx engage template validate path/to/template.yaml
tdx engage template push path/to/template.yaml --dry-run
```

Use `preview_engage_template` (with `file_path` for local YAML, or template name after push) to visually check the email. Then push:

```bash
tdx engage template push path/to/template.yaml --yes
```

## Campaign Workflow

Read `references/campaign-yaml.md` before writing campaign YAML.

### 1. Discover workspace, segments, and sender

```bash
tdx engage workspace show "Workspace" --full --json
tdx sg pull "parent_segment_name" --yes
tdx sg list "[1] Segments" -r
tdx delivery senders --workspace "Workspace"     # Note sender id
```

### 2. Create template (if needed)

A campaign references a template by name. Check existing templates:

```bash
tdx engage templates
```

If you need a new template rather than reusing an existing one, create it using the **Template Workflow** above (write YAML+HTML → validate → preview → push). The template must exist on the server before the campaign can reference it.

### 3. Write campaign YAML

Read `references/campaign-yaml.md` first. The schema has non-obvious nesting — common mistakes:
- `template`, `subject`, `html_file`, `variables` go inside `email:`, not top level
- `connector.email_sender_id`, not `from_email` / `from_name`
- `utm.source`, not `utm_source`
- `ref:` prefix required on `template`, `audience`, `segment`
- `email.template` must be `ref:` + the exact template name on the server

### 4. Validate, preview, push

Execute these yourself immediately — don't ask the user to run them:

```bash
tdx engage campaign validate path/to/campaign.yaml
tdx engage campaign push path/to/campaign.yaml --dry-run
```

Use `preview_engage_campaign` for visual preview. Then push:

```bash
tdx engage campaign push path/to/campaign.yaml --yes
```

## Copying Existing Content

Use this when the user wants a copy of an existing template or campaign, not new HTML.

A pull followed by a push copies the HTML and metadata, but not the Beefree visual design. A copied `beefree` template opens with an empty content editor even though its preview renders. Don't report a YAML copy as a faithful copy.

| Goal | Path |
|---|---|
| Duplicate a campaign in the same workspace | `tdx engage campaign duplicate "Name" --workspace "Workspace"` |
| Duplicate a template in the same workspace | The Duplicate action in the Engage UI (there is no `tdx` command) |
| Copy a template or campaign to another workspace | YAML pull → push only. Tell the user the Beefree design isn't carried over, and ask before pushing |

Rules for YAML copies:
- Keep the source `editor_type`. Switching a copy to `grapesjs` changes how the design is edited, so offer it as an option and get approval first.
- `email_sender_id` is workspace-specific, so a copy may not point at a valid sender in the destination. Check `connector.email_sender_id` for the destination workspace (`tdx delivery senders --workspace "Name"`) before launch.
- Check the copy in the content editor, not only the preview.

## In-App Message Workflow

Read [In-App Message YAML Reference](references/in-app-message-yaml.md) before creating or editing an in-app message. Use `pull → edit → validate → push --dry-run → approved push` for content changes; `create`/`update` remain available for explicit field-level operations.

1. Discover the exact workspace/message with `list` and `show`, then pull it to YAML and companion files. Keep the pulled message `id`, pinned workspace UUID, and exact `parent_segment` / `personalization` ID-name pairs; these are not `ref:` lookups.
2. For editor-managed content, keep HTML and Beefree JSON synchronized from the same valid design. Do not invent a Beefree design from HTML or push an HTML-only edit of editor-managed content with stale JSON. If a matching design/export is unavailable, stop and request it or use the Engage editor. For AI-created or AI-updated popups, follow **AI-Managed Popups** instead. To locate modules or change a URL in a popup, read [Beefree Popup Structure](references/beefree-popup-structure.md) first.
3. Run offline `validate` on the YAML file or directory, then `push --dry-run` with an explicit workspace. Draft validation does not prove launch readiness, design fidelity, or server support.
4. Review the create/update target and diff with the user. Push only within the approved content scope. Push creates a **DRAFT** or updates a **DRAFT/PAUSED** message; it never implicitly launches, pauses, or deletes.
5. Read back with `show --full --json` or pull to a separate review directory. Verify content, associations, and appearance before reporting success. Appearance may be accepted but ignored by the server; report any round-trip mismatch. Confirm banner/landing-page availability for the workspace instead of assuming support.

**LIVE content is locked.** Do not work around a rejected push. Explain that pausing removes the message's personalization from CDP and stops live delivery, run `pause --dry-run`, and obtain explicit approval before pausing. Then update/push while PAUSED. Resuming delivery requires a separate `launch --dry-run`, scope/impact explanation, and explicit launch approval — never automatically relaunch after editing.

## Personalization

Liquid merge tags reference parent segment output columns:

```
{{profile.first_name}}         # Parent segment attribute
{{profile.customer_segment}}
{{sender.email}}               # Special: workspace email sender
```

```html
{% if profile.customer_segment == 'Gold' %}
  <p>Exclusive Gold member offer!</p>
{% endif %}
```

Check available attributes: `tdx ps desc <parent_segment> -o`

## Troubleshooting

| Symptom | Fix |
|---------|-----|
| HTML created but can't push | Write a YAML definition — `type: template`, `type: campaign`, or `type: in_app_message`; in-app designed content also needs synchronized Beefree JSON |
| Blank merge tag in sent email | Attribute has nulls — add `default_value` to the variable |
| `ref:` template not found | Template must exist on server first. `tdx engage templates` to check |
| Segment not found | Try full path: `ref:[1] Segments/Behavioral/Name` |
| `ref:` prefix missing | `template`, `audience`, `segment` fields require `ref:Name` format |
| Copied template's content editor is empty | YAML copies drop the Beefree design. See **Copying Existing Content** |

## Related Skills

- **segment** — Child segments used as campaign targets
- **parent-segment** — Parent segments that provide audience attributes
- **connector-config** — Activation connectors
- **journey** — Multi-step customer journeys

## Resources

- [Template YAML reference](references/template-yaml.md)
- [Campaign YAML reference](references/campaign-yaml.md)
- [In-app message YAML reference](references/in-app-message-yaml.md)
- [Beefree popup structure](references/beefree-popup-structure.md)
