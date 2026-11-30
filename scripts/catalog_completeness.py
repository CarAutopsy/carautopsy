"""Offline catalog completeness and evidence-freshness scoring.

Pure helpers only: no network, no writes, no source activation. Scores describe
the completeness of committed evidence; they never upgrade a record's status or
authorize retrieval.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any


REQUIRED_FIELDS = (
    "variant_id", "schema_version", "status", "provenance", "identity",
    "registration", "performance", "dimensions", "emissions", "offers",
)
FRESHNESS_LIMIT_DAYS = 365
STALE_WARNING_DAYS = 180
_VALID_STATUSES = {"verified", "proposed", "candidate", "rejected"}


class CompletenessError(ValueError):
    """Raised when catalog input is unsafe or malformed."""


def _date(value: Any) -> datetime | None:
    if not isinstance(value, str) or len(value) != 10:
        return None
    try:
        parsed = datetime.strptime(value, "%Y-%m-%d").replace(tzinfo=UTC)
    except ValueError:
        return None
    return parsed


def score_record(record: Any, *, now: datetime) -> dict[str, Any]:
    """Score one catalog record against required fields and evidence freshness."""
    if not isinstance(record, dict):
        raise CompletenessError("record must be an object")
    if not isinstance(now, datetime) or now.tzinfo is None or now.utcoffset() is None:
        raise CompletenessError("now must be timezone-aware")
    missing = [field for field in REQUIRED_FIELDS if field not in record or record[field] in (None, "", [], {})]
    status = str(record.get("status") or "UNKNOWN").lower()
    provenance = record.get("provenance")
    evidence_date = _date(provenance.get("evidence_date")) if isinstance(provenance, dict) else None
    if evidence_date is None:
        freshness = "UNKNOWN"
    elif evidence_date > now + timedelta(days=1):
        freshness = "FUTURE"
    elif now - evidence_date > timedelta(days=FRESHNESS_LIMIT_DAYS):
        freshness = "STALE"
    elif now - evidence_date > timedelta(days=STALE_WARNING_DAYS):
        freshness = "AGING"
    else:
        freshness = "CURRENT"
    score = (len(REQUIRED_FIELDS) - len(missing)) / len(REQUIRED_FIELDS)
    if status not in _VALID_STATUSES:
        freshness = "UNKNOWN" if freshness == "UNKNOWN" else freshness
    return {
        "variant_id": str(record.get("variant_id") or "UNKNOWN"),
        "field_score": round(score, 4),
        "missing_fields": missing,
        "status": status if status in _VALID_STATUSES else "UNKNOWN",
        "evidence_date": evidence_date.date().isoformat() if evidence_date else None,
        "freshness": freshness,
        "complete": not missing,
    }


def score_catalog(records: Any, *, now: datetime) -> dict[str, Any]:
    """Score a bounded catalog list and return aggregate counters."""
    if not isinstance(records, list) or len(records) > 100_000:
        raise CompletenessError("records must be a bounded list")
    scored = [score_record(record, now=now) for record in records]
    counts: dict[str, int] = {}
    for item in scored:
        counts[item["freshness"]] = counts.get(item["freshness"], 0) + 1
    complete = sum(1 for item in scored if item["complete"])
    average = sum(item["field_score"] for item in scored) / len(scored) if scored else 0.0
    return {
        "schema_version": 1,
        "record_count": len(scored),
        "complete_count": complete,
        "average_field_score": round(average, 4),
        "freshness_counts": dict(sorted(counts.items())),
        "records": scored,
        "activation": "FORBIDDEN",
    }
