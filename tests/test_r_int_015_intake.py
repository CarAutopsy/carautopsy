"""Regression tests for OPERATION ROSETTA R-INT-015 FIRST100 Final Nine."""
from __future__ import annotations

import json
import sqlite3
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INV_PATH = ROOT / "data/inventory/consolidated_vehicle_inventory.json"
DB_PATH = ROOT / "data/inventory/carautopsy.db"
DIGEST_PATH = ROOT / "data/inventory/rosetta_r_int_015_digest.json"
STAGED_PATH = ROOT / "data/inventory/rosetta_r_int_015_staged_observations.json"


class RInt015IntakeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not INV_PATH.exists() or not DB_PATH.exists():
            raise unittest.SkipTest("Owner-internal consolidated inventory DB not present")
        if not DIGEST_PATH.exists() or not STAGED_PATH.exists():
            raise unittest.SkipTest("R-INT-015 digest/staged artifacts not present")
        cls.inv = json.loads(INV_PATH.read_text(encoding="utf-8"))
        if cls.inv.get("nexus_scope") == "PUBLIC_ONLY":
            raise unittest.SkipTest("Owner-internal R-INT-015 validation runs on internal scope only")
        cls.digest = json.loads(DIGEST_PATH.read_text(encoding="utf-8"))
        cls.staged = json.loads(STAGED_PATH.read_text(encoding="utf-8"))
        cls.conn = sqlite3.connect(str(DB_PATH))

    @classmethod
    def tearDownClass(cls) -> None:
        if hasattr(cls, "conn"):
            cls.conn.close()

    def test_deduplication_prevents_54_duplicates_and_populates_eight_families(self) -> None:
        s = self.digest.get("summary") or {}
        self.assertEqual(s.get("raw_rows_evaluated"), 54)
        self.assertEqual(s.get("new_configurations_emitted"), 18)
        self.assertEqual(s.get("duplicate_or_availability_rows_prevented"), 36)
        gap_names = {g["canonical_family"] for g in self.inv.get("family_gaps") or []}
        for populated in (
            "BYD Dolphin", "BYD Dolphin G DM-i", "BYD Seal", "BYD Sealion 7",
            "Forthing 4er", "Forthing 5er", "Forthing 7er", "Forthing 9er",
        ):
            self.assertNotIn(populated, gap_names)

    def test_forthing_powertrain_splits_and_indimo_price_basis(self) -> None:
        forthing = [
            c for c in self.inv["configurations"]
            if c["make"] == "Forthing" and "ROSETTA_R_INT_015" in (c.get("evidence_flags") or [])
        ]
        self.assertEqual(len(forthing), 9)
        pts = {c["powertrain"] for c in forthing}
        self.assertTrue({"ICE", "HEV", "PHEV", "EREV", "BEV"}.issubset(pts))
        for cfg in forthing:
            for mo in cfg["market_observations"]:
                self.assertEqual(mo.get("price_basis"), "importer_starting_price_brutto_eur")

    def test_byd_promo_and_package_separation_and_dongfeng_mage_exception(self) -> None:
        byd_g = next(
            (c for c in self.inv["configurations"] if c["make"] == "BYD" and c["model"] == "Dolphin G DM-i"),
            None,
        )
        self.assertIsNotNone(byd_g)
        at_mos = [m for m in byd_g["market_observations"] if m.get("market") == "AT"]
        self.assertEqual(at_mos, [])  # conditional 19,990 promo + 690 package held, not promoted to UVP

        mage_cfgs = [c for c in self.inv["configurations"] if c["make"] == "Dongfeng" and "Mage" in c["model"]]
        self.assertEqual(mage_cfgs, [])
        ex_families = {e["family"] for e in self.staged.get("market_status_exceptions") or []}
        self.assertIn("Dongfeng Mage", ex_families)

        # Zero name-similarity links from R-INT-015
        r15_links = self.conn.execute(
            "SELECT COUNT(*) FROM identifier_observations WHERE source_id LIKE 'NEXUS-332:%' OR source_id LIKE 'NEXUS-333:%'"
        ).fetchone()[0]
        self.assertEqual(r15_links, 0)

    def test_sqlite_integrity_and_foreign_keys(self) -> None:
        self.assertEqual(self.conn.execute("PRAGMA integrity_check").fetchall(), [("ok",)])
        self.assertEqual(self.conn.execute("PRAGMA foreign_key_check").fetchall(), [])


if __name__ == "__main__":
    unittest.main()
