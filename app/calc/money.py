"""Integer minor-unit money helpers. No floats in any money path."""

from __future__ import annotations

from decimal import Decimal

CURRENCY_SYMBOL = {"KES": "KES", "GBP": "GBP", "USD": "USD"}


def mul_div_round(a: int, b: int, c: int) -> int:
    """round_half_up(a*b/c) for non-negative ints, exact integer arithmetic."""
    if c <= 0 or a < 0 or b < 0:
        raise ValueError("mul_div_round needs a,b >= 0 and c > 0")
    return (2 * a * b + c) // (2 * c)


def ceil_div(a: int, b: int) -> int:
    if b <= 0:
        raise ValueError("divisor must be positive")
    return -(-a // b)


def bp_of(amount_minor: int, bp: int) -> int:
    """amount * bp/10000, rounded half up."""
    return mul_div_round(amount_minor, bp, 10_000)


def fmt(minor: int, cur: str = "KES") -> str:
    sign = "-" if minor < 0 else ""
    m = abs(minor)
    return f"{sign}{cur} {m // 100:,}.{m % 100:02d}"


def fmt_pct_bp(bp: int) -> str:
    return f"{Decimal(bp) / Decimal(100):.2f}%"
