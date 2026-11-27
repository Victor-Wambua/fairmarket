"""API developer portal: applications (approved by an admin), scoped keys, revocation."""

from __future__ import annotations

import hashlib
import secrets

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_db
from app.models import ApiApplication, ApiKey, User, now
from app.security import audit, enforce, verify_csrf
from app.web import redirect, render, require

router = APIRouter(prefix="/developer")
SCOPES = {
    "providers:read": "Provider directory",
    "products:read": "Products",
    "prices:read": "Current verified prices",
    "history:read": "Price history",
    "comparisons:read": "Comparisons",
    "indicators:read": "Competition indicators",
}
MAX_ACTIVE_KEYS = 5


def hash_key(k: str) -> str:
    # API keys are 192-bit random secrets, so a fast salted-free SHA-256 is appropriate (no dictionary attack surface).
    return hashlib.sha256(k.encode()).hexdigest()


def new_key() -> tuple[str, str]:
    prefix = ("fm_test_" if settings.env != "production" else "fm_live_") + secrets.token_hex(2)
    return prefix, f"{prefix}.{secrets.token_urlsafe(24)}"


def _page(
    request: Request,
    db: Session,
    user: User,
    status: int = 200,
    errors: dict | None = None,
    new_secret: str | None = None,
):
    apps = list(
        db.scalars(
            select(ApiApplication).where(ApiApplication.user_id == user.id).order_by(ApiApplication.id.desc())
        )
    )
    keys = list(db.scalars(select(ApiKey).where(ApiKey.user_id == user.id).order_by(ApiKey.id.desc())))
    return render(
        request,
        "developer.html",
        user=user,
        code=status,
        apps=apps,
        keys=keys,
        scopes=SCOPES,
        errors=errors or {},
        new_secret=new_secret,
    )


@router.get("")
def portal(request: Request, db: Session = Depends(get_db), user: User = Depends(require())):
    return _page(request, db, user)


@router.post("/apply", dependencies=[Depends(verify_csrf)])
def apply(
    request: Request,
    name: str = Form(""),
    purpose: str = Form(""),
    db: Session = Depends(get_db),
    user: User = Depends(require()),
):
    enforce(f"apiapply:{user.id}", 5, 3600)
    errors = {}
    if not 3 <= len(name.strip()) <= 100:
        errors["name"] = "Name must be 3 to 100 characters."
    if not 20 <= len(purpose.strip()) <= 600:
        errors["purpose"] = "Describe your use in 20 to 600 characters."
    if errors:
        return _page(request, db, user, 422, errors)
    a = ApiApplication(user_id=user.id, name=name.strip(), purpose=purpose.strip())
    db.add(a)
    db.commit()
    audit(db, user, "api.application", f"application:{a.id}")
    return redirect("/developer", "submitted")


@router.post("/keys", dependencies=[Depends(verify_csrf)])
async def create_key(request: Request, db: Session = Depends(get_db), user: User = Depends(require())):
    form = await request.form()
    errors = {}
    raw_app = str(form.get("application_id", ""))
    app_ = db.get(ApiApplication, int(raw_app)) if raw_app.isdigit() else None
    if not app_ or app_.user_id != user.id or app_.status != "approved":
        errors["application_id"] = (
            "Choose an approved application. Keys are issued only after an administrator approves it."
        )
    name = str(form.get("name", "")).strip()
    if not 3 <= len(name) <= 100:
        errors["key_name"] = "Key name must be 3 to 100 characters."
    scopes = [s for s in form.getlist("scopes") if s in SCOPES]
    if not scopes:
        errors["scopes"] = "Choose at least one scope."
    active = db.scalar(
        select(func.count(ApiKey.id)).where(ApiKey.user_id == user.id, ApiKey.status == "active")
    )
    if (active or 0) >= MAX_ACTIVE_KEYS:
        errors["key_name"] = f"You can have at most {MAX_ACTIVE_KEYS} active keys. Revoke one first."
    if errors:
        return _page(request, db, user, 422, errors)
    assert app_ is not None
    prefix, full = new_key()
    k = ApiKey(
        application_id=app_.id,
        user_id=user.id,
        name=name,
        prefix=prefix,
        key_hash=hash_key(full),
        scopes=",".join(scopes),
        rate_limit_per_min=60,
    )
    db.add(k)
    db.commit()
    audit(db, user, "api.key.created", f"key:{k.id}", scopes=k.scopes)
    return _page(request, db, user, new_secret=full)


@router.post("/keys/{kid}/revoke", dependencies=[Depends(verify_csrf)])
def revoke(kid: int, db: Session = Depends(get_db), user: User = Depends(require())):
    k = db.get(ApiKey, kid)
    if not k or k.user_id != user.id:
        raise HTTPException(404, "Key not found")
    k.status, k.revoked_at = "revoked", now()
    db.commit()
    audit(db, user, "api.key.revoked", f"key:{k.id}")
    return redirect("/developer", "revoked")
