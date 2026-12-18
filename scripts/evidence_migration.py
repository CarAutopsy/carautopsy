"""Deterministic, versioned evidence migration for ROSETTA Europe II.

Preserves and validates the evidence metadata required by TERMINUS B020
REPAIR-01..04 without approving evidence:

- Original labels and values are preserved (never overwritten).
- Missing ``value_status`` becomes ``UNREVIEWED`` (never ``VERIFIED``).
- ``source_market`` is never inferred from the offer market.
- ISO day dates set ``date_precision=DAY``; month-only and absent dates keep
  ``effective_date=None`` (never invented).
- Promotional price bases are never transformed into ordinary UVP.
- Austrian Eigengewicht is never derived by subtracting 75 kg.
- Continuous power is never treated as peak power (basis preserved).

The migration is idempotent: ``migrate_record`` applied twice returns the same
record. ``validate_evidence`` fails closed on evidence that claims more than
its source supports.
"""
from __future__ import annotations

import copy
import datetime as dt
import hashlib
import json
from typing import Any

MIGRATION_VERSION = 1

#: Canonical metadata field names (adapted to existing inventory conventions).
EVIDENCE_FIELDS = (
    "source_id", "source_kind", "source_url", "source_market",
    "source_document_sha256", "source_locator", "source_date",
    "effective_date", "date_precision", "value_status",
    "original_value", "normalized_value", "unit", "measurement_basis",
    "variant_identity", "evidence_class", "review_status", "review_digest",
)

STATUS_ENUM = ("UNREVIEWED", "VERIFIED", "APPROXIMATE", "RESEARCH_ONLY", "REJECTED", "OWNER_DECISION_REQUIRED")
CANONICAL_PRICE_BASES = ("uvp_gross", "bdp_gross")
PROMOTIONAL_TOKENS = ("promo", "aktions", "aktion", "dealer", "cash", "leasing", "financing")

_CANONICAL_M1 = {
    "M01-PRESERVE-SOURCE-LABELS": "Copy legacy labels (source_price_basis_label, legacy assertion source_kind) into preserved fields; never overwrite them.",
    "M02-EXPLICIT-UNREVIEWED-STATUS": "Missing value_status -> 'UNREVIEWED'. Existing statuses are kept except 'VERIFIED' without a review digest, which becomes 'OWNER_DECISION_REQUIRED'.",
    "M03-DATE-PRECISION": "ISO day -> DAY and effective_date=price_date; YYYY-MM -> MONTH with effective_date None; absent -> UNKNOWN.",
    "M04-NO-MARKET-INFERENCE": "source_market copied only from the record itself; never from the offer market.",
    "M05-NORMALIZE-VALUES": "original_value kept; normalized_value = parsed numeric value; unit explicit.",
    "M06-VARIANT-IDENTITY": "variant_identity = config_id (assertions) or config_id + market (offers).",
    "M07-EVIDENCE-CLASS": "evidence_class derived only from what the record declares (LEGACY_UNVERIFIED / DECLARED_VERIFIED / RESEARCH_ONLY / PROMOTIONAL).",
    "M08-REVIEW-BINDING": "review_status/review_digest carried only if a digest-bound approval exists in the approval register; otherwise PENDING/None.",
}

MIGRATIONS = tuple({"id": k, "description": v} for k, v in _CANONICAL_M1.items())


def _iso_day(value: Any) -> bool:
    try:
        dt.date.fromisoformat(str(value))
        return True
    except (TypeError, ValueError):
        return False


def _date_precision(value: Any) -> str:
    if not value:
        return "UNKNOWN"
    text = str(value)
    if _iso_day(text):
        return "DAY"
    if len(text) == 7 and text[4] == "-" and text[:4].isdigit() and text[5:].isdigit():
        return "MONTH"
    return "UNKNOWN"


def _numeric(value: Any) -> float | int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return value
    try:
        return float(str(value).replace(",", ""))
    except (TypeError, ValueError):
        return None


def _is_promotional(label: Any) -> bool:
    low = str(label or "").lower()
    return any(token in low for token in PROMOTIONAL_TOKENS)


def migrate_offer(offer: dict[str, Any], config_id: str, market: str, approval: dict | None = None) -> dict[str, Any]:
    """Return a migrated copy of one market observation (idempotent)."""
    out = copy.deepcopy(offer)
    ev = out.get("evidence") if isinstance(out.get("evidence"), dict) else {}
    label = out.get("source_price_basis_label") or out.get("price_basis")
    ev["source_price_basis_label"] = label
    ev["source_id"] = out.get("source_id")
    ev["source_kind"] = out.get("source_kind")
    ev["source_url"] = out.get("source_url")
    ev["source_market"] = out.get("source_market")  # never inferred
    ev["source_document_sha256"] = out.get("source_document_sha256")
    ev["source_locator"] = out.get("source_locator")
    ev["source_date"] = out.get("source_date")
    ev["date_precision"] = _date_precision(out.get("price_date"))
    ev["effective_date"] = out.get("price_date") if ev["date_precision"] == "DAY" else None
    status = out.get("value_status") or "UNREVIEWED"
    if status == "VERIFIED" and not (approval or {}).get("sha256"):
        status = "OWNER_DECISION_REQUIRED"
    ev["value_status"] = status if status in STATUS_ENUM else "UNREVIEWED"
    ev["original_value"] = out.get("price_value")
    ev["normalized_value"] = _numeric(out.get("price_value"))
    ev["unit"] = "EUR"
    ev["measurement_basis"] = label
    ev["variant_identity"] = f"{config_id}::{market}"
    if _is_promotional(label):
        ev["evidence_class"] = "PROMOTIONAL"
    elif ev["value_status"] == "VERIFIED":
        ev["evidence_class"] = "DECLARED_VERIFIED"
    else:
        ev["evidence_class"] = "LEGACY_UNVERIFIED"
    if approval and approval.get("sha256"):
        ev["review_status"] = "APPROVED"
        ev["review_digest"] = approval.get("sha256")
    else:
        ev["review_status"] = "PENDING"
        ev["review_digest"] = None
    out["evidence"] = ev
    return out


