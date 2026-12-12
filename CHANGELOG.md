# Changelog

All notable changes to this project are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and the project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [3.7.1] - 2026-12-12

### Changed

- Docs: Troubleshooting covers messages that will not send (messaging yourself, the one-time sign-in for sending, expired drafts), and the Teams guide says you can message people outside Quarks.

## [3.7.0] - 2026-12-12

### Added

- Sending Teams messages and email in two steps. `prepare_message` (a reply in an existing chat, or a new one-to-one chat by email address) and `prepare_email` (to, cc, subject, plain-text body) store a draft on qpilot-server and return a preview without sending. `send_draft` sends that stored draft once, after asking the user to confirm through MCP elicitation; clients without elicitation rely on their approval prompt for this destructive tool. `discard_draft` deletes a draft. Drafts expire after 10 minutes. Needs qpilot-server 0.5.0, and existing users sign in once more to grant the send permissions.

### Changed

- The `qpilot` and `/unread` skills, server instructions and docs site describe the prepare, preview and send flow instead of saying the workspace is read only.

## [3.6.2] - 2026-12-12

### Changed

- New docs site at https://chitresh-code.github.io/qpilot-local/ with Get started, Guides, Reference and Help sections: install for every app, sign in, your first timesheet, staying up to date, guides for timesheets, leave, attendance and Teams, every command and tool in plain words, troubleshooting, privacy, questions and what's new.
- The README is now a short pitch with the logo and links to the site; per-app install steps moved to the site.
- Plain-language descriptions for the `/timesheet`, `/unread` and `qpilot` skills, and a friendlier last step in the agent setup instructions.

### Added

- `scripts/build_docs.py` generates the docs pages, so every page shares one header, sidebar and footer.

## [3.6.1] - 2026-12-12

### Changed

- The product name is now written QPilot in every place people see it: the Claude Desktop extension, plugin listings, the docs site and the README. Commands, the package name and config keys stay `qpilot`, so nothing needs reinstalling.
- Plain-language descriptions for the Claude Desktop extension and the plugin listings, written for the people using QPilot rather than for developers.

### Added

- QPilot icon: a green hexagon with a pilot's ring and pointer, in the Quarks colours. It shows on the Claude Desktop extension, the Claude Code and Codex plugin listings, and as the docs site favicon.

## [3.6.0] - 2026-12-12

### Added

- Claude Desktop extension: download `qpilot.mcpb` from the latest release and open it. It is a small launcher that starts qpilot from the `release` branch and installs Chromium if needed, so it updates on restart and never needs reinstalling. It also avoids the `uvx` not-on-PATH problem of the manual config.
- Install docs for GitHub Copilot CLI (plugin, with skills) and VS Code (MCP config).
- The release workflow packs and attaches `qpilot.mcpb` to every release.

### Upgrade

- Claude Desktop users on the manual `claude_desktop_config.json` entry can switch: remove the `qpilot` entry, then install the extension. Keep only one, since both would share the same ESS browser profile.

## [3.5.0] - 2026-12-12

### Changed

- Every install command now uses the `release` branch, which only moves when a version is released, so unreleased work on `main` no longer reaches users. The server command is `uvx --from git+https://github.com/Chitresh-code/qpilot-local@release qpilot`; plugin marketplaces are `Chitresh-code/qpilot-local#release` (Claude Code) and `Chitresh-code/qpilot-local@release` (Codex).
- Updating is a client restart: uv checks the `release` branch each time it starts the server. The `uvx --refresh` step is gone from the docs.

### Added

- A workflow that moves the `release` branch to each published GitHub release.

### Upgrade

- Hand-written MCP configs: add `@release` after `qpilot-local` in the `--from` URL. Older configs keep working but follow `main`.
- Plugin installs: remove the `qpilot` marketplace and add it again with the new command. In Claude Code, turn on auto-update for it in `/plugin`, Marketplaces tab.

## [3.4.1] - 2026-12-11

### Added
- Codex marketplace fields (`policy`, `category`) on the plugin entry in `.claude-plugin/marketplace.json`.
- Plugin manifests for Codex (`.codex-plugin/plugin.json`) and Antigravity (`.antigravity-plugin/plugin.json` with `mcp_config.json`), so both can install qpilot with its skills from this repo.

### Fixed
- Skill folders in the install docs: Codex and OpenCode read `~/.agents/skills`, Antigravity reads `~/.gemini/config/skills`.

## [3.4.0] - 2026-12-11

### Added
- `plan_timesheet(date, project_id?)` drafts a day's timesheet from your meetings: declined, cancelled and all-day events are dropped, overlaps merged, one row per meeting and a last row for the rest of the shift. Clients that support MCP Apps show it as a form you edit, preview and submit; others get the draft to talk through in chat. It stops if the day is locked or already filed.
- Claude Code plugin with the short commands `/timesheet [date]` and `/unread`, and a `qpilot` skill with the rules for the tools. Install with `/plugin marketplace add Chitresh-code/qpilot-local` then `/plugin install qpilot@qpilot`.
- The same skills can be copied to Codex and OpenCode; `AGENT_INSTRUCTIONS.md` does it.

