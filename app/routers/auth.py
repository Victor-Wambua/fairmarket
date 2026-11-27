from __future__ import annotations

import hashlib
import io
import re
from datetime import timedelta

import pyotp
import segno
from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.charts import trusted_html
from app.config import settings
from app.db import get_db
from app.models import MFA_ROLES, AuthSession, CommunityReport, User, now
from app.security import (
    audit,
    check_totp,
    client_ip,
    create_session,
    destroy_session,
    enforce,
    hash_password,
    new_totp_secret,
    password_problem,
    verify_csrf,
    verify_password,
)
from app.web import redirect, render, session_user

router = APIRouter()
EMAIL_RE = re.compile(r"^[^@\s]{1,64}@[^@\s]+\.[^@\s]{2,}$")
_DUMMY = hash_password("dummy-password-for-timing")


def _safe_next(n: str) -> str:
    return n if n.startswith("/") and not n.startswith("//") and "\\" not in n else "/"


def _set_auth(resp, token: str) -> None:
    resp.set_cookie(
        "fm_auth",
        token,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        max_age=settings.session_hours * 3600,
    )


@router.get("/register")
def register_form(request: Request):
    return render(request, "register.html", values={}, errors={})


@router.post("/register", dependencies=[Depends(verify_csrf)])
def register(
    request: Request,
    email: str = Form(""),
    display: str = Form(""),
    password: str = Form(""),
    db: Session = Depends(get_db),
):
    enforce(f"reg:{client_ip(request)}", settings.rate_register_per_hour, 3600)
    email = email.strip().lower()
    errors: dict[str, str] = {}
    if not EMAIL_RE.match(email) or len(email) > 254:
        errors["email"] = "Enter a valid email address."
    pp = password_problem(password)
    if pp:
        errors["password"] = pp
    if len(display) > 60:
        errors["display"] = "Name is too long."
    if not errors and db.scalar(select(User).where(User.email == email)):
        errors["email"] = "Could not create that account. Try signing in instead."
    if errors:
        return render(
            request, "register.html", code=422, values={"email": email, "display": display}, errors=errors
        )
    u = User(email=email, display=display.strip(), password_hash=hash_password(password), role="consumer")
    db.add(u)
    db.commit()
    audit(db, u, "user.registered", f"user:{u.id}")
    return redirect("/login", "registered")


@router.get("/login")
def login_form(request: Request, next: str = "/"):
    return render(request, "login.html", values={"next": _safe_next(next)}, errors={})


@router.post("/login", dependencies=[Depends(verify_csrf)])
def login(
    request: Request,
    email: str = Form(""),
    password: str = Form(""),
    next: str = Form("/"),
    db: Session = Depends(get_db),
):
    ip = client_ip(request)
    enforce(f"login:{ip}", settings.rate_login_per_min, 60)
    email = email.strip().lower()
    u = db.scalar(select(User).where(User.email == email))
    bad = render(
        request,
        "login.html",
        code=401,
        values={"email": email, "next": _safe_next(next)},
        errors={"_": "Email or password is not correct."},
    )
    if u and u.locked_until and u.locked_until > now():
        audit(db, None, "login.blocked_locked", f"user:{u.id}")
        return render(
            request,
            "login.html",
            code=423,
            values={"email": email, "next": _safe_next(next)},
            errors={"_": "This account is temporarily locked. Try again later."},
        )
    ok = verify_password(u.password_hash if u else _DUMMY, password) and u is not None and u.is_active
    if not ok:
        if u:
            u.failed_logins += 1
            if u.failed_logins >= settings.login_lock_after:
                u.locked_until = now() + timedelta(minutes=settings.login_lock_minutes)
                u.failed_logins = 0
                audit(db, None, "login.locked", f"user:{u.id}")
            db.commit()
        audit(db, None, "login.failed", "", ip_hint=ip[:3])
        return bad
    assert u is not None
    u.failed_logins = 0
    db.commit()
    mfa_needed = u.role in MFA_ROLES
    token = create_session(db, u, mfa_ok=False)
    audit(db, u, "login.password_ok", f"user:{u.id}", mfa_required=mfa_needed)
    dest = ("/mfa" if u.totp_enabled else "/mfa/setup") if mfa_needed else _safe_next(next)
    resp = RedirectResponse(dest, status_code=303)
    _set_auth(resp, token)
    return resp


