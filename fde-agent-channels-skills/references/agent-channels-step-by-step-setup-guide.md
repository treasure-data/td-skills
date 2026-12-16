# Agent Channels SDK App setup guide

## Overview

Agent Channels lets your application run chats through a Treasure AI Studio agent. The integration uses the Vercel AI SDK UI Message Stream protocol, so no separate client SDK is needed.

Recommended architecture: **browser → your server → Agent Gateway**. Your server holds the Gateway Token and each chat's Chat Access Token. The browser only knows the chat ID.

> **Demo code only.** The Next.js and Express examples illustrate the request flow. Both omit real sign-in, durable storage, and complete resume and stop routes. Before using them with customers, verify the signed-in user on every request, enforce chat ownership, and store tokens encrypted on the server.

## Before you start

- Treasure AI Studio on Web or Desktop. Agent Channels can't be set up on Mobile.
- Manage rights on a shared work folder that isn't archived.
- The account policy "Creation policy: SDK Apps and static-token MCP endpoints" must allow you to create apps. "All users" allows any eligible member. "Account admins only" restricts creation to administrators.
- A Node.js server you control, with a secret manager for the tokens.

## Credentials

| Credential | Prefix | Where it lives | Used for | Lifetime |
| --- | --- | --- | --- | --- |
| Gateway Token | `tasgwt_` | Server only | Creating and managing chats | Chosen at creation: 7, 30, or 90 days, a custom date, or no expiry |
| Chat Access Token | `tascat_` | Server (browser only if browser access is enabled) | Sending messages for one chat | Configurable defaults of 24 hours idle and 30 days maximum |

## Step 1: Create an SDK App

1. In Treasure AI Studio, go to **Settings → Agent Channels** and select **New SDK App**.
2. Enter a **Name** (up to 255 characters). **Comment** is optional (up to 1,000 characters).
3. Under **Advanced**, leave **Allow chats to be driven from end users' browsers** off if your server proxies requests. It's off by default.
4. Select **Next**, then choose a **Shared work folder** you manage. Chats read the folder read-only and use your permissions and credits. You become the executor.
5. Choose the first token's expiration: 7 days, 30 days, 90 days (default), a custom date, or no expiration.
6. Select **Create app & issue first token**.
7. On the **Connect your server** page, copy `AGENT_GATEWAY_URL` and `GATEWAY_TOKEN` into your secret manager. Select **I have stored the values**, then **Done**.

> The Gateway Token is shown once and can't be recovered. If it's lost, revoke it and issue another. Expiration is fixed when the token is issued. If issuance fails after the app is created, the wizard shows "App created — token pending." Retry there, or issue a token from the app's detail page.

## Step 2: Store credentials on the server

```bash
AGENT_GATEWAY_URL=<your account's Agent Gateway URL>
GATEWAY_TOKEN=tasgwt_<secret>
```

Never put `GATEWAY_TOKEN` in browser code, a mobile app, or a repository.

## Step 3: Install packages

```bash
npm install ai@^7 @ai-sdk/react@^4
```

The docs specify `ai` v7 and `@ai-sdk/react` v4 or later.

## Step 4: Create a chat on your server

Call the Control API with the Gateway Token:

```bash
curl -X POST "$AGENT_GATEWAY_URL/v1/chats" \
  -H "Authorization: Bearer $GATEWAY_TOKEN"
```

The response includes:

- `chat_id`
- `token`: `id`, `secret` (starts with `tascat_`), `expires_at`
- `endpoints`: `ai_sdk`, `ai_sdk_history`, `stop`

Save `chat_id`, the token secret, and the whole `endpoints` object against your app user. Use the returned URLs directly except for the resume route in Step 7.

## Step 5: Proxy chat turns through your server

Expose one route in your app, such as `POST /api/chats/:chatId/ai-sdk`. For each request:

1. Authenticate the user and confirm they own the chat.
2. Load the stored chat session.
3. Forward the request body to the stored `endpoints.ai_sdk` URL with the Chat Access Token.
4. Stream the response back to the browser.

