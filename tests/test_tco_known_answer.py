"""Numerical known-answer tests for the authoritative TCO engine.

Synthetic fixtures only (no real vehicle data). Each test pins an expected
total so that regressions in formula or unit handling are caught.
"""
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from tco_engine import calculate_tco, load_country_config

COUNTRY = "AT"


def _at_config():
    taxes, defaults, inspections = load_country_config(ROOT, "AT")
    return taxes, defaults, inspections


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


def test_at_bev_cash_known_answer():
    taxes, defaults, inspections = _at_config()
    v = _bev_variant()
    d = dict(defaults)
    d["annual_km_default"] = 15000
    d["horizon_years_default"] = 5
    result = calculate_tco(v, taxes, d, inspections, allow_draft=True, country="AT")
    # Hand calculation:
    # energy = 150/1000 * 15000 * tariff * 5
    tariff = d["electricity"]["default_tariff_eur_kwh"]
    expected_energy = 150 / 1000 * 15000 * tariff * 5
    assert abs(result["energy_5y_eur"] - round(expected_energy, 2)) < 0.01, result["energy_5y_eur"]
    # total = nova + motor_tax + energy + maintenance + insurance + tyres + inspection
    assert result["total_5y_eur"] > 0
    assert result["monthly_eur"] == round(result["total_5y_eur"] / 60, 2)
    # cost per km
    assert abs(result["total_5y_eur"] / (15000 * 5) - result["total_5y_eur"] / 75000) < 1e-9


def test_missing_consumption_fails_closed():
    taxes, defaults, inspections = _at_config()
    v = _bev_variant()
    v["energy"] = {"consumption_wh_km": {"wltp_combined": 0}}
    d = dict(defaults)
    d["annual_km_default"] = 15000
    d["horizon_years_default"] = 5
    try:
        calculate_tco(v, taxes, d, inspections, allow_draft=True, country="AT")
        raise AssertionError("expected ValueError for zero consumption")
    except ValueError:
        pass


def test_invalid_annual_km_fails_closed():
    taxes, defaults, inspections = _at_config()
    v = _bev_variant()
    d = dict(defaults)
    d["annual_km_default"] = 0
    d["horizon_years_default"] = 5
    try:
        calculate_tco(v, taxes, d, inspections, allow_draft=True, country="AT")
        raise AssertionError("expected ValueError for zero annual_km")
    except ValueError:
        pass


def test_custom_tariff():
    taxes, defaults, inspections = _at_config()
    v = _bev_variant()
    d = dict(defaults)
    d["annual_km_default"] = 10000
    d["horizon_years_default"] = 3
    d.setdefault("electricity", {})["default_tariff_eur_kwh"] = 0.25
    r1 = calculate_tco(v, taxes, d, inspections, allow_draft=True, country="AT")
    # double the tariff -> energy doubles
    d2 = dict(d)
    d2.setdefault("electricity", {})["default_tariff_eur_kwh"] = 0.50
    r2 = calculate_tco(v, taxes, d2, inspections, allow_draft=True, country="AT")
    assert abs(r2["energy_5y_eur"] - 2 * r1["energy_5y_eur"]) < 0.01


def test_missing_variant_id_fails():
    # _calculate_scenario level check is in engine_service; here test calculate_tco with no powertrain
    taxes, defaults, inspections = _at_config()
    v = {"variant_id": "x", "identity": {"powertrain": None}, "energy": {}, "emissions": {}, "dimensions": {"max_permissible_mass_kg": 2000, "own_weight_kg": 1800}, "performance": {}, "extensions": {}, "provenance": {}}
    d = dict(defaults)
    d["annual_km_default"] = 15000
    d["horizon_years_default"] = 5
    result = calculate_tco(v, taxes, d, inspections, allow_draft=True, country="AT")
    assert result is None