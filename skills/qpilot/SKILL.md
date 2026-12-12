---
name: qpilot
description: How to use QPilot safely for ESS timesheets, leave and attendance, and for the Quarks calendar, meetings, Teams chats and sending messages or email. Use whenever a qpilot tool is called or the user asks about ESS, timesheets, leave, attendance, their calendar, meetings or Teams chats.
user-invocable: false
---

- Signing in: if any qpilot tool says there is no ESS session or the user is not signed in, call `login` and then retry. One login covers ESS and the workspace. It may open a browser window; tell the user to sign in there.
- Writes preview first. `submit_timesheet`, `edit_timesheet`, `apply_leave` and `correct_attendance` default to `dry_run=true`. Show the preview, wait for the user to say yes in chat, and only then call again with `dry_run=false`. A yes to one change does not cover the next one.
- Dates are YYYY-MM-DD and times are 24h HH:MM. ESS shows dates as DD-MM-YYYY in some places; convert before passing them on.
- Timesheets from meetings: use `plan_timesheet`, not `agenda` plus `get_timesheet_options`.
- Attendance suggestions are estimates. Let the user confirm the times.
- Sending is two steps. `prepare_message` or `prepare_email` returns a preview: show it in full, and call `send_draft` only after the user says to send it, in a later reply. Never prepare and send in one reply. To change a draft, prepare a new one and `discard_draft` the old. Never claim something was sent unless `send_draft` returned `sent: true`.
