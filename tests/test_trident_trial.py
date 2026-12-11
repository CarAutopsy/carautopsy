"""WO-1d: selector -> engine -> report, end to end. Needs CARAUTOPSY_CHRONOS_ROOT (pinned #354 checkout)."""
import os
import tempfile
import unittest
from pathlib import Path

import index_evidence as evidence
import trident_trial as trial

ROOT = os.environ.get("CARAUTOPSY_CHRONOS_ROOT")
INVENTORY = Path(__file__).resolve().parents[1] / "data" / "inventory" / "carautopsy.db"


class Candidates(unittest.TestCase):
    @unittest.skipUnless(INVENTORY.is_file(), "inventory not present")
    def test_all_seven_are_read_without_touching_the_inventory(self):
        import hashlib
        before = hashlib.sha256(INVENTORY.read_bytes()).hexdigest()
        report = trial.candidate_report(INVENTORY)
        self.assertEqual(len(report), 7)
        self.assertEqual(hashlib.sha256(INVENTORY.read_bytes()).hexdigest(), before)
        self.assertEqual({c["market"] for c in report if c["config_id"].startswith(("xpeng", "byd"))}, {"DE"})
        self.assertTrue(all(c["verified"].startswith("no:") for c in report))


class PriceRule(unittest.TestCase):
    def candidate(self, *obs):
        return {"market": "DE", "observations_all_markets": [
            {"market": m, "price_value": v, "currency": "EUR", "price_basis": b} for m, v, b in obs]}

    def test_a_single_agreeing_list_price_only(self):
        self.assertEqual(trial.single_list_price(self.candidate(("DE", 40000.0, "uvp_gross")))[0], 40000.0)
        self.assertEqual(trial.single_list_price(self.candidate(("DE", 40000.0, "uvp_gross"),
                                                                ("DE", 40000.0, "canonical_list_price")))[0], 40000.0)
        for obs in ((("AT", 1.0, "uvp_gross"),), (("DE", 1.0, "uvp_gross"), ("DE", 2.0, "uvp_gross")),
                    (("DE", 1.0, "lease_rate"),), ()):
            self.assertIsNone(trial.single_list_price(self.candidate(*obs))[0])


class PinHold(unittest.TestCase):
    def test_acceptance_run_requires_the_pin(self):
        """TRIDENT_ACCEPTANCE=1 turns a missing pin into a failure instead of a silent skip."""
        if os.environ.get("TRIDENT_ACCEPTANCE") == "1":
            self.assertTrue(ROOT, "HOLD: CARAUTOPSY_CHRONOS_ROOT is not set")
            evidence.verify_pin(Path(ROOT))

    def test_a_tree_that_is_not_the_declared_pin_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(evidence.EvidenceError, "HOLD"):
                evidence.verify_pin(Path(tmp))
        with self.assertRaisesRegex(evidence.EvidenceError, "HOLD"):
            evidence.verify_pin(Path(__file__).resolve().parents[1])  # this repository is not the CHRONOS pin


@unittest.skipUnless(ROOT and (Path(ROOT) / "apps" / "api" / "engine_service.py").is_file(),
                     "HOLD: pinned CHRONOS tree not provided; TRIDENT acceptance needs these tests (set TRIDENT_ACCEPTANCE=1)")
class EndToEnd(unittest.TestCase):
    def test_synthetic_control_runs_selector_engine_and_report(self):
        import hashlib
        import subprocess
        git_dir = subprocess.run(["git", "-C", ROOT, "rev-parse", "--absolute-git-dir"], capture_output=True,
                                 text=True, check=True).stdout.strip()
        index = Path(git_dir) / "index"
        before = hashlib.sha256(index.read_bytes()).hexdigest()
        with tempfile.TemporaryDirectory() as tmp:
            result = trial.synthetic_control(Path(ROOT), Path(tmp))
        self.assertEqual(hashlib.sha256(index.read_bytes()).hexdigest(), before)  # the pin's git index is untouched
        self.assertEqual(evidence.verify_pin(Path(ROOT)), evidence.CHRONOS_HEAD)  # and its tree is still clean
        self.assertEqual(result["gate_findings"], [])
        self.assertEqual((result["selector_row"]["verified_eligible"], result["synthetic_gate_passed"],
                          result["projection"], result["selector_row"]["commercial"]),
                         (0, 1, "SYNTHETIC_TEST_ONLY", "confirmed_orderable"))  # never a real verified flag
        self.assertEqual({k: v for k, v in result["checks"].items() if not v}, {})
        self.assertTrue(result["handoff"]["record_sha256_matches_verdict"])

    @unittest.skipUnless(INVENTORY.is_file(), "inventory not present")
    def test_model_y_user_assumption_is_labelled_and_never_verified(self):
        candidate = trial.candidate_report(INVENTORY)[0]
        with tempfile.TemporaryDirectory() as tmp:
            result = trial.estimate_journey(Path(ROOT), Path(tmp), candidate, country="AT", price_eur=39990.0)
        self.assertEqual((result["label"], result["http"]), ("USER_ASSUMPTION", 200))
        self.assertTrue(result["body"]["estimate"])


if __name__ == "__main__":
    unittest.main()
