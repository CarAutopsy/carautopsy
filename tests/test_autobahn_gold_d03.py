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
        cls.at_record = json.loads(
            (cls.evidence_variants / "vw.tiguan.2026.tdi-150.json").read_text(encoding="utf-8")
        )
        cls.de_record = json.loads(
            (cls.evidence_variants / "vw.tiguan.2027.tdi-150.de-trend.json").read_text(encoding="utf-8")
        )
        cls.evidence = json.loads(
            (ROOT / "docs" / "evidence" / "autobahn-gold" / "vw.tiguan.2026.tdi-150.evidence.json").read_text(
                encoding="utf-8"
            )
        )
        cls.taxes, cls.defaults, cls.inspections = load_country_config(ROOT, "AT")

    def test_schema_and_model_readiness_without_fabricated_registration_date(self):
        schema = ROOT / "schemas" / "vehicle-variant.schema.json"
        self.assertEqual(validate_catalog(ROOT / "catalog" / "variants", schema), [])
        self.assertEqual(validate_catalog(self.evidence_variants, schema), [])
        self.assertNotIn("registration", self.at_record)
        self.assertNotIn("registration", self.de_record)
        self.assertIsNone(self.at_record["dimensions"]["own_weight_kg"])
        self.assertEqual(validate_variant_readiness(self.at_record, mode="model"), [])
        self.assertEqual(
            validate_variant_readiness(self.at_record, self.taxes, scenario_registration_date="2026-12-15"),
            [],
        )

    def test_market_isolation_and_extension_field_alignment(self):
        self.assertEqual([o["country"] for o in self.at_record["offers"]], ["AT"])
        self.assertEqual(self.at_record["identity"]["oem_model_code"], "CT1B4ZM1")
        self.assertEqual([o["country"] for o in self.de_record["offers"]], ["DE"])
        self.assertEqual(self.de_record["identity"]["oem_model_code"], "CT1B4Z")
        self.assertEqual(self.de_record["offers"][0]["list_price_minor"], 4431000)

        for record in (self.at_record, self.de_record):
            self.assertNotIn("displacement_cc", record["performance"])
            self.assertEqual(record["extensions"]["engine_displacement_cm3"], 1968)
            self.assertEqual(record["extensions"]["ignition_type"], "compression")

        fc = self.evidence["field_classifications"]
        self.assertEqual(fc["at.offers[0].list_price_minor"]["classification"], "PRIMARY_VERIFIED")
        self.assertEqual(fc["at.offers[0].price_excl_vat_incl_nova_eur"]["classification"], "PRIMARY_VERIFIED")
        # Derived arithmetic, not an observed price and not stated by any retained live source (#233 F3).
        self.assertEqual(fc["at.offers[0].purchase_price_excl_vat_eur"]["classification"], "UNSOURCED_DEFAULT")
        self.assertIsNone(fc["at.offers[0].purchase_price_excl_vat_eur"]["source_id"])
        self.assertEqual(fc["at.offers[0].purchase_price_excl_vat_eur"]["repo_contract"]["price_tier"], "derived")
        self.assertEqual(fc["dimensions.own_weight_kg"]["classification"], "UNKNOWN")

    def test_reproducible_austrian_tco_with_explicit_scenario_date(self):
        # Price observation date (2026-12-03) stays strictly separate from post-price scenario registration date (2026-12-15).
        self.assertEqual(self.at_record["price_source_date"], "2026-12-03")
        self.assertEqual(self.at_record["offers"][0]["price_as_of"], "2026-12-03")
        result = calculate_tco(
            self.at_record,
            self.taxes,
            self.defaults,
            self.inspections,
            allow_draft=True,
            country="AT",
            scenario_registration_date="2026-12-15",
        )
        self.assertEqual(result["variant_id"], "vw.tiguan.2026.tdi-150")
        self.assertIsNone(result["production_year"])
        self.assertEqual(result["first_registration_date"], "2026-12-15")
        self.assertEqual(result["first_registration_date_source"], "scenario")
        self.assertEqual(result["scenario_registration_date"], "2026-12-15")
        self.assertNotEqual(result["scenario_registration_date"], self.at_record["price_source_date"])
        self.assertEqual(result["list_price_eur"], 43590.0)
        self.assertAlmostEqual(result["nova_eur"], 3030.0)
        # 2026 ICE AT: ((110 - 59) + (139 - 97)) * 0.72 = (51 + 42) * 0.72 = 66.96 EUR/month
        self.assertAlmostEqual(result["motor_tax_monthly_eur"], 66.96)
        # 5y * 15,000 km * 5.3 L/100km * 1.55 EUR/L = 6161.25 EUR
        self.assertAlmostEqual(result["energy_5y_eur"], 6161.25)
        self.assertAlmostEqual(result["maintenance_5y_eur"], 2250.0)
        self.assertAlmostEqual(result["insurance_5y_eur"], 5500.0)
        self.assertAlmostEqual(result["tyres_5y_eur"], 2000.0)
        # §57a 3-2-1-1-1 schedule for 2026-12-15 over 5y: 1 due date (2029-12-15) -> 35.0 EUR
        self.assertEqual(result["inspection_count"], 1)
        self.assertEqual(result["inspection_due_dates"], ["2029-12-15"])
        self.assertAlmostEqual(result["inspection_5y_eur"], 35.0)
        # Total = 3030.0 + (66.96*60=4017.60) + 6161.25 + 2250.0 + 5500.0 + 2000.0 + 35.0 = 22993.85
        self.assertAlmostEqual(result["total_5y_eur"], 22993.85)
        self.assertAlmostEqual(result["monthly_eur"], 383.23)


if __name__ == "__main__":
    unittest.main()
