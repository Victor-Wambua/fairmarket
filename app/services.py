"""Domain services shared by web routes, API and importers."""

from __future__ import annotations

import csv
import io
import json
from datetime import date, datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.calc import indicators as ind
from app.calc.engine import INFO_ONLY, TariffView, compare, validate_params
from app.calc.money import fmt
from app.config import settings
from app.models import (
    CommunityReport,
    IndicatorInput,
    PriceObservation,
    Product,
    Provider,
    Setting,
    Source,
    Tariff,
    User,
)

INDUSTRIES = {
    "data_bundle": ("Mobile data", "Telecommunications and internet bundles"),
    "momo": ("Mobile-money fees", "Transfer, withdrawal and menu fees"),
    "bank_account": ("Bank account charges", "Everyday account fees"),
    "remittance": ("Sending money to Kenya", "Remittance corridor prices"),
    "electricity": ("Electricity", "Regulated tariff (information only)"),
    "insurance": ("Insurance", "Public premium tables where available"),
}
SLUG = {
    "data": "data_bundle",
    "momo": "momo",
    "bank": "bank_account",
    "remit": "remittance",
    "power": "electricity",
    "insurance": "insurance",
}
SLUG_BY_KIND = {v: k for k, v in SLUG.items()}


def as_of(db: Session | None = None) -> date:
    return date.fromisoformat(settings.as_of) if settings.as_of else date.today()


def get_setting(db: Session, key: str, default: str) -> str:
    row = db.get(Setting, key)
    return row.value if row else default


def stale_days(db: Session) -> int:
    try:
        return max(1, int(get_setting(db, "stale_days", str(settings.stale_days))))
    except ValueError:
        return settings.stale_days


def last_checked(src: Source) -> date:
    return max([src.retrieved_on, *[c.checked_on for c in src.checks]])


def tariff_view(t: Tariff) -> TariffView:
    p = t.product
    s = t.source
    return TariffView(
        tariff_id=t.id,
        version=t.version,
        product_id=p.id,
        product_name=p.name,
        provider_slug=p.provider.slug,
        provider_name=p.provider.name,
        kind=p.kind,
        currency=p.currency,
        params=t.params,
        contract_months=t.contract_months,
        early_termination_minor=t.early_termination_minor,
        one_off_switching_minor=t.one_off_switching_minor,
        switching_note=t.switching_note,
        eligibility=t.eligibility,
        limitations=t.limitations,
        last_checked=last_checked(s),
        source_url=s.url,
        source_label=s.label,
        data_class=t.data_class,
        licence_note=s.licence_note,
    )


def latest_tariffs(
    db: Session, kind: str, group: str | None = None, include_synthetic: bool = True
) -> list[TariffView]:
    q = select(Product).where(Product.kind == kind).options(joinedload(Product.provider))
    out = []
    for p in db.scalars(q).unique():
        if not p.provider.active or not p.tariffs:
            continue
        if group and p.equivalence_group != group:
            continue
        t = max(p.tariffs, key=lambda x: x.version)
        if not include_synthetic and t.data_class == "synthetic test data":
            continue
        out.append(tariff_view(t))
    out.sort(key=lambda v: v.provider_name)
    return out


def groups_for(db: Session, kind: str) -> list[str]:
    return sorted(
        {g for (g,) in db.execute(select(Product.equivalence_group).where(Product.kind == kind).distinct())}
    )


def run_comparison(
    db: Session, kind: str, usage: dict[str, int], group: str | None = None, include_synthetic: bool = True
) -> dict[str, Any]:
    groups = groups_for(db, kind)
    g = group if group in groups else (groups[0] if groups else None)
    cmp = compare(latest_tariffs(db, kind, g, include_synthetic), usage, as_of(db), stale_days(db))
    cmp["group"] = g
    return cmp


