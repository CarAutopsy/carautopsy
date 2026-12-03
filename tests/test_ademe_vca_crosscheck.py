"""Offline unit and adversarial tests for ADEME, UK VCA, and Multi-Source Cross-Check Engine."""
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
FAKE_SHA = "a" * 64


class AdemeVcaCrosscheckTests(unittest.TestCase):
    def setUp(self) -> None:
        self.schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        self.validator = Draft7Validator(self.schema)

    def test_ademe_and_vca_conform_with_unverified_default_and_gb_isolation(self) -> None:
        ademe_res = ademe.parse_ademe_file(FIXTURES / "sample_ademe.csv", retrieval_date="2026-12-03")
        vca_res = vca.parse_vca_file(FIXTURES / "sample_vca.csv", retrieval_date="2026-12-03")

        self.assertEqual(ademe_res["evidence_class"], "SYNTHETIC_FIXTURE_UNVERIFIED")
        self.assertFalse(ademe_res["license_verified"])
        for rec in ademe_res["records"] + vca_res["records"]:
            errors = list(self.validator.iter_errors(rec))
            self.assertEqual(errors, [], f"Schema errors: {errors}")
            self.assertEqual(rec["provenance"]["confidence"], "low")
            self.assertFalse(rec["gate"]["passed"])
            self.assertFalse(rec["tco_ready"])
            self.assertIsNone(rec["dimensions"]["own_weight_kg"])
            self.assertIsNone(rec["dimensions"]["max_permissible_mass_kg"])

        for rec in vca_res["records"]:
            self.assertEqual(rec["market"], "GB")
            self.assertEqual(rec["price_tier_ceiling"], "gbp_non_at_de_cross_check_only")
            self.assertFalse(rec["at_de_price_eligible"])

    def test_canonical_identity_per_field_corroboration_and_conflicts(self) -> None:
        ademe_recs = ademe.parse_ademe_file(FIXTURES / "sample_ademe.csv")["records"]
        vca_recs = vca.parse_vca_file(FIXTURES / "sample_vca.csv")["records"]

        report = xcheck.reconcile_multi_source_candidates([ademe_recs, vca_recs])
        by_key = {row["group_key"]: row for row in report["comparisons"]}

        # Same canonical variant across FR ADEME + GB VCA WLTP corroborates co2 & power
        golf = by_key["volkswagen|golf|viii|1-5-etsi-150-dsg7|2025|ice_petrol|WLTP"]
        self.assertEqual(golf["verdict"], "AGREED")
        self.assertEqual(golf["corroborated_fields"], 2)  # power_kw and co2_wltp_gpkm corroborated; mro single-source
        self.assertEqual(golf["field_results"]["mass_in_running_order_kg"]["status"], "MISSING_CORROBORATION")

        octavia = by_key["skoda|octavia|iv|2-0-tdi-150-ps|2025|ice_diesel|WLTP"]
        self.assertEqual(octavia["verdict"], "MISSING_CORROBORATION")

        # Missing required identity keys -> UNRESOLVED_IDENTITY
        unresolved = xcheck.reconcile_multi_source_candidates([[
            {
                "variant_id": "bad-id-1",
                "identity": {"make": "VW", "model": "Golf", "powertrain": "ice_petrol"},
                "provenance": {"sources": [{"source_id": "s1", "url": "https://example.org", "payload_sha256": FAKE_SHA}]},
            }
        ]])
        self.assertEqual(unresolved["comparisons"][0]["verdict"], "UNRESOLVED_IDENTITY")

        # Incompatible cycle (NEDC vs WLTP) -> INCOMPATIBLE_CYCLE_OR_MARKET
        nedc_rec = json.loads(json.dumps(vca_recs[0]))
        nedc_rec["measurement_cycle"] = "NEDC"
        inc = xcheck.reconcile_multi_source_candidates([[ademe_recs[0]], [nedc_rec]])
        self.assertTrue(all(c["verdict"] != "AGREED" for c in inc["comparisons"]))
        self.assertIn("INCOMPATIBLE_CYCLE_OR_MARKET", inc["verdict_counts"])

        # Two sources with NO overlapping comparable values (<2 sources per field) MUST NOT return AGREED
        s1 = json.loads(json.dumps(ademe_recs[0]))
        s2 = json.loads(json.dumps(vca_recs[2]))
        s2["identity"] = json.loads(json.dumps(s1["identity"]))
        s1["emissions"] = {}
        s1["performance"] = {}
        s1["dimensions"] = {}
        s2["emissions"] = {"co2_wltp_gpkm": 124.0}
        s2["performance"] = {"power_w": 110000}
        s2["dimensions"] = {}
        no_field = xcheck.reconcile_multi_source_candidates([[s1], [s2]])
        self.assertEqual(no_field["comparisons"][0]["verdict"], "UNRESOLVED_NO_CORROBORATED_FIELDS")

        # Arbitrary source lacking URL + SHA-256 -> UNVERIFIED_SOURCE_PROVENANCE
        bad_src = json.loads(json.dumps(s2))
        bad_src["provenance"] = {"sources": [{"source_id": "unverified-label"}]}
        unver_rep = xcheck.reconcile_multi_source_candidates([[ademe_recs[0]], [bad_src]])
        self.assertEqual(unver_rep["comparisons"][0]["verdict"], "UNVERIFIED_SOURCE_PROVENANCE")

        # Intra-source duplicate conflict -> INTRA_SOURCE_CONFLICT
        dup_a = json.loads(json.dumps(vca_recs[0]))
        dup_b = json.loads(json.dumps(vca_recs[0]))
        dup_b["emissions"]["co2_wltp_gpkm"] = 140.0
        intra = xcheck.reconcile_multi_source_candidates([[dup_a, dup_b]])
        self.assertEqual(intra["comparisons"][0]["verdict"], "INTRA_SOURCE_CONFLICT")

    def test_adversarial_tolerances_duplicate_headers_size_and_overwrite(self) -> None:
        with self.assertRaises(xcheck.OfflineAdapterError):
            xcheck.reconcile_multi_source_candidates([], co2_tolerance_gkm=-1.0)
        with self.assertRaises(xcheck.OfflineAdapterError):
            xcheck.reconcile_multi_source_candidates([], power_tolerance_kw=float("nan"))

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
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
            c_out = tmp / "xcheck.json"
            ademe.main(["--input", str(FIXTURES / "sample_ademe.csv"), "--out", str(a_out)])
            vca.main(["--input", str(FIXTURES / "sample_vca.csv"), "--out", str(v_out)])
            xcheck.main(["--inputs", str(a_out), str(v_out), "--out", str(c_out)])
            rep = json.loads(c_out.read_text(encoding="utf-8"))
            self.assertEqual(rep["identity_contract"], "catalog_quality.normalize_identity+powertrain+cycle")


if __name__ == "__main__":
    unittest.main()
