from __future__ import annotations

import re
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app import services as svc
from app.calc.engine import (
    INFO_ONLY,
    KINDS,
    METHOD_VERSION,
    display_value,
    parse_usage,
    recommend,
    usage_spec,
)
from app.calc.indicators import SWITCH_WEIGHTS
from app.charts import line_chart, share_bars
from app.config import settings
from app.db import get_db
from app.models import CommunityReport, Correction, Provider, User
from app.security import UploadError, audit, enforce, hash_password, sanitize_image, verify_csrf
from app.web import current_user, redirect, render, require

router = APIRouter()
URL_RE = re.compile(r"(https?://|www\.)", re.I)


@router.get("/")
def home(request: Request, db: Session = Depends(get_db)):
    n_prov = db.scalar(select(func.count(Provider.id)))
    return render(
        request,
        "home.html",
        industries=svc.INDUSTRIES,
        slugs=svc.SLUG_BY_KIND,
        n_prov=n_prov,
        synthetic=_has_synthetic(db),
    )


def _has_synthetic(db: Session) -> bool:
    return (
        db.scalar(select(func.count(Provider.id)).where(Provider.data_class == "synthetic test data")) or 0
    ) > 0


@router.get("/compare")
def compare_choose(request: Request):
    return render(request, "compare_choose.html", industries=svc.INDUSTRIES, slugs=svc.SLUG_BY_KIND, step=1)


def _kind(slug: str) -> str:
    kind = svc.SLUG.get(slug)
    if not kind:
        raise HTTPException(404, "Unknown category")
    return kind


@router.get("/compare/{slug}")
def compare_usage(slug: str, request: Request, db: Session = Depends(get_db)):
    kind = _kind(slug)
    provs = svc.latest_tariffs(db, kind)
    return render(
        request,
        "compare_usage.html",
        slug=slug,
        kind=kind,
        title=svc.INDUSTRIES[kind][0],
        spec=usage_spec(kind),
        values={},
        errors={},
        providers=provs,
        groups=svc.groups_for(db, kind),
        step=2,
        info_only=kind in INFO_ONLY,
    )


@router.get("/compare/{slug}/results")
def compare_results(slug: str, request: Request, db: Session = Depends(get_db)):
    kind = _kind(slug)
    q = dict(request.query_params)
    usage, errors = parse_usage(kind, q)
    if errors and q.get("partial") == "1":
        from fastapi.responses import HTMLResponse

        return HTMLResponse(
            '<div class="callout not" role="alert">Check your numbers: '
            + " ".join(__import__("html").escape(e) for e in errors.values())
            + "</div>",
            status_code=422,
        )
    if errors:
        return render(
            request,
            "compare_usage.html",
            code=422,
            slug=slug,
            kind=kind,
            title=svc.INDUSTRIES[kind][0],
            spec=usage_spec(kind),
            values=q,
            errors=errors,
            providers=svc.latest_tariffs(db, kind),
            groups=svc.groups_for(db, kind),
            step=2,
            info_only=kind in INFO_ONLY,
        )
    cmp = svc.run_comparison(db, kind, usage, q.get("group"), include_synthetic=True)
    current = q.get("current") or None
    rec = recommend(cmp, current, usage, exclude_stale=q.get("exclude_stale") == "1")
    slugs_in = [r["t"].provider_slug for r in cmp["rows"]]
    reports = [
        r
        for r in svc.verified_reports(db, statuses=("verified", "pending", "needs_evidence"))
        if r.provider.slug in slugs_in
    ]
    ctx: dict[str, Any] = dict(
        slug=slug,
        kind=kind,
        title=svc.INDUSTRIES[kind][0],
        cmp=cmp,
        rec=rec,
        spec=usage_spec(kind),
        usage=usage,
        q=q,
        current=current,
        stale_days=svc.stale_days(db),
        info_only=kind in INFO_ONLY,
        reports=reports,
        step=3,
        groups=svc.groups_for(db, kind),
        exclude_stale=q.get("exclude_stale") == "1",
        vals={f["name"]: display_value(kind, f["name"], usage[f["name"]]) for f in usage_spec(kind)},
    )
    tpl = "_results.html" if q.get("partial") == "1" else "compare_results.html"
    return render(request, tpl, **ctx)


