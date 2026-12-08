"""Regression tests for OPERATION ROSETTA R-INT-013 Morning Research Integration."""
from __future__ import annotations

import json
import sqlite3
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INV_PATH = ROOT / "data/inventory/consolidated_vehicle_inventory.json"
DB_PATH = ROOT / "data/inventory/carautopsy.db"
DIGEST_PATH = ROOT / "data/inventory/rosetta_r_int_013_digest.json"
STAGED_PATH = ROOT / "data/inventory/rosetta_r_int_013_staged_observations.json"
BUNDLE_PATH = ROOT / "data/inventory/rosetta_r_int_013_pre_audit_bundle.json"


class RInt013IntakeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not INV_PATH.exists() or not DB_PATH.exists():
            raise unittest.SkipTest("Owner-internal consolidated inventory DB not present")
        if not DIGEST_PATH.exists() or not STAGED_PATH.exists():
            raise unittest.SkipTest("R-INT-013 digest/staged artifacts not present")
        cls.inv = json.loads(INV_PATH.read_text(encoding="utf-8"))
        if cls.inv.get("nexus_scope") == "PUBLIC_ONLY":
            raise unittest.SkipTest("Owner-internal R-INT-013 validation runs on internal scope only")
        cls.digest = json.loads(DIGEST_PATH.read_text(encoding="utf-8"))
        cls.staged = json.loads(STAGED_PATH.read_text(encoding="utf-8"))
        cls.conn = sqlite3.connect(str(DB_PATH))

    @classmethod
    def tearDownClass(cls) -> None:
        if hasattr(cls, "conn"):
            cls.conn.close()

    def test_nexus_316_strictly_isolated_local_only(self) -> None:
        iso = self.digest.get("isolation_316") or {}
        self.assertTrue(iso.get("isolated"))
        self.assertEqual(iso.get("disposition"), "ISOLATED_LOCAL_ONLY_HOLD")
        self.assertFalse(iso.get("payload_fetched"))
        self.assertFalse(iso.get("database_integrated"))
        if BUNDLE_PATH.exists():
            bundle = json.loads(BUNDLE_PATH.read_text(encoding="utf-8"))
            issues = [p["nexus_issue"] for p in bundle.get("nexus_packets") or []]
            self.assertNotIn(316, issues)

    def test_deduplication_and_zero_gemini_317_new_configs(self) -> None:
        summary = self.digest.get("summary") or {}
        self.assertGreaterEqual(summary.get("duplicate_observations_prevented", 0), 50)
        self.assertEqual(summary.get("gemini_317_configs_added"), 0)
        self.assertGreaterEqual(summary.get("gemini_317_targets_enriched", 0), 10)
        for rec in self.digest.get("records") or []:
            self.assertNotIn("NEXUS-317:", str(rec.get("source_id", "")))

    def test_puma_gen_e_editions_separated_and_held_continuous_kw(self) -> None:
        at_pumas = [
            c for c in self.inv["configurations"]
            if c["make"] == "Ford" and "Puma Gen-E" in c["model"] and "AT 46.8 kWh" in str(c.get("variant"))
        ]
        self.assertTrue(at_pumas, "Expected AT 46.8 kWh Puma Gen-E records")
        for cfg in at_pumas:
            self.assertEqual(cfg["specs"].get("battery_usable_kwh"), 46.8)
            self.assertEqual(cfg["specs"].get("electric_peak_power_kw"), 123.5)
            self.assertIsNone(cfg["specs"].get("electric_continuous_power_kw"))

        de_base = next(
            (c for c in self.inv["configurations"] if c["config_id"] == "ford.puma-gen-e-bx726.standard.fwd.bev"),
            None,
        )
        self.assertIsNotNone(de_base)
        self.assertEqual(de_base["specs"].get("battery_usable_kwh"), 43.0)
        self.assertIsNone(de_base["specs"].get("electric_continuous_power_kw"))

        id_polos = [
            c for c in self.inv["configurations"]
            if c["make"] == "Volkswagen" and c["model"] == "ID. Polo"
        ]
        self.assertTrue(id_polos)
        for cfg in id_polos:
            self.assertIsNone(cfg["specs"].get("electric_continuous_power_kw"))

    def test_nissan_x_trail_and_leaf_semantics_and_conflicts_staged(self) -> None:
        xtrails = [
            c for c in self.inv["configurations"]
            if c["make"] == "Nissan" and c["model"] == "X-Trail" and "QWEN_320_BASELINE" in (c.get("evidence_flags") or [])
        ]
        self.assertTrue(xtrails)
        for cfg in xtrails:
            self.assertIn(cfg["specs"].get("system_power_kw"), (150.0, 157.0))
            self.assertIsNone(cfg["specs"].get("combustion_power_kw"))

        conflicts = self.staged.get("unresolved_conflicts") or []
        cids = {c["conflict_id"] for c in conflicts}
        self.assertTrue({"R13-CONF-001", "R13-CONF-002", "R13-CONF-003", "R13-CONF-004"}.issubset(cids))

    def test_sqlite_integrity_and_foreign_keys(self) -> None:
        self.assertEqual(self.conn.execute("PRAGMA integrity_check").fetchall(), [("ok",)])
        self.assertEqual(self.conn.execute("PRAGMA foreign_key_check").fetchall(), [])


if __name__ == "__main__":
    unittest.main()
