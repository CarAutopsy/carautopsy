"""Synthetic/read-only tests for the European coverage manifest (A12)."""

import json

from scripts.eu_coverage_manifest import build_manifest

NOW = "2026-12-03T00:00:00Z"


def _manifest():
    return build_manifest(now=NOW)


def test_manifest_separates_inventory_populations():
    manifest = _manifest()
    separation = manifest["separation"]
    assert separation["raw_catalog_records"] == 120
    assert separation["raw_eea_records"] == 114
    assert separation["canonical_configurations"] == 112
    assert separation["identity_canonical_keys"] == 11
    assert separation["verified_specifications"] == 0
    assert separation["verified_prices"] == 0
    assert separation["tco_ready_records"] == 0
    assert manifest["network_calls"] == 0
    assert manifest["catalog_writes"] == 0


def test_targets_are_reported_not_asserted_as_met():
    achieved = _manifest()["achieved"]
    assert achieved["model_families"] == 11
    assert achieved["distinct_configurations"] == 112
    assert achieved["family_target_met"] is False
    assert achieved["configuration_target_met"] is False
    assert _manifest()["targets"] == {"model_families": 100,
                                      "distinct_configurations": 1000}


def test_manifest_is_deterministic_and_lists_gaps():
    first = _manifest()
    second = _manifest()
    assert first["manifest_sha256"] == second["manifest_sha256"]
    assert first["families"] == second["families"]
    assert first["gaps"]
    assert all(row["gap_priority"] in {"P1", "P2"} for row in first["gaps"])
    assert all("missing_fields" in row for row in first["gaps"])
