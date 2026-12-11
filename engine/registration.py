"""One registration-date contract (WO-1b, owner decision D2).

A model-level catalogue record never supplies a registration date. The customer
states one, or an instance-level record carries an observed one.
"""
from __future__ import annotations

import re
from datetime import date
from typing import Any

BASES = ("customer_assumption", "observed_instance")
_KEYS = {"first_registration_date", "ownership_start", "basis", "hypothetical"}


def _day(value: Any, name: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ValueError(f"{name} must be a YYYY-MM-DD date")
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError:
        raise ValueError(f"{name} is not a real date") from None


def is_instance_record(record: Any) -> bool:
    registration = record.get("registration") if isinstance(record, dict) else None
    return isinstance(registration, dict) and registration.get("record_level") == "instance"


def resolve(record: Any, payload: dict[str, Any]) -> dict[str, Any]:
    """Return ``{first_registration_date, ownership_start, basis}`` or raise."""
    context = payload.get("registration_context")
    legacy = payload.get("scenario_registration_date")
    start = payload.get("ownership_start")
    requested, basis, hypothetical = legacy, None, False
    if context is not None:
        if not isinstance(context, dict) or set(context) - _KEYS:
            raise ValueError("registration_context has unsupported content")
        for old, name in ((legacy, "first_registration_date"), (start, "ownership_start")):
            if old is not None and old != context.get(name):
                raise ValueError(f"{name} conflicts with registration_context")
        requested = context.get("first_registration_date")
        start = context.get("ownership_start")
        basis = context.get("basis")
        hypothetical = context.get("hypothetical") is True
        if basis not in BASES:
            raise ValueError("registration_context.basis must be one of: " + ", ".join(BASES))
    if requested is not None:
        requested = _day(requested, "first_registration_date")

    if is_instance_record(record):
        observed = _day(record["registration"].get("first_registration_date"), "observed first_registration_date")
        if requested is None or requested == observed:
            first, basis = observed, "observed_instance"
        elif hypothetical and basis == "customer_assumption":
            first = requested
        else:
            raise ValueError("registration date conflicts with the observed vehicle; select hypothetical mode")
    else:
        if basis == "observed_instance":
            raise ValueError("a model-level record has no observed registration date")
        if requested is None:
            raise ValueError("registration_context.first_registration_date is required")
        first, basis = requested, "customer_assumption"

    if start is not None:
        start = _day(start, "ownership_start")
        if start < first:
            raise ValueError("ownership_start precedes first registration")
    return {"first_registration_date": first, "ownership_start": start, "basis": basis}
