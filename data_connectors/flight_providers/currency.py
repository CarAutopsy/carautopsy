"""Native currency amounts and EUR conversion for flight offers.

Exchange rates are loaded from an offline JSON fixture (no live FX API).
Rates are expressed as EUR per 1 unit of the native currency, e.g.
JPY -> EUR rate of 0.0063 means 1 JPY = 0.0063 EUR.

All amounts are kept as floats for computation; callers should round to
whole minor units (cents) when presenting prices.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

DEFAULT_RATES: dict[str, float] = {
    "EUR": 1.0,
    "USD": 0.92,
    "GBP": 1.13,
    "JPY": 0.0063,
    "KRW": 0.00068,
    "TWD": 0.029,
    "CNY": 0.13,
    "HKD": 0.12,
    "SGD": 0.68,
    "THB": 0.027,
    "AUD": 0.60,
    "CAD": 0.67,
}

RATES_PATH_ENV = "FLIGHT_FX_RATES_PATH"


def load_rates(path: Optional[str] = None) -> dict[str, float]:
    """Load EUR conversion rates from a JSON fixture file.

    The fixture must be a JSON object mapping currency codes to EUR-per-unit
    rates, e.g. {"JPY": 0.0063, "USD": 0.92}.  Missing currencies fall back
    to DEFAULT_RATES.
    """
    rates = dict(DEFAULT_RATES)
    fx_path = path or __import__("os").environ.get(RATES_PATH_ENV)
    if fx_path:
        try:
            with Path(fx_path).open("r", encoding="utf-8") as fh:
                loaded = json.load(fh)
            if isinstance(loaded, dict):
                for code, rate in loaded.items():
                    if isinstance(rate, (int, float)) and rate > 0:
                        rates[str(code).upper()] = float(rate)
        except (OSError, json.JSONDecodeError):
            # Fall back to defaults; callers can check rates for coverage.
            pass
    return rates


def to_eur(amount: float, currency: str, rates: Optional[dict[str, float]] = None) -> Optional[float]:
    """Convert a native-currency amount to EUR.

    Returns None when the currency is unknown and no rate is available.
    Returns None when amount is None or not a number.
    """
    if amount is None:
        return None
    try:
        value = float(amount)
    except (TypeError, ValueError):
        return None
    currency = str(currency).upper()
    rates = rates or load_rates()
    rate = rates.get(currency)
    if rate is None:
        return None
    return value * rate
