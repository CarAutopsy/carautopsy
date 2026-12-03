"""Offline tests for ADEME Car Labelling, UK VCA Fuel Data, and multi-source cross-check."""
from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

from jsonschema import Draft7Validator

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import ademe_car_labelling_adapter as ademe  # noqa: E402
import multi_source_crosscheck as xcheck  # noqa: E402
import vca_fuel_data_adapter as vca  # noqa: E402

FIXTURES = ROOT / "tests" / "fixtures" / "ademe_vca"
SCHEMA_PATH = ROOT / "schemas" / "vehicle-variant.schema.json"


class AdemeVcaCrosscheckTests(unittest.TestCase):
    def setUp(self) -> None:
        self.schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        self.validator = Draft7Validator(self.schema)

    def test_ademe_parses_french_decimals_and_preserves_statutory_nulls(self) -> None:
        res = ademe.parse_ademe_file(FIXTURES / "sample_ademe.csv", retrieval_date="2026-12-03")
        self.assertEqual(res["record_count"], 2)
        for rec in res["records"]:
            errors = list(self.validator.iter_errors(rec))
            self.assertEqual(errors, [], f"ADEME schema error: {errors}")
            self.assertIsNone(rec["dimensions"]["own_weight_kg"])
            self.assertIsNone(rec["dimensions"]["max_permissible_mass_kg"])
            self.assertIsNone(rec["performance"]["electric_motor_continuous_power_w"])

        by_id = {r["variant_id"]: r for r in res["records"]}
        golf = by_id["ademe-volkswagen-golf-m10vwggolf15"]
        self.assertEqual(golf["emissions"]["co2_wltp_gpkm"], 124.0)
        self.assertEqual(golf["energy"]["fuel_consumption_l_per_100km"], 5.4)
        self.assertEqual(golf["dimensions"]["mass_in_running_order_kg"], 1395.0)
        self.assertEqual(golf["dimensions"]["mass_in_running_order_max_kg"], 1440.0)

    def test_vca_marks_gb_isolation_and_miles_derived_flag(self) -> None:
        res = vca.parse_vca_file(FIXTURES / "sample_vca.csv", retrieval_date="2026-12-03")
        self.assertEqual(res["record_count"], 3)
        for rec in res["records"]:
            errors = list(self.validator.iter_errors(rec))
            self.assertEqual(errors, [], f"VCA schema error: {errors}")
            self.assertEqual(rec["market"], "GB")
            self.assertEqual(rec["price_tier_ceiling"], "gbp_non_at_de_cross_check_only")
            self.assertFalse(rec["at_de_price_eligible"])

        by_id = {r["variant_id"]: r for r in res["records"]}
        modely = by_id["vca-tesla-model-y-2"]
        self.assertTrue(modely["energy"]["wltp_electric_range_derived_from_miles"])
        self.assertEqual(modely["energy"]["wltp_electric_range_km"], round(283 * 1.60934, 1))

    def test_crosscheck_agreement_conflicts_and_missing_corroboration(self) -> None:
        ademe_recs = ademe.parse_ademe_file(FIXTURES / "sample_ademe.csv")["records"]
        vca_recs = vca.parse_vca_file(FIXTURES / "sample_vca.csv")["records"]

        report = xcheck.reconcile_multi_source_candidates([ademe_recs, vca_recs])
        by_group = {row["group_key"]: row for row in report["comparisons"]}

        # Golf 110 kW petrol & Model Y 220 kW BEV agree across ADEME + VCA within tolerance
        self.assertEqual(by_group["volkswagen|golf|ice_petrol|110kw"]["verdict"], "AGREED")
        self.assertEqual(by_group["tesla|model y|bev|220kw"]["verdict"], "AGREED")
        # Octavia only in VCA -> MISSING_CORROBORATION
        self.assertEqual(by_group["skoda|octavia|ice_diesel|110kw"]["verdict"], "MISSING_CORROBORATION")

        # Synthetic conflict check: CO2 spread > tolerance and mass spread > tolerance
        synthetic_bad = [
            {
                "identity": {"make": "Volkswagen", "model": "Golf", "powertrain": "ice_petrol"},
                "performance": {"power_w": 110000},
                "emissions": {"co2_wltp_gpkm": 165.0},
                "dimensions": {"mass_in_running_order_kg": 1520.0},
                "provenance": {"sources": [{"source_id": "synthetic-test"}]},
            }
        ]
        conflict_report = xcheck.reconcile_multi_source_candidates([ademe_recs, synthetic_bad])
        conflict_row = [r for r in conflict_report["comparisons"] if r["group_key"] == "volkswagen|golf|ice_petrol|110kw"][0]
        self.assertEqual(conflict_row["verdict"], "CO2_DELTA_EXCEEDS_TOLERANCE")
        self.assertGreaterEqual(len(conflict_row["findings"]), 2)

        # Deterministic report hash across identical invocations
        report2 = xcheck.reconcile_multi_source_candidates([ademe_recs, vca_recs])
        self.assertEqual(report["report_sha256"], report2["report_sha256"])

    def test_guards_reject_protected_paths_and_non_finite(self) -> None:
        with self.assertRaises(xcheck.OfflineAdapterError):
            xcheck.guard_safe_path(ROOT / "catalog" / "variants" / "x.json", is_output=True)
        with self.assertRaises(xcheck.OfflineAdapterError):
            xcheck.parse_optional_float("NaN", "co2_wltp_gpkm")
        with self.assertRaises(xcheck.OfflineAdapterError):
            xcheck.parse_optional_float("-5", "mass_in_running_order_kg")

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            a_out = tmp / "ademe.json"
            v_out = tmp / "vca.json"
            c_out = tmp / "xcheck.json"
            ademe.main(["--input", str(FIXTURES / "sample_ademe.csv"), "--out", str(a_out)])
            vca.main(["--input", str(FIXTURES / "sample_vca.csv"), "--out", str(v_out)])
            xcheck.main(["--inputs", str(a_out), str(v_out), "--out", str(c_out)])
            self.assertTrue(c_out.is_file())


if __name__ == "__main__":
    unittest.main()
