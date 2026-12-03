"""Offline unit and adversarial tests for ASTRA IVZ / TARGA adapter."""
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

    def test_json_and_csv_fixtures_conform_to_variant_schema_and_invariants(self) -> None:
        json_res = adapter.parse_astra_targa_file(FIXTURES / "sample_targa.json", retrieval_date="2026-12-03")
        csv_res = adapter.parse_astra_targa_file(FIXTURES / "sample_targa.csv", retrieval_date="2026-12-03")

        self.assertEqual(json_res["record_count"], 2)
        self.assertEqual(csv_res["record_count"], 2)

        for rec in json_res["records"] + csv_res["records"]:
            errors = list(self.validator.iter_errors(rec))
            self.assertEqual(errors, [], f"Schema validation errors for {rec['variant_id']}: {errors}")
            self.assertEqual(rec["status"], "proposed")
            self.assertFalse(rec["tco_ready"])
            self.assertEqual(rec["provenance"]["sources"][0]["source_id"], "astra-ivz-targa")

        by_id = {r["variant_id"]: r for r in json_res["records"] + csv_res["records"]}
        # BEV retains continuous 30-min power ONLY from dauerleistung_kw, own_weight stays None if absent
        bev = by_id["astra-1te802-tesla-model-y-rwd"]
        self.assertEqual(bev["identity"]["powertrain"], "bev")
        self.assertEqual(bev["performance"]["power_w"], 220000)
        self.assertEqual(bev["performance"]["electric_motor_continuous_power_w"], 88000)
        self.assertIsNone(bev["performance"]["combustion_engine_power_w"])
        self.assertEqual(bev["dimensions"]["mass_in_running_order_kg"], 1984.0)
        self.assertEqual(bev["dimensions"]["max_permissible_mass_kg"], 2448.0)
        self.assertIsNone(bev["dimensions"]["own_weight_kg"])

        # PHEV without continuous rating keeps electric_motor_continuous_power_w == None (never inferred)
        phev = by_id["astra-1vw702-volkswagen-golf-1-5-ehybrid"]
        self.assertEqual(phev["identity"]["powertrain"], "phev")
        self.assertIsNone(phev["performance"]["electric_motor_continuous_power_w"])
        self.assertEqual(phev["dimensions"]["mass_in_running_order_kg"], 1665.0)
        self.assertEqual(phev["dimensions"]["max_permissible_mass_kg"], 2120.0)
        self.assertIsNone(phev["dimensions"]["own_weight_kg"])

    def test_never_infers_eigengewicht_or_inverted_statutory_weights(self) -> None:
        with self.assertRaises(adapter.AstraValidationError):
            adapter.normalize_astra_row(
                {
                    "type_approval_code": "1BAD01",
                    "marke": "Skoda",
                    "typ": "Octavia",
                    "treibstoff": "Diesel",
                    "leergewicht_kg": 1900,
                    "gesamtgewicht_kg": 1800,
                },
                payload_sha256="abc",
            )

        with self.assertRaises(adapter.AstraValidationError):
            adapter.normalize_astra_row(
                {
                    "type_approval_code": "1BAD02",
                    "marke": "VW",
                    "typ": "ID.3",
                    "treibstoff": "Elektro",
                    "combustion_power_kw": 110,
                },
                payload_sha256="abc",
            )

        with self.assertRaises(adapter.AstraValidationError):
            adapter.normalize_astra_row(
                {
                    "type_approval_code": "1BAD03",
                    "marke": "VW",
                    "typ": "Golf",
                    "treibstoff": "Benzin",
                    "gesamtgewicht_kg": float("nan"),
                },
                payload_sha256="abc",
            )

    def test_eea_enrichment_populates_missing_weights_and_flags_conflicts(self) -> None:
        astra_records = adapter.parse_astra_targa_file(FIXTURES / "sample_targa.csv")["records"]
        eea_ok = {
            "variant_id": "eea-2868174-skoda-skoda",
            "identity": {"make": "Skoda", "model": "Octavia", "powertrain": "ice_diesel"},
            "dimensions": {
                "mass_in_running_order_kg": 1499.0,
                "max_permissible_mass_kg": None,
                "own_weight_kg": None,
            },
            "performance": {"combustion_engine_power_w": 110000},
            "emissions": {"co2_wltp_gpkm": 118.0},
            "provenance": {"confidence": "low", "sources": [{"source_id": "eea-co2-mrv"}]},
        }

        res = adapter.enrich_eea_candidates_with_astra([eea_ok], astra_records)
        self.assertEqual(res["stats"], {"matched": 1, "unmatched": 0, "conflicts": 0, "ambiguous": 0})
        enriched = res["records"][0]
        self.assertEqual(enriched["dimensions"]["max_permissible_mass_kg"], 2020.0)
        self.assertEqual(enriched["dimensions"]["own_weight_kg"], 1424.0)
        self.assertIsNone(eea_ok["dimensions"]["max_permissible_mass_kg"])  # non-mutating

        # Two conflicting ASTRA matches (>10 kg apart) -> STATUTORY_MASS_CONFLICT, no write
        conflicting_astra = list(astra_records) + [
            adapter.normalize_astra_row(
                {
                    "type_approval_code": "1SK502",
                    "marke": "SKODA",
                    "typ": "Octavia Limousine 2.0 TDI",
                    "treibstoff": "Diesel",
                    "leistung_kw": 110,
                    "leergewicht_kg": 1475,
                    "eigengewicht_kg": 1400,
                    "gesamtgewicht_kg": 2090,
                    "co2_wltp_g_km": 118,
                },
                payload_sha256="def",
            )
        ]
        conflict_res = adapter.enrich_eea_candidates_with_astra([eea_ok], conflicting_astra)
        self.assertEqual(conflict_res["stats"]["conflicts"], 1)
        self.assertEqual(conflict_res["conflicts"][0]["code"], "STATUTORY_MASS_CONFLICT")
        self.assertIsNone(conflict_res["records"][0]["dimensions"]["max_permissible_mass_kg"])

    def test_output_guard_blocks_catalog_and_staging_and_determinism(self) -> None:
        with self.assertRaises(adapter.AstraValidationError):
            adapter.guard_safe_path(ROOT / "catalog" / "variants" / "bad.json", is_output=True)
        with self.assertRaises(adapter.AstraValidationError):
            adapter.guard_safe_path(ROOT / "staging" / "bad.json", is_output=True)

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            out1 = tmp / "out1.json"
            out2 = tmp / "out2.json"
            adapter.main(["--input", str(FIXTURES / "sample_targa.json"), "--out", str(out1)])
            adapter.main(["--input", str(FIXTURES / "sample_targa.json"), "--out", str(out2)])
            self.assertEqual(out1.read_bytes(), out2.read_bytes())


if __name__ == "__main__":
    unittest.main()
