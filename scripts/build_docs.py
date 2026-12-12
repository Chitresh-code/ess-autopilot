"""Builds the docs site in docs/ from the page copy below.

The pages share a header, sidebar, pager and footer, so they are generated
rather than edited by hand: change the copy here and run
`python3 scripts/build_docs.py`. site.css, site.js and favicon.svg in docs/
are edited directly.
"""
import html, pathlib, sys
OUT = sys.argv[1] if len(sys.argv) > 1 else str(pathlib.Path(__file__).resolve().parent.parent / "docs")
SRC = "git+https://github.com/Chitresh-code/qpilot-local@release"
REPO = "https://github.com/Chitresh-code/qpilot-local"
SETUP = "Follow the instructions in https://raw.githubusercontent.com/Chitresh-code/qpilot-local/refs/heads/release/AGENT_INSTRUCTIONS.md to set up QPilot for me."
MARK = '<svg viewBox="0 0 100 100" width="30" height="30" aria-hidden="true"><polygon points="50,8 86.4,29 86.4,71 50,92 13.6,71 13.6,29" fill="#41B76C" stroke="#41B76C" stroke-width="10" stroke-linejoin="round"/><circle cx="48" cy="48" r="20" fill="none" stroke="#fff" stroke-width="9"/><polygon points="76,76 66,52 52,66" fill="#fff"/></svg>'

SECTIONS = {
  "Get started": [("install.html","Install"),("sign-in.html","Sign in"),("first-timesheet.html","Your first timesheet"),("updates.html","Staying up to date")],
  "Guides": [("timesheets.html","Timesheets"),("leave.html","Leave"),("attendance.html","Attendance"),("teams.html","Teams and meetings")],
  "Reference": [("reference.html","Everything QPilot can do")],
  "Help": [("troubleshooting.html","Troubleshooting"),("privacy.html","Privacy and security"),("faq.html","Questions"),("whats-new.html","What's new")],
}
TOP = [("Get started","install.html"),("Guides","timesheets.html"),("Reference","reference.html"),("Help","troubleshooting.html")]

def code(text):
    return f'<div class="block"><pre><code>{html.escape(text)}</code></pre><button class="copy" type="button">Copy</button></div>'
def say(text): return f'<div class="say">"{text}"</div>'
def note(text): return f'<div class="note"><p>{text}</p></div>'
APPROVE = note("Nothing is filed or sent until you say yes. QPilot shows you exactly what it will send first.")

def head(title, desc):
    t = "QPilot" if title == "QPilot" else f"{title} | QPilot"
    return f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{t}</title>
<meta name="description" content="{desc}">
<link rel="icon" href="favicon.svg" type="image/svg+xml">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&amp;family=Space+Grotesk:wght@500;600&amp;display=swap">
<link rel="stylesheet" href="site.css">
</head>
<body>
<a class="skip" href="#content">Skip to content</a>
'''

def header(section):
    links = "".join(f'<a href="{h}"{" aria-current=\"page\"" if n == section else ""}>{n}</a>' for n, h in TOP)
    return f'''<header class="site"><div class="bar">
<a class="brand" href="index.html">{MARK}<span>QPilot</span></a>
<nav class="main" aria-label="Main">{links}</nav>
<a class="gh" href="{REPO}">GitHub</a>
</div></header>
'''

FOOT = f'''<footer class="site"><div class="bar">
<span>QPilot is built at Quarks. Not an official BreezingMinds product.</span>
<nav aria-label="Footer"><a href="privacy.html">Privacy</a><a href="troubleshooting.html">Help</a><a href="{REPO}/blob/main/CHANGELOG.md">Release notes</a><a href="{REPO}">Source</a></nav>
</div></footer>
<script src="site.js"></script>
</body>
</html>
'''

ORDER = [p for pages in SECTIONS.values() for p in pages]

def page(file, section, title, lede, desc, body, toc=(), wide=False):
    pages = SECTIONS[section]
    side = "".join(f'<a href="{h}"{" aria-current=\"page\"" if h == file else ""}>{n}</a>' for h, n in pages)
    i = [h for h, _ in ORDER].index(file)
    prev = f'<a href="{ORDER[i-1][0]}"><span>Previous</span>{ORDER[i-1][1]}</a>' if i > 0 else ""
    nxt = f'<a class="next" href="{ORDER[i+1][0]}"><span>Next</span>{ORDER[i+1][1]}</a>' if i + 1 < len(ORDER) else ""
    toc_html = ('<aside class="toc" aria-label="On this page"><p class="label">On this page</p>' + "".join(f'<a href="#{a}">{t}</a>' for a, t in toc) + '</aside>') if toc else ""
    crumb = section if section == title or section == "Reference" else f"{section} / {title}"
    out = head(title, desc) + header(section) + f'''<div class="layout">
