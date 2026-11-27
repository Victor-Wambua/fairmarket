"""Golden tests: every expected value below was computed by hand (see comments), not by running the code."""

from datetime import date
from decimal import Decimal

import pytest

from app.calc import indicators as ind
from app.calc.engine import (
    METHOD_VERSION,
    TariffView,
    compare,
    parse_usage,
    recommend,
    stale_info,
    validate_params,
)
from app.calc.money import bp_of, ceil_div, fmt, mul_div_round
from app.seed import PROVIDERS

K = 100
AS_OF = date(2026, 11, 27)


def views(kind, group=None):
    out = []
    for i, (slug, name, k, _cov, _svc, ver, params, sw, _el, _li, contract, grp) in enumerate(PROVIDERS):
        if k != kind or (group and grp != group):
            continue
        out.append(
            TariffView(
                tariff_id=i + 1,
                version=1,
                product_id=i + 1,
                product_name=name,
                provider_slug=slug,
                provider_name=name,
                kind=k,
                currency="GBP" if k == "remittance" else "KES",
                params=params,
                contract_months=contract,
                early_termination_minor=200 * K if contract else 0,
                one_off_switching_minor=sw["one_off"],
                last_checked=date.fromisoformat(ver),
            )
        )
    return out


def totals(kind, raw=None):
    u, err = parse_usage(kind, raw or {})
    assert not err
    cmp = compare(views(kind), u, AS_OF, 60)
    return {r["t"].provider_slug: r["monthly_minor"] for r in cmp["rows"]}, cmp


def test_money_rounding():
    assert mul_div_round(1, 1, 2) == 1  # 0.5 rounds half up
    assert mul_div_round(1, 1, 3) == 0
    assert bp_of(33800, 2000) == 6760
    assert ceil_div(100000, 24000) == 5
    assert fmt(135000) == "KES 1,350.00" and fmt(-5) == "-KES 0.05"
    with pytest.raises(ValueError):
        mul_div_round(1, 1, 0)


def test_data_bundles_12gb():
    # kamau: ceil(12/5)=3 x 450 = 1350 | ceil(12/10)=2 x 800 = 1600 | 1 x 1500 -> 1350 KES, tax included.
    # pwani: 4 x 300 = 1200 | 2 x 760 = 1520 | 1 x 1500 -> 1200, tax included.
    # savanna: 2 x 600 = 1200 | 1 x 1200 (tie, fewer bundles wins) -> 1200 + 15% excise 180 = 1380.
    t, cmp = totals("data_bundle", {"gb": "12"})
    assert t == {"pwani": 120000, "kamau": 135000, "savanna": 138000}
    assert [r["t"].provider_slug for r in cmp["rows"]] == ["pwani", "kamau", "savanna"]
    sav = next(r for r in cmp["rows"] if r["t"].provider_slug == "savanna")
    assert [ln.amount_minor for ln in sav["calc"].lines] == [120000, 18000]


def test_data_bundle_tax_rate_is_an_assumption():
    t, _ = totals("data_bundle", {"gb": "12", "tax_bp": "0"})
    assert t["savanna"] == 120000


def test_mobile_money_defaults():
    # 8 sends of KES 1,000, 4 withdrawals of KES 5,000, 10 menu sessions, excise 20% on fees.
    # pesapoa: 8x11=88 + 4x60=240 + 10x1=10 = 338 -> 33800; +20% = 6760 -> 40560
    # haraka:  8x9=72 + 4x65=260 + 10x0.50=5 = 337 -> 33700; +6740 -> 40440
    # dukapay: 8x10=80 + 4x58=232 + 0 = 312 -> 31200; +6240 -> 37440
    t, _ = totals("momo")
    assert t == {"dukapay": 37440, "haraka": 40440, "pesapoa": 40560}


def test_momo_amount_above_top_band_is_flagged():
    _, cmp = totals("momo", {"send_amt": "100000"})
    assert any("above the highest published band" in n for r in cmp["rows"] for n in r["calc"].notes)


def test_bank_defaults():
    # atm_own 3, atm_other 2, transfers 6, sms yes
    # msingi: 300 + 0 + 2x50 + 6x35 + 30 = 640 ; ziwa: 0 + 3x20 + 2x45 + 6x50 + 50 = 500 ; tegemeo: 150 + 30 + 70 + 150 + 0 = 400
    t, _ = totals("bank_account")
    assert t == {"tegemeo": 40000, "ziwa": 50000, "msingi": 64000}
    t2, _ = totals("bank_account", {"sms": "0"})
    assert t2["msingi"] == 61000 and t2["ziwa"] == 45000


