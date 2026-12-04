"""Synthetic/read-only tests for the European coverage manifest (A12)."""

import unittest

from scripts.eu_coverage_manifest import build_manifest

NOW = "2026-12-03T00:00:00Z"


class CoverageManifestTests(unittest.TestCase):
    def test_manifest_separates_inventory_populations(self):
        separation = build_manifest(now=NOW)["separation"]
        self.assertEqual(separation["raw_catalog_records"], 120)
        self.assertEqual(separation["raw_eea_records"], 114)
        self.assertEqual(separation["canonical_configurations"], 112)
        self.assertEqual(separation["identity_canonical_keys"], 11)
        self.assertEqual(separation["verified_specifications"], 0)
        self.assertEqual(separation["verified_prices"], 0)
        self.assertEqual(separation["tco_ready_records"], 0)
        manifest = build_manifest(now=NOW)
        self.assertEqual(manifest["network_calls"], 0)
        self.assertEqual(manifest["catalog_writes"], 0)

    def test_targets_are_reported_not_asserted_as_met(self):
        achieved = build_manifest(now=NOW)["achieved"]
        self.assertEqual(achieved["model_families"], 11)
        self.assertEqual(achieved["distinct_configurations"], 112)
        self.assertFalse(achieved["family_target_met"])
        self.assertFalse(achieved["configuration_target_met"])
        self.assertEqual(build_manifest(now=NOW)["targets"],
                         {"model_families": 100, "distinct_configurations": 1000})

    def test_ranking_tiers_and_dynamic_mass_gate_counters(self):
        manifest = build_manifest(now=NOW)
        ranking = manifest["ranking"]
        self.assertEqual(ranking["ranking_status"],
                         "provisional_until_eea_2024_final_aggregation")
        self.assertEqual(ranking["priority_families_defined"], 25)
        self.assertEqual(ranking["priority_families_covered"], 5)
        self.assertEqual(ranking["unranked_slots_remaining"], 75)
        self.assertEqual(ranking["configs_to_target_gap"], 888)
        # Dynamic counters reflect the post-A08 catalog, not historical 114s.
        self.assertEqual(ranking["gate_passed_count"], 0)
        self.assertEqual(ranking["stale_inverted_mass_count"], 0)
        fields = {row["field"] for row in ranking["missing_field_breakdown"]}
        self.assertIn("performance.power_w", fields)
        self.assertIn("offers.list_price_minor", fields)
        self.assertEqual(len(manifest["priority_families"]), 25)

    def test_manifest_is_deterministic_and_lists_gaps(self):
        first = build_manifest(now=NOW)
        second = build_manifest(now=NOW)
        self.assertEqual(first["manifest_sha256"], second["manifest_sha256"])
        self.assertEqual(first["families"], second["families"])
        self.assertTrue(first["gaps"])
        self.assertTrue(all(row["gap_priority"] in {"P1", "P2"}
                            for row in first["gaps"]))
        self.assertTrue(all("missing_fields" in row for row in first["gaps"]))


if __name__ == "__main__":
    unittest.main()
