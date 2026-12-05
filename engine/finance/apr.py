"""Effective annual rate (APR-style) from dated monthly cash flows.

Method: find the monthly rate m with sum(flow_t / (1+m)^t) = 0 by exact
bisection, then annualise as (1+m)^12 - 1 (the EU Consumer Credit Directive
Annex I shape with equal monthly periods). This is ILLUSTRATIVE: #284 allows
an APR only under a jurisdiction-specific validated convention, and none is
validated yet, so the figure is never a disclosed APR and never VERIFIED.
"""
from __future__ import annotations

from decimal import ROUND_HALF_EVEN, Decimal, localcontext

CONVENTION = "EU-CCD-ANNEX-I-SHAPE-EQUAL-MONTHS (not validated for any jurisdiction)"
_PRECISION = 60
_ITERATIONS = 200  # bisection on [0, 1] per month: 2**-200 bracket


def _npv(flows: list[tuple[int, int]], rate: Decimal) -> Decimal:
    factor = Decimal(1) / (1 + rate)
    total, discount, month = Decimal(0), Decimal(1), 0
    for when, amount in flows:
        discount *= factor ** (when - month)
        month = when
        total += amount * discount
    return total


def effective_annual_rate_bp(flows: dict[int, int]) -> int | None:
    """``flows`` maps month -> net cents from the borrower's view (in +, out -).

    Returns basis points (half-even, rounded once), or None when the flows have
    no root in 0..100 % per month (for example nothing borrowed).
    """
    items = sorted((int(m), int(v)) for m, v in flows.items() if v)
    if not items or any(m < 0 for m, _ in items):
        return None
    with localcontext() as ctx:
        ctx.prec = _PRECISION
        if _npv(items, Decimal(0)) == 0:
            return 0
        low, high = Decimal(0), Decimal(1)
        f_low, f_high = _npv(items, low), _npv(items, high)
        if f_low * f_high > 0:
            return None
        for _ in range(_ITERATIONS):
            mid = (low + high) / 2
            f_mid = _npv(items, mid)
            if f_mid == 0:
                low = high = mid
                break
            if (f_mid > 0) == (f_low > 0):
                low, f_low = mid, f_mid
            else:
                high = mid
        monthly = (low + high) / 2
        annual_bp = ((1 + monthly) ** 12 - 1) * 10_000
        return int(annual_bp.quantize(Decimal(1), rounding=ROUND_HALF_EVEN))