<nav class="side" aria-label="{section}"><p class="label">{section}</p>{side}</nav>
<main class="doc{" wide" if wide else ""}" id="content">
<p class="crumb">{crumb}</p>
<h1>{title}</h1>
<p class="lede">{lede}</p>
{body}
<nav class="pager" aria-label="Pages">{prev}{nxt}</nav>
</main>
{toc_html}
</div>
''' + FOOT
    open(f"{OUT}/{file}", "w").write(out)

def h2(id, text): return f'<h2 id="{id}">{text}</h2>'

# ---------- Home ----------
home = head("QPilot", "QPilot is the work assistant for Quarks: fill timesheets, apply for leave, fix attendance and catch up on Teams by asking Claude, Codex, GitHub Copilot, Antigravity or OpenCode.") + header(None) + f'''<main id="content">
<section class="hero">
<div>
<p class="eyebrow">For everyone at Quarks</p>
<h1>Your work assistant at Quarks</h1>
<p class="lede">Fill your timesheet from your meetings, apply for leave, fix attendance and catch up on Teams, just by asking your AI assistant. Nothing is filed or sent until you say yes.</p>
<div class="actions"><a class="btn primary" href="install.html">Get started</a><a class="btn ghost" href="reference.html">See what it can do</a></div>
</div>
<div class="demo" aria-label="Example conversation">
<p class="bubble">Fill today's timesheet from my meetings</p>
<div class="card">
<strong>Friday 12 December, 8 hours</strong>
<div class="line"><span>Sprint planning</span><span>1.0 h</span></div>
<div class="line"><span>Client sync</span><span>0.5 h</span></div>
<div class="line"><span>Development</span><span>6.5 h</span></div>
<p style="margin:12px 0 0">File this in ESS?</p>
</div>
</div>
</section>

<section class="section">
<h2>What you can ask</h2>
<p>Talk to it the way you would to a colleague. QPilot does the clicking in ESS and Teams for you.</p>
<div class="grid">
<div class="card"><h3><a href="timesheets.html">Timesheets</a></h3><p>Drafts your day from your calendar. You check the hours, then it files them.</p>{say("Fill yesterday's timesheet")}</div>
<div class="card"><h3><a href="leave.html">Leave</a></h3><p>Shows the days you have left and applies for full days, ranges or half days.</p>{say("Take Friday off as casual leave")}</div>
<div class="card"><h3><a href="attendance.html">Attendance</a></h3><p>Finds days with a missed punch or short hours and asks for the fix.</p>{say("Which days this month need fixing?")}</div>
<div class="card"><h3><a href="teams.html">Teams and meetings</a></h3><p>Sums up unread chats, your agenda and what was said in a meeting.</p>{say("What did I miss on Teams?")}</div>
</div>
</section>

<section class="section">
<h2>Safe by design</h2>
<p>You stay in charge of everything that goes out in your name.</p>
<div class="grid">
<div class="card"><h3>You approve first</h3><p>Every timesheet, leave request and correction is shown to you before anything is sent.</p></div>
<div class="card"><h3>Your password stays yours</h3><p>You sign in on the real Microsoft page. QPilot never sees or stores your password.</p></div>
<div class="card"><h3>Your session stays local</h3><p>Your ESS sign-in is kept on your own computer. <a href="privacy.html">See what is stored</a>.</p></div>
</div>
</section>

