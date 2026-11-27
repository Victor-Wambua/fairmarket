from __future__ import annotations

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import services as svc
from app.db import get_db
from app.models import ROLES, ApiApplication, ApiKey, AuditLog, Setting, User, now
from app.security import audit, audit_chain_ok, verify_csrf
from app.web import redirect, render, require

router = APIRouter(prefix="/admin")
dep = require("admin")


@router.get("")
def admin_home(request: Request, db: Session = Depends(get_db), user: User = Depends(dep)):
    users = list(db.scalars(select(User).order_by(User.id)))
    apps = list(db.scalars(select(ApiApplication).order_by(ApiApplication.status, ApiApplication.id.desc())))
    logs = list(db.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(60)))
    keys = list(db.scalars(select(ApiKey).order_by(ApiKey.id.desc()).limit(30)))
    return render(
        request,
        "admin.html",
        user=user,
        users=users,
        apps=apps,
        logs=logs,
        keys=keys,
        roles=ROLES,
        chain_ok=audit_chain_ok(db),
        stale_days=svc.stale_days(db),
        errors={},
    )


@router.post("/users/{uid}/role", dependencies=[Depends(verify_csrf)])
def set_role(uid: int, role: str = Form(""), db: Session = Depends(get_db), user: User = Depends(dep)):
    u = db.get(User, uid)
    if not u or role not in ROLES or u.id == user.id:
        raise HTTPException(400, "Invalid role change (you cannot change your own role).")
    old = u.role
    u.role = role
    if role in ("editor", "admin") and not u.totp_enabled:
        u.totp_secret = None  # forces fresh MFA enrolment at next sign-in
    db.commit()
    audit(db, user, "user.role", f"user:{u.id}", old=old, new=role)
    return redirect("/admin", "role")


@router.post("/users/{uid}/active", dependencies=[Depends(verify_csrf)])
def set_active(uid: int, active: str = Form(""), db: Session = Depends(get_db), user: User = Depends(dep)):
    u = db.get(User, uid)
    if not u or u.id == user.id:
        raise HTTPException(400, "Invalid change")
    u.is_active = active == "1"
    db.commit()
    audit(db, user, "user.active", f"user:{u.id}", active=u.is_active)
    return redirect("/admin", "saved")


@router.post("/users/{uid}/reset-mfa", dependencies=[Depends(verify_csrf)])
def reset_mfa(uid: int, db: Session = Depends(get_db), user: User = Depends(dep)):
    u = db.get(User, uid)
    if not u:
        raise HTTPException(404, "User not found")
    u.totp_secret, u.totp_enabled, u.last_totp_step = None, False, 0
    db.commit()
    audit(db, user, "user.mfa_reset", f"user:{u.id}")
    return redirect("/admin", "saved")


@router.post("/applications/{aid}", dependencies=[Depends(verify_csrf)])
def decide_app(aid: int, decision: str = Form(""), db: Session = Depends(get_db), user: User = Depends(dep)):
    a = db.get(ApiApplication, aid)
    if not a or a.status != "pending" or decision not in ("approved", "rejected"):
        raise HTTPException(400, "Invalid decision")
    a.status, a.decided_by = decision, user.id
    if decision == "approved" and a.user.role in ("consumer", "contributor"):
        a.user.role = "developer"
    db.commit()
    audit(db, user, f"api.application.{decision}", f"application:{a.id}")
    return redirect("/admin", decision)


@router.post("/settings", dependencies=[Depends(verify_csrf)])
def settings_save(stale_days: int = Form(60), db: Session = Depends(get_db), user: User = Depends(dep)):
    if not 7 <= stale_days <= 365:
        raise HTTPException(400, "Stale age must be 7 to 365 days")
    row = db.get(Setting, "stale_days")
    if row:
        row.value = str(stale_days)
    else:
        db.add(Setting(key="stale_days", value=str(stale_days)))
    db.commit()
    audit(db, user, "settings.stale_days", "settings", value=stale_days)
    return redirect("/admin", "saved")


__all__ = ["now"]
