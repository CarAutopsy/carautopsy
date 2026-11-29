"""Offline Phase 4 and acquisition-gate evidence tests (stdlib unittest only)."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from acquisition_gate import AcquisitionGateError, assert_execution_ready, source_host
from phase4_offline_demonstration import run_demonstration

ROOT = Path(__file__).resolve().parents[1]


def _load(relative: str) -> dict:
    return json.loads((ROOT / relative).read_text(encoding="utf-8"))


class Phase4OfflineTests(unittest.TestCase):
    def test_demonstration_is_zero_spend_and_isolated(self) -> None:
        report = run_demonstration()
        self.assertEqual(report["status"], "OFFLINE_ONLY")
        self.assertEqual(report["activation"], "FORBIDDEN")
        self.assertEqual(report["network_calls"], 0)
        self.assertEqual(report["provider_calls"], 0)
        self.assertEqual(report["spend_units"], 0)
        self.assertFalse(report["publication"])
        self.assertEqual(report["isolation"]["leaked_secret_keys"], [])
        self.assertEqual(report["isolation"]["subprocess_exit_code"], 0)
        self.assertEqual(report["isolation"]["subprocess_stdout"], "offline-ok")
        self.assertFalse(report["isolation"]["timed_out"])

    def test_quota_and_recovery_controls(self) -> None:
        report = run_demonstration()
        self.assertTrue(report["quota"]["nonzero_spend_refused"])
        self.assertEqual(report["quota"]["max_spend_units"], 0)
        self.assertEqual(report["quota"]["max_provider_calls"], 0)
        self.assertTrue(report["recovery"]["outcome_replay_identical"])
        self.assertTrue(report["recovery"]["ledger_counters_unchanged_on_replay"])
        self.assertEqual(report["recovery"]["unknown_failure_class"], "manual_review_required")
        self.assertEqual(report["publication_boundary"]["requires_owner_approval"], True)
        self.assertEqual(report["publication_boundary"]["publication_enabled"], False)

    def test_demonstration_is_deterministic(self) -> None:
        self.assertEqual(run_demonstration(), run_demonstration())


class AcquisitionGateTests(unittest.TestCase):
    def test_gate_manifests_are_disarmed(self) -> None:
        gate = _load("data/research/first_wave_execution_gate_20261129.json")
        self.assertEqual(gate["status"], "DISARMED")
        self.assertEqual(gate["activation"], "FORBIDDEN")
        self.assertEqual(gate["network_calls"], 0)
        for manifest in gate["approvals"]:
            self.assertEqual(manifest["owner_status"], "PENDING_OWNER_APPROVAL")
            self.assertEqual(manifest["licence_status"], "PENDING_OWNER_REVIEW")
            self.assertFalse(manifest["credentials"])

    def test_gate_refuses_unapproved_sources(self) -> None:
        plan = _load("data/research/first_wave_acquisition_plan_20261129.json")
        with self.assertRaises(AcquisitionGateError):
            assert_execution_ready(plan, approvals={}, approved_hosts=[])

    def test_gate_requires_exact_host_url_and_licence(self) -> None:
        url = "https://www.example.org/model"
        items = [{
            "model": f"m{i}", "source_id": "s1", "official_source_references": [url],
        } for i in range(30)]
        plan = {"activation": "FORBIDDEN", "network_calls": 0, "items": items}
        good = {"s1": {"approved_host": "www.example.org", "approved_url": url,
                       "licence_status": "REVIEWED"}}
        summary = assert_execution_ready(plan, approvals=good, approved_hosts=["www.example.org"])
        self.assertEqual(summary["status"], "READY_FOR_CONTROLLED_EXECUTION")
        self.assertEqual(summary["network_calls"], 0)
        self.assertFalse(summary["source_activation"])
        self.assertEqual(len(summary["models"]), 30)
        self.assertEqual(source_host(url), "www.example.org")
        bad_variants = (
            {"s1": {**good["s1"], "approved_url": "https://www.example.org/other"}},
            {"s1": {**good["s1"], "licence_status": "PENDING_OWNER_REVIEW"}},
        )
        for approvals in bad_variants:
            with self.subTest(approvals=approvals):
                with self.assertRaises(AcquisitionGateError):
                    assert_execution_ready(plan, approvals=approvals, approved_hosts=["www.example.org"])
        with self.assertRaises(AcquisitionGateError):
            assert_execution_ready(plan, approvals=good, approved_hosts=[])


if __name__ == "__main__":
    unittest.main()