<section class="section">
<h2>Set up in one step</h2>
<p>Copy this into your AI assistant and it sets QPilot up for you. Using Claude Desktop? <a href="install.html#desktop">Download the extension</a> instead.</p>
{code(SETUP)}
<p><a href="install.html">Other ways to install</a></p>
<p class="label" style="margin-top:28px">Works in</p>
<div class="apps"><span>Claude Desktop</span><span>Claude Code</span><span>Codex</span><span>GitHub Copilot</span><span>VS Code</span><span>Antigravity</span><span>OpenCode</span></div>
</section>
</main>
''' + FOOT
open(f"{OUT}/index.html", "w").write(home)

# ---------- Install ----------
UV = ("Install uv, a small free tool that runs QPilot, and the browser QPilot drives. On a Mac:", "brew install uv\nuvx --from " + SRC + " playwright install chromium")
apps = [
 ("desktop","Claude Desktop","Easiest. Nothing else to install.",[
   (f'Download the <a href="{REPO}/releases/latest/download/qpilot.mcpb">QPilot extension</a> (qpilot.mcpb).', ""),
   ("Open the file. Claude shows the extension; click Install.", ""),
   ("Restart Claude. The first start takes a few minutes while it downloads what QPilot needs.", "")]),
 ("code","Claude Code","Adds the /timesheet and /unread commands.",[UV,
   ("Type these two lines in Claude Code, one at a time.", "/plugin marketplace add Chitresh-code/qpilot-local#release\n/plugin install qpilot@qpilot"),
   ("Restart Claude Code. If you added QPilot before with <code>claude mcp add</code>, remove that first with <code>claude mcp remove qpilot --scope user</code>.", "")]),
 ("codex","Codex","Adds the /timesheet and /unread commands.",[UV,
   ("Add the QPilot plugin source.", "codex plugin marketplace add Chitresh-code/qpilot-local@release"),
   ("Open <code>/plugins</code> in Codex and install QPilot.", ""),
   ("Give the first sign-in time to finish: add this to <code>~/.codex/config.toml</code>, then restart Codex.", '[mcp_servers.qpilot]\ntool_timeout_sec = 330')]),
 ("copilot","GitHub Copilot","For the Copilot command line app.",[UV,
   ("Run these two lines in your terminal.", "copilot plugin marketplace add Chitresh-code/qpilot-local\ncopilot plugin install qpilot@qpilot"),
   ("Start Copilot again.", "")]),
 ("vscode","VS Code","Works with Copilot Chat. Not yet tested by the QPilot team.",[UV,
   ("Open the Command Palette and choose MCP: Open User Configuration.", ""),
   ("Add this under <code>servers</code>, then save.", '"qpilot": {\n  "type": "stdio",\n  "command": "uvx",\n  "args": ["--from", "' + SRC + '", "qpilot"]\n}')]),
 ("antigravity","Antigravity","Adds the /timesheet and /unread commands.",[UV,
   ("Run this in your terminal.", "agy plugin install " + REPO),
   ("Restart Antigravity.", "")]),
 ("opencode","OpenCode","Add QPilot to your OpenCode settings.",[UV,
   ("Open <code>~/.config/opencode/opencode.json</code> and add this under <code>mcp</code>.", '"qpilot": {\n  "type": "local",\n  "command": ["uvx", "--from", "' + SRC + '", "qpilot"],\n  "enabled": true\n}'),
   ("For the /timesheet and /unread commands, copy the <code>skills</code> folders from the QPilot repository into <code>~/.agents/skills/</code>.", ""),
   ("Restart OpenCode.", "")]),
]
tabs = '<div class="tabs" role="tablist" aria-label="Your app">' + "".join(
  f'<button role="tab" id="t-{i}" aria-controls="p-{i}" aria-selected="{"true" if k==0 else "false"}"{"" if k==0 else " tabindex=\"-1\""}>{n}</button>' for k,(i,n,_,_) in enumerate(apps)) + '</div>'
panels = "".join(
  f'<section class="panel" role="tabpanel" id="p-{i}" aria-labelledby="t-{i}"{"" if k==0 else " hidden"}><h3>{n}</h3><p>{note_}</p><ol>' +
  "".join(f'<li>{t}{code(c) if c else ""}</li>' for t,c in steps) + '</ol></section>'
  for k,(i,n,note_,steps) in enumerate(apps))
page("install.html","Get started","Install","Pick the app you use. Setup takes a few minutes, and you only do it once.",
 "Install QPilot in Claude Desktop, Claude Code, Codex, GitHub Copilot, VS Code, Antigravity or OpenCode.",
 f'''{h2("before","Before you start")}
