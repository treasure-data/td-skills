# In-App Message YAML Reference

Use `tdx engage in-app-message pull → edit → validate → push` for content work. This resource is separate from email templates, one-off campaigns, and always-on campaigns. Do not apply the email `editor_type: grapesjs` or `ref:Name` conventions here.

## YAML Definition

```yaml
type: in_app_message
id: 11111111-2222-4333-8444-555555555555  # Retain the server ID from pull when editing
name: Welcome offer
message_type: modal
workspace: aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee  # Workspace UUID pinned by pull
description: Welcome offer for returning visitors
priority: 1
parent_segment:
  id: "12345"
  name: Customer profiles
personalization:
  id: 66666666-7777-4888-8999-000000000000
  name: Welcome section
html_file: content.html
beefree_json_file: content.beefree.json
```

The example references an existing, synchronized HTML/Beefree export; it is not a recipe for generating a Beefree design. Use real pulled IDs and names, not the placeholders above.

| Field | Required | Meaning |
|---|---|---|
| `type` | Yes | Exactly `in_app_message` |
| `id` | No | Server UUID retained by pull; preserve it when editing the same message |
| `name` | Yes | Nonblank display name, at most 100 characters |
| `message_type` | Yes | `modal`, `banner`, or `lp`; cannot change to or from `lp`; confirm workspace support for banner/landing-page messages |
| `workspace` | No | Name/UUID context; pull pins the workspace UUID to avoid same-name ambiguity. An explicit `--workspace` must resolve to that same workspace |
| `description` | No | String up to 1,000 characters, or `null` |
| `priority` | No | Integer or `null` |
| `parent_segment` | No | Object with `id` and/or `name`, or `null`; preserve both exact values from pull |
| `personalization` | No | Object with `id` and/or `name`, or `null`; preserve the exact personalization ID and section name from pull |
| `html_file` | No | Companion HTML path relative to the YAML file, or `null` |
| `beefree_json_file` | No | Companion Beefree JSON object file path relative to the YAML file, or `null` |
| `appearance` | No | Inline YAML object or `null`, not a file reference; preserve the server's exact keys/values |
| `lp_url` | No | Landing-page URL or `null`; use a valid HTTPS URL when provided |

References preserve values, not name lookups: `parent_segment.name` and `personalization.name` do not resolve IDs. Do not replace them with `ref:` strings. Omit fields you are not changing; use `null` only when intentionally clearing a nullable value. An incomplete DRAFT definition is valid; missing launch prerequisites are checked by `launch --dry-run`.

The schema is strict. Do not add `status`, lifecycle instructions, timestamps, server response fields, `editor_type`, or email-only `variables` to YAML. Delivery state is managed by separate commands, never by push.

For an external landing page, a definition can use `message_type: lp` with `lp_url: https://example.com/welcome` instead of designed HTML/JSON content. Draft validity alone does not establish feature availability or launch readiness.

## Pull, Edit, Validate, Push

```bash
# Discover scope and current state before changing anything.
tdx engage in-app-message list --workspace "Marketing Team"
tdx engage in-app-message show "Welcome offer" --workspace "Marketing Team" --full --json

# Preview the local export, then pull within the approved local-write scope.
tdx engage in-app-message pull "Marketing Team" --name "Welcome offer" --dir ./in-app-messages --dry-run
tdx engage in-app-message pull "Marketing Team" --name "Welcome offer" --dir ./in-app-messages -y
```

Pull accepts `[workspace]`, `--workspace`, `--name`, `--dir`, `-y`/`--yes`, and `--dry-run`. Use one unambiguous workspace selection. Keep the generated YAML and companion files together; pull preserves the server ID and available content, associations, and appearance. The YAML's `workspace` is pinned to the workspace UUID, not its potentially ambiguous display name.

Default export layout (safe names include UUIDs; use the exact paths reported by pull):

```text
in-app-messages/<safe-workspace>--<workspace-uuid>/
  <safe-message>--<message-uuid>.yaml
  <safe-message>--<message-uuid>.html  # When HTML content exists
  <safe-message>--<message-uuid>.json  # When Beefree content exists
```

