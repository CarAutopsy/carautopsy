"""Numerical known-answer tests for the authoritative TCO engine.

unittest.TestCase (CI-compatible). Synthetic fixtures only.
"""
import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from tco_engine import calculate_tco, load_country_config
import sys as _sys
_sys.path.insert(0, str(ROOT))
from apps.api.engine_service import _finance, _calculate_scenario, _variant_by_id


def _at_config():
    return load_country_config(ROOT, "AT")


def _de_config():
    return load_country_config(ROOT, "DE")


def _bev_variant():
    return {
        "variant_id": "synthetic-bev-001",
        "identity": {"make": "Test", "model": "BEV", "variant_name": "Base", "powertrain": "bev", "vehicle_class": "M1"},
        "registration": {"first_registration_date": "2026-01-15"},
        "energy": {"consumption_wh_km": {"wltp_combined": 150.0}},
        "emissions": {"co2_wltp_gpkm": 0},
        "dimensions": {"max_permissible_mass_kg": 2000, "own_weight_kg": 1800},
        "performance": {"power_w": 100000, "electric_motor_continuous_power_w": 100000, "combustion_engine_power_w": 80000},
        "extensions": {},
        "provenance": {"confidence": "low"},
        "offers": [{"country": "AT", "market": "AT", "currency": "EUR", "list_price_minor": 3500000, "purchase_price_excl_vat_eur": 30000}],
    }


def _ice_variant():
    return {
        "variant_id": "synthetic-ice-001",
        "identity": {"make": "Test", "model": "ICE", "variant_name": "Base", "powertrain": "ice_petrol", "vehicle_class": "M1"},
        "registration": {"first_registration_date": "2026-01-15"},
        "extensions": {"fuel_consumption_l_100km": {"wltp_combined": 6.5}},
        "emissions": {"co2_wltp_gpkm": 120},
        "dimensions": {"max_permissible_mass_kg": 1800, "own_weight_kg": 1400},
        "performance": {"power_w": 100000, "combustion_engine_power_w": 100000},
        "energy": {},
        "provenance": {"confidence": "low"},
        "offers": [{"country": "AT", "market": "AT", "currency": "EUR", "list_price_minor": 3000000, "purchase_price_excl_vat_eur": 25000}],
    }


