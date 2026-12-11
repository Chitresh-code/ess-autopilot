"""Browser session for ESS.

ESS has no token API: it uses a Laravel session cookie + CSRF token. A Playwright
browser profile saved on disk stays signed in to IAM, so ESS sessions renew silently.
Chromium drops session-only cookies (IAM's login cookie) on close, so breezingminds cookies are
also saved to cookies.json (mode 0600) and restored on launch. They never leave this machine.
"""
import asyncio
import json
import os
from pathlib import Path

from playwright.async_api import Error as PlaywrightError, async_playwright

BASE = "https://ess.breezingminds.com"
LOGIN_TIMEOUT_S = 300
# Older names of the home folder, newest first, so existing sign-ins survive each rename.
OLD_HOMES = (".ess-autopilot", ".ess-timesheet")


def migrate_home(user_home: Path) -> Path:
    home = user_home / ".qpilot"
    if not home.exists():
        old = next((user_home / n for n in OLD_HOMES if (user_home / n).is_dir()), None)
        if old:
            old.rename(home)
    return home


PROFILE = Path(os.environ.get("ESS_PROFILE_DIR", migrate_home(Path.home()) / "profile"))
COOKIES = PROFILE.parent / "cookies.json"

_pw = _ctx = page = None
_headless = None
lock = asyncio.Lock()

async def open_browser(headless: bool):
    global _pw, _ctx, page, _headless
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
    page = _ctx.pages[0] if _ctx.pages else await _ctx.new_page()
    _headless = headless


async def save_cookies() -> None:
    cookies = [c for c in await _ctx.cookies() if c["domain"].endswith("breezingminds.com")]
    fd = os.open(COOKIES, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(cookies, f)


def on_ess(url: str) -> bool:
    return url.startswith(BASE) and "/login" not in url


async def try_silent() -> bool:
    """Open ESS; if logged out, bounce through IAM, which succeeds if the IAM session is alive."""
    await page.goto(f"{BASE}/timesheet/add")
    if not on_ess(page.url):
        try:
            await page.goto(f"{BASE}/login/breezingminds", wait_until="commit")
        except PlaywrightError:
            pass  # redirect chain can abort the initial navigation; we check where we landed below
        await page.wait_for_load_state("networkidle")
    if on_ess(page.url):
        await save_cookies()
        return True
    return False


async def ensure_session() -> None:
    """Ensure a live ESS session, headless. Raises if a human login is needed."""
    await open_browser(headless=True)
    if not await try_silent():
        raise RuntimeError("Not logged in to ESS. Call the `login` tool first.")


async def timesheet_page() -> None:
    await ensure_session()
    if not page.url.startswith(f"{BASE}/timesheet/add"):
        await page.goto(f"{BASE}/timesheet/add")



async def post_json(path: str, fields: dict) -> object:
    """POST multipart form from inside the page so cookies + CSRF come from the live session."""
    return await page.evaluate(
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
