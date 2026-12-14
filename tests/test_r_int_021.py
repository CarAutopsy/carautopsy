"""Tests for R-INT-021 BEV completion (used_market_only extension)."""
from __future__ import annotations

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INV_PATH = ROOT / "data/inventory/consolidated_vehicle_inventory.json"


class RInt021Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not INV_PATH.exists():
            raise unittest.SkipTest("inventory not present")
        cls.inv = json.loads(INV_PATH.read_text(encoding="utf-8"))
        cls.by_id = {c["config_id"]: c for c in cls.inv["configurations"]}

    def test_used_market_only_count(self):
        um = [c for c in self.inv["configurations"] if c.get("market_status") == "used_market_only"]
        self.assertEqual(len(um), 16)  # R-INT-033: 6 used-market-only rows became historical known facts

    def test_not_offered_in_at(self):
        for cid in ("byd.seal.eu-2026.comfort-rwd-82-5-kwh-lfp.bev",
                    "byd.sealion-7.eu-2026.design-awd.bev"):
            cfg = self.by_id.get(cid)
            if cfg is not None:
                self.assertEqual(cfg.get("market_status"), "not_offered_in_AT")

    def test_discontinued_flagged(self):
        # Tesla Model 3 pre-Highland (discontinued, no current price) -> flagged
        cfg = self.by_id.get("tesla.model-3.pre-highland.standard-range-plus.rwd.bev")
        if cfg is not None:
            self.assertEqual(cfg.get("market_status"), "used_market_only")

    def test_current_car_not_flagged(self):
        # A current car (Model 3 Highland) should NOT be flagged
        cfg = self.by_id.get("tesla.model-3.highland.standard-rwd.bev")
        if cfg is not None:
            self.assertNotEqual(cfg.get("market_status"), "used_market_only")

    def test_legacy_duplicate_not_flagged(self):
        # xpeng.g6-facelift (legacy duplicate of current G6) should NOT be flagged
        cfg = self.by_id.get("xpeng.g6-facelift.rwd-long-range.bev")
        if cfg is not None:
            self.assertNotEqual(cfg.get("market_status"), "used_market_only")


if __name__ == "__main__":
    unittest.main()