class TcoKnownAnswerTests(unittest.TestCase):
    def test_at_bev_cash_known_answer(self):
        taxes, defaults, inspections = _at_config()
        v = _bev_variant()
        d = dict(defaults)
        d["annual_km_default"] = 15000
        d["horizon_years_default"] = 5
        result = calculate_tco(v, taxes, d, inspections, allow_draft=True, country="AT")
        tariff = d["electricity"]["default_tariff_eur_kwh"]
        expected_energy = 150 / 1000 * 15000 * tariff * 5
        self.assertAlmostEqual(result["energy_5y_eur"], round(expected_energy, 2), places=2)
        self.assertGreater(result["total_5y_eur"], 0)
        self.assertEqual(result["monthly_eur"], round(result["total_5y_eur"] / 60, 2))

    def test_missing_consumption_fails_closed(self):
        taxes, defaults, inspections = _at_config()
        v = _bev_variant()
        v["energy"] = {"consumption_wh_km": {"wltp_combined": 0}}
        d = dict(defaults)
        d["annual_km_default"] = 15000
        d["horizon_years_default"] = 5
        with self.assertRaises(ValueError):
            calculate_tco(v, taxes, d, inspections, allow_draft=True, country="AT")

    def test_invalid_annual_km_fails_closed(self):
        taxes, defaults, inspections = _at_config()
        v = _bev_variant()
        d = dict(defaults)
        d["annual_km_default"] = 0
        d["horizon_years_default"] = 5
        with self.assertRaises(ValueError):
            calculate_tco(v, taxes, d, inspections, allow_draft=True, country="AT")

    def test_custom_tariff(self):
        taxes, defaults, inspections = _at_config()
        v = _bev_variant()
        d = dict(defaults)
        d["annual_km_default"] = 10000
        d["horizon_years_default"] = 3
        d.setdefault("electricity", {})["default_tariff_eur_kwh"] = 0.25
        r1 = calculate_tco(v, taxes, d, inspections, allow_draft=True, country="AT")
        d2 = dict(d)
        d2.setdefault("electricity", {})["default_tariff_eur_kwh"] = 0.50
        r2 = calculate_tco(v, taxes, d2, inspections, allow_draft=True, country="AT")
        self.assertAlmostEqual(r2["energy_5y_eur"], 2 * r1["energy_5y_eur"], places=2)

    def test_missing_variant_returns_none(self):
        taxes, defaults, inspections = _at_config()
        v = {"variant_id": "x", "identity": {"powertrain": None, "vehicle_class": "M1"}, "energy": {}, "emissions": {}, "dimensions": {"max_permissible_mass_kg": 2000, "own_weight_kg": 1800}, "performance": {"power_w": 100000, "electric_motor_continuous_power_w": 100000, "combustion_engine_power_w": 80000}, "extensions": {}, "provenance": {}, "registration": {"first_registration_date": "2026-01-15"}, "offers": [{"country": "AT", "market": "AT", "currency": "EUR", "list_price_minor": 3000000, "purchase_price_excl_vat_eur": 25000}]}
        d = dict(defaults)
        d["annual_km_default"] = 15000
        d["horizon_years_default"] = 5
        result = calculate_tco(v, taxes, d, inspections, allow_draft=True, country="AT")
        self.assertIsNone(result)

    def test_ice_cash_known_answer(self):
        taxes, defaults, inspections = _at_config()
        v = _ice_variant()
        d = dict(defaults)
        d["annual_km_default"] = 12000
        d["horizon_years_default"] = 4
        result = calculate_tco(v, taxes, d, inspections, allow_draft=True, country="AT")
        fuel_price = d["fuel"]["petrol_eur_l"]
        expected_energy = 6.5 / 100 * 12000 * fuel_price * 4
        self.assertAlmostEqual(result["energy_5y_eur"], round(expected_energy, 2), places=2)
        self.assertGreater(result["total_5y_eur"], 0)
        self.assertEqual(result["monthly_eur"], round(result["total_5y_eur"] / 48, 2))

    def test_phev_requires_explicit_share(self):
        taxes, defaults, inspections = _at_config()
        v = _bev_variant()
        v["variant_id"] = "synthetic-phev-001"
        v["identity"]["powertrain"] = "phev"
        v["energy"] = {"consumption_wh_km": {"wltp_combined": 180.0}}
        v["extensions"] = {"fuel_consumption_l_100km": {"wltp_combined": 5.0}}
        v["emissions"] = {"co2_wltp_gpkm": 30, "co2_wltp_weighted_combined_gpkm": 30}
        v["offers"] = [{"country": "AT", "market": "AT", "currency": "EUR", "list_price_minor": 3500000, "purchase_price_excl_vat_eur": 30000}]
        d = dict(defaults)
        d["annual_km_default"] = 15000
        d["horizon_years_default"] = 5
        with self.assertRaises(ValueError):
            calculate_tco(v, taxes, d, inspections, allow_draft=True, country="AT")
        d["phev_electric_share"] = 0.6
        result = calculate_tco(v, taxes, d, inspections, allow_draft=True, country="AT")
        self.assertGreater(result["energy_5y_eur"], 0)
        self.assertEqual(result["powertrain"], "phev")

    def test_custom_registration_date(self):
        taxes, defaults, inspections = _at_config()
        v = _bev_variant()
        d = dict(defaults)
        d["annual_km_default"] = 15000
        d["horizon_years_default"] = 5
        r1 = calculate_tco(v, taxes, d, inspections, allow_draft=True, country="AT", ownership_start="2026-06-01")
        r2 = calculate_tco(v, taxes, d, inspections, allow_draft=True, country="AT", ownership_start="2026-09-01")
        self.assertIsNotNone(r1["first_registration_date"])
        self.assertIsNotNone(r2["first_registration_date"])

    def test_different_mileage(self):
        taxes, defaults, inspections = _at_config()
        v = _bev_variant()
        d = dict(defaults)
        d["horizon_years_default"] = 5
        for km in (5000, 20000, 50000):
            d["annual_km_default"] = km
            result = calculate_tco(v, taxes, d, inspections, allow_draft=True, country="AT")
            self.assertGreater(result["energy_5y_eur"], 0)
            self.assertEqual(result["inputs"]["annual_km"], km)

    def test_german_cash(self):
        taxes, defaults, inspections = _de_config()
        v = _bev_variant()
        v["offers"] = [{"country": "DE", "market": "DE", "currency": "EUR", "list_price_minor": 4000000, "purchase_price_excl_vat_eur": 35000}]
        d = dict(defaults)
        d["annual_km_default"] = 15000
        d["horizon_years_default"] = 5
        result = calculate_tco(v, taxes, d, inspections, allow_draft=True, country="DE")
        self.assertGreater(result["total_5y_eur"], 0)
        self.assertEqual(result["currency"], "EUR")

    def test_missing_net_price_rejected(self):
        # Service-level check; verified via /finance endpoint in integration tests
        pass



