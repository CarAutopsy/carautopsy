"""Offline unit and adversarial security tests for ASTRA IVZ / TARGA adapter."""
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

import astra_targa_adapter as adapter  # noqa: E402

FIXTURES = ROOT / "tests" / "fixtures" / "astra_targa"
SCHEMA_PATH = ROOT / "schemas" / "vehicle-variant.schema.json"


class AstraTargaAdapterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        self.validator = Draft7Validator(self.schema)

    def test_fixtures_conform_and_mark_synthetic_unverified_without_inference(self) -> None:
        json_res = adapter.parse_astra_targa_file(FIXTURES / "sample_targa.json", retrieval_date="2026-12-03")
        csv_res = adapter.parse_astra_targa_file(FIXTURES / "sample_targa.csv", retrieval_date="2026-12-03")

        self.assertEqual(json_res["evidence_class"], "SYNTHETIC_FIXTURE_UNVERIFIED")
        self.assertFalse(json_res["license_verified"])
        for rec in json_res["records"] + csv_res["records"]:
            errors = list(self.validator.iter_errors(rec))
            self.assertEqual(errors, [], f"Schema errors: {errors}")
            self.assertEqual(rec["provenance"]["confidence"], "low")
            self.assertFalse(rec["gate"]["passed"])
            self.assertFalse(rec["tco_ready"])
            # Austrian statutory fields never auto-populated from Swiss TARGA
            self.assertIsNone(rec["dimensions"]["own_weight_kg"])
            self.assertIsNone(rec["dimensions"]["max_permissible_mass_kg"])
            ch_w = rec["extensions"]["astra_ch_weights"]
            self.assertTrue(ch_w["swiss_statutory_only"])
            self.assertFalse(ch_w["austrian_statutory_equivalence_verified"])

        by_id = {r["variant_id"]: r for r in json_res["records"] + csv_res["records"]}
        # Missing fahrzeugklasse stays None (no inferred M1)
        bev = by_id["astra-1te802-tesla-model-y"]
        self.assertIsNone(bev["identity"]["vehicle_class"])
        self.assertEqual(bev["performance"]["electric_motor_continuous_power_w"], 88000)

        # Weighted PHEV CO2 only from explicit co2_wltp_weighted_combined_g_km; generic stays None
        phev = by_id["astra-1vw702-volkswagen-golf"]
        self.assertIsNone(phev["emissions"]["co2_wltp_gpkm"])
        self.assertEqual(phev["emissions"]["co2_wltp_weighted_combined_gpkm"], 24.0)

        # Caller-supplied verified_binding cannot elevate offline local fixtures to official provenance
        with self.assertRaises(adapter.AstraValidationError):
            adapter.parse_astra_targa_file(
                FIXTURES / "sample_targa.json",
                verified_binding={"payload_sha256": "deadbeef" * 8, "license_verified": True, "license": "Swiss OGD EMBAG"},
            )

    def test_exact_identity_enrichment_and_quarantines(self) -> None:
        astra_records = adapter.parse_astra_targa_file(FIXTURES / "sample_targa.csv")["records"]
        base_eea = {
            "variant_id": "eea-2868174-skoda-octavia",
            "market": "AT",
            "gate": {"passed": True, "findings": []},
            "tco_ready": True,
            "identity": {
                "make": "Skoda",
                "model": "Octavia",
                "generation": "IV",
                "variant_name": "Combi 2.0 TDI",
                "model_year_from": 2025,
                "powertrain": "ice_diesel",
            },
            "dimensions": {
                "mass_in_running_order_kg": 1499.0,
                "max_permissible_mass_kg": None,
                "own_weight_kg": None,
            },
            "performance": {"combustion_engine_power_w": 110000},
            "emissions": {"co2_wltp_gpkm": 118.0},
            "provenance": {"confidence": "low", "sources": [{"source_id": "eea-co2-mrv"}]},
        }

        ok_res = adapter.enrich_eea_candidates_with_astra([base_eea], astra_records)
        self.assertEqual(ok_res["stats"], {"matched": 1, "unmatched": 0, "conflicts": 0, "ambiguous": 0, "quarantined": 0})
        enriched = ok_res["records"][0]
        # Gate & TCO readiness must ALWAYS be reset on enriched copy; AT statutory fields remain None
        self.assertFalse(enriched["gate"]["passed"])
        self.assertFalse(enriched["tco_ready"])
        self.assertIsNone(enriched["dimensions"]["own_weight_kg"])
        self.assertEqual(enriched["extensions"]["astra_ch_weights"]["ch_gesamtgewicht_kg"], 2020.0)

        # Wrong generation / missing keys / wrong trim must NOT match (no substring matching)
        wrong_gen = json.loads(json.dumps(base_eea))
        wrong_gen["identity"]["generation"] = "III"
        missing_trim = json.loads(json.dumps(base_eea))
        del missing_trim["identity"]["variant_name"]
        substring_model = json.loads(json.dumps(base_eea))
        substring_model["identity"]["model"] = "Oct"
        unmatched = adapter.enrich_eea_candidates_with_astra([wrong_gen, missing_trim, substring_model], astra_records)
        self.assertEqual(unmatched["stats"]["matched"], 0)
        self.assertEqual(unmatched["stats"]["unmatched"], 3)

        # Existing candidate value conflict -> EXISTING_CANDIDATE_CONFLICT
        conflicting_existing = json.loads(json.dumps(base_eea))
        conflicting_existing["dimensions"]["mass_in_running_order_kg"] = 1400.0
        conflict_res = adapter.enrich_eea_candidates_with_astra([conflicting_existing], astra_records)
        self.assertEqual(conflict_res["stats"]["conflicts"], 1)
        self.assertEqual(conflict_res["findings"][0]["code"], "EXISTING_CANDIDATE_CONFLICT")

        # Ambiguous equal-mass candidates MUST be quarantined as AMBIGUOUS_ASTRA_MATCH
        dup_equal_mass = list(astra_records) + [
            adapter.normalize_astra_row(
                {
                    "type_approval_code": "1SK502",
                    "marke": "SKODA",
                    "typ": "Octavia",
                    "generation": "IV",
                    "variant_name": "Combi 2.0 TDI",
                    "treibstoff": "Diesel",
                    "leistung_kw": 110,
                    "leergewicht_kg": 1499,
                    "eigengewicht_kg": 1424,
                    "gesamtgewicht_kg": 2020,
                    "co2_wltp_g_km": 118,
                    "jahrgang": 2025,
                },
                payload_sha256="dup",
            )
        ]
        ambig = adapter.enrich_eea_candidates_with_astra([base_eea], dup_equal_mass)
        self.assertEqual(ambig["stats"]["ambiguous"], 1)
        self.assertEqual(ambig["stats"]["quarantined"], 1)
        self.assertEqual(ambig["findings"][0]["code"], "AMBIGUOUS_ASTRA_MATCH")

        # Unknown or missing market rejected even with exact canonical identity
        missing_mkt = json.loads(json.dumps(base_eea))
        del missing_mkt["market"]
        unknown_mkt = json.loads(json.dumps(base_eea))
        unknown_mkt["market"] = "XX"
        mkt_res = adapter.enrich_eea_candidates_with_astra([missing_mkt, unknown_mkt], astra_records)
        self.assertEqual(mkt_res["stats"]["matched"], 0)
        self.assertEqual(mkt_res["stats"]["unmatched"], 2)

        # Matching type_approval_code MUST still reject conflicting model/generation/year
        tg_conflict_model = json.loads(json.dumps(base_eea))
        tg_conflict_model["identity"]["type_approval_code"] = "1SK501"
        tg_conflict_model["identity"]["model"] = "Superb"
        tg_conflict_year = json.loads(json.dumps(base_eea))
        tg_conflict_year["identity"]["type_approval_code"] = "1SK501"
        tg_conflict_year["identity"]["model_year_from"] = 2023
        tg_conflict_gen = json.loads(json.dumps(base_eea))
        tg_conflict_gen["identity"]["type_approval_code"] = "1SK501"
        tg_conflict_gen["identity"]["generation"] = "III"
        tg_res = adapter.enrich_eea_candidates_with_astra(
            [tg_conflict_model, tg_conflict_year, tg_conflict_gen], astra_records
        )
        self.assertEqual(tg_res["stats"]["matched"], 0)
        self.assertEqual(tg_res["stats"]["unmatched"], 3)

    def test_adversarial_duplicate_keys_headers_aliases_size_and_overwrite_guards(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)

            # Duplicate JSON keys rejected
            dup_json = tmp / "dup_keys.json"
            dup_json.write_text('[{"type_approval_code":"1A","type_approval_code":"2B","marke":"VW","typ":"Golf","treibstoff":"Benzin"}]', encoding="utf-8")
            with self.assertRaises(adapter.AstraValidationError):
                adapter.parse_astra_targa_file(dup_json)

            # Duplicate CSV headers rejected
            dup_csv = tmp / "dup_headers.csv"
            dup_csv.write_text("type_approval_code;marke;Make;typ;treibstoff\n1A;VW;VW;Golf;Benzin\n", encoding="utf-8")
            with self.assertRaises(adapter.AstraValidationError):
                adapter.parse_astra_targa_file(dup_csv)

            # Conflicting alias columns in same JSON object rejected
            alias_json = tmp / "alias_conflict.json"
            alias_json.write_text('[{"type_approval_code":"1A","marke":"VW","brand":"VW","typ":"Golf","treibstoff":"Benzin"}]', encoding="utf-8")
            with self.assertRaises(adapter.AstraValidationError):
                adapter.parse_astra_targa_file(alias_json)

            # Duplicate type_approval_code rows rejected
            dup_row = tmp / "dup_code.csv"
            dup_row.write_text("type_approval_code;marke;typ;treibstoff\n1A;VW;Golf;Benzin\n1A;VW;Polo;Benzin\n", encoding="utf-8")
            with self.assertRaises(adapter.AstraValidationError):
                adapter.parse_astra_targa_file(dup_row)

            # Bounded read limit+1 rejection + sanitized errors (attacker payload not echoed)
            poison = "ATTACKER_SECRET_VALUE"
            bad_num = tmp / "bad_num.csv"
            bad_num.write_text(f"type_approval_code;marke;typ;treibstoff;gesamtgewicht_kg\n1A;VW;Golf;Benzin;{poison}\n", encoding="utf-8")
            with self.assertRaises(adapter.AstraValidationError) as ctx:
                adapter.parse_astra_targa_file(bad_num)
            self.assertNotIn(poison, str(ctx.exception))

            orig_max = adapter.MAX_FILE_BYTES
            try:
                adapter.MAX_FILE_BYTES = 16
                with self.assertRaises(adapter.AstraValidationError):
                    adapter.parse_astra_targa_file(FIXTURES / "sample_targa.json")
            finally:
                adapter.MAX_FILE_BYTES = orig_max

            # Output overwrite refused; protected catalog/ & staging/ refused
            existing_out = tmp / "existing.json"
            existing_out.write_text("{}", encoding="utf-8")
            with self.assertRaises(adapter.AstraValidationError):
                adapter.main(["--input", str(FIXTURES / "sample_targa.json"), "--out", str(existing_out)])
            with self.assertRaises(adapter.AstraValidationError):
                adapter.guard_safe_path(ROOT / "catalog" / "variants" / "x.json", is_output=True)
            with self.assertRaises(adapter.AstraValidationError):
                adapter.guard_safe_path(ROOT / "staging" / "x.json", is_output=True)

            # Deterministic byte-identical outputs on two distinct new output paths
            out1 = tmp / "out1.json"
            out2 = tmp / "out2.json"
            adapter.main(["--input", str(FIXTURES / "sample_targa.json"), "--out", str(out1)])
            adapter.main(["--input", str(FIXTURES / "sample_targa.json"), "--out", str(out2)])
            self.assertEqual(out1.read_bytes(), out2.read_bytes())

    def test_grouped_thousands_and_mass_plausibility(self) -> None:
        self.assertEqual(adapter._parse_optional_float("1,650", "leergewicht_kg", allow_zero=False), 1650.0)
        self.assertEqual(adapter._parse_optional_float("1.650", "leergewicht_kg", allow_zero=False), 1650.0)
        self.assertEqual(adapter._parse_optional_float("2,100", "gesamtgewicht_kg", allow_zero=False), 2100.0)
        self.assertEqual(adapter._parse_optional_float("1 650", "leergewicht_kg", allow_zero=False), 1650.0)
        self.assertEqual(adapter._parse_optional_float("1,650.125", "leergewicht_kg", allow_zero=False), 1650.125)
        self.assertEqual(adapter._parse_optional_float("1.650,125", "leergewicht_kg", allow_zero=False), 1650.125)
        self.assertEqual(adapter._parse_optional_float("950.125", "leergewicht_kg", allow_zero=False), 950.125)
        self.assertEqual(adapter._parse_optional_float("950,125", "leergewicht_kg", allow_zero=False), 950.125)
        self.assertEqual(adapter._parse_optional_float("1 650.125", "leergewicht_kg", allow_zero=False), 1650.125)
        with self.assertRaises(adapter.AstraValidationError):
            adapter._parse_optional_float("16 50.125", "leergewicht_kg", allow_zero=False)
        with self.assertRaises(adapter.AstraValidationError):
            adapter._parse_optional_float("1 650.1 25", "leergewicht_kg", allow_zero=False)
        with self.assertRaises(adapter.AstraValidationError):
            adapter._parse_optional_float("16,50.125", "leergewicht_kg", allow_zero=False)
        with self.assertRaises(adapter.AstraValidationError):
            adapter._parse_optional_float("16.50,125", "leergewicht_kg", allow_zero=False)
        # A decimal comma that leaves a 1.65 kg mass is implausible for an M1 vehicle.
        with self.assertRaises(adapter.AstraValidationError):
            adapter._parse_optional_float("1,65", "leergewicht_kg", allow_zero=False)
        with self.assertRaises(adapter.AstraValidationError):
            adapter._parse_optional_float("0,9", "gesamtgewicht_kg", allow_zero=False)

    def test_non_ch_candidate_never_receives_swiss_mass(self) -> None:
        astra = adapter.normalize_astra_row(
            {
                "type_approval_code": "1VB123",
                "make": "VW",
                "model": "Golf",
                "treibstoff": "Benzin",
                "leergewicht_kg": 1420,
                "gesamtgewicht_kg": 1900,
                "leistung_kw": 110,
                "co2": 130,
            },
            payload_sha256="fixture",
        )
        candidate = {
            "identity": {
                "make": "VW",
                "model": "Golf",
                "powertrain": "ice_petrol",
                "type_approval_code": "1VB123",
            },
            "dimensions": {"own_weight_kg": None},
            "performance": {"power_w": 110000},
            "emissions": {"co2_wltp_gpkm": 130},
        }
        for market in ("AT", "DE", "EU"):
            with self.subTest(market=market):
                result = adapter.enrich_eea_candidates_with_astra([{**candidate, "market": market}], [astra])
                self.assertEqual(result["stats"]["matched"], 1)
                enriched = result["records"][0]
                self.assertEqual(enriched["dimensions"], candidate["dimensions"])
                weights = enriched["extensions"]["astra_ch_weights"]
                self.assertEqual(weights["ch_leergewicht_kg"], 1420.0)
                self.assertEqual(weights["ch_gesamtgewicht_kg"], 1900.0)
                self.assertTrue(weights["swiss_statutory_only"])

    def test_grouped_mass_rows_preserve_kilograms(self) -> None:
        for separator in (",", "."):
            with self.subTest(separator=separator):
                record = adapter.normalize_astra_row(
                    {
                        "type_approval_code": "1VB123",
                        "make": "VW",
                        "model": "Golf",
                        "treibstoff": "Benzin",
                        "leergewicht_kg": f"1{separator}650",
                        "gesamtgewicht_kg": f"2{separator}100",
                    },
                    payload_sha256="fixture",
                )
                weights = record["extensions"]["astra_ch_weights"]
                self.assertEqual(weights["ch_leergewicht_kg"], 1650.0)
                self.assertEqual(weights["ch_gesamtgewicht_kg"], 2100.0)
                self.assertEqual(record["dimensions"]["mass_in_running_order_kg"], 1650.0)

    def test_ambiguous_power_strings_are_rejected(self) -> None:
        row = {
            "type_approval_code": "1VB123",
            "make": "VW",
            "model": "Golf",
            "treibstoff": "Benzin",
        }
        for field in ("power_kw", "combustion_power_kw", "continuous_power_kw"):
            for value in ("1,650", "1.650"):
                with self.subTest(field=field, value=value):
                    with self.assertRaisesRegex(adapter.AstraValidationError, field):
                        adapter.normalize_astra_row({**row, field: value}, payload_sha256="fixture")

    def test_ch_candidate_mass_above_existing_maximum_is_quarantined(self) -> None:
        astra = adapter.normalize_astra_row(
            {
                "type_approval_code": "1CHMAX",
                "marke": "VW",
                "typ": "Golf",
                "treibstoff": "Benzin",
                "leistung_kw": 110,
                "co2_wltp_g_km": 118,
                "leergewicht_kg": 1500,
                "jahrgang": 2025,
            },
            payload_sha256="chmax",
        )
        candidate = {
            "variant_id": "ch-max-check",
            "market": "CH",
            "identity": {
                "make": "VW",
                "model": "Golf",
                "generation": None,
                "variant_name": None,
                "model_year_from": 2025,
                "powertrain": "ice_petrol",
                "type_approval_code": "1CHMAX",
            },
            "dimensions": {"mass_in_running_order_kg": None, "max_permissible_mass_kg": 1400},
            "performance": {"power_w": 110000},
            "emissions": {"co2_wltp_gpkm": 118.0},
            "provenance": {"confidence": "low", "sources": [{"source_id": "ch"}]},
        }
        result = adapter.enrich_eea_candidates_with_astra([candidate], [astra])
        self.assertEqual(result["stats"]["quarantined"], 1)
        self.assertIsNone(result["records"][0]["dimensions"]["mass_in_running_order_kg"])
        self.assertNotIn("astra_ch_weights", result["records"][0].get("extensions") or {})
        self.assertEqual(result["findings"][0]["code"], "POST_JOIN_MASS_INVARIANT_FAILED")

    def test_existing_candidate_mass_is_not_replaced_by_swiss_mass(self) -> None:
        astra_records = adapter.parse_astra_targa_file(FIXTURES / "sample_targa.csv")["records"]
        at_candidate = {
            "variant_id": "eea-2868174-skoda-octavia",
            "market": "DE",
            "identity": {
                "make": "Skoda",
                "model": "Octavia",
                "generation": "IV",
                "variant_name": "Combi 2.0 TDI",
                "model_year_from": 2025,
                "powertrain": "ice_diesel",
                "type_approval_code": "1SK501",
            },
            "dimensions": {"mass_in_running_order_kg": 1499.0},
            "performance": {"combustion_engine_power_w": 110000},
            "emissions": {"co2_wltp_gpkm": 118.0},
            "provenance": {"confidence": "low", "sources": [{"source_id": "eea-co2-mrv"}]},
        }
        enriched = adapter.enrich_eea_candidates_with_astra([at_candidate], astra_records)["records"][0]
        self.assertEqual(enriched["dimensions"]["mass_in_running_order_kg"], 1499.0)
        self.assertEqual(enriched["extensions"]["astra_ch_weights"]["ch_leergewicht_kg"], 1499.0)

    def test_native_json_numbers_are_not_regrouped(self) -> None:
        rec = adapter.normalize_astra_row(
            {
                "type_approval_code": "1NUM01",
                "marke": "VW",
                "typ": "Golf",
                "treibstoff": "Benzin",
                "leistung_kw": 110.125,
                "co2_wltp_g_km": 118.125,
                "leergewicht_kg": 1650,
                "gesamtgewicht_kg": 2100,
            },
            payload_sha256="num",
        )
        self.assertEqual(rec["performance"]["power_w"], 110125)
        self.assertEqual(rec["emissions"]["co2_wltp_gpkm"], 118.125)
        self.assertEqual(rec["extensions"]["astra_ch_weights"]["ch_leergewicht_kg"], 1650.0)
        # A native decimal mass is a mass, never a grouped-thousands example.
        with self.assertRaises(adapter.AstraValidationError):
            adapter.normalize_astra_row(
                {
                    "type_approval_code": "1NUM02",
                    "marke": "VW",
                    "typ": "Golf",
                    "treibstoff": "Benzin",
                    "leistung_kw": 110,
                    "leergewicht_kg": 1.651,
                },
                payload_sha256="num",
            )

    def test_native_zero_co2_is_retained(self) -> None:
        self.assertEqual(adapter._parse_optional_float(0, "co2_wltp_gpkm", allow_zero=True), 0.0)
        rec = adapter.normalize_astra_row(
            {
                "type_approval_code": "1BEV0",
                "marke": "VW",
                "typ": "ID.3",
                "treibstoff": "Elektro",
                "leistung_kw": 150,
                "co2_wltp_g_km": 0,
            },
            payload_sha256="zero",
        )
        self.assertEqual(rec["emissions"]["co2_wltp_gpkm"], 0.0)

        eea = {
            "variant_id": "eea-zero-co2",
            "market": "AT",
            "identity": {
                "make": "VW",
                "model": "ID.3",
                "generation": None,
                "variant_name": None,
                "model_year_from": None,
                "powertrain": "bev",
                "type_approval_code": "1BEV0",
            },
            "dimensions": {"mass_in_running_order_kg": None},
            "performance": {"power_w": 150000},
            "emissions": {"co2_wltp_gpkm": 0.0},
            "provenance": {"confidence": "low", "sources": [{"source_id": "eea"}]},
        }
        result = adapter.enrich_eea_candidates_with_astra([eea], [rec])
        self.assertEqual(result["stats"]["matched"], 1)

    def test_case_variant_json_keys_and_duplicate_codes_are_refused(self) -> None:
        with self.assertRaises(adapter.AstraValidationError):
            adapter.normalize_astra_row(
                {
                    "type_approval_code": "1AB",
                    "marke": "VW",
                    "MARKE": "BMW",
                    "typ": "Golf",
                    "treibstoff": "Benzin",
                },
                payload_sha256="case",
            )
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "case_duplicate.csv"
            path.write_text(
                "type_approval_code;marke;typ;treibstoff;leistung_kw\n"
                "1AB;VW;Golf;Benzin;110\n"
                "1ab;VW;Polo;Benzin;110\n",
                encoding="utf-8",
            )
            with self.assertRaises(adapter.AstraValidationError):
                adapter.parse_astra_targa_file(path)


if __name__ == "__main__":
    unittest.main()
