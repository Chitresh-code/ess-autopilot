# Set up the qpilot (instructions for coding agents)

You are a coding agent setting up the `qpilot` MCP server for the person you are working with.
It fills BreezingMinds ESS timesheets through a browser that signs in as them, on their machine.
Follow these steps in order. Tell the person what you are doing at each step.

## Rules

- Add the server to the existing config; never overwrite or delete other MCP servers already in it.
- Back up any config file before you edit it (copy it to `<file>.bak`).
- Never ask for, type or store the person's ESS or IAM password. They sign in themselves in a browser window.
- Do not read or change `~/.qpilot/` (it holds their session cookies).
- Ask before installing anything system-wide (uv).

## 1. Make sure `uv` is installed

```bash
uv --version
```

If it is missing, ask the person, then install it:
- macOS: `brew install uv` (or `curl -LsSf https://astral.sh/uv/install.sh | sh`)
- Linux: `curl -LsSf https://astral.sh/uv/install.sh | sh`
- Windows (PowerShell): `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`

## 2. Install the browser and check the server runs

```bash
uvx --from git+https://github.com/Chitresh-code/qpilot-local playwright install chromium
uvx --refresh --from git+https://github.com/Chitresh-code/qpilot-local qpilot --selfcheck
```

The second command must print `selfcheck ok`. If it does not, stop and show the person the error.

## 3. Register the server with the client you are running in

Configure only the client you are (ask the person if you are unsure, or if they want more than one).
The server is always started with:

```
uvx --from git+https://github.com/Chitresh-code/qpilot-local qpilot
```

### Claude Code

```bash
claude mcp add --scope user qpilot -- uvx --from git+https://github.com/Chitresh-code/qpilot-local qpilot
```

### Claude Desktop

Merge into `mcpServers` of `claude_desktop_config.json`
(macOS: `~/Library/Application Support/Claude/`, Windows: `%APPDATA%\Claude\`):

```json
"qpilot": {
  "command": "uvx",
  "args": ["--from", "git+https://github.com/Chitresh-code/qpilot-local", "qpilot"]
}
```

### Codex

Append to `~/.codex/config.toml` (the timeout covers the first interactive login):

```toml
[mcp_servers.qpilot]
command = "uvx"
args = ["--from", "git+https://github.com/Chitresh-code/qpilot-local", "qpilot"]
tool_timeout_sec = 330
```

### Antigravity

Merge into `mcpServers` of `~/.gemini/antigravity/mcp_config.json`
(also reachable from Agent panel → `...` → MCP Servers → Manage MCP Servers → View raw config):

```json
"qpilot": {
  "command": "uvx",
  "args": ["--from", "git+https://github.com/Chitresh-code/qpilot-local", "qpilot"]
}
```

### OpenCode

Merge into `mcp` of `~/.config/opencode/opencode.json` (create the file with
`"$schema": "https://opencode.ai/config.json"` if it does not exist):

```json
"qpilot": {
  "type": "local",
  "command": ["uvx", "--from", "git+https://github.com/Chitresh-code/qpilot-local", "qpilot"],
  "enabled": true
}
```

After editing a JSON or TOML file, check it still parses.

## 4. Finish

Tell the person:

1. Restart the client so it loads the new server. If an older `ess-autopilot` or `ess-timesheet` server is configured, remove it first; the sign-in carries over.
2. Sign in once: run the `login` slash command (Claude Code: `/mcp__qpilot__login`) or ask
   "log in to ESS". A browser window opens; they sign in there. Later logins are silent.
3. Then they can ask things like "fill today's timesheet for project X: 8h coding on …".
   `submit_timesheet`, `edit_timesheet`, `apply_leave` and `correct_attendance` only preview (`dry_run`)
   unless they confirm the change.