@router.get("/mfa")
def mfa_form(request: Request, db: Session = Depends(get_db)):
    u, ok = session_user(request, db)
    if not u:
        return redirect("/login")
    if ok:
        return redirect("/staff")
    if not u.totp_enabled:
        return redirect("/mfa/setup")
    return render(request, "mfa.html", user=u, errors={})


@router.post("/mfa", dependencies=[Depends(verify_csrf)])
def mfa_verify(request: Request, code: str = Form(""), db: Session = Depends(get_db)):
    u, ok = session_user(request, db)
    if not u:
        return redirect("/login")
    enforce(f"mfa:{u.id}", 8, 300)
    if not u.totp_enabled or not check_totp(u, code.strip()):
        audit(db, u, "mfa.failed", f"user:{u.id}")
        return render(request, "mfa.html", user=u, code=401, errors={"code": "That code is not correct."})
    db.commit()
    s = db.scalar(
        select(AuthSession).where(
            AuthSession.token_hash == hashlib.sha256(request.cookies["fm_auth"].encode()).hexdigest()
        )
    )
    assert s is not None
    s.mfa_ok = True
    db.commit()
    audit(db, u, "mfa.ok", f"user:{u.id}")
    return redirect("/staff")


@router.get("/mfa/setup")
def mfa_setup(request: Request, db: Session = Depends(get_db)):
    u, ok = session_user(request, db)
    if not u or u.role not in MFA_ROLES:
        return redirect("/login")
    if u.totp_enabled:
        return redirect("/mfa")
    if not u.totp_secret:
        u.totp_secret = new_totp_secret()
        db.commit()
    uri = pyotp.TOTP(u.totp_secret).provisioning_uri(name=u.email, issuer_name="FairMarket")
    buf = io.BytesIO()
    segno.make(uri).save(buf, kind="svg", scale=4, xmldecl=False, svgns=True, nl=False)
    qr = trusted_html(buf.getvalue().decode())
    return render(request, "mfa_setup.html", user=u, secret=u.totp_secret, uri=uri, qr=qr, errors={})


@router.post("/mfa/setup", dependencies=[Depends(verify_csrf)])
def mfa_setup_confirm(request: Request, code: str = Form(""), db: Session = Depends(get_db)):
    u, ok = session_user(request, db)
    if not u or u.role not in MFA_ROLES or not u.totp_secret:
        return redirect("/login")
    enforce(f"mfa:{u.id}", 8, 300)
    if not check_totp(u, code.strip()):
        uri = pyotp.TOTP(u.totp_secret).provisioning_uri(name=u.email, issuer_name="FairMarket")
        return render(
            request,
            "mfa_setup.html",
            user=u,
            code=401,
            secret=u.totp_secret,
            uri=uri,
            qr=trusted_html(""),
            errors={"code": "That code is not correct."},
        )
    u.totp_enabled = True
    db.commit()
    s = db.scalar(
        select(AuthSession).where(
            AuthSession.token_hash == hashlib.sha256(request.cookies["fm_auth"].encode()).hexdigest()
        )
    )
    assert s is not None
    s.mfa_ok = True
    db.commit()
    audit(db, u, "mfa.enrolled", f"user:{u.id}")
    return redirect("/staff")


@router.post("/logout", dependencies=[Depends(verify_csrf)])
def logout(request: Request, db: Session = Depends(get_db)):
    destroy_session(db, request.cookies.get("fm_auth"))
    resp = redirect("/", "loggedout")
    resp.delete_cookie("fm_auth")
    return resp


@router.get("/account")
def account(request: Request, db: Session = Depends(get_db)):
    u, ok = session_user(request, db)
    if not u or not ok:
        return redirect("/login?next=/account")
    mine = list(
        db.scalars(
            select(CommunityReport)
            .where(CommunityReport.reporter_id == u.id)
            .order_by(CommunityReport.id.desc())
        )
    )
    return render(request, "account.html", user=u, mine=mine)
