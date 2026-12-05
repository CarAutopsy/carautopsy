"""Report-result assembler (PRESSROOM-A).

Wraps an existing ``tco_engine.calculate_tco`` result into the canonical
report-result JSON. It never re-derives engine totals: each float euro value is
converted once with ``Decimal(str(x))`` and the vehicle records
``rounding_source: "engine_float_2dp"`` (#286 rule 3). The decimal migration of
the engine itself belongs to #272.

The assembler does not decide VERIFIED_ANALYSIS. ``finalize`` refuses to emit a
report that ``validate_report`` rejects, so an unverifiable mode cannot leave
this module.
"""
from __future__ import annotations

import copy
from decimal import Decimal, InvalidOperation
from typing import Any

from .validate import (
    IGNITION_MODE,
    content_hash,
    input_hash,
    per_100km_cents,
    report_id_for,
    validate_report,
)

SCHEMA_VERSION = "pressroom-report-result/1"

# calculate_tco keys -> report component names. Only these are carried over.
TCO_COMPONENTS = (
    ("nova_eur", "nova"),
    ("motor_tax_horizon_eur", "motor_tax"),
    ("energy_5y_eur", "energy"),
    ("maintenance_5y_eur", "maintenance"),
    ("insurance_5y_eur", "insurance"),
    ("tyres_5y_eur", "tyres"),
    ("inspection_5y_eur", "inspection"),
)

ENGINE_TOTAL_LIMITATION = (
    "Engine total covers statutory and operating costs only; purchase price, "
    "financing and resale are not modelled, so cash-flow and economic-cost totals are null."
)


MAX_MONEY_DIGITS = 30  # far beyond any vehicle cost; bounds the integer arithmetic
MAX_MONEY_TEXT = 64  # longest accepted textual spelling of an amount


class ReportRejected(ValueError):
    """The assembled payload failed validation; nothing is emitted."""

    def __init__(self, errors: list[str]):
        super().__init__("; ".join(errors))
        self.errors = errors


def euros_to_cents(value: Any) -> int | None:
    """Convert an engine float euro amount (2 dp) to integer cents, exactly once."""
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float, str, Decimal)):
        raise ValueError(f"not a money amount: {value!r}")
    text = str(value)
    if len(text) > MAX_MONEY_TEXT:
        raise ValueError(f"money amount out of range: {text[:20]}...")
    try:
        amount = Decimal(text)
    except InvalidOperation as exc:
        raise ValueError(f"not a money amount: {value!r}") from exc
    if not amount.is_finite():
        raise ValueError(f"money amount is not finite: {value!r}")
    # Exact integer arithmetic on the decimal digits: no Decimal context is used.
    sign, digits, exponent = amount.as_tuple()
    if not any(digits):
        return 0  # zero in any spelling, e.g. 0E+31
    # Drop trailing zeros (linear) so the bound depends on the value, not its spelling.
    text_digits = "".join(map(str, digits))
    stripped = text_digits.rstrip("0")
    exponent += len(text_digits) - len(stripped)
    digits = tuple(int(c) for c in stripped)
    if len(digits) > MAX_MONEY_DIGITS or not -MAX_MONEY_DIGITS <= exponent <= MAX_MONEY_DIGITS:
        raise ValueError(f"money amount out of range: {value!r}")
    coefficient = int("".join(map(str, digits)) or "0")
    shift = exponent + 2
    if shift >= 0:
        cents = coefficient * 10 ** shift
    else:
        cents, rest = divmod(coefficient, 10 ** -shift)
        if rest:
            raise ValueError(f"engine amount has more than 2 decimals: {value!r}")
    if len(str(cents)) > MAX_MONEY_DIGITS:
        raise ValueError(f"money amount out of range: {value!r}")
    return -cents if sign else cents


def cost_per_100km_cents(total_cents: int | None, km: int) -> int | None:
    """Null, not zero, when there is no distance (#282, #284)."""
    if total_cents is None or km <= 0:
        return None
    return per_100km_cents(total_cents, km)  # exact integer half-even, shared with the validator


def vehicle_from_tco(result: dict[str, Any], *, vehicle_id: str, mode: str, horizon_km: int,
                     benchmark: dict[str, Any] | None = None) -> dict[str, Any]:
    components = []
    for key, name in TCO_COMPONENTS:
        cents = euros_to_cents(result.get(key))
        if cents is not None:
            components.append({"name": name, "amount_cents": cents})
    total = euros_to_cents(result.get("total_5y_eur"))
    return {
        "vehicle_id": vehicle_id,
        "identity": {
            "make": result.get("make"),
            "model": result.get("model"),
            "variant_name": result.get("variant_name"),
            "variant_id": result.get("variant_id"),
        },
        "mode": mode,
        "acquisition": "not_modelled",
        "rounding_source": "engine_float_2dp",
        "components": components,
        "engine_total_cents": total,
        "totals": {"cash_flow_cents": None, "economic_cost_cents": None},
        "cost_per_100km_cents": cost_per_100km_cents(total, horizon_km),
        "residual": {"value_cents": None, "low_cents": None, "high_cents": None},
        "benchmark": benchmark,
    }


def finalize(report: dict[str, Any]) -> dict[str, Any]:
    """Fill the derived fields (hashes, ID, #282 mode), then validate or raise."""
    out = copy.deepcopy(report)
    if any(v.get("rounding_source") == "engine_float_2dp" for v in out.get("vehicles") or []):
        limitations = list(out.get("limitations") or [])
        if ENGINE_TOTAL_LIMITATION not in limitations:
            limitations.append(ENGINE_TOTAL_LIMITATION)
        out["limitations"] = limitations
    out["schema_version"] = SCHEMA_VERSION
    out["ignition_mode"] = IGNITION_MODE.get(out.get("mode"))
    out["input_sha256"] = input_hash(out.get("inputs") or [])
    out["content_sha256"] = "0" * 64
    out["report_id"] = "PRESSROOM-" + "0" * 16
    digest = content_hash(out)
    out["content_sha256"] = digest
    out["report_id"] = report_id_for(digest)
    errors = validate_report(out)
    if errors:
        raise ReportRejected(errors)
    return out
