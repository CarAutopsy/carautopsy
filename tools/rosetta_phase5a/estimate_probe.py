"""Phase 5a contract probe adapted to the surviving engine (integration lane).

Recovered from PR #345 (24d127b1d1d86d279e6cb857074ee564fe81bb1c).
The original probe targeted _estimate_bev (not present on this lane); this
adaptation keeps only contracts that apply to the surviving engine surface.
No mocked calculations. Run from the repository root with:
    python tools/rosetta_phase5a/estimate_probe.py
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "apps" / "api"))
import engine_service as es  # noqa: E402


class ScenarioBoundsContract(unittest.TestCase):
    def test_boolean_horizon_inputs_rejected(self):
        # Contract gap surfaced by Phase 5a: bool is a subclass of int in Python,
        # so True/False must be rejected explicitly for whole-number fields.
        for field in ("years", "annual_km"):
            with self.subTest(field=field):
                payload = {"annual_km": 15000, "years": 5}
                payload[field] = True
                with self.assertRaises(ValueError):
                    es._validate_scenario_bounds(payload)
            with self.subTest(field=field, value=False):
                payload = {"annual_km": 15000, "years": 5}
                payload[field] = False
                with self.assertRaises(ValueError):
                    es._validate_scenario_bounds(payload)

    def test_whole_number_horizon_inputs_accepted(self):
        es._validate_scenario_bounds({"annual_km": 15000, "years": 5})
        es._validate_scenario_bounds({"annual_km": 15000.0, "years": 5.0})
        es._validate_scenario_bounds({"annual_km": "15000", "years": "5"})

    def test_invalid_ownership_start_rejected(self):
        with self.assertRaises(ValueError):
            es._validate_scenario_bounds({"ownership_start": "not-a-date"})
        with self.assertRaises(ValueError):
            es._validate_scenario_bounds({"ownership_start": "2026-13-01"})

    def test_valid_ownership_start_accepted(self):
        es._validate_scenario_bounds({"ownership_start": "2026-12-09"})
        es._validate_scenario_bounds({"ownership_start": ""})
        es._validate_scenario_bounds({})


if __name__ == "__main__":
    unittest.main(verbosity=2)