def migrate_assertion(assertion: dict[str, Any], config_id: str, market: str | None, approval: dict | None = None) -> dict[str, Any]:
    out = copy.deepcopy(assertion)
    ev = out.get("evidence") if isinstance(out.get("evidence"), dict) else {}
    ev["source_id"] = out.get("source_id")
    ev["source_kind"] = out.get("source_kind")
    ev["source_url"] = out.get("source_url")
    ev["source_market"] = out.get("source_market")
    ev["source_document_sha256"] = out.get("source_document_sha256")
    ev["source_locator"] = out.get("source_locator")
    ev["source_date"] = out.get("source_date")
    ev["date_precision"] = _date_precision(out.get("source_date"))
    ev["effective_date"] = None  # assertions carry no effective date; never invented
    status = out.get("value_status") or "UNREVIEWED"
    if status == "VERIFIED" and not (approval or {}).get("sha256"):
        status = "OWNER_DECISION_REQUIRED"
    ev["value_status"] = status if status in STATUS_ENUM else "UNREVIEWED"
    ev["original_value"] = out.get("value")
    ev["normalized_value"] = _numeric(out.get("value"))
    ev["unit"] = out.get("unit")
    ev["measurement_basis"] = out.get("basis")
    ev["variant_identity"] = f"{config_id}::{market}" if market else config_id
    ev["evidence_class"] = "DECLARED_VERIFIED" if ev["value_status"] == "VERIFIED" else "LEGACY_UNVERIFIED"
    if approval and approval.get("sha256"):
        ev["review_status"] = "APPROVED"
        ev["review_digest"] = approval.get("sha256")
    else:
        ev["review_status"] = "PENDING"
        ev["review_digest"] = None
    out["evidence"] = ev
    return out


def migrate_record(record: dict[str, Any], approval: dict | None = None) -> dict[str, Any]:
    """Apply all migrations to a copy of one inventory configuration."""
    cid = record.get("config_id")
    out = copy.deepcopy(record)
    out["offers"] = [migrate_offer(o, cid, o.get("market") or "", approval) for o in record.get("market_observations") or []]
    out["assertions"] = [migrate_assertion(a, cid, None, approval) for a in record.get("spec_assertions") or []]
    out["evidence_migration"] = {"version": MIGRATION_VERSION, "migrations": [m["id"] for m in MIGRATIONS]}
    return out


def validate_evidence(record: dict[str, Any]) -> list[str]:
    """Fail-closed validation of migrated evidence (no approval is granted)."""
    v: list[str] = []
    cid = record.get("config_id")
    for o in record.get("offers") or []:
        ev = o.get("evidence") or {}
        if ev.get("value_status") == "VERIFIED" and not ev.get("review_digest"):
            v.append(f"{cid}: offer VERIFIED without digest-bound review")
        if ev.get("source_market") and o.get("market") and ev["source_market"] != o.get("market"):
            v.append(f"{cid}: offer source_market {ev['source_market']} != market {o.get('market')} (recorded, not inferred)")
        if ev.get("value_status") == "VERIFIED" and ev.get("source_price_basis_label") not in CANONICAL_PRICE_BASES:
            v.append(f"{cid}: offer VERIFIED with non-canonical price basis {ev.get('source_price_basis_label')!r}")
        if _is_promotional(ev.get("source_price_basis_label")) and ev.get("measurement_basis") in CANONICAL_PRICE_BASES and ev.get("source_price_basis_label") != ev.get("measurement_basis"):
            v.append(f"{cid}: promotional label transformed into canonical basis")
    for a in record.get("assertions") or []:
        ev = a.get("evidence") or {}
        if ev.get("value_status") == "VERIFIED" and not ev.get("review_digest"):
            v.append(f"{cid}: assertion VERIFIED without digest-bound review")
        if a.get("field") == "at_own_weight_kg" and ev.get("measurement_basis") == "EU_MASS_MINUS_75":
            v.append(f"{cid}: AT Eigengewicht derived by subtracting 75 kg")
        if a.get("field") == "electric_continuous_power_kw" and ev.get("measurement_basis") in (None, "", "PEAK"):
            v.append(f"{cid}: continuous power without 30-min basis")
    return v


def migration_fingerprint() -> str:
    payload = json.dumps({"version": MIGRATION_VERSION, "migrations": list(MIGRATIONS), "status_enum": STATUS_ENUM}, sort_keys=True)
    return hashlib.sha256(payload.encode()).hexdigest()