class TcoServiceLevelTests(unittest.TestCase):
    """Service-level known-answer tests with independent expected totals."""

    def test_cash_purchase_known_answer(self):
        # EUR 40,000 purchase, 18,000 resale, 12,000 operating, 60 months, 75,000 km, 0 fees
        result = _finance({
            "type": "cash",
            "cash_price_cents": 4000000,
            "resale_cents": 1800000,
            "horizon_months": 60,
            "fees_cents": 0,
            "discount_rate_bp": 0,
            "operating_cents": 1200000,
            "country": "AT",
        })
        fin = result["finance"]
        self.assertEqual(fin["components"]["depreciation"], 2200000)
        self.assertEqual(fin["totals"]["economic_cost_cents"], 3400000)
        self.assertEqual(fin["totals"]["cash_flow_cents"], 3400000)
        self.assertAlmostEqual(fin["totals"]["economic_cost_cents"] / 100 / 60, 566.6666666666666, places=4)
        self.assertAlmostEqual(fin["totals"]["economic_cost_cents"] / 100 / 75000, 0.4533333333333333, places=6)

    def test_missing_net_price_rejected(self):
        # Variant with offer missing purchase_price_excl_vat_eur
        record = _variant_by_id("kia.ev3.standard-range-air")
        if record is None:
            self.skipTest("variant not available")
        # Create a shallow copy with offer missing net price
        import copy
        rec = copy.deepcopy(record)
        rec["variant_id"] = "kia.ev3.standard-range-air-no-net"
        rec["offers"] = [{"country": "AT", "market": "AT", "currency": "EUR", "list_price_minor": 3500000}]
        # Temporarily register
        from apps.api.engine_service import VARIANTS
        VARIANTS.append(rec)
        try:
            with self.assertRaises(ValueError):
                _finance({"type": "cash", "cash_price_cents": 3500000, "resale_cents": 2000000,
                          "horizon_months": 60, "operating_cents": 1306995, "country": "AT",
                          "variant_id": rec["variant_id"]})
        finally:
            VARIANTS.remove(rec)

    def test_zero_interest_loan(self):
        result = _finance({
            "type": "loan",
            "cash_price_cents": 4000000,
            "down_payment_cents": 1000000,
            "nominal_rate_bp": 0,
            "term_months": 60,
            "resale_cents": 1800000,
            "horizon_months": 60,
            "operating_cents": 1200000,
            "country": "AT",
        })
        fin = result["finance"]
        # Zero interest: no interest charges
        self.assertEqual(fin["components"].get("interest", 0), 0)
        self.assertGreater(fin["totals"]["economic_cost_cents"], 0)

    def test_finance_rejects_missing_operating(self):
        with self.assertRaises(ValueError):
            _finance({"type": "cash", "cash_price_cents": 4000000, "resale_cents": 1800000,
                      "horizon_months": 60, "country": "AT"})

    def test_scenario_missing_variant_fails_closed(self):
        with self.assertRaises(ValueError):
            _calculate_scenario({"annual_km": 15000, "years": 5, "country": "AT"})

    def test_concurrent_isolation(self):
        # Two threads calling _calculate_scenario should not contaminate each other
        import threading
        results = {}
        def worker(tag, km):
            try:
                r = _calculate_scenario({"variant_id": "kia.ev3.standard-range-air", "annual_km": km, "years": 5, "country": "AT"})
                results[tag] = r["tco"]["energy_5y_eur"]
            except Exception as e:
                results[tag] = str(e)
        t1 = threading.Thread(target=worker, args=("a", 10000))
        t2 = threading.Thread(target=worker, args=("b", 20000))
        t1.start(); t2.start(); t1.join(); t2.join()
        # Both should succeed and energy should differ
        self.assertNotEqual(results["a"], results["b"])
        self.assertIsInstance(results["a"], float)
        self.assertIsInstance(results["b"], float)


if __name__ == "__main__":
    unittest.main()