@router.get("/providers")
def providers(request: Request, q: str = "", industry: str = "", db: Session = Depends(get_db)):
    stmt = select(Provider).where(Provider.active.is_(True))
    if industry in KINDS:
        stmt = stmt.where(Provider.industry == industry)
    rows = list(db.scalars(stmt.order_by(Provider.name)))
    if q:
        ql = q.lower()
        rows = [
            p
            for p in rows
            if ql in p.name.lower() or ql in p.coverage.lower() or any(ql in s.lower() for s in p.services)
        ]
    d, sd = svc.as_of(db), svc.stale_days(db)
    info = [(p, svc.provider_last_verified(p)) for p in rows]
    return render(
        request,
        "providers.html",
        items=info,
        q=q,
        industry=industry,
        industries=svc.INDUSTRIES,
        as_of=d,
        stale_days=sd,
    )


@router.get("/providers/{slug}")
def provider(slug: str, request: Request, metric: str = "", db: Session = Depends(get_db)):
    p = db.scalar(select(Provider).where(Provider.slug == slug))
    if not p:
        raise HTTPException(404, "Provider not found")
    obs = svc.price_history(db, provider_slug=slug)
    metrics = sorted({(o.metric, o.label) for o in obs})
    sel = metric if metric in {m for m, _ in metrics} else (metrics[0][0] if metrics else "")
    pts = [
        (o.observed_on, o.amount_minor / 100 if o.unit == "minor" else o.amount_minor)
        for o in obs
        if o.metric == sel
    ]
    unit = next((o.unit for o in obs if o.metric == sel), "minor")
    label = next((lb for m, lb in metrics if m == sel), "")
    chart = line_chart(f"{p.name}: {label}", [{"label": label, "points": pts}]) if pts else None
    d, sd = svc.as_of(db), svc.stale_days(db)
    lv = svc.provider_last_verified(p)
    tariffs = [svc.tariff_view(max(pr.tariffs, key=lambda t: t.version)) for pr in p.products if pr.tariffs]
    notes = list(
        db.scalars(select(Correction).where(Correction.provider_id == p.id, Correction.status == "accepted"))
    )
    reports = svc.verified_reports(db, p.id, ("verified", "pending", "needs_evidence"))
    return render(
        request,
        "provider.html",
        p=p,
        chart=chart,
        metrics=metrics,
        sel=sel,
        pts=pts,
        unit=unit,
        label=label,
        last_verified=lv,
        stale=(lv is None or (d - lv).days > sd),
        age=(d - lv).days if lv else None,
        tariffs=tariffs,
        notes=notes,
        reports=reports,
        slug_by_kind=svc.SLUG_BY_KIND,
        stale_days=sd,
        obs=obs[-24:][::-1],
        versions=[t for pr in p.products for t in pr.tariffs],
    )


# ---------------- indicators ----------------
IND_KEYS = {
    "hhi": (
        "Provider concentration (HHI)",
        "How a market is split between providers, from published shares.",
    ),
    "dispersion": ("Price dispersion", "How far apart providers' monthly costs are for the same usage."),
    "switching": (
        "Switching-cost index",
        "Editorial index of one-off cost, contract lock-in and effort to switch.",
    ),
    "availability": ("Availability", "Coverage or reach as published by the source."),
    "complaints": ("Complaints", "Published complaint counts and complaints per 100,000 customers."),
    "barriers": ("Documented entry barriers", "Barriers recorded from a cited source; not scored."),
}


@router.get("/indicators")
def indicators(request: Request):
    return render(request, "indicators.html", keys=IND_KEYS)


@router.get("/indicators/{key}")
def indicator(key: str, request: Request, industry: str = "data_bundle", db: Session = Depends(get_db)):
    if key not in IND_KEYS:
        raise HTTPException(404, "Unknown indicator")
    if industry not in KINDS:
        industry = "data_bundle"
    ctx: dict = dict(
        key=key,
        title=IND_KEYS[key][0],
        blurb=IND_KEYS[key][1],
        industry=industry,
        industries={k: v[0] for k, v in KINDS.items() if k not in INFO_ONLY}
        | {"data_bundle": "Mobile data bundles"},
        weights=SWITCH_WEIGHTS,
        method_version=METHOD_VERSION,
    )
    if key == "hhi":
        r = svc.indicator_hhi(db, industry)
        ctx.update(
            r=r,
            chart=share_bars([(x.provider.name if x.provider else "?", x.value or 0) for x in r["rows"]])
            if r["rows"]
            else None,
        )
    elif key == "dispersion":
        ctx.update(r=svc.indicator_dispersion(db, industry))
    elif key == "switching":
        ctx.update(r=svc.indicator_switching(db, industry))
    elif key == "complaints":
        ctx.update(r=svc.indicator_complaints(db, industry))
    else:
        ctx.update(
            items=svc.simple_inputs(
                db, "availability" if key == "availability" else "entry_barrier", industry
            )
        )
    return render(request, "indicator.html", **ctx)


