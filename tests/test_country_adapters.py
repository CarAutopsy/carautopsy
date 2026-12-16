"""Country-adapter seam: registry, contract and AT parity with the engine core."""
import copy
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for path in (ROOT, ROOT / "scripts"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import tco_engine  # noqa: E402
from engine.countries import CountryAdapter, CountryConfig, get_adapter, supported_countries  # noqa: E402
from engine.countries import at as at_adapter  # noqa: E402


def bev():
    return {
        "variant_id": "test.bev",
        "identity": {"make": "Test", "model": "BEV", "powertrain": "bev", "vehicle_class": "M1"},
        "registration": {"record_level": "instance", "first_registration_date": "2026-03-01"},
        "performance": {"power_w": 150000, "electric_motor_continuous_power_w": 80000},
        "dimensions": {"own_weight_kg": 1800, "max_permissible_mass_kg": 2200},
        "emissions": {"co2_wltp_gpkm": 0},
        "energy": {"consumption_wh_km": {"wltp_combined": 160}},
        "offers": [{"country": "AT", "currency": "EUR", "purchase_price_excl_vat_eur": 35000,
                    "list_price_minor": 4200000}],
        "provenance": {"confidence": "low"},
    }


def diesel():
    return {
        "variant_id": "test.diesel",
        "identity": {"make": "Test", "model": "ICE", "powertrain": "ice_diesel", "vehicle_class": "M1"},
        "registration": {"record_level": "instance", "first_registration_date": "2026-03-01"},
        "performance": {"power_w": 110000, "combustion_engine_power_w": 110000},
        "dimensions": {"own_weight_kg": 1700, "max_permissible_mass_kg": 2250},
        "emissions": {"co2_wltp_gpkm": 152},
        "extensions": {"fuel_consumption_l_100km": {"wltp_combined": 5.8}},
        "offers": [{"country": "AT", "currency": "EUR", "purchase_price_excl_vat_eur": 37000,
                    "list_price_minor": 4499000}],
        "provenance": {"confidence": "low"},
    }


class RegistryTests(unittest.TestCase):
    def test_austria_is_registered(self):
        self.assertIn("AT", supported_countries())
        adapter = get_adapter("AT")
        self.assertIsInstance(adapter, CountryAdapter)
        self.assertEqual((adapter.code, adapter.name), ("AT", "Austria"))

    def test_unknown_or_malformed_country_is_refused(self):
        for code in ("FR", "de", "at", "", "XX", None, 43, ["AT"]):
            with self.subTest(code=code), self.assertRaises(ValueError):
                get_adapter(code)

    def test_engine_entry_points_refuse_unknown_country(self):
        taxes, defaults, inspections = tco_engine.load_country_config(ROOT)
        with self.assertRaisesRegex(ValueError, "No TCO country adapter"):
            tco_engine.load_country_config(ROOT, "FR")
        with self.assertRaisesRegex(ValueError, "No TCO country adapter"):
            tco_engine.calculate_tco(bev(), taxes, defaults, inspections, allow_draft=True, country="FR")
        with self.assertRaisesRegex(ValueError, "No TCO country adapter"):
            tco_engine.publication_metadata(taxes, country="FR")

    def test_adapter_contract_is_abstract(self):
        with self.assertRaises(TypeError):
            CountryAdapter()


class AustriaParityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.adapter = get_adapter("AT")
        cls.config = cls.adapter.load(ROOT)

    def test_load_returns_validated_pack(self):
        self.assertIsInstance(self.config, CountryConfig)
        self.assertEqual(tuple(self.config), tco_engine.load_country_config(ROOT))
        self.assertEqual(self.config.taxes.get("country"), "AT")

    def test_engine_reexports_are_the_adapter_functions(self):
        self.assertIs(tco_engine.nova, at_adapter.nova)
        self.assertIs(tco_engine.motor_monthly, at_adapter.motor_monthly)

    def test_adapter_tax_hooks_match_statutory_functions(self):
        taxes = self.config.taxes
        for vehicle in (bev(), diesel()):
            with self.subTest(powertrain=vehicle["identity"]["powertrain"]):
                self.assertEqual(self.adapter.one_off_taxes(copy.deepcopy(vehicle), taxes),
                                 at_adapter.nova(copy.deepcopy(vehicle), taxes))
                self.assertEqual(self.adapter.recurring_tax_monthly(copy.deepcopy(vehicle), taxes),
                                 at_adapter.motor_monthly(copy.deepcopy(vehicle), taxes))

    def test_default_country_and_explicit_at_give_identical_results(self):
        taxes, defaults, inspections = self.config
        for vehicle in (bev(), diesel()):
            with self.subTest(powertrain=vehicle["identity"]["powertrain"]):
                implicit = tco_engine.calculate_tco(copy.deepcopy(vehicle), taxes, defaults, inspections,
                                                    allow_draft=True)
                explicit = tco_engine.calculate_tco(copy.deepcopy(vehicle), taxes, defaults, inspections,
                                                    allow_draft=True, country="AT")
                self.assertEqual(implicit, explicit)
                self.assertEqual(implicit["nova_eur"], self.adapter.one_off_taxes(vehicle, taxes))
                self.assertEqual(implicit["motor_tax_monthly_eur"],
                                 self.adapter.recurring_tax_monthly(vehicle, taxes))

    def test_refusal_wording_is_unchanged(self):
        taxes, defaults, inspections = self.config
        with self.assertRaisesRegex(ValueError, "^Austria tax pack is draft; TCO publication is disabled"):
            tco_engine.calculate_tco(bev(), taxes, defaults, inspections)
        record = bev()
        del record["registration"]
        with self.assertRaisesRegex(ValueError, "^Cannot calculate Austrian tax: missing registration"):
            self.adapter.recurring_tax_monthly(record, taxes)
        with self.assertRaisesRegex(ValueError, "^Austria tax pack status is 'draft'"):
            self.adapter.assert_publishable(taxes)

    def test_pack_label(self):
        self.assertEqual(tco_engine.publication_metadata(self.config.taxes)["country_pack"],
                         f"AT@{self.config.taxes['version']}")


class AustriaMotorTaxRoundingTests(unittest.TestCase):
    """VersStG 1953 § 6 Abs. 10: fractional kW, kg and g/km are rounded up to whole units."""

    @classmethod
    def setUpClass(cls):
        cls.taxes = get_adapter("AT").load(ROOT).taxes

    def test_ice_fractional_kw_and_co2_round_up(self):
        v = diesel()
        v["performance"]["combustion_engine_power_w"] = 110_400
        v["emissions"]["co2_wltp_gpkm"] = 151.2
        # 2026 row: (111 - 59) + (152 - 97) = 107 units x EUR 0.72.
        self.assertEqual(at_adapter.motor_monthly(v, self.taxes), 77.04)

    def test_whole_units_are_not_bumped_by_float_noise(self):
        v = diesel()
        for watts in (110_000, 110_001):
            v["performance"]["combustion_engine_power_w"] = watts
            expected = 76.32 if watts == 110_000 else 77.04
            self.assertEqual(at_adapter.motor_monthly(v, self.taxes), expected, watts)

    def test_bev_fractional_kw_and_kg_round_up(self):
        whole, fractional = bev(), bev()
        whole["performance"]["electric_motor_continuous_power_w"] = 81_000
        whole["dimensions"]["own_weight_kg"] = 1801
        fractional["performance"]["electric_motor_continuous_power_w"] = 80_100
        fractional["dimensions"]["own_weight_kg"] = 1800.2
        self.assertEqual(at_adapter.motor_monthly(fractional, self.taxes),
                         at_adapter.motor_monthly(whole, self.taxes))
        self.assertGreater(at_adapter.motor_monthly(fractional, self.taxes),
                           at_adapter.motor_monthly(bev(), self.taxes))


if __name__ == "__main__":
    unittest.main()
