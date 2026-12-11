# AGENTS.md

Guidance for coding agents working in this repository. User-facing install steps for agents are in `AGENT_INSTRUCTIONS.md`; this file is for changing the code.

## Overview

A stdio MCP server that automates BreezingMinds ESS (`ess.breezingminds.com`): timesheets, leave and attendance. It also reads the Quarks Microsoft 365 workspace through qpilot-server, the hosted one by default or the one `QPILOT_SERVER_URL` names. It runs on the user's machine because ESS signs in through IAM SSO and the server drives the user's own browser session.

The package is `src/qpilot/`:

- `session.py`: home folder and its migration from older names, the Playwright context, cookies, `post_json` and the lock every tool holds. Other modules use it as `s.page`, `s.lock` and so on, because `page` is reassigned when the browser reopens.
- `server.py`: the `MCPServer`, its instructions, the shared tool annotations (`READ`, `WRITE`, `EDIT`) and the `login` tool.
- `ess/timesheets.py`, `ess/leave.py`, `ess/attendance.py`: the tools, each registered on the one `mcp` with an annotation.
- `ess/timesheet_plan.py`: `plan_timesheet`, which drafts a day from the agenda (pure `draft` and `shift_hours` do the work), and the `ui://` form resource served from `ui/timesheet.html` for clients that support MCP Apps.
- `workspace.py`: the qpilot-server client, `sign_in` (called by `login`: opens the server's Microsoft sign-in in the ESS browser, whose Microsoft cookie completes it without a prompt, then reads the completion code from the server's callback page and trades it at `POST /auth/poll` for the session token) and the four read tools, each one GET to a `/workspace/` endpoint. Graph logic lives in the server, not here.
- `__init__.py`: `main()` and `--selfcheck`, which covers the form builders, the attendance report, home migration, the workspace client against a fake server and the tool annotations.

Outside the package, `.claude-plugin/` with `.mcp.json`, `.codex-plugin/`, and `.antigravity-plugin/` with `mcp_config.json` make the repo a plugin for Claude Code, Codex and Antigravity, and `skills/` holds its agent skills (`/timesheet`, `/unread` and the `qpilot` rules), which other clients can copy. Check them with `claude plugin validate .`.

## Commands

```bash
uv sync && uv run playwright install chromium
uv run qpilot --selfcheck     # must print "selfcheck ok"
uv run qpilot                 # run the server over stdio
uvx --from git+https://github.com/Chitresh-code/qpilot-local@release qpilot --selfcheck   # check the published build
```

## How ESS works

- Laravel. Auth is the `brmind_session` and `XSRF-TOKEN` cookies plus the `_token` CSRF value from the page. Session cookies are saved to `cookies.json` next to the profile, mode 0600.
- Chromium is launched with `launch_persistent_context(..., channel="chromium")` in both headless and headed mode; the headless shell cannot decrypt the profile's cookies.
- Writes are multipart POSTs with `_token`, sent as an in-page fetch (`post_json`). Dropdowns that ESS fills by AJAX are read from the helper endpoints directly (`/get-project`, `/get-shifts-by-project`, `/get-project-locked-dates`) instead of waiting on the DOM.
- A rejected form comes back to its own page with an `.alert-danger`; a successful leave application lands on `/leave`.
- Attendance calendar data is JSON from `/events`; corrections post to `/events-store`.
- ESS shows dates as MM-DD-YYYY. Tools take and return YYYY-MM-DD.

## Rules

- Every write tool previews by default (`dry_run=True`) and returns exactly what it would send. Keep that for any new write tool.
- Test against the live ESS only in dry run unless the user says yes in chat to a real post.
- Never commit cookies, browser profiles, ESS pages or personal data.
- Every change bumps `version` in `pyproject.toml` (semver: major for broken setups or tool calls, minor for new tools or options, patch for fixes) and adds a `CHANGELOG.md` entry before commit. `README.md`, `AGENT_INSTRUCTIONS.md` and the site in `docs/` list the tools, so update them when tools change.
- Users install from the `release` branch, never `main`. Releasing is: tag `v<version>`, push the tag, `gh release create`; `.github/workflows/release-branch.yml` then moves `release` to that tag. Keep `@release` (or `#release` for Claude Code marketplaces) on every install command, and bump `version` in the three plugin manifests and `mcpb/manifest.json` with `pyproject.toml` (the release workflow refuses to pack a bundle whose version does not match the tag).
- Comments explain why, in their own terms; nothing in this repo refers to documents outside it.
- No em dashes, no emojis.
