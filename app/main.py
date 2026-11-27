"""FairMarket application factory."""

from __future__ import annotations

from argparse import Namespace
from pathlib import Path

from alembic.config import Config
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.orm import sessionmaker
from starlette.exceptions import HTTPException

from alembic import command
from app.config import ROOT, settings
from app.db import make_engine
from app.security import limiter
from app.web import new_sid, render

CSP = (
    "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; object-src 'none'; "
    "base-uri 'self'; form-action 'self'; frame-ancestors 'none'"
)


def migrate(url: str | None = None) -> None:
    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(ROOT / "alembic"))
    cfg.cmd_opts = Namespace(x=[f"url={url or settings.database_url}"])
    command.upgrade(cfg, "head")


def create_app(database_url: str | None = None) -> FastAPI:
    from app.routers import admin, api, auth, developer, public, research, staff

    if settings.env not in ("dev", "test") and (
        settings.secret_key.startswith("dev-only") or len(settings.secret_key) < 32
    ):
        raise RuntimeError("FM_SECRET_KEY must be set to a random value of 32+ characters outside dev/test")
    url = database_url or settings.database_url
    app = FastAPI(
        title="FairMarket API",
        version="0.1.0",
        description="Verified price and competition-indicator data for approved developers. Pilot build: not production ready. "
        "Demo data is SYNTHETIC. See /methodology for how every figure is computed.",
        docs_url="/docs",
        redoc_url=None,
    )
    Path(settings.evidence_dir).mkdir(parents=True, exist_ok=True)
    eng = make_engine(url)
    app.state.engine = eng
    app.state.session_factory = sessionmaker(bind=eng, expire_on_commit=False, future=True)
    app.mount("/static", StaticFiles(directory=str(Path(__file__).parent / "static")), name="static")

    @app.middleware("http")
    async def _mw(request: Request, call_next):
        existing = request.cookies.get("fm_sid")
        fresh = not existing
        sid = existing or new_sid()
        request.state.sid = sid
        ip = request.client.host if request.client else "x"
        if not request.url.path.startswith("/static"):
            ok, _, retry = limiter.check(f"anon:{ip}", settings.rate_anon_page_per_min, 60)
            if not ok:
                return JSONResponse(
                    {"detail": "Too many requests"}, status_code=429, headers={"Retry-After": str(retry)}
                )
        resp: Response = await call_next(request)
        if fresh:
            resp.set_cookie(
                "fm_sid",
                sid,
                httponly=True,
                samesite="lax",
                secure=settings.cookie_secure,
                max_age=60 * 60 * 24 * 30,
            )
        resp.headers["Content-Security-Policy"] = CSP
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["X-Frame-Options"] = "DENY"
        resp.headers["Referrer-Policy"] = "same-origin"
        resp.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        if request.url.path.startswith(
            ("/login", "/staff", "/research", "/admin", "/developer", "/mfa", "/account")
        ):
            resp.headers["Cache-Control"] = "no-store"
        return resp

    @app.exception_handler(HTTPException)
    async def _http(request: Request, exc: HTTPException):
        if request.url.path.startswith("/api/"):
            return JSONResponse({"detail": exc.detail}, status_code=exc.status_code, headers=exc.headers)
        if exc.status_code == 303 and exc.headers:
            return Response(status_code=303, headers=exc.headers)
        titles = {403: "No access", 404: "Not found", 429: "Slow down"}
        r: HTMLResponse = render(
            request,
            "error.html",
            code=exc.status_code,
            title=titles.get(exc.status_code, "Something went wrong"),
            detail=str(exc.detail),
        )
        if exc.headers and "Retry-After" in exc.headers:
            r.headers["Retry-After"] = exc.headers["Retry-After"]
        return r

    @app.get("/health", include_in_schema=False)
    def health():
        try:
            with eng.connect() as c:
                c.execute(text("select 1"))
            return {"status": "ok", "env": settings.env}
        except Exception:
            return JSONResponse({"status": "degraded"}, status_code=503)

    for r in (
        public.router,
        auth.router,
        staff.router,
        research.router,
        developer.router,
        admin.router,
        api.router,
    ):
        app.include_router(r)
    return app
