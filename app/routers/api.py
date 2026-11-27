"""Public data API for approved developers. Verified/curated data only: community reports are never served."""

from __future__ import annotations

import secrets
from datetime import date
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import services as svc
from app.calc.engine import KINDS, METHOD_VERSION, parse_usage, stale_info
from app.config import settings
from app.db import get_db
from app.models import ApiKey, Product, Provider, now
from app.routers.developer import hash_key
from app.security import limiter

router = APIRouter(prefix="/api/v1", tags=["v1"])
DISCLAIMER = (
    "Prices are as published by the cited source on the retrieval date shown; check 'stale'. Rows with data_class 'synthetic test data' are "
    "demonstration data. Totals are calculations under the stated usage assumptions, not recommendations."
)


def api_key(scope: str):
    def dep(request: Request, response: Response, db: Session = Depends(get_db)) -> ApiKey:
        auth = request.headers.get("authorization", "")
        raw = (
            auth[7:].strip()
            if auth.lower().startswith("bearer ")
            else request.headers.get("x-api-key", "").strip()
        )
        if not raw or "." not in raw:
            raise HTTPException(
                401,
                "Missing API key. Send 'Authorization: Bearer <key>'.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        prefix = raw.partition(".")[0]
        k = db.scalar(select(ApiKey).where(ApiKey.prefix == prefix))
        if not k or not secrets.compare_digest(k.key_hash, hash_key(raw)):
            raise HTTPException(401, "Invalid API key.", headers={"WWW-Authenticate": "Bearer"})
        if k.status != "active":
            raise HTTPException(401, "This key has been revoked.", headers={"WWW-Authenticate": "Bearer"})
        ok, remaining, retry = limiter.check(f"key:{k.id}", k.rate_limit_per_min, 60)
        response.headers["X-RateLimit-Limit"] = str(k.rate_limit_per_min)
        response.headers["X-RateLimit-Remaining"] = str(remaining)
        if not ok:
            raise HTTPException(
                429,
                "Rate limit exceeded.",
                headers={
                    "Retry-After": str(retry),
                    "X-RateLimit-Limit": str(k.rate_limit_per_min),
                    "X-RateLimit-Remaining": "0",
                },
            )
        if scope not in k.scopes.split(","):
            raise HTTPException(403, f"This key lacks the '{scope}' scope.")
        k.last_used_at = now()
        db.commit()
        return k

    return dep


def _meta(extra: dict | None = None) -> dict[str, Any]:
    return {
        "method_version": METHOD_VERSION,
        "disclaimer": DISCLAIMER,
        "includes_synthetic": settings.api_include_synthetic,
        **(extra or {}),
    }


def _prov(p: Provider, db: Session) -> dict:
    lv = svc.provider_last_verified(p)
    return {
        "slug": p.slug,
        "name": p.name,
        "industry": p.industry,
        "market": p.market,
        "coverage": p.coverage,
        "website": p.website,
        "services": p.services,
        "last_verified": lv.isoformat() if lv else None,
        "data_class": p.data_class,
        "sources": [
            {
                "label": s.label,
                "url": s.url,
                "retrieved_on": s.retrieved_on.isoformat(),
                "licence_note": s.licence_note,
                "data_class": s.data_class,
            }
            for s in p.sources
        ],
    }


def _visible(cls: str) -> bool:
    return settings.api_include_synthetic or cls != "synthetic test data"


@router.get("/providers", summary="List providers")
def providers(
    industry: str | None = None,
    q: str | None = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    _k: ApiKey = Depends(api_key("providers:read")),
):
    stmt = select(Provider).where(Provider.active.is_(True))
    if industry:
        if industry not in KINDS:
            raise HTTPException(422, "Unknown industry")
        stmt = stmt.where(Provider.industry == industry)
    rows = [
        p
        for p in db.scalars(stmt.order_by(Provider.name))
        if _visible(p.data_class) and (not q or q.lower() in p.name.lower())
    ]
    return {
        "meta": _meta({"total": len(rows), "limit": limit, "offset": offset}),
        "data": [_prov(p, db) for p in rows[offset : offset + limit]],
    }


@router.get("/providers/{slug}", summary="One provider")
def provider(slug: str, db: Session = Depends(get_db), _k: ApiKey = Depends(api_key("providers:read"))):
    p = db.scalar(select(Provider).where(Provider.slug == slug))
    if not p or not _visible(p.data_class):
        raise HTTPException(404, "Provider not found")
    return {"meta": _meta(), "data": _prov(p, db)}


@router.get("/products", summary="List products")
def products(
    industry: str | None = None, db: Session = Depends(get_db), _k: ApiKey = Depends(api_key("products:read"))
):
    stmt = select(Product).join(Provider)
    if industry:
        stmt = stmt.where(Product.kind == industry)
    return {
        "meta": _meta(),
        "data": [
            {
                "id": p.id,
                "provider": p.provider.slug,
                "kind": p.kind,
                "name": p.name,
                "currency": p.currency,
                "group": p.equivalence_group,
            }
            for p in db.scalars(stmt.order_by(Product.id))
            if _visible(p.provider.data_class)
        ],
    }


@router.get("/prices", summary="Current tariffs with source and freshness")
def prices(
    provider: str | None = None,
    industry: str | None = None,
    db: Session = Depends(get_db),
    _k: ApiKey = Depends(api_key("prices:read")),
):
    d, sd = svc.as_of(db), svc.stale_days(db)
    kinds = [industry] if industry else list(KINDS)
    out = []
    for kind in kinds:
        for t in svc.latest_tariffs(db, kind):
            if provider and t.provider_slug != provider or not _visible(t.data_class):
                continue
            st = stale_info(t.last_checked, d, sd)
            out.append(
                {
                    "provider": t.provider_slug,
                    "product_id": t.product_id,
                    "product": t.product_name,
                    "kind": t.kind,
                    "currency": t.currency,
                    "tariff_version": t.version,
                    "params": t.params,
                    "contract_months": t.contract_months,
                    "one_off_switching_minor": t.one_off_switching_minor,
                    "eligibility": t.eligibility,
                    "limitations": t.limitations,
                    "last_checked": t.last_checked.isoformat() if t.last_checked else None,
                    "age_days": st["age_days"],
                    "stale": st["stale"],
                    "source": {"label": t.source_label, "url": t.source_url, "licence_note": t.licence_note},
                    "data_class": t.data_class,
                }
            )
    return {"meta": _meta({"stale_after_days": sd, "as_of": d.isoformat()}), "data": out}


@router.get("/history", summary="Append-only price observations")
def history(
    provider: str | None = None,
    product_id: int | None = None,
    metric: str | None = None,
    industry: str | None = None,
    date_from: date | None = Query(None, alias="from"),
    date_to: date | None = Query(None, alias="to"),
    limit: int = Query(200, ge=1, le=1000),
    db: Session = Depends(get_db),
    _k: ApiKey = Depends(api_key("history:read")),
):
    obs = [
        o
        for o in svc.price_history(
            db,
            provider_slug=provider,
            product_id=product_id,
            metric=metric,
            start=date_from,
            end=date_to,
            industry=industry,
        )
        if _visible(o.data_class)
    ]
    return {"meta": _meta({"total": len(obs), "limit": limit}), "data": svc.history_records(obs[:limit])}


@router.get("/comparisons/{industry}", summary="Deterministic comparison under usage assumptions")
def comparison(
    industry: str,
    request: Request,
    group: str | None = None,
    db: Session = Depends(get_db),
    _k: ApiKey = Depends(api_key("comparisons:read")),
):
    if industry not in KINDS:
        raise HTTPException(404, "Unknown industry")
    usage, errors = parse_usage(industry, dict(request.query_params))
    if errors:
        raise HTTPException(422, "; ".join(errors.values()))
    cmp = svc.run_comparison(db, industry, usage, group, settings.api_include_synthetic)
    rows = [
        {
            "provider": r["t"].provider_slug,
            "monthly_total_minor": r["monthly_minor"],
            "currency": r["t"].currency,
            "one_off_switching_minor": r["one_off_minor"],
            "stale": r["stale"],
            "age_days": r["age_days"],
            "data_class": r["t"].data_class,
            "source_url": r["t"].source_url,
            "lines": [
                {"label": ln.label, "formula": ln.formula, "amount_minor": ln.amount_minor}
                for ln in r["calc"].lines
            ],
            "notes": r["calc"].notes,
        }
        for r in cmp["rows"]
    ]
    return {"meta": _meta(cmp["stamp"] | {"usage": usage}), "data": rows}


@router.get("/indicators/{name}", summary="Competition indicators (hhi, dispersion)")
def indicator(
    name: str,
    industry: str = "data_bundle",
    db: Session = Depends(get_db),
    _k: ApiKey = Depends(api_key("indicators:read")),
):
    if industry not in KINDS:
        raise HTTPException(422, "Unknown industry")
    note = "Indicator only. No finding about any firm's conduct is made or implied. Read /methodology."
    if name == "hhi":
        r = svc.indicator_hhi(db, industry)
        res = r["result"]
        return {
            "meta": _meta({"note": note, "confidence": r["conf"]}),
            "data": None
            if not res
            else {k: str(v) if not isinstance(v, (bool, int)) else v for k, v in res.items()}
            | {"period": r.get("period")},
        }
    if name == "dispersion":
        r = svc.indicator_dispersion(db, industry)
        res = r["result"]
        return {
            "meta": _meta({"note": note, "confidence": r["conf"], **r["cmp"]["stamp"]}),
            "data": None
            if not res
            else {k: str(v) if not isinstance(v, (bool, int)) else v for k, v in res.items()},
        }
    raise HTTPException(404, "Unknown indicator")


@router.get("/me", summary="Describe the calling key")
def me(k: ApiKey = Depends(api_key("providers:read"))):
    return {
        "name": k.name,
        "scopes": k.scopes.split(","),
        "rate_limit_per_min": k.rate_limit_per_min,
        "status": k.status,
    }
