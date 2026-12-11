# QPilot

Your work assistant at Quarks: fill timesheets, apply for leave, fix attendance and catch up on Teams, just by asking your AI assistant. Nothing is filed or sent until you approve it.

For developers: an MCP server that fills BreezingMinds ESS (`ess.breezingminds.com`) timesheets, applies for leave and requests attendance corrections through a saved Playwright browser profile.
Each person runs it on their own machine, signed in as themselves.

ESS has no token API: it uses a session cookie + CSRF token. The profile (`~/.qpilot/profile`,
override with `ESS_PROFILE_DIR`) stays signed in to IAM, so expired ESS sessions renew silently.
Because Chromium drops session-only cookies on close, breezingminds cookies are also kept in
`~/.qpilot/cookies.json` (mode 0600). Treat that file like a password; delete it to log out.
The server itself only talks to ESS and IAM, and cookies never leave your machine. What tools return (timesheets, leave, attendance) goes to your AI client, and from there to its model provider, like anything else in the chat.

Docs: https://chitresh-code.github.io/qpilot-local/

## Quick setup with your coding agent

Paste this into Claude Code, Codex, Antigravity or OpenCode:

```text
Follow the instructions in https://raw.githubusercontent.com/Chitresh-code/qpilot-local/refs/heads/release/AGENT_INSTRUCTIONS.md to set up the qpilot MCP server for me.
```

Or set it up by hand with the steps below.

## Tools

1. `login` – silent re-login if possible; otherwise opens a browser window and waits up to 5 min for you to sign in.
2. `get_timesheet_options(project_id?)` – projects, categories, and per project its shifts and locked dates (last 60 days).
3. `submit_timesheet(project_id, date, entries, shift="", dry_run=True)` – `date` is `YYYY-MM-DD`;
   `entries` is `[{"category_id": "294", "hours": 8, "task_detail": "..."}]`. Set `dry_run=false` to actually post.
4. `list_timesheets(page=1)` – your filed rows, newest first, 20 per page, with id, status and whether each can still be edited.
5. `edit_timesheet(timesheet_id, category_id?, hours?, task_detail?, shift?, dry_run=True)` – change one pending row;
   fields you leave out keep their current values. Approved rows can't be edited.
6. `list_leaves()` – leave types with the days you have available, plus your pending leave requests.
7. `apply_leave(leave_type_id, from_date, reason, to_date?, half_day_start?, half_day_end?, dry_run=True)` – dates `YYYY-MM-DD`;
   for a half day give one date and `HH:MM` start/end (max 4 hours). Optional Holiday takes one date from ESS's list.
8. `correct_attendance(date, reason, in_time?, out_time?, dry_run=True)` – ask to fix a past weekday's punch in/out
   (24h `HH:MM`); your manager approves it.
9. `get_attendance(month?, project_id?, required_hours=8)` – a month's days (status, punches, hours), counts per status,
   and the weekdays that need a correction, each with suggested times. With `project_id` it judges by that project's shift.

### Workspace tools

The same `login` also signs you in to your Quarks Microsoft 365 workspace,
reusing the Microsoft sign-in from ESS, so there is no second login. qpilot-server holds the Microsoft tokens; this machine keeps only
a qpilot session token in `~/.qpilot/server_session` (mode 0600). They use the team's hosted qpilot-server by default. Set `QPILOT_SERVER_URL` in the server's `env` to use another one, or to an empty string to turn the workspace tools off.

10. `agenda(start?, end?, tz="UTC")` – calendar events for whole days, at most 31.
11. `meeting_recap(meeting, tz="UTC")` – participants, meeting chat and transcript of a Teams meeting from the last 30 days, for the model to summarise.
    Graph gives transcripts and meeting chat only to the organizer.
12. `catch_up(since?)` – Teams chats with unread messages, only the unread ones.
13. `read_chat(chat_id, since?)` – one chat's messages, oldest first.

14. `plan_timesheet(date?, project_id?, tz?)` – drafts a day's timesheet from your meetings: one row per meeting (declined, cancelled and all-day events dropped, overlaps merged) and a last row for the rest of the shift. Clients that support MCP Apps show an editable form with Preview and Submit; others get the draft to finish in chat. Refuses locked or already filed days.

## Commands

The Claude Code plugin adds two short commands, built as agent skills so other clients can use them too:

- `/timesheet [date]` – fill a day's timesheet from your meetings (today by default). Nothing is filed until you confirm the preview.
- `/unread [since]` – summarise your unread Teams chats.

There is no login command. When you are not signed in, the tools say so and the model calls `login` itself; you can also just ask "log in to qpilot".
In clients without these skills, ask in plain words: "fill my timesheet for yesterday from my meetings".

## Install (once)

