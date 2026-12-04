"""Deterministic JSON/CSV automotive research intake over synthetic fixtures.

Offline only: no network, provider calls, NEXUS reads, source activation,
catalog/staging writes or secret access. Every supplied value stays attached to
the field-level provenance that carried it; absent or explicitly unknown values
stay null (identity generation/trim use the documented ``UNKNOWN`` sentinel).
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
from datetime import date
from pathlib import Path
import sys
from typing import Any

from jsonschema import Draft7Validator

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import identity_conflicts  # noqa: E402
import price_tier  # noqa: E402
from catalog_quality import normalize_identity  # noqa: E402

MAX_INPUT_BYTES = 256 * 1024
MAX_RECORDS = 100
MAX_TEXT_LENGTH = 256
UNKNOWN = "UNKNOWN"
UNKNOWN_MARKERS = frozenset({"", "?", "-", "unknown", "unverified", "n/a", "na", "none", "null"})
# Documented canonical tuple: the five components of normalize_identity()'s
# canonical_key. Powertrain is normalized by that helper but is deliberately
# not part of the dedup key, exactly as in identity_conflicts.py.
CANONICAL_TUPLE_FIELDS = (
    "make_slug", "model_slug", "generation_slug", "variant_slug", "model_year_from",
)
LICENCES = frozenset({"synthetic", "cc_by_4_0", "owner_curated"})
REVIEW_STATUSES = frozenset({"owner_reviewed", "review_required", "unverified"})
MARKET_CURRENCIES = {"AT": "EUR", "DE": "EUR"}
MEASURES = {
    "peak_power": {"unit": "kW", "key": "peak_power_kw", "bounds": (0.0, 1500.0)},
    "curb_mass": {"unit": "kg", "key": "curb_mass_kg", "bounds": (0.0, 10000.0)},
    "length": {"unit": "mm", "key": "length_mm", "bounds": (0.0, 20000.0)},
    "price_minor": {"unit": "EUR-cent", "key": "price_minor_eur", "bounds": (1, 100_000_000)},
}
AMBIGUOUS_MARKS = frozenset({"/", "|", ",", ";", "+"})
IDENTITY_TEXT_FIELDS = ("make", "model", "generation", "trim", "variant", "powertrain")

CSV_COLUMNS = (
    "record_id", "market", "make", "model", "generation", "trim", "model_year",
    "powertrain", "peak_power", "peak_power_unit", "curb_mass", "curb_mass_unit",
    "length", "length_unit", "price_minor", "price_minor_unit", "price_tier",
    "currency", "vat_basis", "review_required", "previous_price_tier",
    "source_market", "fx_date", "fx_rate", "price_adjustment_method",
    "derivation_method", "confidence", "source_id", "source_url", "local_ref",
    "captured_at", "licence", "review_status",
)

SOURCE_PROVENANCE = {
    "type": "object",
    "additionalProperties": False,
    "required": ["source_id", "captured_at", "licence", "review_status"],
    "properties": {
        "source_id": {"type": "string", "minLength": 1, "maxLength": 128},
        "source_url": {"type": "string", "pattern": r"^https?://[^\s]+$", "maxLength": 512},
        "local_ref": {"type": "string", "pattern": r"^[A-Za-z0-9_./-]+$", "maxLength": 256},
        "captured_at": {"type": "string", "pattern": r"^\d{4}-\d{2}-\d{2}$"},
        "licence": {"type": "string", "enum": sorted(LICENCES)},
        "review_status": {"type": "string", "enum": sorted(REVIEW_STATUSES)},
    },
    "oneOf": [{"required": ["source_url"]}, {"required": ["local_ref"]}],
}
# Bound the primitive value types here; semantic checks (unit, bounds, date)
# are reported as quarantine reasons rather than silently coerced.
VALUE = {"type": ["string", "number", "integer", "null"], "maxLength": MAX_TEXT_LENGTH}


def _field(*, unit: bool = False, nullable: bool = False) -> dict[str, Any]:
    properties: dict[str, Any] = {"value": dict(VALUE), "provenance": SOURCE_PROVENANCE}
    if unit:
        properties["unit"] = {"type": "string", "minLength": 1, "maxLength": 32}
    field = {
        "type": "object",
        "additionalProperties": False,
        "required": ["value", "provenance"],
        "properties": properties,
    }
    return {"anyOf": [{"type": "null"}, field]} if nullable else field


RECORD_SCHEMA: dict[str, Any] = {
    "$schema": "http://json-schema.org/draft-07/schema#",
    "type": "object",
    "additionalProperties": False,
    "required": ["record_id", "market", "identity", "specifications", "price"],
    "properties": {
        "record_id": {"type": "string", "pattern": r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$"},
        "market": {"type": "string", "pattern": r"^[A-Z]{2}$"},
        "identity": {
            "type": "object",
            "additionalProperties": False,
            "required": ["make", "model"],
            "properties": {
                "make": _field(), "model": _field(),
                **{name: _field(nullable=True) for name in
                   ("generation", "trim", "variant", "model_year", "powertrain")},
            },
        },
        "specifications": {
            "type": "object",
            "additionalProperties": False,
            "properties": {name: _field(unit=True, nullable=True) for name in MEASURES},
        },
        "price": {
            "type": "object",
            "additionalProperties": False,
            "required": ["price_tier", "currency", "vat_basis", "review_required", "provenance"],
            "properties": {
                "price_tier": {"type": "string", "enum": list(price_tier.PRICE_TIERS)},
                "currency": {"type": "string", "pattern": r"^[A-Z]{3}$"},
                "market": {"type": "string", "pattern": r"^[A-Z]{2}$"},
                "vat_basis": {"type": "string", "enum": sorted(price_tier.VAT_BASIS)},
                "review_required": {"const": True},
                "previous_price_tier": {
                    "anyOf": [{"type": "null"}, {"type": "string", "enum": list(price_tier.PRICE_TIERS)}],
                },
                "source_market": {"anyOf": [{"type": "null"}, {"type": "string", "pattern": r"^[A-Z]{2}$"}]},
                "fx_date": {"anyOf": [{"type": "null"}, {"type": "string", "maxLength": 32}]},
                "fx_rate": {"anyOf": [{"type": "null"}, {"type": "number"}]},
                "price_adjustment_method": {"anyOf": [{"type": "null"}, {"type": "string", "maxLength": 128}]},
                "derivation_method": {"anyOf": [{"type": "null"}, {"type": "string", "maxLength": 128}]},
                "confidence": {"anyOf": [{"type": "null"}, {"type": "string", "enum": ["low", "medium", "high"]}]},
                "provenance": SOURCE_PROVENANCE,
            },
        },
    },
}
Draft7Validator.check_schema(RECORD_SCHEMA)
VALIDATOR = Draft7Validator(RECORD_SCHEMA)


class IntakeError(RuntimeError):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _read_bytes(path: Path) -> bytes:
    if not path.is_file():
        raise IntakeError("INPUT_NOT_FOUND")
    size = path.stat().st_size
    if size == 0 or size > MAX_INPUT_BYTES:
        raise IntakeError("INPUT_SIZE_OUT_OF_BOUNDS")
    raw = path.read_bytes()
    if len(raw) > MAX_INPUT_BYTES or b"\x00" in raw:
        raise IntakeError("INPUT_SIZE_OUT_OF_BOUNDS")
    try:
        raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise IntakeError("INVALID_ENCODING") from exc
    return raw


def _descriptor(path: Path) -> dict[str, Any]:
    return {
        "path": str(path),
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "read_only": True,
    }


def _check_count(count: int) -> None:
    if count == 0 or count > MAX_RECORDS:
        raise IntakeError("RECORD_COUNT_OUT_OF_BOUNDS")


def load_json_records(path: Path) -> tuple[list[dict[str, Any]], list[str]]:
    """Read a JSON array of strictly shaped records; schema errors are returned."""
    records = json.loads(_read_bytes(path).decode("utf-8"))
    if isinstance(records, dict):
        records = records.get("records")
    if not isinstance(records, list) or not all(isinstance(item, dict) for item in records):
        raise IntakeError("INVALID_INPUT")
    _check_count(len(records))
    errors: list[str] = []
    for index, record in enumerate(records):
        for error in VALIDATOR.iter_errors(record):
            location = ".".join(str(part) for part in error.absolute_path) or "<record>"
            errors.append(f"json[{index}].{location}: {error.message[:160]}")
    return records, errors


def _csv_provenance(row: dict[str, str]) -> dict[str, Any]:
    provenance = {
        "source_id": row["source_id"],
        "captured_at": row["captured_at"],
        "licence": row["licence"],
        "review_status": row["review_status"],
    }
    if row.get("source_url"):
        provenance["source_url"] = row["source_url"]
    if row.get("local_ref"):
        provenance["local_ref"] = row["local_ref"]
    return provenance


def load_csv_records(path: Path) -> tuple[list[dict[str, Any]], list[str]]:
    """Read a strict CSV into the same record shape as the JSON input."""
    text = _read_bytes(path).decode("utf-8")
    reader = csv.DictReader(io.StringIO(text, newline=""), strict=True)
    errors: list[str] = []
    if tuple(reader.fieldnames or ()) != CSV_COLUMNS:
        raise IntakeError("CSV_HEADER_MISMATCH")
    records: list[dict[str, Any]] = []
    for index, row in enumerate(reader):
        if None in row or any(value is None for value in row.values()):
            errors.append(f"csv[{index}]: column count mismatch")
            continue
        if any(len(value) > MAX_TEXT_LENGTH for value in row.values()):
            errors.append(f"csv[{index}]: field exceeds length bound")
            continue
        provenance = _csv_provenance(row)

        def _number(value: str, *, integer: bool = False):
            if not value or value.strip().lower() in UNKNOWN_MARKERS:
                return None
            try:
                number = float(value)
            except ValueError:
                return value
            return int(number) if integer and number.is_integer() else number

        envelope = lambda value, unit=None: ({  # noqa: E731
            **({"unit": unit} if unit is not None else {}),
            "value": value, "provenance": dict(provenance),
        })
        price = {
            "price_tier": row["price_tier"], "currency": row["currency"],
            "market": row["market"], "vat_basis": row["vat_basis"],
            "review_required": row["review_required"].lower() == "true",
            "previous_price_tier": row["previous_price_tier"] or None,
            "source_market": row["source_market"] or None,
            "fx_date": row["fx_date"] or None,
            "fx_rate": float(row["fx_rate"]) if row["fx_rate"] else None,
            "price_adjustment_method": row["price_adjustment_method"] or None,
            "derivation_method": row["derivation_method"] or None,
            "confidence": row["confidence"] or None,
            "provenance": dict(provenance),
        }
        records.append({
            "record_id": row["record_id"],
            "market": row["market"],
            "identity": {
                name: envelope(
                    _number(row.get(name, ""), integer=True)
                    if name == "model_year" else row.get(name, "")
                ) if name not in (
                    "generation", "trim", "variant", "model_year", "powertrain"
                ) or row.get(name) else None
                for name in IDENTITY_TEXT_FIELDS
            },
            "specifications": {
                name: envelope(
                    _number(row[name], integer=(name == "price_minor")),
                    row[f"{name}_unit"],
                ) if row[name] else None
                for name in MEASURES
            },
            "price": price,
        })
    _check_count(len(records))
    for index, record in enumerate(records):
        for error in VALIDATOR.iter_errors(record):
            location = ".".join(str(part) for part in error.absolute_path) or "<record>"
            errors.append(f"csv[{index}].{location}: {error.message[:160]}")
    return records, errors


def _unknown(value: Any) -> bool:
    if value is None:
        return True
    return isinstance(value, str) and value.strip().casefold() in UNKNOWN_MARKERS


def _text(env: dict[str, Any] | None, field: str, reasons: list[str]) -> str | None:
    if env is None:
        return None
    value = env.get("value")
    if _unknown(value):
        return None
    if not isinstance(value, str) or not value.strip() or len(value) > MAX_TEXT_LENGTH:
        reasons.append(f"{field}: unsupported text value")
        return None
    return value.strip()


def _year(env: dict[str, Any] | None, reasons: list[str]) -> int | None:
    if env is None:
        return None
    value = env.get("value")
    if _unknown(value):
        return None
    if isinstance(value, bool) or not isinstance(value, int) or not 1990 <= value <= 2035:
        if isinstance(value, str) and value.strip().isdigit() and 1990 <= int(value) <= 2035:
            return int(value)
        reasons.append("identity.model_year: unsupported value")
        return None
    return value


def _provenance(env: dict[str, Any] | None, field: str, reasons: list[str]) -> dict[str, Any] | None:
    if env is None:
        return None
    provenance = env.get("provenance")
    if not isinstance(provenance, dict):
        reasons.append(f"{field}: missing field-level provenance")
        return None
    source_id = provenance.get("source_id")
    captured_at = provenance.get("captured_at")
    lic = provenance.get("licence")
    status = provenance.get("review_status")
    if not isinstance(source_id, str) or not source_id.strip():
        reasons.append(f"{field}: missing source_id")
    if not isinstance(captured_at, str):
        reasons.append(f"{field}: invalid captured_at")
    else:
        try:
            date.fromisoformat(captured_at)
        except ValueError:
            reasons.append(f"{field}: invalid captured_at")
    if lic not in LICENCES or status not in REVIEW_STATUSES:
        reasons.append(f"{field}: unsupported licence or review status")
    url, local = provenance.get("source_url"), provenance.get("local_ref")
    if bool(url) == bool(local):
        reasons.append(f"{field}: exactly one of source_url or local_ref is required")
    if status == "unverified":
        reasons.append(f"{field}: UNVERIFIED_EVIDENCE")
    return dict(provenance)


def _measure(env: dict[str, Any] | None, name: str, reasons: list[str]) -> tuple[Any, dict[str, Any] | None]:
    if env is None:
        return None, None
    spec = MEASURES[name]
    value = env.get("value")
    provenance = _provenance(env, f"specifications.{name}", reasons)
    if _unknown(value):
        return None, provenance
    unit = env.get("unit")
    if not isinstance(unit, str) or not unit:
        reasons.append(f"specifications.{name}: missing unit")
        return None, provenance
    if unit not in {spec["unit"]}:
        reason = "AMBIGUOUS_UNIT" if any(mark in unit for mark in AMBIGUOUS_MARKS) or unit != unit.strip() \
            else "UNSUPPORTED_UNIT"
        reasons.append(f"specifications.{name}: {reason} {unit!r}; expected {spec['unit']!r}")
        return None, provenance
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        reasons.append(f"specifications.{name}: value must be a finite number")
        return None, provenance
    low, high = spec["bounds"]
    if not low <= value <= high:
        reasons.append(f"specifications.{name}: value outside bounds")
        return None, provenance
    if name == "price_minor":
        if not isinstance(value, int) or isinstance(value, bool):
            reasons.append("specifications.price_minor: minor units must be an integer number of cents")
            return None, provenance
        return int(value), provenance
    return float(value), provenance


def canonical_tuple(record: dict[str, Any]) -> tuple[Any, ...]:
    """Reuse the existing identity normalization to build the documented tuple.

    The ``UNKNOWN`` identity sentinel is converted back to null before slugging,
    so an undocumented generation/trim is never promoted to a real slug.
    """
    identity = record.get("identity") or {}

    def supplied(value: Any) -> Any:
        return None if value in (None, UNKNOWN) else value

    shim = {
        "identity": {
            "make": identity.get("make"),
            "model": identity.get("model"),
            "generation": supplied(identity.get("generation")),
            "variant_name": supplied(identity.get("trim") or identity.get("variant")),
            "model_year_from": identity.get("model_year"),
            "powertrain": supplied(identity.get("powertrain")),
        },
    }
    normalized = normalize_identity(shim, str(record.get("record_id") or "fixture"))
    return tuple(normalized[name] for name in CANONICAL_TUPLE_FIELDS)


def _price_errors(record: dict[str, Any], minor_cents: int | None) -> list[str]:
    price = record.get("price") or {}
    market = record.get("market")
    if price.get("market") is not None and price.get("market") != market:
        return [f"price market {price.get('market')!r} differs from record market {market!r}"]
    if market not in MARKET_CURRENCIES:
        return [f"unsupported market {market!r}"]
    if price.get("currency") != MARKET_CURRENCIES[market]:
        return [f"currency {price.get('currency')!r} is not valid for market {market}"]
    errors = price_tier.validate_tier_transition(
        price.get("previous_price_tier"), price.get("price_tier")
    )
    source_market = price.get("source_market")
    if price.get("price_tier") in {"verified", "derived"} and source_market and source_market != market:
        errors.append("no cross-market promotion: source market differs from record market")
    provenance = price.get("provenance") or {}
    url = provenance.get("source_url")
    if not isinstance(url, str) or not url.startswith(("http://", "https://")):
        errors.append("price provenance must carry an http(s) source_url under the price-tier contract")
    check = {
        "price_tier": price.get("price_tier"),
        "price_value_eur": (minor_cents / 100) if minor_cents is not None else None,
        "currency": price.get("currency"),
        "vat_basis": price.get("vat_basis"),
        "price_confidence": price.get("confidence"),
        "review_required": price.get("review_required") is True,
        "price_source_url": url,
        "price_source_date": provenance.get("captured_at"),
        "source_market": source_market,
        "fx_date": price.get("fx_date"),
        "fx_rate": price.get("fx_rate"),
        "price_adjustment_method": price.get("price_adjustment_method"),
        "derivation_method": price.get("derivation_method"),
    }
    errors.extend(price_tier.validate_price_fields(check))
    return errors


def _conflict_record(record: dict[str, Any]) -> dict[str, Any]:
    """Adapt a canonical record to the identity_conflicts input contract."""
    identity = record["identity"]
    specs = record["specifications"]
    provenance = record["provenance_by_field"].get("identity.make") or {}
    return {
        "variant_id": record["record_id"],
        "identity": {
            "make": identity.get("make"), "model": identity.get("model"),
            "variant": identity.get("trim") or identity.get("variant") or UNKNOWN,
            "variant_name": identity.get("trim") or identity.get("variant") or UNKNOWN,
            "generation": identity.get("generation"),
            "model_year": identity.get("model_year"),
            "powertrain": identity.get("powertrain"),
        },
        "spec": {
            "weight_kg": specs.get("curb_mass_kg"),
            "dimensions": {"length_mm": specs.get("length_mm")},
        },
        "price": {
            "price_tier": record["price"].get("price_tier"),
            "price_value": (specs.get("price_minor_eur") / 100) if specs.get("price_minor_eur") else None,
            "source_url": provenance.get("source_url"),
            "source_date": provenance.get("captured_at"),
            "vat_basis": record["price"].get("vat_basis"),
        },
        "provenance": {"sources": [provenance] if provenance else []},
    }


def build_reports(
    *, json_path: Path | None = None, csv_path: Path | None = None
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Return (intake report, quarantine report). Inputs are never modified."""
    if json_path is None and csv_path is None:
        raise IntakeError("NO_INPUT")
    raw_records: list[tuple[str, int, dict[str, Any]]] = []
    schema_errors: list[str] = []
    inputs: list[dict[str, Any]] = []
    if json_path is not None:
        records, errors = load_json_records(json_path)
        raw_records.extend(("json", index, record) for index, record in enumerate(records))
        schema_errors.extend(errors)
        inputs.append(_descriptor(json_path))
    if csv_path is not None:
        records, errors = load_csv_records(csv_path)
        raw_records.extend(("csv", index, record) for index, record in enumerate(records))
        schema_errors.extend(errors)
        inputs.append(_descriptor(csv_path))
    _check_count(len(raw_records))

    canonical: list[dict[str, Any]] = []
    quarantine: list[dict[str, Any]] = []
    for source, source_index, raw in raw_records:
        record_id = str(raw.get("record_id") or f"{source}:<unknown>")
        reasons = [f"SCHEMA: {error}" for error in schema_errors
                   if error.startswith(f"{source}[{source_index}]")]
        if not isinstance(raw, dict):
            quarantine.append({"record_id": record_id, "source": source,
                               "reasons": ["SCHEMA: record is not an object"]})
            continue
        identity_raw = raw.get("identity") or {}
        specs_raw = raw.get("specifications") or {}
        provenance_by_field: dict[str, Any] = {}
        identity: dict[str, Any] = {}
        for field in ("make", "model"):
            env = identity_raw.get(field)
            provenance_by_field[f"identity.{field}"] = _provenance(env, f"identity.{field}", reasons)
            identity[field] = _text(env, f"identity.{field}", reasons)
        for field in ("generation", "trim", "variant", "powertrain"):
            env = identity_raw.get(field)
            provenance_by_field[f"identity.{field}"] = _provenance(env, f"identity.{field}", reasons)
            identity[field] = _text(env, f"identity.{field}", reasons)
        identity["model_year"] = _year(identity_raw.get("model_year"), reasons)
        identity["generation"] = identity.get("generation") or UNKNOWN
        identity["trim"] = identity.get("trim") or identity.get("variant") or UNKNOWN

        specifications: dict[str, Any] = {}
        for name, spec in MEASURES.items():
            value, field_provenance = _measure(specs_raw.get(name), name, reasons)
            specifications[spec["key"]] = value
            if field_provenance is not None:
                provenance_by_field[f"specifications.{name}"] = field_provenance

        price_raw = raw.get("price") or {}
        price_provenance = _provenance({"provenance": price_raw.get("provenance")}, "price", reasons) \
            if isinstance(price_raw.get("provenance"), dict) else None
        if price_provenance is not None:
            provenance_by_field["price"] = price_provenance
        price_errors = _price_errors(raw, specifications["price_minor_eur"])
        reasons.extend(f"PRICE_TIER: {error}" for error in price_errors)

        if identity["make"] is None or identity["model"] is None:
            reasons.append("IDENTITY: make and model are mandatory")
        if reasons:
            quarantine.append({
                "record_id": record_id,
                "source": source,
                "canonical_tuple": list(canonical_tuple(identity_record(identity, record_id))),
                "reasons": sorted(set(reasons)),
            })
            continue

        record = {
            "record_id": record_id,
            "source": source,
            "market": raw.get("market"),
            "identity": identity,
            "specifications": specifications,
            "price": {
                "price_tier": price_raw.get("price_tier"),
                "market": price_raw.get("market") or raw.get("market"),
                "currency": price_raw.get("currency"),
                "vat_basis": price_raw.get("vat_basis"),
                "source_market": price_raw.get("source_market"),
                "minor_unit": "EUR-cent",
            },
            "provenance_by_field": provenance_by_field,
            "canonical_tuple": list(canonical_tuple(identity_record(identity, record_id))),
            "evidence_status": "accepted",
        }
        canonical.append(record)

    groups: dict[tuple[Any, ...], list[str]] = {}
    for record in canonical:
        groups.setdefault(tuple(record["canonical_tuple"]), []).append(record["record_id"])
    findings = identity_conflicts.detect([_conflict_record(record) for record in canonical])
    conflict_ids = {
        str(value)
        for finding in findings
        for value in finding.get("related_variant_ids", [])
        if value is not None
    }
    for record in canonical:
        reasons: list[str] = []
        key = tuple(record["canonical_tuple"])
        if len(groups[key]) > 1:
            reasons.append(
                "DUPLICATE_IDENTITY: canonical_tuple=" + json.dumps(list(key), sort_keys=True)
            )
        if record["record_id"] in conflict_ids:
            for finding in findings:
                if record["record_id"] in finding.get("related_variant_ids", []):
                    reasons.append(
                        f"IDENTITY_CONFLICT: {finding['recommended_resolution']}"
                        f":{finding['conflicting_field']}"
                    )
        if reasons:
            record["evidence_status"] = "quarantined"
            quarantine.append({
                "record_id": record["record_id"], "source": record["source"],
                "canonical_tuple": list(key), "reasons": sorted(set(reasons)),
            })
    accepted = [record for record in canonical if record["evidence_status"] == "accepted"]
    accepted.sort(key=lambda record: record["record_id"])
    quarantine.sort(key=lambda item: (item["record_id"], item["source"]))

    unverified_counted = sum(
        1 for record in accepted
        if any(
            isinstance(prov, dict)
            and prov.get("review_status") != "owner_reviewed"
            for prov in record["provenance_by_field"].values()
        )
    )
    if unverified_counted != 0:
        raise IntakeError("UNVERIFIED_COUNTED_AS_ACCEPTED")
    report = {
        "schema_version": 1,
        "artifact": "automotive-research-intake",
        "deterministic": True,
        "input_files": inputs,
        "observation_count": len(raw_records),
        "accepted_count": len(accepted),
        "quarantined_count": len(quarantine),
        "duplicate_group_count": sum(1 for ids in groups.values() if len(ids) > 1),
        "canonical_tuple_fields": list(CANONICAL_TUPLE_FIELDS),
        "canonical_tuples": [
            {"tuple": list(key), "record_ids": sorted(ids)}
            for key, ids in sorted(groups.items(), key=lambda item: str(item[0]))
        ],
        "UNVERIFIED_COUNTED_AS_ACCEPTED": unverified_counted,
        "accepted_records": accepted,
        "catalog_writes": 0,
        "staging_writes": 0,
        "provider_calls": 0,
        "network_calls": 0,
        "nexus_reads": 0,
        "source_activations": 0,
        "no_value_inferred": True,
    }
    quarantine_report = {
        "schema_version": 1,
        "artifact": "automotive-research-intake-quarantine",
        "deterministic": True,
        "input_files": inputs,
        "quarantine_count": len(quarantine),
        "records": quarantine,
        "catalog_writes": 0,
        "staging_writes": 0,
        "provider_calls": 0,
    }
    return report, quarantine_report


