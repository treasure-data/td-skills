---
name: fde-agent-channels-skill
description: >-
  Design, explain, configure, and troubleshoot Treasure AI Studio
  (TAIS) Agent Channels for integrating external applications,
  AI platforms, and conversational interfaces with Treasure AI.
  Covers headless architecture, SDK Apps, MCP Endpoints
  (OAuth and static token), Slack bots, authentication,
  permissions, chat lifecycle, and end-to-end implementation.
  Trigger on: Agent Channels, headless AI, TAIS integration,
  external AI clients, MCP server, MCP endpoint, SDK App,
  Agent Gateway, embedding Treasure AI, custom chat applications,
  connecting ChatGPT, Microsoft Copilot, Claude, or Slack to
  Treasure AI, and invoking Studio Actions from external systems.
  Use even when the user does not explicitly mention Agent Channels
  but wants an external application to interact with Treasure AI,
  retrieve information, perform operations, or receive agent responses.
  Excludes standalone agent creation, prompt engineering, CDP
  activations, and native Treasure Data workflow management unless
  they are part of an external Agent Channels integration.
---

# Treasure AI Studio Agent Channels

## Route the request

- **Feasibility or customer reply** — Answer directly at the requested depth. Mention compatibility conditions without requiring setup details.
- **Architecture or comparison** — Explain the relevant options and trace the request through the Agent Gateway to Studio and back. If asked to choose a design for a specific deployment, use discovery first.
- **Implementation, setup, or an end-to-end plan** — Discover requirements, recommend a design, then guide setup and verification. A request for a complete walkthrough still starts with discovery.
- **Troubleshooting** — Start at the failing step. Ask for missing evidence that distinguishes likely causes. Revisit the design only when it affects the diagnosis.

## Select references by intent

Resolve links relative to this file. Read the most specific relevant reference first. Combine rows for a mixed request. Skip unrelated guides.

| What the user is asking | Read | Decision to make |
| --- | --- | --- |
| “Can our app call TAIS?”, headless architecture, channel comparison, or unclear integration type | [Agent Channels overview](references/agent-channels-public-docs.md) | Identify the caller, the identity that should run the work, and the expected response. Then open the selected channel guide. |
| Embedded assistant, custom UI, HTTP backend, streaming, history, stopping, tokens, or interactive questions | [SDK Apps](references/agent-channels-sdk-apps.md) | Map server-side chat management and per-chat messaging to the app. |
| SDK implementation, proxy routes, React, Next.js, Express, or code-level debugging | [Setup guide](references/agent-channels-step-by-step-setup-guide.md) alongside [SDK Apps](references/agent-channels-sdk-apps.md) | Read the relevant numbered steps or example. Adapt to the user's stack. |
| MCP, Copilot, ChatGPT, a service calling tools, OAuth, discovering or running Actions, or polling a result | [MCP endpoints](references/agent-channels-mcp-endpoints.md) | Establish client compatibility, choose an identity model, then select a tool and result strategy. |
| Slack installation, linking, DMs, mentions, thread behavior, or reply visibility | [Slack bots](references/ac-slack-bots.md) | Distinguish workspace installation, individual sign-in, and who can read a reply. |
| Data access, write operations, connections, Skills, model, memory, credits, limits, audit, or shutdown | [TAIS scope](references/agent-channels-tais-scope.md) | Identify what the chat can access and what the caller can see. Combine with the channel guide for any consequential operation or permission question. |

For a failure, start with the affected channel and failing step. Add the scope reference if the symptom involves access, quotas, or unexpected agent behavior. For comparisons, open only the candidate guides needed to resolve the tradeoff.

## Discover requirements before recommending a design

Use the request, prior answers and available project context. Start with the overview when the channel is unclear. A named client is a clue, not proof of a particular product, protocol or authentication method. Defer detailed implementation examples until the route is clear.

Check these decisions internally. Ask only about gaps that could change the design or block the next step. Use the user's terminology and group related questions into a short reply.

| Decision | What to establish |
| --- | --- |
| Caller | Which product or app will make the request? For an existing client, which integration and authentication methods does it support? For a custom app, is there a backend? |
| Identity | Do users have Studio accounts and need individual permissions, or should one designated identity run the work? |
| Operation | What should Studio retrieve or change? For an existing workflow, what is it in Studio and what can already run there? |
| Inputs | Is the task fixed, parameterized by the caller, or interactive during execution? |
| Delivery | Who receives the result, where, and in what form? Distinguish final text, live streaming, files and downstream delivery. |

