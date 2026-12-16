"""Regression tests for OPERATION ROSETTA R-INT-019 (XPeng AT prices + used-market flag)."""
from __future__ import annotations

import json
import sqlite3
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INV_PATH = ROOT / "data/inventory/consolidated_vehicle_inventory.json"
DB_PATH = ROOT / "data/inventory/carautopsy.db"
DIGEST_PATH = ROOT / "data/inventory/rosetta_r_int_019_digest.json"

LOCKED_IDS = [
    "xpeng.g6.oct-2026-facelift.rwd-long-range.bev",
    "xpeng.g6.oct-2026-facelift.awd-performance.bev",
    "xpeng.l03.d03v.long-range.rwd.bev",
    "xpeng.l03.d03v.performance.awd.bev",
    "xpeng.l03.d03v.performance-ultra.awd.bev",
    "xpeng.g9.oct-2026-facelift.rwd-long-range.bev",
    "xpeng.g9.oct-2026-facelift.awd-performance.bev",
]


class RInt019Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not INV_PATH.exists() or not DB_PATH.exists():
            raise unittest.SkipTest("artifacts not present")
        if not DIGEST_PATH.exists():
            raise unittest.SkipTest("R-INT-019 digest not present")
        cls.inv = json.loads(INV_PATH.read_text(encoding="utf-8"))
        cls.digest = json.loads(DIGEST_PATH.read_text(encoding="utf-8"))
        cls.by_id = {c["config_id"]: c for c in cls.inv["configurations"]}
        cls.conn = sqlite3.connect(str(DB_PATH))

    @classmethod
    def tearDownClass(cls):
        if hasattr(cls, "conn"):
            cls.conn.close()

    def test_digest_schema(self):
        self.assertIs(self.digest.get("independent_of_submitter"), True)
        self.assertEqual(self.digest.get("schema_version"), "carautopsy.r_int_019_digest.v1")
        self.assertEqual(self.digest["summary"]["xpeng_prices_ingested"], 7)

    def test_all_locked_ids_present(self):
        for cid in LOCKED_IDS:
            self.assertIn(cid, self.by_id, f"missing config {cid}")

    def test_locked_prices_applied(self):
        for cid in LOCKED_IDS:
            cfg = self.by_id[cid]
            at = [m for m in (cfg.get("market_observations") or [])
                  if m.get("market") == "AT" and "R-INT-019" in (m.get("source_ids") or [])]
            self.assertEqual(len(at), 1, f"{cid}: expected one R-INT-019 AT price")
            self.assertEqual(at[0]["price_date"], "2026-11-06")

    def test_price_lock_refuses_older_or_equal(self):
        import sys
        sys.path.insert(0, str(ROOT / "scripts"))
        from audit_and_digest_r_int_019 import price_write_allowed
        lock = self.digest["price_lock"]
        # older date refused
        self.assertFalse(price_write_allowed(lock, "2026-10-01"))
        # equal date refused
        self.assertFalse(price_write_allowed(lock, "2026-11-06"))
        # newer date allowed
        self.assertTrue(price_write_allowed(lock, "2026-12-01"))
        # first write (no lock) allowed
        self.assertTrue(price_write_allowed({}, "2026-01-01"))

    def test_used_market_only_flag(self):
        for cid in ("tesla.model-3.pre-highland.standard-range-plus.rwd.bev",
                    "tesla.model-y.pre-juniper.long-range-awd.bev"):
            cfg = self.by_id[cid]
            self.assertEqual(cfg.get("market_status"), "used_market_only")
            at = [m for m in (cfg.get("market_observations") or []) if m.get("kind") == "historical" and m.get("market") == "AT"]
            self.assertEqual(len(at), 1)

    def test_used_market_configs_listed(self):
        self.assertIn("tesla.model-3.pre-highland.standard-range-plus.rwd.bev",
                      self.digest.get("used_market_configs", []))

    def test_generic_check_catches_old_prices(self):
        # Fiat Tipo configs with 2024 prices are still sold new -> price_outdated, not used_market_only
        for cid in ("fiat.tipo.1-6-turbodiesel-130.fwd.ice-diesel",
                    "fiat.tipo.city-1-6-turbodiesel-130.fwd.ice-diesel"):
            cfg = self.by_id.get(cid)
            if cfg is not None:
                self.assertEqual(cfg.get("market_status"), "price_outdated")


if __name__ == "__main__":
    unittest.main()