<p>You need a Quarks account with access to ESS. Claude Desktop needs nothing else. The other apps also need uv; the steps below include it, and on Windows or Linux see <a href="https://docs.astral.sh/uv/getting-started/installation/">how to install uv</a>.</p>
{h2("app","Which app do you use?")}
{tabs}{panels}
{h2("assistant","Or let your assistant do it")}
<p>In any app that can run commands, paste this and it follows the same steps for you, asking before it installs anything.</p>
{code(SETUP)}
{note('Installed? Next, <a href="sign-in.html">sign in once</a> with your Quarks account. It covers ESS and Teams together.')}''',
 toc=[("before","Before you start"),("app","Which app do you use?"),("assistant","Let your assistant do it")])

# ---------- Sign in ----------
page("sign-in.html","Get started","Sign in","One sign-in with your Quarks account covers ESS, your calendar and Teams.",
 "Sign in to QPilot once with your Quarks Microsoft account.",
 f'''{h2("first","Sign in the first time")}
<ol>
<li>Ask your assistant:{say("Log in to QPilot")}</li>
<li>A browser window opens on the usual Quarks sign-in page. Sign in there as you normally would, including any approval on your phone.</li>
<li>The window closes by itself when you are done. The first sign-in can take a few minutes.</li>
</ol>
<p>That one sign-in covers ESS and your Microsoft 365 workspace, so there is no second login for Teams.</p>
{h2("after","After that")}
<p>You rarely need to think about it again. QPilot keeps you signed in and renews the session quietly. If it ever needs you to sign in again, it says so and asks your assistant to open the window.</p>
{h2("sees","What QPilot can see")}
<ul>
<li><strong>ESS:</strong> your timesheets, leave and attendance, the same as you see when you open ESS.</li>
<li><strong>Microsoft 365:</strong> your calendar, your Teams chats and the transcripts of meetings you organised. It reads these when you ask, and sends a Teams message or email only after you say yes.</li>
<li><strong>Your password:</strong> never. You type it on the Microsoft page, not into QPilot or your assistant.</li>
</ul>
{note('Want the details? <a href="privacy.html">Privacy and security</a> lists what is stored and where.')}''',
 toc=[("first","Sign in the first time"),("after","After that"),("sees","What QPilot can see")])

# ---------- First timesheet ----------
page("first-timesheet.html","Get started","Your first timesheet","A two-minute walkthrough: from your calendar to a filed timesheet.",
 "Fill your first ESS timesheet with QPilot.",
 f'''{h2("ask","1. Ask for it")}
<p>Type <code>/timesheet</code> if your app has the command, or just ask:</p>
{say("Fill today's timesheet from my meetings")}
{h2("check","2. Check the draft")}
<p>QPilot reads your calendar and drafts the day: one row for each meeting, and a last row for the rest of your shift. Give each meeting a category, and say what you worked on in the last row. Change any hours you like.</p>
<p>In Claude Desktop the draft opens as a small form. In other apps it shows as a table in the chat.</p>
{h2("approve","3. Say yes")}
<p>QPilot shows exactly what it will file in ESS. Say yes, or press Submit in the form, and it files the timesheet and tells you it went through.</p>
{APPROVE}
{h2("next","What next")}
<p>The <a href="timesheets.html">Timesheets guide</a> covers whole weeks and changing past entries. Then try <a href="leave.html">leave</a> or <a href="teams.html">catching up on Teams</a>.</p>''',
 toc=[("ask","Ask for it"),("check","Check the draft"),("approve","Say yes"),("next","What next")])

# ---------- Updates ----------
page("updates.html","Get started","Staying up to date","Restart your app to get the newest QPilot. There is nothing to download.",
 "How QPilot updates.",
 f'''{h2("how","How updates work")}
<p>Each time your app starts QPilot, it checks for a newer version and uses it. So restarting the app is the update. This works the same in every app, including the Claude Desktop extension.</p>
<p>The commands <code>/timesheet</code> and <code>/unread</code> come with the plugin and update through your app:</p>
<ul>
<li><strong>Claude Code:</strong> turn on auto-update once: open <code>/plugin</code>, go to Marketplaces, pick qpilot and enable auto-update.</li>
<li><strong>Codex:</strong> updates by itself.</li>
<li><strong>Others:</strong> reinstall the plugin, or copy the skills again, when the release notes mention a change to the commands.</li>
</ul>
{h2("new","What is new")}
<p>See the <a href="{REPO}/blob/main/CHANGELOG.md">release notes</a>.</p>
{h2("old","Set up before version 3.5.0?")}
<p>Older setups do not update by themselves. Reinstall using the steps on the <a href="install.html">Install</a> page. If your settings name <code>ess-autopilot</code> or <code>ess-timesheet</code>, remove that entry first; your sign-in carries over.</p>''',
 toc=[("how","How updates work"),("new","What is new"),("old","Set up before 3.5.0?")])

# ---------- Timesheets ----------
page("timesheets.html","Guides","Timesheets","QPilot drafts your timesheet from your calendar, shows it to you, and files it in ESS once you say yes.",
 "Fill, review and change ESS timesheets with QPilot.",
 f'''{h2("fill","Fill in a day")}
