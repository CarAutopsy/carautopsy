"""Read-only adapter: pilot staging records -> specification-ingestion input.

Reads the original staging JSON files only. Unknown, ambiguous, or unsupported
values remain null. No identity, specification, provenance, licence, or
confidence value is inferred. No catalog, staging, network, provider, or
secret operation is performed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
EXPECTED_STAGING_COUNT = 48

POWERTRAINS = {
    "petrol", "diesel", "hybrid", "phev", "bev", "fcev",
    "mild_hybrid", "plugin_hybrid",
}
DRIVETRAINS = {"fwd", "rwd", "awd", "4wd"}
BODY_STYLES = {
    "hatchback", "sedan", "suv", "crossover", "mpv", "coupe",
    "wagon", "van", "pickup",
}
CONFIDENCES = {"low", "medium", "high"}


class AdapterError(RuntimeError):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise AdapterError("INVALID_INPUT") from exc


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def variant_id_from_filename(filename: str) -> str:
    name = Path(filename).name
    if name.endswith(".json"):
        name = name[:-5]
    if not name:
        raise AdapterError("EMPTY_VARIANT_ID")
    return name


def _optional_enum(value: Any, allowed: set[str], *, lower: bool = False) -> Any:
    if not isinstance(value, str):
        return None
    candidate = value.strip().lower() if lower else value.strip()
    return candidate if candidate in allowed else None


def adapt_record(raw: dict[str, Any], filename: str) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise AdapterError("INVALID_RECORD")

    source_id = raw.get("source_id")
    if source_id == "none":
        source_id = None

    source_url = raw.get("source_url")
    if not isinstance(source_url, str) or not source_url.startswith(("http://", "https://")):
        source_url = None

    retrieval_date = raw.get("source_date")
    if not isinstance(retrieval_date, str) or len(retrieval_date) != 10:
        retrieval_date = None

    powertrain = raw.get("powertrain")
    if not isinstance(powertrain, str) or powertrain.strip() not in POWERTRAINS:
        powertrain = None

    drivetrain = _optional_enum(raw.get("drivetrain"), DRIVETRAINS, lower=True)
    body_style = _optional_enum(raw.get("body_style"), BODY_STYLES, lower=True)
    confidence = _optional_enum(raw.get("confidence"), CONFIDENCES, lower=True)

    battery = raw.get("battery_capacity_usable_kwh")
    if not isinstance(battery, (int, float)) or isinstance(battery, bool):
        battery = None

    electric_range = raw.get("wltp_range_km")
    if not isinstance(electric_range, (int, float)) or isinstance(electric_range, bool):
        electric_range = None

    return {
        "variant_id": variant_id_from_filename(filename),
        "identity": {
            "make": raw.get("brand"),
            "model": raw.get("model"),
            "variant": raw.get("variant"),
            "model_year": raw.get("model_year"),
            "body_style": body_style,
            "powertrain": powertrain,
            "fuel_type": None,
            "drivetrain": drivetrain,
            "transmission": None,
            "model_specific_id": None,
        },
        "specifications": {
            "battery_capacity_kwh": battery,
            "electric_range_km": electric_range,
            "dimensions": None,
            "weight_kg": None,
            "seats": raw.get("seating_capacity"),
        },
        "provenance": {
            "source_id": source_id,
            "source_url": source_url,
            "retrieval_date": retrieval_date,
            "source_type": None,
            "license_attribution_status": None,
            "confidence": confidence,
            "limitation": "; ".join(raw.get("gaps") or []),
        },
        "raw": dict(raw),
    }


def validate_adapted_batch(
    records: list[dict[str, Any]],
    *,
    expected_count: int = EXPECTED_STAGING_COUNT,
) -> list[str]:
    errors: list[str] = []
    if len(records) != expected_count:
        errors.append(f"expected exactly {expected_count} staging records, got {len(records)}")

    ids = [record.get("variant_id") for record in records]
    if len(set(ids)) != len(ids):
        errors.append("duplicate derived variant_id")

    for record in records:
        label = record.get("variant_id") or "<unknown>"
        identity = record.get("identity") or {}
        if not identity.get("make"):
            errors.append(f"{label}: missing brand")
        if not identity.get("model"):
            errors.append(f"{label}: missing model")
        if not isinstance(record.get("raw"), dict):
            errors.append(f"{label}: raw record missing")

    return errors


def generate(input_dir: Path, *, expected_count: int = EXPECTED_STAGING_COUNT) -> dict[str, Any]:
    if not input_dir.is_dir():
        raise AdapterError("INVALID_INPUT_DIR")

    all_files = sorted(input_dir.glob("*.json"))
    files: list[Path] = []
    skipped: list[dict[str, str]] = []

    for path in all_files:
        payload = _read_json(path)
        if isinstance(payload, list):
            skipped.append({
                "path": str(path),
                "reason": "aggregate_snapshot_not_individual_record",
                "read_only": True,
            })
            continue
        files.append(path)

    if len(files) != expected_count:
        raise AdapterError(
            f"COUNT_MISMATCH: expected {expected_count}, found {len(files)}"
        )

    records: list[dict[str, Any]] = []
    inputs: list[dict[str, Any]] = []

    for path in files:
        raw = _read_json(path)
        records.append(adapt_record(raw, path.name))
        inputs.append({
            "path": str(path),
            "sha256": _sha256(path),
            "read_only": True,
        })

    records.sort(key=lambda record: str(record.get("variant_id") or ""))
    if skipped:
        inputs.extend([
            {
                "path": item["path"],
                "reason": item["reason"],
                "read_only": True,
            }
            for item in skipped
        ])
    errors = validate_adapted_batch(records, expected_count=expected_count)
    if errors:
        raise AdapterError("VALIDATION_FAILED: " + " | ".join(errors[:5]))

    return {
        "schema_version": 1,
        "artifact": "staging-specification-input-adapter",
        "deterministic": True,
        "input_files": inputs,
        "observation_count": len(records),
        "observations": [
            {key: value for key, value in record.items() if key != "raw"}
            for record in records
        ],
        "skipped_files": skipped,
        "records": records,
        "catalog_writes": 0,
        "staging_writes": 0,
        "provider_calls": 0,
        "source_records_modified": False,
        "no_value_inferred": True,
    }


def safe_report_path(path: Path, root: Path = ROOT) -> Path:
    resolved = path.resolve()
    blocked = [
        (root / "catalog").resolve(),
        (root / "catalog/variants").resolve(),
        (root / "staging").resolve(),
    ]
    if any(resolved == prefix or prefix in resolved.parents for prefix in blocked):
        raise AdapterError("UNSAFE_REPORT_PATH")

    allowed = [
        (root / "docs/research").resolve(),
        (root / "docs/operations").resolve(),
    ]
    if not any(resolved == base or base in resolved.parents for base in allowed):
        raise AdapterError("UNSAFE_REPORT_PATH")
    return resolved


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, required=True)
    parser.add_argument("--tool-input", type=Path, required=True)
    parser.add_argument("--expected-count", type=int, default=EXPECTED_STAGING_COUNT)
    args = parser.parse_args(argv)

    try:
        payload = generate(args.input_dir, expected_count=args.expected_count)
        target = safe_report_path(args.tool_input)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "artifact": "staging-specification-input",
                    "deterministic": True,
                    "input_files": payload["input_files"],
                    "observation_count": payload["observation_count"],
                    "observations": payload["observations"],
                    "candidates": payload["observations"],
                    "skipped_files": payload["skipped_files"],
                    "catalog_writes": 0,
                    "staging_writes": 0,
                    "provider_calls": 0,
                    "no_value_inferred": True,
                },
                indent=2,
                ensure_ascii=False,
                sort_keys=True,
            ) + "\n",
            encoding="utf-8",
        )
    except AdapterError as exc:
        print(f"STAGING_SPEC_ADAPTER_BLOCKED: {exc.code}", file=sys.stderr)
        return 3

    print(json.dumps({
        "observation_count": payload["observation_count"],
        "catalog_writes": payload["catalog_writes"],
        "staging_writes": payload["staging_writes"],
        "provider_calls": payload["provider_calls"],
    }, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
