"""Adversarial tests for multi-state research acceptance queue (A27)."""
from __future__ import annotations

import copy
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import catalog_quality  # noqa: E402
from research_acceptance_queue import (  # noqa: E402
    STATES,
    AcceptanceQueueError,
    evaluate_queue,
    guard_safe_path,
    main,
    read_bounded_json,
)

FIXTURE = ROOT / "tests" / "fixtures" / "research_acceptance_queue" / "sample_queue_inputs.json"


def _canon_digest(rec: dict) -> str:
    return hashlib.sha256(json.dumps(rec, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")).hexdigest()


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
        self.assertEqual(by_id["q-candidate-07"], "REVIEW_CANDIDATE")

        self.assertTrue(all(item["auto_promote"] is False for item in report["items"]))
        self.assertIn("REVIEW_CANDIDATE", STATES)

    def test_claude_hold_regressions_duplicates_strict_authority_and_malformed_tech(self) -> None:
        payload = json.loads(FIXTURE.read_text(encoding="utf-8"))
        candidate = copy.deepcopy(payload["observations"][-1])

        # 1a. Case/whitespace duplicate IDs "A1" vs "a1" -> both DUPLICATE_ID
        r_a1 = copy.deepcopy(candidate)
        r_a1["observation_id"] = "A1"
        r_a1["observations"]["list_price_minor"] = 4159000
        r_a2 = copy.deepcopy(candidate)
        r_a2["observation_id"] = "a1"
        r_a2["observations"]["list_price_minor"] = 4199000
        res_case = evaluate_queue([r_a1, r_a2])
        self.assertEqual([i["state"] for i in res_case["items"]], ["DUPLICATE_ID", "DUPLICATE_ID"])

        # 1b. Normalized existing_ids={" a"} catches "a" -> DUPLICATE_ID
        r_trim = copy.deepcopy(candidate)
        r_trim["observation_id"] = "a"
        res_exist = evaluate_queue([r_trim], existing_ids={" a"})
        self.assertEqual(res_exist["items"][0]["state"], "DUPLICATE_ID")

        # 1c. Identical content under different IDs "x" and "y" -> DUPLICATE_ID
        r_x = copy.deepcopy(candidate)
        r_x["observation_id"] = "x"
        r_y = copy.deepcopy(candidate)
        r_y["observation_id"] = "y"
        res_content = evaluate_queue([r_x, r_y])
        self.assertEqual([i["state"] for i in res_content["items"]], ["DUPLICATE_ID", "DUPLICATE_ID"])

        # 2. Malformed technical value system_power_kw="abc" -> SCHEMA_INVALID without crashing batch
        bad_tech = copy.deepcopy(candidate)
        bad_tech["observation_id"] = "bad-tech"
        bad_tech["observations"]["system_power_kw"] = "abc"
        res_bad = evaluate_queue([bad_tech, candidate])
        self.assertEqual([i["state"] for i in res_bad["items"]], ["SCHEMA_INVALID", "REVIEW_CANDIDATE"])

        # 3. Strict gate + verifier checks even when gate is patched True
        digest = _canon_digest(candidate)
        valid_receipt = {
            "receipt_id": "rcpt-001",
            "observation_id": candidate["observation_id"],
            "canonical_record_sha256": digest,
        }
        wrong_id_receipt = {
            "receipt_id": "rcpt-wrong",
            "observation_id": "other-id",
            "canonical_record_sha256": digest,
        }
        with mock.patch.dict(catalog_quality.GATES, {"VERIFIED_RETRIEVAL_AVAILABLE": True}):
            # Truthy string "no" and integer 1 MUST NOT accept!
            for bad_ret in ("no", 1):
                res_truthy = evaluate_queue(
                    [candidate],
                    trusted_receipts={candidate["observation_id"]: valid_receipt},
                    authority_verifier=lambda _oid, _sha, _b, ret=bad_ret: ret,  # type: ignore[arg-type,return-value]
                )
                self.assertEqual(res_truthy["items"][0]["state"], "REVIEW_CANDIDATE")

            # Verifier exception must fail closed without crashing batch
            def _boom(_oid: str, _sha: str, _b: dict) -> bool:
                raise RuntimeError("verifier unavailable")

            res_exc = evaluate_queue(
                [candidate],
                trusted_receipts={candidate["observation_id"]: valid_receipt},
                authority_verifier=_boom,
            )
            self.assertEqual(res_exc["items"][0]["state"], "REVIEW_CANDIDATE")

            # Receipt bound to another obs_id must be refused
            res_mismatch = evaluate_queue(
                [candidate],
                trusted_receipts={candidate["observation_id"]: wrong_id_receipt},
                authority_verifier=lambda _oid, _sha, _b: True,
            )
            self.assertEqual(res_mismatch["items"][0]["state"], "REVIEW_CANDIDATE")

            # Valid strict True verifier accepts only when receipt matches & isn't reused
            other = copy.deepcopy(candidate)
            other["observation_id"] = "q-other-08"
            other["identity"]["trim"] = "GT-Line"
            other["observations"]["list_price_minor"] = 4499000
            res_reuse = evaluate_queue(
                [candidate, other],
                trusted_receipts={
                    candidate["observation_id"]: valid_receipt,
                    "q-other-08": copy.deepcopy(valid_receipt),
                },
                authority_verifier=lambda _oid, _sha, _b: True,
            )
            self.assertEqual(res_reuse["items"][0]["state"], "ACCEPTED_EVIDENCE")
            self.assertEqual(res_reuse["items"][1]["state"], "REVIEW_CANDIDATE")

    def test_technical_conflicts_and_price_dimension_separation(self) -> None:
        base_ident = {"make": "Renault", "model": "5", "generation": "MY26", "trim": "Techno", "model_year": 2026, "powertrain": "bev"}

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

        price_collide = copy.deepcopy(non_colliding)
        price_collide[1]["observations"] = {"list_price_minor": 3249000, "price_class": "EXACT", "currency": "EUR", "vat_status": "incl_vat"}
        price_collide[1]["dates"] = {"price_date": "2026-11-01"}
        res_pconf = evaluate_queue(price_collide)
        self.assertEqual([i["state"] for i in res_pconf["items"]], ["CONFLICTING_OBSERVATIONS", "CONFLICTING_OBSERVATIONS"])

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

        dup_report = evaluate_queue([candidate], existing_ids={"q-candidate-07"})
        self.assertEqual(dup_report["items"][0]["state"], "DUPLICATE_ID")

        forged_report = evaluate_queue(
            [candidate],
            trusted_receipts={"q-candidate-07": {"signed": "forged"}},
            authority_verifier=lambda _oid, _sha, _b: True,
        )
        self.assertEqual(forged_report["items"][0]["state"], "REVIEW_CANDIDATE")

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