Rules:

- Build the upstream headers yourself. Don't forward the browser's `Origin` header. With browser access off, the gateway returns 403 for requests that carry it.
- Abort the upstream request when the browser disconnects. A disconnect stops only the proxy request, not the agent. Call the stored `stop` endpoint to stop a turn.
- Send `x-accel-buffering: no` so the response isn't buffered.
- If your proxy uses cookie auth, protect it against CSRF: use `SameSite=Lax` or `Strict` cookies, reject requests whose `Sec-Fetch-Site` isn't `same-origin`, and require JSON bodies.

## Step 6: Connect the React client

Use `useChat` with `DefaultChatTransport` pointed at your proxy route. Pass the stored history as `messages`, set `resume: true`, and set `sendAutomaticallyWhen` to `lastAssistantMessageIsCompleteWithToolCalls`. Example 1 shows the client wiring. Add Example 3 to handle agent questions.

## Step 7: Load history and resume

- Load the JSON array of completed messages from `endpoints.ai_sdk_history` before rendering. The snippets below assume GET. Confirm the method against the deployed API before use.
- Pass the stored chat ID as `id` to `useChat`. With `resume: true`, the SDK requests `${api}/${chatId}/stream`. Implement that route in the proxy. After checking ownership, build the upstream URL as `${endpoints.ai_sdk}/${chat_id}/stream` using the stored endpoint and chat ID.
- The stream replays the active turn from its beginning and then continues live. A 204 means no turn is running.
- Keep the `chat_id`. Without it, history and any running turn are unavailable.

## Step 8: Handle AskUserQuestion

The agent can ask the user a question through the `AskUserQuestion` tool. Your app must collect the answer and send it with `addToolOutput`. Example 3 shows the code.

- Key each answer by the full `question` text, not the `header`.
- Single choice: the selected option label. Multiple choice: selected labels joined with `, ` (comma and space). Unanswered: an empty string.
- Keep `sendAutomaticallyWhen` set. Without an answer, the agent waits five minutes, then times out.

## Step 9: Reissue expired tokens

- **Chat Access Token:** When it expires, call `POST /v1/chats/{chat_id}/access_tokens` with the Gateway Token. Store the new token and endpoints against the same chat, so the conversation continues.
- **Gateway Token:** Deploy the replacement, use it to reissue and store Chat Access Tokens for active chats, then revoke the old Gateway Token. Revocation invalidates its chat tokens within about a minute.

Handle failures by HTTP status code, not error text. Honor `Retry-After` on 429 responses.

## Example 1: Minimal Next.js chat

> **Demo authentication only.** The Next.js stub assigns every request the same `demo-user` identity. It cannot distinguish customers. Replace it with your server’s verified session identity before sharing this app.

This example uses the App Router. The "New chat" button calls `POST /api/chats`, then routes to `/chat/{chatId}`.

File layout:

```
app/api/chats/route.ts                   create a chat
app/api/chats/[chatId]/ai-sdk/route.ts   proxy chat turns
app/chat/[chatId]/page.tsx               load history, render the chat
components/Chat.tsx                      client UI
lib/auth.ts                              your auth (stub)
lib/chat-store.ts                        your database (stub)
lib/agent.ts                             history helper
```

**lib/chat-store.ts** (stub: replace with a database, and encrypt token secrets)

```ts
export type ChatRecord = {
  chatId: string;
  userId: string;
  token: string;
  endpoints: { ai_sdk: string; ai_sdk_history: string; stop: string };
};

const chats = new Map<string, ChatRecord>();

export async function saveChat(chat: ChatRecord) {
  chats.set(chat.chatId, chat);
}

export async function getChat(chatId: string) {
  return chats.get(chatId) ?? null;
}
```

**lib/auth.ts** (stub: replace with your authentication)

```ts
export async function getCurrentUser(): Promise<{ id: string } | null> {
  return { id: "demo-user" }; // demo only
}
```

