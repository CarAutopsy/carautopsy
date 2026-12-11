"""Two separate user-assumption regressions (#358); they are never merged."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "apps" / "api"))

import engine_service as es  # noqa: E402


class TeslaEstimateFixtureTests(unittest.TestCase):
    def check(self, name, economic_cents):
        payload = json.loads((ROOT / "tests/fixtures/wo1b" / name).read_text(encoding="utf-8"))
        result = es._estimate_bev(payload)
        self.assertTrue(result["estimate"])
        self.assertIsNone(result["tco"]["variant_id"])
        self.assertEqual(result["tco"]["data_confidence"], "USER_ASSUMPTION")
        self.assertEqual(result["tco"]["first_registration_date_source"], "scenario")
        self.assertEqual(round(result["tco"]["total_5y_eur"] * 100), 1303980)
        self.assertEqual(result["finance"]["totals"]["economic_cost_cents"], economic_cents)

    def test_price_41970(self):
        self.check("tesla_my_y_est_37009_80.json", 3700980)

    def test_price_44000(self):
        self.check("tesla_my_y_est_39039_80.json", 3903980)


if __name__ == "__main__":
    unittest.main()
