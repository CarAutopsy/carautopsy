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


def _at_config():
    return load_country_config(ROOT, "AT")


def _bev_variant():
    return {
        "variant_id": "synthetic-bev-001",
        "identity": {"make": "Test", "model": "BEV", "variant_name": "Base", "powertrain": "bev", "vehicle_class": "M1"},
        "registration": {"first_registration_date": "2026-01-15"},
        "energy": {"consumption_wh_km": {"wltp_combined": 150.0}},
        "emissions": {"co2_wltp_gpkm": 0},
        "dimensions": {"max_permissible_mass_kg": 2000, "own_weight_kg": 1800},
        "performance": {"power_w": 100000, "electric_motor_continuous_power_w": 100000},
        "extensions": {},
        "provenance": {"confidence": "low"},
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
        self.assertAlmostEqual(result["total_5y_eur"] / (15000 * 5), result["total_5y_eur"] / 75000, places=6)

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
        v = {"variant_id": "x", "identity": {"powertrain": None, "vehicle_class": "M1"}, "energy": {}, "emissions": {}, "dimensions": {"max_permissible_mass_kg": 2000, "own_weight_kg": 1800}, "performance": {"power_w": 100000, "electric_motor_continuous_power_w": 100000}, "extensions": {}, "provenance": {}, "registration": {"first_registration_date": "2026-01-15"}}
        d = dict(defaults)
        d["annual_km_default"] = 15000
        d["horizon_years_default"] = 5
        result = calculate_tco(v, taxes, d, inspections, allow_draft=True, country="AT")
        self.assertIsNone(result)


if __name__ == "__main__":
    unittest.main()
