"""Adapter from the canonical energy payload to PRESSROOM (#288) integer-cent conventions.

Pure exact conversion of already-final decimal strings (x100, must be an integer
cent amount); no figure is derived here. Proposed as the PRESSROOM-D energy block.
"""
from __future__ import annotations

from decimal import Decimal
from typing import Any, Mapping

_MONEY_FIELDS = ("total",)


def cents(text: str) -> int:
    d = Decimal(text) * 100
    if d != d.to_integral_value():
        raise ValueError(f"not a whole number of cents: {text}")
    return int(d)


def energy_block(payload: Mapping[str, Any]) -> dict:
    from .report import _check  # integrity must hold before any export
    _check(payload)
    return {
        "currency": payload["currency"],
        "report_status": payload["report_status"],
        "canonical_sha256": payload["integrity"]["sha256"],
        "monthly_total_cents": [cents(r["total"]) for r in payload["monthly_energy_expenditure"]],
        "annual_total_cents": cents(payload["annual_energy_expenditure"]["total"]),
        "annual_components_cents": {k: cents(v) for k, v in payload["annual_energy_expenditure"]["components"].items()},
        "seasonal_cost_cents": {k: cents(v["cost"]) for k, v in payload["seasonal_consumption"].items()},
        "strategy_annual_cents": {s["strategy_id"]: cents(s["annual_total"]) for s in payload["charging_strategy_comparison"]},
        "electricity_sensitivity_cents": {s["price_change"]: cents(s["annual_total"]) for s in payload["electricity_price_sensitivity"]},
        "fuel_sensitivity_cents": {s["price_change"]: cents(s["annual_fuel_cost"]) for s in payload["fuel_price_sensitivity"]},
        "break_even_price_per_kwh": (payload["break_even_electricity_price"] or {}).get("price_per_kwh"),
        "break_even_status": (payload["break_even_electricity_price"] or {}).get("status"),
        "source_completeness": payload["source_completeness"],
        "attribution": payload["attribution"],
    }
