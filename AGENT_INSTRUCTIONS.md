# Set up QPilot (instructions for coding agents)

You are a coding agent setting up QPilot, the `qpilot` MCP server, for the person you are working with.
It fills their BreezingMinds ESS timesheets, leave and attendance through a browser that signs in as them on their machine, and reads their Quarks calendar and Teams chats.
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
uvx --from git+https://github.com/Chitresh-code/qpilot-local@release playwright install chromium
uvx --from git+https://github.com/Chitresh-code/qpilot-local@release qpilot --selfcheck
```

The second command must print `selfcheck ok`. If it does not, stop and show the person the error.

## 3. Register the server with the client you are running in

Configure only the client you are (ask the person if you are unsure, or if they want more than one).
The server is always started with:

```
uvx --from git+https://github.com/Chitresh-code/qpilot-local@release qpilot
```

### Claude Code

Claude Code installs qpilot as a plugin, which brings the server and the `/timesheet` and `/unread` commands. If `claude mcp list` already shows `qpilot`, remove it first (`claude mcp remove qpilot --scope user`), or two copies of the server run. Then tell the person to type these two commands in Claude Code (you cannot run them for them):

```text
/plugin marketplace add Chitresh-code/qpilot-local#release
/plugin install qpilot@qpilot
```

Skip step 4 below for Claude Code; the plugin carries the commands.

### Claude Desktop

Prefer the extension: download https://github.com/Chitresh-code/qpilot-local/releases/latest/download/qpilot.mcpb and open it (`open qpilot.mcpb` on macOS, `start qpilot.mcpb` on Windows); the person clicks Install in Claude. If that is not possible, merge into `mcpServers` of `claude_desktop_config.json`
(macOS: `~/Library/Application Support/Claude/`, Windows: `%APPDATA%\Claude\`):

```json
"qpilot": {
  "command": "uvx",
  "args": ["--from", "git+https://github.com/Chitresh-code/qpilot-local@release", "qpilot"]
}
```

### Codex

Append to `~/.codex/config.toml` (the timeout covers the first interactive login):

```toml
[mcp_servers.qpilot]
command = "uvx"
args = ["--from", "git+https://github.com/Chitresh-code/qpilot-local@release", "qpilot"]
tool_timeout_sec = 330
```

### Antigravity

Merge into `mcpServers` of `~/.gemini/config/mcp_config.json`
(also reachable from Agent panel → `...` → MCP Servers → Manage MCP Servers → View raw config):

```json
"qpilot": {
  "command": "uvx",
  "args": ["--from", "git+https://github.com/Chitresh-code/qpilot-local@release", "qpilot"]
}
```

### OpenCode

Merge into `mcp` of `~/.config/opencode/opencode.json` (create the file with
`"$schema": "https://opencode.ai/config.json"` if it does not exist):

```json
"qpilot": {
  "type": "local",
  "command": ["uvx", "--from", "git+https://github.com/Chitresh-code/qpilot-local@release", "qpilot"],
  "enabled": true
}
```

### GitHub Copilot CLI

Run these; the plugin carries the server and the commands, so skip step 4:

```bash
copilot plugin marketplace add Chitresh-code/qpilot-local
copilot plugin install qpilot@qpilot
```

### VS Code (GitHub Copilot)

Merge into `servers` of the user `mcp.json` (macOS: `~/Library/Application Support/Code/User/mcp.json`, Windows: `%APPDATA%\Code\User\mcp.json`):

```json
"qpilot": {
  "type": "stdio",
  "command": "uvx",
  "args": ["--from", "git+https://github.com/Chitresh-code/qpilot-local@release", "qpilot"]
}
```

After editing a JSON or TOML file, check it still parses.

## 4. Add the short commands (Codex, OpenCode, Antigravity, VS Code)

The `/timesheet` and `/unread` commands are agent skills in the repo's `skills/` folder. Copy them into the client's skills folder, without touching other skills there:

```bash
tmp=$(mktemp -d) && git clone --depth 1 --branch release https://github.com/Chitresh-code/qpilot-local "$tmp/qpilot-local"
mkdir -p ~/.agents/skills && cp -R "$tmp/qpilot-local/skills/"* ~/.agents/skills/                    # Codex and OpenCode
mkdir -p ~/.gemini/config/skills && cp -R "$tmp/qpilot-local/skills/"* ~/.gemini/config/skills/      # Antigravity
mkdir -p ~/.copilot/skills && cp -R "$tmp/qpilot-local/skills/"* ~/.copilot/skills/                  # VS Code
rm -rf "$tmp"
```

Run only the line for the client you configured. Other clients without skills work fine; the person asks in plain words instead.

## 5. Finish

Tell the person:

1. Restart the client so it loads the new server. If an older `ess-autopilot` or `ess-timesheet` server is configured, remove it first; the sign-in carries over.
2. Sign in once: ask "log in to QPilot". A browser window opens; they sign in there with their Quarks account. Later sign-ins are silent, and QPilot signs in by itself when needed.
3. Try it: type `/timesheet` (or ask "fill today's timesheet from my meetings"), or `/unread` for unread Teams chats. Nothing is filed or sent until they say yes to the preview.
4. The guides are at https://chitresh-code.github.io/qpilot-local/
