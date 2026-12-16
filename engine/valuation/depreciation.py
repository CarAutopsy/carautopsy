"""Depreciation v1: the largest ownership cost the TCO engine did not cover.

Owner decision D3 (2026-12-02): v1 uses either a resale value the user supplies,
or a transparent default curve labelled as an assumption. Nothing here is
market-verified, and every result says so.

Ownership support (DACH-011): ``ownership_cost`` accepts AT/EUR and DE/EUR
``calculate_tco`` results. Austrian behaviour (validation, default curve,
NoVA handling) is unchanged. For DE, the default assumption curves are not
established for Germany and are never silently reused: a DE calculation
without an explicit ``resale_value_eur`` fails closed with
``RESIDUAL_VALUE_REQUIRED`` unless the curve set explicitly declares DE in
``applicable_markets``. Explicitly supplied resale values may be a genuine
customer input or a clearly labelled hypothetical sensitivity scenario
(``hypothetical_scenario=True``); neither is a market forecast. The bare
acquisition amount carries no provenance in this API, so callers must supply
a price for the result's own market (DE: German-market evidence or an
explicit customer input, never a transferred AT price); when
``acquisition_market`` is attested it is validated against the pack market
and cross-market references are refused.

Money is handled in integer cents with half-up rounding. Inputs must be finite,
non-negative numbers no greater than EUR 10 trillion.
"""
from decimal import Context, Decimal, InvalidOperation, ROUND_HALF_UP, localcontext
import math
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CURVES = ROOT / "data" / "valuation" / "default_depreciation_curves.yaml"

LABEL_USER = "USER ASSUMPTION — NOT VERIFIED"
LABEL_DEFAULT = "DEFAULT CURVE ASSUMPTION — NOT VERIFIED; no market source"
LABEL_HYPOTHETICAL = ("HYPOTHETICAL SCENARIO ASSUMPTION — NOT VERIFIED; "
                      "not a market forecast or observed residual value")
SUPPORTED_OWNERSHIP_MARKETS = ("AT", "DE")

# Keep adjacent cent amounts distinct in the public float-valued EUR fields.
MAX_EUR = 10_000_000_000_000
_MONEY_CONTEXT = Context(prec=28, rounding=ROUND_HALF_UP)


class DepreciationError(ValueError):
    pass


def _cents(value, label):
    if value is None or isinstance(value, bool) or not isinstance(value, (int, float, Decimal, str)):
        raise DepreciationError(f"{label} must be a number")
    try:
        d = Decimal(str(value).strip()) if isinstance(value, (float, str)) else Decimal(value)
    except InvalidOperation:
        raise DepreciationError(f"{label} must be a number") from None
    if not d.is_finite():
        raise DepreciationError(f"{label} must be finite")
    if d < 0:
        raise DepreciationError(f"{label} must be non-negative")
    if d > MAX_EUR:
        raise DepreciationError(f"{label} exceeds the maximum of EUR {MAX_EUR:,}")
    with localcontext(_MONEY_CONTEXT):
        return int(d.quantize(Decimal("0.01")) * 100)


def _eur(cents):
    return cents / 100


def _fraction(value, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise DepreciationError(f"curve {label} must be a finite number")
    if not 0 <= value < 1:
        raise DepreciationError(f"curve {label} must be in [0, 1)")
    return Decimal(str(value))


def _years(years, max_years):
    if isinstance(years, bool) or not isinstance(years, int) or years < 1:
        raise DepreciationError("years must be a whole number of at least 1")
    if years > max_years:
        raise DepreciationError(f"years must not exceed {max_years}")
    return years


def load_default_curves(path=DEFAULT_CURVES):
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("curves"), dict):
        raise DepreciationError("depreciation curve file has no curves")
    if data.get("verified") is not False and data.get("status") == "ASSUMPTION":
        raise DepreciationError("an ASSUMPTION curve set must declare verified: false")
    for name, curve in data["curves"].items():
        _fraction((curve or {}).get("first_year_loss"), f"{name}.first_year_loss")
        _fraction((curve or {}).get("annual_loss"), f"{name}.annual_loss")
    for powertrain, curve in (data.get("powertrain_map") or {}).items():
        if curve not in data["curves"]:
            raise DepreciationError(f"powertrain {powertrain!r} maps to unknown curve {curve!r}")
    return data


