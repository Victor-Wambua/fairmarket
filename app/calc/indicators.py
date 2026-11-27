"""Competition indicators. Exact arithmetic (Fractions/Decimal); each function documents its formula.

None of these functions label any market or firm; they return numbers, bounds and confidence.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction
from typing import Any


def hhi(shares_bp: list[int]) -> dict[str, Any]:
    """Herfindahl-Hirschman Index on shares in basis points (10000 = 100%).

    HHI = sum(s_i^2) with s_i in percent points = sum(bp_i^2) / 10000, range 0..10000.
    If listed shares sum to less than 100%, the listed-only value is a lower bound and
    the value with the remainder held by one firm is an upper bound.
    """
    if not shares_bp or any(s <= 0 for s in shares_bp):
        raise ValueError("shares must be positive")
    total = sum(shares_bp)
    if total > 10_000:
        raise ValueError("shares sum to more than 100%")
    sq = sum(s * s for s in shares_bp)
    value = Decimal(sq) / Decimal(10_000)
    rem = 10_000 - total
    upper = Decimal(sq + rem * rem) / Decimal(10_000)
    return {
        "hhi": value.quantize(Decimal("0.1"), ROUND_HALF_UP),
        "sum_squares_bp": sq,
        "coverage_bp": total,
        "complete": rem == 0,
        "lower_bound": value.quantize(Decimal("0.1"), ROUND_HALF_UP),
        "upper_bound": upper.quantize(Decimal("0.1"), ROUND_HALF_UP),
        "n_firms": len(shares_bp),
        "equal_share_hhi": (Decimal(10_000) / Decimal(len(shares_bp))).quantize(
            Decimal("0.1"), ROUND_HALF_UP
        ),
    }


def _isqrt_fraction(x: Fraction, digits: int = 12) -> Decimal:
    d = Decimal(x.numerator) / Decimal(x.denominator)
    return d.sqrt()


def dispersion(values_minor: list[int]) -> dict[str, Any]:
    """Coefficient of variation = population standard deviation / mean (all values in one currency)."""
    n = len(values_minor)
    if n < 2:
        raise ValueError("need at least 2 values")
    mean = Fraction(sum(values_minor), n)
    if mean == 0:
        raise ValueError("mean is zero")
    var = sum(((Fraction(v) - mean) ** 2 for v in values_minor), Fraction(0)) / n
    sd = _isqrt_fraction(var)
    cov = sd / (Decimal(mean.numerator) / Decimal(mean.denominator))
    lo, hi = min(values_minor), max(values_minor)
    return {
        "n": n,
        "mean_minor": (Decimal(mean.numerator) / Decimal(mean.denominator)).quantize(
            Decimal("0.01"), ROUND_HALF_UP
        ),
        "sd_minor": sd.quantize(Decimal("0.01"), ROUND_HALF_UP),
        "cov": cov.quantize(Decimal("0.0001"), ROUND_HALF_UP),
        "cov_pct": (cov * 100).quantize(Decimal("0.1"), ROUND_HALF_UP),
        "min_minor": lo,
        "max_minor": hi,
        "max_over_min": (Decimal(hi) / Decimal(lo)).quantize(Decimal("0.01"), ROUND_HALF_UP) if lo else None,
    }


SWITCH_WEIGHTS = {"one_off": 40, "contract": 30, "porting": 15, "in_person": 15}


def switching_index(
    one_off_minor: int, monthly_minor: int, contract_months: int, porting_free: bool, in_person: bool
) -> dict[str, Any]:
    """Editorial 0-100 index; weights in SWITCH_WEIGHTS. Higher = more effort/cost to switch.

    one_off component: min(1, one_off / (3 x monthly)) x 40
    contract component: min(months,24)/24 x 30
    porting 15 if number/account transfer is not free; in-person 15 if a visit is required.
    Points are computed in hundredths with integer arithmetic and rounded half up.
    """
    if monthly_minor > 0:
        cap = 3 * monthly_minor
        one = min(one_off_minor, cap) * SWITCH_WEIGHTS["one_off"] * 100 // cap if cap else 0
    else:
        one = SWITCH_WEIGHTS["one_off"] * 100 if one_off_minor > 0 else 0
    con = min(contract_months, 24) * SWITCH_WEIGHTS["contract"] * 100 // 24
    por = 0 if porting_free else SWITCH_WEIGHTS["porting"] * 100
    inp = SWITCH_WEIGHTS["in_person"] * 100 if in_person else 0
    total_h = one + con + por + inp
    return {
        "score": (Decimal(total_h) / 100).quantize(Decimal("0.1"), ROUND_HALF_UP),
        "parts": {"one_off": one, "contract": con, "porting": por, "in_person": inp},
    }


def complaints_per_100k(complaints: int, customers: int) -> Decimal:
    if customers <= 0 or complaints < 0:
        raise ValueError("invalid inputs")
    return (Decimal(complaints) * Decimal(100_000) / Decimal(customers)).quantize(
        Decimal("0.01"), ROUND_HALF_UP
    )


def confidence(
    n_points: int, n_stale: int, any_synthetic: bool, editorial: bool = False, min_n: int = 3
) -> dict[str, str]:
    """Confidence label. Rules documented in METHODOLOGY.md."""
    if n_points < 2:
        return {"level": "insufficient", "why": "Fewer than 2 data points: no value is computed."}
    if any_synthetic:
        return {
            "level": "illustrative",
            "why": "Built from synthetic demonstration data; not a statement about any real market.",
        }
    if editorial:
        return {
            "level": "medium" if n_stale == 0 else "low",
            "why": "Editorial scoring from published terms.",
        }
    if n_points >= min_n + 1 and n_stale == 0:
        return {"level": "high", "why": f"{n_points} data points, all within the freshness window."}
    if n_points >= min_n and n_stale <= n_points // 3:
        return {"level": "medium", "why": f"{n_points} data points; some may be stale."}
    return {"level": "low", "why": f"Only {n_points} data points or many stale ones."}
