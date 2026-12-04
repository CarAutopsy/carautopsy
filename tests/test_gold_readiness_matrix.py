"""Tests verifying A29 GOLD readiness matrix bindings, staleness, and status separation."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from gold_readiness_matrix import (  # noqa: E402
    DEFAULT_JSON_OUT,
    DEFAULT_MD_OUT,
    DYNAMIC_STATUSES,
    EXPECTED_GOLD_MANIFEST_SHA256,
    GOLD_MANIFEST_REL,
    SNAPSHOT_CLAIMED_STATUSES,
    ReadinessMatrixError,
    build_readiness_matrix,
)

AT_TAXES_LF_SHA256 = "2e8d0a24ed31294132f5d0adfb572af677435fb53f334dc2c8acd2c53d7cf27c"


class GoldReadinessMatrixTests(unittest.TestCase):
    def test_committed_artifacts_match_generator_and_preserve_bindings(self) -> None:
        generated = build_readiness_matrix(evaluation_date="2026-12-03")
        committed = json.loads(DEFAULT_JSON_OUT.read_text(encoding="utf-8"))
        self.assertTrue(DEFAULT_MD_OUT.is_file())
        self.assertEqual(committed["tax_pack_bindings"]["AT"]["sha256"], AT_TAXES_LF_SHA256)
        self.assertEqual(generated["tax_pack_bindings"]["AT"]["sha256"], AT_TAXES_LF_SHA256)

        manifest_on_disk = (ROOT / GOLD_MANIFEST_REL).is_file()
        if not manifest_on_disk:
            self.assertEqual(committed, generated)
        else:
            self.assertEqual(generated["manifest_binding"]["binding_status"], "VERIFIED")
            self.assertTrue(generated["manifest_binding"]["digest_matches"])
            with tempfile.TemporaryDirectory() as tmp:
                absent_generated = build_readiness_matrix(
                    evaluation_date="2026-12-03",
                    gold_manifest_path=Path(tmp) / "absent-manifest.json",
                )
                self.assertEqual(committed, absent_generated)

        self.assertEqual(len(committed["entries"]), 12)
        self.assertFalse(committed["gates"]["VERIFIED_RETRIEVAL_AVAILABLE"])
        self.assertEqual(committed["manifest_binding"]["expected_sha256"], EXPECTED_GOLD_MANIFEST_SHA256)
        self.assertEqual(committed["tax_pack_bindings"]["AT"]["version"], "1.2.0-draft")
        self.assertEqual(committed["tax_pack_bindings"]["AT"]["status"], "draft")
        self.assertEqual(committed["tax_pack_bindings"]["DE"]["status"], "draft")
        self.assertEqual(committed["tax_pack_bindings"]["DE"]["version"], "0.1.0-draft")

        for row in committed["entries"]:
            for axis in ("technical", "price", "tax"):
                self.assertIn(row["snapshot_claimed_readiness"][axis], SNAPSHOT_CLAIMED_STATUSES)
                self.assertIn(row["dynamically_verified_readiness"][axis], DYNAMIC_STATUSES)
                self.assertNotEqual(row["dynamically_verified_readiness"][axis], "VERIFIED_READY")
            self.assertEqual(row["publication_readiness"], "BLOCKED")

        for row in generated["entries"]:
            self.assertEqual(row["publication_readiness"], "BLOCKED")

        by_key = {(r["variant_id"], r["market"]): r for r in committed["entries"]}
        self.assertEqual(by_key[("kia.ev3.my27.air-long-range-fwd", "DE")]["snapshot_claimed_readiness"]["tax"], "READY")
        self.assertEqual(
            by_key[("kia.ev3.my27.air-long-range-fwd", "DE")]["dynamically_verified_readiness"]["tax"],
            "BLOCKED_TAX_PACK_DRAFT",
        )
        self.assertEqual(by_key[("kia.ev3.my27.air-long-range-fwd", "AT")]["dynamically_verified_readiness"]["tax"], "BLOCKED")
        self.assertEqual(by_key[("vw.tiguan.2026.tdi-150", "AT")]["dynamically_verified_readiness"]["tax"], "BLOCKED_TAX_PACK_DRAFT")

    def test_detects_stale_evidence_tampered_manifest_digest_crlf_invariance_and_bad_dates(self) -> None:
        with self.assertRaises(TypeError):
            build_readiness_matrix()  # type: ignore[call-arg]
        with self.assertRaisesRegex(ReadinessMatrixError, "impossible calendar date"):
            build_readiness_matrix(evaluation_date="2026-02-30")

        stale_matrix = build_readiness_matrix(evaluation_date="2027-06-01")
        self.assertGreater(stale_matrix["summary_counts"]["stale_row_count"], 0)
        kia_de = next(
            r for r in stale_matrix["entries"] if r["variant_id"] == "kia.ev3.my27.air-long-range-fwd" and r["market"] == "DE"
        )
        self.assertTrue(kia_de["staleness"]["is_stale"])
        self.assertEqual(kia_de["dynamically_verified_readiness"]["technical"], "STALE")
        self.assertEqual(kia_de["dynamically_verified_readiness"]["price"], "STALE")
        self.assertEqual(kia_de["publication_readiness"], "BLOCKED")

        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            lf_manifest = tmp_dir / "lf.json"
            crlf_manifest = tmp_dir / "crlf.json"
            lf_manifest.write_bytes(b'{"a": 1,\n"b": 2}\n')
            crlf_manifest.write_bytes(b'{"a": 1,\r\n"b": 2}\r\n')
            m_lf = build_readiness_matrix(evaluation_date="2026-12-03", gold_manifest_path=lf_manifest)
            m_crlf = build_readiness_matrix(evaluation_date="2026-12-03", gold_manifest_path=crlf_manifest)
            self.assertEqual(m_lf["manifest_binding"]["actual_sha256"], m_crlf["manifest_binding"]["actual_sha256"])

            bad_manifest = tmp_dir / "tampered.json"
            bad_manifest.write_text('{"tampered": true}', encoding="utf-8")
            tampered = build_readiness_matrix(evaluation_date="2026-12-03", gold_manifest_path=bad_manifest)
            self.assertEqual(tampered["manifest_binding"]["binding_status"], "DIGEST_MISMATCH")
            for row in tampered["entries"]:
                for axis in ("technical", "price", "tax"):
                    self.assertEqual(row["dynamically_verified_readiness"][axis], "BLOCKED")


if __name__ == "__main__":
    unittest.main()
