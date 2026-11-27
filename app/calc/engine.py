"""Deterministic comparison engine. Integer minor units only; every line carries its arithmetic.

METHOD_VERSION changes whenever a formula, rounding rule or default changes.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from pydantic import BaseModel, Field, ValidationError, model_validator

from app.calc.money import bp_of, ceil_div, fmt, mul_div_round

METHOD_VERSION = "fm-calc/1.0.0"

KINDS = {
    "data_bundle": "Mobile data bundles",
    "momo": "Mobile-money fees",
    "bank_account": "Bank account charges",
    "remittance": "Remittance corridor",
    "electricity": "Electricity tariff (information only)",
    "insurance": "Insurance premium (public rate tables)",
}
INFO_ONLY = {"electricity"}


# ---------- tariff parameter schemas (validated on editor entry and import) ----------
class Bundle(BaseModel):
    gb: int = Field(gt=0, le=10_000)
    price_minor: int = Field(ge=0)


class DataParams(BaseModel):
    bundles: list[Bundle] = Field(min_length=1)
    tax_included: bool = True


class Band(BaseModel):
    upto_minor: int = Field(gt=0)
    fee_minor: int = Field(ge=0)


class MomoParams(BaseModel):
    send: list[Band] = Field(min_length=1)
    withdraw: list[Band] = Field(min_length=1)
    ussd_session_minor: int = Field(ge=0)
    tax_included: bool = False

    @model_validator(mode="after")
    def _sorted(self):
        for t in (self.send, self.withdraw):
            ups = [b.upto_minor for b in t]
            if ups != sorted(set(ups)):
                raise ValueError("fee bands must have strictly increasing upto_minor")
        return self


class BankParams(BaseModel):
    monthly_minor: int = Field(ge=0)
    atm_own_minor: int = Field(ge=0)
    atm_other_minor: int = Field(ge=0)
    transfer_minor: int = Field(ge=0)
    sms_minor: int = Field(ge=0)


class RemitParams(BaseModel):
    fee_minor: int = Field(ge=0)
    margin_bp: int = Field(ge=0, le=5000)


class Tier(BaseModel):
    upto_kwh: int | None = Field(default=None, gt=0)
    rate_minor: int = Field(ge=0)


class PowerParams(BaseModel):
    fixed_minor: int = Field(ge=0)
    tiers: list[Tier] = Field(min_length=1)

    @model_validator(mode="after")
    def _t(self):
        ups = [t.upto_kwh for t in self.tiers[:-1]]
        if any(u is None for u in ups) or ups != sorted(set(ups)):  # type: ignore[type-var]
            raise ValueError("tiers need increasing upto_kwh; only the last may be open-ended")
        if self.tiers[-1].upto_kwh is not None:
            raise ValueError("last tier must be open-ended (upto_kwh null)")
        return self


class InsBand(BaseModel):
    upto_minor: int = Field(gt=0)
    premium_minor: int = Field(ge=0)


class InsParams(BaseModel):
    bands: list[InsBand] = Field(min_length=1)
    levy_bp: int = Field(ge=0, le=5000)


PARAM_MODELS: dict[str, type[BaseModel]] = {
    "data_bundle": DataParams,
    "momo": MomoParams,
    "bank_account": BankParams,
    "remittance": RemitParams,
    "electricity": PowerParams,
    "insurance": InsParams,
}


def validate_params(kind: str, params: dict) -> tuple[dict | None, str | None]:
    model = PARAM_MODELS.get(kind)
    if model is None:
        return None, f"Unknown product kind '{kind}'"
    try:
        return model.model_validate(params).model_dump(), None
    except ValidationError as e:
        return None, "; ".join(f"{'.'.join(map(str, x['loc']))}: {x['msg']}" for x in e.errors())


# ---------- usage assumptions ----------
USAGE_SPEC: dict[str, list[dict[str, Any]]] = {
    # name, label, default, min, max, hint; whole numbers; *_kes amounts are whole currency units -> minor x100
    "data_bundle": [
        dict(
            name="gb",
            label="Data used per month (GB)",
            default=12,
            min=1,
            max=200,
            hint="Check your phone's data usage screen.",
        ),
        dict(
            name="tax_bp",
            label="Excise duty on airtime/data (%)",
            default=15,
            min=0,
            max=50,
            hint="Applied only where the source lists prices without tax.",
            pct=True,
        ),
    ],
    "momo": [
        dict(
            name="sends",
            label="Transfers sent per month",
            default=8,
            min=0,
            max=500,
            hint="Person-to-person sends.",
        ),
        dict(
            name="send_amt",
            label="Typical amount sent (KES)",
            default=1000,
            min=1,
            max=250000,
            hint="Whole shillings.",
            money=True,
        ),
        dict(
            name="withdrawals",
            label="Cash withdrawals per month",
            default=4,
            min=0,
            max=500,
            hint="At an agent.",
        ),
        dict(
            name="wd_amt",
            label="Typical amount withdrawn (KES)",
            default=5000,
            min=1,
            max=250000,
            hint="Whole shillings.",
            money=True,
        ),
        dict(
            name="ussd",
            label="Menu (USSD) sessions per month",
            default=10,
            min=0,
            max=1000,
            hint="Balance checks and menu use.",
        ),
        dict(
            name="tax_bp",
            label="Excise duty on fees (%)",
            default=20,
            min=0,
            max=50,
            hint="Applied where fees are listed without duty.",
            pct=True,
        ),
    ],
    "bank_account": [
        dict(name="atm_own", label="Own-bank ATM withdrawals per month", default=3, min=0, max=100, hint=""),
        dict(
            name="atm_other", label="Other-bank ATM withdrawals per month", default=2, min=0, max=100, hint=""
        ),
        dict(name="transfers", label="Transfers per month", default=6, min=0, max=200, hint=""),
        dict(
            name="sms",
            label="SMS alerts (1 = yes, 0 = no)",
            default=1,
            min=0,
            max=1,
            hint="Monthly SMS alert fee applies if yes.",
        ),
    ],
    "remittance": [
        dict(
            name="amount",
            label="Amount sent each time (GBP)",
            default=200,
            min=1,
            max=5000,
            hint="Whole pounds.",
            money=True,
        ),
        dict(name="times", label="Transfers per month", default=1, min=1, max=50, hint=""),
        dict(
            name="rate_x100",
            label="Reference rate (KES per GBP x 100)",
            default=16840,
            min=1000,
            max=100000,
            hint="Reference only, to show what arrives. Synthetic in the demo.",
        ),
    ],
    "electricity": [
        dict(
            name="kwh",
            label="Electricity used per month (kWh)",
            default=60,
            min=1,
            max=5000,
            hint="From your meter or token history.",
        ),
    ],
    "insurance": [
        dict(
            name="sum_insured",
            label="Sum insured (KES)",
            default=1_000_000,
            min=10_000,
            max=100_000_000,
            hint="Whole shillings.",
            money=True,
        ),
    ],
}
COMMON_SPEC = [
    dict(
        name="horizon",
        label="Months to compare over",
        default=12,
        min=1,
        max=60,
        hint="Used for the one-off + monthly view.",
    ),
    dict(
        name="months_left",
        label="Months left on your current contract",
        default=0,
        min=0,
        max=60,
        hint="Early-termination fee applies if above 0.",
    ),
]


def usage_spec(kind: str) -> list[dict[str, Any]]:
    return USAGE_SPEC[kind] + COMMON_SPEC


def parse_usage(kind: str, raw: dict[str, Any]) -> tuple[dict[str, int], dict[str, str]]:
    """Validate raw (string) input. Returns (usage in canonical ints, errors by field).

    Money fields are entered in whole currency units and stored x100 (minor units).
    Percent fields are entered as whole percent and stored in basis points.
    """
    out: dict[str, int] = {}
    errs: dict[str, str] = {}
    for f in usage_spec(kind):
        key = f["name"]
        v = raw.get(key)
        if v is None or str(v).strip() == "":
            val = f["default"]
        else:
            s = str(v).strip()
            if not s.lstrip("-").isdigit():
                errs[key] = f"{f['label']}: enter a whole number."
                continue
            val = int(s)
        if val < f["min"] or val > f["max"]:
            errs[key] = f"{f['label']}: enter a number from {f['min']:,} to {f['max']:,}."
            continue
        if f.get("pct"):
            out[key] = val * 100
        elif f.get("money"):
            out[key] = val * 100
        else:
            out[key] = val
    return out, errs


def display_value(kind: str, name: str, stored: int) -> int:
    for f in usage_spec(kind):
        if f["name"] == name:
            return stored // 100 if (f.get("pct") or f.get("money")) else stored
    return stored


# ---------- data model for the engine ----------
@dataclass
class TariffView:
    tariff_id: int
    version: int
    product_id: int
    product_name: str
    provider_slug: str
    provider_name: str
    kind: str
    currency: str
    params: dict
    contract_months: int = 0
    early_termination_minor: int = 0
    one_off_switching_minor: int = 0
    switching_note: str = ""
    eligibility: str = ""
    limitations: str = ""
    last_checked: date | None = None
    source_url: str = ""
    source_label: str = ""
    data_class: str = "synthetic test data"
    licence_note: str = ""


@dataclass
class Line:
    label: str
    formula: str
    amount_minor: int


@dataclass
class Calc:
    total_minor: int
    lines: list[Line]
    notes: list[str] = field(default_factory=list)
    extra: dict[str, Any] = field(default_factory=dict)


def _band(table: list[dict], amount: int, notes: list[str]) -> int:
    for b in table:
        if amount <= b["upto_minor"]:
            return int(b["fee_minor"])
    notes.append(
        "Amount is above the highest published band; the last band's fee was applied. Check the source."
    )
    return int(table[-1]["fee_minor"])


def compute_total(t: TariffView, u: dict[str, int]) -> Calc:
    """Monthly cost for one tariff under usage u. See docs/METHODOLOGY.md."""
    c, k, p = t.currency, t.kind, t.params
    lines: list[Line] = []
    notes: list[str] = []
    extra: dict[str, Any] = {}

    def add(label: str, formula: str, amt: int) -> int:
        lines.append(Line(label, formula, amt))
        return amt

    total = 0
    if k == "data_bundle":
        gb = u["gb"]
        best = None
        for b in sorted(p["bundles"], key=lambda x: (x["gb"], x["price_minor"])):
            n = ceil_div(gb, b["gb"])
            cost = n * b["price_minor"]
            if best is None or (cost, n) < (best[0], best[1]):
                best = (cost, n, b)
        assert best is not None
        cost, n, b = best
        total += add(
            f"{n} x {b['gb']} GB bundle",
            f"ceil({gb} / {b['gb']}) = {n}; {n} x {fmt(b['price_minor'], c)}",
            cost,
        )
        notes.append(
            f"Cheapest single bundle size that covers {gb} GB (repeated if needed); covers {n * b['gb']} GB in total."
        )
        if p["tax_included"]:
            notes.append("Listed price already includes tax.")
        else:
            total += add(
                "Excise duty",
                f"{u['tax_bp'] / 100:g}% of {fmt(cost, c)} (price listed without duty)",
                bp_of(cost, u["tax_bp"]),
            )
    elif k == "momo":
        sf, wf = _band(p["send"], u["send_amt"], notes), _band(p["withdraw"], u["wd_amt"], notes)
        s = add(
            "Sending",
            f"{u['sends']} x {fmt(sf, c)} (fee band for sending {fmt(u['send_amt'], c)})",
            u["sends"] * sf,
        )
        w = add(
            "Withdrawing",
            f"{u['withdrawals']} x {fmt(wf, c)} (fee band for withdrawing {fmt(u['wd_amt'], c)})",
            u["withdrawals"] * wf,
        )
        us = add(
            "Menu (USSD) sessions",
            f"{u['ussd']} x {fmt(p['ussd_session_minor'], c)}",
            u["ussd"] * p["ussd_session_minor"],
        )
        total += s + w + us
        if p["tax_included"]:
            notes.append("Fees already include tax.")
        else:
            total += add(
                "Excise duty on fees",
                f"{u['tax_bp'] / 100:g}% of {fmt(s + w + us, c)}",
                bp_of(s + w + us, u["tax_bp"]),
            )
    elif k == "bank_account":
        total += add("Monthly account fee", fmt(p["monthly_minor"], c), p["monthly_minor"])
        total += add(
            "Own-bank ATM withdrawals",
            f"{u['atm_own']} x {fmt(p['atm_own_minor'], c)}",
            u["atm_own"] * p["atm_own_minor"],
        )
        total += add(
            "Other-bank ATM withdrawals",
            f"{u['atm_other']} x {fmt(p['atm_other_minor'], c)}",
            u["atm_other"] * p["atm_other_minor"],
        )
        total += add(
            "Transfers",
            f"{u['transfers']} x {fmt(p['transfer_minor'], c)}",
            u["transfers"] * p["transfer_minor"],
        )
        if u["sms"]:
            total += add("SMS alerts", fmt(p["sms_minor"], c), p["sms_minor"])
        notes.append("Interest, minimum-balance opportunity cost and loan pricing are NOT included.")
    elif k == "remittance":
        n, amt = u["times"], u["amount"]
        fee = add("Transfer fee", f"{n} x {fmt(p['fee_minor'], c)}", n * p["fee_minor"])
        mg = add(
            "Exchange-rate margin",
            f"{n} x ({p['margin_bp'] / 100:g}% of {fmt(amt, c)})",
            n * bp_of(amt, p["margin_bp"]),
        )
        total += fee + mg
        net = amt - p["fee_minor"]
        gross = mul_div_round(max(net, 0), u["rate_x100"], 100)
        recv = gross - bp_of(gross, p["margin_bp"])
        extra["recipient_kes_minor_per_transfer"] = recv
        notes.append(
            f"Recipient receives about {fmt(recv, 'KES')} per transfer at the reference rate {u['rate_x100'] / 100:.2f} KES per GBP, before any payout charges."
        )
    elif k == "electricity":
        total += add("Fixed monthly charge", fmt(p["fixed_minor"], c), p["fixed_minor"])
        rem, prev = u["kwh"], 0
        for tier in p["tiers"]:
            top = tier["upto_kwh"]
            span = rem if top is None else min(rem, top - prev)
            if span > 0:
                lab = f"{span} kWh in the band up to {top} kWh" if top else f"{span} kWh above {prev} kWh"
                total += add(lab, f"{span} x {fmt(tier['rate_minor'], c)}", span * tier["rate_minor"])
                rem -= span
            if top is not None:
                prev = top
        notes.append("Information only: compares tariff bands, not providers.")
    elif k == "insurance":
        si = u["sum_insured"]
        prem = None
        for b in p["bands"]:
            if si <= b["upto_minor"]:
                prem = b["premium_minor"]
                break
        if prem is None:
            prem = p["bands"][-1]["premium_minor"]
            notes.append(
                "Sum insured is above the highest published band; the last band's premium was applied."
            )
        total += add("Annual premium (published band)", f"band covering {fmt(si, c)}: {fmt(prem, c)}", prem)
        total += add("Levies", f"{p['levy_bp'] / 100:g}% of {fmt(prem, c)}", bp_of(prem, p["levy_bp"]))
        notes.append(
            "Premium shown per year; the monthly equivalent is the annual total divided by 12 (rounded half up)."
        )
        extra["annual_total_minor"] = total
        monthly = mul_div_round(total, 1, 12)
        lines.append(Line("Monthly equivalent", f"{fmt(total, c)} / 12", monthly))
        total = monthly
    else:  # pragma: no cover
        raise ValueError(f"unknown kind {k}")
    return Calc(total, lines, notes, extra)


def stale_info(last_checked: date | None, as_of: date, stale_days: int) -> dict[str, Any]:
    if last_checked is None:
        return {"age_days": None, "stale": True}
    age = (as_of - last_checked).days
    return {"age_days": age, "stale": age > stale_days}


def params_hash(params: dict) -> str:
    return hashlib.sha256(json.dumps(params, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def inputs_hash(payload: dict) -> str:
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str).encode()
    ).hexdigest()


def compare(tariffs: list[TariffView], u: dict[str, int], as_of: date, stale_days: int) -> dict[str, Any]:
    """Compare equivalent products. Sorted by (monthly total, name) so ties are deterministic."""
    if not tariffs:
        return {"rows": [], "stamp": stamp({}, as_of, stale_days, []), "usage": u}
    kind = tariffs[0].kind
    horizon = u.get("horizon", 12)
    rows = []
    for t in tariffs:
        calc = compute_total(t, u)
        st = stale_info(t.last_checked, as_of, stale_days)
        rows.append(
            {
                "t": t,
                "calc": calc,
                "monthly_minor": calc.total_minor,
                "horizon_minor": calc.total_minor * horizon + t.one_off_switching_minor,
                "one_off_minor": t.one_off_switching_minor,
                **st,
            }
        )
    rows.sort(key=lambda r: (r["monthly_minor"], r["t"].provider_name))
    return {"rows": rows, "kind": kind, "usage": u, "stamp": stamp(u, as_of, stale_days, tariffs)}


def stamp(u: dict, as_of: date, stale_days: int, tariffs: list[TariffView]) -> dict[str, str]:
    payload = {
        "method": METHOD_VERSION,
        "usage": u,
        "as_of": as_of.isoformat(),
        "stale_days": stale_days,
        "tariffs": [
            {
                "id": t.tariff_id,
                "v": t.version,
                "p": params_hash(t.params),
                "checked": t.last_checked.isoformat() if t.last_checked else None,
                "one_off": t.one_off_switching_minor,
            }
            for t in sorted(tariffs, key=lambda x: x.tariff_id)
        ],
    }
    return {"method_version": METHOD_VERSION, "inputs_hash": inputs_hash(payload), "as_of": as_of.isoformat()}


# ---------- recommendations ----------
def recommend(
    cmp: dict[str, Any], current_slug: str | None, u: dict[str, int], exclude_stale: bool = False
) -> dict[str, Any]:
    """Switching recommendation with payback. Not a ranking of 'best': only cheaper-under-assumptions alternatives."""
    rows = cmp["rows"]
    cur = next((r for r in rows if r["t"].provider_slug == current_slug), None)
    if cur is None:
        return {
            "current": None,
            "alternatives": [],
            "assumptions": _assumptions(u, exclude_stale),
            "reason": "no-current",
        }
    months_left = u.get("months_left", 0)
    exit_fee = cur["t"].early_termination_minor if months_left > 0 else 0
    alts = []
    for r in rows:
        if r is cur or r["t"].kind in INFO_ONLY:
            continue
        if exclude_stale and r["stale"]:
            continue
        saving = cur["monthly_minor"] - r["monthly_minor"]
        if saving <= 0:
            continue
        one_off = r["one_off_minor"] + exit_fee
        payback = 0 if one_off == 0 else ceil_div(one_off, saving)
        alts.append(
            {
                "row": r,
                "saving_minor": saving,
                "one_off_minor": one_off,
                "exit_fee_minor": exit_fee,
                "payback_months": payback,
                "formula": f"payback = ceil({one_off} / {saving}) = {payback} month(s)"
                if one_off
                else "no one-off cost: saving starts immediately",
            }
        )
    alts.sort(key=lambda a: (a["payback_months"], -a["saving_minor"], a["row"]["t"].provider_name))
    return {
        "current": cur,
        "alternatives": alts,
        "assumptions": _assumptions(u, exclude_stale),
        "reason": None,
    }


def _assumptions(u: dict, exclude_stale: bool) -> dict:
    return {"usage": u, "exclude_stale": exclude_stale, "method_version": METHOD_VERSION}
