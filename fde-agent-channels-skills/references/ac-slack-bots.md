# Slack bots in Treasure AI Studio

A Slack bot brings one shared work folder’s instructions, Skills and reference files into Slack. Every request runs as the sender’s linked Studio user and consumes that person’s credits. Studio checks account membership and current folder access on each request. The bot reads the fixed folder and writes only in the chat’s own work area.

**Who can ask and who can read are separate decisions.** Only the person who starts a channel chat can continue it, but everyone who can see the channel can read the replies. Those replies can include folder content and information from the sender’s connected services. Use a DM when the answer belongs only with the requester.

## Create and install the bot

1. Confirm that you manage the shared folder and the account creation policy allows you to create bots. Use Studio Web or Desktop. Slack may separately require an administrator to approve installation.
2. Generate a Slack Configuration Token for the target workspace. Register its **Refresh Token** in **Settings → Agent Channels → Slack → My Configuration Tokens**. Studio uses it to create and update the Slack app. Individual users sign in separately.
3. Choose **New Slack bot**. Use 2–35 lowercase letters, digits, periods, underscores or hyphens. Select the configuration credential and the shared folder. To use another folder later, create another bot.
4. Open the saved bot, generate an installation link, obtain Slack approval and select **Check installation**. Links expire independently after 15 minutes. The approver needs no Studio account. Confirm the bot is both installed and enabled.

Current folder managers can edit, install and delete the bot. They and account administrators can enable or disable it. Administrator status alone does not grant folder management rights.

## Link a user and start a conversation

Send a DM or mention the bot. Follow **Start login** in the private message, sign in through the browser, review the account and workspace, select **Allow**, then enter the eight-digit code in Slack. Resend the original request after linking. The attempt lasts 15 minutes and the code lasts up to five minutes within that window. Five incorrect entries end the attempt.

| Where | Start a chat | Continue it |
| --- | --- | --- |
| Bot DM | Send a top-level message. | Reply in its thread. No mention is needed. |
| Slack channel | Add the bot to the channel and mention it in a new message. | The original requester mentions the bot again in that thread. Others start their own threads. |

The bot streams replies into the thread. It sees channel mentions, has no channel history access and ignores edits, deletions and other bots. Group DMs, slash commands and the Home tab are unsupported.

The bot automatically declines agent questions. Supply extra details in a follow-up. **Stop** ends the current turn and clears queued requests while retaining the conversation. If delivery or submission is uncertain, check the sender’s Studio chat list before resending.

## Manage changes and failures

- **Unlink** under **Settings → Profile → Linked Slack accounts** affects every bot in the same Studio account and Slack workspace. Already accepted requests continue.
- **Disable** pauses requests and preserves installation, links and chats. Reinstall if Slack uninstalled the app or revoked its installation credentials.
- **Needs renewal** calls for a fresh configuration refresh token from the same Slack user and workspace. Use **Apply saved settings** after a known setup failure. If creation is uncertain, identify the app in Slack before creating a replacement.
- **Delete** permanently removes the bot and attempts to remove the Slack app. Check Slack if deletion is unconfirmed. Existing Studio chats and account links remain.

## Official sources

[Creating and managing Slack bots](https://docs.treasure.ai/products/ai-studio/agent-channels/slack-bots) · [Using a Slack bot](https://docs.treasure.ai/products/ai-studio/agent-channels/slack-chat)
