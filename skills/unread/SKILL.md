---
name: unread
description: Sum up your unread Teams chats, with anything that needs your reply first. Use when the user runs /unread or asks what they missed in Teams.
argument-hint: "[since, default last 24 hours]"
---

1. Call the qpilot `catch_up` tool, passing `since` if the user gave one ($ARGUMENTS; turn words like "this morning" into an ISO date or time).
2. If it says the user is not signed in, call `login`, then call `catch_up` again.
3. Summarise by person or chat: who wrote, what they need, and anything that asks the user to act or reply. Put those first.
4. Quote at most a short phrase per message. Offer to open a chat in full with `read_chat`.

Do not reply to anyone unless the user asks. If they do, follow the qpilot rules for sending: prepare, show, and send only after they say yes.
