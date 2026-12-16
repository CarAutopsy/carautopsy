"""Fail-closed refusals of the Austrian TCO engine for missing, contradictory,
non-finite or unsupported inputs.

Each refusal is pinned to its specific message, so a test that only expects a
generic ValueError cannot hide a different failure. No tax rule, rate or tier
is introduced or changed here. The cases use the existing AT country pack, and
the vehicles are synthetic fixtures.
"""
import copy
import json
import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from tco_engine import (assert_tax_pack_publishable, calculate_tco, load_country_config,  # noqa: E402
                        motor_monthly, nova)

ROOT = Path(__file__).resolve().parents[1]


def vehicle(pt):
    v = {
        "variant_id": "refusal-fixture",
        "identity": {"make": "Test", "model": "Car", "powertrain": pt, "vehicle_class": "M1"},
        "registration": {"record_level": "instance", "first_registration_date": "2026-01-15"},
        "performance": {"combustion_engine_power_w": 140000, "electric_motor_continuous_power_w": 60000},
        "dimensions": {"own_weight_kg": 1450, "max_permissible_mass_kg": 2000},
        "emissions": {"co2_wltp_gpkm": 180, "co2_wltp_weighted_combined_gpkm": 30},
        "offers": [{"country": "AT", "currency": "EUR", "purchase_price_excl_vat_eur": 20000}],
    }
    if pt == "bev":
        v["energy"] = {"consumption_wh_km": {"real_world": 180}}
    else:
        v["extensions"] = {"fuel_consumption_l_100km": {"real_world": 6}}
    return v


def set_path(v, path, value):
    node = v
    keys = path.split(".")
    for key in keys[:-1]:
        node = node[int(key)] if isinstance(node, list) else node[key]
    if isinstance(node, list):
        node[int(keys[-1])] = value
    else:
        node[keys[-1]] = value


class TcoEngineRefusalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t, cls.d, cls.i = load_country_config(ROOT)

    def test_baseline_fixtures_calculate(self):
        # Guards against vacuous refusals: the unmodified fixtures are valid.
        for pt in ("bev", "ice_petrol", "ice_diesel", "phev"):
            self.assertGreaterEqual(motor_monthly(vehicle(pt), self.t), 0)
        self.assertGreaterEqual(nova(vehicle("ice_petrol"), self.t), 0)

    def test_non_finite_statutory_inputs_are_refused_not_taxed(self):
        # max(x, nan) returns x and nan comparisons are False, so non-finite
        # input could otherwise yield a "minimum" tax instead of a refusal.
        # Python's json accepts NaN/Infinity tokens, so catalog JSON can carry them.
        cases = [
            ("bev", "performance.electric_motor_continuous_power_w", motor_monthly),
            ("bev", "dimensions.own_weight_kg", motor_monthly),
            ("bev", "dimensions.max_permissible_mass_kg", motor_monthly),
            ("ice_petrol", "performance.combustion_engine_power_w", motor_monthly),
            ("ice_petrol", "emissions.co2_wltp_gpkm", motor_monthly),
            ("ice_petrol", "dimensions.max_permissible_mass_kg", motor_monthly),
            ("phev", "emissions.co2_wltp_weighted_combined_gpkm", motor_monthly),
            ("ice_petrol", "emissions.co2_wltp_gpkm", nova),
            ("ice_petrol", "offers.0.purchase_price_excl_vat_eur", nova),
        ]
        for pt, path, func in cases:
            for bad in (math.nan, math.inf, -math.inf):
                v = vehicle(pt)
                set_path(v, path, bad)
                with self.subTest(pt=pt, path=path, value=bad, func=func.__name__), \
                        self.assertRaisesRegex(ValueError, "finite number"):
                    func(v, self.t)

    def test_nan_from_catalog_json_is_refused(self):
        v = json.loads(json.dumps(vehicle("bev")).replace('"own_weight_kg": 1450', '"own_weight_kg": NaN'))
        self.assertTrue(math.isnan(v["dimensions"]["own_weight_kg"]))
        with self.assertRaisesRegex(ValueError, "own_weight_kg must be a finite number"):
            motor_monthly(v, self.t)

    def test_non_numeric_statutory_inputs_are_refused(self):
        for bad in ("1450", "heavy", [1450], {"kg": 1450}):
            v = vehicle("bev")
            v["dimensions"]["own_weight_kg"] = bad
            with self.subTest(value=bad), self.assertRaisesRegex(ValueError, "finite number"):
                motor_monthly(v, self.t)

    def test_boolean_statutory_input_is_missing_not_one(self):
        v = vehicle("bev")
        v["dimensions"]["own_weight_kg"] = True
        with self.assertRaisesRegex(ValueError, "missing dimensions.own_weight_kg"):
            motor_monthly(v, self.t)

    def test_negative_bev_inputs_are_refused(self):
        for path in ("performance.electric_motor_continuous_power_w", "dimensions.own_weight_kg"):
            v = vehicle("bev")
            set_path(v, path, -1)
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, "must be non-negative"):
                motor_monthly(v, self.t)

    def test_malformed_registration_date_is_refused(self):
        for bad in ("15.01.2026", "2026-13-01", "unknown", 2026):
            v = vehicle("ice_petrol")
            v["registration"]["first_registration_date"] = bad
            with self.subTest(value=bad), \
                    self.assertRaisesRegex(ValueError, "invalid registration.first_registration_date"):
                motor_monthly(v, self.t)

    def test_unsupported_vehicle_class_is_refused_for_both_taxes(self):
        v = vehicle("ice_petrol")
        v["identity"]["vehicle_class"] = "N1"
        with self.assertRaisesRegex(ValueError, "Versicherungssteuer unsupported for vehicle class N1"):
            motor_monthly(v, self.t)
        with self.assertRaisesRegex(ValueError, "NoVA calculation unsupported for vehicle class N1"):
            nova(v, self.t)

    def test_registration_year_without_rules_is_refused_not_defaulted(self):
        v = vehicle("ice_petrol")
        v["registration"]["first_registration_date"] = "2099-01-15"
        with self.assertRaisesRegex(ValueError, "Motor-tax ICE rules unavailable for first-registration year 2099"):
            motor_monthly(v, self.t)
        with self.assertRaisesRegex(ValueError, "NoVA rules unavailable for first-registration year 2099"):
            nova(v, self.t)

    def test_nova_rejects_zero_price(self):
        v = vehicle("ice_petrol")
        set_path(v, "offers.0.purchase_price_excl_vat_eur", 0)
        with self.assertRaisesRegex(ValueError, "price and CO2 must be positive/non-negative"):
            nova(v, self.t)

    def test_negative_statutory_inputs_are_refused_not_clamped(self):
        # Previously ICE CO2 -500 or power -5 still produced 61.92 / 63.36 EUR/month.
        cases = [
            ("ice_petrol", "emissions.co2_wltp_gpkm", motor_monthly),
            ("ice_petrol", "performance.combustion_engine_power_w", motor_monthly),
            ("ice_petrol", "dimensions.max_permissible_mass_kg", motor_monthly),
            ("phev", "emissions.co2_wltp_weighted_combined_gpkm", motor_monthly),
            ("ice_petrol", "emissions.co2_wltp_gpkm", nova),
            ("ice_petrol", "offers.0.purchase_price_excl_vat_eur", nova),
        ]
        for pt, path, func in cases:
            v = vehicle(pt)
            set_path(v, path, -5)
            with self.subTest(path=path, func=func.__name__), \
                    self.assertRaisesRegex(ValueError, "must be non-negative"):
                func(v, self.t)

    def test_integer_too_large_for_float_is_refused_not_overflow(self):
        for path in ("dimensions.own_weight_kg", "performance.electric_motor_continuous_power_w"):
            v = vehicle("bev")
            set_path(v, path, 10**400)
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, "finite number"):
                motor_monthly(v, self.t)

    def test_tier_schedule_gap_is_refused(self):
        t = copy.deepcopy(self.t)
        tiers = t["motorbezogene_versicherungssteuer"]["bev_m1"]["power"]["tiers"]
        tiers[-1] = {"up_to_kw": 60, "rate_eur_per_kw": tiers[-1]["rate_eur_per_kw"]}
        v = vehicle("bev")
        v["performance"]["electric_motor_continuous_power_w"] = 210000
        with self.assertRaisesRegex(ValueError, "does not cover the taxable amount"):
            motor_monthly(v, t)

    def test_publication_gate_rejects_incomplete_motor_schedules(self):
        t = copy.deepcopy(self.t)
        t["status"] = "verified"
        del t["motorbezogene_versicherungssteuer"]["bev_m1"]
        with self.assertRaisesRegex(ValueError, "motor-tax schedules are incomplete"):
            assert_tax_pack_publishable(t)

    def test_missing_bev_consumption_is_refused_without_default(self):
        v = vehicle("bev")
        v["energy"] = {"consumption_wh_km": {}}
        with self.assertRaisesRegex(ValueError, "finite positive BEV consumption"):
            calculate_tco(v, self.t, self.d, self.i, allow_draft=True)


if __name__ == "__main__":
    unittest.main()
