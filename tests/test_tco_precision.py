"""Boundary and independent-reference checks for TCO calculation accuracy."""

from __future__ import annotations

import copy
import math
from datetime import UTC, datetime
from decimal import Decimal

import pytest

from catalog_completeness import CompletenessError, score_catalog, score_record
from tco_engine import calculate_tco, load_country_config

ROOT = __import__("pathlib").Path(__file__).resolve().parents[1]
T, D, I = load_country_config(ROOT)
NOW = datetime(2026, 11, 29, tzinfo=UTC)


def vehicle(powertrain: str = "bev") -> dict:
    base = {
        "variant_id": "precision-test", "schema_version": "1.0.0", "status": "verified",
        "provenance": {"confidence": "high", "evidence_date": "2026-11-20", "sources": []},
        "identity": {"make": "Test", "model": "Precision", "powertrain": powertrain, "vehicle_class": "M1"},
        "registration": {"first_registration_date": "2026-01-15"},
        "performance": {"power_w": 100000, "combustion_engine_power_w": 140000,
                        "electric_motor_continuous_power_w": 60000},
        "dimensions": {"own_weight_kg": 1450, "max_permissible_mass_kg": 2000},
        "emissions": {"co2_wltp_gpkm": 180, "co2_wltp_weighted_combined_gpkm": 30},
        "offers": [{"purchase_price_excl_vat_eur": 20000, "list_price_minor": 2400000}],
    }
    if powertrain == "bev":
        base["energy"] = {"consumption_wh_km": {"real_world": 180}}
    else:
        base["extensions"] = {"fuel_consumption_l_100km": {"real_world": 6}}
    return base


def test_component_sum_matches_total_within_rounding():
    for powertrain in ("bev", "ice_petrol", "ice_diesel"):
        result = calculate_tco(vehicle(powertrain), T, D, I, allow_draft=True)
        components = sum(
            result[key] for key in (
                "nova_eur", "maintenance_5y_eur", "insurance_5y_eur",
                "energy_5y_eur", "tyres_5y_eur", "inspection_5y_eur",
            )
        ) + result["motor_tax_monthly_eur"] * 12 * D["horizon_years_default"]
        assert abs(result["total_5y_eur"] - components) <= 0.05
        assert result["monthly_eur"] == round(
            result["total_5y_eur"] / (D["horizon_years_default"] * 12), 2
        )


def test_independent_decimal_reference_for_bev_energy():
    result = calculate_tco(vehicle("bev"), T, D, I, allow_draft=True)
    expected = (
        Decimal("180") / Decimal(1000)
        * Decimal(D["annual_km_default"])
        * Decimal(str(D["electricity"]["default_tariff_eur_kwh"]))
        * Decimal(D["horizon_years_default"])
    )
    assert abs(Decimal(str(result["energy_5y_eur"])) - expected) <= Decimal("0.01")


@pytest.mark.parametrize("bad", [0, -1, True, float("nan"), None, "180"])
def test_invalid_consumption_is_refused(bad):
    broken = vehicle("bev")
    broken["energy"]["consumption_wh_km"]["real_world"] = bad
    with pytest.raises(ValueError):
        calculate_tco(broken, T, D, I, allow_draft=True)


def test_calculation_is_deterministic_and_does_not_mutate_input():
    original = vehicle("ice_petrol")
    before = copy.deepcopy(original)
    first = calculate_tco(original, T, D, I, allow_draft=True)
    second = calculate_tco(original, T, D, I, allow_draft=True)
    assert first == second
    assert original == before
    assert all(math.isfinite(value) for value in first.values() if isinstance(value, (int, float)))


def test_completeness_scoring_is_bounded_and_freshness_aware():
    record = vehicle("bev")
    record["provenance"]["evidence_date"] = "2026-11-20"
    scored = score_record(record, now=NOW)
    assert scored["complete"] is True
    assert scored["freshness"] == "CURRENT"
    old = copy.deepcopy(record)
    old["provenance"]["evidence_date"] = "2024-01-01"
    assert score_record(old, now=NOW)["freshness"] == "STALE"
    missing = copy.deepcopy(record)
    del missing["offers"]
    assert score_record(missing, now=NOW)["missing_fields"] == ["offers"]
    report = score_catalog([record, old], now=NOW)
    assert report["record_count"] == 2
    assert report["freshness_counts"] == {"CURRENT": 1, "STALE": 1}
    assert report["activation"] == "FORBIDDEN"
    with pytest.raises(CompletenessError):
        score_catalog({"not": "a list"}, now=NOW)
