"""DACH-011 regression tests: German ownership TCO (engine branch).

DE ownership is supported only with an explicitly supplied resale value
(customer input or labelled hypothetical scenario) or a curve set
established for Germany. Austrian behaviour is preserved exactly. The
cross-worktree harness gates (historical isolation, cross-market refusal)
are pure functions and are tested here without a ledger checkout.
"""
import copy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
for path in (ROOT, ROOT / "scripts"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import dach011_de_ownership_replay as harness  # noqa: E402
from engine.valuation import depreciation as dep  # noqa: E402
from tco_engine import assert_tax_pack_publishable, calculate_tco, load_country_config  # noqa: E402


def de_bev_vehicle(continuous=None, own_weight=None, consumption=None):
    vehicle = {
        "variant_id": "test.de.bev",
        "identity": {"make": "Test", "model": "DEBev", "powertrain": "bev",
                     "vehicle_class": "M1"},
        "registration": {"first_registration_date": "2026-01-01"},
        "dimensions": {"max_permissible_mass_kg": 2200.0},
        "performance": {},
        "emissions": {"co2_wltp_gpkm": 0.0},
        "energy": {"consumption_wh_km": consumption or {"wltp_combined": 180.0}},
        "offers": [{"country": "DE", "currency": "EUR", "list_price_minor": 4500000}],
        "provenance": {"confidence": "research"},
    }
    if continuous is not None:
        vehicle["performance"]["electric_motor_continuous_power_w"] = continuous
    if own_weight is not None:
        vehicle["dimensions"]["own_weight_kg"] = own_weight
    return vehicle


def de_result():
    taxes, defaults, inspections = load_country_config(ROOT, "DE")
    result = calculate_tco(copy.deepcopy(de_bev_vehicle()), copy.deepcopy(taxes),
                           copy.deepcopy(defaults), copy.deepcopy(inspections),
                           allow_draft=True, country="DE",
                           ownership_start="2026-12-16", electricity_tariff=0.30)
    assert result is not None and result["country_pack"].startswith("DE@")
    return result


AT_DIESEL = {
    "variant_id": "test.diesel",
    "identity": {"make": "Test", "model": "ICE", "powertrain": "ice_diesel",
                 "vehicle_class": "M1"},
    "registration": {"first_registration_date": "2026-03-01"},
    "performance": {"power_w": 110000, "combustion_engine_power_w": 110000},
    "dimensions": {"own_weight_kg": 1700, "max_permissible_mass_kg": 2250},
    "emissions": {"co2_wltp_gpkm": 152},
    "extensions": {"fuel_consumption_l_100km": {"wltp_combined": 5.8}},
    "offers": [{"country": "AT", "currency": "EUR",
                "purchase_price_excl_vat_eur": 37000, "list_price_minor": 4499000}],
    "provenance": {"confidence": "low"},
}


def at_one_year_diesel(co2=156):
    taxes, defaults, inspections = load_country_config(ROOT)
    defaults["horizon_years_default"] = 1
    vehicle = copy.deepcopy(AT_DIESEL)
    vehicle["registration"]["first_registration_date"] = "2026-08-01"
    vehicle["emissions"]["co2_wltp_gpkm"] = co2
    vehicle["offers"] = [{"country": "AT", "currency": "EUR",
                          "purchase_price_excl_vat_eur": 10000, "list_price_minor": 2000000}]
    return calculate_tco(vehicle, taxes, defaults, inspections, allow_draft=True,
                         ownership_start="2029-08-01")


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


class GermanOwnershipTests(unittest.TestCase):
    def setUp(self):
        self.result = de_result()
        self.years = self.result["inputs"]["years"]

    def test_de_customer_resale_ownership(self):
        owned = dep.ownership_cost(
            self.result, years=self.years, acquisition_price_eur=45000,
            acquisition_includes_one_off_taxes=True, resale_value_eur=20000,
            acquisition_market="DE")
        self.assertEqual(owned["ownership_country"], "DE")
        self.assertTrue(owned["country_pack"].startswith("DE@"))
        self.assertEqual(owned["currency"], "EUR")
        self.assertEqual(owned["depreciation"]["method"], "user_resale")
        self.assertEqual(owned["depreciation"]["confidence"], "user_supplied")
        self.assertIn("NOT VERIFIED", owned["ownership_label"])
        self.assertEqual(owned["depreciation"]["depreciation_eur"], 25000.0)
        # DE one-off tax is 0 in the pack: nothing subtracted, nothing duplicated.
        self.assertEqual(owned["nova_eur"], 0.0)
        self.assertEqual(owned["running_costs_eur"], owned["total_5y_eur"])
        self.assertAlmostEqual(owned["total_ownership_cost_eur"],
                               owned["total_5y_eur"] + 25000.0, places=2)
        self.assertAlmostEqual(owned["monthly_ownership_cost_eur"],
                               round(owned["total_ownership_cost_eur"] / (self.years * 12), 2),
                               places=2)

    def test_de_customer_provided_acquisition_input(self):
        owned = dep.ownership_cost(
            self.result, years=self.years, acquisition_price_eur=45000,
            acquisition_includes_one_off_taxes=True, resale_value_eur=20000,
            acquisition_customer_provided=True)
        self.assertEqual(owned["ownership_country"], "DE")

    def test_de_missing_residual_refusal(self):
        with self.assertRaisesRegex(dep.DepreciationError, "RESIDUAL_VALUE_REQUIRED"):
            dep.ownership_cost(self.result, years=self.years, acquisition_price_eur=45000,
                               acquisition_includes_one_off_taxes=True,
                               acquisition_market="DE")
        with self.assertRaisesRegex(dep.DepreciationError, "RESIDUAL_VALUE_REQUIRED"):
            dep.ownership_cost(self.result, years=self.years, acquisition_price_eur=45000,
                               acquisition_includes_one_off_taxes=True,
                               hypothetical_scenario=True, acquisition_market="DE")

    def test_de_explicit_hypothetical_residual_scenarios(self):
        totals = []
        for pct in (30, 40, 50):
            resale = 45000 * pct / 100
            owned = dep.ownership_cost(
                self.result, years=self.years, acquisition_price_eur=45000,
                acquisition_includes_one_off_taxes=True, resale_value_eur=resale,
                hypothetical_scenario=True, acquisition_market="DE")
            self.assertEqual(owned["depreciation"]["method"],
                             "user_resale_hypothetical_scenario")
            self.assertEqual(owned["depreciation"]["confidence"], "hypothetical_scenario")
            self.assertIn("HYPOTHETICAL", owned["depreciation"]["label"])
            self.assertIn("not a market forecast", owned["depreciation"]["label"])
            self.assertEqual(owned["depreciation"]["residual_value_eur"], resale)
            self.assertEqual(owned["depreciation"]["depreciation_eur"], 45000 - resale)
            # Operating line is untouched by the resale assumption.
            for field in ("total_5y_eur", "nova_eur", "motor_tax_horizon_eur",
                          "energy_5y_eur", "maintenance_5y_eur", "insurance_5y_eur",
                          "tyres_5y_eur", "inspection_5y_eur"):
                self.assertEqual(owned[field], self.result[field], field)
            totals.append(owned["total_ownership_cost_eur"])
        self.assertEqual(totals, sorted(totals, reverse=True))

    def test_de_curve_only_when_established_for_germany(self):
        curves = dep.load_default_curves()
        self.assertEqual(curves.get("applicable_markets"), ["AT"])
        self.assertIs(curves.get("verified"), False)
        established = {**copy.deepcopy(curves), "applicable_markets": ["AT", "DE"],
                       "curve_set_id": "test-de-established"}
        owned = dep.ownership_cost(
            self.result, years=self.years, acquisition_price_eur=45000,
            acquisition_includes_one_off_taxes=True, curves=established,
            acquisition_market="DE")
        self.assertEqual(owned["depreciation"]["method"], "default_curve")

    def test_de_ownership_without_continuous_motor_power(self):
        # The DE BEV operating engine needs neither continuous power nor own
        # weight (tax on permissible mass only); ownership must not add them.
        taxes, defaults, inspections = load_country_config(ROOT, "DE")
        vehicle = de_bev_vehicle(continuous=None, own_weight=None,
                                 consumption={"real_world": 200.0})
        result = calculate_tco(vehicle, taxes, defaults, inspections, allow_draft=True,
                               country="DE", ownership_start="2026-12-16",
                               electricity_tariff=0.30)
        self.assertIsNotNone(result)
        owned = dep.ownership_cost(result, years=result["inputs"]["years"],
                                   acquisition_price_eur=45000,
                                   acquisition_includes_one_off_taxes=True,
                                   resale_value_eur=18000, acquisition_market="DE")
        self.assertEqual(owned["ownership_country"], "DE")

    def test_no_duplicate_one_off_taxation(self):
        incl = dep.ownership_cost(self.result, years=self.years,
                                  acquisition_price_eur=45000,
                                  acquisition_includes_one_off_taxes=True,
                                  resale_value_eur=20000, acquisition_market="DE")
        excl = dep.ownership_cost(self.result, years=self.years,
                                  acquisition_price_eur=45000,
                                  acquisition_includes_one_off_taxes=False,
                                  resale_value_eur=20000, acquisition_market="DE")
        self.assertEqual(incl["total_ownership_cost_eur"],
                         excl["total_ownership_cost_eur"])
        self.assertEqual(incl["running_costs_eur"], incl["total_5y_eur"])

    def test_no_mutation_of_input_tco_result(self):
        before = copy.deepcopy(self.result)
        dep.ownership_cost(self.result, years=self.years, acquisition_price_eur=45000,
                           acquisition_includes_one_off_taxes=True,
                           resale_value_eur=13500, hypothetical_scenario=True,
                           acquisition_market="DE")
        self.assertEqual(self.result, before)

    def test_deterministic_replay(self):
        kwargs = dict(years=self.years, acquisition_price_eur=45000,
                      acquisition_includes_one_off_taxes=True,
                      resale_value_eur=18000, hypothetical_scenario=True,
                      acquisition_market="DE")
        first = dep.ownership_cost(copy.deepcopy(self.result), **kwargs)
        second = dep.ownership_cost(copy.deepcopy(self.result), **kwargs)
        self.assertEqual(canonical(first), canonical(second))

    def test_research_outputs_remain_non_publishable(self):
        taxes, _, _ = load_country_config(ROOT, "DE")
        self.assertEqual(taxes.get("status"), "draft")
        with self.assertRaises(ValueError):
            assert_tax_pack_publishable(taxes, country="DE")
        owned = dep.ownership_cost(self.result, years=self.years,
                                   acquisition_price_eur=45000,
                                   acquisition_includes_one_off_taxes=True,
                                   resale_value_eur=20000, acquisition_market="DE")
        self.assertTrue(owned["country_pack"].endswith("-draft"))
        source = Path(harness.__file__).read_text(encoding="utf-8")
        self.assertIn('"publishable": False', source)


class GermanRefusalTests(unittest.TestCase):
    def setUp(self):
        self.result = de_result()
        self.years = self.result["inputs"]["years"]

    def _owned(self, result=None, **overrides):
        kwargs = dict(years=self.years, acquisition_price_eur=45000,
                      acquisition_includes_one_off_taxes=True,
                      resale_value_eur=20000, acquisition_market="DE")
        kwargs.update(overrides)
        return dep.ownership_cost(result or self.result, **kwargs)

    def test_invalid_country_pack(self):
        for bad in ("FR@1.0", "DE@", "AT@", "DE1.0", "de@0.1.0-draft", "", None, 42,
                    "DE@1.0 draft", "DE@@1.0"):
            with self.subTest(pack=bad), self.assertRaisesRegex(
                    dep.DepreciationError, "AT/EUR or DE/EUR"):
                self._owned({**self.result, "country_pack": bad})

    def test_invalid_currency(self):
        for bad in ("CHF", "USD", "eur", "", None, 0):
            with self.subTest(currency=bad), self.assertRaisesRegex(
                    dep.DepreciationError, "AT/EUR or DE/EUR"):
                self._owned({**self.result, "currency": bad})

    def test_invalid_acquisition_values(self):
        for bad in (0, 0.0, -1, -45000.0, True, False, float("nan"), float("inf"),
                    float("-inf"), "abc", None):
            with self.subTest(acquisition=repr(bad)), self.assertRaises(dep.DepreciationError):
                self._owned(acquisition_price_eur=bad)

    def test_invalid_resale_values(self):
        for bad in (-1, -0.01, True, float("nan"), float("inf"), "abc", 45000.01):
            with self.subTest(resale=repr(bad)), self.assertRaises(dep.DepreciationError):
                self._owned(resale_value_eur=bad)
        # Documented existing contract: zero resale is allowed (full depreciation).
        owned = self._owned(resale_value_eur=0)
        self.assertEqual(owned["depreciation"]["depreciation_eur"], 45000.0)
        # Resale equal to acquisition (no depreciation) is allowed.
        owned = self._owned(resale_value_eur=45000)
        self.assertEqual(owned["depreciation"]["depreciation_eur"], 0.0)

    def test_invalid_ownership_horizon(self):
        for bad_years in (True, 0, -1, 2.5, float(self.years), str(self.years), None,
                          self.years + 1, self.years - 1):
            with self.subTest(years=repr(bad_years)), self.assertRaises(dep.DepreciationError):
                self._owned(years=bad_years)
        for bad_inputs in ({"years": True}, {"years": float(self.years)}, {}, None):
            with self.subTest(inputs=bad_inputs), self.assertRaises(dep.DepreciationError):
                self._owned({**self.result, "inputs": bad_inputs})

    def test_foreign_market_acquisition_refusal(self):
        with self.assertRaisesRegex(dep.DepreciationError, "cross-market"):
            self._owned(acquisition_market="AT")
        with self.assertRaises(dep.DepreciationError):
            self._owned(acquisition_market="FR")
        with self.assertRaises(dep.DepreciationError):
            self._owned(acquisition_market=42)
        with self.assertRaises(dep.DepreciationError):
            self._owned(acquisition_customer_provided="yes")
        # Harness gate: an AT-attested population price is refused for DE.
        row = {"market": "DE", "cohort": "STRICT", "price_origin": "verified_local",
               "source_market": "DE"}
        with self.assertRaisesRegex(harness.HarnessError, "CROSS_MARKET"):
            harness.current_de_gate(row, acquisition_market="AT")
        self.assertEqual(harness.current_de_gate(row, acquisition_market="DE"),
                         "german_current_market_price")


class AustrianUnchangedTests(unittest.TestCase):
    def test_at_default_curve_ownership_exact(self):
        result = at_one_year_diesel(156)
        owned = dep.ownership_cost(result, years=1, acquisition_price_eur=20000,
                                   acquisition_includes_one_off_taxes=False,
                                   resale_value_eur=10000)
        self.assertEqual((owned["list_price_eur"], owned["nova_eur"],
                          owned["total_ownership_cost_eur"]), (20000, 1030, 15372.90))
        self.assertTrue(owned["country_pack"].startswith("AT@"))
        self.assertEqual(owned["ownership_country"], "AT")

    def test_at_default_curve_still_used_without_resale(self):
        taxes, defaults, inspections = load_country_config(ROOT)
        vehicle = copy.deepcopy(AT_DIESEL)
        result = calculate_tco(vehicle, taxes, defaults, inspections, allow_draft=True)
        years = defaults["horizon_years_default"]
        owned = dep.ownership_cost(result, years=years, acquisition_price_eur=44990,
                                   acquisition_includes_one_off_taxes=True)
        self.assertEqual(owned["depreciation"]["method"], "default_curve")
        self.assertEqual(owned["ownership_country"], "AT")

    def test_at_nova_removed_exactly_once(self):
        result = at_one_year_diesel(156)
        incl = dep.ownership_cost(result, years=1, acquisition_price_eur=20000,
                                  acquisition_includes_one_off_taxes=True,
                                  resale_value_eur=10000)
        excl = dep.ownership_cost(result, years=1, acquisition_price_eur=20000,
                                  acquisition_includes_one_off_taxes=False,
                                  resale_value_eur=10000)
        self.assertAlmostEqual(excl["total_ownership_cost_eur"]
                               - incl["total_ownership_cost_eur"], result["nova_eur"], places=2)

    def test_at_cross_market_attestation_refused(self):
        result = at_one_year_diesel(156)
        with self.assertRaisesRegex(dep.DepreciationError, "cross-market"):
            dep.ownership_cost(result, years=1, acquisition_price_eur=20000,
                               acquisition_includes_one_off_taxes=False,
                               resale_value_eur=10000, acquisition_market="DE")


class HistoricalIsolationTests(unittest.TestCase):
    def _row(self, cohort, origin):
        return {"market": "DE", "cohort": cohort, "price_origin": origin,
                "source_market": "DE"}

    def test_historical_classification_and_gates(self):
        current = self._row("MONTH", "verified_local")
        historical = self._row("historical_price", "historical_price")
        self.assertEqual(harness.classify_de_row(current), "current_local")
        self.assertEqual(harness.classify_de_row(historical), "historical")
        with self.assertRaisesRegex(harness.HarnessError,
                                    "CUSTOMER_ACQUISITION_PRICE_REQUIRED"):
            harness.current_de_gate(historical, acquisition_market="DE")
        self.assertEqual(harness.historical_scenario_gate(historical),
                         "historical_german_price_reference_not_current_offer")
        with self.assertRaises(harness.HarnessError):
            harness.historical_scenario_gate(current)
        # An explicit customer acquisition price is the current-ownership
        # path for a historical row; the historical population price itself
        # is never promoted.
        self.assertEqual(
            harness.current_de_gate(historical, acquisition_market="DE",
                                    customer_provided=True),
            "explicit_customer_acquisition_price")


if __name__ == "__main__":
    unittest.main()
