"""Combined integration tests for real A26+A23+A27+A28 pipeline rehearsal (A30)."""
from __future__ import annotations

import copy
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
    _adapt_a26_to_a23_record,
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

        # A23 reconciled regulatory records while keeping unauthenticated research quarantined out.
        a23_out = report["stage_outputs"]["identity_reconciliation"]
        self.assertEqual(a23_out["entity_count"], 2)
        self.assertEqual(a23_out["ambiguous_review_count"], 1)
        self.assertEqual(len(a23_out["excluded_from_a23"]), 5)

        # A26 sanitized rights_status='RESEARCH_ONLY_UNVERIFIED' was NOT overwritten by raw caller rights;
        # so even forged owner_reviewed=True stays blocked at RIGHTS_PENDING / non-accepted.
        reviews = {i["observation_id"]: i["state"] for i in report["stage_outputs"]["evidence_review"]["items"]}
        self.assertEqual(reviews["rehearsal-kia-forged-self-attest"], "RIGHTS_PENDING")
        self.assertEqual(reviews["rehearsal-existing-dup"], "DUPLICATE_ID")
        self.assertEqual(reviews["rehearsal-r5-rights-pending"], "RIGHTS_PENDING")
        self.assertEqual(reviews["rehearsal-fiat-ambiguous"], "AMBIGUOUS_IDENTITY")
        self.assertEqual(reviews["rehearsal-missing-evidence"], "MISSING_EVIDENCE")

        staging = report["stage_outputs"]["staging_proposal"]
        self.assertEqual(staging["accepted_staging_count"], 0)
        self.assertEqual(staging["accepted_staging_proposals"], [])

    def test_claude_hold_adapter_self_attestation_and_existing_ids_type_guard(self) -> None:
        # Adapter must NEVER emit evidence_status='accepted' or review_status='owner_reviewed' from caller flag
        forged_obs = {
            "observation_id": "forged-obs-1",
            "market": "DE",
            "canonical_record_sha256": "abc123",
            "field_provenance": {"price": {"source_id": "S1", "locator": "p1"}},
            "rights": {"rights_status": "CLEARED_OWNER_APPROVED"},
            "raw_payload": {"rights": {"owner_reviewed": True}},
            "identity": {"make": "Kia", "model": "EV3", "powertrain": "bev"},
            "observations": {"list_price_minor": 4159000, "price": {"currency": "EUR"}},
        }
        self.assertIsNone(_adapt_a26_to_a23_record(forged_obs))

        # existing_ids: "abc" string confusion must fail closed
        base_fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as tmp:
            bad_path = Path(tmp) / "bad_existing_ids.json"
            bad_data = copy.deepcopy(base_fixture)
            bad_data["existing_ids"] = "abc"
            bad_path.write_text(json.dumps(bad_data), encoding="utf-8")
            with self.assertRaisesRegex(OfflineRehearsalError, "existing_ids must be a list of strings"):
                run_offline_rehearsal(bad_path, evaluation_date="2026-12-03")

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
