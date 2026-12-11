"""ess-autopilot: MCP server that automates BreezingMinds ESS: timesheets, leave and attendance.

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
            try { return {status: r.status, url: r.url, body: JSON.parse(text)}; }
            catch {
                // HTML forms redirect to a page whose .alert boxes carry ESS's result message.
                const alerts = [...new DOMParser().parseFromString(text, 'text/html')
                    .querySelectorAll('.alert-danger, .alert-success')]
                    .map(e => e.textContent.replace(/\\s+/g, ' ').replace(/^×\\s*/, '').trim()).filter(Boolean);
                return {status: r.status, url: r.url, body: alerts.length ? {alerts} : text.slice(0, 2000)};
            }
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


async def _leave_types() -> list[dict]:
    """Leave types from the Apply Leave form; ESS writes each balance into its option label."""
    await _page.goto(f"{BASE}/add-leave")
    opts = await _page.eval_on_selector('select[name=leaveType]', """s => [...s.options].filter(o => o.value)
        .map(o => [o.value, o.textContent.replace(/\\s+/g, ' ').trim()])""")
    types = []
    for value, label in opts:
        name, _, rest = label.partition(" - ")
        types.append({"id": value, "name": name.strip(), "available": float(rest.split()[0]) if rest else None})
    return types


async def _pending_leaves() -> list[dict]:
    await _page.goto(f"{BASE}/leave")  # list defaults to the Pending filter
    return await _page.evaluate("""() => [...document.querySelectorAll('table tbody tr')].map(tr => {
        const td = [...tr.querySelectorAll('td')].map(c => c.innerText.trim());
        return {type: td[0], from: td[1], to: td[2], days: td[3], status: td[6]};
    }).filter(r => r.to)""")


@mcp.tool()
async def list_leaves() -> dict:
    """List leave types with the days you have available (null = no balance tracked, e.g. LWP),
    plus your pending leave requests."""
    async with _lock:
        await _session()
        return {"leave_types": await _leave_types(), "pending_requests": await _pending_leaves()}


def _day(iso: str) -> datetime:
    return datetime.strptime(iso, "%Y-%m-%d")


def build_leave_fields(leave_type_id: str, types: list[dict], from_date: str, to_date: str, reason: str,
                       half_day: tuple[str, str] | None = None,
                       optional_dates: list[str] | None = None) -> list[tuple[str, str]]:
    """Build the /add-leave-Form form, applying the same rules as the ESS page.
    half_day: (start, end) as HH:MM for a half day. optional_dates: allowed dates for Optional Holiday."""
    if str(leave_type_id) not in {t["id"] for t in types}:
        raise ValueError(f"leave_type_id must be one of {[(t['id'], t['name']) for t in types]}")
    start, end = _day(from_date), _day(to_date)
    if end < start:
        raise ValueError("to_date is before from_date")
    if start.weekday() > 4 or end.weekday() > 4:
        raise ValueError("leave can't start or end on a weekend")
    if not reason.strip():
        raise ValueError("reason is required")
    fields = [("random", ""), ("leaveType", str(leave_type_id)),
              ("leaveFromDate", start.strftime("%d-%m-%Y")), ("leaveToDate", end.strftime("%d-%m-%Y"))]
    if optional_dates is not None:  # Optional Holiday: one listed date, no duration choice
        if start != end or half_day or start.strftime("%m-%d-%Y") not in optional_dates:
            dates = sorted(datetime.strptime(d, "%m-%d-%Y").strftime("%Y-%m-%d") for d in optional_dates)
            raise ValueError(f"Optional Holiday must be one full day from {dates}")
    elif half_day:
        if start != end:
            raise ValueError("half day leave needs from_date == to_date")
        a, b = (datetime.strptime(t, "%H:%M") for t in half_day)
        if a.minute % 30 or b.minute % 30 or not timedelta(0) < b - a <= timedelta(hours=4):
            raise ValueError("half day must be at most 4 hours, on :00 or :30")
        fields += [("leaveDuration", "HALF_DAY"), ("leaveFromTime", a.strftime("%H:%M:%S")),
                   ("leaveToTime", b.strftime("%H:%M:%S"))]
    elif start == end:
        fields.append(("leaveDuration", "FULL_DAY"))
    return fields + [("remark", reason.strip())]


@mcp.tool()
async def apply_leave(leave_type_id: str, from_date: str, reason: str, to_date: str | None = None,
                      half_day_start: str | None = None, half_day_end: str | None = None,
                      dry_run: bool = True) -> dict:
    """Apply for leave (ids from list_leaves). Dates YYYY-MM-DD; to_date defaults to from_date.

    Half day: give from_date only plus half_day_start/half_day_end as HH:MM (max 4 hours).
    dry_run (default True): return the form that would be sent, and your balance, without sending it.
    """
    async with _lock:
        await _session()
        types = await _leave_types()
        kind = next((t for t in types if t["id"] == str(leave_type_id)), None)
        optional = None
        if kind and kind["name"] == "Optional Holiday":
            optional = await _page.evaluate("u => fetch(u).then(r => r.json())",
                                            f"{BASE}/get-optional-holiday-list/{kind['id']}")
        half = (half_day_start, half_day_end) if half_day_start or half_day_end else None
        fields = build_leave_fields(leave_type_id, types, from_date, to_date or from_date, reason, half, optional)
        if dry_run:
            return {"dry_run": True, "leave_type": kind, "would_post": f"{BASE}/add-leave-Form", "fields": fields}
        res = await _post_json("/add-leave-Form", fields)
        res["ok"] = res["url"].rstrip("/").endswith("/leave")  # rejected forms go back to /add-leave
        return res


def build_correction_fields(date: str, reason: str, in_time: str | None, out_time: str | None,
                            today: datetime | None = None) -> list[tuple[str, str]]:
    """Build the /events-store form the My Attendance correction dialog sends. Times are HH:MM."""
    day = _day(date)
    if day.weekday() > 4 or day > (today or datetime.now()):
        raise ValueError("can only correct a past or current weekday")
    if not (in_time or out_time):
        raise ValueError("give in_time, out_time or both")
    for t in filter(None, (in_time, out_time)):
        datetime.strptime(t, "%H:%M")
    if in_time and out_time and out_time <= in_time:
        raise ValueError("out_time must be after in_time")
    if not reason.strip():
        raise ValueError("reason is required")
    scope = "both" if in_time and out_time else "in" if in_time else "out"
    return [("request_date", day.strftime("%d-%m-%Y")), ("request_type", "time_correction"),
            ("update_scope", scope), ("in_time", in_time or ""), ("out_time", out_time or ""),
            ("comment", reason.strip())]


@mcp.tool()
async def correct_attendance(date: str, reason: str, in_time: str | None = None, out_time: str | None = None,
                             dry_run: bool = True) -> dict:
    """Request an attendance correction for one past weekday (YYYY-MM-DD).

    Give in_time, out_time or both as 24h HH:MM (e.g. "09:30", "18:00"). Your manager approves it.
    dry_run (default True): return the form that would be sent without sending it.
    """
    async with _lock:
        fields = build_correction_fields(date, reason, in_time, out_time)
        if dry_run:
            return {"dry_run": True, "would_post": f"{BASE}/events-store", "fields": fields}
        await _session()
        await _page.goto(f"{BASE}/my-attendance")
        res = await _post_json("/events-store", fields)
        res["ok"] = res["status"] == 200 and isinstance(res["body"], dict) and bool(res["body"].get("success"))
        return res


_STATUS = {"P": "Present", "WFH": "Work From Home", "HD": "Half Day", "L": "Leave", "A": "Absent",
           "H": "Holiday", "WO": "Weekly Off"}


def _hm(t: str) -> datetime:
    return datetime.strptime(t[:5], "%H:%M")


def attendance_report(events: list[dict], today: str, required_hours: float = 8,
                      shift: str | None = None) -> dict:
    """Summarise ESS /events for a month and flag weekdays that need a correction.
    shift ("11:30 AM - 8:30 PM") sets the required hours and the latest punch in."""
    start = end = None
    if shift:
        start, end = (datetime.strptime(s.strip(), "%I:%M %p") for s in shift.split("-"))
        required_hours = (end - start).seconds / 3600
    days, summary, fix = [], {}, []
    for e in events:
        date, code = e["start"], e["reason"]
        if date > today:
            continue  # ESS marks future days Absent
        inn, out = e.get("in_time"), e.get("out_time")
        worked = round((_hm(out) - _hm(inn)).seconds / 3600, 2) if inn and out else None
        status = e["title"] if code == "L" else _STATUS.get(code, e["title"])
        days.append({"date": date, "status": status, "in": inn and inn[:5], "out": out and out[:5],
                     "hours": worked, **({"holiday": e["holiday"]} if e.get("holiday") else {})})
        summary[status] = summary.get(status, 0) + 1
        if code in ("H", "WO") or (code in ("L", "WFH") and e.get("durations") == 1):
            continue
        need = required_hours / 2 if code == "HD" or e.get("durations") == 0.5 else required_hours
        why = []
        if code == "A":
            why.append("absent with no punches")
        elif inn and not out:
            if date == today:
                continue  # still at work
            why.append("missing out punch")
        elif worked is not None and worked < need:
            why.append(f"worked {worked}h of {need:g}h")
        if inn and start and _hm(inn) > start:
            why.append(f"punched in {inn[:5]}, after shift start {start:%H:%M}")
        if why:
            sug_in = f"{start:%H:%M}" if start else (inn[:5] if inn else "09:30")
            sug_out = f"{end:%H:%M}" if end else (_hm(sug_in) + timedelta(hours=need)).strftime("%H:%M")
            fix.append({"date": date, "status": status, "in": inn and inn[:5], "out": out and out[:5],
                        "reasons": why, "suggested": {"in_time": sug_in, "out_time": sug_out}})
    return {"required_hours": required_hours, "summary": summary, "needs_correction": fix, "days": days}


@mcp.tool()
async def get_attendance(month: str | None = None, project_id: str | None = None,
                         required_hours: float = 8) -> dict:
    """Your attendance for a month (YYYY-MM, default this month): each day's status and punches,
    counts per status, and weekdays needing a correction (absent, missing out punch, too few hours).

    project_id: judge days by that project's shift (its length, and punching in late) instead of
    required_hours. Suggested times can go straight into correct_attendance.
    """
    first = datetime.strptime(month, "%Y-%m") if month else datetime.now().replace(day=1)
    nxt = (first + timedelta(days=32)).replace(day=1)
    async with _lock:
        await _session()
        await _page.goto(f"{BASE}/my-attendance")
        shift = None
        if project_id:
            shifts = (await _project_info(str(project_id)))["shifts"]
            if not shifts:
                raise ValueError(f"project {project_id} has no shift; pass required_hours instead")
            shift = shifts[0]
        events = await _page.evaluate("u => fetch(u, {headers: {Accept: 'application/json'}}).then(r => r.json())",
                                      f"{BASE}/events?start={first:%Y-%m-%d}&end={nxt:%Y-%m-%d}")
    events = [e for e in events if e["start"] < f"{nxt:%Y-%m-%d}"]
    return {"month": f"{first:%Y-%m}", "shift": shift,
            **attendance_report(events, datetime.now().strftime("%Y-%m-%d"), required_hours, shift)}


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
    types = [{"id": "84", "name": "Personal Leave", "available": 17.5}]
    d = dict(build_leave_fields("84", types, "2026-12-14", "2026-12-14", "trip", ("10:00", "14:00")))
    assert d["leaveDuration"] == "HALF_DAY" and d["leaveToTime"] == "14:00:00" and d["leaveFromDate"] == "14-12-2026"
    assert "leaveDuration" not in dict(build_leave_fields("84", types, "2026-12-14", "2026-12-16", "trip"))
    assert dict(build_leave_fields("84", types, "2026-12-14", "2026-12-14", "x", None, ["12-14-2026"]))
    for args in (("1", "2026-12-14", "2026-12-14", "x"), ("84", "2026-12-16", "2026-12-14", "x"),
                 ("84", "2026-12-12", "2026-12-14", "x"), ("84", "2026-12-14", "2026-12-14", " "),
                 ("84", "2026-12-14", "2026-12-15", "x", ("10:00", "12:00")),
                 ("84", "2026-12-14", "2026-12-14", "x", ("10:00", "15:00")),
                 ("84", "2026-12-15", "2026-12-15", "x", None, ["12-14-2026"])):
        try:
            build_leave_fields(args[0], types, *args[1:])
            raise AssertionError(f"accepted leave {args}")
        except ValueError:
            pass
    now = datetime(2026, 12, 11, 12)
    c = dict(build_correction_fields("2026-12-10", "forgot", None, "18:00", now))
    assert c["update_scope"] == "out" and c["request_date"] == "10-12-2026" and c["in_time"] == ""
    assert dict(build_correction_fields("2026-12-10", "x", "09:30", "18:00", now))["update_scope"] == "both"
    for args in (("2026-12-12", "x", "09:30", None), ("2026-12-14", "x", "09:30", None),
                 ("2026-12-10", "x", None, None), ("2026-12-10", "x", "18:00", "09:30"),
                 ("2026-12-10", " ", "09:30", None), ("2026-12-10", "x", "9.30", None)):
        try:
            build_correction_fields(*args, now)
            raise AssertionError(f"accepted correction {args}")
        except ValueError:
            pass
    ev = lambda d, r, i=None, o=None, du=0, t="x": {"start": d, "reason": r, "in_time": i, "out_time": o,
                                                    "durations": du, "title": t, "holiday": None}
    evs = [ev("2026-12-01", "P", "09:56:43", "16:37:54"), ev("2026-12-02", "P", "09:30:00", "18:00:00"),
           ev("2026-12-03", "L", du=1, t="Casual/Sick Leave"), ev("2026-12-04", "A"), ev("2026-12-05", "WO"),
           ev("2026-12-08", "P", "10:00:00"), ev("2026-12-09", "P", "10:00:00"), ev("2026-12-14", "A")]
    r = attendance_report(evs, "2026-12-09")
    assert [f["date"] for f in r["needs_correction"]] == ["2026-12-01", "2026-12-04", "2026-12-08"]
    assert r["needs_correction"][0]["suggested"] == {"in_time": "09:56", "out_time": "17:56"}
    assert r["summary"] == {"Present": 4, "Casual/Sick Leave": 1, "Absent": 1, "Weekly Off": 1}
    r = attendance_report(evs[:2], "2026-12-09", shift="11:30 AM - 8:30 PM")
    assert r["required_hours"] == 9 and len(r["needs_correction"]) == 2
    assert r["needs_correction"][1]["suggested"] == {"in_time": "11:30", "out_time": "20:30"}
    print("selfcheck ok")


def main():
    import sys
    _selfcheck() if "--selfcheck" in sys.argv else mcp.run()


if __name__ == "__main__":
    main()
