import os
import shutil
import tempfile
from collections.abc import Iterator
from pathlib import Path

import pyotp
import pytest

_TMP = Path(tempfile.mkdtemp(prefix="fm-test-"))
os.environ.update(
    {
        "FM_ENV": "test",
        "FM_AS_OF": "2026-11-27",
        "FM_EVIDENCE_DIR": str(_TMP / "evidence"),
        "FM_DATABASE_URL": f"sqlite:///{_TMP}/template.db",
        "FM_RATE_ANON_PAGE_PER_MIN": "100000",
        "FM_SECRET_KEY": "test-secret-key-0123456789abcdef0123",
    }
)

from fastapi.testclient import TestClient  # noqa: E402

from app.main import create_app, migrate  # noqa: E402
from app.security import limiter  # noqa: E402
from app.seed import DEMO_PASSWORD, DEMO_TOTP_SECRET, seed  # noqa: E402

TEMPLATE = _TMP / "template.db"
_OFFSETS: Iterator[int] = iter([])


FROZEN_NOW = 1_800_000_015.0  # mid-way through a 30 s TOTP step, so no step boundary can be crossed mid-test


def totp_now() -> str:
    """Next unused TOTP step (replay protection rejects reuse): offsets -1, 0, +1 within the accepted window.

    The server clock is frozen (see the ``app`` fixture), so the result never depends on the wall clock.
    """
    return pyotp.TOTP(DEMO_TOTP_SECRET).at(FROZEN_NOW + 30 * next(_OFFSETS))


@pytest.fixture(scope="session", autouse=True)
def _template_db():
    migrate(f"sqlite:///{TEMPLATE}")
    from sqlalchemy.orm import sessionmaker

    from app.db import make_engine

    eng = make_engine(f"sqlite:///{TEMPLATE}")
    with sessionmaker(bind=eng)() as db:
        seed(db, demo_users=True)
    eng.dispose()


@pytest.fixture()
def app(tmp_path, monkeypatch):
    global _OFFSETS
    import time
    from types import SimpleNamespace

    import app.security as security

    monkeypatch.setattr(security, "time", SimpleNamespace(time=lambda: FROZEN_NOW, monotonic=time.monotonic))
    _OFFSETS = iter([-1, 0, 1])
    limiter.reset()
    path = tmp_path / "t.db"
    shutil.copy(TEMPLATE, path)
    return create_app(f"sqlite:///{path}")


@pytest.fixture()
def db(app):
    s = app.state.session_factory()
    yield s
    s.close()


class Client(TestClient):
    def csrf(self) -> str:
        from app.security import csrf_token

        if "fm_sid" not in self.cookies:
            self.get("/")
        return csrf_token(self.cookies["fm_sid"])

    def post_form(self, url, data=None, **kw):
        d = dict(data or {})
        d["csrf_token"] = self.csrf()
        return self.post(url, data=d, follow_redirects=False, **kw)

    def login(self, role, mfa=True):
        r = self.post_form("/login", {"email": f"{role}@fairmarket.example.test", "password": DEMO_PASSWORD})
        assert r.status_code == 303, r.text
        if role in ("editor", "admin") and mfa:
            r = self.post_form("/mfa", {"code": totp_now()})
            assert r.status_code == 303, r.text
        return self


@pytest.fixture()
def client(app):
    with Client(app, base_url="https://testserver") as c:
        yield c


@pytest.fixture()
def make_client(app):
    made = []

    def mk():
        c = Client(app, base_url="https://testserver")
        made.append(c)
        return c

    yield mk
    for c in made:
        c.close()
