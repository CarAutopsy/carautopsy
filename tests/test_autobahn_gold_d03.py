import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from tco_engine import calculate_tco, load_country_config
from validate_catalog import validate_catalog
from validate_tco_readiness import validate_variant_readiness


class AutobahnGoldD03TiguanTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.evidence_variants = ROOT / "docs" / "evidence" / "autobahn-gold" / "variants"
        cls.record = json.loads(
            (cls.evidence_variants / "vw.tiguan.2026.tdi-150.json").read_text(encoding="utf-8")
        )
        cls.taxes, cls.defaults, cls.inspections = load_country_config(ROOT, "AT")

    def test_schema_and_model_readiness_without_fabricated_registration_date(self):
        schema = ROOT / "schemas" / "vehicle-variant.schema.json"
        self.assertEqual(validate_catalog(ROOT / "catalog" / "variants", schema), [])
        self.assertEqual(validate_catalog(self.evidence_variants, schema), [])
        self.assertNotIn("registration", self.record)
        self.assertEqual(validate_variant_readiness(self.record, mode="model"), [])
        self.assertEqual(
            validate_variant_readiness(self.record, self.taxes, scenario_registration_date="2026-01-15"),
            [],
        )

    def test_reproducible_austrian_tco_with_explicit_scenario_date(self):
        result = calculate_tco(
            self.record,
            self.taxes,
            self.defaults,
            self.inspections,
            allow_draft=True,
            country="AT",
            scenario_registration_date="2026-01-15",
        )
        self.assertEqual(result["variant_id"], "vw.tiguan.2026.tdi-150")
        self.assertEqual(result["production_year"], 2026)
        self.assertAlmostEqual(result["nova_eur"], 3030.0)
        # 2026 ICE AT: ((110 - 59) + (139 - 97)) * 0.72 = (51 + 42) * 0.72 = 66.96 EUR/month
        self.assertAlmostEqual(result["motor_tax_monthly_eur"], 66.96)
        self.assertEqual(result["list_price_eur"], 43590.0)
        de_offer = next(o for o in self.record["offers"] if o["country"] == "DE")
        self.assertEqual(de_offer["list_price_minor"], 4431000)


if __name__ == "__main__":
    unittest.main()
