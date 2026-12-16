"""Regression tests for Operation Costbase III executable scenarios."""
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import yaml  # noqa: E402


class CostbaseScenarioTests(unittest.TestCase):
    def test_scenario_ordering_for_supported_values(self):
        package = yaml.safe_load((ROOT / "country-packs/AT/operating-cost-scenario.yaml").read_text(encoding="utf-8"))
        scenarios = package["engine_inputs"]["scenarios"]
        for field in ("inspection_average_cost_eur",):
            low = scenarios["low"][field]
            central = scenarios["central"][field]
            high = scenarios["high"][field]
            if low != "UNKNOWN" and central != "UNKNOWN" and high != "UNKNOWN":
                self.assertLessEqual(low, central)
                self.assertLessEqual(central, high)

    def test_unsupported_tyre_bounds_are_unknown(self):
        package = yaml.safe_load((ROOT / "country-packs/AT/operating-cost-scenario.yaml").read_text(encoding="utf-8"))
        scenarios = package["engine_inputs"]["scenarios"]
        for name in ("low", "high"):
            self.assertEqual(scenarios[name]["tyre_average_cost_eur"], "UNKNOWN")

    def test_scenario_runner_changes_output_with_mileage(self):
        env = os.environ.copy()
        # Pin the child's stdout encoding so text=True decoding is identical on
        # Windows (locale cp1252) and the Linux runner (UTF-8).
        env.setdefault("PYTHONUTF8", "1")
        env["VARIANT_FILE"] = "tests/fixtures/tco_adapter/end_to_end.json"
        env["SCENARIO"] = "central"
        env["ANNUAL_KM"] = "10000"
        env["YEARS"] = "5"
        out1 = subprocess.check_output([sys.executable, "scripts/costbase_scenario.py"], cwd=ROOT, env=env, text=True, encoding="utf-8")
        env["ANNUAL_KM"] = "20000"
        out2 = subprocess.check_output([sys.executable, "scripts/costbase_scenario.py"], cwd=ROOT, env=env, text=True, encoding="utf-8")
        t1 = json.loads(out1)["tco"]["total_5y_eur"]
        t2 = json.loads(out2)["tco"]["total_5y_eur"]
        self.assertNotEqual(t1, t2)

    def test_scenario_runner_rejects_unknown_scenario(self):
        env = os.environ.copy()
        env.setdefault("PYTHONUTF8", "1")
        env["VARIANT_FILE"] = "tests/fixtures/tco_adapter/end_to_end.json"
        env["SCENARIO"] = "does-not-exist"
        with self.assertRaises(subprocess.CalledProcessError):
            subprocess.check_output([sys.executable, "scripts/costbase_scenario.py"], cwd=ROOT, env=env, text=True, encoding="utf-8", stderr=subprocess.STDOUT)


if __name__ == "__main__":
    unittest.main()