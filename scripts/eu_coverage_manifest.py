"""Machine-readable European vehicle coverage manifest (A12).

The manifest separates raw EEA records, canonical configurations, verified
specifications, verified prices and TCO-ready records. It never counts a
provisional/candidate record as verified and performs no network or catalog
write. Targets are 100 model families and 1,000 distinct configurations.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import catalog_quality  # noqa: E402
from engine.field_provenance import evidence_findings  # noqa: E402

TARGET_FAMILIES = 100
TARGET_CONFIGURATIONS = 1000
DEFAULT_NOW = "2026-12-03T00:00:00Z"
DEFAULT_OUT = ROOT / "docs" / "data-sources" / "eu-coverage-manifest.json"
PRIORITY_MANIFEST = ROOT / "data" / "autobahn" / "eu_top100_manifest.json"
VERIFIED_CONFIDENCE = {"official", "high", "medium"}


def _load_priority_manifest() -> dict[str, Any]:
    document = json.loads(PRIORITY_MANIFEST.read_text(encoding="utf-8"))
    families = document.get("priority_families")
    if (document.get("target_families") != TARGET_FAMILIES
            or document.get("target_configurations") != TARGET_CONFIGURATIONS):
        raise ValueError("priority manifest targets disagree with the coverage contract")
    if not isinstance(families, list) or len(families) != 25:
        raise ValueError("priority manifest must define exactly 25 Tier-1 families")
    if document.get("unranked_slots_remaining") != 75:
        raise ValueError("priority manifest must leave exactly 75 unranked slots")
    return document


def _record_verified_price(record: dict[str, Any]) -> bool:
    verification = record.get("price_verification") or {}
    return (
        verification.get("price_precision") == "variant_level"
        and isinstance(verification.get("purchase_price_excl_vat_eur"), (int, float))
        and verification.get("tco_ready") is True
        and not evidence_findings(record, verified=True, market=(record.get('market') or ((record.get('offers') or [{}])[0].get('market'))))
    )


def _record_verified_spec(record: dict[str, Any], coverage: dict[str, Any],
                          confidence: dict[str, Any]) -> bool:
    return (
        not coverage.get("critical_missing_fields")
        and confidence.get("tier") in VERIFIED_CONFIDENCE
        and not evidence_findings(record, verified=True, market=(record.get('market') or ((record.get('offers') or [{}])[0].get('market'))))
    )


def build_manifest(*, catalog_dir: Path = ROOT / "catalog" / "variants",
                   now: str | datetime = DEFAULT_NOW) -> dict[str, Any]:
    moment = (datetime.fromisoformat(now.replace("Z", "+00:00"))
              if isinstance(now, str) else now)
    if moment.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    report = catalog_quality.build_report(catalog_dir=catalog_dir, now=moment.astimezone(UTC))
    paths = sorted(catalog_dir.glob("*.json"))
    records = {
        str(json.loads(path.read_text(encoding="utf-8")).get("variant_id")): json.loads(
            path.read_text(encoding="utf-8"))
        for path in paths
    }

    families: dict[tuple[str, str], dict[str, Any]] = {}
    family_keys: dict[tuple[str, str], set[str]] = defaultdict(set)
    verified_spec_ids: set[str] = set()
    verified_price_ids: set[str] = set()
    tco_ready_ids: set[str] = set()
    missing_breakdown: Counter = Counter()
    gate_passed_count = 0
    stale_inverted_mass_count = 0
    raw_eea = 0
    for variant_id, details in report["variants"].items():
        identity = details["identity"]
        make = identity.get("make_slug") or "unknown"
        model = identity.get("model_slug") or "unknown"
        key = (make, model)
        family = families.setdefault(key, {
            "make": make, "model": model,
            "raw_records": 0, "canonical_configurations": 0,
            "verified_specifications": 0, "verified_prices": 0,
            "tco_ready": 0, "missing_fields": Counter(),
        })
        record = records.get(variant_id, {})
        family["raw_records"] += 1
        if any((source or {}).get("source_id") == "eea-co2-mrv"
               for source in (record.get("provenance") or {}).get("sources", [])):
            raw_eea += 1
        missing = details["coverage"].get("critical_missing_fields", [])
        family["missing_fields"].update(missing)
        missing_breakdown.update(missing)
        if (record.get("gate") or {}).get("passed") is True:
            gate_passed_count += 1
        dimensions = record.get("dimensions") or {}
        maximum = dimensions.get("max_permissible_mass_kg")
        own = dimensions.get("own_weight_kg")
        if (isinstance(maximum, (int, float)) and isinstance(own, (int, float))
                and float(own) > float(maximum)):
            stale_inverted_mass_count += 1
        if _record_verified_spec(record, details["coverage"], details["confidence"]):
            verified_spec_ids.add(variant_id)
            family["verified_specifications"] += 1
        if _record_verified_price(record):
            verified_price_ids.add(variant_id)
            family["verified_prices"] += 1
        if record.get("tco_ready") is True and not evidence_findings(record, verified=True, market=(record.get('market') or ((record.get('offers') or [{}])[0].get('market')))):
            tco_ready_ids.add(variant_id)
            family["tco_ready"] += 1
        if record.get("deduplication_role") != "duplicate":
            family_keys[key].add(variant_id)

    configuration_ids = {
        variant_id
        for variant_id in report["variants"]
        if records.get(variant_id, {}).get("deduplication_role") != "duplicate"
    }
    canonical_key_count = len({
        details["identity"]["canonical_key"]
        for variant_id, details in report["variants"].items()
        if records.get(variant_id, {}).get("deduplication_role") != "duplicate"
    })
    families_out = []
    for key in sorted(families):
        family = families[key]
        family["canonical_configurations"] = len(family_keys[key])
        family["missing_fields"] = [
            {"field": field, "count": count}
            for field, count in family["missing_fields"].most_common()
        ]
        family["verified_specification_ratio"] = round(
            family["verified_specifications"] / max(family["canonical_configurations"], 1), 4)
        family["gap_priority"] = (
            "P1" if family["verified_specifications"] == 0
            else "P2" if family["verified_specifications"] < family["canonical_configurations"]
            else "P3"
        )
        families_out.append(family)
    families_out.sort(key=lambda row: (row["gap_priority"], -len(row["missing_fields"]),
                                       row["make"], row["model"]))

    priority = _load_priority_manifest()
    catalog_families = {(row["make"], row["model"]) for row in families_out}
    priority_out = []
    for item in priority["priority_families"]:
        make_slug = catalog_quality.slugify(item.get("make"))
        model_slug = catalog_quality.slugify(item.get("model"))
        covered = (make_slug, model_slug) in catalog_families
        priority_out.append({
            "family_id": item.get("family_id"),
            "make": item.get("make"),
            "model": item.get("model"),
            "covered": covered,
            "canonical_configurations": next(
                (row["canonical_configurations"] for row in families_out
                 if (row["make"], row["model"]) == (make_slug, model_slug)), 0),
        })
    priority_covered = sum(1 for item in priority_out if item["covered"])

    manifest = {
        "schema_version": 1,
        "artifact": "eu-vehicle-coverage-manifest",
        "evaluation_time": moment.astimezone(UTC).isoformat(),
        "targets": {"model_families": TARGET_FAMILIES,
                    "distinct_configurations": TARGET_CONFIGURATIONS},
        "separation": {
            "raw_eea_records": raw_eea,
            "raw_catalog_records": len(records),
            "canonical_configurations": len(configuration_ids),
            "identity_canonical_keys": canonical_key_count,
            "verified_specifications": len(verified_spec_ids),
            "verified_prices": len(verified_price_ids),
            "tco_ready_records": len(tco_ready_ids),
        },
        "achieved": {
            "model_families": len(families),
            "distinct_configurations": len(configuration_ids),
            "family_target_met": len(families) >= TARGET_FAMILIES,
            "configuration_target_met": len(configuration_ids) >= TARGET_CONFIGURATIONS,
        },
        "ranking": {
            "ranking_status": priority.get("ranking_status"),
            "priority_families_defined": len(priority_out),
            "priority_families_covered": priority_covered,
            "unranked_slots_remaining": priority.get("unranked_slots_remaining"),
            "configs_to_target_gap": max(0, TARGET_CONFIGURATIONS - len(configuration_ids)),
            "gate_passed_count": gate_passed_count,
            "stale_inverted_mass_count": stale_inverted_mass_count,
            "missing_field_breakdown": [
                {"field": field, "count": count}
                for field, count in missing_breakdown.most_common()
            ],
        },
        "priority_families": priority_out,
        "families": families_out,
        "gaps": [row for row in families_out if row["gap_priority"] in {"P1", "P2"}],
        "notes": [
            "raw records are not verified inventory; canonical configurations are post-dedup",
            "verified specifications require no critical missing fields and non-low confidence",
            "verified prices require variant-level precision and tco_ready evidence",
            "candidate/provisional records are never counted as verified",
        ],
        "network_calls": 0,
        "catalog_writes": 0,
    }
    digest = hashlib.sha256(json.dumps(manifest, sort_keys=True, separators=(",", ":"),
                                       ensure_ascii=True).encode("utf-8")).hexdigest()
    manifest["manifest_sha256"] = digest
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--now", default=DEFAULT_NOW)
    args = parser.parse_args(argv)
    manifest = build_manifest(now=args.now)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n",
                        encoding="utf-8")
    print(f"families={manifest['achieved']['model_families']} "
          f"configurations={manifest['achieved']['distinct_configurations']} "
          f"verified_specs={manifest['separation']['verified_specifications']} "
          f"verified_prices={manifest['separation']['verified_prices']} "
          f"tco_ready={manifest['separation']['tco_ready_records']} out={args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