### Removed
- The `login` MCP prompt (`/mcp__qpilot__login`). Tools say when you are not signed in and the model calls `login` itself; asking "log in to qpilot" still works.

## [3.3.0] - 2026-12-11

### Changed
- The workspace tools connect to the team's hosted qpilot-server by default, so no `QPILOT_SERVER_URL` is needed. Set it to use another server, or to an empty string to turn the workspace tools off.

## [3.2.0] - 2026-12-11

### Changed
- Workspace sign-in works with qpilot-server 0.4.0 and later: `login` reads the completion code from the server's sign-in page in the ESS browser and sends it with the poll id, so only the browser that finished the Microsoft sign-in can collect the session. Older servers are no longer supported.
- The saved workspace session is checked with `GET /auth/me`, which public servers expose, instead of the Graph debug endpoint.

## [3.1.0] - 2026-12-11

### Added
- Workspace read tools `agenda`, `meeting_recap`, `catch_up` and `read_chat`, which read your Quarks calendar, Teams meetings and chats through qpilot-server. They need `QPILOT_SERVER_URL`; without it they say the workspace is not set up and the ESS tools work as before.
- `login` also signs in to qpilot-server, reusing the Microsoft sign-in from ESS in the same browser, so there is no second login. Its result has a `workspace` field. The session token is kept in `~/.qpilot/server_session` (mode 0600) and deleted when the server rejects it.
- Server instructions on filling a timesheet from the day's meetings.
- `httpx` is now a direct dependency.

## [3.0.0] - 2026-12-11

### Changed
- Renamed to **qpilot**. The repository is now `Chitresh-code/qpilot-local`, the command is `qpilot` and the MCP server key is `qpilot`. Tool names, arguments and results are unchanged.
- The home folder is now `~/.qpilot`. `~/.ess-autopilot` (or `~/.ess-timesheet`) is moved there on first start, so you stay signed in.
- The code is a `src/qpilot` package instead of one module.
- README and site say plainly that tool results reach your AI client and its model provider.

### Added
- Tool annotations: read only for the list and get tools, write for submit, apply and correct, destructive and idempotent for `edit_timesheet`.
- Server instructions telling the client to log in first and to show write previews before posting.
- `get_attendance` returns a `note` that suggested correction times are estimates.
- `AGENTS.md` with code conventions and how ESS works, and a `CLAUDE.md` that imports it.

### Migrating
1. `claude mcp remove ess-autopilot` (or delete its entry in your client's config).
2. Add `qpilot` as shown in the README: `uvx --from git+https://github.com/Chitresh-code/qpilot-local qpilot`.
3. Restart your client.

## [2.2.0] - 2026-12-11

### Added
- `get_attendance` tool: a month's attendance, counts per status, and days needing a correction (absent, missing out punch, fewer hours than 8 or a project's shift), with suggested times for `correct_attendance`.

## [2.1.0] - 2026-12-11

### Added
- `list_leaves` tool: leave types with your available days, plus pending leave requests.
- `apply_leave` tool: full days, date ranges, half days and Optional Holidays (dry run by default).
- `correct_attendance` tool: request a fix to a past weekday's in or out time (dry run by default).

## [2.0.0] - 2026-12-11

### Added
- `list_timesheets` tool: your filed rows with status and whether each can be edited, 20 per page.
- `edit_timesheet` tool: change a pending row's category, hours, task detail or shift (dry run by default).

### Changed
- Renamed the project from `ess-timesheet-mcp` to `ess-autopilot`: the repo, the package, the command and the MCP server name (`ess-autopilot`) all changed. Re-add the server under the new name.
- Browser data moved from `~/.ess-timesheet/` to `~/.ess-autopilot/`. The old folder is moved on first start, so you stay signed in.

## [1.0.0] - 2026-12-11

### Added
- MCP server with three tools: `login`, `get_timesheet_options` and `submit_timesheet` (dry run by default).
- Silent re-login from a saved Playwright browser profile, with session cookies kept in `~/.ess-timesheet/`.
- `login` MCP prompt, shown as a slash command in clients that support prompts.
- `ess-timesheet-mcp` command, runnable with `uvx` straight from GitHub.
- Setup configs for Claude Code, Claude Desktop, Codex, Antigravity and OpenCode.
- `AGENT_INSTRUCTIONS.md` so a coding agent can do the setup.
- Docs site on GitHub Pages.

[Unreleased]: https://github.com/Chitresh-code/qpilot-local/compare/v3.0.0...HEAD
[3.0.0]: https://github.com/Chitresh-code/qpilot-local/compare/v2.2.0...v3.0.0
[2.2.0]: https://github.com/Chitresh-code/ess-autopilot/compare/v2.1.0...v2.2.0
[2.1.0]: https://github.com/Chitresh-code/ess-autopilot/compare/v2.0.0...v2.1.0
[2.0.0]: https://github.com/Chitresh-code/ess-autopilot/compare/v1.0.0...v2.0.0
[1.0.0]: https://github.com/Chitresh-code/ess-autopilot/releases/tag/v1.0.0
