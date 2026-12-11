"""Boundary and independent-reference checks for TCO calculation accuracy."""

from __future__ import annotations

import copy
import math
import unittest
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

from catalog_completeness import CompletenessError, score_catalog, score_record
from tco_engine import calculate_tco, load_country_config

ROOT = Path(__file__).resolve().parents[1]
T, D, I = load_country_config(ROOT)
NOW = datetime(2026, 11, 29, tzinfo=UTC)


def vehicle(powertrain: str = "bev") -> dict:
    base = {
        "variant_id": "precision-test", "schema_version": "1.0.0", "status": "verified",
        "provenance": {"confidence": "high", "evidence_date": "2026-11-20", "sources": []},
        "identity": {"make": "Test", "model": "Precision", "powertrain": powertrain, "vehicle_class": "M1"},
        "registration": {"record_level": "instance", "first_registration_date": "2026-01-15"},
        "performance": {"power_w": 100000, "combustion_engine_power_w": 140000,
                        "electric_motor_continuous_power_w": 60000},
        "dimensions": {"own_weight_kg": 1450, "max_permissible_mass_kg": 2000},
        "emissions": {"co2_wltp_gpkm": 180, "co2_wltp_weighted_combined_gpkm": 30},
        "offers": [{"country": "AT", "currency": "EUR", "purchase_price_excl_vat_eur": 20000,
                    "list_price_minor": 2400000}],
    }
    if powertrain == "bev":
        base["energy"] = {"consumption_wh_km": {"real_world": 180}}
    else:
        base["extensions"] = {"fuel_consumption_l_100km": {"real_world": 6}}
    return base


class TcoPrecisionTests(unittest.TestCase):
    def test_component_sum_matches_total_within_rounding(self) -> None:
        for powertrain in ("bev", "ice_petrol", "ice_diesel"):
            with self.subTest(powertrain=powertrain):
                result = calculate_tco(vehicle(powertrain), T, D, I, allow_draft=True)
                components = sum(
                    result[key] for key in (
                        "nova_eur", "maintenance_5y_eur", "insurance_5y_eur",
                        "energy_5y_eur", "tyres_5y_eur", "inspection_5y_eur",
                    )
                ) + result["motor_tax_monthly_eur"] * 12 * D["horizon_years_default"]
                self.assertLessEqual(abs(result["total_5y_eur"] - components), 0.05)
                self.assertEqual(
                    result["monthly_eur"],
                    round(result["total_5y_eur"] / (D["horizon_years_default"] * 12), 2),
                )

    def test_independent_decimal_reference_for_bev_energy(self) -> None:
        result = calculate_tco(vehicle("bev"), T, D, I, allow_draft=True)
        expected = (
            Decimal("180") / Decimal(1000)
            * Decimal(D["annual_km_default"])
            * Decimal(str(D["electricity"]["default_tariff_eur_kwh"]))
            * Decimal(D["horizon_years_default"])
        )
        self.assertLessEqual(abs(Decimal(str(result["energy_5y_eur"])) - expected), Decimal("0.01"))

    def test_invalid_consumption_is_refused(self) -> None:
        for bad in (0, -1, True, float("nan"), None, "180"):
            with self.subTest(bad=bad):
                broken = vehicle("bev")
                broken["energy"]["consumption_wh_km"]["real_world"] = bad
                with self.assertRaises(ValueError):
                    calculate_tco(broken, T, D, I, allow_draft=True)

    def test_calculation_is_deterministic_and_does_not_mutate_input(self) -> None:
        original = vehicle("ice_petrol")
        before = copy.deepcopy(original)
        first = calculate_tco(original, T, D, I, allow_draft=True)
        second = calculate_tco(original, T, D, I, allow_draft=True)
        self.assertEqual(first, second)
        self.assertEqual(original, before)
        for value in first.values():
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                self.assertTrue(math.isfinite(value))

    def test_completeness_scoring_is_bounded_and_freshness_aware(self) -> None:
        record = vehicle("bev")
        scored = score_record(record, now=NOW)
        self.assertTrue(scored["complete"])
        self.assertEqual(scored["freshness"], "CURRENT")
        old = copy.deepcopy(record)
        old["provenance"]["evidence_date"] = "2024-01-01"
        self.assertEqual(score_record(old, now=NOW)["freshness"], "STALE")
        missing = copy.deepcopy(record)
        del missing["offers"]
        self.assertEqual(score_record(missing, now=NOW)["missing_fields"], ["offers"])
        report = score_catalog([record, old], now=NOW)
        self.assertEqual(report["record_count"], 2)
        self.assertEqual(report["freshness_counts"], {"CURRENT": 1, "STALE": 1})
        self.assertEqual(report["activation"], "FORBIDDEN")
        with self.assertRaises(CompletenessError):
            score_catalog({"not": "a list"}, now=NOW)


if __name__ == "__main__":
    unittest.main()