**app/api/chats/route.ts**

```ts
import { getCurrentUser } from "@/lib/auth";
import { saveChat } from "@/lib/chat-store";

export async function POST() {
  const user = await getCurrentUser();
  if (!user) return new Response("Unauthorized", { status: 401 });

  const res = await fetch(`${process.env.AGENT_GATEWAY_URL}/v1/chats`, {
    method: "POST",
    headers: { Authorization: `Bearer ${process.env.GATEWAY_TOKEN}` },
  });
  if (!res.ok) return new Response("Could not create chat", { status: 502 });

  const chat = await res.json();
  await saveChat({
    chatId: chat.chat_id,
    userId: user.id,
    token: chat.token.secret,
    endpoints: chat.endpoints,
  });
  return Response.json({ chatId: chat.chat_id });
}
```

**app/api/chats/\[chatId\]/ai-sdk/route.ts**

```ts
import { getCurrentUser } from "@/lib/auth";
import { getChat } from "@/lib/chat-store";

const PASS_THROUGH = ["content-type", "cache-control", "x-vercel-ai-ui-message-stream"];

export async function POST(
  req: Request,
  { params }: { params: Promise<{ chatId: string }> },
) {
  const user = await getCurrentUser();
  const { chatId } = await params;
  const chat = await getChat(chatId);
  if (!user || !chat || chat.userId !== user.id) {
    return new Response("Not found", { status: 404 });
  }

  const upstream = await fetch(chat.endpoints.ai_sdk, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${chat.token}`,
      "Content-Type": "application/json",
    },
    body: await req.text(),
    signal: req.signal, // aborts upstream when the browser disconnects
  });

  const headers = new Headers();
  for (const name of PASS_THROUGH) {
    const value = upstream.headers.get(name);
    if (value) headers.set(name, value);
  }
  headers.set("x-accel-buffering", "no");
  return new Response(upstream.body, { status: upstream.status, headers });
}
```

Notes for this route:

- On a 401, check channel status, chat ownership and token association. Reissue an expired token following Step 9.
- Add the resume handler described in Step 7. The POST handler above only starts turns.

**lib/agent.ts**

```ts
import type { ChatRecord } from "./chat-store";

export async function fetchHistory(chat: ChatRecord) {
  // Example assumes GET. See Step 7.
  const res = await fetch(chat.endpoints.ai_sdk_history, {
    headers: { Authorization: `Bearer ${chat.token}` },
  });
  if (!res.ok) throw new Error(`History request failed: ${res.status}`);
  return res.json();
}
```

**app/chat/\[chatId\]/page.tsx**

```tsx
import { notFound } from "next/navigation";
import { getCurrentUser } from "@/lib/auth";
import { getChat } from "@/lib/chat-store";
import { fetchHistory } from "@/lib/agent";
import Chat from "@/components/Chat";

export default async function ChatPage({
  params,
}: {
  params: Promise<{ chatId: string }>;
}) {
  const user = await getCurrentUser();
  const { chatId } = await params;
  const chat = await getChat(chatId);
  if (!user || !chat || chat.userId !== user.id) notFound();

  const history = await fetchHistory(chat);
  return <Chat chatId={chatId} history={history} />;
}
```

**components/Chat.tsx**

```tsx
"use client";

import { useChat } from "@ai-sdk/react";
import {
  DefaultChatTransport,
  lastAssistantMessageIsCompleteWithToolCalls,
  type UIMessage,
} from "ai";
import { useState } from "react";

