# Treasure AI tdx plugin for Cursor

An opt-in Cursor plugin that connects Cursor's agent to Treasure AI through the [tdx CLI](https://tdx.treasure.ai/). It adds:

- **The `tdx` MCP server** (`tdx mcp`), which gives the agent the `tdx_search` and `tdx_run` tools.
- **Seven tdx skills** for querying data and building CDP audiences, journeys, and workflows.

The plugin contains no credentials. MCP calls run as your existing tdx login, with your permissions.

## Requirements

- tdx 2026.12.3 or later, installed and on your `PATH`:

  ```bash
  npm install -g @treasuredata/tdx
  ```

- An existing tdx login. Check it with `tdx status`; if you have not signed in, run `tdx auth setup` in a terminal. The MCP server cannot run `auth` or `profile` commands.

## Install

Install **Treasure AI tdx** from the Cursor Marketplace.

To test a local copy, copy this folder to `~/.cursor/plugins/local/treasure-ai-tdx` and reload Cursor.

## What's included

| Skill | Use it to |
| --- | --- |
| `tdx-basic` | Run tdx commands: databases, tables, schemas, queries, and output formats |
| `parent-segment-analysis` | Query and analyze parent segment customer and behavior tables |
| `segment` | Create and manage child segments with `tdx sg` YAML rules |
| `validate-segment` | Check segment YAML before pushing |
| `journey` | Create and manage CDP journeys in YAML |
| `validate-journey` | Check journey YAML before pushing |
| `workflow` | Manage Treasure Workflow projects and sessions with `tdx wf` |

## Try it

Start with a read-only request:

```text
Use tdx to list the databases in my Treasure AI account.
```

To classify or score rows with Treasure AI, ask the agent to use `tdx ai decision` by name, for example on the output of a query. `tdx_search` does not return this command, so name it in your request. Run it with `--dry-run` first. Decisions use your Treasure AI credits. See the [`tdx ai` reference](https://tdx.treasure.ai/commands/ai.html).

## Safety

`tdx_run` runs any tdx command your login allows, including commands that change segments, journeys, and workflows or send data to external systems. Review each tool call before you approve it. Validate YAML and use `--dry-run` before pushing changes, launching journeys, or running workflows.

## Where the skills come from

The skills in `skills/` are copied unchanged from the skills bundled with **tdx 2026.12.3**, using:

```bash
tdx skill install --dir cursor-plugins/treasure-ai-tdx/skills \
  --skill tdx-basic parent-segment-analysis segment validate-segment journey validate-journey workflow
```

`skills/.tdx-skills.json` records a fingerprint of each copied skill.

The bundled skills match the tdx version that ships them. If your tdx is newer than 2026.12.3, a skill here may not cover its newest commands.

### Keeping the skills in sync

When a new tdx release changes these skills:

1. Install that tdx release.
2. Run the command above from the repository root. tdx updates the copies it installed and reports any skill it did not install.
3. Review the diff, update the tdx version in this README and `version` in `.cursor-plugin/plugin.json`, and open a pull request.

These copies are separate from the `tdx-skills/` folder used by the Claude Code marketplace in `.claude-plugin/marketplace.json`.

## License

Apache License 2.0. See [LICENSE](./LICENSE) and the repository's [LICENSING.md](../../LICENSING.md).
