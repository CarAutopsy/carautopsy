"""PRESSROOM finance and leasing engine (stdlib only).

Implements the #284 TREASURY cash-flow and economic-cost rules for cash
purchase, annuity loan (with optional balloon) and lease. Money is integer
cents; every amount is derived from exact rational arithmetic and rounded
half-even exactly once. All output is SYNTHETIC and
"ILLUSTRATIVE — NOT A BINDING QUOTATION": no real offer data exists (S028).
"""
from .money import round_half_even, monthly_rate
from .schedules import FinanceError, cash_purchase, loan, lease
from .apr import effective_annual_rate_bp
from .report import vehicle_from_finance

__all__ = [
    "FinanceError", "cash_purchase", "loan", "lease", "effective_annual_rate_bp",
    "round_half_even", "monthly_rate", "vehicle_from_finance",
]
