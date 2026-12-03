"""Deterministic tests for the 7-state research acceptance queue (A27)."""
from __future__ import annotations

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
    def test_assigns_all_seven_deterministic_states_with_zero_auto_promotion(self) -> None:
        payload, _ = read_bounded_json(FIXTURE)
        report = evaluate_queue(payload["observations"])
        self.assertEqual(report["network_calls"], 0)
        self.assertEqual(report["catalog_writes"], 0)
        self.assertFalse(report["auto_promote"])

        by_id = {item["observation_id"]: item["state"] for item in report["items"]}
        self.assertEqual(by_id["q-invalid-01"], "SCHEMA_INVALID")
        self.assertEqual(by_id["q-dup-02"], "DUPLICATE_ID")
        self.assertEqual(by_id["q-ambig-03"], "AMBIGUOUS_IDENTITY")
        self.assertEqual(by_id["q-missing-evid-04"], "MISSING_EVIDENCE")
        self.assertEqual(by_id["q-conflict-05"], "CONFLICTING_OBSERVATIONS")
        self.assertEqual(by_id["q-rights-06"], "RIGHTS_PENDING")
        self.assertEqual(by_id["q-accepted-07"], "ACCEPTED_EVIDENCE")

        for s in STATES:
            self.assertGreaterEqual(report["state_counts"][s], 1)
        self.assertTrue(all(item["auto_promote"] is False for item in report["items"]))

    def test_existing_id_conflict_and_guards(self) -> None:
        payload = json.loads(FIXTURE.read_text(encoding="utf-8"))
        report = evaluate_queue([payload["observations"][-1]], existing_ids={"q-accepted-07"})
        self.assertEqual(report["items"][0]["state"], "DUPLICATE_ID")

        with tempfile.TemporaryDirectory() as tmp:
            out_file = Path(tmp) / "queue.json"
            self.assertEqual(main(["--input", str(FIXTURE), "--out", str(out_file)]), 0)
            with self.assertRaisesRegex(AcceptanceQueueError, "overwrite"):
                main(["--input", str(FIXTURE), "--out", str(out_file)])

        with self.assertRaisesRegex(AcceptanceQueueError, "protected directory"):
            guard_safe_path(ROOT / "catalog" / "variants" / "x.json", is_output=True)


if __name__ == "__main__":
    unittest.main()
