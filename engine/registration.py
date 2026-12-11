"""One registration-date contract (WO-1b, owner decision D2).

A model-level catalogue record never supplies a registration date. The customer
states one, or an instance-level record carries an observed one.
"""
from __future__ import annotations

import re
from datetime import date, datetime
from typing import Any

from engine.countries._statutory import parse_iso_date

BASES = ("customer_assumption", "observed_instance")
_KEYS = {"first_registration_date", "ownership_start", "basis", "hypothetical"}


def _day(value: Any, name: str) -> str:
    if isinstance(value, datetime):
        raise ValueError(f"{name} must be a date, not a datetime")
    parsed = parse_iso_date(value)
    if parsed is None:
        raise ValueError(f"{name} must be a valid ISO date")
    return parsed.isoformat()


def _strict(value: Any, name: str) -> None:
    """API payloads state plain ``YYYY-MM-DD`` strings."""
    if value not in (None, "") and not (isinstance(value, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", value)):
        raise ValueError(f"{name} must be a YYYY-MM-DD date")


def _observed_day(value: Any) -> str:
    """An observed record may carry a full ISO timestamp; its calendar date counts."""
    if isinstance(value, str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T.+", value):
        try:
            return datetime.fromisoformat(value).date().isoformat()
        except ValueError:
            pass
    return _day(value, "observed first_registration_date")


def is_instance_record(record: Any) -> bool:
    registration = record.get("registration") if isinstance(record, dict) else None
    return isinstance(registration, dict) and registration.get("record_level") == "instance"


def decide(record: Any, requested: Any = None, ownership_start: Any = None, *,
           hypothetical: Any = False, basis: str | None = None) -> dict[str, Any]:
    """The one date policy, shared by the engine, the API, reports and readiness.

    ``first_registration_date`` is ``None`` only for a model-level record without
    a stated date. ``ownership_start`` defaults to the registration date.
    """
    if not isinstance(hypothetical, bool):
        raise ValueError("hypothetical must be true or false")
    if basis is not None and basis not in BASES:
        raise ValueError("registration_context.basis must be one of: " + ", ".join(BASES))
    if requested is not None:
        requested = _day(requested, "scenario_registration_date")
    if is_instance_record(record):
        observed = _observed_day(record["registration"].get("first_registration_date"))
        if requested is None or requested == observed:
            first, basis = observed, "observed_instance"
        elif hypothetical and basis != "observed_instance":
            first, basis = requested, "customer_assumption"
        else:
            raise ValueError("scenario date conflicts with the observed vehicle; select hypothetical mode")
    else:
        if basis == "observed_instance":
            raise ValueError("a model-level record has no observed registration date")
        first, basis = requested, "customer_assumption" if requested else None
    if ownership_start in (None, ""):
        start = first
    else:
        start = _day(ownership_start, "ownership_start")
        if first is not None and start < first:
            raise ValueError("ownership_start precedes first registration")
    return {"first_registration_date": first, "ownership_start": start, "basis": basis}


def resolve(record: Any, payload: dict[str, Any]) -> dict[str, Any]:
    """Translate an API payload and apply :func:`decide`; a date is mandatory."""
    context = payload.get("registration_context")
    legacy = payload.get("scenario_registration_date")
    start = payload.get("ownership_start")
    requested, basis = legacy, None
    hypothetical = payload.get("hypothetical_registration", False)
    if context is not None:
        if not isinstance(context, dict) or set(context) - _KEYS:
            raise ValueError("registration_context has unsupported content")
        for old, name in ((legacy, "first_registration_date"), (start, "ownership_start")):
            if old is not None and old != context.get(name):
                raise ValueError(f"{name} conflicts with registration_context")
        requested = context.get("first_registration_date")
        start = context.get("ownership_start")
        basis = context.get("basis")
        hypothetical = context.get("hypothetical", False)
        if basis not in BASES:
            raise ValueError("registration_context.basis must be one of: " + ", ".join(BASES))
    _strict(requested, "first_registration_date")
    _strict(start, "ownership_start")
    result = decide(record, requested, start, hypothetical=hypothetical, basis=basis)
    if result["first_registration_date"] is None:
        raise ValueError("registration_context.first_registration_date is required")
    return result
