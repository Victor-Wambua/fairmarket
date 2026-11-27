"""Passwords, sessions, CSRF, TOTP, rate limiting, audit chain, upload validation."""

from __future__ import annotations

import hashlib
import hmac
import io
import json
import secrets
import time
from collections import defaultdict, deque
from datetime import timedelta

import pyotp
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import HTTPException, Request
from PIL import Image
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.models import AuditLog, AuthSession, User, now

ph = PasswordHasher()


def hash_password(pw: str) -> str:
    return ph.hash(pw)


def verify_password(h: str, pw: str) -> bool:
    try:
        return ph.verify(h, pw)
    except (VerificationError, InvalidHashError):
        return False


def password_problem(pw: str) -> str | None:
    if len(pw) < 10:
        return "Use at least 10 characters."
    if pw.lower() in {"password123", "1234567890", "qwertyuiop"} or len(set(pw)) < 5:
        return "That password is too easy to guess."
    return None


def _h(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()


# ---------- sessions ----------
def create_session(db: Session, user: User, mfa_ok: bool) -> str:
    token = secrets.token_urlsafe(32)
    db.add(
        AuthSession(
            token_hash=_h(token),
            user_id=user.id,
            mfa_ok=mfa_ok,
            expires_at=now() + timedelta(hours=settings.session_hours),
        )
    )
    db.commit()
    return token


def load_session(db: Session, token: str | None) -> AuthSession | None:
    if not token:
        return None
    s = db.scalar(select(AuthSession).where(AuthSession.token_hash == _h(token)))
    if s is None or s.expires_at < now() or not s.user.is_active:
        return None
    return s


def destroy_session(db: Session, token: str | None) -> None:
    if token:
        s = db.scalar(select(AuthSession).where(AuthSession.token_hash == _h(token)))
        if s:
            db.delete(s)
            db.commit()


# ---------- CSRF (HMAC of the anonymous browser id; stateless) ----------
def csrf_token(sid: str) -> str:
    return hmac.new(settings.secret_key.encode(), f"csrf:{sid}".encode(), hashlib.sha256).hexdigest()


async def verify_csrf(request: Request) -> None:
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return
    sid = request.cookies.get("fm_sid", "")
    supplied = request.headers.get("x-csrf-token", "")
    if not supplied:
        form = await request.form()
        supplied = str(form.get("csrf_token", ""))
    if not sid or not supplied or not hmac.compare_digest(supplied, csrf_token(sid)):
        raise HTTPException(status_code=403, detail="CSRF token missing or invalid")


# ---------- TOTP ----------
def new_totp_secret() -> str:
    return pyotp.random_base32()


def check_totp(user: User, code: str) -> bool:
    """Verify a code; reject replay of an already-used time step."""
    if not user.totp_secret or not code.isdigit() or len(code) != 6:
        return False
    t = pyotp.TOTP(user.totp_secret)
    step = int(time.time()) // 30
    for off in (-1, 0, 1):
        if hmac.compare_digest(t.at((step + off) * 30), code) and (step + off) > user.last_totp_step:
            user.last_totp_step = step + off
            return True
    return False


# ---------- rate limiting (in-process sliding window; see KNOWN-LIMITATIONS for multi-worker) ----------
class RateLimiter:
    def __init__(self) -> None:
        self.hits: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str, limit: int, window_s: int) -> tuple[bool, int, int]:
        """Returns (allowed, remaining, retry_after_seconds)."""
        t = time.monotonic()
        q = self.hits[key]
        while q and q[0] <= t - window_s:
            q.popleft()
        if len(q) >= limit:
            return False, 0, max(1, int(q[0] + window_s - t) + 1)
        q.append(t)
        return True, limit - len(q), 0

    def reset(self) -> None:
        self.hits.clear()


limiter = RateLimiter()


def enforce(key: str, limit: int, window_s: int) -> None:
    ok, _, retry = limiter.check(key, limit, window_s)
    if not ok:
        raise HTTPException(
            status_code=429, detail="Too many requests. Try again later.", headers={"Retry-After": str(retry)}
        )


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def ip_hash(request: Request) -> str:
    return hmac.new(settings.secret_key.encode(), client_ip(request).encode(), hashlib.sha256).hexdigest()[
        :16
    ]


# ---------- audit ----------
def _chain_hash(prev: str, at: str, actor: int | None, action: str, entity: str, detail: dict) -> str:
    return _h(json.dumps([prev, at, actor, action, entity, detail], sort_keys=True, default=str))


def audit(db: Session, actor: User | None, action: str, entity: str = "", **detail) -> None:
    last = db.scalar(select(AuditLog).order_by(AuditLog.id.desc()).limit(1))
    prev = last.hash if last else ""
    at = now().replace(microsecond=0)
    aid = actor.id if actor else None
    detail = json.loads(json.dumps(detail, default=str))
    db.add(
        AuditLog(
            at=at,
            actor_id=aid,
            action=action,
            entity=entity,
            detail=detail,
            prev_hash=prev,
            hash=_chain_hash(prev, at.isoformat(), aid, action, entity, detail),
        )
    )
    db.commit()


def audit_chain_ok(db: Session) -> bool:
    prev = ""
    for r in db.scalars(select(AuditLog).order_by(AuditLog.id)):
        if r.prev_hash != prev or r.hash != _chain_hash(
            prev, r.at.isoformat(), r.actor_id, r.action, r.entity, r.detail
        ):
            return False
        prev = r.hash
    return True


# ---------- upload validation ----------
class UploadError(ValueError):
    pass


def sanitize_image(data: bytes) -> tuple[bytes, str]:
    """Validate by magic bytes, bound size/pixels, decode and RE-ENCODE (drops EXIF/ICC/text chunks).

    Returns (clean_bytes, extension). Only PNG and JPEG are accepted (PDFs cannot be safely re-encoded).
    """
    if not data:
        raise UploadError("The file is empty.")
    if len(data) > settings.max_upload_bytes:
        raise UploadError("The file is larger than 3 MB.")
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        fmt = "PNG"
    elif data[:3] == b"\xff\xd8\xff":
        fmt = "JPEG"
    else:
        raise UploadError("Only PNG or JPEG images are accepted.")
    Image.MAX_IMAGE_PIXELS = settings.max_image_pixels
    try:
        with Image.open(io.BytesIO(data)) as im:
            if im.format != fmt:
                raise UploadError("File content does not match its type.")
            w, h = im.size
            if w * h > settings.max_image_pixels:
                raise UploadError("Image dimensions are too large.")
            im.load()
            clean = Image.new(
                "RGB" if fmt == "JPEG" else im.mode if im.mode in ("RGB", "RGBA", "L") else "RGBA", im.size
            )
            clean.paste(im.convert(clean.mode))
            out = io.BytesIO()
            clean.save(out, format=fmt)  # no exif= argument: metadata is not carried over
    except UploadError:
        raise
    except Exception as e:  # corrupt, truncated, decompression bomb
        raise UploadError("The image could not be read safely.") from e
    return out.getvalue(), "png" if fmt == "PNG" else "jpg"
