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
        "FM_RATE_ANON_PAGE_PER_MIN": "100000",
        "FM_RATE_LOGIN_PER_MIN": "1000",
    }
    with socket.socket() as s:
        if s.connect_ex(("localhost", PORT)) == 0:
            pytest.fail(f"port {PORT} in use")
    p = subprocess.Popen(  # noqa: S603 - fixed argv, no user input
        [sys.executable, "-m", "uvicorn", "app.asgi:app", "--port", str(PORT), "--log-level", "warning"],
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
