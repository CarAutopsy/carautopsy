"""Regression tests for Operation Costbase mapping repairs."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import tco_engine as engine  # noqa: E402


class CostbaseMappingTests(unittest.TestCase):
    def test_power_watts_falls_back_to_electric_motor(self):
        vehicle = {"performance": {"electric_motor_continuous_power_w": 150000}}
        self.assertEqual(engine._power_watts(vehicle, "bev"), 150000)

    def test_power_watts_falls_back_to_combustion_engine(self):
        vehicle = {"performance": {"combustion_engine_power_w": 110000}}
        self.assertEqual(engine._power_watts(vehicle, "ice_petrol"), 110000)

    def test_power_watts_prefers_explicit_power_w(self):
        vehicle = {"performance": {"power_w": 999, "electric_motor_continuous_power_w": 150000}}
        self.assertEqual(engine._power_watts(vehicle, "bev"), 999)


if __name__ == "__main__":
    unittest.main()