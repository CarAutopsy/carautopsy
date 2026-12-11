import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine.assumptions import apply_assumptions, display_costs, resale_from_percent, weighted_tariff  # noqa: E402


class AssumptionTests(unittest.TestCase):
    def test_weighted_tariff(self):
        charging = {"shares": {"home": 70, "workplace": 10, "public": 20},
                    "rates": {"home": 0.30, "workplace": 0.20, "public": 0.60}}
        self.assertEqual(weighted_tariff(charging), 0.35)
        charging["shares"]["home"] = 60
        with self.assertRaises(ValueError):
            weighted_tariff(charging)

    def test_percentages_and_allowance(self):
        self.assertEqual(resale_from_percent(3999000, 40), 1599600)
        out = apply_assumptions({"apr_pct": 4.9, "km_allowance_annual": 10000, "annual_km": 15000, "years": 4})
        self.assertEqual((out["nominal_rate_bp"], out["km_allowance"], out["km_driven"]), (490, 40000, 60000))

    def test_display_never_turns_missing_into_zero(self):
        shown = display_costs(13039.80, None, 15000, 5)
        self.assertEqual((shown["operatingMonthlyEur"], shown["operatingEurPerKm"]), (217.33, 0.17))
        self.assertIsNone(shown["completeTotalEur"])
        self.assertIsNone(shown["monthlyEur"])


if __name__ == "__main__":
    unittest.main()