<p>Type <code>/timesheet</code> or just ask:</p>
{say("Fill today's timesheet from my meetings")}
<p>QPilot reads your calendar and gives each meeting its own row, leaving out meetings you declined, cancelled events and all-day events. The last row covers the rest of your shift and starts with the category you use most.</p>
<p>If you work on more than one project, QPilot asks which one.</p>
{h2("review","Check it before it is filed")}
<p>In apps that can show forms, such as Claude Desktop, the draft opens as a small form you can edit. Elsewhere it appears as a table in the chat; tell QPilot what to change.</p>
<ul><li>Pick a category for each meeting.</li><li>Describe what you worked on in the last row.</li><li>Adjust any hours.</li></ul>
{APPROVE}
{h2("week","Fill in several days")}
<p>Ask for a range, such as "fill Monday to Friday". QPilot drafts and files one day at a time and asks you to approve each one, so a mistake on one day never spreads to the rest.</p>
{h2("edit","Change something you already filed")}
{say("Show my recent timesheets")}
<p>You see what you have filed and which entries can still change. Then say what to change, for example "make Tuesday's client call 1 hour". Entries your manager has approved cannot be changed.</p>
{h2("limits","Good to know")}
<ul>
<li>Days your project has locked in ESS cannot be filled. Ask for an unlock in ESS first.</li>
<li>A day you have already filed cannot be drafted again. Change its entries instead.</li>
<li>Rows are rounded to the nearest quarter hour.</li>
</ul>''',
 toc=[("fill","Fill in a day"),("review","Check it before it is filed"),("week","Fill in several days"),("edit","Change something you filed"),("limits","Good to know")])

# ---------- Leave ----------
page("leave.html","Guides","Leave","Check how many days you have left and apply for leave without opening ESS.",
 "Check leave balances and apply for leave in ESS with QPilot.",
 f'''{h2("balance","Check your balance")}
{say("How much leave do I have left?")}
<p>You see each leave type with the days you have available, and any requests still waiting for approval.</p>
{h2("apply","Apply for leave")}
<p>Say the dates and the type of leave, and a short reason:</p>
{say("Take Friday off as casual leave, family event")}
{say("Apply for sick leave from 15 to 17 December")}
<p>QPilot shows the request exactly as ESS will receive it. Say yes and it applies; your manager then approves it as usual.</p>
{APPROVE}
{h2("half","Half days")}
<p>Give one date and the start and end time, up to 4 hours:</p>
{say("Half day leave tomorrow from 2 pm to 6 pm")}
{h2("optional","Optional holidays")}
<p>An optional holiday takes one date from the list in ESS.</p>
{h2("limits","Good to know")}
<ul><li>To cancel a request, do it in ESS for now.</li><li>If ESS turns a request down, for example for too few days left, QPilot shows you the reason.</li></ul>''',
 toc=[("balance","Check your balance"),("apply","Apply for leave"),("half","Half days"),("optional","Optional holidays"),("limits","Good to know")])

# ---------- Attendance ----------
page("attendance.html","Guides","Attendance","Find the days with a missed punch or short hours, and ask for a correction in one go.",
 "Review attendance and request corrections in ESS with QPilot.",
 f'''{h2("find","Find days that need fixing")}
{say("Which days this month need fixing?")}
<p>QPilot looks at your month and lists each weekday that needs a correction: days marked absent, a missing out punch, or fewer hours than your shift. It also shows a count of days by status.</p>
<p>By default a full day is 8 hours. If your project has a different shift, name the project and QPilot judges by that shift.</p>
{h2("fix","Ask for a correction")}
{say("Fix 3 December: in at 9:30, out at 6:30, forgot to punch out")}
<p>QPilot suggests times for each day it found, but they are estimates. Check them before you agree. You can fix the in time, the out time or both. Corrections go to your manager for approval.</p>
{APPROVE}
{h2("limits","Good to know")}
<ul><li>Only past weekdays can be corrected.</li><li>Times are in 24-hour or plain form, such as 18:30 or 6:30 pm.</li></ul>''',
 toc=[("find","Find days that need fixing"),("fix","Ask for a correction"),("limits","Good to know")])

# ---------- Teams ----------
page("teams.html","Guides","Teams and meetings","Catch up on unread chats, see your agenda and recap a meeting, without opening Teams.",
 "Catch up on Teams chats, your calendar and meetings with QPilot.",
 f'''{h2("unread","Catch up on unread chats")}
