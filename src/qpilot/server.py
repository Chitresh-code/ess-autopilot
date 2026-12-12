"""The MCP server object, its instructions and the login tool."""
from mcp.server.apps import Apps
from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from qpilot import session as s

INSTRUCTIONS = """Automates BreezingMinds ESS for the signed-in user (timesheets, leave and attendance) and reads their Quarks workspace (calendar, Teams meetings and chats) and sends Teams messages and email for them.
If a tool says there is no ESS session or the user is not signed in, call `login` (it may open a browser window for the user to sign in). One login covers ESS and the workspace.
Write tools (submit_timesheet, edit_timesheet, apply_leave, correct_attendance) preview by default. Show the preview to the user and only call again with dry_run=false after they say yes.
Dates are YYYY-MM-DD and times are 24h HH:MM. Attendance suggestions are estimates; let the user confirm them.
To fill a timesheet from meetings, call `plan_timesheet` for the day. If the client shows its form, the user edits and submits there; otherwise show the draft as a table, ask for categories and changes, then show a `submit_timesheet` preview.
Sending is two steps. `prepare_message` or `prepare_email` returns a preview; show it in full, and call `send_draft` with its draft id and preview only after the user says to send it, in a later reply. Never prepare and send in one reply, and never send text the user has not seen. To change a draft, prepare a new one and discard the old."""

# Every ESS tool talks to an outside system, hence open_world_hint on all of them.
READ = ToolAnnotations(read_only_hint=True, open_world_hint=True)
WRITE = ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=False, open_world_hint=True)
EDIT = ToolAnnotations(read_only_hint=False, destructive_hint=True, idempotent_hint=True, open_world_hint=True)
# Sending cannot be undone or safely repeated, so clients that ask before destructive tools ask here.
SEND = ToolAnnotations(read_only_hint=False, destructive_hint=True, idempotent_hint=False, open_world_hint=True)

# An empty Apps extension only advertises MCP Apps support, so clients load the plan_timesheet form;
# the form and its tool register on `mcp` directly because they live in modules imported after this one.
mcp = MCPServer("qpilot", instructions=INSTRUCTIONS, extensions=[Apps()])


# login opens a window when IAM needs it, so it is not read only; repeating it is harmless.
@mcp.tool(annotations=ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=True, open_world_hint=True))
async def login() -> dict:
    """Log in to ESS and the Quarks workspace. Reuses the saved browser profile silently; if IAM needs
    a login, opens a visible browser window and waits (up to 5 min) for the user to sign in."""
    from qpilot.workspace import sign_in  # imported here because workspace registers its tools on this module's mcp
    async with s.lock:
        await s.open_browser(headless=True)
        if await s.try_silent():
            return {"logged_in": True, "how": "silent (saved session)", "workspace": await sign_in()}
        await s.open_browser(headless=False)
        if not await s.try_silent():
            await s.page.bring_to_front()
            await s.page.wait_for_url(lambda u: s.on_ess(u), timeout=s.LOGIN_TIMEOUT_S * 1000)
            await s.save_cookies()  # before closing: session-only cookies die with the browser
        await s.open_browser(headless=True)  # back to headless; profile now holds the session
        if not await s.try_silent():
            raise RuntimeError("Login finished but ESS session not found.")
        return {"logged_in": True, "how": "interactive", "workspace": await sign_in()}
