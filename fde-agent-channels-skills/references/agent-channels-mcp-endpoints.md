# MCP Endpoints in Treasure AI Studio

An MCP Endpoint lets a remote client discover Studio Actions, run them and continue conversations. Choose the identity model when creating the endpoint in **Settings → Agent Channels → New MCP Endpoint**. Changing the method requires a new endpoint.

## Choose who runs the work

| Decision | Static token | OAuth |
| --- | --- | --- |
| Best fit | A service or team that needs one folder’s Actions | Account members working from their own MCP clients |
| Setup | An eligible folder manager chooses one shared folder and becomes executor. | An account administrator creates the endpoint. Any account member can authorize a client. |
| Client configuration | Copy the Connection URL and fixed bearer header. Store the one-time secret securely. Callers need no Studio login. | Supply only the URL. The client opens a browser for sign-in, account selection and consent, then renews credentials automatically. |
| Access and cost | The executor supplies permissions, connections and credits. The folder is read-only. | Each user supplies their own permissions and credits. They can change files where allowed in private folders and shared folders they have added and can still access. |
| Follow-ups | Any valid token for the same endpoint can continue its chats. | Only the same person on the same endpoint can continue their chats. |

Use the Studio-issued URL with **Streamable HTTP**. The endpoint accepts one JSON-RPC message per POST. Clients must accept both JSON and event streams. Direct browser calls are refused. OAuth uses a browser only for authorization.

An OAuth endpoint can also hold the account’s common URL, `/v1/mcp`. Only one endpoint can hold it at a time. Changing that assignment requires clients using the common URL to authorize again. Connections using endpoint-specific URLs are unaffected.

## The six tools

Every endpoint exposes all six tools. OAuth uses the same `mcp` scope for all of them.

| Tool | Required arguments | Use |
| --- | --- | --- |
| `list_work_folders` | None | Discover accessible folder IDs and names. |
| `list_actions` | `work_folder_id` | Find saved Actions and their descriptions. |
| `run_action` | `work_folder_id`, `action_name` | Start a new chat running the Action exactly as saved. |
| `start_chat` | `work_folder_id`, `message` | Start a new chat with custom input. |
| `continue_chat` | `chat_id`, `message` | Give the existing chat a new instruction. |
| `get_chat_result` | `chat_id` | Read the latest outcome without starting more work. |

For a saved weekly report, use `run_action`. For a report with a caller-supplied date range, use `start_chat` and include the dates in the message. Actions accept no extra parameters. Unknown arguments are rejected.

## Handle long runs and questions

Save the returned `chat_id`. A tool call waits up to 200 seconds. The result contains a status and, when available, answer text. MCP omits intermediate tool activity and reasoning.

- **completed** — Read `result`.
- **running** or **unknown** — Call `get_chat_result` with the same ID. Repeating the original instruction can duplicate work.
- **question** — The gateway attempts to decline the question automatically. Check `declined`, retrieve the outcome and use `continue_chat` for additional guidance.
- **failed** — The turn ended. Review the reported category before deciding whether to retry.

New chats are limited to 30 per minute across `run_action` and `start_chat`, shared across static tokens or counted per connected OAuth user per endpoint. Messages accept 1–32,768 characters. A `rate_limited` tool error means wait before starting another chat.

## Manage access

Rotate a static token by switching clients to a replacement before revoking the old one. Chats remain reachable through other tokens on that endpoint. If the executor steps down, a folder manager must take over and enable the endpoint.

Disabling an endpoint pauses access. Deleting it permanently ends access through it. Studio provides no individual OAuth client or user revocation control on the endpoint. For `not_found`, check the endpoint, folder, Action name and chat owner. For a 403, check endpoint status, executor access, browser origin and OAuth scope as applicable.

## Official sources

[Static-token MCP Endpoints](https://docs.treasure.ai/products/ai-studio/agent-channels/mcp-endpoints) · [OAuth MCP Endpoints](https://docs.treasure.ai/products/ai-studio/agent-channels/mcp-oauth) · [Connecting an MCP client](https://docs.treasure.ai/products/ai-studio/agent-channels/mcp-clients) · [Token management](https://docs.treasure.ai/products/ai-studio/agent-channels/tokens)
