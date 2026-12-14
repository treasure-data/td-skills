# Create a New Journey Version

Create a new draft version of an existing journey and apply changes.

## How versioning works

- `version create` creates a new **draft** on the server, cloned from the current latest. The launched version is preserved.
- `pull` downloads a YAML with ALL versions in the `journeys` array. Each entry has `version`, `state`, and optionally `latest: true`.
- `push` updates one unambiguously changed version, matched to its server identity (`id` or `version_number`). It does not create versions. `latest: true` identifies the active version and can still point to the launched version while a newer draft exists.
- `version push <file> --version N` pushes only the entry with `version_number: N`, even if other entries in the file were edited too (plain `push` refuses that). Use it when you know which version you mean.

You cannot skip `version create`. Without it, there is no draft to edit and you would be changing the launched version.

## Steps

### 1. Create draft on server

```bash
tdx journey version create "<journey-name>" -y
```

### 2. Pull and edit

```bash
tdx journey pull "<journey-name>"
```

The YAML contains a `journeys` array with all versions. Run `tdx journey versions "<journey-name>"` and locate the intended draft by its version number and state. Edit only that entry; do not use `latest: true` to select the draft. Do NOT:

- Add or remove entries in the `journeys` array
- Modify version identity or `latest`; keep `state: draft` during ordinary definition edits
- Rebuild from scratch — make targeted edits only

Refer to the Build Process templates (`templates/step1-criteria.yml`, etc.) for correct YAML syntax when adding or modifying steps, segments, or activations.

### 3. Preview

Call `preview_journey` with the YAML file path. Ask the client to verify the visual flow structure (stage names, branch paths, merge and end points) before pushing.

### 4. Push

```bash
tdx journey version push path/to/journey.yml --version <N> --dry-run   # preview diff for version N only
tdx journey version push path/to/journey.yml --version <N> --yes       # apply to version N
```

This updates version N only. Other versions — including the launched one — and the `latest` flag are untouched. `tdx journey push path/to/journey.yml` works too when the draft is the only version you edited. Do not work around a push error by editing `latest:` or calling the API directly.

### 5. Verify

```bash
tdx journey versions "<journey-name>"
tdx journey version view "<journey-name>" --version <N>
```

The new version remains in **draft** state. If the client requests launch, follow [the launch guide](launch.md) and use `tdx journey launch <name-or-path> --version <N>` for that draft.
