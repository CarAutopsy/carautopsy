"""Offline catalog lifecycle planning for recorded vehicle-model changes.

This module turns existing catalog records plus a synthetic change-input list
into a deterministic, non-executing refresh plan. It covers new models,
facelifts, discontinued configurations, specification corrections and
effective-dated price changes while keeping every existing record immutable.

It deliberately performs no network calls, no provider calls, no file writes,
no catalog/variant mutation and no scheduling activation. The deterministic
output of :func:`catalog_quality.refresh_plan` is read and carried forward
unchanged (apart from a stable sort); it is never replaced or re-implemented.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from collections.abc import Mapping, Sequence
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import catalog_quality, price_tier  # noqa: E402

SCHEMA_VERSION = "1.0.0"
CHANGE_TYPES = (
    "new_model",
    "facelift",
    "discontinued",
    "specification_correction",
    "price_change",
)

COMMON_CHANGE_FIELDS = frozenset({"change_id", "change_type", "effective_date", "evidence", "variant_ids"})
TYPE_SPECIFIC_FIELDS: dict[str, frozenset[str]] = {
    "new_model": frozenset({"identity"}),
    "facelift": frozenset({"predecessor_variant_ids", "facelift_phase"}),
    "discontinued": frozenset({"production_end"}),
    "specification_correction": frozenset({"predecessor_variant_ids", "fields"}),
    "price_change": frozenset({"previous_price_tier", "price"}),
}
ALLOWED_IDENTITY_FIELDS = frozenset({"make", "model", "generation", "facelift_phase", "model_year_from"})
ALLOWED_EVIDENCE_FIELDS = frozenset({"source_id", "url", "retrieved"})
ALLOWED_PRICE_FIELDS = frozenset(
    {name for aliases in price_tier.ALIASES.values() for name in aliases}
    | set(price_tier.ALIASES)
    | {
        "price_tier", "currency", "vat_basis", "review_required",
        "source_market", "fx_date", "fx_rate", "derivation_method",
    }
)
PRICE_OUTPUT_FIELDS = (
    "price_tier", "price_value", "price_low", "price_high", "currency", "vat_basis",
    "price_source_url", "price_source_date", "price_confidence", "source_market",
    "fx_date", "fx_rate", "price_adjustment_method", "derivation_method", "review_required",
)
REFRESH_ORDER = {"P0": 0, "P1": 1, "P2": 2}
DAY_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class LifecycleError(ValueError):
    """Raised when a lifecycle plan cannot be built without guessing."""


def _digest(payload: Any) -> str:
    """Hash a JSON-serializable payload deterministically."""
    try:
        text = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    except (TypeError, ValueError) as exc:
        raise LifecycleError(f"payload is not JSON-serializable: {exc}") from exc
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _day(value: Any, field: str) -> date:
    """Parse a strict ISO calendar date; anything else fails closed."""
    if not isinstance(value, str) or not DAY_RE.fullmatch(value):
        raise LifecycleError(f"{field} must be an ISO date (YYYY-MM-DD)")
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise LifecycleError(f"{field} is not a valid date: {value}") from exc


def _text(value: Any, field: str) -> str:
    """Return a non-empty string or fail closed."""
    if not isinstance(value, str) or not value.strip():
        raise LifecycleError(f"{field} must be a non-empty string")
    return value.strip()


def _variant_ids(value: Any, field: str) -> list[str]:
    """Normalize a non-empty, duplicate-free list of variant IDs."""
    if not isinstance(value, list) or not value:
        raise LifecycleError(f"{field} must be a non-empty list")
    ids = [_text(item, f"{field}[{index}]") for index, item in enumerate(value)]
    if len(ids) != len(set(ids)):
        raise LifecycleError(f"{field} contains duplicate variant IDs")
    return sorted(ids)


def _index_records(records: Any) -> dict[str, dict[str, Any]]:
    """Index catalog records by variant ID without mutating them."""
    if isinstance(records, Mapping):
        items = list(records.items())
    elif isinstance(records, Sequence) and not isinstance(records, (str, bytes)):
        items = []
        for index, record in enumerate(records):
            if not isinstance(record, Mapping):
                raise LifecycleError(f"catalog_records[{index}] must be a JSON object")
            variant_id = record.get("variant_id")
            items.append((_text(variant_id, f"catalog_records[{index}].variant_id"), record))
    else:
        raise LifecycleError("catalog_records must be a mapping or a sequence of records")

    indexed: dict[str, dict[str, Any]] = {}
    for variant_id, record in items:
        if not isinstance(record, Mapping):
            raise LifecycleError(f"catalog record {variant_id} must be a JSON object")
        if variant_id in indexed:
            raise LifecycleError(f"duplicate catalog variant ID: {variant_id}")
        indexed[variant_id] = dict(record)
    if not indexed:
        raise LifecycleError("catalog_records must not be empty")
    return indexed


def _evaluation_time(value: Any) -> datetime:
    """Parse a timezone-aware evaluation time; never read the system clock."""
    if isinstance(value, datetime):
        parsed = value
    elif isinstance(value, str) and value.strip():
        text = value.strip()
        try:
            parsed = datetime.fromisoformat(text[:-1] + "+00:00" if text.endswith("Z") else text)
        except ValueError as exc:
            raise LifecycleError(f"evaluation_time is not an ISO timestamp: {value}") from exc
    else:
        raise LifecycleError("evaluation_time must be a timezone-aware ISO timestamp")
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise LifecycleError("evaluation_time must include a timezone")
    return parsed.astimezone(UTC)


def _evidence(value: Any, change_id: str) -> list[dict[str, str]]:
    """Normalize evidence references; unknown or missing fields fail closed."""
    if not isinstance(value, list) or not value:
        raise LifecycleError(f"{change_id}: evidence must be a non-empty list")
    refs: list[dict[str, str]] = []
    for index, item in enumerate(value):
        if not isinstance(item, Mapping):
            raise LifecycleError(f"{change_id}: evidence[{index}] must be a JSON object")
        unknown = sorted(set(item) - ALLOWED_EVIDENCE_FIELDS)
        if unknown:
            raise LifecycleError(f"{change_id}: unknown evidence fields: {', '.join(unknown)}")
        missing = sorted(ALLOWED_EVIDENCE_FIELDS - set(item))
        if missing:
            raise LifecycleError(f"{change_id}: missing evidence fields: {', '.join(missing)}")
        url = _text(item["url"], f"{change_id}: evidence[{index}].url")
        if not url.startswith(("http://", "https://")):
            raise LifecycleError(f"{change_id}: evidence[{index}].url must be an http(s) URL")
        refs.append({
            "source_id": _text(item["source_id"], f"{change_id}: evidence[{index}].source_id"),
            "url": url,
            "retrieved": _day(item["retrieved"], f"{change_id}: evidence[{index}].retrieved").isoformat(),
        })
    return sorted(refs, key=lambda ref: (ref["source_id"], ref["url"], ref["retrieved"]))


def _price_fields(value: Any, change_id: str, previous_tier: str | None, effective_date: str,
                  evidence: list[dict[str, str]]) -> dict[str, Any]:
    """Validate a price change against the shared price_tier contract."""
    if not isinstance(value, Mapping):
        raise LifecycleError(f"{change_id}: price must be a JSON object")
    unknown = sorted(set(value) - ALLOWED_PRICE_FIELDS)
    if unknown:
        raise LifecycleError(f"{change_id}: unknown price fields: {', '.join(unknown)}")
    candidate = dict(value)
    errors = price_tier.validate_price_fields(candidate, previous_tier=previous_tier)
    if errors:
        raise LifecycleError(f"{change_id}: price_tier contract: {'; '.join(errors)}")
    source_url = price_tier.field(candidate, "price_source_url")
    if source_url not in {ref["url"] for ref in evidence}:
        raise LifecycleError(f"{change_id}: price_source_url is not present in evidence")
    fields: dict[str, Any] = {}
    for name in PRICE_OUTPUT_FIELDS:
        field_value = price_tier.field(candidate, name)
        if field_value is not None:
            fields[name] = field_value
    fields["previous_price_tier"] = previous_tier
    fields["effective_date"] = effective_date
    fields["promotion_guard"] = "pass"
    return fields


def _derived_refresh_plan(records: dict[str, dict[str, Any]], evaluation_time: datetime) -> list[dict[str, Any]]:
    """Read the existing catalog_quality refresh_plan for the supplied records."""
    coverages: dict[str, dict[str, Any]] = {}
    confidences: dict[str, dict[str, Any]] = {}
    freshness: dict[str, list[dict[str, Any]]] = {}
    for variant_id, record in records.items():
        identity = catalog_quality.normalize_identity(record, variant_id)
        coverages[variant_id] = catalog_quality.coverage(record, identity)
        confidences[variant_id] = catalog_quality.confidence_tier(record)
        details, _ = catalog_quality.source_freshness(
            record, evaluation_time, catalog_quality.DEFAULT_MAX_SOURCE_AGE_DAYS, variant_id
        )
        freshness[variant_id] = details
    return catalog_quality.refresh_plan(coverages, confidences, freshness)


def _refresh_entries(value: Any, records: dict[str, dict[str, Any]],
                     evaluation_time: Any) -> list[dict[str, Any]]:
    """Accept a supplied refresh_plan or derive it from existing records."""
    if value is None:
        if evaluation_time is None:
            raise LifecycleError("evaluation_time is required when refresh_plan_entries is omitted")
        entries = _derived_refresh_plan(records, _evaluation_time(evaluation_time))
    else:
        if not isinstance(value, Sequence) or isinstance(value, (str, bytes)):
            raise LifecycleError("refresh_plan_entries must be a sequence")
        entries = []
        for index, item in enumerate(value):
            if not isinstance(item, Mapping):
                raise LifecycleError(f"refresh_plan_entries[{index}] must be a JSON object")
            priority = item.get("priority")
            if priority not in REFRESH_ORDER:
                raise LifecycleError(f"refresh_plan_entries[{index}] has unknown priority: {priority!r}")
            if item.get("refresh_enabled") is not False or item.get("network_permitted") is not False:
                raise LifecycleError(f"refresh_plan_entries[{index}] must remain disabled and offline")
            entries.append(dict(item))
    return sorted(entries, key=lambda item: (REFRESH_ORDER[item["priority"]], str(item.get("variant_id", ""))))


def build_lifecycle_plan(
    catalog_records: Mapping[str, Mapping[str, Any]] | Sequence[Mapping[str, Any]],
    changes: Sequence[Mapping[str, Any]],
    *,
    refresh_plan_entries: Sequence[Mapping[str, Any]] | None = None,
    evaluation_time: str | datetime | None = None,
) -> dict[str, Any]:
    """Build a deterministic lifecycle plan without touching any record.

    ``catalog_records`` may be a variant-ID keyed mapping or a sequence of
    records carrying ``variant_id``. ``changes`` is a synthetic list of change
    inputs; each change is validated strictly and unknown or missing fields
    fail closed. The existing ``catalog_quality.refresh_plan`` output is
    carried forward in the result, either supplied by the caller or derived
    from the records using an explicit ``evaluation_time``.
    """
    records = _index_records(catalog_records)
    if not isinstance(changes, Sequence) or isinstance(changes, (str, bytes)):
        raise LifecycleError("changes must be a sequence")
    refresh = _refresh_entries(refresh_plan_entries, records, evaluation_time)
    refresh_priorities = {
        str(entry.get("variant_id")): entry["priority"]
        for entry in refresh if isinstance(entry.get("variant_id"), str)
    }

    entries: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for index, change in enumerate(changes):
        if not isinstance(change, Mapping):
            raise LifecycleError(f"changes[{index}] must be a JSON object")
        change_id = _text(change.get("change_id"), f"changes[{index}].change_id")
        if change_id in seen_ids:
            raise LifecycleError(f"duplicate change_id: {change_id}")
        seen_ids.add(change_id)
        change_type = change.get("change_type")
        if change_type not in TYPE_SPECIFIC_FIELDS:
            raise LifecycleError(f"{change_id}: unknown change_type: {change_type!r}")
        expected = COMMON_CHANGE_FIELDS | TYPE_SPECIFIC_FIELDS[change_type]
        unknown = sorted(set(change) - expected)
        if unknown:
            raise LifecycleError(f"{change_id}: unknown change fields: {', '.join(unknown)}")
        missing = sorted(expected - set(change))
        if missing:
            raise LifecycleError(f"{change_id}: missing change fields: {', '.join(missing)}")

        effective = _day(change["effective_date"], f"{change_id}: effective_date").isoformat()
        evidence = _evidence(change["evidence"], change_id)
        variant_ids = _variant_ids(change["variant_ids"], f"{change_id}: variant_ids")
        new_ids = variant_ids
        prior_ids: list[str] = []
        extra: dict[str, Any] = {}

        if change_type == "new_model":
            identity = change["identity"]
            if not isinstance(identity, Mapping):
                raise LifecycleError(f"{change_id}: identity must be a JSON object")
            unknown_identity = sorted(set(identity) - ALLOWED_IDENTITY_FIELDS)
            if unknown_identity:
                raise LifecycleError(f"{change_id}: unknown identity fields: {', '.join(unknown_identity)}")
            for name in ("make", "model"):
                _text(identity.get(name), f"{change_id}: identity.{name}")
            if "model_year_from" in identity and (
                isinstance(identity["model_year_from"], bool)
                or not isinstance(identity["model_year_from"], int)
            ):
                raise LifecycleError(f"{change_id}: identity.model_year_from must be an integer")
            if any(variant_id in records for variant_id in new_ids):
                raise LifecycleError(f"{change_id}: new_model variant ID already exists in the catalog")
            extra["new_variant_ids"] = new_ids
            extra["identity"] = dict(sorted(identity.items()))

        elif change_type in ("facelift", "specification_correction"):
            prior_ids = _variant_ids(change["predecessor_variant_ids"], f"{change_id}: predecessor_variant_ids")
            missing_predecessors = [item for item in prior_ids if item not in records]
            if missing_predecessors:
                raise LifecycleError(f"{change_id}: unknown predecessor variant IDs: {', '.join(missing_predecessors)}")
            collisions = [item for item in new_ids if item in records]
            if collisions:
                raise LifecycleError(f"{change_id}: new variant IDs must not overwrite records: {', '.join(collisions)}")
            overlaps = sorted(set(new_ids) & set(prior_ids))
            if overlaps:
                raise LifecycleError(f"{change_id}: new and predecessor variant IDs overlap: {', '.join(overlaps)}")
            extra["new_variant_ids"] = new_ids
            extra["predecessor_variant_ids"] = prior_ids
            if change_type == "facelift":
                extra["facelift_phase"] = _text(change["facelift_phase"], f"{change_id}: facelift_phase")
            else:
                fields = change["fields"]
                if not isinstance(fields, Mapping) or not fields:
                    raise LifecycleError(f"{change_id}: fields must be a non-empty JSON object")
                normalized_fields: dict[str, Any] = {}
                for path, value in fields.items():
                    if not isinstance(path, str) or not re.fullmatch(r"[a-z_]+(?:\.[a-z_0-9]+)+", path):
                        raise LifecycleError(f"{change_id}: invalid specification field path: {path!r}")
                    if value is None:
                        raise LifecycleError(f"{change_id}: specification field {path} cannot be null")
                    normalized_fields[path] = value
                extra["fields"] = dict(sorted(normalized_fields.items()))

        elif change_type == "discontinued":
            unknown_variants = [item for item in variant_ids if item not in records]
            if unknown_variants:
                raise LifecycleError(f"{change_id}: unknown variant IDs: {', '.join(unknown_variants)}")
            production_end = _day(change["production_end"], f"{change_id}: production_end")
            if production_end.isoformat() < effective:
                raise LifecycleError(f"{change_id}: production_end cannot precede effective_date")
            extra["production_end"] = production_end.isoformat()
            extra["model_year_to"] = production_end.year

        else:  # price_change
            unknown_variants = [item for item in variant_ids if item not in records]
            if unknown_variants:
                raise LifecycleError(f"{change_id}: unknown variant IDs: {', '.join(unknown_variants)}")
            previous_tier = change["previous_price_tier"]
            if previous_tier is not None and previous_tier not in price_tier.PRICE_TIERS:
                raise LifecycleError(f"{change_id}: unknown previous_price_tier: {previous_tier!r}")
            for variant_id in variant_ids:
                declared = records[variant_id].get("price_tier")
                if declared is not None and declared != previous_tier:
                    raise LifecycleError(f"{change_id}: previous_price_tier conflicts with {variant_id}")
            extra["price"] = _price_fields(change["price"], change_id, previous_tier, effective, evidence)

        affected = sorted(set(new_ids) | set(prior_ids))
        entries.append({
            "change_id": change_id,
            "change_type": change_type,
            "effective_date": effective,
            "evidence": evidence,
            "affected_variant_ids": affected,
            "refresh_priorities": {
                variant_id: refresh_priorities[variant_id]
                for variant_id in affected if variant_id in refresh_priorities
            },
            "record_mutation": False,
            "refresh_enabled": False,
            "network_permitted": False,
            "scheduling_enabled": False,
            **extra,
        })

    entries.sort(key=lambda item: (item["effective_date"], item["change_id"]))
    plan: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "catalog_sha256": _digest(records),
        "catalog_record_count": len(records),
        "change_count": len(entries),
        "catalog_mutations": 0,
        "record_writes": 0,
        "history_mutations": 0,
        "immutable_history_preserved": True,
        "refresh_execution_enabled": False,
        "network_permitted": False,
        "scheduling_enabled": False,
        "network_calls": 0,
        "provider_calls": 0,
        "gates": dict(catalog_quality.GATES),
        "refresh_plan": refresh,
        "changes": entries,
    }
    plan["plan_sha256"] = _digest(plan)
    return plan
