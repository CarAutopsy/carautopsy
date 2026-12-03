"""Tests for the A30 end-to-end offline DATA BRIDGE pipeline rehearsal."""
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
    def test_executes_all_five_stages_without_catalog_mutation(self) -> None:
        report = run_offline_rehearsal(FIXTURE)
        self.assertEqual(report["network_calls"], 0)
        self.assertEqual(report["catalog_writes"], 0)
        self.assertFalse(report["auto_promoted"])
        self.assertFalse(report["verified_retrieval_available"])
        self.assertEqual(
            report["stages_executed"],
            [
                "research_input",
                "normalization",
                "identity_reconciliation",
                "evidence_review",
                "staging_proposal",
            ],
        )
        self.assertTrue(report["catalog_integrity"]["catalog_unchanged"])
        self.assertEqual(
            report["catalog_integrity"]["before_sha256"],
            report["catalog_integrity"]["after_sha256"],
        )

        reviews = {r["observation_id"]: r["review_state"] for r in report["stage_outputs"]["evidence_review"]["reviews"]}
        self.assertEqual(reviews["rehearsal-kia-ev3-de"], "ACCEPTED_EVIDENCE")
        self.assertEqual(reviews["rehearsal-r5-rights-pending"], "RIGHTS_PENDING")
        self.assertEqual(reviews["rehearsal-fiat-ambiguous"], "AMBIGUOUS_IDENTITY")

        proposals = report["stage_outputs"]["staging_proposal"]["proposals"]
        self.assertEqual(len(proposals), 1)
        self.assertEqual(proposals[0]["proposal_id"], "staging-prop-rehearsal-kia-ev3-de")
        self.assertIsNone(proposals[0]["at_eigengewicht_kg"])

    def test_cli_blocks_overwrite_and_protected_dirs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_file = Path(tmp) / "rehearsal.json"
            self.assertEqual(main(["--input", str(FIXTURE), "--out", str(out_file)]), 0)
            data = json.loads(out_file.read_text(encoding="utf-8"))
            self.assertTrue(data["catalog_integrity"]["catalog_unchanged"])
            with self.assertRaisesRegex(OfflineRehearsalError, "overwrite"):
                main(["--input", str(FIXTURE), "--out", str(out_file)])

        with self.assertRaisesRegex(OfflineRehearsalError, "protected directory"):
            guard_safe_path(ROOT / "catalog" / "variants" / "x.json", is_output=True)
        with self.assertRaisesRegex(OfflineRehearsalError, "protected directory"):
            guard_safe_path(ROOT / "staging" / "x.json", is_output=True)


if __name__ == "__main__":
    unittest.main()
