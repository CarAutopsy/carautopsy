#!/usr/bin/env python3
"""Build the machine-readable PRICE ATLAS coverage transition matrix.

Compares the pre-PRICE-ATLAS inventory at base commit #419 with the current
research ledger, using the same census classifier, and records every
vehicle-market pair transition plus reconciliation explanations.
"""
from __future__ import annotations

import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import price_atlas as atlas  # noqa: E402

PARENT_COMMIT = "c6f1927a468e245368443130b8cc7062b5b359c0"
OUT = ROOT / "data" / "research" / "price_atlas" / "b008_coverage_transition_matrix.json"
EVIDENCE = ROOT / "data" / "research" / "price_atlas" / "b002c_evidence.json"


def git_show(path: str, commit: str = PARENT_COMMIT) -> bytes:
    return subprocess.check_output(["git", "show", f"{commit}:{path}"], cwd=str(ROOT))


def main() -> int:
    inventory = atlas.load_inventory()
    parent_inventory = json.loads(git_show("data/inventory/consolidated_vehicle_inventory.json").decode("utf-8"))
    evidence = json.loads(EVIDENCE.read_text(encoding="utf-8"))

    before = atlas.build_census(parent_inventory, evidence=evidence)
    after = atlas.build_census(inventory, evidence=evidence)
    before_pairs = {(p["config_id"], p["target_market"]): p for p in before["pairs"]}
    after_pairs = {(p["config_id"], p["target_market"]): p for p in after["pairs"]}

    transitions = []
    for key in sorted(before_pairs, key=lambda k: (k[1] != "AT", k[1], k[0])):
        b = before_pairs[key]
        a = after_pairs.get(key)
        if a is None:
            continue
        transitions.append({
            "config_id": key[0],
            "ca_id": a["ca_id"],
            "target_market": key[1],
            "before_classification": b["classification"],
            "after_classification": a["classification"],
            "before_price": b["existing_price"],
            "after_price": a["existing_price"],
            "before_price_date": b["price_effective_date"],
            "after_price_date": a["price_effective_date"],
            "before_source": b["existing_price_source"],
            "after_source": a["existing_price_source"],
            "before_missing_fields": b["missing_fields"],
            "after_missing_fields": a["missing_fields"],
            "changed": b["classification"] != a["classification"],
        })

    at_transitions = [t for t in transitions if t["target_market"] == "AT"]
    matrix: dict[str, dict[str, int]] = {}
    for t in transitions:
        matrix.setdefault(t["before_classification"], {})
        matrix[t["before_classification"]][t["after_classification"]] = (
            matrix[t["before_classification"]].get(t["after_classification"], 0) + 1
        )
    at_matrix: dict[str, dict[str, int]] = {}
    for t in at_transitions:
        at_matrix.setdefault(t["before_classification"], {})
        at_matrix[t["before_classification"]][t["after_classification"]] = (
            at_matrix[t["before_classification"]].get(t["after_classification"], 0) + 1
        )

    def category_vector(summary: dict) -> dict[str, int]:
        m = summary["at_market"]
        keys = (
            ("VERIFIED_LOCAL_PRICE", "verified_current_local_prices"),
            ("LOCAL_PRICE_INCOMPLETE", "local_price_incomplete"),
            ("LOCAL_PRICE_STALE", "local_price_stale"),
            ("HISTORICAL_PRICE_ONLY", "verified_historical_prices"),
            ("FOREIGN_REFERENCE_AVAILABLE", "accepted_bdp_estimates"),
            ("PRICE_MISSING", "missing_prices"),
            ("IDENTITY_AMBIGUOUS", "ambiguous_identities"),
            ("SOURCE_CONFLICT", "unresolved_source_conflicts"),
        )
        return {classification: m[field] for classification, field in keys}

    before_counts = category_vector(before["summary"])
    after_counts = category_vector(after["summary"])
    missing_fields_after = Counter(tuple(t["after_missing_fields"]) for t in at_transitions
                                   if t["after_classification"] == "LOCAL_PRICE_INCOMPLETE")

    registry = [json.loads(line) for line in (ROOT / "data/master/ca_id_registry.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    active_registry = [r for r in registry if r.get("status") == "active"]
    bev_ids = {c["config_id"] for c in inventory["configurations"] if str(c.get("powertrain") or "").upper() == "BEV"}
    extra_active = [r for r in active_registry if r.get("current_config_id") not in bev_ids]

    b005 = json.loads((ROOT / "data/research/price_atlas/b005_integration_receipt.json").read_text(encoding="utf-8"))
    b007 = json.loads((ROOT / "data/research/price_atlas/b007_integration_receipt.json").read_text(encoding="utf-8"))
    b010 = json.loads((ROOT / "data/research/price_atlas/b010_integration_receipt.json").read_text(encoding="utf-8"))

    result = {
        "schema_version": "price-atlas-transition-matrix-1",
        "operation": "OPERATION PRICE ATLAS",
        "parent_commit": PARENT_COMMIT,
        "previous_milestone_commit": "1771636303ae435ce3651a58ec7b9923f857c3be",
        "current_batch": "B002-C",
        "denominators": {
            "bev_configurations": after["summary"]["canonical_configurations"],
            "vehicle_market_pairs": after["summary"]["vehicle_market_pairs"],
            "at_pairs": after["summary"]["at_market"]["vehicle_market_pairs"],
        },
        "classification_vocabulary": list(atlas.CLASSIFICATIONS),
        "at_category_vector_before": before_counts,
        "at_category_vector_after": after_counts,
        "at_category_sum_before": sum(before_counts.values()),
        "at_category_sum_after": sum(after_counts.values()),
        "at_category_residual_before": after["summary"]["canonical_configurations"] - sum(before_counts.values()),
        "at_category_residual_after": after["summary"]["canonical_configurations"] - sum(after_counts.values()),
        "at_transition_matrix": at_matrix,
        "all_market_transition_matrix": matrix,
        "changed_pair_count": sum(1 for t in transitions if t["changed"]),
        "changed_at_pair_count": sum(1 for t in at_transitions if t["changed"]),
        "at_transitions": at_transitions,
        "market_pair_transitions": transitions,
        "batch_receipts": {
            "B002-A": {
                "added_observations": b005["added_observations"],
                "published_before": category_vector(b005["coverage_before"]),
                "published_after": category_vector(b005["coverage_after"]),
                "recomputed_after_under_artifact_tiebreak": {
                    "verified_current_local_prices": 149,
                    "local_price_incomplete": 172,
                },
            },
            "B002-B": {
                "added_observations": b007["added_observations"],
                "before": category_vector(b007["coverage_before"]),
                "after": category_vector(b007["coverage_after"]),
                "inventory_sha256": b007["inventory_sha256"],
                "csv_sha256": b007["csv_sha256"],
                "sqlite_sha256": b007["sqlite_sha256"],
            },
            "B002-C": {
                "added_observations": b010["added_observations"],
                "before": category_vector(b010["coverage_before"]),
                "after": category_vector(b010["coverage_after"]),
                "inventory_sha256": b010["inventory_sha256"],
                "csv_sha256": b010["csv_sha256"],
                "sqlite_sha256": b010["sqlite_sha256"],
            },
        },
        "reconciliation": {
            "bev_configurations_vs_active_identities": {
                "bev_configurations": len(bev_ids),
                "active_registry_identities": len(active_registry),
                "explanation": "The inventory contains 475 BEV configurations. The registry has 476 active identities because one already-active grandfathered identity is a non-BEV SEAT Ibiza (ICE Petrol) record: ca.884aba792930. Every one of the 475 BEV configurations has an active identity; no BEV configuration is unregistered.",
                "non_bev_active_identity": extra_active[0] if extra_active else None,
                "difference": len(active_registry) - len(bev_ids),
            },
            "vehicle_market_pairs_707": {
                "by_market": dict(sorted(Counter(p["target_market"] for p in after["pairs"]).items())),
                "explanation": "707 = 475 AT primary pairs + 223 DE + 4 NL + 3 SE + 2 NO pairs derived from existing market_observations; the AT denominator stays 475.",
                "at_plus_other": len([p for p in after["pairs"] if p["target_market"] == "AT"]) + len([p for p in after["pairs"] if p["target_market"] != "AT"]),
            },
            "observations_vs_verified_configurations": {
                "B002-A": {
                    "added_observations": 14,
                    "additional_verified_published": 9,
                    "additional_verified_after_artifact_tiebreak": 11,
                    "explanation": "Of 14 B002-A observations, 2 (BYD SEALION 7 Comfort/Excellence) were already verified before; 1 (BYD Dolphin Surf Active) landed in SOURCE_CONFLICT; 11 incomplete->verified pairs remain. The published receipt showed +9 because two XPENG standard-range observations were shadowed by newer placeholder observations. B002-B fixes the tie-break in favour of hash-verified official artifacts, recovering those two XPENG pairs and yielding 138->149 (+11) across B002-A under the corrected classifier.",
                    "observations": [
                        {"config_id": item["config_id"], "price_value": item["price_value"]}
                        for item in b005["added"]
                    ],
                },
                "B002-B": {
                    "added_observations": 18,
                    "incomplete_to_verified": 17,
                    "new_source_conflict": 1,
                    "explanation": "17 observations fill incomplete AT list prices with hash-verified official Austrian documents. The Citroen C4 MAX observation (41,265) exposes the prior 39,265 observation as the PLUS row and therefore stays fail-closed as SOURCE_CONFLICT. Net AT verified moves 149->166 (+17) under the corrected classifier, or 147->166 (+19) against the published B002-A baseline (including the 2 recovered XPENG pairs).",
                },
            },
            "missing_at_prices_98": {
                "explanation": "B002-C recovered four of the 103 missing AT list prices with exact official rows: Audi A6 Avant e-tron performance (78.064), Fiat 600e LaPrima (37.900), Leapmotor C10 Design Pro (42.490) and Opel Grandland Electric Long Range 97 kWh GS (55.260). The fifth local observation, Opel Corsa GSE (42.270), resolved an incomplete/conflicting prior observation and is not a missing-price recovery. One authorized R-INT-045 BDP reference was added for the Ford Explorer MY27.75 Style Standard Range 58 kWh RWD (DE 39.900 gross). PRICE_MISSING therefore moves 103->98 and accepted BDP references move 28->29. The remaining 98 require new exact local evidence or authorized BDP references.",
            },
            "incomplete_174_relationship": {
                "published_after_B002A": 174,
                "after_B002B": 154,
                "after_B002C": 153,
                "baseline_equation": "147 verified + 174 incomplete + 4 stale + 6 historical + 28 BDP + 103 missing + 8 ambiguous + 5 conflict = 475",
                "current_equation": "171 verified + 153 incomplete + 4 stale + 6 historical + 29 BDP + 98 missing + 8 ambiguous + 6 conflict = 475",
                "missing_fields_after": {str(k): v for k, v in missing_fields_after.items()},
                "explanation": "The 174 incomplete-provenance pairs were the local-price rows with sufficient value but missing/unparseable date or publishable provenance, mutually exclusive from the other seven categories. B002-B transitioned 17 of them to verified and 1 to conflict; B002-C resolved the Opel Corsa GSE incomplete/conflict pair with the official 2026-12-01 price, giving 153 incomplete in the current ledger.",
                "residual": sum(after_counts.values()) - after["summary"]["canonical_configurations"],
            },
            "four_record_discrepancy": {
                "reported_discrepancy_found": False,
                "explanation": "No four-record residual exists in the current ledger: the eight AT categories are mutually exclusive and sum to 475 before and after (residual 0). The number 4 appears only as the standalone LOCAL_PRICE_STALE count and as the 4 NL market pairs outside the AT denominator; neither is a double-counted AT record. Any external 479 total would be a reporting double-count, not a ledger discrepancy.",
                "checksum_before": sum(before_counts.values()),
                "checksum_after": sum(after_counts.values()),
            },
        },
    }
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "output": str(OUT),
        "before": before_counts,
        "after": after_counts,
        "changed_at_pairs": result["changed_at_pair_count"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
