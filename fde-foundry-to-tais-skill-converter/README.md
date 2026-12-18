# Foundry to TAIS Skill Converter

This skill converts an existing Treasure AI Foundry project into a Claude-compatible skill for use in the current TAIS Work Folder. It aims to preserve the agent's purpose, instructions, business rules, knowledge, and supported tool behavior. It also documents capabilities that cannot be carried over.

Use it to migrate an existing Foundry agent or multi-agent project. It is not intended for creating an unrelated skill from scratch.

## Project structure

```text
.
├── SKILL.md           # Conversion workflow and requirements
├── README.md          # Project overview and quick-start guide
└── references/
    └── evals.md       # Optional side-by-side evaluation guide
```

## Use the skill

1. Open a TAIS Work Folder with access to the TDX CLI and the Foundry project you want to migrate.
2. Ask the skill to convert the project, for example: **“Convert the Foundry project `<project name>` into a TAIS skill.”**
3. Confirm the exact project name if asked. The skill checks the available Foundry projects, pulls the selected project, and reviews its agents, prompts, tools, outputs, and knowledge bases.
4. Review the proposed skill name and description, then confirm them or request changes. The skill writes the converted skill only after you respond.
5. Review the generated files and the report of mapped components, unsupported behavior, and other gaps.

The converter checks available TAIS capabilities before mapping Foundry tools. It does not invent replacements for unsupported behavior, and it avoids copying credentials, local caches, logs, or unrelated files.

After conversion, you can choose whether to run a side-by-side evaluation using representative prompts. The evaluation is optional and requires your agreement; see [`references/evals.md`](references/evals.md) for its procedure.

## What the evaluation does

If you agree to an evaluation, `references/evals.md` guides a comparison of the original Foundry agent and the converted skill using three to five representative prompts. The runs use independent contexts so one side's answers do not influence the other. The prompts cover core tasks and at least one boundary case. The evaluation focuses on whether the converted skill follows the intended workflow: understands the request, uses relevant references and data, applies the source's rules, and gives a well-supported answer. Foundry's response is a comparison point, not the answer key; differing results should be checked against the data where possible.

If the converted skill follows that workflow and verifies a calculation or assumption error in Foundry, the corrected, data-backed result counts as a pass even when the metrics differ. The report records the prompts, both responses, an outcome for each (pass, partial, fail, or inconclusive), and evidence for material differences. It also summarizes critical issues and limits of the comparison. This evaluates only the prompts actually run; it does not establish broader equivalence between the two agents.
