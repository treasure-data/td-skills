# SDK Apps in Treasure AI Studio

Use an SDK App to embed a Studio conversation in a product with its own users. Your application authenticates those users and decides which chats each can access. Studio runs every chat as the channel’s executor, using that person’s permissions, connections and credits. End users need no Studio account.

## Set up the app

1. On Studio Web or Desktop, open **Settings → Agent Channels → New SDK App**. You need manage access to an active shared work folder and permission under the account’s creation policy.
2. Name the application and choose the folder. You become the first executor. Changing folders requires a new channel. Leave browser access off for the recommended server proxy design.
3. Issue a Gateway Token and save the gateway URL and secret on the server. Studio displays the secret once. The default expiry is 90 days. Other choices are 7 days, 30 days, a custom date or no expiration.

The executor or a folder manager can manage credentials. Disabling the app preserves tokens. If the executor resigns, a folder manager must take the role and then enable the app. Review [what the executor exposes](agent-channels-tais-scope.md) before accepting outside requests.

## Follow one conversation

| Stage | What the application does |
| --- | --- |
| Create | The server calls `POST /v1/chats` with the Gateway Token. Store the returned `chat_id`, per-chat token and `endpoints` with the authenticated user. |
| Send | Check ownership on every request. Forward one turn to `endpoints.ai_sdk` with the Chat Access Token and stream the response without buffering. Build upstream headers on the server. Forwarding the browser’s `Origin` causes a 403 when browser access is off. |
| Display | Use Vercel AI SDK UI Message Stream v1 with `ai` v7 and `@ai-sdk/react` v4 or later. Point `DefaultChatTransport` at the proxy. The agent acts on the latest user message. Editing earlier messages cannot rewrite history. |
| Reload | Load the completed message array from `endpoints.ai_sdk_history` into `useChat`. Set `resume: true` to replay a running turn from its start and then receive live updates. A 204 means nothing is running. |
| Stop | Post to `endpoints.stop`. Closing the browser disconnects the stream while the agent continues. |
| Archive | The server calls `DELETE /v1/chats/{chat_id}`. This archives the conversation and invalidates its chat tokens. |

Use the returned URLs directly, with one exception. The SDK derives the resume route as `${api}/${chatId}/stream`. The proxy builds the corresponding upstream URL as `${endpoints.ai_sdk}/${chat_id}/stream` using its stored session.

Direct browser messaging is optional. It puts the Chat Access Token in the browser and bypasses server checks on each turn. The Gateway Token always stays on the server.

## Answer an agent question

Ordinary `dynamic-tool` parts describe tools Studio already ran. **Handle `tool-AskUserQuestion` separately.** The question ends a turn with `finishReason: "tool-calls"`.

1. Show the choices and collect answers. Key each answer by the full question text. The header is a display label.
2. Call `addToolOutput` with tool name `AskUserQuestion`, the original `toolCallId` and `output.answers`. Use the selected label, multiple labels joined with `, `, or an empty string for an unanswered question.
3. Set `sendAutomaticallyWhen: lastAssistantMessageIsCompleteWithToolCalls` so the answer starts the next turn. The response continues in the same assistant message. An unanswered question times out after about five minutes.

## Keep conversations available

Chat Access Tokens default to 24 hours idle and 30 days maximum. Both settings are configurable. Reissue with `POST /v1/chats/{chat_id}/access_tokens` and save the new credentials for the same chat. During rotation, deploy the replacement Gateway Token, reissue chat tokens for active conversations, then revoke the old Gateway Token. Revocation also invalidates its chat tokens within about a minute.

For a 401, check token expiry, chat association and channel status. A 422 can indicate unsupported input or an expired question. Honor `Retry-After` for 429 and retry a temporary 502 with backoff.

## Official sources

[Creating and managing an SDK App](https://docs.treasure.ai/products/ai-studio/agent-channels/sdk-apps) · [Gateway Tokens and Chat Access Tokens](https://docs.treasure.ai/products/ai-studio/agent-channels/tokens) · [Building a chat app with the Vercel AI SDK](https://docs.treasure.ai/products/ai-studio/agent-channels/building-an-app)