`--dir` selects a different destination root. Re-pulling into the same export directory reuses an existing YAML by message/workspace UUID, even after a display-name change; the filename may keep the old name. Do not add another YAML for the same ID. Ambiguous local identities or conflicting workspace ownership stop the pull. Existing definitions without a message ID also stop the pull; keep new, unpushed definitions in a separate directory. Do not rename companion files without also updating their YAML paths.

Edit only the intended message. For editor-managed content, keep **HTML and Beefree JSON synchronized from the same valid design/export**. Never fabricate valid Beefree JSON from HTML, replace the design with `{}`, or keep stale JSON after an HTML-only edit of editor-managed content. If you only have new HTML for such content, request the matching Beefree export or edit/export through the Engage editor before pushing. For AI-created or AI-updated popups, see **AI-Managed Popups** below. Metadata-only edits do not require regenerating unchanged content.

```bash
# Substitute the actual pulled YAML path. Both commands also accept a directory.
tdx engage in-app-message validate path/to/message.yaml
tdx engage in-app-message push path/to/message.yaml --workspace "Marketing Team" --dry-run

# Only after reviewing the target/diff and obtaining content-push approval:
tdx engage in-app-message push path/to/message.yaml --workspace "Marketing Team" -y

# Read back; compare persisted content, associations, appearance, and status.
tdx engage in-app-message show "Welcome offer" --workspace "Marketing Team" --full --json
```

- `validate [target]` is offline and accepts a YAML file or directory. It checks local definitions/content, not server acceptance, visual fidelity, or launch readiness.
- `push [target]` accepts a YAML file or directory, `--workspace`, `-y`/`--yes`, and `--dry-run`. For a directory, inspect every planned create/update before approval.
- All `--dry-run` operations may read remote state with GET requests, but never mutate remote resources. A push dry-run is not a server-side write/validation request.
- Push only creates DRAFT messages or updates DRAFT/PAUSED messages. It does not implicitly launch, pause, or delete; do not interpret a successful push as live delivery.
- Target matching uses `id` when provided. Without it, an exact match on trimmed `name` within the workspace updates the existing message; no match creates a DRAFT, and duplicate names are rejected. Inspect the dry-run action — changing the name alone does not guarantee a new resource.
- Preserve the pulled message `id` and workspace UUID for updates. Cross-workspace push is forbidden. Do not remove IDs or change the workspace to work around a missing/locked target; review the planned operation instead.
- `appearance` can be accepted but ignored by the server, depending on workspace availability. Compare a subsequent `show` or pull into a separate review directory; warn about any missing/changed appearance and do not claim it was applied. Check the actual content editor/rendering as well as JSON round-trip results.

## AI-Managed Popups

Use this section when an AI creates or updates a popup's HTML. The stored Beefree JSON then no longer describes the delivered design.

- **Mark the description.** Start `description` with this line, then keep any existing text. The field allows 1,000 characters:

  `AIで作成・更新済み。ビジュアルエディターで編集・保存しない`

- **Do not edit or save in the visual editor.** Saving there rebuilds the HTML from the stored Beefree JSON. That overwrites the AI-made HTML and can change the delivered design. If the popup needs a visual-editor change, ask the user first; that is a separate workflow.
- **Update HTML and keep the stored JSON as the base.** Change `html_file`, and keep `beefree_json_file` in the YAML. Its file must match the stored design, which `pull` exports. Change the JSON only for a deliberate edit that keeps its structure and mirrors the HTML change, such as one link value. Do not write or regenerate Beefree JSON from HTML. Do not set `beefree_json_file` to `null`, which clears the stored design.
- **Create with HTML and a placeholder JSON.** A new popup has no stored design, and `launch` requires a non-empty Beefree JSON object. Add `beefree_json_file` pointing to the placeholder in **Placeholder JSON** below, and keep the marker.
- **Verify before reporting.** Compare the local JSON file with the stored design from `show --full --json`. Run `push --dry-run` and check that the `beefreeJson` payload is that same design, apart from any intended edit. After the push, read back with `show --full --json` and confirm the marker, the HTML, and the JSON.
- The LIVE rules still apply. Pause first, update while PAUSED, and relaunch only after separate approval.

### Placeholder JSON

