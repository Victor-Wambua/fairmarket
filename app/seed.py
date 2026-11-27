"""SYNTHETIC demonstration seed. Every provider is fictional; no price here belongs to any real company.

Run: uv run python -m app.seed [--demo-users]
"""

from __future__ import annotations

import sys
from datetime import date
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import IndicatorInput, PriceObservation, Product, Provider, Setting, Source, User
from app.security import hash_password
from app.services import create_tariff

SYN = "synthetic test data"
DEMO_PASSWORD = "demo-passphrase-2026"  # local demo accounts only  # nosec B105
DEMO_TOTP_SECRET = "JBSWY3DPEHPK3PXPJBSWY3DPEHPK3PXP"  # public demo secret: only for FM_SEED_DEMO accounts  # nosec B105

K = 100  # KES -> minor


def _d(s: str) -> date:
    return date.fromisoformat(s)


# slug, name, kind, coverage, services, verified, params, switching dict, eligibility, limits, contract, group
PROVIDERS: list[tuple[Any, ...]] = [
    (
        "kamau",
        "Kamau Mobile",
        "data_bundle",
        "Nationwide (synthetic)",
        ["Prepaid data bundles", "Voice"],
        "2026-11-20",
        {
            "bundles": [
                {"gb": 5, "price_minor": 450 * K},
                {"gb": 10, "price_minor": 800 * K},
                {"gb": 25, "price_minor": 1500 * K},
            ],
            "tax_included": True,
        },
        dict(
            one_off=0,
            porting=True,
            visit=False,
            note="No contract. SIM is free. Number porting is free in this fixture.",
        ),
        "Prepaid; any adult with ID.",
        "Bundles valid 30 days. Fair-use throttle after 25 GB (fixture).",
        0,
        "default",
    ),
    (
        "pwani",
        "Pwani Telecom",
        "data_bundle",
        "Nationwide, weaker in north (synthetic)",
        ["Prepaid data bundles", "Home fibre"],
        "2026-08-30",
        {
            "bundles": [
                {"gb": 3, "price_minor": 300 * K},
                {"gb": 10, "price_minor": 760 * K},
                {"gb": 30, "price_minor": 1500 * K},
                {"gb": 50, "price_minor": 2200 * K},
            ],
            "tax_included": True,
        },
        dict(
            one_off=100 * K,
            porting=True,
            visit=False,
            note="SIM replacement KES 100 (fixture). Porting free.",
        ),
        "Prepaid; any adult with ID.",
        "Bundles valid 30 days.",
        0,
        "default",
    ),
    (
        "savanna",
        "Savanna Link",
        "data_bundle",
        "Urban areas only (synthetic)",
        ["Prepaid data bundles"],
        "2026-11-12",
        {
            "bundles": [
                {"gb": 8, "price_minor": 600 * K},
                {"gb": 20, "price_minor": 1200 * K},
                {"gb": 40, "price_minor": 1900 * K},
            ],
            "tax_included": False,
        },
        dict(one_off=0, porting=False, visit=False, note="No contract. Prices listed WITHOUT excise duty."),
        "Prepaid.",
        "Bundles valid 30 days. Coverage varies by location.",
        0,
        "default",
    ),
    (
        "pesapoa",
        "PesaPoa",
        "momo",
        "Nationwide agents (synthetic)",
        ["Send", "Withdraw", "USSD menu"],
        "2026-11-18",
        {
            "send": [
                {"upto_minor": u * K, "fee_minor": f * K}
                for u, f in [(100, 0), (1000, 11), (5000, 29), (20000, 50)]
            ],
            "withdraw": [
                {"upto_minor": u * K, "fee_minor": f * K}
                for u, f in [(100, 11), (1000, 29), (5000, 60), (20000, 108)]
            ],
            "ussd_session_minor": 1 * K,
            "tax_included": False,
        },
        dict(one_off=0, porting=True, visit=False, note="Wallet can be closed free; new wallet requires ID."),
        "Registered SIM + ID.",
        "Daily limit KES 250,000 (fixture).",
        0,
        "default",
    ),
    (
        "haraka",
        "Haraka Wallet",
        "momo",
        "Nationwide agents, fewer rural (synthetic)",
        ["Send", "Withdraw", "USSD menu", "App"],
        "2026-11-05",
        {
            "send": [
                {"upto_minor": u * K, "fee_minor": f * K}
                for u, f in [(100, 0), (1000, 9), (5000, 25), (20000, 45)]
            ],
            "withdraw": [
                {"upto_minor": u * K, "fee_minor": f * K}
                for u, f in [(100, 12), (1000, 32), (5000, 65), (20000, 115)]
            ],
            "ussd_session_minor": 50,
            "tax_included": False,
        },
        dict(
            one_off=50 * K,
            porting=True,
            visit=False,
            note="KES 50 to activate (fixture). Existing balance must be moved.",
        ),
        "Registered SIM + ID.",
        "Daily limit KES 150,000.",
        0,
        "default",
    ),
    (
        "dukapay",
        "DukaPay",
        "momo",
        "Urban merchants (synthetic)",
        ["Send", "Withdraw", "Pay merchant"],
        "2026-09-10",
        {
            "send": [
                {"upto_minor": u * K, "fee_minor": f * K}
                for u, f in [(100, 2), (1000, 10), (5000, 27), (20000, 48)]
            ],
            "withdraw": [
                {"upto_minor": u * K, "fee_minor": f * K}
                for u, f in [(100, 10), (1000, 30), (5000, 58), (20000, 100)]
            ],
            "ussd_session_minor": 0,
            "tax_included": False,
        },
        dict(one_off=0, porting=True, visit=False, note="App-first; USSD sessions free in this fixture."),
        "Smartphone recommended.",
        "Fewer agents outside towns.",
        0,
        "default",
    ),
    (
        "msingi",
        "Msingi Bank",
        "bank_account",
        "Branches in 30 towns (synthetic)",
        ["Current account", "Savings"],
        "2026-11-21",
        {
            "monthly_minor": 300 * K,
            "atm_own_minor": 0,
            "atm_other_minor": 50 * K,
            "transfer_minor": 35 * K,
            "sms_minor": 30 * K,
        },
        dict(
            one_off=500 * K,
            porting=False,
            visit=True,
            note="Account closure fee KES 500 for the old account may apply (fixture).",
        ),
        "Salary or business proof.",
        "Minimum balance KES 1,000.",
        12,
        "default",
    ),
    (
        "ziwa",
        "Ziwa Bank",
        "bank_account",
        "Digital bank + agents (synthetic)",
        ["Current account"],
        "2026-10-02",
        {
            "monthly_minor": 0,
            "atm_own_minor": 20 * K,
            "atm_other_minor": 45 * K,
            "transfer_minor": 50 * K,
            "sms_minor": 50 * K,
        },
        dict(
            one_off=0,
            porting=False,
            visit=False,
            note="Account opening free; direct-debit changes are the customer's effort.",
        ),
        "Smartphone + ID.",
        "Few ATMs of its own.",
        0,
        "default",
    ),
    (
        "tegemeo",
        "Tegemeo Bank",
        "bank_account",
        "Branches in 12 towns (synthetic)",
        ["Current account", "Member loans"],
        "2026-11-03",
        {
            "monthly_minor": 150 * K,
            "atm_own_minor": 10 * K,
            "atm_other_minor": 35 * K,
            "transfer_minor": 25 * K,
            "sms_minor": 0,
        },
        dict(
            one_off=1000 * K,
            porting=False,
            visit=True,
            note="Membership share KES 1,000 (refundable, fixture).",
        ),
        "Membership required.",
        "Limited branch network.",
        0,
        "default",
    ),
    (
        "sendkwa",
        "SendKwa",
        "remittance",
        "UK to Kenya (synthetic)",
        ["To mobile wallet", "To bank"],
        "2026-11-22",
        {"fee_minor": 299, "margin_bp": 120},
        dict(one_off=0, porting=True, visit=False, note="Account in 5 minutes; ID verification once."),
        "ID check.",
        "Limit 5,000 GBP per transfer.",
        0,
        "uk-to-kenya",
    ),
    (
        "vuka",
        "VukaTransfer",
        "remittance",
        "UK to Kenya (synthetic)",
        ["To mobile wallet"],
        "2026-11-24",
        {"fee_minor": 0, "margin_bp": 260},
        dict(one_off=0, porting=True, visit=False, note="No fee shown, but exchange rate margin applies."),
        "ID check.",
        "Wallet payouts only.",
        0,
        "uk-to-kenya",
    ),
    (
        "mtaani",
        "Mtaani Remit",
        "remittance",
        "UK to Kenya via agents (synthetic)",
        ["Cash pick-up", "To bank"],
        "2026-09-01",
        {"fee_minor": 450, "margin_bp": 80},
        dict(one_off=0, porting=True, visit=True, note="Agent visit may be needed."),
        "ID check.",
        "Cash pick-up hours vary.",
        0,
        "uk-to-kenya",
    ),
    (
        "taa",
        "Taa Power (regulated utility)",
        "electricity",
        "Nationwide grid (synthetic)",
        ["Domestic tariff"],
        "2026-11-01",
        {
            "fixed_minor": 120 * K,
            "tiers": [
                {"upto_kwh": 30, "rate_minor": 12 * K},
                {"upto_kwh": 100, "rate_minor": 18 * K},
                {"upto_kwh": None, "rate_minor": 25 * K},
            ],
        },
        dict(
            one_off=0,
            porting=True,
            visit=False,
            note="Single regulated supplier in this fixture: no switching available.",
        ),
        "Domestic customers.",
        "Information only: compares tariff bands, not providers.",
        0,
        "default",
    ),
    (
        "salama",
        "Salama Cover",
        "insurance",
        "Nationwide (synthetic)",
        ["Third-party motor"],
        "2026-11-10",
        {
            "bands": [
                {"upto_minor": 500_000 * K, "premium_minor": 7500 * K},
                {"upto_minor": 1_500_000 * K, "premium_minor": 12000 * K},
                {"upto_minor": 5_000_000 * K, "premium_minor": 26000 * K},
            ],
            "levy_bp": 400,
        },
        dict(one_off=0, porting=True, visit=False, note="No fee to change insurer at renewal (fixture)."),
        "Private vehicle owners.",
        "Illustrative public rate table (fixture).",
        12,
        "motor-tp",
    ),
    (
        "kinga",
        "Kinga Insurance",
        "insurance",
        "Nationwide (synthetic)",
        ["Third-party motor"],
        "2026-10-15",
        {
            "bands": [
                {"upto_minor": 500_000 * K, "premium_minor": 8200 * K},
                {"upto_minor": 1_500_000 * K, "premium_minor": 11000 * K},
                {"upto_minor": 5_000_000 * K, "premium_minor": 24500 * K},
            ],
            "levy_bp": 400,
        },
        dict(
            one_off=500 * K,
            porting=True,
            visit=False,
            note="Policy admin fee KES 500 on switching (fixture).",
        ),
        "Private vehicle owners.",
        "Illustrative public rate table (fixture).",
        12,
        "motor-tp",
    ),
]
MONTHS = [
    (2025, 12),
    (2026, 1),
    (2026, 2),
    (2026, 3),
    (2026, 4),
    (2026, 5),
    (2026, 6),
    (2026, 7),
    (2026, 8),
    (2026, 9),
    (2026, 10),
    (2026, 11),
]
HIST = {  # slug -> (metric, label, monthly minor values)
    "kamau": ("bundle_10gb", "10 GB bundle", [850, 850, 850, 850, 820, 820, 820, 800, 800, 800, 800, 800]),
    "pwani": ("bundle_10gb", "10 GB bundle", [700, 700, 700, 720, 720, 760, 760, 760, 760, 760, 760, 760]),
    "savanna": ("bundle_20gb", "20 GB bundle (excl. duty)", [1200] * 12),
    "pesapoa": (
        "send_fee_upto_100000",
        "Send fee, up to KES 1,000",
        [13, 13, 13, 13, 13, 11, 11, 11, 11, 11, 11, 11],
    ),
    "haraka": ("send_fee_upto_100000", "Send fee, up to KES 1,000", [10, 10, 10, 9, 9, 9, 9, 9, 9, 9, 9, 9]),
    "dukapay": ("send_fee_upto_100000", "Send fee, up to KES 1,000", [10] * 12),
    "msingi": (
        "monthly_fee",
        "Monthly account fee",
        [250, 250, 250, 250, 300, 300, 300, 300, 300, 300, 300, 300],
    ),
    "ziwa": ("monthly_fee", "Monthly account fee", [0] * 12),
    "tegemeo": ("monthly_fee", "Monthly account fee", [150] * 12),
}
REMIT_MARGIN = {
    "sendkwa": [150, 150, 140, 140, 140, 140, 130, 130, 120, 120, 120, 120],
    "vuka": [300, 300, 300, 280, 280, 260, 260, 260, 260, 260, 260, 260],
    "mtaani": [100, 100, 100, 90, 90, 90, 90, 90, 80, 80, 80, 80],
}


