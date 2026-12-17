# Launch a Draft Journey

Launch only when the client requests it. Follow Studio's Ask/Auto approval mode before using `-y` to skip the CLI prompt. Launching cannot be undone and starts processing matching profiles. Keep ordinary creation and definition changes in draft.

## Launch an existing single-version draft

Resolve the intended parent segment and journey. Optionally inspect the draft with `tdx journey view "Onboarding Journey"`, then preview and launch:

```bash
tdx journey launch "Onboarding Journey" --dry-run
tdx journey launch "Onboarding Journey" -y
```

Review the stages, activations, and any active version being replaced in the preview before launching. The CLI automatically reads the selected version back and verifies it before reporting success.

## Create and launch a new journey

Author the journey YAML with `state: draft`. Validate and push the file to create the draft, then preview and launch it separately:

```bash
tdx journey validate path/to/onboarding.journey.yml
tdx journey push path/to/onboarding.journey.yml -y
tdx journey launch "Onboarding Journey" --dry-run
tdx journey launch "Onboarding Journey" -y
```

## Create, edit, and launch a new draft version

Follow [the version creation guide](version-create.md) to create a draft and pull the YAML:

```bash
tdx journey version create "Onboarding Journey" -y
tdx journey pull "Onboarding Journey" -y
tdx journey versions "Onboarding Journey"
```

If the new draft is v2, edit only the v2 draft in the file returned by `pull`. Keep its state and version identity unchanged. Validate and push v2, then preview and launch that version:

```bash
tdx journey validate path/to/onboarding.journey.yml
tdx journey version push path/to/onboarding.journey.yml --version 2 -y
tdx journey launch "Onboarding Journey" --version 2 --dry-run
tdx journey launch "Onboarding Journey" --version 2 -y
```

## Important rules

- Do not set `state: launched` in YAML to launch a draft. `tdx journey push` and `tdx journey version push` reject draft-to-launched changes.
- For journeys with multiple versions, launch requires `--version <N>`. Use `tdx journey versions <name-or-path>` to identify the intended draft. If the request is ambiguous, clarify which version to launch rather than assuming `latest: true` identifies the draft.
- An already-launched or paused journey is not launchable. Use `tdx journey resume` for an explicit request to resume, or `tdx journey version create` when the client asks for a new draft version.
- To check the exact version after launch, run `tdx journey version view <name-or-path> --version <N> --format json`. The newly launched active version should show `state: "launched"`, `paused: false`, and `latest: true`. If launch verification fails, check that version before retrying; the launch may have succeeded. Do not create another journey to recover.
- Before continuing local edits, run `tdx journey pull <name-or-path>` to sync `state: launched` to the YAML. Launch verification does not mean that a workflow or activation has finished; `tdx journey run` is a separate operation.
