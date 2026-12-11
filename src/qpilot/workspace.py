"""Quarks workspace tools (Microsoft 365 calendar, Teams meetings and chats), read through qpilot-server.

The server holds the Microsoft tokens; this machine only keeps an opaque qpilot session token, which
works only against qpilot-server and can be revoked there. Each tool is one call to a server endpoint.
"""
import os
from datetime import datetime
from urllib.parse import quote

import httpx
from playwright.async_api import Error as PlaywrightError

from qpilot import session as s
from qpilot.server import READ, mcp

# The pilot is invite only, so everyone uses the team's hosted server; the variable points at another one, or turns the workspace off when empty.
SERVER_URL = os.environ.get("QPILOT_SERVER_URL", "https://qpilot-server.fastapicloud.dev").rstrip("/")
TOKEN = s.PROFILE.parent / "server_session"
TIMEOUT_S = 90  # a meeting recap fetches the transcript and chat from Graph in one request
SIGN_IN_WAIT_S = 60


class NotSignedIn(Exception):
    pass


class ServerError(Exception):
    pass


def _save(token: str) -> None:
    # Created with 0600 so the token is never readable by other users, even for a moment.
    fd = os.open(TOKEN, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(token)


async def _call(method: str, path: str, params: dict | None = None, auth: bool = True, body: dict | None = None) -> tuple[int, dict]:
    if not SERVER_URL:
        raise ServerError("The workspace is not set up: QPILOT_SERVER_URL is empty in the MCP config.")
    headers = {}
    if auth:
        token = TOKEN.read_text().strip() if TOKEN.exists() else ""
        if not token:
            raise NotSignedIn()
        headers["Authorization"] = f"Bearer {token}"
    params = {k: v for k, v in (params or {}).items() if v is not None}
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT_S) as http:
            r = await http.request(method, SERVER_URL + path, params=params, headers=headers, json=body)
    except httpx.HTTPError as e:
        raise ServerError(f"qpilot-server is not reachable: {type(e).__name__}") from e
    body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    if r.status_code == 401 and auth:
        TOKEN.unlink(missing_ok=True)  # expired or revoked: forget it so the next login starts clean
        raise NotSignedIn()
    if r.status_code >= 400:
        err = body.get("error") or {}
        raise ServerError(err.get("message") or f"qpilot-server returned {r.status_code}")
    return r.status_code, body.get("data", body)


async def sign_in() -> str:
    """Sign in to qpilot-server in the ESS browser, which `login` has just signed in. ESS signs in
    through the user's Quarks Microsoft account, so the profile's Microsoft cookie completes the
    server's sign-in without a prompt. Returns a status for the login result; never raises, so a
    workspace problem cannot fail the ESS login."""
    try:
        if TOKEN.exists():
            try:
                await _call("GET", "/auth/me")  # proves the saved session still works
                return "signed in (saved session)"
            except NotSignedIn:
                pass
        _, start = await _call("POST", "/auth/start", auth=False)
        try:
            await s.page.goto(start["login_url"])
        except PlaywrightError:
            pass  # the redirect chain can abort the first navigation; waiting for the code below decides
        # The server hands out the session only with the code its callback page shows, so only the
        # browser that finished the Microsoft sign-in can collect it.
        try:
            code = await s.page.get_attribute("#completion-code", "data-code", timeout=SIGN_IN_WAIT_S * 1000)
        except PlaywrightError:
            # shortcut: a Microsoft prompt (MFA, account picker) is not shown in the headless browser; add a headed retry if users hit it.
            return "not signed in: Microsoft wanted input that the background browser cannot show."
        status, data = await _call("POST", "/auth/poll", auth=False, body={"poll_id": start["poll_id"], "completion_code": code})
        if status == 202:
            return "not signed in: the server has not finished the sign-in; call login again."
        _save(data["session_token"])
        return "signed in"
    except ServerError as e:
        return f"not signed in: {e}"


async def _guarded(path: str, **params) -> dict:
    try:
        return (await _call("GET", path, params))[1]
    except NotSignedIn:
        return {"signed_in": False, "next": "Call `login` to sign in; it covers ESS and the workspace."}
    except ServerError as e:
        return {"error": str(e)}


@mcp.tool(annotations=READ)
async def agenda(start: str | None = None, end: str | None = None, tz: str = "UTC") -> dict:
    """Calendar events from `start` to `end` (YYYY-MM-DD, inclusive; default today, at most 31 days),
    times shown in `tz` (an IANA name such as Asia/Kolkata)."""
    return await _guarded("/workspace/agenda", start=start or datetime.now().date().isoformat(), end=end, tz=tz)


@mcp.tool(annotations=READ)
async def meeting_recap(meeting: str, tz: str = "UTC") -> dict:
    """Source material to recap a Teams meeting from the last 30 days: participants, the meeting chat
    and the transcript as speaker turns. `meeting` is words from its subject (the latest match wins)
    or an event id from `agenda`. Write the summary yourself and say when a transcript is missing."""
    return await _guarded("/workspace/meetings/recap", query=meeting, tz=tz)


@mcp.tool(annotations=READ)
async def catch_up(since: str | None = None) -> dict:
    """Teams chats with messages the user has not read, since `since` (ISO date or time; default the
    last 24 hours). Each chat lists only its unread messages."""
    return await _guarded("/workspace/chats/catch-up", since=since)


@mcp.tool(annotations=READ)
async def read_chat(chat_id: str, since: str | None = None) -> dict:
    """Messages in one Teams chat (an id from `catch_up`) since `since` (ISO date or time; default the
    last 24 hours), oldest first."""
    return await _guarded(f"/workspace/chats/{quote(chat_id, safe='')}/messages", since=since)
