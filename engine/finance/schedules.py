"""Cash purchase, annuity/balloon loan and lease cash flows (#284 TREASURY).

Sign convention: a flow's ``amount_cents`` is positive when money leaves the
customer and negative when it comes back (resale proceeds, deposit refund).
Month 0 is the acquisition date; month ``h`` is the horizon.

Rounding (documented once, applied once): every cash amount is computed from
exact rational inputs and rounded half-even to whole cents a single time, at
the point it is created. The loan balance is carried in integer cents, each
month's interest is ``round_half_even(balance * monthly_rate)``, and the final
instalment absorbs all accumulated rounding so the balance closes at exactly
the balloon (or zero). No later step re-rounds a rounded figure.

Totals:
- ``cash_flow_cents``: net sum of all dated flows inside the horizon, plus
  ``operating_cents`` when supplied.
- ``economic_cost_cents``: depreciation (price minus resale, ownership only)
  + interest + fees + lease charges + opportunity cost + ``operating_cents``.
  Principal repayments and the balloon are not added again: they are the
  acquisition, already counted in depreciation (#284 "avoid double counting").
  Without opportunity cost the two totals are equal by construction; the
  engine checks that identity and refuses to return otherwise.
- ``opportunity_cost_cents``: sum of flow_t * ((1+i)^(h-t) - 1) at an explicit
  monthly-compounded nominal discount rate ``i`` (0 by default), i.e. what the
  net flows would have earned by the horizon. It prices only the timing of
  each flow and never re-counts its amount: the interest component is the interest paid,
  and this figure is the forgone return on paying it (and every other flow)
  before the horizon. The two measure different things, so neither is counted
  twice. With a zero discount rate the opportunity cost is zero.
"""
from __future__ import annotations

from fractions import Fraction
from typing import Any

from .apr import CONVENTION, effective_annual_rate_bp
from .money import MAX_MONTHS, MAX_RATE_BP, check_cents, check_int, monthly_rate, round_half_even

LABELS = ("SYNTHETIC", "ILLUSTRATIVE — NOT A BINDING QUOTATION")
MAX_KM = 10_000_000


class FinanceError(ValueError):
    """The offer cannot be modelled; nothing is returned."""


def _flow(month: int, kind: str, amount: int) -> dict[str, Any]:
    return {"month": month, "kind": kind, "amount_cents": amount}


def _opportunity_cost(flows: list[dict[str, Any]], horizon: int, discount_rate_bp: int) -> int:
    if discount_rate_bp == 0:
        return 0
    growth = 1 + monthly_rate(discount_rate_bp)
    exact = sum((Fraction(f["amount_cents"]) * (growth ** (horizon - f["month"]) - 1)
                 for f in flows), Fraction(0))
    return round_half_even(exact)


