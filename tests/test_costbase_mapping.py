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

    def test_power_watts_missing_returns_none(self):
        self.assertIsNone(engine._power_watts({"performance": {}}, "bev"))
        self.assertIsNone(engine._power_watts({}, "bev"))
        self.assertIsNone(engine._power_watts({"performance": None}, "bev"))

    def test_power_watts_does_not_sum_conflicting_values(self):
        vehicle = {"performance": {"electric_motor_continuous_power_w": 150000, "combustion_engine_power_w": 110000}}
        self.assertEqual(engine._power_watts(vehicle, "bev"), 150000)
        self.assertEqual(engine._power_watts(vehicle, "ice_petrol"), 110000)

    def test_power_watts_zero_is_preserved_not_promoted(self):
        vehicle = {"performance": {"power_w": 0}}
        self.assertEqual(engine._power_watts(vehicle, "bev"), 0)

    def test_power_watts_negative_is_preserved_for_validation(self):
        vehicle = {"performance": {"power_w": -100}}
        self.assertEqual(engine._power_watts(vehicle, "bev"), -100)

    def test_power_watts_invalid_type_returns_value(self):
        vehicle = {"performance": {"power_w": "not-a-number"}}
        self.assertEqual(engine._power_watts(vehicle, "bev"), "not-a-number")


if __name__ == "__main__":
    unittest.main()