<p>Type <code>/unread</code> or ask:</p>
{say("What did I miss on Teams since this morning?")}
<p>You get a short summary by person or chat, with anything that needs your reply first. Ask to open a chat in full if you want the whole thread.</p>
{h2("agenda","See your agenda")}
{say("What's on my calendar tomorrow?")}
<p>QPilot reads your Quarks calendar for any days you ask about, up to a month at a time.</p>
{h2("recap","Recap a meeting")}
{say("Recap this morning's sprint planning")}
<p>QPilot reads who attended, the meeting chat and the transcript, and sums up what was said and decided.</p>
{h2("send","Send a message or email")}
{say("Reply to Priya on Teams: I'll send the deck by 4")}
{say("Email anil@quarks.com about tomorrow's demo moving to 3 pm")}
<p>QPilot writes the message and shows you exactly what will go out and to whom. Read it, ask for changes if you like, then say to send it. Many apps also show a Send button to confirm. If you change your mind, say so and nothing is sent.</p>
{APPROVE}
{h2("limits","Good to know")}
<ul>
<li>QPilot can reply in a chat you already have, start a chat with one person by their email address (people outside Quarks too, if Teams lets you chat with them), or send a plain email. It cannot add attachments, forward or reply to an email, message a group chat it is not already in, or accept a meeting.</li>
<li>A message you have not sent is kept for ten minutes, then thrown away.</li>
<li>Recaps work for meetings from the last 30 days. Microsoft only shares the transcript and meeting chat with the person who organised the meeting.</li>
<li>A transcript exists only if someone turned on transcription in the meeting.</li>
</ul>''',
 toc=[("unread","Unread chats"),("agenda","Your agenda"),("recap","Recap a meeting"),("send","Send a message"),("limits","Good to know")])

# ---------- Reference ----------
groups = [
 ("account","Your account",[("Sign in","login","Signs you in to ESS and Microsoft 365 once. Your password goes to Microsoft, never to QPilot.",False)]),
 ("timesheets","Timesheets",[
  ("Draft a timesheet","plan_timesheet","Builds a day from your calendar and shows it for review.",False),
  ("File a timesheet","submit_timesheet","Files a timesheet you approved.",True),
  ("See what you filed","list_timesheets","Lists recent entries and which can still change.",False),
  ("Change an entry","edit_timesheet","Updates an entry your manager has not approved yet.",True),
  ("See projects and categories","get_timesheet_options","Shows what you can book time against, and locked days.",False)]),
 ("leave","Leave",[
  ("Check balance and requests","list_leaves","Shows days available per leave type and requests waiting for approval.",False),
  ("Apply for leave","apply_leave","Full days, a date range or a half day.",True)]),
 ("attendance","Attendance",[
  ("See attendance","get_attendance","Shows a month by status and the days that need a correction.",False),
  ("Fix a punch","correct_attendance","Asks your manager to correct an in or out time.",True)]),
 ("teams","Teams and meetings",[
  ("See your agenda","agenda","Lists your meetings for the days you ask about.",False),
  ("Recap a meeting","meeting_recap","Reads attendees, meeting chat and transcript for a summary.",False),
  ("Catch up","catch_up","Shows unread messages in your Teams chats.",False),
  ("Read a chat","read_chat","Opens one chat so you can see the full thread.",False),
  ("Write a Teams message","prepare_message","Writes a reply in a chat, or a new message to one person, and shows it to you.",False),
  ("Write an email","prepare_email","Writes a plain email and shows it to you.",False),
  ("Send it","send_draft","Sends the message or email you approved, exactly as shown.",True),
  ("Throw it away","discard_draft","Drops a message or email you decided not to send.",False)]),
]
def badge(w): return '<span class="badge asks">Asks first</span>' if w else '<span class="badge read">Read only</span>'
ref = f'''{note('<strong>Asks first</strong> means QPilot shows you exactly what it will send and waits for your yes. <strong>Read only</strong> actions never change anything in ESS or Teams. Writing a message only shows it to you; nothing goes out until you approve sending it.')}
{h2("commands","Commands")}
<p>Shortcuts for the two things people do most, in apps that support them. You can always ask in your own words instead.</p>
<div class="table">
<div class="row two"><code>/timesheet [date]</code><span>Draft a day's timesheet from your calendar (today if you give no date) and open it for review.</span></div>
<div class="row two"><code>/unread [since]</code><span>Sum up your unread Teams chats (the last day if you give no time).</span></div>
</div>
''' + "".join(h2(g, t) + '<div class="table">' + "".join(
  f'<div class="row"><div><strong>{n}</strong><br><code>{tool}</code></div><span>{d}</span>{badge(w)}</div>' for n,tool,d,w in rows) + '</div>' for g,t,rows in groups)
page("reference.html","Reference","Everything QPilot can do","Every action, in plain words. The grey name under each is what your app calls it, useful when you check a log or ask for one by name.",
 "Every QPilot command and action, with what it does.", ref,
 toc=[("commands","Commands")] + [(g,t) for g,t,_ in groups], wide=True)

# ---------- Troubleshooting ----------
page("troubleshooting.html","Help","Troubleshooting","Fixes for the problems people run into most.",
 "Fix common QPilot problems.",
 f'''{h2("tools","My app does not show QPilot")}
