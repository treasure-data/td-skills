# What an Agent Channel chat can reach in Treasure AI Studio

**A read-only folder protects its files from edits. It does not limit the agent’s access to connected services.** For example, an SDK App chat can read a campaign brief and query a data source available to its executor. The chat cannot save the report back into that folder. The application can retain the answer returned through the conversation.

## Identify the effective user first

| Channel | Identity and credits | Workspace |
| --- | --- | --- |
| [SDK App](agent-channels-sdk-apps.md) or [static-token MCP](agent-channels-mcp-endpoints.md) | Designated executor | One fixed shared folder, read-only, plus disposable space per chat |
| [OAuth MCP](agent-channels-mcp-endpoints.md) | Connected member | Ordinary Studio chat with the member’s home directory and accessible work folders, including permitted writes |
| [Slack bot](ac-slack-bots.md) | Linked sender | One fixed shared folder, read-only, plus the chat’s own work area |

The remaining details apply to executor-based channels unless stated otherwise.

## What the agent can use

- **Files and continuity.** Every file in the selected folder is readable. The executor’s other folders, home files, saved memory and other chat transcripts are absent. Scratch files disappear when the chat is purged. A new chat starts with current folder contents. Preserve useful outputs in the application and keep the chat ID to continue the same conversation.
- **Tools and connected systems.** The agent can run queries and sandboxed code and use the executor’s configured connections and credentials. The channel offers no separate allowlist. Choose an executor whose access fits the audience.
- **Skills, Actions and plugins.** The folder supplies its Skills and Actions. Account plugins and permitted executor-enabled plugins load as in Studio. The caller cannot install plugins through the gateway.
- **Model.** Executor-based chats use the Balanced tier regardless of the executor’s default. The caller cannot select a model, change session settings or rewind a conversation.

## What crosses the gateway

| Interface | Caller input | What the caller receives |
| --- | --- | --- |
| SDK App | Send a prompt, stop a turn or answer an agent question. History and resume are also available. | Streamed text, reasoning events, tool names and arguments, questions and completion or failure events. Raw tool results and internal failure details are omitted. |
| MCP | Discover folders and Actions, run a saved Action, start or continue a chat, or read its result. | Status and answer text, without intermediate reasoning or tool calls. The gateway automatically declines questions. |

Filtering tool events does not prevent the agent from including information it retrieved in its answer. Review the executor’s access when deciding who may submit prompts.

## Ownership, retention and shutdown

Studio attributes permissions, quota, cost and chat history to the executor. Normal account retention applies. For application-level auditing, record the association between your user and the Studio chat ID when the chat starts.

Disabling the channel, losing the executor or deleting the channel prevents new activity. Gateway Token checks take effect immediately. Cached SDK chat credentials can take about a minute to stop working. An existing stream can finish, and accepted work continues. To cancel a running SDK turn, use the stop endpoint. Existing chats remain subject to retention.

## Documented SDK limits

| Resource | Default |
| --- | --- |
| Chat creation | 30 per minute per app across all Gateway Tokens |
| Turns | 120 per minute per Chat Access Token, one active turn per chat |
| Turn duration | One hour maximum |
| Messaging payload | 32 MB per request, 1 MB per message |
| Chat Access Token | 24 hours idle, 30 days absolute, both configurable |

SDK rate limits return HTTP 429 with `Retry-After`. MCP reports `rate_limited` as a tool error. See the [MCP summary](agent-channels-mcp-endpoints.md) for its separate counting rules, message limits and wait times.

## Official sources

[What an Agent Channel chat can reach](https://docs.treasure.ai/products/ai-studio/agent-channels/channel-chats) · [OAuth MCP](https://docs.treasure.ai/products/ai-studio/agent-channels/mcp-oauth) · [Using a Slack bot](https://docs.treasure.ai/products/ai-studio/agent-channels/slack-chat) · [MCP client limits](https://docs.treasure.ai/products/ai-studio/agent-channels/mcp-clients)
