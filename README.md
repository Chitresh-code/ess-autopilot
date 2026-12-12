<p align="center"><img src="assets/icon.svg" width="96" height="96" alt="QPilot"></p>

# QPilot

Your work assistant at Quarks. Fill your timesheet from your meetings, apply for leave, fix attendance and catch up on Teams, just by asking your AI assistant. Nothing is filed or sent until you say yes.

**Docs: https://chitresh-code.github.io/qpilot-local/**

## Get started

Using Claude Desktop? Download [qpilot.mcpb](https://github.com/Chitresh-code/qpilot-local/releases/latest/download/qpilot.mcpb) and open it.

Using Claude Code, Codex, GitHub Copilot, Antigravity or OpenCode? Paste this into it and it sets QPilot up for you:

```text
Follow the instructions in https://raw.githubusercontent.com/Chitresh-code/qpilot-local/refs/heads/release/AGENT_INSTRUCTIONS.md to set up QPilot for me.
```

Step-by-step setup for each app is on the [install page](https://chitresh-code.github.io/qpilot-local/install.html). To update, restart your app.

## What you can ask

- "Fill yesterday's timesheet from my meetings", or type `/timesheet`
- "Take Friday off as casual leave"
- "Which days this month need an attendance fix?"
- "What did I miss on Teams?", or type `/unread`
- "Recap this morning's sprint planning"

Everything QPilot can do is on the [reference page](https://chitresh-code.github.io/qpilot-local/reference.html).

## Privacy

You sign in on the real Microsoft page, so QPilot never sees your password. Your ESS session stays on your computer in `~/.qpilot/`, readable only by you. Workspace reads go through the QPilot server run by Quarks, which keeps your Microsoft tokens encrypted and stores nothing it reads. What QPilot returns goes into your conversation, and from there to your AI app's provider. Details: [privacy page](https://chitresh-code.github.io/qpilot-local/privacy.html).

## For developers

QPilot is a stdio MCP server that runs on each person's machine. ESS has no token API: it uses a session cookie and a CSRF token, so the server drives a saved Playwright browser profile (`~/.qpilot/profile`, override with `ESS_PROFILE_DIR`) that stays signed in to IAM and renews expired ESS sessions silently. Chromium drops session-only cookies on close, so breezingminds cookies are also kept in `~/.qpilot/cookies.json` (mode 0600). The Microsoft 365 tools are each one call to qpilot-server, which holds the Microsoft tokens; this machine keeps only a session token in `~/.qpilot/server_session` (mode 0600). Set `QPILOT_SERVER_URL` to use another server, or to an empty string to turn the workspace tools off.

Every client runs the same command:

```bash
uvx --from git+https://github.com/Chitresh-code/qpilot-local@release qpilot
```

### Tools

| Tool | What it does |
| --- | --- |
| `login` | Signs in to ESS and the workspace. Silent when possible, otherwise opens a browser window and waits up to 5 minutes. |
| `plan_timesheet(date?, project_id?, tz?)` | Drafts a day from your meetings: one row per meeting, a last row for the rest of the shift. MCP Apps clients show an editable form. Refuses locked or filed days. |
| `submit_timesheet(project_id, date, entries, shift="", dry_run=True)` | Files a timesheet. `entries` is `[{"category_id", "hours", "task_detail"}]`. |
| `list_timesheets(page=1)` | Your filed rows, newest first, with status and whether each can still be edited. |
| `edit_timesheet(timesheet_id, category_id?, hours?, task_detail?, shift?, dry_run=True)` | Changes one pending row; fields left out keep their values. |
| `get_timesheet_options(project_id?)` | Projects, categories, shifts and locked dates (last 60 days). |
| `list_leaves()` | Leave types with days available, and pending requests. |
| `apply_leave(leave_type_id, from_date, reason, to_date?, half_day_start?, half_day_end?, dry_run=True)` | Full days, a range, or a half day (`HH:MM`, at most 4 hours). |
| `get_attendance(month?, project_id?, required_hours=8)` | A month by status, and the weekdays that need a correction with suggested times. |
| `correct_attendance(date, reason, in_time?, out_time?, dry_run=True)` | Asks to fix a past weekday's punch in or out. |
| `agenda(start?, end?, tz="UTC")` | Calendar events for whole days, at most 31. |
| `meeting_recap(meeting, tz="UTC")` | Attendees, meeting chat and transcript of a meeting from the last 30 days. Graph shares these only with the organiser. |
| `catch_up(since?)` | Unread messages in your Teams chats. |
| `read_chat(chat_id, since?)` | One chat's messages, oldest first. |
| `prepare_message(text, chat_id?, to?)` | Drafts a Teams message in an existing chat, or to one person by email address. Returns a draft id and a preview; sends nothing. |
| `prepare_email(to, subject, body, cc?)` | Drafts a plain-text email. Returns a draft id and a preview; sends nothing. |
| `send_draft(draft_id, preview)` | Sends a draft exactly as previewed, after the client asks the user to confirm. Drafts last 10 minutes and send once. |
| `discard_draft(draft_id)` | Deletes a draft without sending it. |

Dates are `YYYY-MM-DD`, times 24h `HH:MM`. Every ESS write previews with `dry_run=True` until called again with `dry_run=false`. Messages and email are prepared first and sent by `send_draft`. The `/timesheet` and `/unread` commands and the `qpilot` rules are agent skills in `skills/`, shipped by the Claude Code, Codex, Copilot and Antigravity plugins.

### Develop

```bash
uv sync && uv run playwright install chromium
uv run qpilot --selfcheck
```

See [AGENTS.md](AGENTS.md) for the code layout and conventions. The docs site is plain HTML in `docs/`, served by GitHub Pages.

Coming from `ess-autopilot` or `ess-timesheet-mcp`? Remove the old server and add `qpilot`. Tool names are unchanged, and `~/.ess-autopilot/` (or `~/.ess-timesheet/`) moves to `~/.qpilot/` on first start.

## License

[MIT](LICENSE). Not an official BreezingMinds product. See [CHANGELOG.md](CHANGELOG.md) and [CONTRIBUTING.md](CONTRIBUTING.md).
