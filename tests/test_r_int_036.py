"""R-INT-036: derived model_year 2026 only for BEVs without a year or span."""
import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import consolidate_vehicle_inventory as cvi  # noqa: E402

OBS = {"market": "AT", "price_value": 40000.0, "price_date": "2026-11", "price_basis": "list"}


def cfg(**kw):
    c = {"config_id": "x.y.z.bev", "powertrain": "BEV", "model_year": None,
         "market_observations": [dict(OBS)]}
    c.update(kw)
    return c


class RInt036(unittest.TestCase):
    def run_one(self, c):
        inv = {"configurations": [c], "summary": {}}
        cvi.r_int_036_integrate(inv)
        return inv["configurations"][0]

    def test_fills_labelled_year(self):
        c = self.run_one(cfg())
        self.assertEqual(c["model_year"], 2026)
        self.assertTrue(c["model_year_provenance"].startswith("derived:R-INT-036"))
        self.assertIn("model_year", c["needs_research_fields"])

    def test_span_rows_untouched(self):
        self.assertIsNone(self.run_one(cfg(model_year_from=2023))["model_year"])
        self.assertIsNone(self.run_one(cfg(model_year_to=2025))["model_year"])

    def test_no_live_2026_price_no_year(self):
        c = cfg(market_observations=[dict(OBS, price_date="2025-06")])
        self.assertIsNone(self.run_one(c)["model_year"])
        c = cfg(market_observations=[dict(OBS, price_basis="superseded:list")])
        self.assertIsNone(self.run_one(c)["model_year"])

    def test_historical_untouched(self):
        self.assertIsNone(self.run_one(cfg(market_status="historical"))["model_year"])

    def test_artifact_counts(self):
        inv = json.loads((ROOT / "data/inventory/consolidated_vehicle_inventory.json").read_text(encoding="utf-8"))
        self.assertEqual(inv["summary"]["r_int_036"]["model_year_filled"], 131)


if __name__ == "__main__":
    unittest.main()
