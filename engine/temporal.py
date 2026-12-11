"""Production-year applicability on the pinned Phase 5a temporal model (D3-D5).

The resolver is loaded unchanged, only if its digest matches the oracle
manifest. An unknown end never reaches past the start year.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import sys
from datetime import date
from pathlib import Path
from typing import Any

_HOME = Path(__file__).resolve().parents[1] / "tools" / "rosetta_phase5a"


def _load():
    source = (_HOME / "resolver.py").read_bytes().replace(b"\r\n", b"\n")
    pinned = json.loads((_HOME / "oracle_manifest.json").read_text(encoding="utf-8"))
    if hashlib.sha256(source).hexdigest() != pinned["implementation_hashes"]["resolver.py"]:
        raise RuntimeError("Phase 5a resolver does not match the oracle manifest")
    spec = importlib.util.spec_from_file_location("carautopsy_phase5a_resolver", _HOME / "resolver.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


resolver = _load()


def _point(value: Any):
    """``(date, precision)`` for a year, ``YYYY-MM`` or ``YYYY-MM-DD``; else ``None``."""
    match = re.fullmatch(r"(\d{4})(?:-(\d{2})(?:-(\d{2}))?)?", str(value)) if value is not None else None
    if not match:
        return None
    year, month, day = match.groups()
    precision = resolver.TemporalPrecision("day" if day else "month" if month else "year")
    try:
        return date(int(year), int(month or 1), int(day or 1)), precision
    except ValueError:
        return None


def production_interval(identity: dict[str, Any], today: date):
    """The production interval stated by ``identity``; ``None`` without a start."""
    # Model-year labels are not production evidence; see model_years().
    stated = identity.get("production") if isinstance(identity.get("production"), dict) else {}
    start = _point(stated.get("from"))
    if start is None:
        return None
    end = _point(stated.get("to"))
    if stated.get("to") is not None and end is None:
        return None
    observed = _point(stated.get("observed_at"))
    status = "closed" if end else "unknown"
    options = {}
    if not end and stated.get("end_status") == "open_confirmed" and observed and observed[1].value == "day":
        options = {"observed_at": observed[0],
                   "freshness_policy_version": stated.get("freshness_policy_version")}
        status = "open_confirmed"
    try:
        interval = resolver.TemporalInterval(
            domain=resolver.TemporalDomain.PRODUCTION, start=start[0], end=end[0] if end else None,
            start_status="closed", end_status=status, precision=start[1],
            end_precision=end[1] if end else None, **options)
    except ValueError:
        return None
    if status == "open_confirmed":
        context = resolver.EvaluationContext(effective_date=today, knowledge_as_of=today, trusted_today=today)
        if not interval.is_fresh(context):
            return resolver.TemporalInterval(
                domain=resolver.TemporalDomain.PRODUCTION, start=start[0], end=None,
                start_status="closed", end_status="unknown", precision=start[1])
    return interval


def model_years(identity: dict[str, Any]) -> list[int]:
    """Years named by the commercial model-year label; never production evidence."""
    first, last = identity.get("model_year_from"), identity.get("model_year_to")
    if type(first) is not int or not 1886 <= first <= 9999:
        return []
    last = last if type(last) is int and first <= last <= first + 50 else first
    return list(range(first, last + 1))


def year_group(identity: dict[str, Any], year: int, today: date | None = None) -> str:
    """Discovery group: ``match``, ``possible``, ``model_year``, ``unknown`` or ``excluded``.

    Only a resolver result of ``certain`` is a ``match``. Without production
    evidence a record is found by its model-year label and says so.
    """
    today = today or date.today()
    if production_interval(identity, today) is None:
        labelled = model_years(identity)
        if not labelled:
            return "unknown"
        return "model_year" if year in labelled else "excluded"
    result = year_applicability(identity, year, today)
    return {"none": "excluded", "certain": "match"}.get(result, "possible")


def year_groups(identity: dict[str, Any], today: date | None = None) -> dict[str, str]:
    """Every discoverable year with its group; empty when nothing states one."""
    today = today or date.today()
    interval = production_interval(identity, today)
    if interval is None:
        return {str(year): "model_year" for year in model_years(identity)}
    last = interval.end.year if interval.end else (
        today.year if interval.end_status.value == "open_confirmed" else interval.start.year)
    first = max(interval.start.year, last - 150)
    groups = {str(year): year_group(identity, year, today) for year in range(first, last + 1)}
    return {year: group for year, group in groups.items() if group in ("match", "possible")}


def year_applicability(identity: dict[str, Any], year: int, today: date | None = None) -> str:
    """``certain``, ``possible`` or ``none`` for production in ``year``."""
    today = today or date.today()
    interval = production_interval(identity, today)
    if interval is None or not 1 <= year <= 9999:
        return "none"
    last = {"unknown": interval.start.year, "open_confirmed": today.year}.get(interval.end_status.value)
    if year < interval.start.year or (last is not None and year > last):
        return "none"
    wanted = resolver.TemporalInterval(
        domain=resolver.TemporalDomain.PRODUCTION, start=date(year, 1, 1), end=date(year, 12, 31),
        start_status="closed", end_status="closed", precision=resolver.TemporalPrecision.DAY)
    overlap = resolver.temporal_overlap(interval, wanted).value
    if overlap != "none" and interval.end_status.value == "unknown":
        return "possible"
    return overlap
