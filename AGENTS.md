# AGENTS.md

Guidance for coding agents working in this repository. User-facing install steps for agents are in `AGENT_INSTRUCTIONS.md`; this file is for changing the code.

## Overview

A stdio MCP server that automates BreezingMinds ESS (`ess.breezingminds.com`): timesheets, leave and attendance. It runs on the user's machine because ESS signs in through IAM SSO and the server drives the user's own browser session. Published as `ess-autopilot` (to be renamed `qpilot`).

The whole server is `ess_mcp.py`: path setup, the Playwright session, ESS helpers and the `@mcp.tool()` functions. Packaging is hatchling and the wheel only includes that module.

## Commands

```bash
uv sync && uv run playwright install chromium
uv run ess-autopilot --selfcheck     # must print "selfcheck ok"
uv run ess-autopilot                 # run the server over stdio
uvx --refresh --from git+https://github.com/Chitresh-code/ess-autopilot ess-autopilot --selfcheck   # check the published build
```

## How ESS works

- Laravel. Auth is the `brmind_session` and `XSRF-TOKEN` cookies plus the `_token` CSRF value from the page. Session cookies are saved to `cookies.json` next to the profile, mode 0600.
- Chromium is launched with `launch_persistent_context(..., channel="chromium")` in both headless and headed mode; the headless shell cannot decrypt the profile's cookies.
- Writes are multipart POSTs with `_token`, sent as an in-page fetch (`_post_json`). Dropdowns that ESS fills by AJAX are read from the helper endpoints directly (`/get-project`, `/get-shifts-by-project`, `/get-project-locked-dates`) instead of waiting on the DOM.
- A rejected form comes back to its own page with an `.alert-danger`; a successful leave application lands on `/leave`.
- Attendance calendar data is JSON from `/events`; corrections post to `/events-store`.
- ESS shows dates as MM-DD-YYYY. Tools take and return YYYY-MM-DD.

## Rules

- Every write tool previews by default (`dry_run=True`) and returns exactly what it would send. Keep that for any new write tool.
- Test against the live ESS only in dry run unless the user says yes in chat to a real post.
- Never commit cookies, browser profiles, ESS pages or personal data.
- Every change bumps `version` in `pyproject.toml` (semver: major for broken setups or tool calls, minor for new tools or options, patch for fixes) and adds a `CHANGELOG.md` entry before commit. `README.md`, `AGENT_INSTRUCTIONS.md` and the site in `docs/` list the tools, so update them when tools change.
- Comments explain why, in their own terms; nothing in this repo refers to documents outside it.
- No em dashes, no emojis.