def _src(db: Session, prov: Provider, label: str, path: str, retrieved: str) -> Source:
    s = Source(
        provider_id=prov.id,
        label=label,
        url=f"https://tariffs.example.test/{path}",
        retrieved_on=_d(retrieved),
        method="manual",
        licence_note="Synthetic fixture; no real source",
        data_class=SYN,
        snapshot_ref="n/a (synthetic)",
    )
    db.add(s)
    db.flush()
    return s


def seed(db: Session, demo_users: bool = False) -> None:
    if db.scalar(select(Provider).limit(1)):
        return
    db.add(Setting(key="stale_days", value="60"))
    objs: dict[str, tuple[Provider, Product, Source]] = {}
    for slug, name, kind, cov, services, ver, params, sw, elig, lim, contract, group in PROVIDERS:
        prov = Provider(
            slug=slug,
            name=name,
            industry=kind,
            coverage=cov,
            services=services,
            website=f"https://{slug}.example.test",
            data_class=SYN,
        )
        db.add(prov)
        db.flush()
        cur = "GBP" if kind == "remittance" else "KES"
        prod = Product(
            provider_id=prov.id,
            kind=kind,
            name=f"{name} ({kind.replace('_', ' ')})",
            currency=cur,
            equivalence_group=group,
        )
        db.add(prod)
        db.flush()
        src = _src(db, prov, f"{name} published tariff (synthetic)", f"{slug}/tariff", ver)
        if slug == "pwani":  # an older version to show versioning
            old = {
                "bundles": [
                    {"gb": 3, "price_minor": 300 * K},
                    {"gb": 10, "price_minor": 720 * K},
                    {"gb": 30, "price_minor": 1400 * K},
                    {"gb": 50, "price_minor": 2100 * K},
                ],
                "tax_included": True,
            }
            create_tariff(
                db,
                prod,
                old,
                effective_from=_d("2026-03-01"),
                source=src,
                user=None,
                data_class=SYN,
                one_off_switching_minor=sw["one_off"],
                porting_free=sw["porting"],
                switching_note=sw["note"],
                eligibility=elig,
                limitations=lim,
                record_observations=False,
            )
        create_tariff(
            db,
            prod,
            params,
            effective_from=_d(ver),
            source=src,
            user=None,
            data_class=SYN,
            contract_months=contract,
            early_termination_minor=(200 * K if contract else 0),
            one_off_switching_minor=sw["one_off"],
            porting_free=sw["porting"],
            in_person_required=sw["visit"],
            switching_note=sw["note"],
            eligibility=elig,
            limitations=lim,
            record_observations=False,
        )
        objs[slug] = (prov, prod, src)
    # history (synthetic): monthly observations
    for slug, (metric, label, vals) in HIST.items():
        prov, prod, src = objs[slug]
        for (y, m), v in zip(MONTHS, vals, strict=True):
            db.add(
                PriceObservation(
                    product_id=prod.id,
                    metric=metric,
                    label=label,
                    amount_minor=v * K,
                    unit="minor",
                    currency="KES",
                    observed_on=date(y, m, 1),
                    source_id=src.id,
                    data_class=SYN,
                    note="Synthetic series",
                )
            )
    for slug, vals in REMIT_MARGIN.items():
        prov, prod, src = objs[slug]
        for (y, m), v in zip(MONTHS, vals, strict=True):
            db.add(
                PriceObservation(
                    product_id=prod.id,
                    metric="margin_bp",
                    label="Exchange-rate margin",
                    amount_minor=v,
                    unit="bp",
                    currency="GBP",
                    observed_on=date(y, m, 1),
                    source_id=src.id,
                    data_class=SYN,
                    note="Synthetic series",
                )
            )
    # indicator inputs (synthetic)
    ssrc = Source(
        label="Synthetic subscription shares Q3 2026 (fixture)",
        url="https://stats.example.test/shares-q3-2026",
        retrieved_on=_d("2026-11-15"),
        method="manual",
        licence_note="Synthetic fixture",
        data_class=SYN,
    )
    db.add(ssrc)
    db.flush()

    def ii(
        kind: str,
        industry: str,
        slug: str | None,
        value: int | None,
        unit: str,
        note: str = "",
        period: str = "2026-Q3",
    ) -> None:
        db.add(
            IndicatorInput(
                kind=kind,
                industry=industry,
                period=period,
                provider_id=objs[slug][0].id if slug else None,
                value=value,
                unit=unit,
                note=note,
                source_id=ssrc.id,
                data_class=SYN,
            )
        )

    for slug, v in [("kamau", 5800), ("pwani", 3300), ("savanna", 900)]:
        ii("share_bp", "data_bundle", slug, v, "basis points")
    for slug, v in [("pesapoa", 7000), ("haraka", 2200), ("dukapay", 800)]:
        ii("share_bp", "momo", slug, v, "basis points")
    for slug, c, cust in [("kamau", 840, 26000), ("pwani", 910, 14000), ("savanna", 150, 3900)]:
        ii("complaints", "data_bundle", slug, c, "complaints")
        ii("customers", "data_bundle", slug, cust, "thousand customers")
    for slug, v in [("kamau", 96), ("pwani", 88), ("savanna", 41)]:
        ii("availability", "data_bundle", slug, v, "% of population covered (provider-stated)")
    ii(
        "entry_barrier",
        "data_bundle",
        None,
        None,
        "",
        "Network licence and spectrum assignment are required to operate a mobile network (illustrative synthetic entry).",
        "2026",
    )
    if demo_users:
        for role in ("consumer", "contributor", "editor", "researcher", "developer", "admin"):
            db.add(
                User(
                    email=f"{role}@fairmarket.example.test",
                    display=role.title(),
                    role=role,
                    password_hash=hash_password(DEMO_PASSWORD),
                    totp_secret=DEMO_TOTP_SECRET if role in ("editor", "admin") else None,
                    totp_enabled=role in ("editor", "admin"),
                )
            )
    db.commit()


def main() -> None:  # pragma: no cover
    from app.db import SessionLocal
    from app.main import migrate

    migrate()
    with SessionLocal() as db:
        seed(db, demo_users="--demo-users" in sys.argv)
    print("seeded")


if __name__ == "__main__":  # pragma: no cover
    main()