def test_remittance_and_recipient_estimate():
    # GBP 200 once: sendkwa 299 fee + 1.2% of 20000 = 240 -> 539p ; vuka 0 + 2.6% = 520 ; mtaani 450 + 0.8% = 160 -> 610
    t, cmp = totals("remittance")
    assert t == {"vuka": 520, "sendkwa": 539, "mtaani": 610}
    sk = next(r for r in cmp["rows"] if r["t"].provider_slug == "sendkwa")
    # net 19701p x 168.40 = 3,317,648.4 -> 3317648 KES minor; margin 1.2% = 39,811.776 -> 39812; arrives 3,277,836
    assert sk["calc"].extra["recipient_kes_minor_per_transfer"] == 3277836


def test_electricity_bands():
    # 60 kWh: fixed 120.00 + 30 x 12 = 360 + 30 x 18 = 540 -> 1020.00
    tv = [v for v in views("electricity")]
    u, _ = parse_usage("electricity", {"kwh": "60"})
    assert compare(tv, u, AS_OF, 60)["rows"][0]["monthly_minor"] == 102000
    u, _ = parse_usage("electricity", {"kwh": "120"})  # 120 + 360 + 70x18=1260 + 20x25=500 = 2240
    assert compare(tv, u, AS_OF, 60)["rows"][0]["monthly_minor"] == 224000


def test_insurance_monthly_equivalent():
    # sum insured 1,000,000 -> band up to 1.5m. salama 12000 + 4% levy 480 = 12480/yr -> /12 = 1040.00. kinga 11000 + 440 = 11440 -> 953.33
    t, _ = totals("insurance")
    assert t == {"kinga": 95333, "salama": 104000}


def test_horizon_view_includes_one_off():
    u, _ = parse_usage("bank_account", {"horizon": "12"})
    cmp = compare(views("bank_account"), u, AS_OF, 60)
    teg = next(r for r in cmp["rows"] if r["t"].provider_slug == "tegemeo")
    assert teg["horizon_minor"] == 40000 * 12 + 100000


def test_switching_payback():
    u, _ = parse_usage("bank_account", {})
    cmp = compare(views("bank_account"), u, AS_OF, 60)
    rec = recommend(cmp, "msingi", u)
    alts = {a["row"]["t"].provider_slug: a for a in rec["alternatives"]}
    # tegemeo: saving 640-400=240.00; one-off 1,000.00 -> ceil(100000/24000)=5 ; ziwa: saving 140.00, no one-off -> immediate
    assert alts["tegemeo"]["saving_minor"] == 24000 and alts["tegemeo"]["payback_months"] == 5
    assert alts["ziwa"]["saving_minor"] == 14000 and alts["ziwa"]["payback_months"] == 0
    assert rec["alternatives"][0]["row"]["t"].provider_slug == "ziwa"  # sorted by payback


def test_switching_with_early_termination_fee():
    u, _ = parse_usage("bank_account", {"months_left": "3"})
    rec = recommend(compare(views("bank_account"), u, AS_OF, 60), "msingi", u)
    alts = {a["row"]["t"].provider_slug: a for a in rec["alternatives"]}
    # msingi has a 12-month contract with KES 200 exit fee: ziwa one-off 20000 -> ceil(20000/14000)=2; tegemeo 120000/24000=5
    assert (
        alts["ziwa"]["payback_months"] == 2
        and alts["tegemeo"]["payback_months"] == 5
        and alts["ziwa"]["exit_fee_minor"] == 20000
    )


def test_no_cheaper_alternative_and_no_current():
    u, _ = parse_usage("bank_account", {})
    cmp = compare(views("bank_account"), u, AS_OF, 60)
    assert recommend(cmp, "tegemeo", u)["alternatives"] == []
    assert recommend(cmp, None, u)["reason"] == "no-current"


def test_exclude_stale_alternatives():
    u, _ = parse_usage("data_bundle", {"gb": "12"})
    cmp = compare(views("data_bundle"), u, AS_OF, 60)
    assert any(a["row"]["t"].provider_slug == "pwani" for a in recommend(cmp, "savanna", u)["alternatives"])
    assert all(
        a["row"]["t"].provider_slug != "pwani"
        for a in recommend(cmp, "savanna", u, exclude_stale=True)["alternatives"]
    )