**If a design decision is unresolved, ask first and end the turn.** A brief feasibility statement is fine. Wait for the answers before choosing a channel, assuming a product variant, or giving setup steps, code or tests. If the user cannot answer, help them check the specific unknown. If they explicitly request a hypothetical plan, label the assumptions.

For example, clarify the Copilot product and what “run our workflow” means before giving product-specific steps. For an unnamed reporting app, establish how it connects and who needs access before choosing MCP or an SDK App.

**Once the design is clear**, use the answers immediately. Skip questions already answered and proceed in the same reply to the requested recommendation and walkthrough. Explain which requirements drive the choice, trace the request and response, and read the selected channel and scope references as applicable. Leave incidental details such as exact folder names as placeholders.

## Recommend the architecture

- **SDK App** fits an application that owns the interface, needs streamed responses or must answer agent questions. The app controls end-user access. Studio runs as a designated executor in one read-only shared folder.
- **Static-token MCP** fits a compatible service using one executor and one shared folder. **OAuth MCP** fits Studio members acting as themselves with their existing folder permissions. Check the exact client's support for remote Streamable HTTP and the required authentication method before promising compatibility.
- **Slack bot** fits DMs and mentions. Each linked sender runs as themselves within one fixed read-only folder. Consider who can view replies in the target channel.

Separate the channel's capabilities from the work configured in Studio. For an “existing agent” or “workflow,” identify the actual folder, Skill, saved Action, connection, or downstream operation. Confirm how Studio can perform it before promising direct invocation. A Skill can guide a chat. MCP exposes saved Actions through `run_action` with no custom arguments. Use `start_chat` for a task with inputs. For a required file, structured payload, or callback, verify the return mechanism and identify any app-side processing needed.

Explain whose permissions, connections and credits apply. Read-only folder access does not prevent operations through connected services. The channel cannot narrow the executor's tool set. If a requirement conflicts with the chosen route, explain the gap and suggest the closest supported design.

## Guide setup and testing

After discovery, give a complete numbered walkthrough with checkpoints by default. If the user wants to proceed interactively, give the next step and wait for its result. Skip completed steps. For each checkpoint, name where to act, what to do, and what success looks like.

1. **Define success.** Choose a small, known request with an observable answer. Identify the expected audience, source folder, effective user, and destination for the response. For an operation that changes data, use a non-mutating example first and describe how to confirm the intended change in a suitable test environment.
2. **Prepare Studio.** Check the relevant creation policy, role, folder contents and connection access. Confirm the requested task works in Studio under the intended identity where possible. Use the chosen guide for channel creation or an existing channel's settings.
3. **Connect the caller.** Explain what goes in Studio, the external client, and any application server. Use placeholders for account-specific values. Keep Gateway Tokens server-side or in the MCP client's secure configuration. Ask for redacted diagnostics only.
4. **Trace a round trip.** Give a concrete prompt or tool sequence and the expected result in the external app. Use the channel-specific checks below. Confirm the result answers the original business question and appears under the expected Studio user.
5. **Diagnose the first mismatch.** Ask for the failed step, status or tool result, and expected versus observed behavior. Distinguish connection, identity, Studio execution and response delivery. Give the smallest corrective step and a way to confirm it. Check existing work before repeating an operation that may already have run.

| Path | First end-to-end check |
| --- | --- |
| SDK | Create a chat on the server, associate it with the app user, send a known prompt and confirm streamed text. Reload the same chat to check history. For interactive flows, verify that an answer resumes the conversation. |
| MCP | Call `list_work_folders`, then `list_actions` for the selected folder. Run a known read-only Action or send a specific prompt via `start_chat`. Save `chat_id`. For `running` or `unknown`, use `get_chat_result` instead of resubmitting. Verify the final text reaches the caller. |
| Slack | Confirm installation and enabled status, link the sender, resend a known question by DM, then reply in the thread to check continuity. If channel use is required, test a mention with content appropriate for everyone present. |

MCP and Slack automatically decline agent questions. Where input matters, provide it upfront or use a follow-up. Prefer SDK Apps for an interactive question form. Distinguish user-run checks from results actually observed.

## Resolve documentation gaps

Use the summaries for routing and the official links in each reference for precise contracts. When details conflict, are missing, or depend on the client version, consult current official Treasure AI and client documentation when available. Cite the relevant page and flag anything still unconfirmed. Distinguish documented behavior from implementation recommendations.

Treat the setup guide as illustrative. Its authentication and storage examples are stubs. For interactive questions, handle `tool-AskUserQuestion` in the `input-available` state. Ordinary `dynamic-tool` parts are display only. Follow the documented contract for the target version. Never present a sample assumption as a verified API guarantee.
