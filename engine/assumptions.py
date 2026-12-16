"""Arithmetic on customer assumptions. Browsers send raw inputs; only this runs the sums."""
from __future__ import annotations

import math
from typing import Any

CHARGING_LOCATIONS = ("home", "workplace", "public")


def _number(value: Any, name: str) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be a number") from exc
    if isinstance(value, bool) or not math.isfinite(number) or number < 0:
        raise ValueError(f"{name} must be zero or more")
    return number


def weighted_tariff(charging: Any) -> float:
    shares = (charging or {}).get("shares") or {}
    rates = (charging or {}).get("rates") or {}
    total = tariff = 0.0
    for location in CHARGING_LOCATIONS:
        share = _number(shares.get(location), f"{location} charging share")
        rate = _number(rates.get(location), f"{location} charging rate")
        if share > 100 or rate <= 0:
            raise ValueError(f"{location} charging share or rate is out of range")
        total += share
        tariff += share / 100 * rate
    if abs(total - 100) > 0.01:
        raise ValueError("charging shares must sum to 100 percent")
    return round(tariff, 6)


def apply_assumptions(payload: dict[str, Any]) -> dict[str, Any]:
    out = dict(payload)
    if out.get("charging") is not None:
        out["electricity_tariff"] = weighted_tariff(out["charging"])
    if out.get("apr_pct") is not None:
        out["nominal_rate_bp"] = round(_number(out["apr_pct"], "apr_pct") * 100)
    if out.get("km_allowance_annual") is not None:
        years = int(out["years"])
        out["km_allowance"] = int(_number(out["km_allowance_annual"], "km_allowance_annual")) * years
        out["km_driven"] = int(out["annual_km"]) * years
    return out


def resale_from_percent(price_cents: int, residual_pct: Any) -> int:
    percent = _number(residual_pct, "residual_pct")
    if percent > 100:
        raise ValueError("residual_pct must not exceed 100")
    return round(price_cents * percent / 100)


def display_costs(operating_eur: Any, finance: dict[str, Any] | None, annual_km: Any, years: Any) -> dict[str, Any]:
    """Every figure a client shows for one vehicle, in euros; missing stays None."""
    months = int(years) * 12
    km = int(annual_km) * int(years)
    finance = finance or {}
    totals = finance.get("totals") or {}
    parts = finance.get("components") or {}

    def euros(cents: Any):
        return None if cents is None else cents / 100

    def per(total: Any, divisor: int):
        return None if total is None or divisor <= 0 else round(total / divisor, 2)

    complete = euros(totals.get("economic_cost_cents"))
    depreciation = euros(parts.get("depreciation"))
    rate = finance.get("effective_rate_bp")
    return {
        "operatingTotalEur": operating_eur,
        "completeTotalEur": complete,
        "cashFlowTotalEur": euros(totals.get("cash_flow_cents")),
        "depreciationEur": depreciation,
        "interestEur": euros(parts.get("interest")),
        "feesEur": euros(parts.get("fees")),
        "financingEur": None if complete is None or operating_eur is None
        else round(complete - operating_eur - (depreciation or 0), 2),
        "opportunityCostEur": euros(parts.get("opportunity_cost")),
        "monthlyEur": per(complete, months),
        "annualEur": per(complete, int(years)),
        "eurPerKm": per(complete, km),
        "operatingMonthlyEur": per(operating_eur, months),
        "operatingEurPerKm": per(operating_eur, km),
        "horizonMonths": months,
        "horizonKm": km,
        "acquisition": finance.get("acquisition"),
        "effectiveAprPct": rate / 100 if isinstance(rate, (int, float)) else None,
    }
