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
    def test_normalizes_mistral_and_qwen_preserving_raw_provenance_and_rights(self) -> None:
        mistral_raw, _ = read_bounded_json(MISTRAL_FIX)
        qwen_raw, _ = read_bounded_json(QWEN_FIX)

        res_m = normalize_motor_atlas_payload(mistral_raw)
        res_q = normalize_motor_atlas_payload(qwen_raw)

        for res, fmt, expected_mkt in ((res_m, "mistral", "DE"), (res_q, "qwen", "AT")):
            self.assertEqual(res["contract"], CONTRACT_NAME)
            self.assertEqual(res["network_calls"], 0)
            self.assertEqual(res["catalog_writes"], 0)
            obs = res["observations"][0]
            self.assertEqual(obs["source_format"], fmt)
            self.assertEqual(obs["market"], expected_mkt)
            self.assertIsNone(obs["observations"]["own_weight_kg"])
            self.assertFalse(obs["evidence_gate"]["can_promote"])
            self.assertEqual(obs["evidence_gate"]["evidence_class"], "UNVERIFIED_RESEARCH_OBSERVATION")
            self.assertFalse(obs["rights"]["redistribution_allowed"])
            self.assertTrue(obs["field_provenance"])
            self.assertTrue(obs["dates"]["retrieved_at"])
            self.assertEqual(len(obs["raw_payload_sha256"]), 64)
            self.assertIsInstance(obs["raw_payload"], dict)

        # Self-attested "official" confidence must NOT promote.
        self.assertEqual(res_m["observations"][0]["rights"]["declared_confidence_ignored"], "official")
        self.assertEqual(res_q["observations"][0]["observations"]["list_price_minor"], 3269000)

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
            self.assertEqual(bundle["record_count"], 2)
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