def residual_value(acquisition_price_eur, years, powertrain, *, resale_value_eur=None, curves=None,
                   hypothetical_scenario=False):
    """Residual value after ``years`` whole years and the resulting depreciation.

    With ``resale_value_eur`` the supplied figure is used as given (it may not
    exceed the acquisition price): a customer resale value by default, or a
    clearly labelled hypothetical sensitivity scenario when
    ``hypothetical_scenario=True``. Otherwise the default assumption curve for
    the powertrain is applied.
    """
    if not isinstance(hypothetical_scenario, bool):
        raise DepreciationError("hypothetical_scenario must be stated as true or false")
    price = _cents(acquisition_price_eur, "acquisition_price_eur")
    if price <= 0:
        raise DepreciationError("acquisition_price_eur must be positive")
    if resale_value_eur is not None:
        _years(years, 100)
        resale = _cents(resale_value_eur, "resale_value_eur")
        if resale > price:
            raise DepreciationError("resale_value_eur exceeds acquisition_price_eur; check the inputs")
        if hypothetical_scenario:
            return {
                "method": "user_resale_hypothetical_scenario", "label": LABEL_HYPOTHETICAL,
                "curve_set_id": None, "curve": None,
                "years": years, "acquisition_price_eur": _eur(price),
                "residual_value_eur": _eur(resale), "depreciation_eur": _eur(price - resale),
                "residual_pct": round(resale / price * 100, 2), "confidence": "hypothetical_scenario",
            }
        return {
            "method": "user_resale", "label": LABEL_USER, "curve_set_id": None, "curve": None,
            "years": years, "acquisition_price_eur": _eur(price),
            "residual_value_eur": _eur(resale), "depreciation_eur": _eur(price - resale),
            "residual_pct": round(resale / price * 100, 2), "confidence": "user_supplied",
        }
    if hypothetical_scenario:
        raise DepreciationError(
            "HYPOTHETICAL_SCENARIO_RESALE_REQUIRED: a hypothetical scenario requires "
            "an explicitly supplied resale_value_eur")
    curves = curves if curves is not None else load_default_curves()
    _years(years, int(curves.get("max_years", 15)))
    curve_name = (curves.get("powertrain_map") or {}).get(powertrain)
    if curve_name is None:
        raise DepreciationError(f"no default depreciation curve for powertrain {powertrain!r}")
    curve = curves["curves"][curve_name]
    first = _fraction(curve["first_year_loss"], f"{curve_name}.first_year_loss")
    annual = _fraction(curve["annual_loss"], f"{curve_name}.annual_loss")
    with localcontext(_MONEY_CONTEXT):
        fraction = (1 - first) * (1 - annual) ** (years - 1)
        resale = int((Decimal(price) * fraction).quantize(Decimal("1")))
        residual_pct = float((fraction * 100).quantize(Decimal("0.01")))
    return {
        "method": "default_curve", "label": LABEL_DEFAULT,
        "curve_set_id": curves.get("curve_set_id"), "curve": curve_name,
        "years": years, "acquisition_price_eur": _eur(price),
        "residual_value_eur": _eur(resale), "depreciation_eur": _eur(price - resale),
        "residual_pct": residual_pct,
        "confidence": "low",
    }


def _ownership_market(country_pack, currency):
    """Market (``AT``/``DE``) of a well-formed EUR country-pack label, or refuse."""
    message = "ownership_cost requires an AT/EUR or DE/EUR TCO result"
    if currency != "EUR" or not isinstance(country_pack, str):
        raise DepreciationError(message)
    for market in SUPPORTED_OWNERSHIP_MARKETS:
        prefix = f"{market}@"
        if country_pack.startswith(prefix):
            version = country_pack[len(prefix):]
            if (version and version == version.strip() and "@" not in version
                    and not any(character.isspace() for character in version)):
                return market
            break
    raise DepreciationError(message)


