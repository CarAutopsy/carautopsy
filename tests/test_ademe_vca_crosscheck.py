"""Offline unit and adversarial tests for ADEME, UK VCA, and Multi-Source Cross-Check Engine."""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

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
FAKE_SHA = "a" * 64


def _mark_verified_for_unit_test(
    rec: dict,
    *,
    source_id: str,
    reviewer: str = "owner-test-harness",
    payload_sha: str | None = None,
) -> dict:
    """Explicit test-harness helper representing verified, owner-reviewed records."""
    out = copy.deepcopy(rec)
    sha = payload_sha or hashlib.sha256(source_id.encode("utf-8")).hexdigest()
    out["provenance"] = {
        "confidence": "official",
        "evidence_class": "VERIFIED_OFFICIAL_SOURCE",
        "reviewed_by": reviewer,
        "sources": [
            {
                "source_id": source_id,
                "url": f"https://example.org/{source_id}",
                "license": "Verified Open License",
                "license_verified": True,
                "evidence_class": "VERIFIED_OFFICIAL_SOURCE",
                "payload_sha256": sha,
            }
        ],
    }
    return out


class AdemeVcaCrosscheckTests(unittest.TestCase):
    def setUp(self) -> None:
        self.schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        self.validator = Draft7Validator(self.schema)

    def test_adapters_reject_out_of_range_model_year(self) -> None:
        cases = (
            (ademe.normalize_ademe_row, {"marque": "Peugeot", "modele": "3008", "model_year": "-2025"}),
            (vca.normalize_vca_row, {"Manufacturer": "Peugeot", "Model": "3008", "Model Year": "-2025"}),
        )
        for normalize_row, row in cases:
            with self.subTest(adapter=normalize_row.__name__), self.assertRaisesRegex(
                xcheck.OfflineAdapterError, "between 1900 and 2100"
            ):
                normalize_row(row, row_index=1, payload_sha256=FAKE_SHA)

    def test_ademe_rejects_reversed_running_order_mass_range(self) -> None:
        with self.assertRaisesRegex(xcheck.OfflineAdapterError, "minimum running-order mass exceeds maximum"):
            ademe.normalize_ademe_row(
                {
                    "marque": "Peugeot",
                    "modele": "3008",
                    "energie": "ES",
                    "masse_ordma_min": "2000",
                    "masse_ordma_max": "1500",
                },
                row_index=1,
                payload_sha256=FAKE_SHA,
            )

    def test_ademe_and_vca_stay_unverified_and_reject_caller_binding_promotion(self) -> None:
        ademe_res = ademe.parse_ademe_file(FIXTURES / "sample_ademe.csv", retrieval_date="2026-12-03")
        vca_res = vca.parse_vca_file(FIXTURES / "sample_vca.csv", retrieval_date="2026-12-03")

        self.assertEqual(ademe_res["evidence_class"], "SYNTHETIC_FIXTURE_UNVERIFIED")
        self.assertFalse(ademe_res["license_verified"])
        for rec in ademe_res["records"] + vca_res["records"]:
            errors = list(self.validator.iter_errors(rec))
            self.assertEqual(errors, [], f"Schema errors: {errors}")
            self.assertEqual(rec["provenance"]["confidence"], "low")
            self.assertIsNone(rec["provenance"]["reviewed_by"])
            self.assertFalse(rec["gate"]["passed"])
            self.assertFalse(rec["tco_ready"])
            self.assertIsNone(rec["dimensions"]["own_weight_kg"])
            self.assertIsNone(rec["dimensions"]["max_permissible_mass_kg"])

        for rec in vca_res["records"]:
            self.assertEqual(rec["market"], "GB")
            self.assertEqual(rec["price_tier_ceiling"], "gbp_non_at_de_cross_check_only")
            self.assertFalse(rec["at_de_price_eligible"])

        # Synthetic local fixtures NEVER produce verified corroboration, even with valid URL+SHA syntax
        synth_report = xcheck.reconcile_multi_source_candidates([ademe_res["records"], vca_res["records"]])
        for row in synth_report["comparisons"]:
            self.assertEqual(row["verdict"], "UNVERIFIED_SOURCE_PROVENANCE")

        # Direct self-attested JSON (official, reviewed_by, license_verified=True, 64-hex SHA) MUST also reject
        # at the reconciliation boundary while VERIFIED_RETRIEVAL_AVAILABLE is False
        self_attested_a = _mark_verified_for_unit_test(ademe_res["records"][0], source_id="self-attested-a")
        self_attested_b = _mark_verified_for_unit_test(ademe_res["records"][0], source_id="self-attested-b")
        self_attested_a["market"] = "FR"
        self_attested_b["market"] = "FR"
        self.assertFalse(xcheck.catalog_quality.GATES["VERIFIED_RETRIEVAL_AVAILABLE"])
        blocked_direct = xcheck.reconcile_multi_source_candidates([[self_attested_a], [self_attested_b]])
        self.assertEqual(blocked_direct["comparisons"][0]["verdict"], "UNVERIFIED_SOURCE_PROVENANCE")
        self.assertEqual(blocked_direct["comparisons"][0]["evidenced_sources"], [])

        # Caller-supplied verified_binding cannot elevate unverified local files
        with self.assertRaises(xcheck.OfflineAdapterError):
            ademe.parse_ademe_file(
                FIXTURES / "sample_ademe.csv",
                verified_binding={"payload_sha256": FAKE_SHA, "license_verified": True},
            )
        with self.assertRaises(xcheck.OfflineAdapterError):
            vca.parse_vca_file(
                FIXTURES / "sample_vca.csv",
                verified_binding={"payload_sha256": FAKE_SHA, "license_verified": True},
            )

    def test_partial_vs_full_corroboration_market_isolation_and_conflicts(self) -> None:
        ademe_raw = ademe.parse_ademe_file(FIXTURES / "sample_ademe.csv")["records"]
        vca_raw = vca.parse_vca_file(FIXTURES / "sample_vca.csv")["records"]

        # Distinct markets (FR vs GB) MUST remain isolated even under VERIFIED_RETRIEVAL_AVAILABLE=True
        with patch.dict(xcheck.catalog_quality.GATES, {"VERIFIED_RETRIEVAL_AVAILABLE": True}):
            ademe_ver = [_mark_verified_for_unit_test(r, source_id="ademe-official") for r in ademe_raw]
            vca_ver = [_mark_verified_for_unit_test(r, source_id="vca-official") for r in vca_raw]

            iso_rep = xcheck.reconcile_multi_source_candidates([ademe_ver, vca_ver])
            iso_by_key = {row["group_key"]: row for row in iso_rep["comparisons"]}
            self.assertEqual(
                iso_by_key["volkswagen|golf|viii|1-5-etsi-150-dsg7|2025|ice_petrol|WLTP|FR"]["verdict"],
                "MISSING_CORROBORATION",
            )
            self.assertEqual(
                iso_by_key["volkswagen|golf|viii|1-5-etsi-150-dsg7|2025|ice_petrol|WLTP|GB"]["verdict"],
                "MISSING_CORROBORATION",
            )

            # Same-market corroboration: 2/3 fields -> PARTIALLY_CORROBORATED; 3/3 -> AGREED
            vca_same_market = copy.deepcopy(vca_ver)
            for rec in vca_same_market:
                rec["market"] = "FR"

            partial_rep = xcheck.reconcile_multi_source_candidates([ademe_ver, vca_same_market])
            by_key = {row["group_key"]: row for row in partial_rep["comparisons"]}
            golf = by_key["volkswagen|golf|viii|1-5-etsi-150-dsg7|2025|ice_petrol|WLTP|FR"]
            self.assertEqual(golf["verdict"], "PARTIALLY_CORROBORATED")
            self.assertEqual(golf["corroborated_fields"], 2)
            self.assertEqual(golf["field_results"]["mass_in_running_order_kg"]["status"], "MISSING_CORROBORATION")

            vca_with_mass = copy.deepcopy(vca_same_market)
            for rec in vca_with_mass:
                if rec["identity"]["model"] == "Golf":
                    rec["dimensions"]["mass_in_running_order_kg"] = 1400.0
            full_rep = xcheck.reconcile_multi_source_candidates([ademe_ver, vca_with_mass])
            golf_full = {r["group_key"]: r for r in full_rep["comparisons"]}[
                "volkswagen|golf|viii|1-5-etsi-150-dsg7|2025|ice_petrol|WLTP|FR"
            ]
            self.assertEqual(golf_full["verdict"], "AGREED")
            self.assertEqual(golf_full["corroborated_fields"], 3)

            # Missing measurement_cycle or missing market MUST fail with INCOMPATIBLE_CYCLE_OR_MARKET
            no_cycle = copy.deepcopy(vca_same_market[0])
            no_cycle["measurement_cycle"] = None
            no_market = copy.deepcopy(vca_same_market[0])
            no_market["market"] = None
            missing_meta = xcheck.reconcile_multi_source_candidates([[no_cycle], [no_market]])
            for row in missing_meta["comparisons"]:
                self.assertEqual(row["verdict"], "INCOMPATIBLE_CYCLE_OR_MARKET")

            octavia = by_key["skoda|octavia|iv|2-0-tdi-150-ps|2025|ice_diesel|WLTP|FR"]
            self.assertEqual(octavia["verdict"], "MISSING_CORROBORATION")

            # Two verified sources with zero overlapping comparable fields -> UNRESOLVED_NO_CORROBORATED_FIELDS
            s1 = copy.deepcopy(ademe_ver[0])
            s2 = copy.deepcopy(vca_same_market[2])
            s2["identity"] = copy.deepcopy(s1["identity"])
            s1["emissions"] = {}
            s1["performance"] = {}
            s1["dimensions"] = {}
            s2["emissions"] = {"co2_wltp_gpkm": 124.0}
            s2["performance"] = {"power_w": 110000}
            s2["dimensions"] = {}
            no_field = xcheck.reconcile_multi_source_candidates([[s1], [s2]])
            self.assertEqual(no_field["comparisons"][0]["verdict"], "UNRESOLVED_NO_CORROBORATED_FIELDS")

            # Intra-source conflict detected cleanly
            dup_a = copy.deepcopy(vca_same_market[0])
            dup_b = copy.deepcopy(vca_same_market[0])
            dup_b["emissions"]["co2_wltp_gpkm"] = 140.0
            intra = xcheck.reconcile_multi_source_candidates([[dup_a, dup_b]])
            self.assertEqual(intra["comparisons"][0]["verdict"], "INTRA_SOURCE_CONFLICT")

    def test_adversarial_no_wltp_column_tolerances_headers_size_and_overwrite(self) -> None:
        with self.assertRaises(xcheck.OfflineAdapterError):
            xcheck.reconcile_multi_source_candidates([], co2_tolerance_gkm=-1.0)
        with self.assertRaises(xcheck.OfflineAdapterError):
            xcheck.reconcile_multi_source_candidates([], power_tolerance_kw=float("nan"))

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            # CSV without explicit WLTP columns must emit measurement_cycle=None
            generic_co2 = tmp / "generic_ademe.csv"
            generic_co2.write_text(
                "marque;modele;generation;designation_commerciale;model_year;energie;puissance_maximale_kw;co2_g_km\n"
                "VOLKSWAGEN;Golf;VIII;1.5 eTSI;2025;ES;110;120\n",
                encoding="utf-8",
            )
            gen_res = ademe.parse_ademe_file(generic_co2)
            self.assertIsNone(gen_res["records"][0]["measurement_cycle"])

            dup_hdr = tmp / "dup_hdr.csv"
            dup_hdr.write_text("marque;Marque;modele;energie\nVW;VW;Golf;ES\n", encoding="utf-8")
            with self.assertRaises(xcheck.OfflineAdapterError):
                ademe.parse_ademe_file(dup_hdr)

            alias_conflict = tmp / "alias.json"
            alias_conflict.write_text('[{"marque":"VW","brand":"VW","modele":"Golf","energie":"ES"}]', encoding="utf-8")
            with self.assertRaises(xcheck.OfflineAdapterError):
                ademe.parse_ademe_file(alias_conflict)

            dup_json = tmp / "dup_key.json"
            dup_json.write_text('[{"marque":"VW","marque":"VW","modele":"Golf","energie":"ES"}]', encoding="utf-8")
            with self.assertRaises(xcheck.OfflineAdapterError):
                ademe.parse_ademe_file(dup_json)

            orig_max = xcheck.MAX_FILE_BYTES
            try:
                xcheck.MAX_FILE_BYTES = 16
                with self.assertRaises(xcheck.OfflineAdapterError):
                    ademe.parse_ademe_file(FIXTURES / "sample_ademe.csv")
            finally:
                xcheck.MAX_FILE_BYTES = orig_max

            existing = tmp / "existing.json"
            existing.write_text("{}", encoding="utf-8")
            with self.assertRaises(xcheck.OfflineAdapterError):
                ademe.main(["--input", str(FIXTURES / "sample_ademe.csv"), "--out", str(existing)])
            with self.assertRaises(xcheck.OfflineAdapterError):
                xcheck.guard_safe_path(ROOT / "catalog" / "variants" / "x.json", is_output=True)

            a_out = tmp / "ademe.json"
            v_out = tmp / "vca.json"
            self_att_json = tmp / "self_attested.json"
            c_out = tmp / "xcheck.json"
            c_cli_blocked = tmp / "xcheck_blocked.json"
            ademe.main(["--input", str(FIXTURES / "sample_ademe.csv"), "--out", str(a_out)])
            vca.main(["--input", str(FIXTURES / "sample_vca.csv"), "--out", str(v_out)])
            xcheck.main(["--inputs", str(a_out), str(v_out), "--out", str(c_out)])
            rep = json.loads(c_out.read_text(encoding="utf-8"))
            self.assertEqual(rep["identity_contract"], "catalog_quality.normalize_identity+powertrain+cycle+market")

            # Direct CLI JSON adversarial regression: self-attested JSON input cannot pass VERIFIED_RETRIEVAL_AVAILABLE=False
            raw_a = json.loads(a_out.read_text(encoding="utf-8"))["records"][0]
            self_a = _mark_verified_for_unit_test(raw_a, source_id="forged-a")
            self_b = _mark_verified_for_unit_test(raw_a, source_id="forged-b")
            self_att_json.write_text(json.dumps([self_a, self_b]), encoding="utf-8")
            xcheck.main(["--inputs", str(self_att_json), "--out", str(c_cli_blocked)])
            blocked_cli_rep = json.loads(c_cli_blocked.read_text(encoding="utf-8"))
            self.assertEqual(blocked_cli_rep["comparisons"][0]["verdict"], "UNVERIFIED_SOURCE_PROVENANCE")

    def test_grouped_thousands(self) -> None:
        self.assertEqual(
            xcheck.parse_optional_float("1,650", "mass_in_running_order_kg", allow_zero=False),
            1650.0,
        )
        self.assertEqual(
            xcheck.parse_optional_float("1.650", "mass_in_running_order_kg", allow_zero=False),
            1650.0,
        )
        self.assertEqual(
            xcheck.parse_optional_float("1 650", "mass_in_running_order_kg", allow_zero=False),
            1650.0,
        )
        self.assertEqual(
            xcheck.parse_optional_float("1,650.125", "mass_in_running_order_kg", allow_zero=False),
            1650.125,
        )
        self.assertEqual(
            xcheck.parse_optional_float("1.650,125", "mass_in_running_order_kg", allow_zero=False),
            1650.125,
        )
        # A decimal comma leaving a 1.65 kg mass is implausible for an M1 vehicle.
        with self.assertRaises(xcheck.OfflineAdapterError):
            xcheck.parse_optional_float("1,65", "mass_in_running_order_kg", allow_zero=False)
        self.assertEqual(
            xcheck.parse_optional_float("2.100", "mass_in_running_order_max_kg", allow_zero=False),
            2100.0,
        )

        ademe_rec = ademe.normalize_ademe_row(
            {
                "marque": "Peugeot",
                "modele": "3008",
                "energie": "Gazole",
                "masse_ordma_min": "1,650",
                "masse_ordma_max": "2.100",
            },
            row_index=1,
            payload_sha256="a" * 64,
        )
        self.assertEqual(ademe_rec["dimensions"]["mass_in_running_order_kg"], 1650.0)
        self.assertEqual(ademe_rec["dimensions"]["mass_in_running_order_max_kg"], 2100.0)

    def test_ademe_hybrid_fuels_keep_power_at_vehicle_level(self) -> None:
        for fuel, expected in (
            ("Gazole/Electrique", "hev"),
            ("Essence/Electrique", "hev"),
            ("Electrique/Essence", "hev"),
            ("Hybride rechargeable", "phev"),
            ("Electrique", "bev"),
        ):
            with self.subTest(fuel=fuel):
                record = ademe.normalize_ademe_row(
                    {
                        "marque": "Peugeot",
                        "modele": "3008",
                        "energie": fuel,
                        "puissance_maximale_kw": "110",
                    },
                    row_index=1,
                    payload_sha256=FAKE_SHA,
                )
                self.assertEqual(record["identity"]["powertrain"], expected)
                self.assertEqual(record["performance"]["power_w"], 110000)
                self.assertIsNone(record["performance"]["combustion_engine_power_w"])

    def test_vca_hybrid_fuels_keep_power_at_vehicle_level(self) -> None:
        for fuel, expected in (
            ("Petrol Hybrid", "hev"),
            ("Petrol Electric", "hev"),
            ("Diesel Electric", "hev"),
            ("Electricity/Petrol", "phev"),
            ("Electricity / Petrol", "phev"),
            ("Electricity/ Diesel", "phev"),
            ("Electricity / Diesel", "phev"),
            ("Electricity", "bev"),
        ):
            with self.subTest(fuel=fuel):
                record = vca.normalize_vca_row(
                    {
                        "Manufacturer": "Toyota",
                        "Model": "Corolla",
                        "Fuel Type": fuel,
                        "Power (kW)": "103",
                    },
                    row_index=1,
                    payload_sha256=FAKE_SHA,
                )
                self.assertEqual(record["identity"]["powertrain"], expected)
                self.assertEqual(record["performance"]["power_w"], 103000)
                self.assertIsNone(record["performance"]["combustion_engine_power_w"])

    def test_unparseable_power_is_ignored_instead_of_raising(self) -> None:
        self.assertIsNone(xcheck._power_kw({"performance": {"power_w": "abc"}}))

    def test_native_json_numbers_and_zero_are_not_mangled(self) -> None:
        self.assertEqual(xcheck.parse_optional_float(5.125, "fuel_l_100km"), 5.125)
        self.assertEqual(xcheck.parse_optional_float("5,125", "fuel_l_100km"), 5.125)
        self.assertEqual(xcheck.parse_optional_float(0, "co2_wltp_gpkm"), 0.0)
        ademe_rec = ademe.normalize_ademe_row(
            {
                "marque": "VW",
                "modele": "Golf",
                "energie": "ES",
                "puissance_maximale_kw": 110.125,
                "co2_wltp_g_km": 0,
                "masse_ordma_min": 1650,
            },
            row_index=1,
            payload_sha256="a" * 64,
        )
        self.assertEqual(ademe_rec["performance"]["power_w"], 110125)
        self.assertEqual(ademe_rec["emissions"]["co2_wltp_gpkm"], 0.0)
        self.assertEqual(ademe_rec["dimensions"]["mass_in_running_order_kg"], 1650.0)

    def test_hybrid_markers_in_separate_columns_win_over_pure_fuel(self) -> None:
        self.assertEqual(ademe._map_ademe_powertrain("Essence hybride"), "hev")
        self.assertEqual(ademe._map_ademe_powertrain("Hybride Electrique"), "hev")
        self.assertEqual(ademe._map_ademe_powertrain("Hybride non rechargeable"), "hev")
        self.assertEqual(vca._map_vca_powertrain("Petrol", "Plug-in Hybrid"), "phev")
        self.assertEqual(vca._map_vca_powertrain("Diesel", "Hybrid"), "hev")

        vca_separate = vca.normalize_vca_row(
            {
                "Manufacturer": "Volvo",
                "Model": "XC60",
                "Fuel Type": "Petrol",
                "Powertrain": "Plug-in Hybrid",
                "Transmission": "Automatic",
                "Power (kW)": "335",
            },
            row_index=2,
            payload_sha256="c" * 64,
        )
        self.assertEqual(vca_separate["identity"]["powertrain"], "phev")
        self.assertIsNone(vca_separate["performance"]["combustion_engine_power_w"])

    def test_case_variant_json_keys_are_refused(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "case_alias.json"
            path.write_text(
                '[{"marque":"VW","MARQUE":"BMW","modele":"Golf","energie":"ES"}]',
                encoding="utf-8",
            )
            with self.assertRaises(xcheck.OfflineAdapterError):
                ademe.parse_ademe_file(path)

    def test_generic_co2_is_not_relabelled_wltp_by_an_unrelated_wltp_column(self) -> None:
        rec = ademe.normalize_ademe_row(
            {
                "marque": "VW",
                "modele": "Golf",
                "energie": "ES",
                "co2_g_km": 120,
                "conso_wltp_l_100km": "",
            },
            row_index=1,
            payload_sha256="a" * 64,
        )
        self.assertIsNone(rec["emissions"]["co2_wltp_gpkm"])
        self.assertEqual(rec["emissions"]["co2_gpkm"], 120.0)
        self.assertIsNone(rec["measurement_cycle"])

        vca_rec = vca.normalize_vca_row(
            {
                "Manufacturer": "VW",
                "Model": "Golf",
                "Fuel Type": "Petrol",
                "CO2": 120,
                "WLTP Metric Combined": "5.4",
            },
            row_index=1,
            payload_sha256="a" * 64,
        )
        self.assertIsNone(vca_rec["emissions"]["co2_wltp_gpkm"])
        self.assertEqual(vca_rec["emissions"]["co2_gpkm"], 120.0)
        self.assertIsNone(vca_rec["measurement_cycle"])

    def test_same_payload_under_two_source_ids_is_not_independent(self) -> None:
        raw = ademe.parse_ademe_file(FIXTURES / "sample_ademe.csv")["records"][0]
        first = _mark_verified_for_unit_test(raw, source_id="same-payload-a", payload_sha="c" * 64)
        second = _mark_verified_for_unit_test(raw, source_id="same-payload-b", payload_sha="c" * 64)
        second["provenance"]["sources"][0]["url"] = first["provenance"]["sources"][0]["url"]
        with patch.dict(xcheck.catalog_quality.GATES, {"VERIFIED_RETRIEVAL_AVAILABLE": True}):
            report = xcheck.reconcile_multi_source_candidates([[first, second]])
        self.assertEqual(report["comparisons"][0]["verdict"], "MISSING_CORROBORATION")

    def test_same_payload_at_different_urls_is_not_independent(self) -> None:
        raw = ademe.parse_ademe_file(FIXTURES / "sample_ademe.csv")["records"][0]
        first = _mark_verified_for_unit_test(raw, source_id="same-payload-a", payload_sha="c" * 64)
        second = _mark_verified_for_unit_test(raw, source_id="same-payload-b", payload_sha="C" * 64)
        with patch.dict(xcheck.catalog_quality.GATES, {"VERIFIED_RETRIEVAL_AVAILABLE": True}):
            report = xcheck.reconcile_multi_source_candidates([[first, second]])
        comparison = report["comparisons"][0]
        self.assertEqual(comparison["verdict"], "MISSING_CORROBORATION")
        self.assertEqual(len(comparison["evidenced_sources"]), 1)
        for detail in comparison["field_results"].values():
            self.assertEqual(detail["status"], "MISSING_CORROBORATION")

    def test_invalid_sources_values_and_power_precision_are_not_corroborated(self) -> None:
        raw = ademe.parse_ademe_file(FIXTURES / "sample_ademe.csv")["records"][0]
        with patch.dict(xcheck.catalog_quality.GATES, {"VERIFIED_RETRIEVAL_AVAILABLE": True}):
            first = _mark_verified_for_unit_test(raw, source_id="invalid-a")
            second = _mark_verified_for_unit_test(raw, source_id="invalid-b")
            first["provenance"]["sources"][0]["url"] = "https://"
            self.assertEqual(
                xcheck.reconcile_multi_source_candidates([[first], [second]])["comparisons"][0]["verdict"],
                "UNVERIFIED_SOURCE_PROVENANCE",
            )

            fragment_a = _mark_verified_for_unit_test(raw, source_id="fragment-a")
            fragment_b = _mark_verified_for_unit_test(raw, source_id="fragment-b")
            fragment_b["provenance"]["sources"][0]["url"] = (
                fragment_a["provenance"]["sources"][0]["url"] + "#section"
            )
            self.assertEqual(
                xcheck.reconcile_multi_source_candidates([[fragment_a], [fragment_b]])["comparisons"][0]["verdict"],
                "MISSING_CORROBORATION",
            )

            malformed = _mark_verified_for_unit_test(raw, source_id="malformed")
            malformed["provenance"]["sources"][0]["url"] = "https://[broken"
            self.assertEqual(
                xcheck.reconcile_multi_source_candidates([[malformed], [second]])["comparisons"][0]["verdict"],
                "UNVERIFIED_SOURCE_PROVENANCE",
            )

            bool_co2_a = _mark_verified_for_unit_test(raw, source_id="bool-a")
            bool_co2_b = _mark_verified_for_unit_test(raw, source_id="bool-b")
            bool_co2_a["emissions"] = {"co2_wltp_gpkm": True}
            bool_co2_b["emissions"] = {"co2_wltp_gpkm": True}
            bool_report = xcheck.reconcile_multi_source_candidates([[bool_co2_a], [bool_co2_b]])
            self.assertEqual(
                bool_report["comparisons"][0]["field_results"]["co2_wltp_gpkm"]["status"],
                "MISSING_CORROBORATION",
            )

            negative_mass_a = _mark_verified_for_unit_test(raw, source_id="mass-a")
            negative_mass_b = _mark_verified_for_unit_test(raw, source_id="mass-b")
            negative_mass_a["dimensions"] = {"mass_in_running_order_kg": -100}
            negative_mass_b["dimensions"] = {"mass_in_running_order_kg": -100}
            mass_report = xcheck.reconcile_multi_source_candidates([[negative_mass_a], [negative_mass_b]])
            self.assertEqual(
                mass_report["comparisons"][0]["field_results"]["mass_in_running_order_kg"]["status"],
                "MISSING_CORROBORATION",
            )

            power_a = _mark_verified_for_unit_test(raw, source_id="power-a")
            power_b = _mark_verified_for_unit_test(raw, source_id="power-b")
            power_a["performance"] = {"power_w": 110001}
            power_b["performance"] = {"power_w": 110004}
            power_a["emissions"] = {}
            power_b["emissions"] = {}
            power_a["dimensions"] = {}
            power_b["dimensions"] = {}
            power_report = xcheck.reconcile_multi_source_candidates(
                [[power_a], [power_b]], power_tolerance_kw=0.0
            )
            self.assertEqual(power_report["comparisons"][0]["verdict"], "POWER_MISMATCH")

            spread_a = _mark_verified_for_unit_test(raw, source_id="spread-a")
            spread_b = _mark_verified_for_unit_test(raw, source_id="spread-b")
            spread_a["performance"] = {"power_w": 110000}
            spread_b["performance"] = {"power_w": 112000.4}
            spread_a["emissions"] = {}
            spread_b["emissions"] = {}
            spread_a["dimensions"] = {}
            spread_b["dimensions"] = {}
            spread_report = xcheck.reconcile_multi_source_candidates(
                [[spread_a], [spread_b]], power_tolerance_kw=2.0
            )
            self.assertEqual(spread_report["comparisons"][0]["verdict"], "POWER_MISMATCH")


if __name__ == "__main__":
    unittest.main()
