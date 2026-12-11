"""ess-autopilot: MCP server that automates BreezingMinds ESS (timesheets for now).

ESS has no token API: it uses a Laravel session cookie + CSRF token. A Playwright
browser profile saved on disk stays signed in to IAM, so ESS sessions renew silently.
Chromium drops session-only cookies (IAM's login cookie) on close, so breezingminds cookies are
also saved to cookies.json (mode 0600) and restored on launch. They never leave this machine.
"""
import asyncio
import json
import os
from datetime import datetime, timedelta
from pathlib import Path

from mcp.server.mcpserver import MCPServer
from playwright.async_api import Error as PlaywrightError, async_playwright

BASE = "https://ess.breezingminds.com"
_OLD_HOME, _HOME = Path.home() / ".ess-timesheet", Path.home() / ".ess-autopilot"
if _OLD_HOME.is_dir() and not _HOME.exists():
    _OLD_HOME.rename(_HOME)  # keep sign-ins from before the rename to ess-autopilot
PROFILE = Path(os.environ.get("ESS_PROFILE_DIR", _HOME / "profile"))
COOKIES = PROFILE.parent / "cookies.json"
LOGIN_TIMEOUT_S = 300

mcp = MCPServer("ess-autopilot")
_pw = _ctx = _page = None
_headless = None
_lock = asyncio.Lock()


async def _open(headless: bool):
    global _pw, _ctx, _page, _headless
    if _ctx and _headless == headless:
        return
    if _ctx:
        await _ctx.close()
    _pw = _pw or await async_playwright().start()
    PROFILE.mkdir(parents=True, exist_ok=True)
    # Same full-Chromium binary headed and headless: headless-shell can't decrypt cookies Chromium saved.
    _ctx = await _pw.chromium.launch_persistent_context(str(PROFILE), headless=headless, channel="chromium")
    if COOKIES.exists():
        await _ctx.add_cookies(json.loads(COOKIES.read_text()))
    _page = _ctx.pages[0] if _ctx.pages else await _ctx.new_page()
    _headless = headless


