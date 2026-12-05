"""Exact money helpers: integer cents, rational intermediates, half-even rounding."""
from __future__ import annotations

from fractions import Fraction

MAX_CENTS = 10 ** 13  # 100 billion units of currency; bounds every money input
MAX_RATE_BP = 100_000  # 1000 % nominal per year
MAX_MONTHS = 600


def round_half_even(value: Fraction | int) -> int:
    """Round an exact rational amount of cents to an integer, ties to even."""
    value = Fraction(value)
    floor = value.numerator // value.denominator
    rest = value - floor
    if rest > Fraction(1, 2) or (rest == Fraction(1, 2) and floor % 2 == 1):
        return floor + 1
    return floor


def monthly_rate(annual_bp: int) -> Fraction:
    """Nominal annual rate in basis points -> exact monthly periodic rate."""
    return Fraction(annual_bp, 10_000 * 12)


def check_cents(name: str, value: object, *, allow_negative: bool = False) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be integer cents, got {type(value).__name__}")
    if abs(value) > MAX_CENTS or (value < 0 and not allow_negative):
        raise ValueError(f"{name} out of range")
    return value


def check_int(name: str, value: object, low: int, high: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an integer")
    if not low <= value <= high:
        raise ValueError(f"{name} must be between {low} and {high}")
    return value