export default function Chat({
  chatId,
  history,
}: {
  chatId: string;
  history: UIMessage[];
}) {
  const [input, setInput] = useState("");
  const { messages, sendMessage, status } = useChat({
    id: chatId,
    transport: new DefaultChatTransport({ api: `/api/chats/${chatId}/ai-sdk` }),
    messages: history,
    resume: true,
    sendAutomaticallyWhen: lastAssistantMessageIsCompleteWithToolCalls,
  });

  return (
    <div>
      {messages.map((m) => (
        <div key={m.id}>
          <strong>{m.role}: </strong>
          {m.parts.map((part, i) =>
            part.type === "text" ? <span key={i}>{part.text}</span> : null,
          )}
        </div>
      ))}

      <form
        onSubmit={(e) => {
          e.preventDefault();
          if (!input.trim()) return;
          sendMessage({ text: input });
          setInput("");
        }}
      >
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          disabled={status === "streaming"}
        />
        <button type="submit" disabled={status === "streaming"}>
          Send
        </button>
      </form>
    </div>
  );
}
```

## Example 2: Express proxy with per-user chat ownership

> **Demo authentication only.** This example trusts a caller-supplied `x-demo-user` header. Replace `requireUser` with middleware that derives the user ID from a verified session before deployment.

The Express routes associate each chat with its owner. Requests for a missing chat or another user’s chat return 404.

```ts
import express from "express";
import { Readable } from "node:stream";
import { pipeline } from "node:stream/promises";

const app = express();
app.use(express.json());

const GATEWAY_URL = process.env.AGENT_GATEWAY_URL!;
const GATEWAY_TOKEN = process.env.GATEWAY_TOKEN!;

type AuthedRequest = express.Request & { userId?: string };

// Replace with your authentication. This demo trusts a header.
function requireUser(req: AuthedRequest, res: express.Response, next: express.NextFunction) {
  const userId = req.header("x-demo-user");
  if (!userId) return res.status(401).end();
  req.userId = userId;
  next();
}

// Replace with a database. Encrypt token secrets at rest.
const chats = new Map<string, { userId: string; token: string; endpoints: Record<string, string> }>();

function loadOwnedChat(chatId: string, userId: string) {
  const chat = chats.get(chatId);
  return chat && chat.userId === userId ? chat : undefined;
}

app.post("/api/chats", requireUser, async (req: AuthedRequest, res) => {
  const upstream = await fetch(`${GATEWAY_URL}/v1/chats`, {
    method: "POST",
    headers: { Authorization: `Bearer ${GATEWAY_TOKEN}` },
  });
  if (!upstream.ok) return res.status(502).json({ error: "Could not create chat" });

  const chat = await upstream.json();
  chats.set(chat.chat_id, {
    userId: req.userId!,
    token: chat.token.secret,
    endpoints: chat.endpoints,
  });
  res.json({ chatId: chat.chat_id });
});

app.post("/api/chats/:chatId/ai-sdk", requireUser, async (req: AuthedRequest, res) => {
  const chat = loadOwnedChat(req.params.chatId, req.userId!);
  if (!chat) return res.status(404).end();

  // Abort the upstream request if the browser goes away.
  const controller = new AbortController();
  res.on("close", () => {
    if (!res.writableEnded) controller.abort();
  });

  const upstream = await fetch(chat.endpoints.ai_sdk, {
    method: "POST",
    headers: { Authorization: `Bearer ${chat.token}`, "Content-Type": "application/json" },
    body: JSON.stringify(req.body),
    signal: controller.signal,
  });

  res.status(upstream.status);
  for (const name of ["content-type", "cache-control", "x-vercel-ai-ui-message-stream"]) {
    const value = upstream.headers.get(name);
    if (value) res.setHeader(name, value);
  }
  res.setHeader("x-accel-buffering", "no");
  res.flushHeaders();

  if (!upstream.body) return res.end();
  try {
    await pipeline(Readable.fromWeb(upstream.body as any), res);
  } catch {
    res.destroy();
  }
});

app.get("/api/chats/:chatId/history", requireUser, async (req: AuthedRequest, res) => {
  const chat = loadOwnedChat(req.params.chatId, req.userId!);
  if (!chat) return res.status(404).end();

  // Example assumes GET. See Step 7.
  const upstream = await fetch(chat.endpoints.ai_sdk_history, {
    headers: { Authorization: `Bearer ${chat.token}` },
  });
  res.status(upstream.status).type("application/json").send(await upstream.text());
});