def headline_metrics(kind: str, params: dict, currency: str) -> list[tuple[str, str, int, str]]:
    m: list[tuple[str, str, int, str]] = []
    if kind == "data_bundle":
        m = [
            (f"bundle_{b['gb']}gb", f"{b['gb']} GB bundle", b["price_minor"], "minor")
            for b in params["bundles"]
        ]
    elif kind == "momo":
        m += [
            (
                f"send_fee_upto_{b['upto_minor']}",
                f"Send fee, up to {fmt(b['upto_minor'], currency)}",
                b["fee_minor"],
                "minor",
            )
            for b in params["send"]
        ]
        m += [
            (
                f"withdraw_fee_upto_{b['upto_minor']}",
                f"Withdrawal fee, up to {fmt(b['upto_minor'], currency)}",
                b["fee_minor"],
                "minor",
            )
            for b in params["withdraw"]
        ]
        m.append(("ussd_session", "Menu (USSD) session fee", params["ussd_session_minor"], "minor"))
    elif kind == "bank_account":
        m = [
            ("monthly_fee", "Monthly account fee", params["monthly_minor"], "minor"),
            ("atm_own", "Own-bank ATM withdrawal", params["atm_own_minor"], "minor"),
            ("atm_other", "Other-bank ATM withdrawal", params["atm_other_minor"], "minor"),
            ("transfer", "Transfer", params["transfer_minor"], "minor"),
            ("sms", "SMS alert fee", params["sms_minor"], "minor"),
        ]
    elif kind == "remittance":
        m = [
            ("fee", "Transfer fee", params["fee_minor"], "minor"),
            ("margin_bp", "Exchange-rate margin", params["margin_bp"], "bp"),
        ]
    elif kind == "electricity":
        m = [("fixed", "Fixed monthly charge", params["fixed_minor"], "minor")]
        m += [
            (f"tier_{i + 1}", f"Band {i + 1} rate per kWh", t["rate_minor"], "minor")
            for i, t in enumerate(params["tiers"])
        ]
    elif kind == "insurance":
        m = [
            (
                f"premium_upto_{b['upto_minor']}",
                f"Premium, sum insured up to {fmt(b['upto_minor'], currency)}",
                b["premium_minor"],
                "minor",
            )
            for b in params["bands"]
        ]
    return m


class EntryError(ValueError):
    pass


def validate_source_fields(url: str, retrieved_on: date, today: date) -> None:
    if not (url.startswith("https://") or url.startswith("http://")) or len(url) < 10 or " " in url:
        raise EntryError("A source URL starting with http:// or https:// is required.")
    if retrieved_on > today:
        raise EntryError("Retrieval date cannot be in the future.")


def create_tariff(
    db: Session,
    product: Product,
    params: dict,
    *,
    effective_from: date,
    source: Source,
    user: User | None,
    data_class: str,
    contract_months: int = 0,
    early_termination_minor: int = 0,
    one_off_switching_minor: int = 0,
    porting_free: bool = True,
    in_person_required: bool = False,
    switching_note: str = "",
    eligibility: str = "",
    limitations: str = "",
    record_observations: bool = True,
) -> Tariff:
    clean, err = validate_params(product.kind, params)
    if err or clean is None:
        raise EntryError(err or "Invalid parameters")
    if data_class not in (
        "verified live",
        "verified historical",
        "officially published",
        "synthetic test data",
        "mock integration",
    ):
        raise EntryError("Invalid data class for a curated tariff (user-submitted data is never a tariff).")
    if min(contract_months, early_termination_minor, one_off_switching_minor) < 0:
        raise EntryError("Contract and switching amounts cannot be negative.")
    ver = (db.scalar(select(func.max(Tariff.version)).where(Tariff.product_id == product.id)) or 0) + 1
    t = Tariff(
        product_id=product.id,
        version=ver,
        params=clean,
        effective_from=effective_from,
        source_id=source.id,
        contract_months=contract_months,
        early_termination_minor=early_termination_minor,
        one_off_switching_minor=one_off_switching_minor,
        porting_free=porting_free,
        in_person_required=in_person_required,
        switching_note=switching_note,
        eligibility=eligibility,
        limitations=limitations,
        data_class=data_class,
        created_by=user.id if user else None,
    )
    db.add(t)
    db.flush()
    if record_observations:
        for metric, label, amt, unit in headline_metrics(product.kind, clean, product.currency):
            db.add(
                PriceObservation(
                    product_id=product.id,
                    metric=metric,
                    label=label,
                    amount_minor=amt,
                    unit=unit,
                    currency=product.currency,
                    observed_on=effective_from,
                    source_id=source.id,
                    data_class=data_class,
                    recorded_by=user.id if user else None,
                )
            )
    db.commit()
    return t


