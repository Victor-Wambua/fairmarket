"""Template rendering, auth dependencies, flash messages."""

from __future__ import annotations

import secrets
from collections.abc import Callable
from pathlib import Path
from typing import Any

from fastapi import Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session, object_session

from app.calc.money import fmt
from app.config import settings
from app.db import get_db
from app.models import MFA_ROLES, User
from app.security import csrf_token, load_session

BASE = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=str(BASE / "templates"))
templates.env.filters["money"] = lambda v, c="KES": fmt(int(v), c)
templates.env.filters["bp"] = lambda v: f"{int(v) / 100:.2f}%"
templates.env.filters["fmtdate"] = lambda d: d.isoformat() if d else "never"
templates.env.globals["settings_env"] = settings.env

CLASS_LABEL = {
    "synthetic test data": "Synthetic demonstration data",
    "verified live": "Verified live",
    "verified historical": "Verified historical",
    "officially published": "Officially published",
    "user-submitted": "User-submitted (not verified)",
    "mock integration": "Mock integration",
}
templates.env.globals["class_label"] = lambda c: CLASS_LABEL.get(c, c)

FLASH = {
    "saved": "Saved.",
    "submitted": "Submitted. Thank you.",
    "decided": "Decision recorded.",
    "verified": "Source re-verified.",
    "created": "Created.",
    "revoked": "Key revoked.",
    "approved": "Application approved.",
    "rejected": "Application rejected.",
    "role": "Role updated.",
    "loggedout": "You have been signed out.",
    "registered": "Account created. You can sign in now.",
    "imported": "Import committed.",
    "corr": "Correction request received. An editor will review it.",
}
STAFF_ROLES = {"editor", "researcher", "developer", "admin"}


def session_user(request: Request, db: Session) -> tuple[User | None, bool]:
    """Returns (user, mfa_complete). A password-only session for an MFA role is (user, False)."""
    s = load_session(db, request.cookies.get("fm_auth"))
    if not s:
        return None, False
    return s.user, (s.mfa_ok or s.user.role not in MFA_ROLES)


def current_user(request: Request, db: Session = Depends(get_db)) -> User | None:
    u, ok = session_user(request, db)
    return u if ok else None


def require(*roles: str) -> Callable[..., User]:
    allowed = set(roles) | {"admin"}

    def dep(request: Request, db: Session = Depends(get_db)) -> User:
        u, ok = session_user(request, db)
        if u is None:
            raise HTTPException(status_code=303, headers={"Location": f"/login?next={request.url.path}"})
        if not ok:
            raise HTTPException(status_code=303, headers={"Location": "/mfa"})
        if roles and u.role not in allowed:
            raise HTTPException(status_code=403, detail="Your role cannot open this page.")
        return u

    return dep


def render(request: Request, name: str, code: int = 200, **ctx: Any) -> HTMLResponse:
    from sqlalchemy import func, select

    from app.models import Provider

    sid = str(request.cookies.get("fm_sid") or getattr(request.state, "sid", ""))
    user = ctx.pop("user", None)
    db = request.app.state.session_factory()
    try:
        if user is None:
            user, _ = session_user(request, db)
        synthetic = (
            db.scalar(select(func.count(Provider.id)).where(Provider.data_class == "synthetic test data"))
            or 0
        ) > 0
        sess = object_session(user) if user is not None else None
        if user is not None and sess is not None and sess is db:
            sess.expunge(user)
    finally:
        db.close()
    base = {
        "request": request,
        "user": user,
        "csrf": csrf_token(sid),
        "path": request.url.path,
        "synthetic": synthetic,
        "flash": FLASH.get(request.query_params.get("msg", ""), ""),
    }
    base.update(ctx)
    return templates.TemplateResponse(request, name, base, status_code=code)


def redirect(url: str, msg: str | None = None) -> RedirectResponse:
    if msg:
        url += ("&" if "?" in url else "?") + "msg=" + msg
    return RedirectResponse(url, status_code=303)


def new_sid() -> str:
    return secrets.token_urlsafe(24)