app.listen(3000);
```

## Example 3: Campaign-analysis chat with AskUserQuestion

This example adds question handling to the `Chat` component from Example 1. Use a prompt that makes the agent ask before it runs, for example:

> Analyze the spring email campaign performance. Ask me which metric and date range to use first.

In Example 1, add `addToolOutput` to the values returned by `useChat`. Keep the existing `sendAutomaticallyWhen` setting. Define the question type alongside the component.

```tsx
type Question = {
  header: string;
  question: string;
  multiSelect?: boolean;
  options: { label: string }[];
};
```

Replace the message parts loop with the following JSX. The [public SDK guide](https://docs.treasure.ai/products/ai-studio/agent-channels/building-an-app) identifies `tool-AskUserQuestion` as the interactive part. Ordinary `dynamic-tool` parts have already run in Studio.

```tsx
{m.parts.map((part, i) => {
  if (part.type === "text") return <span key={i}>{part.text}</span>;
  if (part.type !== "tool-AskUserQuestion" || part.state !== "input-available") {
    return null;
  }

  const { questions } = part.input as { questions: Question[] };
  return (
    <form
      key={part.toolCallId}
      onSubmit={(event) => {
        event.preventDefault();
        const form = new FormData(event.currentTarget);
        const answers = Object.fromEntries(
          questions.map((q, index) => [
            q.question,
            form.getAll(`answer-${index}`).join(", "),
          ]),
        );
        addToolOutput({
          tool: "AskUserQuestion",
          toolCallId: part.toolCallId,
          output: { answers },
        });
      }}
    >
      {questions.map((q, index) => (
        <fieldset key={q.question}>
          <legend>{q.question}</legend>
          {q.options.map(({ label }) => (
            <label key={label}>
              <input
                type={q.multiSelect ? "checkbox" : "radio"}
                name={`answer-${index}`}
                value={label}
              />
              {label}
            </label>
          ))}
        </fieldset>
      ))}
      <button type="submit">Send answers</button>
    </form>
  );
})}
```

Each form belongs to one tool call. An unanswered question produces an empty string. The SDK submits the answers automatically when all tool calls are complete, and the next turn continues the same assistant message. An unanswered tool call times out after about five minutes.

## Troubleshooting

| Symptom | Likely cause | What to do |
| --- | --- | --- |
| 403 from the gateway | Browser `Origin` header forwarded while browser access is off | Build upstream headers yourself. Don't forward `Origin` |
| 401 | Missing, expired, revoked or mismatched credential, or unavailable channel | Check the channel, credential and chat ID. Reissue expired chat tokens in Step 9 |
| 429 | Rate limit | Wait for `Retry-After`, then retry |
| Agent waits about five minutes | Question not answered, or auto-send disabled | Call `addToolOutput`. Keep `sendAutomaticallyWhen` set |
| Agent keeps working after the tab closes | A disconnect aborts only the proxy request | Call the stored `stop` endpoint to stop the turn |
| Second message while a turn is running | One turn runs at a time per chat. The docs don't specify the response | Wait for the turn to finish or stop it. Treat the response as an error until verified |

Not supported: editing or branching history, rerunning history, choosing models, changing session options, WebSockets, AG-UI, and A2A.

## References

- [Agent Channels overview](https://docs.treasure.ai/products/ai-studio/agent-channels)
- [SDK Apps](https://docs.treasure.ai/products/ai-studio/agent-channels/sdk-apps)
- [Building an app](https://docs.treasure.ai/products/ai-studio/agent-channels/building-an-app)
- [Channel chats](https://docs.treasure.ai/products/ai-studio/agent-channels/channel-chats)
- [Tokens](https://docs.treasure.ai/products/ai-studio/agent-channels/tokens)
- [AI SDK stream protocol](https://ai-sdk.dev/docs/ai-sdk-ui/stream-protocol)
