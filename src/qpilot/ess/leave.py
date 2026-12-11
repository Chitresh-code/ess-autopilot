"""Leave tools: balances, pending requests and applying for leave."""
from datetime import datetime, timedelta

from qpilot import session as s
from qpilot.server import EDIT, READ, WRITE, mcp


async def _leave_types() -> list[dict]:
    """Leave types from the Apply Leave form; ESS writes each balance into its option label."""
    await s.page.goto(f"{s.BASE}/add-leave")
    opts = await s.page.eval_on_selector('select[name=leaveType]', """s => [...s.options].filter(o => o.value)
        .map(o => [o.value, o.textContent.replace(/\\s+/g, ' ').trim()])""")
    types = []
    for value, label in opts:
        name, _, rest = label.partition(" - ")
        types.append({"id": value, "name": name.strip(), "available": float(rest.split()[0]) if rest else None})
    return types


async def _pending_leaves() -> list[dict]:
    await s.page.goto(f"{s.BASE}/leave")  # list defaults to the Pending filter
    return await s.page.evaluate("""() => [...document.querySelectorAll('table tbody tr')].map(tr => {
        const td = [...tr.querySelectorAll('td')].map(c => c.innerText.trim());
        return {type: td[0], from: td[1], to: td[2], days: td[3], status: td[6]};
    }).filter(r => r.to)""")


@mcp.tool(annotations=READ)
async def list_leaves() -> dict:
    """List leave types with the days you have available (null = no balance tracked, e.g. LWP),
    plus your pending leave requests."""
    async with s.lock:
        await s.ensure_session()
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


@mcp.tool(annotations=WRITE)
async def apply_leave(leave_type_id: str, from_date: str, reason: str, to_date: str | None = None,
                      half_day_start: str | None = None, half_day_end: str | None = None,
                      dry_run: bool = True) -> dict:
    """Apply for leave (ids from list_leaves). Dates YYYY-MM-DD; to_date defaults to from_date.

    Half day: give from_date only plus half_day_start/half_day_end as HH:MM (max 4 hours).
    dry_run (default True): return the form that would be sent, and your balance, without sending it.
    """
    async with s.lock:
        await s.ensure_session()
        types = await _leave_types()
        kind = next((t for t in types if t["id"] == str(leave_type_id)), None)
        optional = None
        if kind and kind["name"] == "Optional Holiday":
            optional = await s.page.evaluate("u => fetch(u).then(r => r.json())",
                                            f"{s.BASE}/get-optional-holiday-list/{kind['id']}")
        half = (half_day_start, half_day_end) if half_day_start or half_day_end else None
        fields = build_leave_fields(leave_type_id, types, from_date, to_date or from_date, reason, half, optional)
        if dry_run:
            return {"dry_run": True, "leave_type": kind, "would_post": f"{s.BASE}/add-leave-Form", "fields": fields}
        res = await s.post_json("/add-leave-Form", fields)
        res["ok"] = res["url"].rstrip("/").endswith("/leave")  # rejected forms go back to /add-leave
        return res
