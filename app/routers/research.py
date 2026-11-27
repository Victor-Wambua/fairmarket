"""Research dashboard: filters, downloads with provenance, reproducible printable reports."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import services as svc
from app.calc.engine import INFO_ONLY, KINDS, METHOD_VERSION, display_value, parse_usage, usage_spec
from app.charts import line_chart
from app.db import get_db
from app.models import Provider, ResearchReport, User
from app.security import audit, verify_csrf
from app.web import redirect, render, require

router = APIRouter(prefix="/research")
dep = require("researcher")


def _filters(q: dict) -> tuple[str, dict[str, int], str | None, date | None, date | None]:
    k = q.get("industry")
    kind = k if (k and k in KINDS) else "data_bundle"
    usage, _ = parse_usage(kind, q)
    prov = q.get("provider") or None

    def d(k: str) -> date | None:
        try:
            return date.fromisoformat(q[k]) if q.get(k) else None
        except ValueError:
            return None

    return kind, usage, prov, d("from"), d("to")


@router.get("")
def dashboard(request: Request, db: Session = Depends(get_db), user: User = Depends(dep)):
    q = dict(request.query_params)
    kind, usage, prov, start, end = _filters(q)
    cmp = svc.run_comparison(db, kind, usage, q.get("group"))
    obs = svc.price_history(
        db, industry=kind, provider_slug=prov, start=start, end=end, metric=q.get("metric") or None
    )
    metrics = sorted({(o.metric, o.label) for o in svc.price_history(db, industry=kind)})
    sel = q.get("metric") or (metrics[0][0] if metrics else "")
    series: dict[str, list] = {}
    for o in obs:
        if o.metric == sel:
            series.setdefault(o.product.provider.name, []).append(
                (o.observed_on, o.amount_minor / 100 if o.unit == "minor" else o.amount_minor)
            )
    chart = (
        line_chart(f"History: {sel}", [{"label": k, "points": v} for k, v in series.items()])
        if series
        else None
    )
    reports = list(
        db.scalars(
            select(ResearchReport)
            .where(ResearchReport.user_id == user.id)
            .order_by(ResearchReport.id.desc())
            .limit(20)
        )
    )
    provs = list(db.scalars(select(Provider).where(Provider.industry == kind).order_by(Provider.name)))
    return render(
        request,
        "research.html",
        user=user,
        kind=kind,
        kinds={k: v for k, v in KINDS.items() if k not in INFO_ONLY or True},
        cmp=cmp,
        q=q,
        usage=usage,
        spec=usage_spec(kind),
        chart=chart,
        metrics=metrics,
        sel=sel,
        obs=obs[-50:],
        reports=reports,
        provs=provs,
        prov=prov,
        series=series,
        method_version=METHOD_VERSION,
    )


def _qs(request: Request) -> dict:
    return dict(request.query_params)


@router.get("/export/comparison.{fmt}")
def export_comparison(fmt: str, request: Request, db: Session = Depends(get_db), user: User = Depends(dep)):
    if fmt not in ("csv", "json"):
        raise HTTPException(404, "Unknown format")
    kind, usage, _, _, _ = _filters(_qs(request))
    cmp = svc.run_comparison(db, kind, usage, _qs(request).get("group"))
    recs = svc.comparison_records(cmp)
    audit(
        db, user, "export.comparison", kind, fmt=fmt, rows=len(recs), inputs_hash=cmp["stamp"]["inputs_hash"]
    )
    if fmt == "csv":
        body = svc.to_csv(recs, svc.CSV_COLS)
        return Response(
            body,
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="fairmarket-{kind}-comparison.csv"'},
        )
    body = svc.json_dump(
        {
            "meta": {
                **cmp["stamp"],
                "usage": usage,
                "note": "Totals are monthly under the stated usage; synthetic rows are labelled in data_class.",
            },
            "rows": recs,
        }
    )
    return Response(
        body,
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="fairmarket-{kind}-comparison.json"'},
    )


@router.get("/export/history.{fmt}")
def export_history(fmt: str, request: Request, db: Session = Depends(get_db), user: User = Depends(dep)):
    if fmt not in ("csv", "json"):
        raise HTTPException(404, "Unknown format")
    q = _qs(request)
    kind, _, prov, start, end = _filters(q)
    recs = svc.history_records(
        svc.price_history(
            db, industry=kind, provider_slug=prov, start=start, end=end, metric=q.get("metric") or None
        )
    )
    audit(db, user, "export.history", kind, fmt=fmt, rows=len(recs))
    if fmt == "csv":
        return Response(
            svc.to_csv(recs, svc.HIST_COLS),
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="fairmarket-{kind}-history.csv"'},
        )
    return Response(
        svc.json_dump({"meta": {"method_version": METHOD_VERSION, "rows": len(recs)}, "rows": recs}),
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="fairmarket-{kind}-history.json"'},
    )


def _snapshot(db: Session, kind: str, usage: dict, group: str | None) -> tuple[dict, dict]:
    cmp = svc.run_comparison(db, kind, usage, group)
    recs = svc.comparison_records(cmp)
    ind: dict = {}
    if kind in ("data_bundle", "momo"):
        h = svc.indicator_hhi(db, kind)
        if h["result"]:
            ind["hhi"] = {
                "hhi": str(h["result"]["hhi"]),
                "complete": h["result"]["complete"],
                "period": h.get("period"),
                "confidence": h["conf"]["level"],
                "sources": [
                    {
                        "provider": r.provider.name,
                        "share_bp": r.value,
                        "url": r.source.url,
                        "retrieved_on": r.source.retrieved_on.isoformat(),
                    }
                    for r in h["rows"]
                ],
            }
    if len(recs) >= 2:
        dsp = svc.indicator_dispersion(db, kind, {k: v for k, v in usage.items()})
        if dsp["result"]:
            ind["dispersion"] = {
                "cov_pct": str(dsp["result"]["cov_pct"]),
                "n": dsp["result"]["n"],
                "confidence": dsp["conf"]["level"],
            }
    sources = sorted(
        {
            (
                r["t"].provider_name,
                r["t"].source_label,
                r["t"].source_url,
                r["t"].last_checked.isoformat() if r["t"].last_checked else "",
                r["t"].data_class,
                r["t"].licence_note,
            )
            for r in cmp["rows"]
        }
    )
    snap = {
        "kind": kind,
        "usage": usage,
        "group": cmp.get("group"),
        "rows": recs,
        "indicators": ind,
        "sources": [
            dict(zip(("provider", "label", "url", "last_checked", "data_class", "licence"), s, strict=True))
            for s in sources
        ],
    }
    return snap, cmp["stamp"]


@router.post("/reports", dependencies=[Depends(verify_csrf)])
async def create_report(request: Request, db: Session = Depends(get_db), user: User = Depends(dep)):
    form = await request.form()
    q = {k: str(v) for k, v in form.items() if k not in ("csrf_token", "title")}
    title = str(form.get("title", "")).strip()[:160] or "Comparison report"
    kind, usage, _, _, _ = _filters(q)
    snap, stamp = _snapshot(db, kind, usage, q.get("group"))
    rep = ResearchReport(
        user_id=user.id,
        title=title,
        params={"industry": kind, "usage": usage, "group": snap["group"]},
        snapshot=snap,
        inputs_hash=stamp["inputs_hash"],
        method_version=stamp["method_version"],
    )
    db.add(rep)
    db.commit()
    audit(db, user, "report.generated", f"research:{rep.id}", inputs_hash=rep.inputs_hash)
    return redirect(f"/research/reports/{rep.id}", "created")


@router.get("/reports/{rid}")
def view_report(rid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(dep)):
    rep = db.get(ResearchReport, rid)
    if not rep or (rep.user_id != user.id and user.role != "admin"):
        raise HTTPException(404, "Report not found")
    p = rep.params
    cmp_now = svc.run_comparison(db, p["industry"], p["usage"], p.get("group"))
    kind = p["industry"]
    assumptions = [
        (f["label"], display_value(kind, f["name"], p["usage"][f["name"]]))
        for f in usage_spec(kind)
        if f["name"] in p["usage"]
    ]
    return render(
        request,
        "research_report.html",
        user=user,
        rep=rep,
        category=svc.INDUSTRIES[kind][0] if kind in svc.INDUSTRIES else kind,
        assumptions=assumptions,
        stale_days=svc.stale_days(db),
        same=cmp_now["stamp"]["inputs_hash"] == rep.inputs_hash,
        now_hash=cmp_now["stamp"]["inputs_hash"],
    )
