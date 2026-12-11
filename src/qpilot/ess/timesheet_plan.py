"""plan_timesheet: a draft day's timesheet from the user's meetings, shown as a form where the client can."""
from collections import Counter
from datetime import datetime
from pathlib import Path

from mcp.server.apps import APP_MIME_TYPE

from qpilot import session as s
from qpilot import workspace
from qpilot.ess.timesheets import _categories, _project_info, _projects, list_timesheets
from qpilot.server import READ, mcp

FORM_URI = "ui://qpilot/timesheet"


def _local_tz() -> str:
    # Graph wants an IANA name; macOS and Linux keep it in the /etc/localtime link, Windows falls back to UTC.
    p = str(Path("/etc/localtime").resolve())
    return p.split("zoneinfo/", 1)[1] if "zoneinfo/" in p else "UTC"


def shift_hours(shift: str) -> float | None:
    """'11:30 AM - 8:30 PM' -> 9.0; None when the shift can't be read."""
    try:
        a, b = (datetime.strptime(t.strip(), "%I:%M %p") for t in shift.split("-"))
    except ValueError:
        return None
    return ((b - a).seconds) / 3600


def draft(date: str, events: list[dict], shift: str, locked: list[str], filed: bool,
          rest_category: str | None = None) -> dict:
    """Draft rows for `date` from agenda events: one per meeting block, then the rest of the shift.

    Skips all-day, cancelled and free (declined or tentative-free) events, merges overlapping meetings
    into one row so no hour is counted twice, and rounds to quarter hours as ESS users enter them.
    """
    if date in locked:
        raise ValueError(f"{date} is locked for this project; request an unlock in ESS")
    if filed:
        raise ValueError(f"{date} already has a timesheet; use list_timesheets and edit_timesheet")
    day_start, day_end = datetime.fromisoformat(date), datetime.fromisoformat(date).replace(hour=23, minute=59)
    blocks: list[list] = []  # [start, end, [subjects]]
    spans = sorted((max(datetime.fromisoformat(e["start"]), day_start), min(datetime.fromisoformat(e["end"]), day_end),
                    e.get("subject") or "Meeting")
                   for e in events if not (e.get("all_day") or e.get("cancelled") or e.get("show_as") == "free"))
    for a, b, subject in spans:
        if b <= a:
            continue
        if blocks and a < blocks[-1][1]:
            blocks[-1][1] = max(blocks[-1][1], b)
            blocks[-1][2].append(subject)
        else:
            blocks.append([a, b, [subject]])
    rows = [{"category_id": None, "hours": round((b - a).seconds / 900) / 4,
             "task_detail": "; ".join(dict.fromkeys(subjects))} for a, b, subjects in blocks]
    rows = [r for r in rows if r["hours"] > 0]
    notes = []
    total = shift_hours(shift)
    if total is None:
        notes.append("The shift length is unknown, so no row was added for the rest of the day.")
    elif (rest := total - sum(r["hours"] for r in rows)) > 0:
        rows.append({"category_id": rest_category, "hours": rest, "task_detail": ""})
        notes.append("The last row is the rest of the shift; describe what you worked on.")
    if not blocks:
        notes.append("No meetings on this day.")
    return {"rows": rows, "notes": notes}


@mcp.resource(FORM_URI, name="timesheet form", mime_type=APP_MIME_TYPE,
              description="Editable timesheet draft with Preview and Submit")
def timesheet_form() -> str:
    return (Path(__file__).parent.parent / "ui" / "timesheet.html").read_text()


@mcp.tool(annotations=READ, meta={"ui": {"resourceUri": FORM_URI}})
async def plan_timesheet(date: str | None = None, project_id: str | None = None, tz: str | None = None) -> dict:
    """Draft one day's timesheet from the user's meetings (date YYYY-MM-DD, default today).

    Returns the project, categories, shift and draft rows; every meeting row needs a category and the
    last row covers the rest of the shift. Show the draft, let the user change it, then preview it with
    submit_timesheet (dry_run=true) and submit only after they say yes. Clients that show forms render
    this as one with Preview and Submit buttons.
    """
    date = date or datetime.now().date().isoformat()
    datetime.strptime(date, "%Y-%m-%d")
    cal = await workspace.agenda(start=date, end=date, tz=tz or _local_tz())
    if "events" not in cal:
        return cal  # not signed in or the server failed; it says what to do
    async with s.lock:
        await s.timesheet_page()
        projects = [p for p in await _projects() if project_id in (None, p["id"])]
        if not projects:
            raise ValueError(f"Unknown project_id {project_id}")
        categories = await _categories()
        if len(projects) > 1:
            return {"date": date, "projects": projects,
                    "next": "Several projects: ask which one, then call plan_timesheet with its project_id."}
        project = projects[0] | await _project_info(projects[0]["id"])
    recent = (await list_timesheets())["rows"]
    day = datetime.strptime(date, "%Y-%m-%d").strftime("%d-%m-%Y")
    used = Counter(r["category"] for r in recent)
    rest = next((k for name, _ in used.most_common() for k, v in categories.items() if v == name), None)
    shift = project["shifts"][0] if project["shifts"] else ""
    out = draft(date, cal["events"], shift, project["locked_dates"],
                any(r["date"] == day and r["project"] == project["name"] for r in recent), rest)
    return {"date": date, "project": {"id": project["id"], "name": project["name"]}, "shift": shift,
            "shifts": project["shifts"], "categories": [{"id": k, "name": v} for k, v in categories.items()],
            **out}
