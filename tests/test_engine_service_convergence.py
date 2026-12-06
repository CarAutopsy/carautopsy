"""Regression tests for Operation Convergence III application defects."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps" / "api"))

import engine_service as es  # noqa: E402


class ConvergenceIIITests(unittest.TestCase):
    def test_unsupported_country_rejected(self):
        with self.assertRaises(ValueError):
            es.country_config("ZZ")

    def test_zero_annual_km_rejected(self):
        with self.assertRaises(ValueError):
            es._validate_scenario_bounds({"annual_km": 0})

    def test_fractional_years_rejected(self):
        with self.assertRaises(ValueError):
            es._validate_scenario_bounds({"years": 2.5})

    def test_out_of_range_years_rejected(self):
        with self.assertRaises(ValueError):
            es._validate_scenario_bounds({"years": 100})

    def test_legacy_ledger_count_removed(self):
        coverage = es._coverage()
        self.assertNotIn("ledger_count", coverage)
        self.assertIn("catalog_variant_count", coverage)

    def test_latest_ledger_resolved_by_metadata(self):
        self.assertIsNotNone(es.RESEARCH_LEDGER_PATH)
        self.assertTrue(str(es.RESEARCH_LEDGER_PATH).endswith("first100_family_ledger_20261205_v3.json"))

    def test_finance_conflicting_horizon_rejected(self):
        with self.assertRaises(ValueError):
            es._finance({
                "type": "cash",
                "cash_price_cents": 1000,
                "resale_cents": 500,
                "horizon_months": 12,
                "tco_horizon_months": 24,
            })

    def test_finance_conflicting_vehicle_identity_rejected(self):
        with self.assertRaises(ValueError):
            es._finance({
                "type": "cash",
                "cash_price_cents": 1000,
                "resale_cents": 500,
                "horizon_months": 12,
                "vehicle_id": "a",
                "tco_vehicle_id": "b",
            })

    def test_finance_conflicting_operating_costs_rejected(self):
        with self.assertRaises(ValueError):
            es._finance({
                "type": "cash",
                "cash_price_cents": 1000,
                "resale_cents": 500,
                "horizon_months": 12,
                "operating_cents": 100,
                "tco_operating_cents": 200,
            })

    def test_coverage_reports_research_counts(self):
        coverage = es._coverage()
        self.assertEqual(coverage["research_coverage"]["families_researched"], 144)
        self.assertEqual(coverage["research_coverage"]["families_tco_ready"], 0)


if __name__ == "__main__":
    unittest.main()