"""WO-1d: selector -> engine -> report, end to end. Needs CARAUTOPSY_CHRONOS_ROOT (pinned #354 checkout)."""
import os
import tempfile
import unittest
from pathlib import Path

import trident_trial as trial

ROOT = os.environ.get("CARAUTOPSY_CHRONOS_ROOT")
INVENTORY = Path(__file__).resolve().parents[1] / "data" / "inventory" / "carautopsy.db"


class Candidates(unittest.TestCase):
    @unittest.skipUnless(INVENTORY.is_file(), "inventory not present")
    def test_all_seven_are_read_without_touching_the_inventory(self):
        before = INVENTORY.stat().st_mtime_ns
        report = trial.candidate_report(INVENTORY)
        self.assertEqual(len(report), 7)
        self.assertEqual(INVENTORY.stat().st_mtime_ns, before)
        self.assertTrue(all(c["verified"].startswith("no:") for c in report))


@unittest.skipUnless(ROOT and (Path(ROOT) / "apps" / "api" / "engine_service.py").is_file(), "pinned CHRONOS tree not provided")
class EndToEnd(unittest.TestCase):
    def test_synthetic_control_runs_selector_engine_and_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = trial.synthetic_control(Path(ROOT), Path(tmp))
        self.assertEqual(result["gate_findings"], [])
        self.assertEqual((result["selector_row"]["verified_eligible"], result["selector_row"]["commercial"]),
                         (1, "confirmed_orderable"))
        self.assertTrue(all(step["http"] == 200 for step in result["engine"].values()), result["engine"].keys())
        self.assertIn("CONDITIONAL_SCENARIO", result["engine"]["report"]["body"]["html"])
        scenario = result["engine"]["scenario"]["body"]["tco"]["total_5y_eur"]
        self.assertGreater(result["engine"]["km_20000"]["body"]["tco"]["total_5y_eur"], scenario)

    @unittest.skipUnless(INVENTORY.is_file(), "inventory not present")
    def test_model_y_user_assumption_is_labelled_and_never_verified(self):
        candidate = trial.candidate_report(INVENTORY)[0]
        with tempfile.TemporaryDirectory() as tmp:
            result = trial.estimate_journey(Path(ROOT), Path(tmp), candidate, country="AT", price_eur=39990.0)
        self.assertEqual((result["label"], result["http"]), ("USER_ASSUMPTION", 200))
        self.assertTrue(result["body"]["estimate"])


if __name__ == "__main__":
    unittest.main()
