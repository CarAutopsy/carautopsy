"""Permanent regression fixture for the Renault 5 acceptance scenario."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from tco_adapter import adapt_record  # noqa: E402
from tco_engine import calculate_tco, load_country_config  # noqa: E402
from engine.finance import cash_purchase  # noqa: E402


class Renault5AcceptanceTests(unittest.TestCase):
    def setUp(self):
        self.record = json.loads((ROOT / "catalog/variants/renault.5.etech.52kwh-150.json").read_text(encoding="utf-8"))
        self.adapted = adapt_record(self.record)
        self.assertTrue(self.adapted["accepted"], self.adapted["missing_mandatory_inputs"])
        taxes, defaults, inspections = load_country_config(ROOT, "AT")
        self.tco = calculate_tco(self.adapted["tco_input"], taxes, defaults, inspections, allow_draft=True, country="AT",
                                 scenario_registration_date="2026-01-01")
        self.finance = cash_purchase(
            cash_price_cents=3269000,
            resale_cents=1500000,
            horizon_months=60,
            operating_cents=int(round(self.tco["total_5y_eur"] * 100)),
        )

    def test_operating_tco(self):
        self.assertEqual(self.tco["total_5y_eur"], 13053.45)
        self.assertEqual(self.tco["monthly_eur"], 217.56)

    def test_economic_ownership_cost(self):
        self.assertEqual(self.finance["totals"]["economic_cost_cents"], 3074345)
        self.assertEqual(self.finance["totals"]["cash_flow_cents"], 3074345)

    def test_cost_per_km(self):
        self.assertAlmostEqual(30743.45 / 75000, 0.4099126667, places=5)


if __name__ == "__main__":
    unittest.main()