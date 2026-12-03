"""Offline regression tests for the AUTOBAHN EU Top-100 coverage manifest & gap tracker."""
from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import autobahn_coverage_manifest as cov  # noqa: E402


class AutobahnCoverageManifestTests(unittest.TestCase):
    def test_committed_catalog_baseline_metrics_exact(self) -> None:
        report = cov.compute_coverage_manifest_report()
        m = report["metrics"]
        self.assertEqual(m["committed_variants_total"], 120)
        self.assertEqual(m["eea_derived_count"], 114)
        self.assertEqual(m["curated_count"], 6)
        self.assertEqual(m["tco_ready_count"], 0)
        self.assertEqual(m["gate_passed_count"], 114)
        self.assertEqual(m["stale_inverted_mass_count"], 114)
        self.assertEqual(m["target_families"], 100)
        self.assertEqual(m["target_configurations"], 1000)
        self.assertEqual(m["configs_to_target_gap"], 880)
        self.assertEqual(m["unverified_research_excluded_count"], 0)
        self.assertGreaterEqual(m["priority_families_covered"], 4)  # Octavia, Fabia, Superb, Tiguan, Model 3

        # Identical invocation produces identical deterministic hash
        report2 = cov.compute_coverage_manifest_report()
        self.assertEqual(report["report_sha256"], report2["report_sha256"])

    def test_unverified_research_is_never_counted_as_accepted_coverage(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            research_file = Path(tmpdir) / "nexus_65_candidates.json"
            research_file.write_text(
                json.dumps([
                    {"identity": {"make": "Dacia", "model": "Sandero"}},
                    {"identity": {"make": "Renault", "model": "Clio"}},
                ]),
                encoding="utf-8",
            )
            base = cov.compute_coverage_manifest_report()
            with_res = cov.compute_coverage_manifest_report(unverified_research_files=[research_file])
            self.assertEqual(with_res["metrics"]["unverified_research_excluded_count"], 2)
            self.assertEqual(
                with_res["metrics"]["committed_variants_total"],
                base["metrics"]["committed_variants_total"],
            )
            self.assertEqual(
                with_res["metrics"]["priority_families_covered"],
                base["metrics"]["priority_families_covered"],
            )

    def test_stale_mass_clears_after_remediation_and_output_guard_blocks(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            cat_dir = Path(tmpdir) / "variants"
            cat_dir.mkdir()
            (cat_dir / "eea-1-vw-golf.json").write_text(
                json.dumps({
                    "variant_id": "eea-1-vw-golf",
                    "tco_ready": False,
                    "gate": {"passed": False},
                    "identity": {"make": "Volkswagen", "model": "Golf", "powertrain": "phev"},
                    "dimensions": {
                        "mass_in_running_order_kg": 1665.0,
                        "max_permissible_mass_kg": None,
                        "own_weight_kg": None,
                    },
                    "performance": {"electric_motor_continuous_power_w": None},
                }),
                encoding="utf-8",
            )
            rep = cov.compute_coverage_manifest_report(catalog_dir=cat_dir)
            m = rep["metrics"]
            self.assertEqual(m["committed_variants_total"], 1)
            self.assertEqual(m["stale_inverted_mass_count"], 0)
            self.assertEqual(rep["missing_field_breakdown"]["electric_motor_continuous_power_w_bev_phev"], 1)
            self.assertEqual(rep["missing_field_breakdown"]["own_weight_kg"], 1)
            self.assertEqual(rep["missing_field_breakdown"]["max_permissible_mass_kg"], 1)
            self.assertIn("vw-golf", rep["priority_families_covered_ids"])

            md = cov.render_markdown_summary(rep)
            self.assertIn("Stale inverted-mass records: **0**", md)

            with self.assertRaises(cov.CoverageManifestError):
                cov.guard_report_output_path(ROOT / "catalog" / "bad.json")
            with self.assertRaises(cov.CoverageManifestError):
                cov.guard_report_output_path(ROOT / "staging" / "bad.json")


if __name__ == "__main__":
    unittest.main()
