"""Depreciation v1: the largest ownership cost the TCO engine did not cover.

Owner decision D3 (2026-12-02): v1 uses either a resale value the user supplies,
or a transparent default curve labelled as an assumption. Nothing here is
market-verified, and every result says so.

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


def residual_value(acquisition_price_eur, years, powertrain, *, resale_value_eur=None, curves=None):
    """Residual value after ``years`` whole years and the resulting depreciation.

    With ``resale_value_eur`` the user's figure is used as given (it may not
    exceed the acquisition price). Otherwise the default assumption curve for
    the powertrain is applied.
    """
    price = _cents(acquisition_price_eur, "acquisition_price_eur")
    if price <= 0:
        raise DepreciationError("acquisition_price_eur must be positive")
    if resale_value_eur is not None:
        _years(years, 100)
        resale = _cents(resale_value_eur, "resale_value_eur")
        if resale > price:
            raise DepreciationError("resale_value_eur exceeds acquisition_price_eur; check the inputs")
        return {
            "method": "user_resale", "label": LABEL_USER, "curve_set_id": None, "curve": None,
            "years": years, "acquisition_price_eur": _eur(price),
            "residual_value_eur": _eur(resale), "depreciation_eur": _eur(price - resale),
            "residual_pct": round(resale / price * 100, 2), "confidence": "user_supplied",
        }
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


def ownership_cost(tco_result, *, years, acquisition_price_eur, acquisition_includes_one_off_taxes,
                   resale_value_eur=None, curves=None):
    """Add depreciation to a ``calculate_tco`` result without changing it.

    ``acquisition_includes_one_off_taxes`` must be stated explicitly. When the
    price already includes the one-off registration tax (NoVA in Austria), that
    tax is lost through depreciation and is removed from the running costs so
    it is not counted twice.
    """
    if not isinstance(tco_result, dict):
        raise DepreciationError("tco_result must be a calculate_tco result")
    if not isinstance(acquisition_includes_one_off_taxes, bool):
        raise DepreciationError("acquisition_includes_one_off_taxes must be stated as true or false")
    country_pack = tco_result.get("country_pack")
    if (not isinstance(country_pack, str) or not country_pack.startswith("AT@")
            or not country_pack[3:].strip() or tco_result.get("currency") != "EUR"):
        raise DepreciationError("ownership_cost requires an AT/EUR TCO result")
    _years(years, 100)
    inputs = tco_result.get("inputs")
    horizon = inputs.get("years") if isinstance(inputs, dict) else None
    if isinstance(horizon, bool) or not isinstance(horizon, int) or horizon != years:
        raise DepreciationError("years does not match the horizon used for tco_result")
    total = _cents(tco_result.get("total_5y_eur"), "tco_result.total_5y_eur")
    one_off = _cents(tco_result.get("nova_eur"), "tco_result.nova_eur")
    if one_off > total:
        raise DepreciationError("tco_result.nova_eur exceeds tco_result.total_5y_eur")
    dep = residual_value(acquisition_price_eur, years, tco_result.get("powertrain"),
                         resale_value_eur=resale_value_eur, curves=curves)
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
        "running_costs_eur": _eur(running),
        "total_ownership_cost_eur": _eur(ownership),
        "monthly_ownership_cost_eur": _eur(monthly_ownership),
        "ownership_label": dep["label"],
    }
