"""Depreciation v1 (owner decision D3): user resale or labelled default curve."""
import copy
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for path in (ROOT, ROOT / "scripts"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from engine.valuation import depreciation as dep  # noqa: E402
from tco_engine import calculate_tco, load_country_config  # noqa: E402

DIESEL = {
    "variant_id": "test.diesel",
    "identity": {"make": "Test", "model": "ICE", "powertrain": "ice_diesel", "vehicle_class": "M1"},
    "registration": {"first_registration_date": "2026-03-01"},
    "performance": {"power_w": 110000, "combustion_engine_power_w": 110000},
    "dimensions": {"own_weight_kg": 1700, "max_permissible_mass_kg": 2250},
    "emissions": {"co2_wltp_gpkm": 152},
    "extensions": {"fuel_consumption_l_100km": {"wltp_combined": 5.8}},
    "offers": [{"purchase_price_excl_vat_eur": 37000, "list_price_minor": 4499000}],
    "provenance": {"confidence": "low"},
}


def tco():
    taxes, defaults, inspections = load_country_config(ROOT)
    return calculate_tco(copy.deepcopy(DIESEL), taxes, defaults, inspections, allow_draft=True), \
        defaults["horizon_years_default"]


class CurveFileTests(unittest.TestCase):
    def test_default_file_is_an_unverified_assumption(self):
        curves = dep.load_default_curves()
        self.assertEqual((curves["status"], curves["verified"], curves["source"]), ("ASSUMPTION", False, None))
        for pt in ("ice_petrol", "ice_diesel", "hev", "phev", "bev"):
            self.assertIn(pt, curves["powertrain_map"])

    def test_bad_curve_parameters_are_refused(self):
        for bad in (1.0, -0.1, float("nan"), float("inf"), "0.2", True, None):
            with self.subTest(bad=bad), self.assertRaises(dep.DepreciationError):
                dep._fraction(bad, "x")


class ResidualValueTests(unittest.TestCase):
    curves = {"curve_set_id": "t", "max_years": 15, "curves": {"ice": {"first_year_loss": 0.2, "annual_loss": 0.1}},
              "powertrain_map": {"ice_petrol": "ice"}}

    def test_default_curve_arithmetic_in_cents(self):
        r = dep.residual_value(30000, 3, "ice_petrol", curves=self.curves)
        # 30000 * 0.8 * 0.9^2 = 19440.00
        self.assertEqual((r["residual_value_eur"], r["depreciation_eur"], r["residual_pct"]), (19440.0, 10560.0, 64.8))
        self.assertEqual((r["method"], r["confidence"]), ("default_curve", "low"))
        self.assertIn("NOT VERIFIED", r["label"])

    def test_one_year_is_first_year_loss_only(self):
        self.assertEqual(dep.residual_value(10000, 1, "ice_petrol", curves=self.curves)["residual_value_eur"], 8000.0)

    def test_user_resale_is_used_as_given(self):
        r = dep.residual_value(30000, 5, "bev", resale_value_eur="12345.67")
        self.assertEqual((r["depreciation_eur"], r["method"], r["confidence"]), (17654.33, "user_resale", "user_supplied"))
        self.assertEqual(dep.residual_value(30000, 5, "bev", resale_value_eur=0)["depreciation_eur"], 30000.0)

    def test_fail_closed_inputs(self):
        cases = [
            dict(acquisition_price_eur=0, years=3, powertrain="ice_petrol"),
            dict(acquisition_price_eur=-1, years=3, powertrain="ice_petrol"),
            dict(acquisition_price_eur=float("nan"), years=3, powertrain="ice_petrol"),
            dict(acquisition_price_eur="abc", years=3, powertrain="ice_petrol"),
            dict(acquisition_price_eur=None, years=3, powertrain="ice_petrol"),
            dict(acquisition_price_eur=True, years=3, powertrain="ice_petrol"),
            dict(acquisition_price_eur=30000, years=0, powertrain="ice_petrol"),
            dict(acquisition_price_eur=30000, years=2.5, powertrain="ice_petrol"),
            dict(acquisition_price_eur=30000, years=16, powertrain="ice_petrol"),
            dict(acquisition_price_eur=30000, years=3, powertrain="steam"),
            dict(acquisition_price_eur=30000, years=3, powertrain=None),
        ]
        for kw in cases:
            with self.subTest(**{k: repr(v) for k, v in kw.items()}), self.assertRaises(dep.DepreciationError):
                dep.residual_value(curves=self.curves, **kw)
        with self.assertRaisesRegex(dep.DepreciationError, "exceeds"):
            dep.residual_value(30000, 3, "ice_petrol", resale_value_eur=30000.01)
        with self.assertRaises(dep.DepreciationError):
            dep.residual_value(30000, 3, "ice_petrol", resale_value_eur=float("inf"))


class OwnershipCostTests(unittest.TestCase):
    def setUp(self):
        self.result, self.years = tco()

    def test_tco_result_is_not_mutated(self):
        before = copy.deepcopy(self.result)
        dep.ownership_cost(self.result, years=self.years, acquisition_price_eur=44990,
                           acquisition_includes_one_off_taxes=True)
        self.assertEqual(self.result, before)

    def test_nova_is_not_counted_twice_when_price_includes_it(self):
        incl = dep.ownership_cost(self.result, years=self.years, acquisition_price_eur=44990,
                                  acquisition_includes_one_off_taxes=True, resale_value_eur=20000)
        excl = dep.ownership_cost(self.result, years=self.years, acquisition_price_eur=44990,
                                  acquisition_includes_one_off_taxes=False, resale_value_eur=20000)
        nova = self.result["nova_eur"]
        self.assertGreater(nova, 0)
        self.assertAlmostEqual(incl["running_costs_eur"], round(self.result["total_5y_eur"] - nova, 2), places=2)
        self.assertAlmostEqual(excl["total_ownership_cost_eur"] - incl["total_ownership_cost_eur"], nova, places=2)
        self.assertAlmostEqual(incl["total_ownership_cost_eur"], incl["running_costs_eur"] + 24990, places=2)

    def test_default_curve_result_is_labelled(self):
        r = dep.ownership_cost(self.result, years=self.years, acquisition_price_eur=44990,
                               acquisition_includes_one_off_taxes=True)
        self.assertEqual(r["depreciation"]["method"], "default_curve")
        self.assertIn("NOT VERIFIED", r["ownership_label"])
        self.assertAlmostEqual(r["monthly_ownership_cost_eur"],
                               round(r["total_ownership_cost_eur"] / (self.years * 12), 2), places=2)

    def test_tax_basis_must_be_explicit_and_horizon_must_match(self):
        for bad in (None, "yes", 1):
            with self.subTest(bad=bad), self.assertRaises(dep.DepreciationError):
                dep.ownership_cost(self.result, years=self.years, acquisition_price_eur=44990,
                                   acquisition_includes_one_off_taxes=bad)
        with self.assertRaisesRegex(dep.DepreciationError, "horizon"):
            dep.ownership_cost(self.result, years=self.years + 1, acquisition_price_eur=44990,
                               acquisition_includes_one_off_taxes=True)


if __name__ == "__main__":
    unittest.main()
