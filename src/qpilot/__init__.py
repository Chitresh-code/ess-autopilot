"""qpilot: MCP server that automates BreezingMinds ESS and reads the Quarks workspace."""
import asyncio
import os
import stat
import sys
import tempfile
from datetime import datetime
from pathlib import Path

from qpilot.server import mcp
from qpilot import workspace  # noqa: F401  registers the tools
from qpilot.ess import attendance, leave, timesheet_plan, timesheets  # noqa: F401  registers the tools
from qpilot.ess.attendance import attendance_report, build_correction_fields
from qpilot.ess.leave import build_leave_fields
from qpilot.ess.timesheet_plan import FORM_URI, draft, shift_hours
from qpilot.ess.timesheets import build_fields
from qpilot.session import migrate_home


async def _workspace_check(token_file: Path):
    """The workspace client against a fake qpilot-server: sign-in, token file mode, 401 cleanup."""
    import json
    import httpx
    polls = []

    def server(req: httpx.Request) -> httpx.Response:
        ok = lambda data, code=200: httpx.Response(code, json={"success": True, "data": data})
        p = req.url.path
        if p == "/auth/start":
            return ok({"login_url": "https://login/x", "poll_id": "p1"})
        if p == "/auth/poll":
            polls.append(json.loads(req.content))
            return ok({"session_token": "tok"})
        if req.headers.get("authorization") != "Bearer tok":
            return httpx.Response(401, json={"success": False, "error": {"message": "no"}})
        return ok({"path": p, "params": dict(req.url.params)})

    class Page:
        async def goto(self, url):
            assert url == "https://login/x"

        async def get_attribute(self, selector, name, timeout):
            assert (selector, name) == ("#completion-code", "data-code")
            return "C0DE"

    real = httpx.AsyncClient
    httpx.AsyncClient = lambda **kw: real(transport=httpx.MockTransport(server), **kw)
    old = workspace.SERVER_URL, workspace.TOKEN, workspace.s.page
    workspace.SERVER_URL, workspace.TOKEN, workspace.s.page = "", token_file, Page()
    try:
        assert "not set up" in (await workspace.agenda())["error"]
        workspace.SERVER_URL = "http://qpilot"
        assert (await workspace.catch_up())["signed_in"] is False
        assert await workspace.sign_in() == "signed in"
        assert polls == [{"poll_id": "p1", "completion_code": "C0DE"}]
        assert stat.S_IMODE(os.stat(token_file).st_mode) == 0o600
        assert await workspace.sign_in() == "signed in (saved session)"
        out = await workspace.read_chat("19:abc@thread.v2")
        assert out["path"] == "/workspace/chats/19:abc@thread.v2/messages" and out["params"] == {}
        token_file.write_text("old")
        assert (await workspace.agenda(tz="Asia/Kolkata"))["signed_in"] is False and not token_file.exists()
    finally:
        httpx.AsyncClient = real
        workspace.SERVER_URL, workspace.TOKEN, workspace.s.page = old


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
    with tempfile.TemporaryDirectory() as d:
        home = Path(d)
        (home / ".ess-timesheet" / "profile").mkdir(parents=True)
        (home / ".ess-autopilot" / "profile").mkdir(parents=True)
        assert migrate_home(home) == home / ".qpilot" and (home / ".qpilot" / "profile").is_dir()
        assert not (home / ".ess-autopilot").exists() and (home / ".ess-timesheet").exists()
        assert migrate_home(home) == home / ".qpilot"  # second start leaves it alone
    with tempfile.TemporaryDirectory() as d:
        asyncio.run(_workspace_check(Path(d) / "server_session"))
    e = lambda a, b, subj, **kw: {"start": f"2026-12-10 {a}", "end": f"2026-12-10 {b}", "subject": subj, **kw}
    day = [e("10:00", "11:00", "Standup"), e("10:30", "11:30", "Review"), e("14:00", "14:20", "Sync"),
           e("15:00", "16:00", "Lunch talk", show_as="free"), e("00:00", "23:59", "Holiday", all_day=True),
           e("17:00", "18:00", "Gone", cancelled=True)]
    assert shift_hours("11:30 AM - 8:30 PM") == 9 and shift_hours("") is None
    p = draft("2026-12-10", day, "11:30 AM - 8:30 PM", [], False, "294")
    assert p["rows"] == [{"category_id": None, "hours": 1.5, "task_detail": "Standup; Review"},
                         {"category_id": None, "hours": 0.25, "task_detail": "Sync"},
                         {"category_id": "294", "hours": 7.25, "task_detail": ""}], p
    assert draft("2026-12-10", [], "", [], False)["rows"] == []
    for args in ((["2026-12-10"], False), ([], True)):
        try:
            draft("2026-12-10", day, "11:30 AM - 8:30 PM", *args)
            raise AssertionError(f"drafted {args}")
        except ValueError:
            pass
    res = asyncio.run(mcp.read_resource(FORM_URI))
    assert res[0].mime_type == "text/html;profile=mcp-app" and "submit_timesheet" in res[0].content
    tools = {t.name: t.annotations for t in mcp._tool_manager.list_tools()}
    assert len(tools) == 14 and all(tools.values()), tools
    assert mcp._tool_manager.get_tool("plan_timesheet").meta == {"ui": {"resourceUri": FORM_URI}}
    assert tools["list_leaves"].read_only_hint and tools["edit_timesheet"].destructive_hint
    print("selfcheck ok")


def main():
    _selfcheck() if "--selfcheck" in sys.argv else mcp.run()

