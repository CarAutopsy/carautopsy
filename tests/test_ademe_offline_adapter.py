"""Adversarial & contract tests for the offline ADEME Car Labelling adapter (A22)."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from ademe_offline_adapter import (  # noqa: E402
    AdemeAdapterError,
    ETALAB_LICENCE_NAME,
    MASS_DEFINITION_NOTE,
    guard_safe_path,
    main,
    run_ademe_offline_adapter,
)

FIXTURE_DIR = ROOT / "tests" / "fixtures" / "ademe_offline"
DATA_PATH = FIXTURE_DIR / "sample_ademe_datafair.json"
META_PATH = FIXTURE_DIR / "sample_ademe_metadata.json"


class AdemeOfflineAdapterTests(unittest.TestCase):
    def test_parses_datafair_and_preserves_etalab_mass_and_wltp(self) -> None:
        res = run_ademe_offline_adapter(DATA_PATH, META_PATH)
        self.assertEqual(res["network_calls"], 0)
        self.assertEqual(res["catalog_writes"], 0)
        self.assertEqual(res["dataset_id"], "ademe-car-labelling")
        self.assertEqual(res["dataset_version"], "2026.11.15-fixture")
        self.assertEqual(res["observation_date"], "2026-11-15")
        self.assertEqual(res["record_count"], 3)
        self.assertTrue(res["etalab_attribution"]["attribution_required"])
        self.assertEqual(res["etalab_attribution"]["licence"], ETALAB_LICENCE_NAME)
        self.assertFalse(res["provenance_gate"]["verified_retrieval_available"])
        self.assertFalse(res["provenance_gate"]["license_verified"])

        fiat_bev = res["records"][0]
        self.assertEqual(fiat_bev["market"], "FR")
        self.assertFalse(fiat_bev["austrian_statutory_equivalent"])
        self.assertEqual(fiat_bev["engine_specifications"]["continuous_power_30min_kw"], 43.0)
        self.assertEqual(fiat_bev["engine_specifications"]["continuous_power_30min_w"], 43000)
        self.assertEqual(fiat_bev["mass_definitions"]["mass_in_running_order_kg_min"], 1365.0)
        self.assertEqual(fiat_bev["mass_definitions"]["fr_unladen_mass_kg"], 1290.0)
        self.assertEqual(fiat_bev["mass_definitions"]["fr_unladen_definition_tag"], MASS_DEFINITION_NOTE)
        self.assertIsNone(fiat_bev["mass_definitions"]["own_weight_kg"])
        self.assertEqual(fiat_bev["wltp_ranges"]["electric_consumption_wh_km"], {"min": 133.2, "max": 155.8})

        hybrid = res["records"][2]
        self.assertEqual(hybrid["identity"]["powertrain"], "hev")
        self.assertEqual(hybrid["engine_specifications"]["engine_displacement_cm3"], 999)
        self.assertIsNone(hybrid["engine_specifications"]["continuous_power_30min_kw"])
        self.assertEqual(hybrid["engine_specifications"]["raw_nominal_electric_power_kw"], 1.37)
        self.assertEqual(hybrid["emissions"]["co2_wltp_gpkm"], {"min": 113.6, "max": 126.31})

    def test_rejects_missing_etalab_license_or_bad_metadata(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            meta = json.loads(META_PATH.read_text(encoding="utf-8"))
            meta["license"] = {"title": "Proprietary All Rights Reserved", "href": "https://example.invalid"}
            bad_meta = Path(tmp) / "bad_meta.json"
            bad_meta.write_text(json.dumps(meta), encoding="utf-8")
            with self.assertRaisesRegex(AdemeAdapterError, "Etalab Licence Ouverte"):
                run_ademe_offline_adapter(DATA_PATH, bad_meta)

    def test_rejects_duplicate_json_keys_and_csv_headers(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dup_json = Path(tmp) / "dup.json"
            dup_json.write_text('[{"Marque": "FIAT", "Marque": "RENAULT"}]', encoding="utf-8")
            with self.assertRaisesRegex(AdemeAdapterError, "Duplicate JSON key"):
                run_ademe_offline_adapter(dup_json, META_PATH)

            dup_csv = Path(tmp) / "dup.csv"
            dup_csv.write_text("Marque,Modèle,Marque,Energie\nFIAT,500,FIAT,ELECTRIC\n", encoding="utf-8")
            with self.assertRaisesRegex(AdemeAdapterError, "Duplicate CSV header"):
                run_ademe_offline_adapter(dup_csv, META_PATH)

    def test_blocks_protected_paths_overwrite_and_verified_binding(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "out"
            out_dir.mkdir()
            out_file = out_dir / "ademe.json"
            rc = main(["--data", str(DATA_PATH), "--metadata", str(META_PATH), "--out", str(out_file)])
            self.assertEqual(rc, 0)
            self.assertTrue(out_file.is_file())
            with self.assertRaisesRegex(AdemeAdapterError, "overwrite"):
                main(["--data", str(DATA_PATH), "--metadata", str(META_PATH), "--out", str(out_file)])

        with self.assertRaisesRegex(AdemeAdapterError, "protected directory"):
            guard_safe_path(ROOT / "catalog" / "variants" / "x.json", is_output=True)
        with self.assertRaisesRegex(AdemeAdapterError, "protected directory"):
            guard_safe_path(ROOT / "staging" / "x.json", is_output=True)

        with self.assertRaisesRegex(AdemeAdapterError, "VERIFIED_RETRIEVAL_AVAILABLE"):
            run_ademe_offline_adapter(DATA_PATH, META_PATH, verified_binding={"license_verified": True})

    def test_supports_csv_and_rejects_bad_ranges_and_non_finite(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "ademe.csv"
            csv_path.write_text(
                "Marque;Modèle;Description_Commerciale;Energie;Cylindrée;Puissance_maximale;"
                "Puissance_nominale_électrique;Masse_OM_Min;Masse_OM_Max;Poids_à_vide\n"
                "RENAULT;R5;R5 E-Tech 52 kWh;ELECTRIC;0;110;78;1504;1504;1429\n",
                encoding="utf-8",
            )
            res = run_ademe_offline_adapter(csv_path, META_PATH)
            self.assertEqual(res["record_count"], 1)
            self.assertEqual(res["records"][0]["engine_specifications"]["continuous_power_30min_kw"], 78.0)
            self.assertIsNone(res["records"][0]["mass_definitions"]["own_weight_kg"])

            bad_range = Path(tmp) / "bad_range.json"
            bad_range.write_text(
                json.dumps([{
                    "Marque": "RENAULT",
                    "Modèle": "R5",
                    "Energie": "ELECTRIC",
                    "Masse_OM_Min": 1600,
                    "Masse_OM_Max": 1500,
                }]),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(AdemeAdapterError, "Invalid range bounds"):
                run_ademe_offline_adapter(bad_range, META_PATH)

            bad_num = Path(tmp) / "bad_num.json"
            bad_num.write_text(
                '[{"Marque": "RENAULT", "Modèle": "R5", "Energie": "ELECTRIC", "Puissance_nominale_électrique": "nan"}]',
                encoding="utf-8",
            )
            with self.assertRaisesRegex(AdemeAdapterError, "Invalid range or non-finite"):
                run_ademe_offline_adapter(bad_num, META_PATH)


if __name__ == "__main__":
    unittest.main()
