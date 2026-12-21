---
name: fde-foundry-to-skill-converter
description: Convert an existing Treasure AI Foundry project into a Claude-compatible skill for use in a TAIS Work Folder. Use for migrating legacy Foundry agents, not for creating an unrelated skill from scratch.
---

# Foundry Agent to TAIS Skill Converter

Convert a locally pulled Treasure AI Foundry project into a Claude-compatible skill in the current TAIS Work Folder. Preserve the agent's purpose, business rules, knowledge, and tool behavior where the target environment supports it. Call out behavior that cannot be carried over.

## 1. Find and pull the requested project

When the user names a Foundry project:

1. Run `tdx llm projects` (or `tdx llm project list`) to fetch the available Foundry project names. Do not use `tdx agent list` for this: it lists agents in the current project.
2. Check the requested name against the returned list.
   - If it matches exactly, tell the user that the project is listed and use that exact name.
   - If it does not match exactly but one or more names look like likely spelling or naming corrections, show the exact candidate names and ask which one they mean. Do not pull a candidate until the user confirms.
   - If there is no clear candidate, explain that the name was not found, show the relevant available names, and ask for the exact project name.
3. After identifying the exact project, run `tdx agent pull "<exact project name>"` to inspect the pull summary and target path. If TDX stops with a non-interactive confirmation error, review the summary before retrying with `tdx --yes agent pull "<exact project name>"`. Use `--yes` only when the summary shows the pull will not overwrite changed local files; if existing files would change, or the summary is unclear, ask the user before applying it. Do not use `--force`. Inspect the path reported by the command or locate the matching project under `agents/`; do not assume a path based only on display-name punctuation.
4. If the list or pull fails, report the actual error. For likely authentication or network problems, explain the needed next step rather than treating the project as misspelled. Do not continue until the project is available locally.

## 2. Inspect the project

Inventory the project before drafting the skill. Read the agent configurations and prompts, starter messages, knowledge bases, and prompt templates. Use the project file list and references in `agent.yml` to find relevant files; do not assume every project has the same layout.

Exclude credentials, tokens, environment files, local caches, logs, generated data, and unrelated large binaries. Do not copy secrets into the skill. If a referenced knowledge base or resource is not present locally, record that gap rather than inventing its contents.

For each agent, capture its name, role, supported requests, instructions, handoffs, response format, and business rules. Identify whether the project has a true orchestrator, domain agents, or a single agent from the configuration and references, not from file count alone.

For every entry under `tools:` and `outputs:` in `agent.yml`, record:

- Configured name/type and purpose, plus any referenced resource.
- Target operation, arguments, and input/output schema when available; for outputs, capture the output schema and how the agent uses it.
- Whether it reads data, changes external state, accesses external services, or hands work to another agent.
- Error behavior and any important constraints stated in the prompt or configuration.

Also inventory database and text knowledge bases, noting exact names, databases, tables, columns, rules, and which agents use them. Distinguish content actually present in the pulled project from external references that are only named.

## 3. Map Foundry behavior to the target environment

Map every Foundry tool to an available TAIS/Claude capability or command only after checking the current tool catalog, local CLI help, or other authoritative information available in the environment. Use the exact supported interface and its actual parameters. For data-query behavior, use an available TDX query capability when it fits the source behavior.

Do not assume that a similarly named tool is equivalent. If a tool has no supported equivalent, document what behavior is missing and how that affects the converted skill. Do not fabricate a replacement. If the missing capability is essential to the agent's core behavior, explain the limitation and ask the user how they want to proceed before finalizing the skill.

Treat visualization tools as signals about the desired result, not as interfaces to reproduce. Convert their useful chart-selection, formatting, palette, accessibility, and interpretation guidance into general visualization instructions. Do not name individual Foundry visualization tools or prescribe specific rendering calls in the generated skill; let TAIS choose how to visualize the result.

Preserve the agent's intent when converting multi-agent projects. Represent routing and handoffs as clear skill decision guidance and load domain references as needed. Do not imply that the converted skill can invoke a sub-agent unless an equivalent capability is actually available.

## 4. Organize the skill

Create a concise `SKILL.md` that explains the skill's purpose, when to use it, how to route requests, which references to load, and the essential execution and output rules.

Use supporting `references/` files for substantial domain instructions, table dictionaries, SQL patterns, or knowledge that is only needed for particular request types. Keep exact table, column, business-rule, and query details faithful to the source. Load references when relevant to the request instead of requiring every reference for every question.

For shared knowledge bases, keep a separate reference when that makes it reusable. Merge agent-specific material into the relevant domain reference when that improves clarity. Convert prompt templates into workflows only when they express reusable analysis steps; do not copy starter text or stale examples as mandatory workflows.

The generated `SKILL.md` must begin with Claude Skill YAML frontmatter containing a valid lowercase hyphenated `name` and a concise `description`, for example:

```yaml
---
name: customer-analytics
description: Analyze customer behavior and campaign performance using the converted Foundry agent guidance.
---
```

Derive a suggested skill name from the project name and write a description based on the actual agent functionality. Once the source has been analyzed and the proposal is grounded in the project, show the user the exact name and description and ask whether they confirm or want either changed. Wait for their response before writing the converted skill files. Use their requested values if they provide alternatives.

## 5. Write to the TAIS Work Folder

After the user confirms the name and description, create the skill folder in the current TAIS Work Folder (the current local working directory), for example:

```text
{skill-name}/
|-- SKILL.md
`-- references/
    |-- domain-a.md
    `-- visualization-guidance.md
```

Include only references needed by this project. Do not install the result into a global cache or create a second copy unless the user asks.

## 6. Validate and report

Before finishing, check that:

- The generated `SKILL.md` has valid name and description frontmatter.
- Every linked reference exists and the routing guidance points to the right file.
- Each source tool is accounted for in the tool mapping, with unsupported behavior clearly documented.
- Agent purposes, business rules, relevant knowledge-base content, and reusable workflows are represented without inventing details.
- Visualization guidance is general and does not prescribe individual Foundry or TAIS rendering tools.
- Secrets, irrelevant files, and Foundry-only invocation syntax have not been carried into the skill.

Report the output file tree, a concise Foundry-component-to-skill-file mapping, and any tool gaps or behavior changes. Do not claim equivalence where behavior could not be mapped. After conversion checks are complete, ask whether the user wants a side-by-side evaluation. Do not run it unless they agree. If they do, read and follow `references/evals.md`. Use independent execution contexts, not necessarily separate windows. If TAIS cannot launch the local skill separately, run and record local prompts in a clean context first, then run the same prompts against Foundry; do not expose Foundry responses to the local context until its answers are recorded.
