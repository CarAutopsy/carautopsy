import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from tco_engine import calculate_tco, load_country_config
from validate_catalog import validate_catalog
from validate_tco_readiness import validate_variant_readiness


class AutobahnGoldMilestone1Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.evidence_variants = ROOT / "docs" / "evidence" / "autobahn-gold" / "variants"
        cls.record = json.loads(
            (cls.evidence_variants / "kia.ev3.my27.air-long-range-fwd.json").read_text(encoding="utf-8")
        )
        cls.taxes, cls.defaults, cls.inspections = load_country_config(ROOT, "AT")

    def test_milestone1_fails_closed_until_statutory_eigengewicht_verified(self):
        schema = ROOT / "schemas" / "vehicle-variant.schema.json"
        self.assertEqual(validate_catalog(ROOT / "catalog" / "variants", schema), [])
        self.assertEqual(validate_catalog(self.evidence_variants, schema), [])
        self.assertEqual(self.record["identity"]["model_year_from"], 2027)
        self.assertNotIn("registration", self.record)
        self.assertIsNone(self.record["dimensions"]["own_weight_kg"])
        self.assertEqual(validate_variant_readiness(self.record, mode="model"), ["dimensions.own_weight_kg"])
        self.assertEqual(
            validate_variant_readiness(self.record, self.taxes, scenario_registration_date="2026-04-01"),
            ["dimensions.own_weight_kg"],
        )

    def test_reproducible_austrian_tco_with_explicit_eigengewicht_sensitivity(self):
        # Independent expectation assuming post-effective scenario date 2026-04-01 and CoC Eigengewicht=1810 kg:
        # BEV NoVA = 0.0
        # Motor tax power: max(10, 50 - 45) * 0.25 = 2.50 EUR/mo
        # Motor tax weight: (500 * 0.015) + (410 * 0.030) = 7.50 + 12.30 = 19.80 -> 22.30 EUR/mo -> 1,338.00 / 5y
        # Energy: 149/1000 * 15000 * 0.35 * 5 = 3,911.25; Maint: 150*5=750; Ins: 900*5=4,500
        # Tyres: 15000*5/30000*800 = 2,000.0; §57a inspection (2026-04-01 -> 2029-04-01, 1 due in 5y): 35.0
        # Total = 12,593.25 (209.89/mo)
        candidate = copy.deepcopy(self.record)
        candidate["dimensions"]["own_weight_kg"] = 1810
        self.assertEqual(
            validate_variant_readiness(candidate, self.taxes, scenario_registration_date="2026-04-01"),
            [],
        )
        result = calculate_tco(
            candidate,
            self.taxes,
            self.defaults,
            self.inspections,
            allow_draft=True,
            country="AT",
            scenario_registration_date="2026-04-01",
        )
        self.assertEqual(result["variant_id"], "kia.ev3.my27.air-long-range-fwd")
        self.assertIsNone(result["production_year"])
        self.assertEqual(result["first_registration_date"], "2026-04-01")
        self.assertEqual(result["first_registration_date_source"], "scenario")
        self.assertEqual(result["nova_eur"], 0.0)
        self.assertAlmostEqual(result["motor_tax_monthly_eur"], 22.30)
        self.assertAlmostEqual(result["energy_5y_eur"], 3911.25)
        self.assertEqual(result["maintenance_5y_eur"], 750)
        self.assertEqual(result["insurance_5y_eur"], 4500)
        self.assertAlmostEqual(result["tyres_5y_eur"], 2000.0)
        self.assertEqual(result["inspection_count"], 1)
        self.assertEqual(result["inspection_due_dates"], ["2029-04-01"])
        self.assertAlmostEqual(result["inspection_5y_eur"], 94.0)
        self.assertAlmostEqual(result["total_5y_eur"], 12593.25)
        self.assertAlmostEqual(result["monthly_eur"], 209.89)
        self.assertEqual(result["list_price_eur"], 42740.0)


if __name__ == "__main__":
    unittest.main()