@router.get("/methodology")
def methodology(request: Request, db: Session = Depends(get_db)):
    return render(
        request,
        "methodology.html",
        method_version=METHOD_VERSION,
        stale_days=svc.stale_days(db),
        weights=SWITCH_WEIGHTS,
    )


@router.get("/data-sources")
def data_sources(request: Request, db: Session = Depends(get_db)):
    from app.models import Source

    n_syn = db.scalar(select(func.count(Source.id)).where(Source.data_class == "synthetic test data"))
    n_all = db.scalar(select(func.count(Source.id)))
    return render(request, "data_sources.html", n_syn=n_syn, n_all=n_all)


# ---------------- community ----------------
@router.get("/community")
def community(request: Request, status: str = "", db: Session = Depends(get_db)):
    sts = (
        (status,)
        if status in ("pending", "needs_evidence", "verified", "rejected", "duplicate")
        else ("pending", "needs_evidence", "verified", "rejected", "duplicate")
    )
    rows = svc.verified_reports(db, None, sts)
    return render(request, "community.html", rows=rows, status=status)


def _report_form(
    request: Request,
    db: Session,
    status: int = 200,
    values: dict | None = None,
    errors: dict | None = None,
    user: User | None = None,
):
    provs = list(db.scalars(select(Provider).where(Provider.active.is_(True)).order_by(Provider.name)))
    return render(
        request,
        "report.html",
        code=status,
        providers=provs,
        values=values or {},
        errors=errors or {},
        today=svc.as_of(db).isoformat(),
    )


@router.get("/report")
def report_form(
    request: Request, p: str = "", db: Session = Depends(get_db), user: User = Depends(require())
):
    return _report_form(request, db, values={"provider": p})


@router.post("/report", dependencies=[Depends(verify_csrf)])
async def report_submit(
    request: Request,
    provider: str = Form(""),
    description: str = Form(""),
    price: str = Form(""),
    observed_on: str = Form(""),
    place: str = Form(""),
    consent: str = Form(""),
    website: str = Form(""),
    evidence: UploadFile | None = File(None),
    db: Session = Depends(get_db),
    user: User = Depends(require()),
):
    import hashlib
    import secrets
    from pathlib import Path

    vals = {
        "provider": provider,
        "description": description,
        "price": price,
        "observed_on": observed_on,
        "place": place,
    }
    errors: dict[str, str] = {}
    enforce(f"report:{user.id}", settings.rate_report_per_day, 86400)
    if website.strip():  # honeypot: bots fill hidden fields; pretend success, store nothing
        return redirect("/community", "submitted")
    prov = db.scalar(select(Provider).where(Provider.slug == provider))
    if not prov:
        errors["provider"] = "Choose a provider from the list."
    description = description.strip()
    if len(description) < 10 or len(description) > 1000:
        errors["description"] = "Describe what you saw in 10 to 1,000 characters."
    elif URL_RE.search(description):
        errors["description"] = (
            "Links are not allowed in descriptions. Attach a screenshot as evidence instead."
        )
    try:
        amt = Decimal(price.strip())
        minor = int(amt * 100)
        if amt <= 0 or amt > Decimal("100000000") or amt != amt.quantize(Decimal("0.01")):
            raise InvalidOperation
    except (InvalidOperation, ValueError):
        errors["price"] = "Enter the price as a positive amount with at most 2 decimals."
        minor = 0
    today = svc.as_of(db)
    try:
        od = date.fromisoformat(observed_on)
        if od > today:
            errors["observed_on"] = "The date cannot be in the future."
        elif od < today - timedelta(days=365):
            errors["observed_on"] = "Reports must be about prices seen in the last 12 months."
    except ValueError:
        errors["observed_on"] = "Enter a valid date."
        od = today
    if len(place) > 120:
        errors["place"] = "Place is too long."
    if consent != "yes":
        errors["consent"] = "Please confirm the consent statement."
    pending = db.scalar(
        select(func.count(CommunityReport.id)).where(
            CommunityReport.reporter_id == user.id, CommunityReport.status.in_(("pending", "needs_evidence"))
        )
    )
    if (pending or 0) >= 5 and user.role in ("consumer",):
        errors["_"] = "You have 5 reports waiting for review. Please wait for an editor to review them."
    ev_bytes, ev_ext, ev_hash = None, "", None
    if evidence is not None and evidence.filename:
        raw = await evidence.read(settings.max_upload_bytes + 1)
        try:
            ev_bytes, ev_ext = sanitize_image(raw)
            ev_hash = hashlib.sha256(ev_bytes).hexdigest()
        except UploadError as e:
            errors["evidence"] = str(e)
    if errors:
        return _report_form(request, db, 422, vals, errors)
    assert prov is not None
    norm = re.sub(r"\s+", " ", description.lower())
    chash = hashlib.sha256(f"{prov.id}|{minor}|{od}|{norm}".encode()).hexdigest()
    mine = db.scalar(
        select(CommunityReport).where(
            CommunityReport.content_hash == chash, CommunityReport.reporter_id == user.id
        )
    )
    if mine:
        return _report_form(request, db, 409, vals, {"_": f"You already submitted this report ({mine.ref})."})
    dup = db.scalar(
        select(CommunityReport)
        .where(
            or_(CommunityReport.content_hash == chash, CommunityReport.evidence_sha256 == ev_hash)
            if ev_hash
            else CommunityReport.content_hash == chash
        )
        .order_by(CommunityReport.id)
    )
    path = None
    if ev_bytes:
        d = Path(settings.evidence_dir)
        d.mkdir(parents=True, exist_ok=True)
        path = f"{secrets.token_hex(16)}.{ev_ext}"
        (d / path).write_bytes(ev_bytes)
    rep = CommunityReport(
        provider_id=prov.id,
        reporter_id=user.id,
        description=description,
        price_minor=minor,
        currency="GBP" if prov.industry == "remittance" else "KES",
        observed_on=od,
        place=place.strip(),
        evidence_path=path,
        evidence_sha256=ev_hash,
        content_hash=chash,
        possible_duplicate_of=dup.id if dup else None,
    )
    db.add(rep)
    db.commit()
    audit(
        db,
        user,
        "report.submitted",
        f"report:{rep.id}",
        provider=prov.slug,
        has_evidence=bool(path),
        possible_duplicate_of=rep.possible_duplicate_of,
    )
    return render(request, "report_done.html", rep=rep)


