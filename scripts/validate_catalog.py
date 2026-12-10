"""Validate the structural contract of every vehicle catalog JSON record."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any, Iterable

from jsonschema import Draft7Validator
from jsonschema.exceptions import SchemaError


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engine.field_provenance import claims_verified, evidence_findings, requires_field_provenance  # noqa: E402

DEFAULT_SCHEMA = ROOT / "schemas" / "vehicle-variant.schema.json"
DEFAULT_CATALOG = ROOT / "catalog" / "variants"
MIN_PASSENGER_EV_BATTERY_WH = 500
MAX_PASSENGER_EV_BATTERY_WH = 300_000


def _validate_battery_capacities(record: dict[str, Any], path: Path) -> list[str]:
    """Reject implausible or inverted traction battery capacities expressed in Wh."""
    energy = record.get("energy")
    if not isinstance(energy, dict):
        return []
    errors: list[str] = []
    parsed: dict[str, float] = {}
    for field in ("battery_usable_wh", "battery_gross_wh"):
        value = energy.get(field)
        if value is None:
            continue
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            errors.append(f"{path}: energy.{field}: must be a finite numeric value in Wh")
            continue
        if value < MIN_PASSENGER_EV_BATTERY_WH or value > MAX_PASSENGER_EV_BATTERY_WH:
            errors.append(
                f"{path}: energy.{field}: implausible battery capacity {value} Wh "
                f"(expected {MIN_PASSENGER_EV_BATTERY_WH}..{MAX_PASSENGER_EV_BATTERY_WH} Wh)"
            )
            continue
        parsed[field] = float(value)
    usable = parsed.get("battery_usable_wh")
    gross = parsed.get("battery_gross_wh")
    if usable is not None and gross is not None and usable > gross:
        errors.append(
            f"{path}: energy.battery_usable_wh ({usable} Wh) exceeds "
            f"energy.battery_gross_wh ({gross} Wh)"
        )
    return errors


def validate_catalog(
    catalog_dir: Path = DEFAULT_CATALOG,
    schema_path: Path = DEFAULT_SCHEMA,
) -> list[str]:
    """Return actionable validation errors; an empty list means success."""
    errors: list[str] = []

    try:
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
        Draft7Validator.check_schema(schema)
        validator = Draft7Validator(schema)
    except (OSError, json.JSONDecodeError, ValueError, SchemaError) as exc:
        return [f"Schema error ({schema_path}): {exc}"]

    if not catalog_dir.is_dir():
        return [f"Catalog directory does not exist: {catalog_dir}"]

    files = sorted(catalog_dir.glob("*.json"))
    if not files:
        return [f"No vehicle JSON files found in {catalog_dir}"]

    seen_ids: dict[str, Path] = {}
    seen_aliases: dict[str, tuple[str | None, Path]] = {}
    for path in files:
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"{path}: invalid JSON: {exc}")
            continue

        if not isinstance(record, dict):
            errors.append(f"{path}: record must be a JSON object")
            continue

        for error in sorted(validator.iter_errors(record), key=lambda item: list(map(str, item.path))):
            location = ".".join(str(part) for part in error.absolute_path) or "<root>"
            errors.append(f"{path}: {location}: {error.message}")

        errors.extend(_validate_battery_capacities(record, path))
        errors.extend(f"{path}: {finding}" for finding in evidence_findings(record, verified=requires_field_provenance(record)))

        variant_id = record.get("variant_id")
        if isinstance(variant_id, str) and variant_id:
            previous = seen_ids.get(variant_id)
            if previous is not None:
                errors.append(f"{path}: duplicate variant_id '{variant_id}' also used by {previous}")
            else:
                seen_ids[variant_id] = path
            alias_owner = seen_aliases.get(variant_id)
            if alias_owner is not None:
                errors.append(f"{path}: variant_id '{variant_id}' collides with alias in {alias_owner[1]}")

        aliases = record.get("aliases")
        if aliases is not None:
            if not isinstance(aliases, list):
                errors.append(f"{path}: aliases must be a list of strings")
            else:
                local_aliases: set[str] = set()
                for alias in aliases:
                    if not isinstance(alias, str) or not alias.strip():
                        errors.append(f"{path}: aliases entries must be non-empty strings")
                        continue
                    if alias == variant_id:
                        errors.append(f"{path}: alias '{alias}' duplicates variant_id")
                        continue
                    if alias in local_aliases:
                        errors.append(f"{path}: duplicate alias '{alias}' in record")
                        continue
                    local_aliases.add(alias)
                    if alias in seen_ids:
                        errors.append(f"{path}: alias '{alias}' collides with variant_id in {seen_ids[alias]}")
                    elif alias in seen_aliases:
                        errors.append(f"{path}: duplicate alias '{alias}' also used by {seen_aliases[alias][1]}")
                    else:
                        seen_aliases[alias] = (variant_id if isinstance(variant_id, str) else None, path)

    return errors


def main(argv: Iterable[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog-dir", type=Path, default=DEFAULT_CATALOG)
    parser.add_argument("--schema", type=Path, default=DEFAULT_SCHEMA)
    args = parser.parse_args(argv)

    errors = validate_catalog(args.catalog_dir, args.schema)
    if errors:
        print(f"Catalog validation failed with {len(errors)} error(s):", file=sys.stderr)
        for error in errors:
            print(f"- {error}", file=sys.stderr)
        return 1

    count = len(list(args.catalog_dir.glob("*.json")))
    print(f"Catalog validation passed: {count} vehicle record(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
