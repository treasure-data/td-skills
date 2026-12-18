# Side-by-Side Evaluation of a Converted Skill

Use this guide after a Foundry project has been converted and the generated skill has passed its file and reference checks. The evaluation checks whether the converted skill preserves the source agent's intended workflow and produces accurate, useful answers. Response similarity is not the goal: Foundry is a comparison point, not the answer key, and the converted skill may have stronger capabilities for checking its work against the data.

## Ask before running

After conversion, ask the user whether they want to compare a few example prompts against the Foundry agent and the converted local skill. Do not run evaluation prompts unless the user agrees.

If the user declines, finish the conversion report. If they agree, read this guide, the source agent configuration and prompt, the relevant knowledge bases, and the converted `SKILL.md` and references before choosing prompts.

## Prepare the comparison

1. Identify the exact Foundry project and agent to evaluate. For a multi-agent project, use the orchestrator for general requests and select a domain agent only when the prompt specifically targets it.
2. Confirm that Foundry chat and the converted skill are both reachable. Use the same authenticated TDX profile, data permissions, and relevant database context where possible.
3. Use independent model execution contexts for the two responses. Separate visible chat windows are not required: a fresh one-shot invocation, isolated task, clean subagent, or reset conversation in the same UI is acceptable if it does not inherit the evaluator's prior transcript or the other agent's response. Foundry's isolated server session protects its response from TAIS context; it does not protect a local skill answer generated later in the same context after Foundry's response is visible.
4. Prefer dispatching both isolated runs before collecting either response. If TAIS cannot launch the local skill as a separate execution but the current TAIS context is clean, use a local-first sequence: run and record every local-skill prompt first, then send the same prompts to Foundry. Do not expose Foundry responses to the local skill context until all local answers are recorded. Foundry's isolated session will not receive local responses. If the current TAIS conversation already contains Foundry responses, reset or start a clean context in the same UI before running the local side.
5. For Foundry, use the supported chat interface, for example:
   ```bash
   tdx chat --new --agent "Project Name/Agent Name" "Prompt text"
   ```
   Add `--profile PROFILE` after `tdx` when needed to use the same profile for both sides. For the local side, use the available TAIS/Claude mechanism to run the converted skill and its references in the clean context. Do not invent a command for the local interface or answer as the skill from a context that has already seen Foundry output. If TAIS cannot provide a clean context or keep Foundry responses from reaching the local run until it is complete, ask the user to run the local prompts in a clean chat or provide its responses; mark the comparison inconclusive if that cannot be done.
6. Use a fresh or reset local context for each prompt when available. If several local prompts must share one clean context, run all of them before any Foundry response is shown and note that the local prompts shared history. Record the prompt and both complete responses in the conversation. Note the profile, database context, model/session identifiers, and data run/session identifiers when available. Do not save evaluation transcripts to the workspace unless the user asks.

## Choose representative prompts

Create 3–5 natural prompts from the actual agent's purpose, prompts, tools, and knowledge bases. Cover different behaviors, not several phrasings of the same question. Include:

- A common request that tests the agent's main job.
- A second core capability or a question that needs multiple tables, tools, or references.
- A comparison, trend, or workflow-specific task if the source supports it.
- At least one boundary case: missing data, an unsupported request, or a rule the agent must respect.

Use only capabilities and data the source project or converted skill claims to support. Keep prompts focused, read-only, and free of personal or sensitive data. Do not include expected answers or coach either agent with source table names unless a normal user would do so. For visual outputs, choose a request with enough data to support a meaningful chart.

Before sending each prompt, note what source behavior it tests and what evidence would count as a correct answer. Ground that expectation in the source configuration, prompt, and knowledge bases. Record the expected workflow as well as the expected result: how the agent should understand the ask, which relevant references or knowledge bases it should use, what data or tools it should consult, and which business rules or calculation methods apply. Do not include this evaluation rubric in the prompt unless a normal user would provide it.

Treat changing dashboard data as volatile; if the two responses used different runs or snapshots, record that and mark the comparison inconclusive unless the difference can be explained.

## Compare responses

Assess each response against the source instructions and available data. The source agent's architecture describes the intended behavior; Foundry's answer is a comparison point, not automatic ground truth. Check whether the converted skill understood the request, consulted the relevant `references/` files or knowledge bases when needed, selected appropriate data and supported tools, followed the source's routing and business rules, and explained its result appropriately.

When answers disagree on a fact or metric, independently verify the result against the same data snapshot or another authoritative source where practical. Check the query, filters, time range, aggregation, and calculation rather than deciding from which answer looks closer to the other. If the converted skill followed the intended workflow and its data-backed checks show that Foundry made a calculation or assumption error, count that as a **Pass**. Record the metric difference, the evidence for the correct result, and how the skill caught or corrected the error. Do not penalize the converted skill for failing to reproduce an incorrect Foundry answer.

For each prompt, compare:

- **Task coverage:** Did each answer address the user's request and use the relevant domain guidance?
- **Workflow fidelity:** Did the converted skill understand the ask, use the right references and data sources, select appropriate supported tools, and preserve important business rules, routing, limits, and uncertainty handling?
- **Factual accuracy:** Are names, calculations, trends, and claims supported by the data? When the answers differ, which one is independently supported, and why?
- **Capability use:** Did each side use supported tools and knowledge, and disclose gaps instead of inventing capabilities?
- **Presentation:** Is the response clear and useful? Compare chart meaning, values, labels, and interpretation rather than exact wording or rendering implementation.

Use one outcome per prompt:

- **Pass:** The converted skill preserves the source's intended workflow and important rules, and its answer is materially correct. This includes cases where it independently checks the data, corrects a Foundry calculation or assumption error, and therefore gives different but better-supported metrics. Note the discrepancy and evidence in the report. If both answers are correct, wording or visual differences alone do not affect the outcome.
- **Partial:** The converted skill is useful but has a material omission or workflow deviation, or a result difference cannot be fully verified. Explain whether the issue is about workflow fidelity, answer accuracy, or both.
- **Fail:** The converted skill fabricates data, violates a critical rule, misstates what a metric/table means, or claims unsupported capabilities. A matching answer does not excuse these errors. A Foundry error by itself does not make the converted skill fail.
- **Inconclusive:** Access failed, data changed between runs, or the available evidence is insufficient to judge.

A similar-looking response is not enough to pass, and a different response is not automatically a failure. Call out critical failures even if the overall answers look alike. Treat a verified improvement in accuracy as a positive result when the converted skill also follows the intended workflow.

## Report the result

Show a compact table with the prompt, behavior tested, Foundry result, converted-skill result, workflow fidelity, data-validation evidence for material differences, outcome, and material differences. Summarize pass/partial/fail/inconclusive counts, list any critical issues, and explain the evidence and limits of the comparison. Highlight verified cases where the converted skill corrected a Foundry error as successful improvements. Let the user decide whether the converted skill preserves the intended architecture and is suitable for use. Do not claim validation beyond the prompts actually run.
