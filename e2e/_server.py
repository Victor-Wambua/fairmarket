"""Test-only launcher: serves the app with a clock the e2e tests control (TOTP step), nothing else changes."""

import os
import sys
import time
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import uvicorn  # noqa: E402

import app.security as security  # noqa: E402

_clock = Path(os.environ["FM_E2E_CLOCK"])
_base = float(os.environ["FM_E2E_CLOCK_BASE"])


def _now() -> float:
    try:
        return float(_clock.read_text())
    except (OSError, ValueError):
        return _base


security.time = SimpleNamespace(time=_now, monotonic=time.monotonic)  # type: ignore[assignment]
uvicorn.run("app.asgi:app", port=int(os.environ["FM_E2E_PORT"]), log_level="warning")