<ul><li>Restart the app after installing. Most apps only load new tools on start.</li>
<li>For every app except Claude Desktop, check that uv is installed: run <code>uv --version</code> in a terminal.</li>
<li>Check QPilot itself runs. It should print <code>selfcheck ok</code>:{code("uvx --from " + SRC + " qpilot --selfcheck")}</li></ul>
{h2("signin","The sign-in window does not open, or sign-in times out")}
<ul><li>The first sign-in can take a few minutes. In Codex, add the timeout line from the <a href="install.html#codex">install steps</a>.</li>
<li>If the window never appears, install the browser QPilot uses:{code("uvx --from " + SRC + " playwright install chromium")}</li></ul>
{h2("busy","It says the browser is busy or already in use")}
<p>Only one copy of QPilot can use your sign-in at a time. Close the other app that runs QPilot, or remove QPilot from one of them. This also happens if QPilot was added twice to the same app, for example as a plugin and by hand.</p>
{h2("signout","Sign out, or start fresh")}
<p>Quit your app, then delete the <code>.qpilot</code> folder in your home folder. The next time you use QPilot, it asks you to sign in again.</p>
{h2("locked","A timesheet day is locked")}
<p>Your project has closed that day in ESS. Ask for an unlock in ESS, then try again.</p>
{h2("recap","A meeting recap is empty")}
<p>Microsoft shares transcripts and meeting chat only with the organiser, and only when transcription was turned on. Meetings older than 30 days are not available.</p>
{h2("send","A message or email will not send")}
<ul><li>"You cannot start a Teams chat with yourself": Teams has no chat with yourself. Send yourself an email instead, or pick someone else.</li>
<li>QPilot asks you to sign in again the first time you send: sending needs one more permission from Microsoft. Ask your assistant to log in to QPilot, then ask it to write the message again.</li>
<li>"Draft not found, expired or already sent": a written message lasts ten minutes and sends once. Ask QPilot to write it again.</li></ul>
{h2("more","Still stuck?")}
<p><a href="{REPO}/issues">Open an issue on GitHub</a> with what you asked and what happened. Leave out personal details.</p>''',
 toc=[("tools","App does not show QPilot"),("signin","Sign-in problems"),("busy","Browser is busy"),("signout","Sign out"),("locked","Locked day"),("recap","Empty recap"),("send","Message will not send"),("more","Still stuck?")])

# ---------- Privacy ----------
page("privacy.html","Help","Privacy and security","What QPilot keeps, where it keeps it, and what it never sees.",
 "What QPilot stores and where.",
 f'''{h2("password","Your password")}
