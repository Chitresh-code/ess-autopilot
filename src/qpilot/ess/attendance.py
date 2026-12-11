"""Attendance tools: the month view and correction requests."""
from datetime import datetime, timedelta

from qpilot import session as s
from qpilot.server import EDIT, READ, WRITE, mcp
from qpilot.ess.leave import _day
from qpilot.ess.timesheets import _project_info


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


@mcp.tool(annotations=WRITE)
async def correct_attendance(date: str, reason: str, in_time: str | None = None, out_time: str | None = None,
                             dry_run: bool = True) -> dict:
    """Request an attendance correction for one past weekday (YYYY-MM-DD).

    Give in_time, out_time or both as 24h HH:MM (e.g. "09:30", "18:00"). Your manager approves it.
    dry_run (default True): return the form that would be sent without sending it.
    """
    async with s.lock:
        fields = build_correction_fields(date, reason, in_time, out_time)
        if dry_run:
            return {"dry_run": True, "would_post": f"{s.BASE}/events-store", "fields": fields}
        await s.ensure_session()
        await s.page.goto(f"{s.BASE}/my-attendance")
        res = await s.post_json("/events-store", fields)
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


@mcp.tool(annotations=READ)
async def get_attendance(month: str | None = None, project_id: str | None = None,
                         required_hours: float = 8) -> dict:
    """Your attendance for a month (YYYY-MM, default this month): each day's status and punches,
    counts per status, and weekdays needing a correction (absent, missing out punch, too few hours).

    project_id: judge days by that project's shift (its length, and punching in late) instead of
    required_hours. Suggested times can go straight into correct_attendance.
    """
    first = datetime.strptime(month, "%Y-%m") if month else datetime.now().replace(day=1)
    nxt = (first + timedelta(days=32)).replace(day=1)
    async with s.lock:
        await s.ensure_session()
        await s.page.goto(f"{s.BASE}/my-attendance")
        shift = None
        if project_id:
            shifts = (await _project_info(str(project_id)))["shifts"]
            if not shifts:
                raise ValueError(f"project {project_id} has no shift; pass required_hours instead")
            shift = shifts[0]
        events = await s.page.evaluate("u => fetch(u, {headers: {Accept: 'application/json'}}).then(r => r.json())",
                                      f"{s.BASE}/events?start={first:%Y-%m-%d}&end={nxt:%Y-%m-%d}")
    events = [e for e in events if e["start"] < f"{nxt:%Y-%m-%d}"]
    return {"month": f"{first:%Y-%m}", "shift": shift,
            "note": "Suggested times are estimates from the shift or required hours, not ESS rules; check them before correcting.",
            **attendance_report(events, datetime.now().strftime("%Y-%m-%d"), required_hours, shift)}
