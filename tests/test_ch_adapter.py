"""Switzerland (CH) draft country pack: golden vectors, fail-closed behaviour.

R-CH-001 DRAFT: the pack is draft_unverified; these tests pin the hand-computed
examples in country-packs/CH/tests/ and the adapter's refusals. They do not
verify Swiss tax law.
"""
import copy
import json
import sys
import unittest
from datetime import date
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
for path in (ROOT, ROOT / "scripts"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import tco_engine  # noqa: E402
from engine.countries import get_adapter, supported_countries  # noqa: E402
from engine.countries import ch as ch_adapter  # noqa: E402

PACK_TESTS = ROOT / "country-packs" / "CH" / "tests"


def load_case(name):
    return yaml.safe_load((PACK_TESTS / name).read_text(encoding="utf-8"))


def vehicle_from(case):
    """Engine input built from a golden-vector document (scenario inputs only)."""
    inputs = case["inputs"]
    pt = inputs["powertrain"]
    offer = inputs["offer"]
    v = {
        "variant_id": case["variant_id"],
        "identity": {"make": "Example", "model": "CH", "powertrain": pt,
                     "vehicle_class": inputs["vehicle_class"]},
        "registration": {"first_registration_date": inputs["first_registration_date"]},
        "dimensions": {"own_weight_kg": inputs["own_weight_kg"],
                       "max_permissible_mass_kg": inputs["max_permissible_mass_kg"]},
        "emissions": {},
        "extensions": {},
        "offers": [{"country": "CH", "currency": "CHF",
                    "list_price_minor": round(offer["list_price_chf_gross"] * 100)}],
        "provenance": {"confidence": "research"},
    }
    if pt == "bev":
        v["performance"] = {"electric_motor_continuous_power_w": inputs["electric_motor_continuous_power_kw"] * 1000}
        v["energy"] = {"consumption_wh_km": {"real_world": 131}}
    else:
        v["performance"] = {"combustion_engine_power_w": inputs["combustion_engine_power_kw"] * 1000}
        v["extensions"]["fuel_consumption_l_100km"] = {"real_world": 6.0}
    if "engine_displacement_cm3" in inputs:
        v["extensions"]["engine_displacement_cm3"] = inputs["engine_displacement_cm3"]
    if "energy_efficiency_category" in inputs:
        v["extensions"]["energy_efficiency_category"] = inputs["energy_efficiency_category"]
    if "co2_wltp_gpkm" in inputs:
        v["emissions"]["co2_wltp_gpkm"] = inputs["co2_wltp_gpkm"]
    if "co2_wltp_weighted_combined_gpkm" in inputs:
        v["emissions"]["co2_wltp_weighted_combined_gpkm"] = inputs["co2_wltp_weighted_combined_gpkm"]
    return v


class SwissRegistryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.adapter = get_adapter("CH")
        cls.config = cls.adapter.load(ROOT)

    def test_ch_is_registered_with_chf(self):
        self.assertIn("CH", supported_countries())
        self.assertEqual((self.adapter.code, self.adapter.name, self.adapter.currency),
                         ("CH", "Switzerland", "CHF"))

    def test_pack_loads_and_is_draft(self):
        taxes, defaults, inspections = self.config
        self.assertEqual(taxes["country"], "CH")
        self.assertEqual(taxes["status"], "draft")
        self.assertEqual(defaults["currency"], "CHF")
        self.assertEqual(inspections["rules"]["intervals_years"], [5, 3, 2])

    def test_publication_refused_while_draft(self):
        with self.assertRaisesRegex(ValueError, "Switzerland tax pack status is 'draft'"):
            self.adapter.assert_publishable(self.config.taxes)
        with self.assertRaisesRegex(ValueError, "Switzerland tax pack is draft"):
            tco_engine.calculate_tco(vehicle_from(load_case("test_bev_example.yaml")),
                                     *self.config, country="CH")

    def test_pack_label(self):
        self.assertEqual(tco_engine.publication_metadata(self.config.taxes, country="CH")["country_pack"],
                         f"CH@{self.config.taxes['version']}")


class SwissGoldenVectorTests(unittest.TestCase):
    """Hand-computed expectations from country-packs/CH/tests/*.yaml."""

    @classmethod
    def setUpClass(cls):
        cls.adapter = get_adapter("CH")
        cls.taxes = cls.adapter.load(ROOT).taxes

    def _case(self, name):
        case = load_case(name)
        return case, vehicle_from(case)

    def test_bev_example(self):
        case, v = self._case("test_bev_example.yaml")
        exp = case["expected_outputs"]
        self.assertEqual(self.adapter.one_off_taxes(v, self.taxes), exp["automobilsteuer_chf"])
        self.assertEqual(ch_adapter.annual_verkehrsabgabe(v, self.taxes), exp["annual_verkehrsabgabe_chf"])
        self.assertEqual(self.adapter.recurring_tax_monthly(v, self.taxes), exp["monthly_verkehrsabgabe_chf"])

    def test_ice_example(self):
        case, v = self._case("test_ice_example.yaml")
        exp = case["expected_outputs"]
        self.assertEqual(self.adapter.one_off_taxes(v, self.taxes), exp["automobilsteuer_chf"])
        self.assertEqual(ch_adapter.annual_verkehrsabgabe(v, self.taxes), exp["annual_verkehrsabgabe_chf"])
        self.assertEqual(self.adapter.recurring_tax_monthly(v, self.taxes), exp["monthly_verkehrsabgabe_chf"])
        first = date.fromisoformat(case["inputs"]["first_registration_date"])
        end = tco_engine.anniversary(first, case["inputs"]["ownership_years"])
        self.assertEqual(self.adapter.recurring_tax_for_period(v, self.taxes, first, end),
                         exp["horizon_verkehrsabgabe_chf"])
        # Bonus years 1-4: 80% off the annual amount.
        self.assertEqual(ch_adapter.bonus_rate(v, self.taxes), 0.8)
        self.assertEqual(round(exp["annual_verkehrsabgabe_chf"] * (1 - 0.8), 2),
                         exp["bonus_annual_chf_years_1_to_4"])

    def test_phev_ledger_example(self):
        case, v = self._case("test_phev_ledger_example.yaml")
        exp = case["expected_outputs"]
        self.assertEqual(self.adapter.one_off_taxes(v, self.taxes), exp["automobilsteuer_chf"])
        self.assertEqual(ch_adapter.annual_verkehrsabgabe(v, self.taxes), exp["annual_verkehrsabgabe_chf"])
        self.assertEqual(self.adapter.recurring_tax_monthly(v, self.taxes), exp["monthly_verkehrsabgabe_chf"])
        first = date.fromisoformat(case["inputs"]["first_registration_date"])
        end = tco_engine.anniversary(first, case["inputs"]["ownership_years"])
        self.assertEqual(self.adapter.recurring_tax_for_period(v, self.taxes, first, end),
                         exp["horizon_verkehrsabgabe_chf"])
        # No energy label in the ledger: the bonus is never guessed.
        self.assertEqual(ch_adapter.bonus_rate(v, self.taxes), 0.0)

    def test_full_tco_smoke_bev(self):
        taxes, defaults, inspections = self.adapter.load(ROOT)
        v = vehicle_from(load_case("test_bev_example.yaml"))
        result = tco_engine.calculate_tco(v, taxes, defaults, inspections, allow_draft=True, country="CH")
        self.assertEqual(result["currency"], "CHF")
        self.assertEqual(result["nova_eur"], 1850.14)  # legacy key name; value is CHF
        self.assertEqual(result["motor_tax_monthly_eur"], 0.0)
        self.assertEqual(result["inspection_count"], 0)  # first MFK at 5y == horizon end (half-open)
        self.assertEqual(result["inspection_intervals_years"], [5, 3, 2])
        self.assertTrue(result["contains_unsourced"])
        self.assertEqual(result["country_pack"], f"CH@{taxes['version']}")


class SwissLedgerBindingTests(unittest.TestCase):
    """The pack's CHF price evidence must stay bound to the R-INT-028 ledger."""

    def test_ch_observations_match_pack_documentation(self):
        inventory = json.loads((ROOT / "data/inventory/consolidated_vehicle_inventory.json").read_text(encoding="utf-8"))
        observations = [o for r in inventory["configurations"]
                        for o in (r.get("market_observations") or []) if o.get("market") == "CH"]
        self.assertEqual(len(observations), 2)
        self.assertEqual({o["price_value"] for o in observations}, {41930.0, 35710.0})
        for o in observations:
            self.assertEqual(o["currency"], "CHF")
            self.assertEqual(o["vat_status"], "brutto_incl_vat")
            self.assertIn("R-INT-028", o["source_ids"])
        case = load_case("test_phev_ledger_example.yaml")
        self.assertEqual(case["inputs"]["offer"]["list_price_chf_gross"], 41930.0)


class SwissRefusalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.adapter = get_adapter("CH")
        cls.taxes = cls.adapter.load(ROOT).taxes

    def _bev(self):
        return vehicle_from(load_case("test_bev_example.yaml"))

    def _ice(self):
        return vehicle_from(load_case("test_ice_example.yaml"))

    def test_non_m1_refused(self):
        v = self._ice()
        v["identity"]["vehicle_class"] = "N1"
        with self.assertRaisesRegex(ValueError, "unsupported vehicle class"):
            self.adapter.one_off_taxes(v, self.taxes)

    def test_missing_displacement_refused(self):
        v = self._ice()
        del v["extensions"]["engine_displacement_cm3"]
        with self.assertRaisesRegex(ValueError, "missing extensions.engine_displacement_cm3"):
            ch_adapter.annual_verkehrsabgabe(v, self.taxes)

    def test_missing_or_ambiguous_ch_offer_refused(self):
        v = self._bev()
        v["offers"] = []
        with self.assertRaisesRegex(ValueError, "expected exactly one CH/CHF offer, found 0"):
            self.adapter.one_off_taxes(v, self.taxes)
        v["offers"] = [{"country": "CH", "currency": "CHF", "list_price_minor": 5000000},
                       {"market": "CH", "currency": "CHF", "list_price_minor": 5000000}]
        with self.assertRaisesRegex(ValueError, "found 2"):
            self.adapter.one_off_taxes(v, self.taxes)

    def test_foreign_offer_never_prices_ch(self):
        v = self._bev()
        v["offers"] = [{"country": "AT", "currency": "EUR", "list_price_minor": 4200000}]
        with self.assertRaisesRegex(ValueError, "found 0"):
            self.adapter.one_off_taxes(v, self.taxes)

    def test_missing_price_refused(self):
        v = self._bev()
        v["offers"] = [{"country": "CH", "currency": "CHF"}]
        with self.assertRaisesRegex(ValueError, "missing list_price_minor"):
            self.adapter.one_off_taxes(v, self.taxes)

    def test_weight_above_3500_refused(self):
        v = self._ice()
        v["dimensions"]["max_permissible_mass_kg"] = 3501
        with self.assertRaisesRegex(ValueError, "outside 0-3500 kg"):
            ch_adapter.annual_verkehrsabgabe(v, self.taxes)

    def test_unknown_powertrain_refused(self):
        v = self._ice()
        v["identity"]["powertrain"] = "ice_gas"
        with self.assertRaisesRegex(ValueError, "unsupported"):
            self.adapter.one_off_taxes(v, self.taxes)

    def test_registration_before_effective_from_refused(self):
        v = self._bev()
        v["registration"]["first_registration_date"] = "2023-12-31"
        with self.assertRaisesRegex(ValueError, "before the pack effective_from"):
            self.adapter.one_off_taxes(v, self.taxes)

    def test_stated_energy_label_without_co2_refused(self):
        v = self._ice()
        del v["emissions"]["co2_wltp_gpkm"]
        with self.assertRaisesRegex(ValueError, "missing emissions.co2_wltp_gpkm"):
            ch_adapter.bonus_rate(v, self.taxes)

    def test_fractional_units_round_up(self):
        v = self._ice()
        v["extensions"]["engine_displacement_cm3"] = 1598.2  # -> 1599, band 1401-1600: 108
        v["dimensions"]["max_permissible_mass_kg"] = 2200.5  # -> 2201, band 2201-2400: 310
        self.assertEqual(ch_adapter.annual_verkehrsabgabe(v, self.taxes), 418.0)

    def test_explicit_net_offer_value_overrides_derivation(self):
        v = self._bev()
        v["offers"][0]["purchase_price_excl_vat_chf"] = 46253.47
        self.assertEqual(self.adapter.one_off_taxes(v, self.taxes), 1850.14)

    def test_mfk_schedule(self):
        _, inspections = self.adapter.load(ROOT)[1:]
        v = self._bev()
        first = date(2026, 3, 1)
        # 5-year horizon: first due date equals the exclusive end -> none.
        self.assertEqual(self.adapter.inspection_due_dates(v, inspections, first, date(2031, 3, 1)), [])
        # 11-year horizon: due at 5, 8 and 10 years.
        self.assertEqual(self.adapter.inspection_due_dates(v, inspections, first, date(2037, 3, 1)),
                         [date(2031, 3, 1), date(2034, 3, 1), date(2036, 3, 1)])
        # Used-car ownership start after registration keeps the registration anchor.
        self.assertEqual(self.adapter.inspection_due_dates(v, inspections, date(2032, 1, 1), date(2037, 3, 1)),
                         [date(2034, 3, 1), date(2036, 3, 1)])


if __name__ == "__main__":
    unittest.main()