def ownership_cost(tco_result, *, years, acquisition_price_eur, acquisition_includes_one_off_taxes,
                   resale_value_eur=None, curves=None, hypothetical_scenario=False,
                   acquisition_market=None, acquisition_customer_provided=False):
    """Add depreciation to a ``calculate_tco`` result without changing it.

    ``acquisition_includes_one_off_taxes`` must be stated explicitly. When the
    price already includes the one-off tax in the result total (NoVA in
    Austria; the DE pack values its one-off registration tax at EUR 0), that
    tax is lost through depreciation and is removed from the running costs
    exactly once so it is not counted twice. No Austrian NoVA is ever applied
    to a DE result: the amount subtracted, if any, is the result pack's own
    ``nova_eur`` field.

    AT and DE/EUR packs are accepted; unknown, malformed or unsupported packs
    and non-EUR results are refused. The acquisition price must be for the
    result's own market — for DE, German-market evidence or an explicit
    customer input, never a transferred AT price. Provenance of a bare amount
    cannot be proved here, so callers attest it with ``acquisition_market``
    (and/or ``acquisition_customer_provided=True``); a mismatched attestation
    is refused as a cross-market reference.

    Without ``resale_value_eur``, AT uses the existing labelled default curve
    unchanged. DE never silently reuses a curve whose applicability to
    Germany is not established (the curve set must declare DE in
    ``applicable_markets``); otherwise the call fails closed with
    ``RESIDUAL_VALUE_REQUIRED``. A supplied resale is a customer value by
    default, or a labelled hypothetical sensitivity scenario with
    ``hypothetical_scenario=True`` — never a market forecast.
    """
    if not isinstance(tco_result, dict):
        raise DepreciationError("tco_result must be a calculate_tco result")
    if not isinstance(acquisition_includes_one_off_taxes, bool):
        raise DepreciationError("acquisition_includes_one_off_taxes must be stated as true or false")
    if not isinstance(hypothetical_scenario, bool):
        raise DepreciationError("hypothetical_scenario must be stated as true or false")
    if not isinstance(acquisition_customer_provided, bool):
        raise DepreciationError("acquisition_customer_provided must be stated as true or false")
    market = _ownership_market(tco_result.get("country_pack"), tco_result.get("currency"))
    _years(years, 100)
    inputs = tco_result.get("inputs")
    horizon = inputs.get("years") if isinstance(inputs, dict) else None
    if isinstance(horizon, bool) or not isinstance(horizon, int) or horizon != years:
        raise DepreciationError("years does not match the horizon used for tco_result")
    if acquisition_market is not None:
        if (not isinstance(acquisition_market, str)
                or acquisition_market.strip().upper() not in SUPPORTED_OWNERSHIP_MARKETS):
            raise DepreciationError("acquisition_market must be AT or DE")
        if acquisition_market.strip().upper() != market:
            raise DepreciationError(
                "cross-market acquisition reference refused: acquisition_market="
                f"{acquisition_market.strip().upper()} does not match the {market}/EUR "
                "tco_result market; a price from another market must never be transferred")
    total = _cents(tco_result.get("total_5y_eur"), "tco_result.total_5y_eur")
    one_off = _cents(tco_result.get("nova_eur"), "tco_result.nova_eur")
    if one_off > total:
        raise DepreciationError("tco_result.nova_eur exceeds tco_result.total_5y_eur")
    dep_curves = curves
    if market == "DE" and resale_value_eur is None:
        curve_set = curves if curves is not None else load_default_curves()
        applicable = curve_set.get("applicable_markets") if isinstance(curve_set, dict) else None
        if not (isinstance(applicable, (list, tuple)) and "DE" in applicable):
            raise DepreciationError(
                "RESIDUAL_VALUE_REQUIRED: DE ownership requires an explicitly supplied "
                "resale_value_eur (customer value or labelled hypothetical scenario) or "
                "a depreciation curve set established for Germany "
                "(applicable_markets includes DE); the default assumption curves are "
                "not established for DE and are not reused silently")
        dep_curves = curve_set
    dep = residual_value(acquisition_price_eur, years, tco_result.get("powertrain"),
                         resale_value_eur=resale_value_eur, curves=dep_curves,
                         hypothetical_scenario=hypothetical_scenario)
    running = total - one_off if acquisition_includes_one_off_taxes else total
    depreciation = _cents(dep["depreciation_eur"], "depreciation_eur")
    ownership = running + depreciation
    if ownership > MAX_EUR * 100:
        raise DepreciationError(f"total_ownership_cost_eur exceeds the maximum of EUR {MAX_EUR:,}")
    months = years * 12
    monthly_ownership = (ownership + months // 2) // months
    return {
        **tco_result,
        "depreciation": dep,
        "acquisition_includes_one_off_taxes": acquisition_includes_one_off_taxes,
        "ownership_country": market,
        "hypothetical_scenario": bool(hypothetical_scenario),
        "running_costs_eur": _eur(running),
        "total_ownership_cost_eur": _eur(ownership),
        "monthly_ownership_cost_eur": _eur(monthly_ownership),
        "ownership_label": dep["label"],
    }