async def _save_cookies() -> None:
    cookies = [c for c in await _ctx.cookies() if c["domain"].endswith("breezingminds.com")]
    fd = os.open(COOKIES, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(cookies, f)


def _on_ess(url: str) -> bool:
    return url.startswith(BASE) and "/login" not in url


async def _try_silent() -> bool:
    """Open ESS; if logged out, bounce through IAM, which succeeds if the IAM session is alive."""
    await _page.goto(f"{BASE}/timesheet/add")
    if not _on_ess(_page.url):
        try:
            await _page.goto(f"{BASE}/login/breezingminds", wait_until="commit")
        except PlaywrightError:
            pass  # redirect chain can abort the initial navigation; we check where we landed below
        await _page.wait_for_load_state("networkidle")
    if _on_ess(_page.url):
        await _save_cookies()
        return True
    return False


async def _session() -> None:
    """Ensure a live ESS session, headless. Raises if a human login is needed."""
    await _open(headless=True)
    if not await _try_silent():
        raise RuntimeError("Not logged in to ESS. Call the `login` tool first.")


async def _timesheet_page() -> None:
    await _session()
    if not _page.url.startswith(f"{BASE}/timesheet/add"):
        await _page.goto(f"{BASE}/timesheet/add")


# Clients show MCP prompts as slash commands (Claude Code: /mcp__ess-autopilot__login).
@mcp.prompt(name="login", description="Sign in to ESS (opens a browser window if needed)")
def login_prompt() -> str:
    return "Call the ess-autopilot `login` tool now and tell me whether I'm signed in."


@mcp.tool()
async def login() -> dict:
    """Log in to ESS. Reuses the saved browser profile silently; if IAM needs a login,
    opens a visible browser window and waits (up to 5 min) for the user to sign in."""
    async with _lock:
        await _open(headless=True)
        if await _try_silent():
            return {"logged_in": True, "how": "silent (saved session)"}
        await _open(headless=False)
        if not await _try_silent():
            await _page.bring_to_front()
            await _page.wait_for_url(lambda u: _on_ess(u), timeout=LOGIN_TIMEOUT_S * 1000)
            await _save_cookies()  # before closing: session-only cookies die with the browser
        await _open(headless=True)  # back to headless; profile now holds the session
        if not await _try_silent():
            raise RuntimeError("Login finished but ESS session not found.")
        return {"logged_in": True, "how": "interactive"}


async def _projects() -> list[dict]:
    res = await _post_json("/get-project", {"q": "", "id": "", "project": "self"})
    return [{"id": str(x["id"]), "name": x["text"]} for x in res["body"]]


async def _project_info(project_id: str) -> dict:
    shifts = (await _post_json("/get-shifts-by-project", {"project_id": project_id}))["body"]
    locked = (await _post_json("/get-project-locked-dates", {"project_id": project_id}))["body"]
    return {"shifts": [x["shift_duration"] for x in shifts if x.get("shift_duration")],
            # shortcut: only the last 60 days of locked dates, to keep tool output small; widen if needed.
            "locked_dates": [d for d in map(_iso, locked.get("locked_dates", []))
                             if d >= (datetime.now() - timedelta(days=60)).strftime("%Y-%m-%d")]}


def _iso(ddmmyyyy: str) -> str:
    return datetime.strptime(ddmmyyyy, "%d-%m-%Y").strftime("%Y-%m-%d")


async def _categories() -> dict[str, str]:
    return dict(await _page.eval_on_selector(
        '[name="timesheet[1][categoryId]"]',
        "s => [...s.options].filter(o => o.value).map(o => [o.value, o.text.trim()])"))


@mcp.tool()
async def get_timesheet_options(project_id: str | None = None) -> dict:
    """Return what can go in a timesheet: your projects, work categories, and per project
    its shift options and locked dates (can't be filled). Pass project_id to limit to one."""
    async with _lock:
        await _timesheet_page()
        projects = [p for p in await _projects() if project_id in (None, p["id"])]
        if not projects:
            raise ValueError(f"Unknown project_id {project_id}")
        for p in projects:
            p.update(await _project_info(p["id"]))
        cats = [{"id": k, "name": v} for k, v in (await _categories()).items()]
        return {"date_format": "YYYY-MM-DD", "projects": projects, "categories": cats}


async def _post_json(path: str, fields: dict) -> object:
    """POST multipart form from inside the page so cookies + CSRF come from the live session."""
    return await _page.evaluate(
        """async ([url, fields]) => {
            const fd = new FormData();
            fd.append('_token', document.querySelector('input[name=_token]').value);
            for (const [k, v] of fields) fd.append(k, v);
            const r = await fetch(url, {method: 'POST', body: fd,
                headers: {'X-Requested-With': 'XMLHttpRequest', 'Accept': 'application/json'}});
            const text = await r.text();
            try { return {status: r.status, body: JSON.parse(text)}; }
            catch { return {status: r.status, body: text.slice(0, 2000)}; }
        }""",
        [BASE + path, list(fields.items()) if isinstance(fields, dict) else fields],
    )


def build_fields(user_id: str, project_id: str, date: str, shift: str, entries: list[dict],
                 categories: dict[str, str], shifts: list[str], locked: list[str]) -> list[tuple[str, str]]:
    """Build the /timesheet/store form, mirroring what the ESS page sends."""
    day = datetime.strptime(date, "%Y-%m-%d").strftime("%d-%m-%Y")
    if date in locked:
        raise ValueError(f"{date} is locked for this project; request an unlock in ESS")
    if shifts and shift not in shifts:
        raise ValueError(f"shift must be one of {shifts}")
    if not entries:
        raise ValueError("entries must not be empty")
    fields = [("id", ""), ("user_id", user_id), ("projectId", project_id),
              ("date", day), ("shiftDuration", shift)]
    for i, e in enumerate(entries, 1):
        cat = str(e["category_id"])
        if cat not in categories:
            raise ValueError(f"Unknown category_id {cat}")
        hours = float(e["hours"])
        if not 0 < hours <= 24:
            raise ValueError(f"hours must be in (0, 24], got {hours}")
        detail = str(e.get("task_detail", "")).strip()
        if not detail:
            raise ValueError("task_detail is required")
        fields += [(f"timesheet[{i}][categoryId]", cat),
                   (f"timesheet[{i}][total_hours]", f"{hours:g}"),
                   (f"timesheet[{i}][task_detail]", detail)]
    # The page also appends each row's category *name* (see its submit handler).
    fields += [("selectedCategory[]", categories[str(e["category_id"])]) for e in entries]
    return fields


@mcp.tool()
async def submit_timesheet(project_id: str, date: str, entries: list[dict], shift: str = "",
                           dry_run: bool = True) -> dict:
    """Fill one day's timesheet for a project.

    date: YYYY-MM-DD. shift: one of the project's shifts (required if it has any).
    entries: [{"category_id": "294", "hours": 8, "task_detail": "..."}], one per row.
    dry_run (default True): return the form that would be sent without sending it.
    """
    async with _lock:
        await _timesheet_page()
        user_id = await _page.input_value('input[name="user_id"]')
        if project_id not in {p["id"] for p in await _projects()}:
            raise ValueError(f"Unknown project_id {project_id}")
        info = await _project_info(project_id)
        fields = build_fields(user_id, project_id, date, shift, entries, await _categories(),
                              info["shifts"], info["locked_dates"])
        if dry_run:
            return {"dry_run": True, "would_post": f"{BASE}/timesheet/store", "fields": fields}
        res = await _post_json("/timesheet/store", fields)
        res["ok"] = res["status"] == 200 and isinstance(res["body"], dict) and bool(res["body"].get("success"))
        return res


@mcp.tool()
async def list_timesheets(page: int = 1) -> dict:
    """List your filed timesheet rows, newest first, 20 per page.

    Each row has id, project, date (dd-mm-yyyy), category, task_detail (may be cut short
    by ESS; edit_timesheet shows the full text), hours, status and editable.
    """
    async with _lock:
        await _session()
        await _page.goto(f"{BASE}/timesheet?page={int(page)}")
        return await _page.evaluate("""() => ({
            showing: (document.body.innerText.match(/Showing .*? items\\./) || [''])[0],
            rows: [...document.querySelectorAll('table tbody tr')].map(tr => {
                const td = [...tr.querySelectorAll('td')].map(c => c.innerText.trim());
                const view = tr.querySelector('a[title=View]'), edit = tr.querySelector('a[title=Edit]');
                return {id: (view || edit)?.href.split('/').pop(), project: td[0], date: td[1],
                        category: td[2], task_detail: td[3], hours: td[4], status: td[5], editable: !!edit};
            }).filter(r => r.id),
        })""")


@mcp.tool()
async def edit_timesheet(timesheet_id: str, category_id: str | None = None, hours: float | None = None,
                         task_detail: str | None = None, shift: str | None = None,
                         dry_run: bool = True) -> dict:
    """Edit one pending timesheet row (ids come from list_timesheets). Approved rows can't be edited.

    Only the fields you pass change; the rest keep their current values.
    dry_run (default True): return the current row and the form that would be sent without sending it.
    """
    async with _lock:
        await _session()
        await _page.goto(f"{BASE}/timesheet/edit/{int(timesheet_id)}")
        await _page.wait_for_load_state("networkidle")  # shift options load by ajax after render
        form = await _page.evaluate("""() => {
            const f = document.querySelector('#formBasicDetails');
            if (!f) return null;
            const opts = s => [...f.querySelectorAll(`select[name=${s}] option`)].filter(o => o.value)
                .map(o => [o.value, o.textContent.trim()]);
            return {fields: [...new FormData(f)], categories: opts('categoryId'), shifts: opts('shiftDuration')};
        }""")
        if not form:
            raise ValueError(f"Timesheet {timesheet_id} can't be edited (not found or not pending)")
        current = {k: v for k, v in form["fields"] if k != "_token"}
        cats, shifts = dict(form["categories"]), [v for v, _ in form["shifts"]]
        new = dict(current)
        if category_id is not None:
            if str(category_id) not in cats:
                raise ValueError(f"category_id must be one of {cats}")
            new["categoryId"] = str(category_id)
        if hours is not None:
            if not 0 < float(hours) <= 24:
                raise ValueError("hours must be between 0 and 24")
            new["total_hours"] = f"{float(hours):g}"
        if task_detail is not None:
            if not task_detail.strip():
                raise ValueError("task_detail can't be empty")
            new["task_detail"] = task_detail.strip()
        if shift is not None:
            if shift not in shifts:
                raise ValueError(f"shift must be one of {shifts}")
            new["shiftDuration"] = shift
        fields = list(new.items()) + [("selectedCategory[]", cats.get(new["categoryId"], ""))]
        if dry_run:
            return {"dry_run": True, "current": current, "would_post": f"{BASE}/timesheet/update", "fields": fields}
        res = await _post_json("/timesheet/update", fields)
        res["ok"] = res["status"] == 200 and isinstance(res["body"], dict) and bool(res["body"].get("success"))
        return res


def _selfcheck():
    cats = {"294": "Coding", "299": "Bug Fixing"}
    sh, lk = ["11:30 AM - 8:30 PM"], ["2026-12-10"]
    f = build_fields("1", "176", "2026-12-11", sh[0],
                     [{"category_id": 294, "hours": 6, "task_detail": "x"},
                      {"category_id": "299", "hours": "2.5", "task_detail": "y"}], cats, sh, lk)
    d = dict(f)
    assert d["date"] == "11-12-2026" and d["timesheet[2][total_hours]"] == "2.5"
    assert [v for k, v in f if k == "selectedCategory[]"] == ["Coding", "Bug Fixing"]
    for bad in ({"category_id": "1", "hours": 1, "task_detail": "x"},
                {"category_id": "294", "hours": 25, "task_detail": "x"},
                {"category_id": "294", "hours": 1, "task_detail": " "}):
        try:
            build_fields("1", "176", "2026-12-11", sh[0], [bad], cats, sh, lk)
            raise AssertionError(f"accepted {bad}")
        except ValueError:
            pass
    good = [{"category_id": "294", "hours": 1, "task_detail": "x"}]
    for date, shift in (("2026-12-10", sh[0]), ("2026-12-11", "9 AM - 6 PM")):
        try:
            build_fields("1", "176", date, shift, good, cats, sh, lk)
            raise AssertionError(f"accepted {date} {shift}")
        except ValueError:
            pass
    print("selfcheck ok")


def main():
    import sys
    _selfcheck() if "--selfcheck" in sys.argv else mcp.run()


if __name__ == "__main__":
    main()
