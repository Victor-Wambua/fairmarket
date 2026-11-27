"""Editor workspace: verification queue, source registry, curated entry, imports, corrections."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import services as svc
from app.calc.engine import KINDS, PARAM_MODELS
from app.config import settings
from app.db import get_db
from app.importers import ADAPTERS, DATA_CLASSES_IMPORT, run_import
from app.models import (
    CommunityReport,
    Correction,
    ImportBatch,
    Product,
    Provider,
    Source,
    SourceCheck,
    User,
    now,
)
from app.security import audit, verify_csrf
from app.services import EntryError
from app.web import redirect, render, require

router = APIRouter(prefix="/staff")
EXAMPLES = {
    "data_bundle": {"bundles": [{"gb": 5, "price_minor": 45000}], "tax_included": True},
    "momo": {
        "send": [{"upto_minor": 100000, "fee_minor": 1100}],
        "withdraw": [{"upto_minor": 100000, "fee_minor": 2900}],
        "ussd_session_minor": 100,
        "tax_included": False,
    },
    "bank_account": {
        "monthly_minor": 30000,
        "atm_own_minor": 0,
        "atm_other_minor": 5000,
        "transfer_minor": 3500,
        "sms_minor": 3000,
    },
    "remittance": {"fee_minor": 299, "margin_bp": 120},
    "electricity": {
        "fixed_minor": 12000,
        "tiers": [{"upto_kwh": 30, "rate_minor": 1200}, {"upto_kwh": None, "rate_minor": 1800}],
    },
    "insurance": {"bands": [{"upto_minor": 50000000, "premium_minor": 750000}], "levy_bp": 400},
}


@router.get("")
def home(
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require("editor", "researcher", "developer")),
):
    from sqlalchemy import func

    pend = db.scalar(
        select(func.count(CommunityReport.id)).where(
            CommunityReport.status.in_(("pending", "needs_evidence"))
        )
    )
    d, sd = svc.as_of(db), svc.stale_days(db)
    stale = sum(
        1
        for s in db.scalars(select(Source).where(Source.provider_id.is_not(None)))
        if (d - svc.last_checked(s)).days > sd
    )
    corr = db.scalar(select(func.count(Correction.id)).where(Correction.status == "open"))
    return render(request, "staff_home.html", user=user, pend=pend, stale=stale, corr=corr)


# ---------- verification queue ----------
@router.get("/queue")
def queue(
    request: Request,
    status: str = "open",
    q: str = "",
    db: Session = Depends(get_db),
    user: User = Depends(require("editor")),
):
    stmt = select(CommunityReport).order_by(CommunityReport.id)
    if status == "open":
        stmt = stmt.where(CommunityReport.status.in_(("pending", "needs_evidence")))
    elif status in ("verified", "rejected", "duplicate"):
        stmt = stmt.where(CommunityReport.status == status)
    rows = list(db.scalars(stmt))
    if q:
        rows = [
            r
            for r in rows
            if q.lower() in r.description.lower()
            or q.lower() in r.provider.name.lower()
            or q.upper() == r.ref
        ]
    return render(request, "queue.html", user=user, rows=rows, status=status, q=q)


@router.get("/queue/{rid}")
def review(
    rid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(require("editor"))
):
    r = db.get(CommunityReport, rid)
    if not r:
        raise HTTPException(404, "Report not found")
    dup = db.get(CommunityReport, r.possible_duplicate_of) if r.possible_duplicate_of else None
    tariffs = [
        svc.tariff_view(max(p.tariffs, key=lambda t: t.version)) for p in r.provider.products if p.tariffs
    ]
    return render(request, "review.html", user=user, r=r, dup=dup, tariffs=tariffs, errors={})


@router.post("/queue/{rid}", dependencies=[Depends(verify_csrf)])
def decide(
    rid: int,
    request: Request,
    decision: str = Form(""),
    reason: str = Form(""),
    db: Session = Depends(get_db),
    user: User = Depends(require("editor")),
):
    r = db.get(CommunityReport, rid)
    if not r:
        raise HTTPException(404, "Report not found")
    errors: dict[str, str] = {}
    if r.reporter_id == user.id:
        errors["_"] = "You cannot review your own report."
    if r.status in ("verified", "rejected", "duplicate"):
        errors["_"] = "This report already has a final decision."
    if decision not in ("verified", "needs_evidence", "rejected", "duplicate"):
        errors["decision"] = "Choose a decision."
    if len(reason.strip()) < 10:
        errors["reason"] = (
            "Explain how you checked or why (at least 10 characters). This is published with the decision."
        )
    if errors:
        dup = db.get(CommunityReport, r.possible_duplicate_of) if r.possible_duplicate_of else None
        return render(request, "review.html", user=user, code=422, r=r, dup=dup, tariffs=[], errors=errors)
    r.status, r.reason, r.reviewed_by, r.reviewed_at = decision, reason.strip()[:400], user.id, now()
    if decision == "verified" and r.reporter.role == "consumer":
        r.reporter.role = "contributor"
    db.commit()
    audit(db, user, f"report.{decision}", f"report:{r.id}", provider=r.provider.slug, reason=r.reason)
    return redirect("/staff/queue", "decided")


@router.get("/evidence/{rid}")
def evidence(rid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(require())):
    r = db.get(CommunityReport, rid)
    if not r or not r.evidence_path or (user.role not in ("editor", "admin") and r.reporter_id != user.id):
        raise HTTPException(404, "Not found")
    p = (Path(settings.evidence_dir) / r.evidence_path).resolve()
    if Path(settings.evidence_dir).resolve() not in p.parents or not p.is_file():
        raise HTTPException(404, "Not found")
    audit(db, user, "evidence.viewed", f"report:{r.id}")
    return FileResponse(
        p,
        media_type="image/png" if p.suffix == ".png" else "image/jpeg",
        headers={"Cache-Control": "private, no-store", "Content-Disposition": "inline"},
    )


# ---------- source registry ----------
@router.get("/sources")
def sources(request: Request, db: Session = Depends(get_db), user: User = Depends(require("editor"))):
    d, sd = svc.as_of(db), svc.stale_days(db)
    rows = []
    for s in db.scalars(select(Source).order_by(Source.id)):
        lc = svc.last_checked(s)
        rows.append((s, lc, (d - lc).days, (d - lc).days > sd))
    rows.sort(key=lambda r: -r[2])
    return render(request, "sources.html", user=user, rows=rows, stale_days=sd, adapters=ADAPTERS.values())


@router.get("/sources/{sid}/verify")
def verify_form(
    sid: int, request: Request, db: Session = Depends(get_db), user: User = Depends(require("editor"))
):
    s = db.get(Source, sid)
    if not s:
        raise HTTPException(404, "Source not found")
    return render(request, "source_verify.html", user=user, s=s, errors={}, today=svc.as_of(db).isoformat())


@router.post("/sources/{sid}/verify", dependencies=[Depends(verify_csrf)])
def verify_do(
    sid: int,
    request: Request,
    outcome: str = Form(""),
    note: str = Form(""),
    checked_url: str = Form(""),
    db: Session = Depends(get_db),
    user: User = Depends(require("editor")),
):
    s = db.get(Source, sid)
    if not s:
        raise HTTPException(404, "Source not found")
    errors = {}
    if outcome not in ("unchanged", "changed"):
        errors["outcome"] = "Choose an outcome."
    if checked_url.strip() != s.url:
        errors["checked_url"] = (
            "Re-type the source URL you checked exactly as shown, to confirm you opened it."
        )
    if len(note.strip()) < 5:
        errors["note"] = "Add a short note."
    if errors:
        return render(
            request,
            "source_verify.html",
            user=user,
            code=422,
            s=s,
            errors=errors,
            today=svc.as_of(db).isoformat(),
        )
    db.add(
        SourceCheck(
            source_id=s.id,
            checked_on=svc.as_of(db),
            outcome=outcome,
            note=note.strip()[:300],
            checked_by=user.id,
        )
    )
    db.commit()
    audit(db, user, "source.reverified", f"source:{s.id}", outcome=outcome)
    return redirect("/staff/sources", "verified")


# ---------- curated entry ----------
@router.get("/providers")
def providers(request: Request, db: Session = Depends(get_db), user: User = Depends(require("editor"))):
    rows = list(db.scalars(select(Provider).order_by(Provider.name)))
    return render(
        request,
        "staff_providers.html",
        user=user,
        rows=rows,
        lv={p.id: svc.provider_last_verified(p) for p in rows},
    )


@router.get("/providers/new")
def provider_new(request: Request, user: User = Depends(require("editor"))):
    return render(
        request, "provider_new.html", user=user, kinds=KINDS, values={}, errors={}, licence_hint=True
    )


@router.post("/providers/new", dependencies=[Depends(verify_csrf)])
def provider_create(
    request: Request,
    name: str = Form(""),
    slug: str = Form(""),
    industry: str = Form(""),
    coverage: str = Form(""),
    website: str = Form(""),
    services: str = Form(""),
    product_name: str = Form(""),
    currency: str = Form("KES"),
    group: str = Form("default"),
    source_label: str = Form(""),
    source_url: str = Form(""),
    retrieved_on: str = Form(""),
    licence_note: str = Form(""),
    db: Session = Depends(get_db),
    user: User = Depends(require("editor")),
):
    import re

    vals = locals().copy()
    errors: dict[str, str] = {}
    if not 2 <= len(name.strip()) <= 120:
        errors["name"] = "Name is required (2 to 120 characters)."
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,58}", slug):
        errors["slug"] = "Use lowercase letters, digits and hyphens (2 to 59 characters)."
    elif db.scalar(select(Provider).where(Provider.slug == slug)):
        errors["slug"] = "That slug is already used."
    if industry not in KINDS:
        errors["industry"] = "Choose a category."
    if currency not in ("KES", "GBP", "USD"):
        errors["currency"] = "Choose KES, GBP or USD."
    try:
        ro = date.fromisoformat(retrieved_on)
        svc.validate_source_fields(source_url.strip(), ro, svc.as_of(db))
    except ValueError:
        errors["retrieved_on"] = "Enter the date you read the source."
        ro = svc.as_of(db)
    except EntryError as e:
        errors["source_url"] = str(e)
    if not source_label.strip():
        errors["source_label"] = "Describe the source (for example: provider tariff page)."
    if errors:
        return render(
            request,
            "provider_new.html",
            user=user,
            code=422,
            kinds=KINDS,
            values={
                k: vals[k]
                for k in (
                    "name",
                    "slug",
                    "industry",
                    "coverage",
                    "website",
                    "services",
                    "product_name",
                    "currency",
                    "group",
                    "source_label",
                    "source_url",
                    "retrieved_on",
                    "licence_note",
                )
            },
            errors=errors,
            licence_hint=True,
        )
    prov = Provider(
        slug=slug,
        name=name.strip(),
        industry=industry,
        coverage=coverage.strip()[:300],
        website=website.strip()[:300],
        services=[x.strip() for x in services.split(",") if x.strip()][:12],
        data_class="verified live",
    )
    db.add(prov)
    db.flush()
    db.add(
        Product(
            provider_id=prov.id,
            kind=industry,
            name=(product_name.strip() or f"{prov.name} {KINDS[industry]}")[:160],
            currency=currency,
            equivalence_group=group.strip() or "default",
        )
    )
    db.add(
        Source(
            provider_id=prov.id,
            label=source_label.strip()[:200],
            url=source_url.strip(),
            retrieved_on=ro,
            method="manual",
            licence_note=licence_note.strip()[:300],
            data_class="verified live",
            created_by=user.id,
        )
    )
    db.commit()
    audit(db, user, "provider.created", f"provider:{prov.id}", slug=slug)
    return redirect("/staff/tariffs/new?provider=" + slug, "created")


@router.get("/tariffs/new")
def tariff_new(
    request: Request,
    provider: str = "",
    db: Session = Depends(get_db),
    user: User = Depends(require("editor")),
):
    prods = list(db.scalars(select(Product).join(Provider).order_by(Provider.name)))
    srcs = list(db.scalars(select(Source).order_by(Source.id.desc())))
    return render(
        request,
        "tariff_new.html",
        user=user,
        prods=prods,
        srcs=srcs,
        examples={k: json.dumps(v, indent=1) for k, v in EXAMPLES.items()},
        values={"provider": provider},
        errors={},
        today=svc.as_of(db).isoformat(),
    )


@router.post("/tariffs/new", dependencies=[Depends(verify_csrf)])
def tariff_create(
    request: Request,
    product_id: int = Form(0),
    source_id: int = Form(0),
    effective_from: str = Form(""),
    params: str = Form(""),
    data_class: str = Form("verified live"),
    contract_months: int = Form(0),
    early_termination: int = Form(0),
    one_off: int = Form(0),
    porting_free: str = Form(""),
    in_person: str = Form(""),
    switching_note: str = Form(""),
    eligibility: str = Form(""),
    limitations: str = Form(""),
    db: Session = Depends(get_db),
    user: User = Depends(require("editor")),
):
    errors: dict[str, str] = {}
    prod, src = db.get(Product, product_id), db.get(Source, source_id)
    if not prod:
        errors["product_id"] = "Choose a product."
    if not src:
        errors["source_id"] = "Every tariff needs a source (URL and retrieval date)."
    try:
        ef = date.fromisoformat(effective_from)
        if ef > svc.as_of(db):
            errors["effective_from"] = "Effective date cannot be in the future."
    except ValueError:
        errors["effective_from"] = "Enter a valid date."
        ef = svc.as_of(db)
    try:
        pobj = json.loads(params)
        if not isinstance(pobj, dict):
            raise ValueError
    except ValueError:
        errors["params"] = "Parameters must be a JSON object."
        pobj = {}
    if not errors and prod and src:
        try:
            svc.create_tariff(
                db,
                prod,
                pobj,
                effective_from=ef,
                source=src,
                user=user,
                data_class=data_class,
                contract_months=contract_months,
                early_termination_minor=early_termination,
                one_off_switching_minor=one_off,
                porting_free=bool(porting_free),
                in_person_required=bool(in_person),
                switching_note=switching_note[:400],
                eligibility=eligibility[:300],
                limitations=limitations[:400],
            )
        except EntryError as e:
            errors["params"] = str(e)
    if errors:
        prods = list(db.scalars(select(Product).join(Provider).order_by(Provider.name)))
        srcs = list(db.scalars(select(Source).order_by(Source.id.desc())))
        return render(
            request,
            "tariff_new.html",
            user=user,
            code=422,
            prods=prods,
            srcs=srcs,
            examples={k: json.dumps(v, indent=1) for k, v in EXAMPLES.items()},
            values=dict(
                product_id=product_id, source_id=source_id, effective_from=effective_from, params=params
            ),
            errors=errors,
            today=svc.as_of(db).isoformat(),
        )
    audit(db, user, "tariff.created", f"product:{prod.id if prod else 0}", source=src.url if src else "")
    return redirect("/staff/providers", "saved")


# ---------- imports ----------
@router.get("/import")
def import_form(request: Request, db: Session = Depends(get_db), user: User = Depends(require("editor"))):
    batches = list(db.scalars(select(ImportBatch).order_by(ImportBatch.id.desc()).limit(10)))
    return render(
        request,
        "import.html",
        user=user,
        adapters=ADAPTERS.values(),
        classes=DATA_CLASSES_IMPORT,
        batches=batches,
        result=None,
        values={},
        errors={},
        today=svc.as_of(db).isoformat(),
    )


@router.post("/import", dependencies=[Depends(verify_csrf)])
async def import_do(
    request: Request,
    adapter: str = Form(""),
    source_url: str = Form(""),
    retrieved_on: str = Form(""),
    licence_note: str = Form(""),
    data_class: str = Form("officially published"),
    commit: str = Form(""),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(require("editor")),
):
    raw = await file.read(2 * 1024 * 1024 + 1)
    errors: dict[str, str] = {}
    result = None
    batch = None
    try:
        result, batch = run_import(
            db,
            adapter,
            raw,
            file.filename or "upload.csv",
            source_url=source_url.strip(),
            retrieved_on=date.fromisoformat(retrieved_on),
            licence_note=licence_note,
            data_class=data_class,
            user=user,
            commit=commit == "1",
            today=svc.as_of(db),
        )
    except ValueError as e:  # EntryError and date errors
        errors["_"] = str(e) if str(e) else "Invalid input"
    if batch:
        audit(db, user, "import.committed", f"batch:{batch.id}", adapter=adapter, rows=batch.rows_ok)
        return redirect("/staff/import", "imported")
    batches = list(db.scalars(select(ImportBatch).order_by(ImportBatch.id.desc()).limit(10)))
    return render(
        request,
        "import.html",
        user=user,
        code=422 if errors else 200,
        adapters=ADAPTERS.values(),
        classes=DATA_CLASSES_IMPORT,
        batches=batches,
        result=result,
        values=dict(
            adapter=adapter,
            source_url=source_url,
            retrieved_on=retrieved_on,
            licence_note=licence_note,
            data_class=data_class,
        ),
        errors=errors,
        today=svc.as_of(db).isoformat(),
    )


# ---------- corrections ----------
@router.get("/corrections")
def corrections(request: Request, db: Session = Depends(get_db), user: User = Depends(require("editor"))):
    rows = list(db.scalars(select(Correction).order_by(Correction.status, Correction.id.desc())))
    return render(request, "corrections.html", user=user, rows=rows, errors={})


@router.post("/corrections/{cid}", dependencies=[Depends(verify_csrf)])
def correction_decide(
    cid: int,
    request: Request,
    decision: str = Form(""),
    note: str = Form(""),
    db: Session = Depends(get_db),
    user: User = Depends(require("editor")),
):
    c = db.get(Correction, cid)
    if not c or c.status != "open":
        raise HTTPException(404, "Open correction not found")
    if decision not in ("accepted", "declined") or len(note.strip()) < 10:
        rows = list(db.scalars(select(Correction).order_by(Correction.status, Correction.id.desc())))
        return render(
            request,
            "corrections.html",
            user=user,
            code=422,
            rows=rows,
            errors={cid: "Choose a decision and write a note (10+ characters)."},
        )
    c.status, c.published_note, c.handled_by = decision, note.strip()[:500], user.id
    db.commit()
    audit(db, user, f"correction.{decision}", f"correction:{c.id}")
    return redirect("/staff/corrections", "decided")


__all__ = ["router", "PARAM_MODELS"]
