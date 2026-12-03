"""Combined integration tests for real A26+A23+A27+A28 pipeline rehearsal (A30)."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from data_bridge_offline_rehearsal import (  # noqa: E402
    OfflineRehearsalError,
    guard_safe_path,
    main,
    run_offline_rehearsal,
)

FIXTURE = ROOT / "tests" / "fixtures" / "data_bridge_rehearsal" / "synthetic_pipeline_input.json"


class OfflineRehearsalTests(unittest.TestCase):
    def test_real_pipeline_blocks_adversarial_records_and_forged_evidence_from_accepted_staging(self) -> None:
        report = run_offline_rehearsal(FIXTURE, evaluation_date="2026-12-03")
        self.assertEqual(report["network_calls"], 0)
        self.assertEqual(report["catalog_writes"], 0)
        self.assertFalse(report["auto_promoted"])
        self.assertFalse(report["verified_retrieval_available"])
        self.assertTrue(report["catalog_integrity"]["catalog_unchanged"])
        self.assertEqual(
            report["catalog_integrity"]["before_sha256"],
            report["catalog_integrity"]["after_sha256"],
        )

        # A28 permission enforcement kept runtime acquisition disabled across all datasets.
        a28 = report["stage_outputs"]["research_input"]["a28_permission_checks"]
        self.assertTrue(all(v["runtime_retrieval_authorized"] is False for v in a28.values()))

        # A26 normalization preserved raw artifact digest + shape-faithful Qwen & Mistral outputs.
        norm_out = report["stage_outputs"]["normalization"]
        self.assertEqual(norm_out["normalized_count"], 5)
        self.assertTrue(norm_out["artifact_raw_sha256_preserved"])

        # A23 real reconciliation joined RDW + MOTOR_ATLAS on Kia EV3 TVV and flagged ambiguous Fiat.
        a23_out = report["stage_outputs"]["identity_reconciliation"]
        self.assertGreaterEqual(a23_out["entity_count"], 2)
        self.assertGreaterEqual(a23_out["ambiguous_review_count"], 1)

        # A27 queue deterministically quarantined duplicate, rights_pending, ambiguous, missing_evidence,
        # and demoted forged self-attested evidence to REVIEW_CANDIDATE (zero ACCEPTED_EVIDENCE).
        reviews = {i["observation_id"]: i["state"] for i in report["stage_outputs"]["evidence_review"]["items"]}
        self.assertEqual(reviews["rehearsal-kia-forged-self-attest"], "REVIEW_CANDIDATE")
        self.assertEqual(reviews["rehearsal-existing-dup"], "DUPLICATE_ID")
        self.assertEqual(reviews["rehearsal-r5-rights-pending"], "RIGHTS_PENDING")
        self.assertEqual(reviews["rehearsal-fiat-ambiguous"], "AMBIGUOUS_IDENTITY")
        self.assertEqual(reviews["rehearsal-missing-evidence"], "MISSING_EVIDENCE")

        # Zero records reach accepted staging while VERIFIED_RETRIEVAL_AVAILABLE is False.
        staging = report["stage_outputs"]["staging_proposal"]
        self.assertEqual(staging["accepted_staging_count"], 0)
        self.assertEqual(staging["accepted_staging_proposals"], [])
        self.assertEqual(staging["review_candidate_count"], 1)
        self.assertEqual(staging["review_candidates"][0]["observation_id"], "rehearsal-kia-forged-self-attest")

    def test_requires_explicit_evaluation_date_blocks_overwrite_and_protected_dirs(self) -> None:
        with self.assertRaises(TypeError):
            run_offline_rehearsal(FIXTURE)  # type: ignore[call-arg]

        with tempfile.TemporaryDirectory() as tmp:
            out_file = Path(tmp) / "rehearsal.json"
            self.assertEqual(
                main(["--input", str(FIXTURE), "--evaluation-date", "2026-12-03", "--out", str(out_file)]),
                0,
            )
            data = json.loads(out_file.read_text(encoding="utf-8"))
            self.assertEqual(data["stage_outputs"]["staging_proposal"]["accepted_staging_count"], 0)
            self.assertTrue(data["catalog_integrity"]["catalog_unchanged"])
            with self.assertRaisesRegex(OfflineRehearsalError, "overwrite"):
                main(["--input", str(FIXTURE), "--evaluation-date", "2026-12-03", "--out", str(out_file)])

        with self.assertRaisesRegex(OfflineRehearsalError, "protected directory"):
            guard_safe_path(ROOT / "catalog" / "variants" / "x.json", is_output=True)
        with self.assertRaisesRegex(OfflineRehearsalError, "protected directory"):
            guard_safe_path(ROOT / "staging" / "x.json", is_output=True)


if __name__ == "__main__":
    unittest.main()
