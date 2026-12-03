"""Tests for offline Qwen & Mistral MOTOR ATLAS normalization (A26)."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from motor_atlas_normalizer import (  # noqa: E402
    CONTRACT_NAME,
    MotorAtlasNormalizerError,
    guard_safe_path,
    main,
    normalize_motor_atlas_payload,
    read_bounded_json,
)

FIXTURE_DIR = ROOT / "tests" / "fixtures" / "motor_atlas_norm"
MISTRAL_FIX = FIXTURE_DIR / "sample_mistral.json"
QWEN_FIX = FIXTURE_DIR / "sample_qwen.json"


class MotorAtlasNormalizerTests(unittest.TestCase):
    def test_normalizes_mistral_and_real_qwen_schema_with_separated_digests(self) -> None:
        mistral_raw, mistral_artifact_sha = read_bounded_json(MISTRAL_FIX)
        qwen_raw, qwen_artifact_sha = read_bounded_json(QWEN_FIX)

        res_m = normalize_motor_atlas_payload(mistral_raw, artifact_sha256=mistral_artifact_sha)
        res_q = normalize_motor_atlas_payload(qwen_raw, artifact_sha256=qwen_artifact_sha)

        obs_m = res_m["observations"][0]
        self.assertEqual(res_m["contract"], CONTRACT_NAME)
        self.assertEqual(obs_m["source_format"], "mistral")
        self.assertEqual(obs_m["market"], "DE")
        self.assertEqual(obs_m["observations"]["power"]["system_power_kw"], 116.0)
        self.assertEqual(obs_m["observations"]["power"]["ice_power_kw"], 78.0)
        self.assertEqual(obs_m["observations"]["power"]["electric_motor_power_kw"], 36.0)
        self.assertIsNone(obs_m["observations"]["power"]["continuous_power_30min_kw"])
        self.assertEqual(obs_m["observations"]["list_price_minor"], 2729000)
        self.assertEqual(obs_m["artifact_raw_sha256"], mistral_artifact_sha)
        self.assertNotEqual(obs_m["artifact_raw_sha256"], obs_m["canonical_record_sha256"])
        self.assertEqual(obs_m["rights"]["declared_confidence_ignored"], "official")

        # Qwen record 0: exact BEV price with peak vs 30min power & EU MRO basis
        obs_q0 = res_q["observations"][0]
        self.assertEqual(obs_q0["source_format"], "qwen")
        self.assertEqual(obs_q0["market"], "AT")
        self.assertEqual(obs_q0["observations"]["power"]["peak_power_kw"], 110.0)
        self.assertEqual(obs_q0["observations"]["power"]["continuous_power_30min_kw"], 78.0)
        self.assertIsNone(obs_q0["observations"]["power"]["system_power_kw"])
        self.assertEqual(obs_q0["observations"]["masses"]["curb_mass_basis"], "eu_mass_in_running_order")
        self.assertIsNone(obs_q0["observations"]["masses"]["at_eigengewicht_kg"])
        self.assertEqual(obs_q0["observations"]["list_price_minor"], 3269000)
        self.assertEqual(obs_q0["unresolved_fields"], ["at_eigengewicht_kg"])

        # Qwen record 1: component vs system power, starting_from price & UNKNOWN currency/VAT
        obs_q1 = res_q["observations"][1]
        self.assertEqual(obs_q1["observations"]["power"]["system_power_kw"], 96.0)
        self.assertEqual(obs_q1["observations"]["power"]["ice_power_kw"], 68.0)
        self.assertEqual(obs_q1["observations"]["power"]["electric_motor_power_kw"], 62.0)
        self.assertEqual(obs_q1["observations"]["masses"]["curb_mass_basis"], "din_unladen")
        self.assertEqual(obs_q1["observations"]["price"]["price_class"], "STARTING_FROM")
        self.assertEqual(obs_q1["observations"]["price"]["currency"], "UNKNOWN")
        self.assertEqual(obs_q1["observations"]["price"]["vat_status"], "UNKNOWN")
        self.assertIsNone(obs_q1["observations"]["list_price_minor"])
        self.assertEqual(obs_q1["artifact_raw_sha256"], qwen_artifact_sha)
        self.assertNotEqual(obs_q1["artifact_raw_sha256"], obs_q1["canonical_record_sha256"])

    def test_starting_price_and_unknown_basis_never_promote_to_list_price(self) -> None:
        payload = {
            "manufacturer": "ExampleBrand",
            "model_family": "Compact",
            "generation": "G1",
            "trim": "Base",
            "market": "AT",
            "powertrain": {"type": "petrol", "peak_power_kw": 85},
            "masses": {"curb_mass_kg": 1250},
            "price": {"amount": 21990, "price_type": "starting_from", "currency": "EUR"},
            "provenance": {"sources": [{"source_id": "S1", "url": "https://example.invalid/p"}], "field_provenance": {"price": {"source_id": "S1"}}},
            "conflicts": [],
            "unresolved_fields": ["price.vat_status"],
        }
        obs = normalize_motor_atlas_payload(payload)["observations"][0]
        self.assertEqual(obs["observations"]["price_class"], "STARTING_FROM")
        self.assertIsNone(obs["observations"]["list_price_minor"])
        self.assertEqual(obs["observations"]["starting_price_minor"], 2199000)
        self.assertEqual(obs["observations"]["vat_status"], "UNKNOWN")
        self.assertEqual(obs["observations"]["masses"]["curb_mass_basis"], "UNKNOWN")
        self.assertIsNone(obs["artifact_raw_sha256"])

    def test_rejects_duplicate_keys_verified_binding_and_protected_writes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dup = Path(tmp) / "dup.json"
            dup.write_text('[{"task": "MOTOR-ATLAS-MISTRAL", "task": "X"}]', encoding="utf-8")
            with self.assertRaisesRegex(MotorAtlasNormalizerError, "Duplicate JSON object key"):
                read_bounded_json(dup)

            out_file = Path(tmp) / "out.json"
            rc = main(["--input", str(MISTRAL_FIX), str(QWEN_FIX), "--out", str(out_file)])
            self.assertEqual(rc, 0)
            bundle = json.loads(out_file.read_text(encoding="utf-8"))
            self.assertEqual(bundle["record_count"], 3)
            self.assertTrue(all(o["artifact_raw_sha256"] for o in bundle["observations"]))
            with self.assertRaisesRegex(MotorAtlasNormalizerError, "overwrite"):
                main(["--input", str(MISTRAL_FIX), "--out", str(out_file)])

        with self.assertRaisesRegex(MotorAtlasNormalizerError, "VERIFIED_RETRIEVAL_AVAILABLE"):
            normalize_motor_atlas_payload(json.loads(QWEN_FIX.read_text(encoding="utf-8")), verified_binding=True)

        with self.assertRaisesRegex(MotorAtlasNormalizerError, "protected directory"):
            guard_safe_path(ROOT / "catalog" / "variants" / "x.json", is_output=True)
        with self.assertRaisesRegex(MotorAtlasNormalizerError, "protected directory"):
            guard_safe_path(ROOT / "staging" / "x.json", is_output=True)


if __name__ == "__main__":
    unittest.main()
