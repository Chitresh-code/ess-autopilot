"""Start qpilot from the release branch, so the installed extension never goes stale.

Claude Desktop freezes a bundle's dependencies at install time. Fetching qpilot here
on every start keeps updates to a restart, the same as every other client.
"""

import os
import shutil
import subprocess
import sys

SOURCE = "git+https://github.com/Chitresh-code/qpilot-local@release"

# uv run exports its own path as UV; the PATH lookup covers running this by hand.
uv = os.environ.get("UV") or shutil.which("uv")
if not uv:
    sys.exit("qpilot: uv not found")

# Chromium is a no-op when already installed. Its output goes to stderr because stdout is the MCP channel.
subprocess.run([uv, "tool", "run", "--from", SOURCE, "playwright", "install", "chromium"], stdout=sys.stderr)
# subprocess rather than exec: Windows has no real exec, and the client watches this process.
sys.exit(subprocess.run([uv, "tool", "run", "--from", SOURCE, "qpilot", *sys.argv[1:]]).returncode)