def identity_record(identity: dict[str, Any], record_id: str) -> dict[str, Any]:
    """Build the transient record used only by canonical_tuple()."""
    return {"record_id": record_id, "identity": identity}


def safe_report_path(path: Path, root: Path = ROOT) -> Path:
    resolved = path.resolve()
    blocked = [(root / "catalog").resolve(), (root / "staging").resolve()]
    if any(resolved == prefix or prefix in resolved.parents for prefix in blocked):
        raise IntakeError("UNSAFE_REPORT_PATH")
    allowed = [(root / "docs/research").resolve(), (root / "docs/operations").resolve()]
    if not any(resolved == base or base in resolved.parents for base in allowed):
        raise IntakeError("UNSAFE_REPORT_PATH")
    return resolved


def _write(path: Path, payload: dict[str, Any]) -> None:
    target = safe_report_path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", type=Path, dest="json_path")
    parser.add_argument("--csv", type=Path, dest="csv_path")
    parser.add_argument("--report", type=Path)
    parser.add_argument("--quarantine", type=Path)
    parser.add_argument("--check", action="store_true", help="validate only; write nothing")
    args = parser.parse_args(argv)
    if args.check and (args.report is not None or args.quarantine is not None):
        parser.error("--check must not be combined with output paths")
    if not args.check and (args.report is None or args.quarantine is None):
        parser.error("--report and --quarantine are required unless --check is set")
    try:
        report, quarantine_report = build_reports(
            json_path=args.json_path, csv_path=args.csv_path
        )
        if not args.check:
            _write(args.report, report)
            _write(args.quarantine, quarantine_report)
    except (IntakeError, json.JSONDecodeError, csv.Error) as exc:
        code = exc.code if isinstance(exc, IntakeError) else "INVALID_INPUT"
        print(f"AUTOMOTIVE_RESEARCH_INTAKE_BLOCKED: {code}", file=sys.stderr)
        return 3
    print(json.dumps({
        "observation_count": report["observation_count"],
        "accepted_count": report["accepted_count"],
        "quarantined_count": report["quarantined_count"],
        "UNVERIFIED_COUNTED_AS_ACCEPTED": report["UNVERIFIED_COUNTED_AS_ACCEPTED"],
        "catalog_writes": 0,
    }, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