Needs [uv](https://docs.astral.sh/uv/) (`brew install uv`). Then download the browser Playwright drives:

```bash
uvx --from git+https://github.com/Chitresh-code/qpilot-local@release playwright install chromium
```

The first `login` call opens a browser window for you to sign in; after that it is silent.
The first login can take a few minutes, so Codex's config below raises its tool timeout.

## Add to your client

All clients run the same command: `uvx --from git+https://github.com/Chitresh-code/qpilot-local@release qpilot`.

### Claude Code (plugin, recommended)

The plugin adds the server, the commands and the rules in one go:

```text
/plugin marketplace add Chitresh-code/qpilot-local#release
/plugin install qpilot@qpilot
```

If you added qpilot before with `claude mcp add`, remove that first (`claude mcp remove qpilot --scope user`), or two copies of the server run and fight over the browser profile.

Server only, without the commands:

```bash
claude mcp add --scope user qpilot -- uvx --from git+https://github.com/Chitresh-code/qpilot-local@release qpilot
```

### Claude Desktop

Download [qpilot.mcpb](https://github.com/Chitresh-code/qpilot-local/releases/latest/download/qpilot.mcpb) and open it; Claude asks to install the extension. It starts qpilot from the `release` branch, so restarting Claude is the update. You do not need uv or the Chromium step above.

Or add it by hand to `claude_desktop_config.json` (Settings → Developer → Edit Config):

```json
{
  "mcpServers": {
    "qpilot": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/Chitresh-code/qpilot-local@release", "qpilot"]
    }
  }
}
```

### Codex

`~/.codex/config.toml`:

```toml
[mcp_servers.qpilot]
command = "uvx"
args = ["--from", "git+https://github.com/Chitresh-code/qpilot-local@release", "qpilot"]
tool_timeout_sec = 330
```

Or install it as a plugin, which brings the server and the `/timesheet` and `/unread` skills: run `codex plugin marketplace add Chitresh-code/qpilot-local@release`, then open `/plugins` in Codex, install qpilot and start a new session. Keep the timeout line above in `config.toml` either way.

Without the plugin, get the skills by copying the repo's `skills/` folders into `~/.agents/skills/`.

### Antigravity

Agent panel → `...` → MCP Servers → Manage MCP Servers → View raw config (`mcp_config.json`):

```json
{
  "mcpServers": {
    "qpilot": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/Chitresh-code/qpilot-local@release", "qpilot"]
    }
  }
}
```

Or install it as a plugin with the server and skills: `agy plugin install https://github.com/Chitresh-code/qpilot-local`. Without the plugin, copy the repo's `skills/` folders into `~/.gemini/config/skills/`.

### OpenCode

`opencode.json` (project) or `~/.config/opencode/opencode.json`:

```json
{
  "$schema": "https://opencode.ai/config.json",
  "mcp": {
    "qpilot": {
      "type": "local",
      "command": ["uvx", "--from", "git+https://github.com/Chitresh-code/qpilot-local@release", "qpilot"],
      "enabled": true
    }
  }
}
```

For `/timesheet` and `/unread`, copy the repo's `skills/` folders into `~/.agents/skills/` (OpenCode also reads `~/.config/opencode/skills/`). OpenCode plugins are JavaScript, so there is no qpilot plugin for it.

### GitHub Copilot CLI

Install the plugin, which brings the server and the `/timesheet` and `/unread` skills:

```bash
copilot plugin marketplace add Chitresh-code/qpilot-local
copilot plugin install qpilot@qpilot
```

The marketplace command takes no branch, so the skills come from `main`; the server still runs from `release`.

### VS Code (GitHub Copilot)

`.vscode/mcp.json` in a project, or the user `mcp.json` (Command Palette → MCP: Open User Configuration):

```json
{
  "servers": {
    "qpilot": {
      "type": "stdio",
      "command": "uvx",
      "args": ["--from", "git+https://github.com/Chitresh-code/qpilot-local@release", "qpilot"]
    }
  }
}
```

For `/timesheet` and `/unread`, copy the repo's `skills/` folders into `~/.copilot/skills/`.

## Develop

```bash
uv sync && uv run playwright install chromium
uv run qpilot --selfcheck
```

Updates: every client starts the server from the `release` branch, which only moves when a version is released, and uv checks for a newer one each time it starts the server. Restart your client to update the tools. Plugin skills update through the client: Codex upgrades by itself; in Claude Code turn on auto-update once for the `qpilot` marketplace in `/plugin`, Marketplaces tab. If you set qpilot up before 3.5.0, add `@release` after `qpilot-local` in your MCP config (plugin installs: remove the marketplace and add it again with the commands above).

Coming from `ess-autopilot` or `ess-timesheet-mcp`? Remove the old server (`claude mcp remove ess-autopilot`, or delete its entry in your client's config) and add `qpilot` as shown above. Tool names and arguments are unchanged.
Your sign-in carries over: `~/.ess-autopilot/` (or `~/.ess-timesheet/`) is moved to `~/.qpilot/` on first start.

## License

[MIT](LICENSE). Not an official BreezingMinds product. See [CHANGELOG.md](CHANGELOG.md) and [CONTRIBUTING.md](CONTRIBUTING.md).
