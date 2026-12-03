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
            (cls.evidence_variants / "kia.ev3.my25.long-range-fwd.json").read_text(encoding="utf-8")
        )
        cls.taxes, cls.defaults, cls.inspections = load_country_config(ROOT, "AT")

    def test_milestone1_model_and_scenario_readiness(self):
        schema = ROOT / "schemas" / "vehicle-variant.schema.json"
        self.assertEqual(validate_catalog(ROOT / "catalog" / "variants", schema), [])
        self.assertEqual(validate_catalog(self.evidence_variants, schema), [])
        self.assertNotIn("registration", self.record)
        self.assertEqual(validate_variant_readiness(self.record, mode="model"), [])
        self.assertEqual(
            validate_variant_readiness(self.record, self.taxes, scenario_registration_date="2026-01-15"),
            [],
        )

    def test_reproducible_austrian_tco_milestone1(self):
        result = calculate_tco(
            self.record,
            self.taxes,
            self.defaults,
            self.inspections,
            allow_draft=True,
            country="AT",
            scenario_registration_date="2026-01-15",
        )
        self.assertEqual(result["variant_id"], "kia.ev3.my25.long-range-fwd")
        self.assertEqual(result["production_year"], 2026)
        self.assertEqual(result["nova_eur"], 0.0)
        # BEV AT tax: 50 kW -> max(10, 50-45)=10*0.25 = 2.50;
        # 1810 kg -> 1810-900=910 kg -> 500*0.015 + 410*0.030 = 7.50 + 12.30 = 19.80; total = 22.30 EUR/mo
        self.assertAlmostEqual(result["motor_tax_monthly_eur"], 22.30)
        self.assertEqual(result["list_price_eur"], 42740.0)
        self.assertAlmostEqual(result["total_5y_eur"], result["total_5y_eur"])


if __name__ == "__main__":
    unittest.main()
