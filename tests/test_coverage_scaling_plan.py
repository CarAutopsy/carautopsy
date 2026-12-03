"""Consistency tests for the A25 staged European coverage scaling plan."""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import catalog_quality  # noqa: E402
import eu_coverage_manifest  # noqa: E402

PLAN_JSON = ROOT / "docs" / "data-sources" / "coverage-scaling-stages.json"
PLAN_MD = ROOT / "docs" / "data-sources" / "coverage-scaling-plan.md"


class CoverageScalingPlanTests(unittest.TestCase):
    def test_stages_scale_monotonically_to_a12_targets(self) -> None:
        data = json.loads(PLAN_JSON.read_text(encoding="utf-8"))
        self.assertEqual(data["schema_version"], 1)
        self.assertEqual(data["final_targets"]["model_families"], eu_coverage_manifest.TARGET_FAMILIES)
        self.assertEqual(data["final_targets"]["canonical_configurations"], eu_coverage_manifest.TARGET_CONFIGURATIONS)

        stages = data["stages"]
        self.assertEqual([s["canonical_configurations_target"] for s in stages], [100, 250, 500, 1000])
        families = [s["model_families_min"] for s in stages]
        self.assertEqual(families, sorted(families))
        self.assertEqual(families[-1], eu_coverage_manifest.TARGET_FAMILIES)

        for stage in stages:
            self.assertTrue(stage["acceptance_criteria"])
            self.assertTrue(stage["budget"]["max_raw_records_ingested"] >= stage["canonical_configurations_target"])
            self.assertGreater(stage["verified_specifications_min_ratio"], stage["verified_prices_min_ratio"])

    def test_layer_separation_and_statutory_guards(self) -> None:
        data = json.loads(PLAN_JSON.read_text(encoding="utf-8"))
        self.assertEqual(
            data["layer_separation"],
            [
                "raw_records",
                "canonical_identities",
                "verified_specifications",
                "verified_prices",
                "tco_ready_configurations",
            ],
        )
        inv = data["separation_invariants"]
        self.assertTrue(all(inv.values()))
        self.assertEqual(
            data["freshness_policies"]["default_max_spec_age_days"],
            catalog_quality.DEFAULT_MAX_SOURCE_AGE_DAYS,
        )
        self.assertTrue(PLAN_MD.is_file())
        md_text = PLAN_MD.read_text(encoding="utf-8")
        self.assertIn("1,000", md_text)
        self.assertIn("KDV 1967", md_text)


if __name__ == "__main__":
    unittest.main()