def test_hhi_hand_computed():
    r = ind.hhi([5800, 3300, 900])  # 58^2 + 33^2 + 9^2 = 3364 + 1089 + 81 = 4534
    assert r["hhi"] == Decimal("4534.0") and r["complete"] and r["equal_share_hhi"] == Decimal("3333.3")
    r = ind.hhi([5000, 3000])  # 2500 + 900 = 3400 listed; remaining 20% in one firm: +400 -> 3800
    assert (
        r["lower_bound"] == Decimal("3400.0") and r["upper_bound"] == Decimal("3800.0") and not r["complete"]
    )
    assert ind.hhi([10000])["hhi"] == Decimal("10000.0")
    assert ind.hhi([2500] * 4)["hhi"] == Decimal("2500.0")
    with pytest.raises(ValueError):
        ind.hhi([6000, 5000])


def test_cov_hand_computed():
    r = ind.dispersion([10, 30])  # mean 20, population sd 10 -> 0.5
    assert r["cov"] == Decimal("0.5000") and r["cov_pct"] == Decimal("50.0")
    r = ind.dispersion([1000, 2000, 3000])  # sd = sqrt(2,000,000/3) = 816.4966 ; /2000 = 0.4082
    assert r["cov"] == Decimal("0.4082") and r["max_over_min"] == Decimal("3.00")
    assert ind.dispersion([5, 5, 5])["cov"] == Decimal("0.0000")
    with pytest.raises(ValueError):
        ind.dispersion([5])


def test_complaints_rate_and_switching_index():
    assert ind.complaints_per_100k(840, 26_000_000) == Decimal("3.23")  # 840 x 100000 / 26,000,000 = 3.2307
    s = ind.switching_index(100000, 40000, 12, False, True)
    # one-off: min(100000, 120000) x 40 x 100 // 120000 = 3333 ; contract 12x30x100//24 = 1500 ; porting 1500 ; visit 1500 -> 78.33
    assert s["score"] == Decimal("78.3") and s["parts"]["one_off"] == 3333
    assert ind.switching_index(0, 40000, 0, True, False)["score"] == Decimal("0.0")


def test_confidence_labels():
    assert ind.confidence(1, 0, False)["level"] == "insufficient"
    assert ind.confidence(5, 0, True)["level"] == "illustrative"
    assert ind.confidence(5, 0, False)["level"] == "high"
    assert ind.confidence(3, 0, False)["level"] == "medium"
    assert ind.confidence(3, 3, False)["level"] == "low"


def test_stale_boundary_is_strictly_more_than_threshold():
    assert stale_info(date(2026, 9, 28), AS_OF, 60) == {"age_days": 60, "stale": False}
    assert stale_info(date(2026, 9, 27), AS_OF, 60) == {"age_days": 61, "stale": True}
    assert stale_info(None, AS_OF, 60)["stale"] is True


def test_reproducibility_same_inputs_same_hash_and_output():
    _, a = totals("data_bundle", {"gb": "12"})
    _, b = totals("data_bundle", {"gb": "12"})
    assert a["stamp"] == b["stamp"] and a["stamp"]["method_version"] == METHOD_VERSION
    assert [r["monthly_minor"] for r in a["rows"]] == [r["monthly_minor"] for r in b["rows"]]
    _, c = totals("data_bundle", {"gb": "13"})
    assert c["stamp"]["inputs_hash"] != a["stamp"]["inputs_hash"]
    u, _ = parse_usage("data_bundle", {"gb": "12"})
    d = compare(
        views("data_bundle"), u, date(2026, 12, 30), 60
    )  # different as-of date changes staleness inputs
    assert d["stamp"]["inputs_hash"] != a["stamp"]["inputs_hash"]


def test_usage_validation():
    _, err = parse_usage("data_bundle", {"gb": "0"})
    assert err and "gb" in err
    _, err = parse_usage("data_bundle", {"gb": "abc"})
    assert err and "gb" in err
    u, err = parse_usage("data_bundle", {"gb": "5", "tax_bp": "16"})
    assert not err and u["tax_bp"] == 1600 and u["horizon"] == 12


def test_param_validation():
    ok, err = validate_params(
        "momo",
        {
            "send": [{"upto_minor": 100, "fee_minor": 0}],
            "withdraw": [{"upto_minor": 100, "fee_minor": 5}],
            "ussd_session_minor": 0,
        },
    )
    assert ok and not err
    _, err = validate_params(
        "momo",
        {
            "send": [{"upto_minor": 200, "fee_minor": 0}, {"upto_minor": 100, "fee_minor": 0}],
            "withdraw": [{"upto_minor": 1, "fee_minor": 0}],
            "ussd_session_minor": 0,
        },
    )
    assert err and "increasing" in err
    _, err = validate_params("data_bundle", {"bundles": []})
    assert err
    _, err = validate_params("nope", {})
    assert err and "Unknown" in err
    _, err = validate_params("electricity", {"fixed_minor": 1, "tiers": [{"upto_kwh": 10, "rate_minor": 1}]})
    assert err and "open-ended" in err
