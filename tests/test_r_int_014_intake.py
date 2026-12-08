"""Regression tests for OPERATION ROSETTA R-INT-014 Final Mainstream Integration."""
from __future__ import annotations

import json
import sqlite3
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INV_PATH = ROOT / "data/inventory/consolidated_vehicle_inventory.json"
DB_PATH = ROOT / "data/inventory/carautopsy.db"
DIGEST_PATH = ROOT / "data/inventory/rosetta_r_int_014_digest.json"
STAGED_PATH = ROOT / "data/inventory/rosetta_r_int_014_staged_observations.json"


class RInt014IntakeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not INV_PATH.exists() or not DB_PATH.exists():
            raise unittest.SkipTest("Owner-internal consolidated inventory DB not present")
        if not DIGEST_PATH.exists() or not STAGED_PATH.exists():
            raise unittest.SkipTest("R-INT-014 digest/staged artifacts not present")
        cls.inv = json.loads(INV_PATH.read_text(encoding="utf-8"))
        if cls.inv.get("nexus_scope") == "PUBLIC_ONLY":
            raise unittest.SkipTest("Owner-internal R-INT-014 validation runs on internal scope only")
        cls.digest = json.loads(DIGEST_PATH.read_text(encoding="utf-8"))
        cls.staged = json.loads(STAGED_PATH.read_text(encoding="utf-8"))
        cls.conn = sqlite3.connect(str(DB_PATH))

    @classmethod
    def tearDownClass(cls) -> None:
        if hasattr(cls, "conn"):
            cls.conn.close()

    def test_deduplication_and_six_families_populated(self) -> None:
        summary = self.digest.get("summary") or {}
        self.assertGreaterEqual(summary.get("duplicate_observations_prevented", 0), 30)
        self.assertEqual(summary.get("new_configurations_emitted"), 43)
        gap_names = {g["canonical_family"] for g in self.inv.get("family_gaps") or []}
        for populated in ("Hyundai i10", "Hyundai i20", "Kia EV6", "Kia Niro", "Peugeot 308 / 308 SW / e-308"):
            self.assertNotIn(populated, gap_names)
        mg3_cfgs = [c for c in self.inv["configurations"] if c["make"] == "MG" and "MG3" in c["model"]]
        self.assertGreaterEqual(len(mg3_cfgs), 2)

    def test_uvp_vs_promo_prices_for_leaf_and_ev6(self) -> None:
        by_id = {c["config_id"]: c for c in self.inv["configurations"]}
        leaf = by_id.get("nissan.leaf-gen-3-ze2a-ab-03-2026-current-vs-gen-2-ze1-discontinued.leaf-gen-3-ze2a-engage-52-kwh-at-2026.bev")
        self.assertIsNotNone(leaf)
        at_prices = [m["price_value"] for m in leaf["market_observations"] if m.get("market") == "AT"]
        self.assertEqual(at_prices, [36990.0])

        ev6_air_63 = [
            c for c in self.inv["configurations"]
            if c["make"] == "Kia" and c["model"] == "EV6" and "Air 62.9 kWh RWD" in str(c.get("variant"))
        ]
        self.assertEqual(len(ev6_air_63), 1)
        at_ev6 = [m["price_value"] for m in ev6_air_63[0]["market_observations"] if m.get("market") == "AT"]
        self.assertEqual(at_ev6, [49290.0])

        staged_ids = {s["id"] for s in self.staged.get("staged_items") or []}
        self.assertTrue({"R14-PRICE-LEAF", "R14-PRICE-EV6", "R14-PRICE-MG3", "R14-HOLD-325"}.issubset(staged_ids))

    def test_e308_62kw_continuous_accepted_and_secondary_30min_held(self) -> None:
        e308s = [
            c for c in self.inv["configurations"]
            if c["config_id"] in (
                "peugeot.308.p51-facelift.style-elektro-156-55-4-kwh.fwd.hatchback.my2026.bev",
                "peugeot.e-308-sw.p52-facelift.sw-elektro-156-55-4-kwh.fwd.estate-station-wagon.my2026.bev",
            )
        ]
        self.assertEqual(len(e308s), 2)
        for cfg in e308s:
            self.assertEqual(cfg["specs"].get("electric_continuous_power_kw"), 62.0)

        ev6s = [c for c in self.inv["configurations"] if c["make"] == "Kia" and c["model"] == "EV6"]
        self.assertTrue(ev6s)
        for cfg in ev6s:
            self.assertIsNone(cfg["specs"].get("electric_continuous_power_kw"))

    def test_sqlite_integrity_and_foreign_keys(self) -> None:
        self.assertEqual(self.conn.execute("PRAGMA integrity_check").fetchall(), [("ok",)])
        self.assertEqual(self.conn.execute("PRAGMA foreign_key_check").fetchall(), [])


if __name__ == "__main__":
    unittest.main()
