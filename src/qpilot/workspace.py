"""Quarks workspace tools (Microsoft 365 calendar, Teams meetings, chats and mail), through qpilot-server.

The server holds the Microsoft tokens; this machine only keeps an opaque qpilot session token, which
works only against qpilot-server and can be revoked there. Each tool is one call to a server endpoint.
"""
import os
from datetime import datetime
from urllib.parse import quote

import httpx
from mcp.server.mcpserver import Context
from mcp.shared.exceptions import NoBackChannelError
from playwright.async_api import Error as PlaywrightError
from pydantic import BaseModel, Field

from qpilot import session as s
from qpilot.server import READ, SEND, WRITE, mcp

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


async def _draft(body: dict) -> dict:
    try:
        data = (await _call("POST", "/workspace/drafts", body=body))[1]
    except NotSignedIn:
        return {"signed_in": False, "next": "Call `login` to sign in; it covers ESS and the workspace."}
    except ServerError as e:
        return {"error": str(e)}
    data["next"] = "Show this preview to the user word for word. Call send_draft only after they say to send it."
    return data


@mcp.tool(annotations=WRITE)
async def prepare_message(text: str, chat_id: str | None = None, to: str | None = None) -> dict:
    """Prepares a Teams message without sending it. Give `chat_id` (from `catch_up` or `read_chat`)
    to reply in that chat, or `to` (an email address) to message one person directly. Returns a
    draft id and a preview; nothing is sent until `send_draft`."""
    return await _draft({"kind": "chat", "chat_id": chat_id, "to_person": to, "text": text})


@mcp.tool(annotations=WRITE)
async def prepare_email(to: list[str], subject: str, body: str, cc: list[str] | None = None) -> dict:
    """Prepares a plain-text email from the user without sending it. Returns a draft id and a
    preview; nothing is sent until `send_draft`."""
    return await _draft({"kind": "mail", "to": to, "cc": cc or [], "subject": subject, "body": body})


class Confirm(BaseModel):
    send: bool = Field(description="Send it now")


def _summary(preview: dict) -> str:
    if preview.get("kind") == "mail":
        return f"Send the email \"{preview['subject']}\" to {', '.join(preview['to'])}?"
    return f"Send this Teams message to {preview['to']}?\n\n{preview['text'][:300]}"


@mcp.tool(annotations=SEND)
async def send_draft(draft_id: str, preview: dict, ctx: Context) -> dict:
    """Sends a draft from `prepare_message` or `prepare_email`, exactly as it was previewed. Only
    call this after the user has read the preview and said to send it. `preview` is the preview
    returned with the draft, used to word the confirmation the user is asked."""
    caps = ctx.request_context.session.client_capabilities
    # The user's own click is the confirmation where the client can ask. Elsewhere the client's tool
    # approval prompt for this destructive tool is the check, so the model cannot send on its own.
    if caps is not None and caps.elicitation is not None:
        try:
            answer = await ctx.elicit(_summary(preview), Confirm)
        except NoBackChannelError:
            # shortcut: the 2026-07-28 protocol asks through an input-required result instead; support it once a client speaks it.
            return {"sent": False, "error": "This client cannot show the send confirmation, so nothing was sent."}
        if answer.action != "accept" or not answer.data.send:
            return {"sent": False, "note": "The user did not confirm. The draft is kept for ten minutes."}
    try:
        return (await _call("POST", f"/workspace/drafts/{quote(draft_id, safe='')}/send"))[1]
    except NotSignedIn:
        return {"signed_in": False, "next": "Call `login`, then prepare the draft again."}
    except ServerError as e:
        return {"sent": False, "error": str(e)}


@mcp.tool(annotations=WRITE)
async def discard_draft(draft_id: str) -> dict:
    """Throws away a prepared draft without sending it."""
    try:
        return (await _call("DELETE", f"/workspace/drafts/{quote(draft_id, safe='')}"))[1]
    except (NotSignedIn, ServerError) as e:
        return {"deleted": False, "error": str(e) or "not signed in"}
