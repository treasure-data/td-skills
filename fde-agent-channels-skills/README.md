# Treasure AI Agent Channels skill

Use `fde-agent-channels-skill` to help a customer choose how an external application connects to Treasure AI Studio (TAIS), plan the integration, and verify that the right user receives the expected result. The skill provides guidance and examples.

## Choose an integration

| Customer need | Channel | Whose access applies |
| --- | --- | --- |
| Embed a chat widget with streaming, follow-up questions and history | SDK App | A designated executor in one shared folder |
| Let a service run a saved Action through MCP | Static-token MCP endpoint | A designated executor in one shared folder |
| Let Studio members use their own AI clients | OAuth MCP endpoint | Each connected member in their accessible folders |
| Ask questions in Slack DMs and channel threads | Slack bot | Each linked sender in one shared folder |

For MCP, check whether the specific client supports remote Streamable HTTP and the chosen authentication method. For executor-based channels, read-only folder access protects the files. The executor’s connections can still allow changes in other systems.

## How the skill works

[SKILL.md](SKILL.md) routes each request to the relevant references. Feasibility questions get a direct answer. Troubleshooting starts with the first failed step.

For an implementation plan, the skill checks five decisions before recommending a channel.

1. Which application makes the request and how can it connect?
2. Whose permissions and credits should apply?
3. What should Studio retrieve or change?
4. Are inputs fixed, provided upfront or collected during the conversation?
5. Where should the result appear and in what format?

If an answer could change the design, the skill asks and waits. Once the requirements are clear, it recommends an architecture and walks through setup, a sample request and expected results.

For example, a customer support widget with a Node backend, users without Studio accounts and interactive questions points to an SDK App. The walkthrough should show how the backend associates a chat with its owner, streams an answer and restores the conversation after refresh.

## Example prompts

- **Feasibility** — “Can ChatGPT use our existing Treasure AI Actions? Give me a two-sentence customer reply.”
- **Architecture** — “Compare OAuth and static-token MCP for a team that needs individual data permissions.”
- **Implementation** — “Walk me through adding a Treasure AI assistant to our customer portal, from discovery through a pilot test.”
- **Troubleshooting** — “Our MCP tool returned `running` after starting a report. How do we retrieve it without launching a second run?”

## Reference library

Keep the `references/` directory alongside `SKILL.md`. The skill loads the relevant guides as needed.

| Local guide | Coverage |
| --- | --- |
| [Agent Channels overview](references/agent-channels-public-docs.md) | Channel selection, request flow and ownership |
| [SDK Apps](references/agent-channels-sdk-apps.md) | Chat creation, credentials, streaming and resume |
| [Step-by-step setup](references/agent-channels-step-by-step-setup-guide.md) | Illustrative Next.js, React and Express examples |
| [MCP endpoints](references/agent-channels-mcp-endpoints.md) | Authentication, six tools and result handling |
| [Slack bots](references/ac-slack-bots.md) | Installation, linking and thread behavior |
| [Studio scope](references/agent-channels-tais-scope.md) | Workspace boundaries, connected services, credits and limits |

## Official Treasure AI documentation

Use the current product documentation to verify version-sensitive details before adopting sample code. The setup guide uses demo authentication and temporary storage. Replace both before deploying a customer application.

[Agent Channels](https://docs.treasure.ai/products/ai-studio/agent-channels) · [Building an SDK app](https://docs.treasure.ai/products/ai-studio/agent-channels/building-an-app) · [Connecting an MCP client](https://docs.treasure.ai/products/ai-studio/agent-channels/mcp-clients) · [Slack bots](https://docs.treasure.ai/products/ai-studio/agent-channels/slack-bots) · [Chat scope](https://docs.treasure.ai/products/ai-studio/agent-channels/channel-chats)
