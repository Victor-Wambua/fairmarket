"""Browser end-to-end tests against a REAL running server (own temp database, demo data, as-of 2026-11-27)."""

import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
CHROME = os.environ.get(
    "CHROME",
    str(
        Path.home()
        / "Library/Caches/ms-playwright/chromium-1243/chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing"
    ),
)
PORT = int(os.environ.get("FM_E2E_PORT", "4421"))
BASE = f"http://localhost:{PORT}"
# The server runs with a controllable clock (e2e/_server.py): tests move it forward one TOTP step per login,
# so MFA codes never depend on the wall clock and replay protection is always satisfied.
CLOCK_BASE = 1_800_000_015.0  # mid-way through a 30 s TOTP step
_clock = {"file": None, "n": 0}


def fresh_totp(secret: str) -> str:
    """Advance the server clock by one TOTP step and return the matching code (deterministic)."""
    import pyotp

    _clock["n"] += 1
    now = CLOCK_BASE + 30 * _clock["n"]
    Path(_clock["file"]).write_text(str(now))
    return pyotp.TOTP(secret).at(now)


@pytest.fixture(scope="session")
def server():
    tmp = Path(tempfile.mkdtemp(prefix="fm-e2e-"))
    env = {
        **os.environ,
        "FM_DATABASE_URL": f"sqlite:///{tmp}/e2e.db",
        "FM_EVIDENCE_DIR": str(tmp / "ev"),
        "FM_SEED_DEMO": "1",
        "FM_AS_OF": "2026-11-27",
        "FM_ENV": "test",
        "FM_E2E_CLOCK": str(tmp / "clock"),
        "FM_E2E_CLOCK_BASE": str(CLOCK_BASE),
        "FM_E2E_PORT": str(PORT),
        "FM_RATE_ANON_PAGE_PER_MIN": "100000",
        "FM_RATE_LOGIN_PER_MIN": "1000",
    }
    _clock["file"] = str(tmp / "clock")
    _clock["n"] = 0
    (tmp / "clock").write_text(str(CLOCK_BASE))
    with socket.socket() as s:
        if s.connect_ex(("localhost", PORT)) == 0:
            pytest.fail(f"port {PORT} in use")
    p = subprocess.Popen(  # noqa: S603 - fixed argv, no user input
        [sys.executable, str(ROOT / "e2e" / "_server.py")],
        cwd=ROOT,
        env=env,
    )
    for _ in range(60):
        try:
            urllib.request.urlopen(BASE + "/health", timeout=1)  # noqa: S310 - fixed localhost URL
            break
        except Exception:
            time.sleep(0.5)
    else:
        p.kill()
        pytest.fail("server did not start")
    yield BASE
    p.terminate()
    p.wait(10)


@pytest.fixture(scope="session")
def browser():
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=CHROME)
        yield b
        b.close()


@pytest.fixture()
def ctx(browser, server):
    c = browser.new_context(viewport={"width": 1280, "height": 860}, accept_downloads=True)
    c.errors = []
    c.on(
        "page",
        lambda pg: (
            pg.on("console", lambda m: c.errors.append(m.text) if m.type == "error" else None),
            pg.on("pageerror", lambda e: c.errors.append(str(e))),
        ),
    )
    yield c
    c.close()
