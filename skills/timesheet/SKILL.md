---
name: timesheet
description: Fill in a day's ESS timesheet from your meetings, and file it once you approve. Use when the user runs /timesheet or asks to fill, log or file their timesheet.
argument-hint: "[date, default today]"
---

Fill the ESS timesheet for $ARGUMENTS (today if empty; turn words like "yesterday" into YYYY-MM-DD).

1. Call the qpilot `plan_timesheet` tool with that date.
2. If it says the user is not signed in, call `login`, then call `plan_timesheet` again.
3. If it returns several projects, ask which one and call it again with `project_id`.
4. If the client shows the timesheet form, tell the user to check the rows, press Preview, then Submit. Stop there.
5. Otherwise show the draft as a table (category, hours, task detail) with the total against the shift. Ask the user to pick a category for every row without one and to describe the last row. Ask once, listing the categories by name.
6. Call `submit_timesheet` with `dry_run` left true and show what ESS would receive.
7. Only after the user says yes, call `submit_timesheet` again with the same entries and `dry_run=false`, then report the result.

Never submit without that yes. If the day is locked or already filed, say so and stop.