Use this file only for a new popup that has no stored Beefree JSON. Save it beside the YAML as `placeholder.json`, and set `beefree_json_file: placeholder.json`:

```json
{
  "page": {
    "body": { "container": {}, "content": {}, "type": "mailup-bee-page-properties", "webFonts": [] },
    "description": "",
    "rows": [],
    "template": { "name": "template-base", "type": "basic", "version": "2.0.0" },
    "title": ""
  },
  "comments": {}
}
```

- It is a placeholder, not a design. It has no rows, so the visual editor opens an empty page. Never generate it from HTML, and never copy it over a popup that already has a stored design.
- The HTML must be non-empty. The placeholder does not replace missing HTML.
- The local readiness check accepts it. The server has not been tested with it in this workflow; read back the DRAFT before relying on it.

## LIVE Editing and Delivery Approval

LIVE messages are locked. Do not retry content edits against LIVE or silently duplicate/delete a message to bypass the lock.

1. Run `show` and confirm the exact workspace/message and current delivery state.
2. Run the pause dry-run below. Explain that pausing removes the message's personalization from CDP and stops live delivery. Obtain explicit user approval for this exact pause before applying it.
3. Only then execute the approved pause, verify PAUSED, and perform the reviewed content update/push.
4. Leave it PAUSED unless the user separately approves launching after the launch dry-run and its scope/impact explanation.

```bash
# Read-only preview; no delivery-state change.
tdx engage in-app-message pause "Welcome offer" --workspace "Marketing Team" --dry-run

# Only after explicit pause approval:
tdx engage in-app-message pause "Welcome offer" --workspace "Marketing Team" -y

# After the approved content update/push, preview launch separately.
tdx engage in-app-message launch "Welcome offer" --workspace "Marketing Team" --dry-run

# Only after explicit launch approval; matching users may receive the message.
tdx engage in-app-message launch "Welcome offer" --workspace "Marketing Team" -y
```

A successful launch dry-run checks prerequisites; it does not prove actual rendering or delivery. Report the target, prerequisites, audience/personalization associations, and expected delivery effect before asking for approval. Never apply `-y` based on the skill's template/campaign push automation or treat a prior edit/push/pause approval as launch approval.

## Other Commands

The existing verbs remain available alongside pull/validate/push. Use `--help` for field-level flags; prefer YAML for repeatable content edits.

| Verb | Purpose / constraint |
|---|---|
| `list` | Discover messages in the selected workspace |
| `show <name-or-id>` | Read details and current delivery state |
| `create` | Create a DRAFT using field-level options |
| `update <name-or-id>` | Update DRAFT/PAUSED fields; never bypass LIVE locking |
| `launch <name-or-id>` | Start/resume delivery only after dry-run, scope explanation, and explicit approval |
| `pause <name-or-id>` | Stop LIVE delivery only after dry-run, impact explanation, and explicit approval |
| `duplicate <name-or-id>` | Create a new DRAFT copy; obtain approval for the new resource |
| `delete <name-or-id>` | Delete only a DRAFT; preview with `--dry-run` and obtain explicit deletion approval |

## Troubleshooting

| Symptom | Action |
|---|---|
| Unknown YAML key | Keep only the fields above; server metadata and delivery state are not writable YAML |
| File/JSON validation failure | Resolve paths relative to YAML; provide a JSON object exported from the actual design |
| HTML preview looks right but editor differs | Stop: HTML and Beefree JSON may be out of sync; obtain a synchronized export |
| LIVE update/push rejected | Use the explicit pause → approved content change → separately approved launch workflow |
| Draft validates but launch dry-run fails | Supply the reported launch prerequisites; do not bypass them or auto-launch |
| Parent segment/personalization mismatch | Preserve exact ID-name pairs; names are not resolved automatically |
| Appearance missing after push | Server may ignore it; report the round-trip mismatch and verify workspace support |
| Banner/landing page rejected or unavailable | Confirm workspace support; do not assume every account supports these types |

When reporting completion, identify the local YAML path, exact workspace/message, create/update outcome, observed delivery state, round-trip limitations, and any next approval required. Do not report a pushed DRAFT/PAUSED message as launched.