@router.get("/correction")
def correction_form(request: Request, p: str = "", db: Session = Depends(get_db)):
    provs = list(db.scalars(select(Provider).order_by(Provider.name)))
    return render(request, "correction.html", providers=provs, values={"provider": p}, errors={})


@router.post("/correction", dependencies=[Depends(verify_csrf)])
def correction_submit(
    request: Request,
    provider: str = Form(""),
    message: str = Form(""),
    source_url: str = Form(""),
    contact_email: str = Form(""),
    website: str = Form(""),
    db: Session = Depends(get_db),
):
    from app.security import client_ip

    enforce(f"corr:{client_ip(request)}", 5, 3600)
    if website.strip():
        return redirect("/", "corr")
    errors = {}
    prov = db.scalar(select(Provider).where(Provider.slug == provider))
    if not prov:
        errors["provider"] = "Choose a provider."
    if not 10 <= len(message.strip()) <= 1500:
        errors["message"] = "Explain what is wrong in 10 to 1,500 characters."
    if not re.match(r"^https?://\S{4,480}$", source_url.strip()):
        errors["source_url"] = "A source link starting with http:// or https:// is required."
    if contact_email and not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", contact_email.strip()):
        errors["contact_email"] = "Enter a valid email or leave blank."
    if errors:
        provs = list(db.scalars(select(Provider).order_by(Provider.name)))
        return render(
            request,
            "correction.html",
            code=422,
            providers=provs,
            values=dict(
                provider=provider, message=message, source_url=source_url, contact_email=contact_email
            ),
            errors=errors,
        )
    assert prov is not None
    c = Correction(
        provider_id=prov.id,
        message=message.strip(),
        source_url=source_url.strip(),
        contact_email=contact_email.strip(),
    )
    db.add(c)
    db.commit()
    audit(db, None, "correction.received", f"correction:{c.id}", provider=prov.slug)
    return redirect(f"/providers/{prov.slug}", "corr")


__all__ = ["router", "hash_password", "current_user"]


@router.get("/docs", include_in_schema=False)
def api_docs(request: Request):
    """Plain server-rendered API reference built from the OpenAPI schema (no third-party scripts; the CSP blocks them)."""
    spec = request.app.openapi()
    ops = []
    for path, methods in spec.get("paths", {}).items():
        if not path.startswith("/api/"):
            continue
        for method, op in methods.items():
            ops.append(
                {
                    "method": method.upper(),
                    "path": path,
                    "summary": op.get("summary", ""),
                    "params": [
                        {
                            "name": p["name"],
                            "where": p["in"],
                            "required": bool(p.get("required")),
                            "type": (p.get("schema") or {}).get("type", ""),
                            "desc": p.get("description", ""),
                        }
                        for p in op.get("parameters", [])
                    ],
                }
            )
    return render(
        request,
        "api_docs.html",
        ops=ops,
        api_title=spec["info"]["title"],
        api_version=spec["info"]["version"],
        api_desc=spec["info"].get("description", ""),
    )
