# ESS timesheet MCP

MCP server that fills BreezingMinds ESS (`ess.breezingminds.com`) timesheets through a saved Playwright browser profile.
Each person runs it on their own machine, signed in as themselves.

ESS has no token API: it uses a session cookie + CSRF token. The profile (`~/.ess-timesheet/profile`,
override with `ESS_PROFILE_DIR`) stays signed in to IAM, so expired ESS sessions renew silently.
Because Chromium drops session-only cookies on close, breezingminds cookies are also kept in
`~/.ess-timesheet/cookies.json` (mode 0600). Treat that file like a password; delete it to log out.
Nothing leaves your machine except requests to ESS.

Docs: https://chitresh-code.github.io/ess-timesheet-mcp/

## Quick setup with your coding agent

Paste this into Claude Code, Codex, Antigravity or OpenCode:

```text
Follow the instructions in https://raw.githubusercontent.com/Chitresh-code/ess-timesheet-mcp/refs/heads/main/AGENT_INSTRUCTIONS.md to set up the ess-timesheet MCP server for me.
```

Or set it up by hand with the steps below.

## Tools

1. `login` – silent re-login if possible; otherwise opens a browser window and waits up to 5 min for you to sign in.
2. `get_timesheet_options(project_id?)` – projects, categories, and per project its shifts and locked dates (last 60 days).
3. `submit_timesheet(project_id, date, entries, shift="", dry_run=True)` – `date` is `YYYY-MM-DD`;
   `entries` is `[{"category_id": "294", "hours": 8, "task_detail": "..."}]`. Set `dry_run=false` to actually post.

## Slash command

The server also exposes a `login` prompt, which clients that support MCP prompts show as a slash command.
In Claude Code it is `/mcp__ess-timesheet__login`; in other clients, type `/` and look for `login` under ess-timesheet,
or just ask "log in to ESS".

## Install (once)

Needs [uv](https://docs.astral.sh/uv/) (`brew install uv`). Then download the browser Playwright drives:

```bash
uvx --from git+https://github.com/Chitresh-code/ess-timesheet-mcp playwright install chromium
```

The first `login` call opens a browser window for you to sign in; after that it is silent.
The first login can take a few minutes, so Codex's config below raises its tool timeout.

## Add to your client

All clients run the same command: `uvx --from git+https://github.com/Chitresh-code/ess-timesheet-mcp ess-timesheet-mcp`.

### Claude Code

```bash
claude mcp add --scope user ess-timesheet -- uvx --from git+https://github.com/Chitresh-code/ess-timesheet-mcp ess-timesheet-mcp
```

### Claude Desktop

`claude_desktop_config.json` (Settings → Developer → Edit Config):

```json
{
  "mcpServers": {
    "ess-timesheet": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/Chitresh-code/ess-timesheet-mcp", "ess-timesheet-mcp"]
    }
  }
}
```

### Codex

`~/.codex/config.toml`:

```toml
[mcp_servers.ess-timesheet]
command = "uvx"
args = ["--from", "git+https://github.com/Chitresh-code/ess-timesheet-mcp", "ess-timesheet-mcp"]
tool_timeout_sec = 330
```

### Antigravity

Agent panel → `...` → MCP Servers → Manage MCP Servers → View raw config (`mcp_config.json`):

```json
{
  "mcpServers": {
    "ess-timesheet": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/Chitresh-code/ess-timesheet-mcp", "ess-timesheet-mcp"]
    }
  }
}
```

### OpenCode

`opencode.json` (project) or `~/.config/opencode/opencode.json`:

```json
{
  "$schema": "https://opencode.ai/config.json",
  "mcp": {
    "ess-timesheet": {
      "type": "local",
      "command": ["uvx", "--from", "git+https://github.com/Chitresh-code/ess-timesheet-mcp", "ess-timesheet-mcp"],
      "enabled": true
    }
  }
}
```

## Develop

```bash
uv sync && uv run playwright install chromium
uv run ess-timesheet-mcp --selfcheck
```

Update to the latest version: `uvx --refresh --from git+https://github.com/Chitresh-code/ess-timesheet-mcp ess-timesheet-mcp --selfcheck`, then restart your client (uvx caches the git build).

## License

[MIT](LICENSE). Not an official BreezingMinds product. See [CHANGELOG.md](CHANGELOG.md) and [CONTRIBUTING.md](CONTRIBUTING.md).
