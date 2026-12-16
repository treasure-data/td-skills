# How Treasure AI Studio Agent Channels work

[Source: Treasure AI Studio — Agent Channels](https://docs.treasure.ai/products/ai-studio/agent-channels) · Read December 15, 2026

An Agent Channel lets an application, MCP client, or Slack user start or continue a chat in Treasure AI Studio. Studio runs the agent, so the integrating team can build its own interface without hosting a model. Each channel is a named object in the Studio account that determines **whose permissions and credits the chat uses** and **which work folders it can access**.

## Choosing a channel

| Channel | When to use it | Who runs and pays for the chat | Work folder access |
| --- | --- | --- | --- |
| SDK App | A product with its own users and chat interface | A designated Studio user called the executor | One fixed shared folder, read-only |
| Static-token MCP Endpoint | A service or agent needs to run a folder’s Actions or send tasks | The executor | One fixed shared folder, read-only |
| OAuth MCP Endpoint | Account members want to use their own MCP clients | Each member who signs in and grants access | Their existing folders, including write access where permitted |
| Slack bot | A team wants to ask questions by DM or mention | Each sender who links their Studio account | One fixed shared folder, read-only, with access checked on each request |

For example, a support widget can use an SDK App so customers need no Studio account. An analyst running the same task from an OAuth MCP client needs an account and uses their own permissions and credits. A Slack bot combines individual identity with a single shared folder.

## What happens during a request

The Agent Gateway exposes the operations supported by each channel. Studio checks the channel’s status, credentials, and applicable access before starting or continuing a chat. The chat appears in the Studio history of the person it runs as.

- **SDK App.** The application decides which end users may start chats. Its server uses a long-lived Gateway Token to create a chat and receives endpoint URLs and a Chat Access Token valid only for that chat. The app can stream replies through its server or enable direct browser messaging. The Gateway Token stays on the server. The Vercel AI SDK UI Message Stream lets the interface display replies as they arrive, stop a turn, read history, and answer follow-up questions.
- **Static-token MCP.** The client sends the Gateway Token with every request. A tool call such as `run_action` runs under the executor’s identity. Callers need no Studio account.
- **OAuth MCP.** Each member connects to the endpoint URL, signs in to Studio, selects an account, and grants access. The client renews the access token automatically. Studio checks the member’s current permissions for each call.
- **Slack.** The gateway verifies Slack events and Studio checks the bot installation, linked account, membership, and folder access. Duplicate deliveries do not start duplicate chats. Replies stream into the thread. In a Slack channel, only the person who started the thread can continue that chat.

Both MCP variants use Streamable HTTP and expose six tools covering folder and Action discovery, running Actions, starting or continuing chats, and retrieving results. They return answer text as a tool result. If the wait expires, the client can use the returned chat ID with `get_chat_result`. The gateway declines follow-up questions on the client’s behalf. MCP endpoints reject direct browser calls.

## What the folder boundary means

**Read-only folder access still allows the agent to use the tools, connections, and credentials of the person it runs as.** Channels offer no separate controls for limiting those capabilities. When choosing an executor, consider which external systems that person can access as well as what the folder contains.

For SDK Apps and static-token MCP, the caller cannot override the executor or folder. The agent can write files in a private work area that is deleted with the chat. The application must collect outputs through the conversation. Issuing or rotating a Gateway Token does not change the channel’s permissions.

## Managing access and cost

Manage channels in **Settings → Agent Channels** on Studio Web or Desktop.

- For SDK Apps and static-token MCP, an eligible folder manager creates the channel and becomes its first executor. Another manager of that folder can take over. Changing the folder requires a new channel.
- The executor’s permissions, connections, quota, credits, and audit history apply across all callers. If the executor steps down, the channel stops and its tokens remain intact. Losing folder access also blocks requests. SDK messaging can take about a minute to reflect changes.
- Folder managers issue and revoke tokens and delete executor-based channels. Account administrators control creation policy and can disable or re-enable channels. Administrators create and manage OAuth endpoints directly.
- Use a separate SDK App for each application that needs independent auditing or shutdown. Separate tokens on one channel still share its executor, cost, and channel status.