def _annual(flows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    years: dict[int, int] = {}
    for f in flows:
        year = 0 if f["month"] == 0 else (f["month"] - 1) // 12 + 1
        years[year] = years.get(year, 0) + f["amount_cents"]
    return [{"year": y, "net_cents": years[y]} for y in sorted(years)]


def _finish(acquisition: str, flows: list[dict[str, Any]], components: dict[str, int], *,
            horizon: int, discount_rate_bp: int, operating_cents: int,
            residual: dict[str, int | None], schedule: list[dict[str, Any]] | None = None,
            apr_bp: int | None = None) -> dict[str, Any]:
    flows = sorted((f for f in flows if f["amount_cents"]), key=lambda f: (f["month"], f["kind"]))
    if any(f["month"] > horizon for f in flows):
        raise FinanceError("a cash flow falls after the horizon")
    net = sum(f["amount_cents"] for f in flows)
    economic_core = sum(components.values())
    if net != economic_core:  # principal or balloon counted twice, or a flow missed
        raise FinanceError("cash-flow/economic-cost identity broken")
    opportunity = _opportunity_cost(flows, horizon, discount_rate_bp)
    components = dict(components, opportunity_cost=opportunity, operating=operating_cents)
    components = {k: v for k, v in components.items() if v != 0}
    return {
        "acquisition": acquisition,
        "labels": list(LABELS),
        "horizon_months": horizon,
        "flows": flows,
        "annual": _annual(flows),
        "schedule": schedule or [],
        "components": components,
        "totals": {
            "cash_flow_cents": net + operating_cents,
            "economic_cost_cents": economic_core + opportunity + operating_cents,
        },
        "residual": residual,
        "effective_rate_bp": apr_bp,
        "effective_rate_convention": CONVENTION if apr_bp is not None else None,
        "discount_rate_bp": discount_rate_bp,
    }


def _common(horizon_months: int, discount_rate_bp: int, operating_cents: int) -> None:
    check_int("horizon_months", horizon_months, 1, MAX_MONTHS)
    check_int("discount_rate_bp", discount_rate_bp, 0, MAX_RATE_BP)
    check_cents("operating_cents", operating_cents)


def _residual(resale: int, low: int | None, high: int | None) -> dict[str, int | None]:
    for name, v in (("resale_low_cents", low), ("resale_high_cents", high)):
        if v is not None:
            check_cents(name, v)
    if low is not None and high is not None and low > high:
        raise FinanceError("resale range is inverted")
    if (low is not None and resale < low) or (high is not None and resale > high):
        raise FinanceError("resale value lies outside its range")
    return {"value_cents": resale, "low_cents": low, "high_cents": high}


def cash_purchase(*, cash_price_cents: int, resale_cents: int, horizon_months: int,
                  fees_cents: int = 0, discount_rate_bp: int = 0, operating_cents: int = 0,
                  resale_low_cents: int | None = None,
                  resale_high_cents: int | None = None) -> dict[str, Any]:
    """Pay in full at month 0, sell at the horizon."""
    _common(horizon_months, discount_rate_bp, operating_cents)
    price = check_cents("cash_price_cents", cash_price_cents)
    resale = check_cents("resale_cents", resale_cents)
    fees = check_cents("fees_cents", fees_cents)
    flows = [_flow(0, "cash_price", price), _flow(0, "fees", fees),
             _flow(horizon_months, "resale", -resale)]
    return _finish("cash", flows, {"depreciation": price - resale, "fees": fees},
                   horizon=horizon_months, discount_rate_bp=discount_rate_bp,
                   operating_cents=operating_cents,
                   residual=_residual(resale, resale_low_cents, resale_high_cents))


def annuity_payment(principal: int, rate: Fraction, months: int, balloon: int = 0) -> int:
    """Level instalment, rounded half-even once. ``balloon`` stays owed after ``months``."""
    if rate == 0:
        return round_half_even(Fraction(principal - balloon, months))
    v_n = (1 + rate) ** -months
    return round_half_even((principal - balloon * v_n) * rate / (1 - v_n))


def loan(*, cash_price_cents: int, down_payment_cents: int, nominal_rate_bp: int, term_months: int,
         horizon_months: int, resale_cents: int, balloon_cents: int = 0, upfront_fees_cents: int = 0,
         monthly_fee_cents: int = 0, discount_rate_bp: int = 0, operating_cents: int = 0,
         resale_low_cents: int | None = None,
         resale_high_cents: int | None = None) -> dict[str, Any]:
    """Annuity loan paid in arrears, with an optional balloon due with the last instalment.

    If the horizon ends before the term, the outstanding balance is settled at
    the horizon (explicit ``settlement`` flow). The vehicle is sold at the horizon.
    """
    _common(horizon_months, discount_rate_bp, operating_cents)
    price = check_cents("cash_price_cents", cash_price_cents)
    down = check_cents("down_payment_cents", down_payment_cents)
    resale = check_cents("resale_cents", resale_cents)
    balloon = check_cents("balloon_cents", balloon_cents)
    upfront = check_cents("upfront_fees_cents", upfront_fees_cents)
    monthly_fee = check_cents("monthly_fee_cents", monthly_fee_cents)
    check_int("nominal_rate_bp", nominal_rate_bp, 0, MAX_RATE_BP)
    term = check_int("term_months", term_months, 1, MAX_MONTHS)
    principal = price - down
    if principal <= 0:
        raise FinanceError("nothing is financed: use cash_purchase")
    if balloon >= principal:
        raise FinanceError("balloon must be below the financed principal")
    rate = monthly_rate(nominal_rate_bp)
    payment = annuity_payment(principal, rate, term, balloon)
    if payment <= 0:
        raise FinanceError("instalment would not be positive")

    flows = [_flow(0, "down_payment", down), _flow(0, "fees", upfront)]
    schedule: list[dict[str, Any]] = []
    balance, interest_total, fees_total = principal, 0, upfront
    for month in range(1, min(term, horizon_months) + 1):
        interest = round_half_even(balance * rate)
        if month == term:  # final instalment absorbs the rounding
            principal_part = balance - balloon
        else:
            # A 1-cent rounding drift can overshoot the balloon before the term:
            # cap the principal so the balance never drops below the balloon.
            principal_part = min(payment - interest, balance - balloon)
        if principal_part < 0:
            raise FinanceError("instalment does not amortise the loan (negative amortisation)")
        due = interest + principal_part
        balance -= principal_part
        interest_total += interest
        flows += [_flow(month, "instalment", due), _flow(month, "fees", monthly_fee)]
        fees_total += monthly_fee
        row = {"month": month, "payment_cents": due, "interest_cents": interest,
               "principal_cents": principal_part, "balance_cents": balance}
        if month == term and balloon:
            flows.append(_flow(month, "balloon", balloon))
            row["balloon_cents"] = balloon
            balance = 0
        schedule.append(row)
    if balance:  # horizon before term: settle what is still owed
        flows.append(_flow(horizon_months, "settlement", balance))
        schedule[-1]["settlement_cents"] = balance
    flows.append(_flow(horizon_months, "resale", -resale))

    borrower: dict[int, int] = {0: principal - upfront}
    for f in flows:
        if f["month"] > 0 and f["kind"] in ("instalment", "balloon", "settlement", "fees"):
            borrower[f["month"]] = borrower.get(f["month"], 0) - f["amount_cents"]
    apr = effective_annual_rate_bp(borrower)
    components = {"depreciation": price - resale, "interest": interest_total, "fees": fees_total}
    return _finish("balloon" if balloon else "loan", flows, components, horizon=horizon_months,
                   discount_rate_bp=discount_rate_bp, operating_cents=operating_cents,
                   residual=_residual(resale, resale_low_cents, resale_high_cents),
                   schedule=schedule, apr_bp=apr)


def lease(*, down_payment_cents: int, monthly_rental_cents: int, term_months: int,
          horizon_months: int, nonrefundable_fees_cents: int = 0, refundable_deposit_cents: int = 0,
          km_allowance: int = 0, km_driven: int = 0, excess_km_charge_per_km_cents: int = 0,
          wear_charge_cents: int = 0, payment_timing: str = "advance",
          ownership_transfers: bool = False, purchase_option_cents: int = 0,
          resale_cents: int | None = None, discount_rate_bp: int = 0, operating_cents: int = 0,
          resale_low_cents: int | None = None,
          resale_high_cents: int | None = None) -> dict[str, Any]:
    """Operating lease, or finance lease when ownership transfers at the end.

    Cost = down payment + rentals + non-refundable fees + expected excess-km and
    wear charges, with the refundable deposit paid and refunded (net zero).
    No resale unless ownership transfers; then the purchase option is paid at
    the end and the resale comes back at the horizon.
    """
    _common(horizon_months, discount_rate_bp, operating_cents)
    term = check_int("term_months", term_months, 1, MAX_MONTHS)
    if horizon_months != term:
        raise FinanceError("lease horizon must equal the lease term (early exit is not modelled)")
    if payment_timing not in ("advance", "arrears"):
        raise FinanceError("payment_timing must be advance or arrears")
    down = check_cents("down_payment_cents", down_payment_cents)
    rental = check_cents("monthly_rental_cents", monthly_rental_cents)
    fees = check_cents("nonrefundable_fees_cents", nonrefundable_fees_cents)
    deposit = check_cents("refundable_deposit_cents", refundable_deposit_cents)
    wear = check_cents("wear_charge_cents", wear_charge_cents)
    excess_rate = check_cents("excess_km_charge_per_km_cents", excess_km_charge_per_km_cents)
    allowance = check_int("km_allowance", km_allowance, 0, MAX_KM)
    driven = check_int("km_driven", km_driven, 0, MAX_KM)
    option = check_cents("purchase_option_cents", purchase_option_cents)
    if not isinstance(ownership_transfers, bool):
        raise TypeError("ownership_transfers must be a boolean")
    if not ownership_transfers and (resale_cents is not None or option
                                    or resale_low_cents is not None or resale_high_cents is not None):
        raise FinanceError("no resale or purchase option unless ownership transfers")
    if ownership_transfers and resale_cents is None:
        raise FinanceError("a finance lease needs an explicit resale value at the horizon")

    excess = max(0, driven - allowance) * excess_rate
    first = 0 if payment_timing == "advance" else 1
    flows = [_flow(m, "rental", rental) for m in range(first, first + term)]
    flows += [_flow(0, "down_payment", down), _flow(0, "fees", fees), _flow(0, "deposit", deposit),
              _flow(term, "deposit_refund", -deposit), _flow(term, "excess_km", excess),
              _flow(term, "wear", wear)]
    components = {"down_payment": down, "rentals": rental * term, "fees": fees,
                  "excess_km": excess, "wear": wear}
    residual: dict[str, int | None] = {"value_cents": None, "low_cents": None, "high_cents": None}
    acquisition = "operating_lease"
    if ownership_transfers:
        resale = check_cents("resale_cents", resale_cents)
        flows += [_flow(term, "purchase_option", option), _flow(term, "resale", -resale)]
        components["purchase_option_less_resale"] = option - resale
        residual = _residual(resale, resale_low_cents, resale_high_cents)
        acquisition = "finance_lease"
    return _finish(acquisition, flows, components, horizon=horizon_months,
                   discount_rate_bp=discount_rate_bp, operating_cents=operating_cents,
                   residual=residual)
