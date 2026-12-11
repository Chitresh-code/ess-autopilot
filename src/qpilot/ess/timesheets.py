"""Timesheet tools: options, submit, list and edit."""
from datetime import datetime, timedelta

from qpilot import session as s
from qpilot.server import EDIT, READ, WRITE, mcp


async def _projects() -> list[dict]:
    res = await s.post_json("/get-project", {"q": "", "id": "", "project": "self"})
    return [{"id": str(x["id"]), "name": x["text"]} for x in res["body"]]


async def _project_info(project_id: str) -> dict:
    shifts = (await s.post_json("/get-shifts-by-project", {"project_id": project_id}))["body"]
    locked = (await s.post_json("/get-project-locked-dates", {"project_id": project_id}))["body"]
    return {"shifts": [x["shift_duration"] for x in shifts if x.get("shift_duration")],
            # shortcut: only the last 60 days of locked dates, to keep tool output small; widen if needed.
            "locked_dates": [d for d in map(_iso, locked.get("locked_dates", []))
                             if d >= (datetime.now() - timedelta(days=60)).strftime("%Y-%m-%d")]}


def _iso(ddmmyyyy: str) -> str:
    return datetime.strptime(ddmmyyyy, "%d-%m-%Y").strftime("%Y-%m-%d")


async def _categories() -> dict[str, str]:
    return dict(await s.page.eval_on_selector(
        '[name="timesheet[1][categoryId]"]',
        "s => [...s.options].filter(o => o.value).map(o => [o.value, o.text.trim()])"))


@mcp.tool(annotations=READ)
async def get_timesheet_options(project_id: str | None = None) -> dict:
    """Return what can go in a timesheet: your projects, work categories, and per project
    its shift options and locked dates (can't be filled). Pass project_id to limit to one."""
    async with s.lock:
        await s.timesheet_page()
        projects = [p for p in await _projects() if project_id in (None, p["id"])]
        if not projects:
            raise ValueError(f"Unknown project_id {project_id}")
        for p in projects:
            p.update(await _project_info(p["id"]))
        cats = [{"id": k, "name": v} for k, v in (await _categories()).items()]
        return {"date_format": "YYYY-MM-DD", "projects": projects, "categories": cats}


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


@mcp.tool(annotations=WRITE)
async def submit_timesheet(project_id: str, date: str, entries: list[dict], shift: str = "",
                           dry_run: bool = True) -> dict:
    """Fill one day's timesheet for a project.

    date: YYYY-MM-DD. shift: one of the project's shifts (required if it has any).
    entries: [{"category_id": "294", "hours": 8, "task_detail": "..."}], one per row.
    dry_run (default True): return the form that would be sent without sending it.
    """
    async with s.lock:
        await s.timesheet_page()
        user_id = await s.page.input_value('input[name="user_id"]')
        if project_id not in {p["id"] for p in await _projects()}:
            raise ValueError(f"Unknown project_id {project_id}")
        info = await _project_info(project_id)
        fields = build_fields(user_id, project_id, date, shift, entries, await _categories(),
                              info["shifts"], info["locked_dates"])
        if dry_run:
            return {"dry_run": True, "would_post": f"{s.BASE}/timesheet/store", "fields": fields}
        res = await s.post_json("/timesheet/store", fields)
        res["ok"] = res["status"] == 200 and isinstance(res["body"], dict) and bool(res["body"].get("success"))
        return res


@mcp.tool(annotations=READ)
async def list_timesheets(page: int = 1) -> dict:
    """List your filed timesheet rows, newest first, 20 per page.

    Each row has id, project, date (dd-mm-yyyy), category, task_detail (may be cut short
    by ESS; edit_timesheet shows the full text), hours, status and editable.
    """
    async with s.lock:
        await s.ensure_session()
        await s.page.goto(f"{s.BASE}/timesheet?page={int(page)}")
        return await s.page.evaluate("""() => ({
            showing: (document.body.innerText.match(/Showing .*? items\\./) || [''])[0],
            rows: [...document.querySelectorAll('table tbody tr')].map(tr => {
                const td = [...tr.querySelectorAll('td')].map(c => c.innerText.trim());
                const view = tr.querySelector('a[title=View]'), edit = tr.querySelector('a[title=Edit]');
                return {id: (view || edit)?.href.split('/').pop(), project: td[0], date: td[1],
                        category: td[2], task_detail: td[3], hours: td[4], status: td[5], editable: !!edit};
            }).filter(r => r.id),
        })""")


@mcp.tool(annotations=EDIT)
async def edit_timesheet(timesheet_id: str, category_id: str | None = None, hours: float | None = None,
                         task_detail: str | None = None, shift: str | None = None,
                         dry_run: bool = True) -> dict:
    """Edit one pending timesheet row (ids come from list_timesheets). Approved rows can't be edited.

    Only the fields you pass change; the rest keep their current values.
    dry_run (default True): return the current row and the form that would be sent without sending it.
    """
    async with s.lock:
        await s.ensure_session()
        await s.page.goto(f"{s.BASE}/timesheet/edit/{int(timesheet_id)}")
        await s.page.wait_for_load_state("networkidle")  # shift options load by ajax after render
        form = await s.page.evaluate("""() => {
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
            return {"dry_run": True, "current": current, "would_post": f"{s.BASE}/timesheet/update", "fields": fields}
        res = await s.post_json("/timesheet/update", fields)
        res["ok"] = res["status"] == 200 and isinstance(res["body"], dict) and bool(res["body"].get("success"))
        return res