<p>QPilot never sees, asks for or stores your password. You type it on the real Microsoft sign-in page in a browser window.</p>
{h2("computer","On your computer")}
<p>Everything QPilot needs for ESS stays in the <code>.qpilot</code> folder in your home folder, readable only by you:</p>
<ul><li>A browser profile that keeps you signed in to ESS.</li><li>Your ESS session cookies.</li><li>A session key for the QPilot server.</li></ul>
<p>Delete that folder to sign out everywhere.</p>
{h2("server","On the QPilot server")}
<p>To read your calendar and Teams, the QPilot server run by Quarks keeps your Microsoft sign-in tokens, encrypted. It reads your calendar, chats and transcripts only when you ask, and does not store them. A message or email you ask QPilot to write is kept there, encrypted, until it is sent or for ten minutes at most. It has no access to ESS.</p>
{h2("assistant","Your AI assistant")}
<p>What QPilot finds, such as a timesheet or a chat summary, goes into your conversation, and from there to your assistant's provider, like anything else you type in the chat.</p>
{h2("writes","Nothing goes out without you")}
<p>Every timesheet, edit, leave request, attendance correction, Teams message and email is shown to you first and only sent after you say yes.</p>''',
 toc=[("password","Your password"),("computer","On your computer"),("server","On the QPilot server"),("assistant","Your AI assistant"),("writes","Nothing goes out without you")])
# ---------- FAQ ----------
page("faq.html","Help","Questions","Short answers to what people ask before and after they install QPilot.",
 "Common questions about QPilot.",
 f'''{h2("who","Who can use QPilot?")}
<p>Anyone at Quarks with an ESS login and a Quarks Microsoft account.</p>
{h2("which-app","Which AI app should I use?")}
<p>The one you already use. If you have none, Claude Desktop is the easiest: one download and no terminal. See <a href="install.html">Install</a>.</p>
{h2("cost","Does it cost anything?")}
<p>QPilot is free. You need your own AI app, which may have its own plan.</p>
{h2("send","Can QPilot send anything without asking me?")}
<p>No. Every timesheet, leave request, attendance correction, Teams message and email is shown to you first and only sent after you say yes.</p>
{h2("approve","Can it approve timesheets or leave for my team?")}
<p>No. QPilot only works on your own timesheets, leave and attendance.</p>
{h2("two-apps","Can I use QPilot in two apps at once?")}
<p>Install it in as many as you like, but only one can use it at a time, since they share one ESS sign-in. Close one before using the other.</p>
{h2("update","How do I get the newest version?")}
<p>Restart your app. See <a href="updates.html">Staying up to date</a>.</p>
{h2("official","Is this an official ESS tool?")}
<p>No. QPilot is built at Quarks and uses ESS the same way you do in a browser. It is not made or supported by BreezingMinds.</p>''',
 toc=[("who","Who can use it"),("which-app","Which app"),("cost","Cost"),("send","Sending"),("approve","Approving"),("two-apps","Two apps"),("update","Updates"),("official","Official tool")])

# ---------- What's new ----------
page("whats-new.html","Help","What's new","The changes you will notice, newest first. Restart your app to get them.",
 "Recent QPilot changes.",
 f'''{h2("v3-7","December 2026: version 3.7")}
<ul><li>Send Teams messages and email by asking. QPilot shows you exactly what will go out and sends it only after you say yes. See <a href="teams.html#send">Teams and meetings</a>.</li>
<li>Sign in again once to allow sending. Ask your assistant to log in to QPilot; it usually finishes without a prompt.</li></ul>
{h2("v3-6","December 2026: version 3.6")}
<ul><li>New docs site, the one you are reading.</li>
<li>QPilot has a name and an icon: a green hexagon in the Quarks colours.</li>
<li>Claude Desktop extension: download one file, open it, done. It updates itself when you restart Claude.</li>
<li>Works in GitHub Copilot and VS Code.</li></ul>
{h2("v3-5","December 2026: version 3.5")}
<ul><li>Updates arrive when you restart your app. No commands to run.</li></ul>
{h2("v3-4","December 2026: version 3.4")}
<ul><li>Draft a timesheet from your calendar with <code>/timesheet</code>. Some apps show it as a form you can edit before filing.</li>
<li>Catch up on Teams with <code>/unread</code>.</li>
<li>Works in Codex and Antigravity.</li></ul>
<p>The full list of changes is in the <a href="{REPO}/blob/main/CHANGELOG.md">release notes</a>.</p>''',
 toc=[("v3-7","Version 3.7"),("v3-6","Version 3.6"),("v3-5","Version 3.5"),("v3-4","Version 3.4")])
print("ok")
