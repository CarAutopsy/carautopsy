"""Build the owner-approval proposal for the EEA mass-mapping correction.

Reads catalog/variants/ read-only and emits docs/research/
eea-mass-correction-proposal-20261130.json. This script never writes to the
catalog: the owner applies corrections in a separate batch PR.

Background: the EEA CO2 microdata column "m (kg)" is the mass of the vehicle in
running order and "Mt" is the WLTP test mass. Both were previously mapped into
statutory registration fields, "m (kg)" into
dimensions.max_permissible_mass_kg and "Mt" into dimensions.own_weight_kg. That
inverted the mass relationship for every affected record and let rows pass the
catalog gate on values the source never stated.

Offline only: no network call, no provider call, no catalog write.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CATALOG_VARIANTS = ROOT / "catalog" / "variants"
DEFAULT_OUT = ROOT / "docs" / "research" / "eea-mass-correction-proposal-20261130.json"

PROPOSAL_ID = "eea-mass-correction-20261130"
WORK_ORDER = "CA-QWEN-EEA-MASS-20261130"
PREPARED_AT = "2026-11-30"
SOURCE_ID = "eea-co2-mrv"
SOURCE_URL = "https://www.eea.europa.eu/data-and-maps/data/co2-cars-emission-20"
SOURCE_LICENSE = "CC BY 4.0"

RUNNING_ORDER_COLUMN = "m (kg)"
TEST_MASS_COLUMN = "Mt"

# Derived fields baked into the committed catalog records were computed from the
# fabricated masses. Correcting dimensions alone would leave those records
# asserting a gate result that no longer holds, so they must be recomputed.
STALE_DERIVED_FIELDS = ("gate", "tco_ready")

POST_CORRECTION_ACTIONS = [
    "Recompute the gate block for every corrected record. Do not carry over "
    "gate.passed=true: it was derived from the fabricated masses and is stale.",
    "Recompute tco_ready. It stays false while max_permissible_mass_kg is null.",
    "Re-run scripts/validate_catalog.py without arguments, then re-run "
    "scripts/catalog_quality.py with a fixed --now after the batch is applied, "
    "and record the exact counts.",
    "Re-run scripts/propose_eea_mass_correction.py --check. It must then report "
    "the proposal as stale, at which point this artifact can be retired.",
]

FIELD_MAPPING: dict[str, Any] = {
    "dimensions.mass_in_running_order_kg": {
        "eea_column": RUNNING_ORDER_COLUMN,
        "action": "populate",
        "populate_from": "dimensions.max_permissible_mass_kg",
        "reason": "EEA 'm (kg)' is the mass of the vehicle in running order.",
    },
    "dimensions.test_mass_kg": {
        "eea_column": TEST_MASS_COLUMN,
        "action": "populate",
        "populate_from": "dimensions.own_weight_kg",
        "reason": "EEA 'Mt' is the WLTP laboratory test mass, not a registration weight.",
    },
    "dimensions.max_permissible_mass_kg": {
        "eea_column": None,
        "action": "set_null",
        "reason": "EEA microdata has no technically permissible maximum laden mass column. "
                  "The value present today is the running-order mass and must not be kept.",
    },
    "dimensions.own_weight_kg": {
        "eea_column": None,
        "action": "set_null",
        "reason": "Owner decision 2026-11-30: do not derive Eigengewicht by subtracting a "
                  "driver mass from any EEA column. Left null until a registration-grade "
                  "source supplies it.",
    },
}


def _mass(record: dict[str, Any], field: str) -> float | None:
    dimensions = record.get("dimensions")
    if not isinstance(dimensions, dict):
        return None
    value = dimensions.get(field)
    return None if value is None else float(value)


def eea_record_id(record: dict[str, Any]) -> str | None:
    """Resolve the EEA row ID without trusting the variant_id slug alone."""
    source_fields = record.get("source_fields")
    if isinstance(source_fields, dict) and source_fields.get("record_id"):
        return str(source_fields["record_id"])
    provenance = record.get("provenance")
    if isinstance(provenance, dict):
        for source in provenance.get("sources") or []:
            if isinstance(source, dict) and source.get("record_id"):
                return str(source["record_id"])
    variant_id = str(record.get("variant_id", ""))
    parts = variant_id.split("-")
    if len(parts) >= 2 and parts[0] == "eea" and parts[1].isdigit():
        return parts[1]
    return None


def validate_variants_dir(variants_dir: Path) -> Path:
    """Normalize variants_dir and fail if it does not exist or is not a directory."""
    resolved = Path(variants_dir).resolve()
    if not resolved.exists() or not resolved.is_dir():
        raise FileNotFoundError(f"variants directory does not exist: {variants_dir}")
    return resolved


def validate_output_path(
    out_path: Path,
    catalog_dir: Path | None = None,
    variants_dir: Path | None = None,
) -> Path:
    """Reject output paths (including symlinks) inside the catalog or selected variants_dir."""
    target_catalog = (ROOT / "catalog" if catalog_dir is None else Path(catalog_dir)).resolve()
    resolved = Path(out_path).resolve()
    if resolved == target_catalog or resolved.is_relative_to(target_catalog):
        raise ValueError(
            f"refusing to write proposal inside catalog directory: {out_path} -> {resolved}"
        )
    if variants_dir is not None:
        resolved_variants = Path(variants_dir).resolve()
        if resolved == resolved_variants or resolved.is_relative_to(resolved_variants):
            raise ValueError(
                f"refusing to write proposal inside variants directory: {out_path} -> {resolved}"
            )
    return resolved


def _is_legacy_eea_statutory_mass(
    record: dict[str, Any],
    old_max: float | None,
    old_own: float | None,
) -> bool:
    """Return True if statutory masses are provably legacy EEA values; False if
    explicitly backed by a non-EEA/registration-grade source; raise ValueError
    on ambiguous or partial records so registration-grade values are never relabeled.
    """
    provenance = record.get("provenance")
    sources = provenance.get("sources") if isinstance(provenance, dict) else None
    source_ids = {
        str(src["source_id"])
        for src in (sources or [])
        if isinstance(src, dict) and src.get("source_id")
    }
    non_eea_sources = source_ids - {SOURCE_ID}
    if non_eea_sources:
        return False

    variant_id = record.get("variant_id", "<unknown>")
    if SOURCE_ID not in source_ids:
        raise ValueError(
            f"{variant_id}: missing explicit '{SOURCE_ID}' provenance; refusing to relabel statutory mass"
        )
    if (
        _mass(record, "mass_in_running_order_kg") is not None
        or _mass(record, "test_mass_kg") is not None
    ):
        raise ValueError(
            f"{variant_id}: record already carries honest EEA mass fields alongside statutory mass "
            "without non-EEA provenance; refusing to relabel"
        )
    if old_max is None or old_own is None:
        raise ValueError(
            f"{variant_id}: partial statutory mass pair (max={old_max}, own={old_own}) cannot be "
            "proven to belong to the legacy EEA cohort; refusing to relabel"
        )
    source_fields = record.get("source_fields")
    raw_mass = (
        None
        if not isinstance(source_fields, dict) or source_fields.get("mass_kg") is None
        else float(source_fields["mass_kg"])
    )
    if raw_mass is None or old_max != raw_mass:
        raise ValueError(
            f"{variant_id}: max_permissible_mass_kg ({old_max}) does not match "
            f"source_fields.mass_kg ({raw_mass}); refusing to relabel"
        )
    if old_max >= old_own:
        raise ValueError(
            f"{variant_id}: non-inverted statutory masses (max={old_max}, own={old_own}) lack "
            "field-level proof that own_weight_kg came from EEA Mt; refusing to relabel"
        )
    return True


def collect_records(variants_dir: Path = CATALOG_VARIANTS) -> list[dict[str, Any]]:
    """Build one proposal entry per affected catalog record, sorted for determinism."""
    resolved_dir = validate_variants_dir(variants_dir)
    entries: list[dict[str, Any]] = []
    for path in sorted(resolved_dir.glob("*.json")):
        record = json.loads(path.read_text(encoding="utf-8"))
        variant_id = record.get("variant_id")
        if not isinstance(variant_id, str) or not variant_id.startswith("eea-"):
            continue
        old_max = _mass(record, "max_permissible_mass_kg")
        old_own = _mass(record, "own_weight_kg")
        if old_max is None and old_own is None:
            continue
        if not _is_legacy_eea_statutory_mass(record, old_max, old_own):
            continue
        violation = (
            old_max is not None and old_own is not None and old_max < old_own
        )
        proposed: dict[str, Any] = {
            "mass_in_running_order_kg": old_max,
            "test_mass_kg": old_own,
            "max_permissible_mass_kg": None,
            "own_weight_kg": None,
        }
        if path.is_relative_to(ROOT):
            catalog_path = str(path.relative_to(ROOT)).replace("\\", "/")
        else:
            catalog_path = str(path.relative_to(resolved_dir)).replace("\\", "/")
        entries.append({
            "variant_id": variant_id,
            "catalog_path": catalog_path,
            "eea_record_id": eea_record_id(record),
            "source_id": SOURCE_ID,
            "old_values": {
                "dimensions.max_permissible_mass_kg": old_max,
                "dimensions.own_weight_kg": old_own,
            },
            "proposed_values": {
                f"dimensions.{key}": value for key, value in sorted(proposed.items())
            },
            "source_columns": {
                "dimensions.mass_in_running_order_kg": RUNNING_ORDER_COLUMN,
                "dimensions.test_mass_kg": TEST_MASS_COLUMN,
                "dimensions.max_permissible_mass_kg": None,
                "dimensions.own_weight_kg": None,
            },
            "invariant_violated": violation,
            "invariant": "dimensions.max_permissible_mass_kg >= dimensions.own_weight_kg",
            "inversion_kg": None if not violation else round(old_own - old_max, 3),
            "action": "replace_dimensions_and_recompute_derived",
            "stale_derived_fields": {
                field: record.get(field) for field in STALE_DERIVED_FIELDS
            },
            "stale_gate_passed": bool((record.get("gate") or {}).get("passed")),
        })
    return entries


def build_proposal(variants_dir: Path = CATALOG_VARIANTS) -> dict[str, Any]:
    resolved_dir = validate_variants_dir(variants_dir)
    entries = collect_records(resolved_dir)
    missing_id = sorted(e["variant_id"] for e in entries if not e["eea_record_id"])
    if missing_id:
        raise ValueError(f"records without a resolvable EEA row ID: {missing_id}")
    return {
        "proposal_id": PROPOSAL_ID,
        "work_order": WORK_ORDER,
        "prepared_at": PREPARED_AT,
        "status": "PROPOSED_AWAITING_OWNER_APPROVAL",
        "catalog_written": False,
        "requires_owner_approval": True,
        "network_calls": 0,
        "source": {
            "source_id": SOURCE_ID,
            "url": SOURCE_URL,
            "license": SOURCE_LICENSE,
            "columns_used": [RUNNING_ORDER_COLUMN, TEST_MASS_COLUMN],
        },
        "finding": "EEA 'm (kg)' (mass in running order) was mapped to "
                   "dimensions.max_permissible_mass_kg and 'Mt' (WLTP test mass) to "
                   "dimensions.own_weight_kg, inverting the mass relationship and making "
                   "affected variants pass the catalog gate on values the source never stated.",
        "field_mapping": FIELD_MAPPING,
        "post_correction_actions": POST_CORRECTION_ACTIONS,
        "summary": {
            "catalog_variants_scanned": len(list(resolved_dir.glob("*.json"))),
            "records_in_proposal": len(entries),
            "invariant_violations": sum(1 for e in entries if e["invariant_violated"]),
            "records_with_eea_row_id": sum(1 for e in entries if e["eea_record_id"]),
            "records_with_stale_gate_passed": sum(
                1 for e in entries if e["stale_gate_passed"]
            ),
        },
        "records": entries,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--variants-dir", type=Path, default=CATALOG_VARIANTS)
    parser.add_argument("--check", action="store_true",
                        help="verify the committed proposal is up to date, write nothing")
    args = parser.parse_args(argv)

    try:
        proposal = build_proposal(args.variants_dir)
    except (ValueError, OSError, json.JSONDecodeError) as exc:
        print(f"eea-mass-correction-proposal: {exc}", file=sys.stderr)
        return 2
    payload = json.dumps(proposal, indent=2, sort_keys=True, ensure_ascii=False) + "\n"

    if args.check:
        if not args.out.exists():
            print(f"eea-mass-correction-proposal: missing {args.out}", file=sys.stderr)
            return 1
        if args.out.read_text(encoding="utf-8") != payload:
            print("eea-mass-correction-proposal: committed proposal is stale", file=sys.stderr)
            return 1
        print(f"eea-mass-correction-proposal: up to date, {proposal['summary']['records_in_proposal']} records")
        return 0

    try:
        resolved_out = validate_output_path(args.out, variants_dir=args.variants_dir)
    except (ValueError, OSError) as exc:
        print(f"eea-mass-correction-proposal: {exc}", file=sys.stderr)
        return 2

    resolved_out.parent.mkdir(parents=True, exist_ok=True)
    resolved_out.write_text(payload, encoding="utf-8")
    summary = proposal["summary"]
    print(f"wrote {resolved_out.relative_to(ROOT) if resolved_out.is_relative_to(ROOT) else resolved_out}")
    print(f"records: {summary['records_in_proposal']} "
          f"violations: {summary['invariant_violations']} "
          f"scanned: {summary['catalog_variants_scanned']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
