# Beefree Popup Structure (In-App Modal Content)

Use this reference when reading or editing the `beefree_json_file` and `html_file` of an in-app message. It is self-contained: do not fetch external samples or templates. Structure was observed in a public Beefree v3 popup sample and in tdx tests on 2026-12-10. Re-check it against the Engage editor export if module types change.

## Pair Rule

- **Beefree JSON** is the editor design. Its root has `page` and `comments`.
- **HTML** is the rendered output of the same design.
- For editor-managed popups, edit both together or leave both unchanged. A change to one alone makes the editor and the delivered content disagree.
- For AI-created or AI-updated popups, HTML is the delivered source. Update HTML and keep the stored JSON as the base. Change the JSON only for a deliberate edit that keeps its structure and mirrors the HTML change, such as one link value. Do not open or save such a popup in the visual editor. See **AI-Managed Popups** in the in-app reference.
- Never create or repair Beefree JSON from HTML. Request a matching editor export instead. The only exception is the empty placeholder in the in-app reference, which is not derived from HTML.

## JSON Shape

```json
{
  "page": {
    "body": { "container": {}, "content": {}, "type": "mailup-bee-page-properties", "webFonts": [] },
    "description": "",
    "rows": [
      {
        "type": "one-column-empty",
        "uuid": "<row-uuid>",
        "container": {},
        "content": {},
        "empty": false,
        "locked": false,
        "synced": false,
        "columns": [
          {
            "uuid": "<column-uuid>",
            "grid-columns": 12,
            "style": {},
            "mobileStyle": {},
            "modules": [
              {
                "type": "<module-type>",
                "uuid": "<module-uuid>",
                "locked": false,
                "descriptor": {}
              }
            ]
          }
        ]
      }
    ],
    "template": { "name": "template-base", "type": "basic", "version": "2.0.0" },
    "title": ""
  },
  "comments": {}
}
```

Values above are placeholders. Row `type` is `one-column-empty` or `two-columns-empty`; a two-column row uses `grid-columns: 6` for each column. Keep every key you do not intend to change, including `uuid`, `locked`, `synced`, `empty`, and style blocks.

## Module Types Observed

| `type` | Descriptor keys | Content |
|---|---|---|
| `mailup-bee-newsletter-modules-image` | `image`, `style`, `computedStyle` | `image.src`, `image.href`, `image.alt`, `image.width`, `image.height` |
| `mailup-bee-newsletter-modules-heading` | `heading`, `style`, `computedStyle` | `heading.text` (plain text or an HTML fragment), `heading.title` (for example `h1`) |
| `mailup-bee-newsletter-modules-paragraph` | `paragraph`, `style`, `mobileStyle`, `computedStyle` | `paragraph.html` (HTML fragment) |
| `mailup-bee-newsletter-modules-text` | `text`, `style`, `computedStyle` | `text.html` (HTML fragment); keep its existing style/computedStyle fields |
| `mailup-bee-newsletter-modules-button` | `button`, `style`, `mobileStyle`, `computedStyle` | `button.label` (HTML fragment), `button.target` |

Observed variants:
- `heading.text` can contain nested markup such as `<span>` elements; preserve that markup and its attributes rather than treating the value as plain text.
- Both `paragraph.html` and `text.html` were observed. Use the actual module type and descriptor; do not convert one form into the other. This list describes observed forms, not a complete schema.
- A button created in the editor carries `button.href`. The sample's button had no `href` key. Check the actual JSON before editing a link.
- The popup HTML wraps each button in `<a class="bee-popup-button-content" href="…" target="_self">`.
- Image links live in `image.href`. The sample had an empty value. Confirm how the HTML renders a non-empty link before editing it.

## Locating a Target

- Walk `page.rows[].columns[].modules[]`. Do not address modules by fixed array index.
- Match on `type` plus content (for example, a button whose label is "Learn More", or an image whose `src` is the one you intend to change).
- If more than one module matches, stop and ask which one to change. Do not replace all matches.
- Preserve the module order, `uuid` values, and any key you did not intend to change.

## Link-Only Edit Checklist

Use this for a URL change in an existing design. Layout and text changes are not covered by this checklist.

1. Confirm the message's status. A LIVE message cannot be updated; copy it first with `duplicate`, then edit the copy (see the in-app reference).
2. Identify the JSON leaf and the HTML attribute that carry the same URL. Both must change.
3. In HTML, the old attribute value must occur exactly the expected number of times. Replace only that occurrence.
4. In JSON, exactly one leaf value must differ. The key set, array sizes, and every other value must match the original.
5. Push the copy as a DRAFT only after steps 3 and 4 pass, then read it back with `show --full --json`.
6. Confirm the original message's attributes are unchanged and the copy is still DRAFT.

## Out of Scope

- Adding, removing, or moving modules, or changing layout, colors, fonts, or copy beyond a single value. For editor-managed popups, make those changes in the Beefree editor and export both files again. For AI-created or AI-updated popups, see **AI-Managed Popups**.
- Replacing images. The image `src` is a remote URL. Confirm it is reachable and owned by the team before pushing.

## Provenance

Structure derived on 2026-12-10 from a public Beefree v3 popup sample and from a tdx copy-and-edit test in a test workspace. No sample text, images, or URLs are included here.
