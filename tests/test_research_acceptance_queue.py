"""Adversarial tests for multi-state research acceptance queue (A27)."""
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

from research_acceptance_queue import (  # noqa: E402
    STATES,
    AcceptanceQueueError,
    evaluate_queue,
    guard_safe_path,
    main,
    read_bounded_json,
)

FIXTURE = ROOT / "tests" / "fixtures" / "research_acceptance_queue" / "sample_queue_inputs.json"


class ResearchAcceptanceQueueTests(unittest.TestCase):
    def test_self_attested_rights_and_forged_receipts_stop_at_review_candidate(self) -> None:
        payload, _ = read_bounded_json(FIXTURE)
        report = evaluate_queue(payload["observations"])
        self.assertEqual(report["network_calls"], 0)
        self.assertEqual(report["catalog_writes"], 0)
        self.assertFalse(report["auto_promote"])
        self.assertEqual(report["state_counts"]["ACCEPTED_EVIDENCE"], 0)

        by_id = {item["observation_id"]: item["state"] for item in report["items"]}
        self.assertEqual(by_id["q-invalid-01"], "SCHEMA_INVALID")
        self.assertEqual(by_id["q-dup-02"], "DUPLICATE_ID")
        self.assertEqual(by_id["q-ambig-03"], "AMBIGUOUS_IDENTITY")
        self.assertEqual(by_id["q-missing-evid-04"], "MISSING_EVIDENCE")
        self.assertEqual(by_id["q-conflict-05"], "CONFLICTING_OBSERVATIONS")
        self.assertEqual(by_id["q-rights-06"], "RIGHTS_PENDING")
        # Even with owner_reviewed=True + forged inline receipts, never ACCEPTED_EVIDENCE offline.
        self.assertEqual(by_id["q-candidate-07"], "REVIEW_CANDIDATE")

        self.assertTrue(all(item["auto_promote"] is False for item in report["items"]))
        self.assertIn("REVIEW_CANDIDATE", STATES)

    def test_technical_conflicts_and_price_dimension_separation(self) -> None:
        base_ident = {"make": "Renault", "model": "5", "generation": "MY26", "trim": "Techno", "model_year": 2026, "powertrain": "bev"}

        # Different price_class (EXACT vs STARTING_FROM) & different price_date must NOT conflict!
        non_colliding = [
            {
                "observation_id": "r5-exact",
                "market": "DE",
                "identity": copy.deepcopy(base_ident),
                "observations": {"list_price_minor": 3149000, "price_class": "EXACT", "currency": "EUR", "vat_status": "incl_vat"},
                "dates": {"price_date": "2026-11-01"},
                "sources": [{"source_id": "S1", "url": "https://example.invalid/s1"}],
                "field_provenance": {"price": {"source_id": "S1", "locator": "p1"}},
                "rights": {"rights_status": "CLEARED_OWNER_APPROVED", "owner_reviewed": True},
            },
            {
                "observation_id": "r5-starting-prev-month",
                "market": "DE",
                "identity": copy.deepcopy(base_ident),
                "observations": {"starting_price_minor": 2949000, "price_class": "STARTING_FROM", "currency": "EUR", "vat_status": "incl_vat"},
                "dates": {"price_date": "2026-10-01"},
                "sources": [{"source_id": "S2", "url": "https://example.invalid/s2"}],
                "field_provenance": {"price": {"source_id": "S2", "locator": "p1"}},
                "rights": {"rights_status": "CLEARED_OWNER_APPROVED", "owner_reviewed": True},
            },
        ]
        res_ok = evaluate_queue(non_colliding)
        self.assertEqual([i["state"] for i in res_ok["items"]], ["REVIEW_CANDIDATE", "REVIEW_CANDIDATE"])

        # Same exact price bucket with differing amounts MUST conflict!
        price_collide = copy.deepcopy(non_colliding)
        price_collide[1]["observations"] = {"list_price_minor": 3249000, "price_class": "EXACT", "currency": "EUR", "vat_status": "incl_vat"}
        price_collide[1]["dates"] = {"price_date": "2026-11-01"}
        res_pconf = evaluate_queue(price_collide)
        self.assertEqual([i["state"] for i in res_pconf["items"]], ["CONFLICTING_OBSERVATIONS", "CONFLICTING_OBSERVATIONS"])

        # Technical metric disagreement on same identity & market MUST conflict!
        tech_collide = copy.deepcopy(non_colliding)
        tech_collide[0]["observations"]["continuous_power_30min_kw"] = 78.0
        tech_collide[0]["field_provenance"]["continuous_power_30min_kw"] = {"source_id": "S1", "locator": "p3"}
        tech_collide[1]["observations"]["continuous_power_30min_kw"] = 82.0
        tech_collide[1]["field_provenance"]["continuous_power_30min_kw"] = {"source_id": "S2", "locator": "p3"}
        res_tconf = evaluate_queue(tech_collide)
        self.assertEqual([i["state"] for i in res_tconf["items"]], ["CONFLICTING_OBSERVATIONS", "CONFLICTING_OBSERVATIONS"])

    def test_forged_authority_receipt_cannot_unlock_accepted_evidence_and_guards(self) -> None:
        payload = json.loads(FIXTURE.read_text(encoding="utf-8"))
        candidate = copy.deepcopy(payload["observations"][-1])

        # Duplicate against existing_ids
        dup_report = evaluate_queue([candidate], existing_ids={"q-candidate-07"})
        self.assertEqual(dup_report["items"][0]["state"], "DUPLICATE_ID")

        # Even passing a trusted_receipts dict + verifier fails while VERIFIED_RETRIEVAL_AVAILABLE is False.
        forged_report = evaluate_queue(
            [candidate],
            trusted_receipts={"q-candidate-07": {"signed": "forged"}},
            authority_verifier=lambda _oid, _sha, _b: True,
        )
        self.assertEqual(forged_report["items"][0]["state"], "REVIEW_CANDIDATE")

        # Missing field_provenance for a newly populated technical field forces MISSING_EVIDENCE.
        missing_fp = copy.deepcopy(candidate)
        missing_fp["observations"]["peak_power_kw"] = 150.0
        self.assertEqual(evaluate_queue([missing_fp])["items"][0]["state"], "MISSING_EVIDENCE")

        with tempfile.TemporaryDirectory() as tmp:
            out_file = Path(tmp) / "queue.json"
            self.assertEqual(main(["--input", str(FIXTURE), "--out", str(out_file)]), 0)
            with self.assertRaisesRegex(AcceptanceQueueError, "overwrite"):
                main(["--input", str(FIXTURE), "--out", str(out_file)])

        with self.assertRaisesRegex(AcceptanceQueueError, "protected directory"):
            guard_safe_path(ROOT / "catalog" / "variants" / "x.json", is_output=True)


if __name__ == "__main__":
    unittest.main()