def price_history(
    db: Session,
    *,
    provider_slug: str | None = None,
    product_id: int | None = None,
    metric: str | None = None,
    start: date | None = None,
    end: date | None = None,
    industry: str | None = None,
) -> list[PriceObservation]:
    q = (
        select(PriceObservation)
        .join(Product)
        .join(Provider)
        .options(
            joinedload(PriceObservation.source),
            joinedload(PriceObservation.product).joinedload(Product.provider),
        )
    )
    if provider_slug:
        q = q.where(Provider.slug == provider_slug)
    if product_id:
        q = q.where(PriceObservation.product_id == product_id)
    if metric:
        q = q.where(PriceObservation.metric == metric)
    if industry:
        q = q.where(Product.kind == industry)
    if start:
        q = q.where(PriceObservation.observed_on >= start)
    if end:
        q = q.where(PriceObservation.observed_on <= end)
    return list(db.scalars(q.order_by(PriceObservation.observed_on, PriceObservation.id)).unique())


def provider_last_verified(p: Provider) -> date | None:
    ds = [last_checked(s) for s in p.sources]
    return max(ds) if ds else None


def verified_reports(
    db: Session, provider_id: int | None = None, statuses: tuple[str, ...] = ("verified",)
) -> list[CommunityReport]:
    q = (
        select(CommunityReport)
        .where(CommunityReport.status.in_(statuses))
        .options(joinedload(CommunityReport.provider), joinedload(CommunityReport.reviewer))
    )
    if provider_id:
        q = q.where(CommunityReport.provider_id == provider_id)
    return list(db.scalars(q.order_by(CommunityReport.id.desc())).unique())


# ---------- indicators from DB ----------
def _inputs(db: Session, kind: str, industry: str) -> list[IndicatorInput]:
    q = (
        select(IndicatorInput)
        .where(IndicatorInput.kind == kind, IndicatorInput.industry == industry)
        .options(joinedload(IndicatorInput.source), joinedload(IndicatorInput.provider))
    )
    return list(db.scalars(q.order_by(IndicatorInput.period.desc(), IndicatorInput.id)).unique())


def latest_period(rows: list[IndicatorInput]) -> list[IndicatorInput]:
    if not rows:
        return []
    per = max(r.period for r in rows)
    return [r for r in rows if r.period == per]


def indicator_hhi(db: Session, industry: str) -> dict[str, Any]:
    rows = latest_period(_inputs(db, "share_bp", industry))
    if len(rows) < 2:
        return {"rows": rows, "result": None, "conf": ind.confidence(len(rows), 0, False)}
    res = ind.hhi([r.value for r in rows if r.value])
    syn = any(r.data_class == "synthetic test data" for r in rows)
    d = as_of(db)
    st = sum(1 for r in rows if (d - last_checked(r.source)).days > stale_days(db))
    return {
        "rows": rows,
        "result": res,
        "conf": ind.confidence(len(rows), st, syn, min_n=3),
        "period": rows[0].period,
    }


def indicator_dispersion(db: Session, kind: str, usage: dict[str, int] | None = None) -> dict[str, Any]:
    from app.calc.engine import parse_usage

    u = usage if usage else parse_usage(kind, {})[0]
    cmp = run_comparison(db, kind, u)
    rows = cmp["rows"]
    if len(rows) < 2:
        return {"cmp": cmp, "result": None, "conf": ind.confidence(len(rows), 0, False)}
    res = ind.dispersion([r["monthly_minor"] for r in rows])
    syn = any(r["t"].data_class == "synthetic test data" for r in rows)
    return {
        "cmp": cmp,
        "result": res,
        "conf": ind.confidence(len(rows), sum(1 for r in rows if r["stale"]), syn),
    }


def indicator_switching(db: Session, kind: str) -> dict[str, Any]:
    from app.calc.engine import parse_usage

    u, _ = parse_usage(kind, {})
    cmp = run_comparison(db, kind, u)
    out = []
    for r in cmp["rows"]:
        t = r["t"]
        tf = db.get(Tariff, t.tariff_id)
        assert tf is not None
        s = ind.switching_index(
            t.one_off_switching_minor,
            r["monthly_minor"],
            t.contract_months,
            tf.porting_free,
            tf.in_person_required,
        )
        out.append({"row": r, "idx": s, "porting_free": tf.porting_free, "in_person": tf.in_person_required})
    out.sort(key=lambda x: (x["idx"]["score"], x["row"]["t"].provider_name))
    syn = any(o["row"]["t"].data_class == "synthetic test data" for o in out)
    return {"entries": out, "cmp": cmp, "conf": ind.confidence(len(out), 0, syn, editorial=True)}


def indicator_complaints(db: Session, industry: str) -> dict[str, Any]:
    comp = {r.provider_id: r for r in latest_period(_inputs(db, "complaints", industry))}
    cust = {r.provider_id: r for r in latest_period(_inputs(db, "customers", industry))}
    rows = []
    for pid, c in comp.items():
        cu = cust.get(pid)
        rate = (
            ind.complaints_per_100k(c.value or 0, (cu.value or 0) * 1000)
            if cu and cu.value and cu.period == c.period
            else None
        )
        rows.append(
            {
                "provider": c.provider,
                "complaints": c.value,
                "customers_k": cu.value if cu else None,
                "rate": rate,
                "src": c.source,
                "period": c.period,
                "cls": c.data_class,
            }
        )
    syn = any(r["cls"] == "synthetic test data" for r in rows)
    return {"rows": rows, "conf": ind.confidence(len(rows), 0, syn)}


def simple_inputs(db: Session, kind: str, industry: str) -> list[IndicatorInput]:
    return (
        latest_period(_inputs(db, kind, industry)) if kind != "entry_barrier" else _inputs(db, kind, industry)
    )


# ---------- exports ----------
CSV_COLS = [
    "industry",
    "provider",
    "product",
    "tariff_version",
    "monthly_total_minor",
    "currency",
    "total_display",
    "one_off_switching_minor",
    "contract_months",
    "last_checked",
    "stale",
    "source_url",
    "data_class",
    "licence_note",
    "method_version",
    "inputs_hash",
    "as_of",
]


def comparison_records(cmp: dict[str, Any]) -> list[dict[str, Any]]:
    st = cmp["stamp"]
    return [
        {
            "industry": r["t"].kind,
            "provider": r["t"].provider_name,
            "product": r["t"].product_name,
            "tariff_version": r["t"].version,
            "monthly_total_minor": r["monthly_minor"],
            "currency": r["t"].currency,
            "total_display": fmt(r["monthly_minor"], r["t"].currency),
            "one_off_switching_minor": r["one_off_minor"],
            "contract_months": r["t"].contract_months,
            "last_checked": r["t"].last_checked.isoformat() if r["t"].last_checked else "",
            "stale": r["stale"],
            "source_url": r["t"].source_url,
            "data_class": r["t"].data_class,
            "licence_note": r["t"].licence_note,
            "method_version": st["method_version"],
            "inputs_hash": st["inputs_hash"],
            "as_of": st["as_of"],
        }
        for r in cmp["rows"]
    ]


def to_csv(records: list[dict], cols: list[str]) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=cols, extrasaction="ignore", lineterminator="\n")
    w.writeheader()
    for r in records:
        # neutralise spreadsheet formula injection in text cells
        w.writerow({k: ("'" + v if isinstance(v, str) and v[:1] in "=+-@" else v) for k, v in r.items()})
    return buf.getvalue()


def history_records(obs: list[PriceObservation]) -> list[dict]:
    return [
        {
            "provider": o.product.provider.name,
            "product": o.product.name,
            "metric": o.metric,
            "label": o.label,
            "amount_minor": o.amount_minor,
            "unit": o.unit,
            "currency": o.currency,
            "observed_on": o.observed_on.isoformat(),
            "source_url": o.source.url,
            "source_retrieved_on": o.source.retrieved_on.isoformat(),
            "data_class": o.data_class,
        }
        for o in obs
    ]


HIST_COLS = [
    "provider",
    "product",
    "metric",
    "label",
    "amount_minor",
    "unit",
    "currency",
    "observed_on",
    "source_url",
    "source_retrieved_on",
    "data_class",
]


def json_dump(o: Any) -> str:
    return json.dumps(
        o,
        sort_keys=True,
        indent=2,
        default=lambda x: x.isoformat() if isinstance(x, (date, datetime)) else str(x),
    )


__all__ = ["INFO_ONLY"]
