"""Independent SQLite + JSON acceptance tests for CarAutopsy consolidated vehicle database (F01-F08)."""
from __future__ import annotations

import json
import sqlite3
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data/inventory/carautopsy.db"
INV_JSON_PATH = ROOT / "data/inventory/consolidated_vehicle_inventory.json"
NEXUS_JSON_PATH = ROOT / "data/inventory/nexus_public_observations.json"


class ConsolidatedInventoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.inv = json.loads(INV_JSON_PATH.read_text(encoding="utf-8"))
        cls.nexus = json.loads(NEXUS_JSON_PATH.read_text(encoding="utf-8"))
        cls.conn = sqlite3.connect(str(DB_PATH))
        cls.conn.row_factory = sqlite3.Row

    @classmethod
    def tearDownClass(cls) -> None:
        cls.conn.close()

    def test_sqlite_structural_integrity_and_json_parity(self) -> None:
        integrity = self.conn.execute("PRAGMA integrity_check;").fetchone()[0]
        self.assertEqual(integrity, "ok")

        cfgs = self.inv["configurations"]
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM configurations").fetchone()[0], len(cfgs))
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM manufacturers").fetchone()[0], len({c["make_slug"] for c in cfgs}))
        self.assertEqual(
            self.conn.execute("SELECT COUNT(*) FROM market_observations").fetchone()[0],
            sum(len(c["market_observations"]) for c in cfgs),
        )
        self.assertEqual(
            self.conn.execute("SELECT COUNT(*) FROM conflicts").fetchone()[0],
            sum(len(c["conflicts"]) for c in cfgs),
        )
        self.assertEqual(
            self.conn.execute("SELECT COUNT(*) FROM quarantine_notices").fetchone()[0],
            sum(len(c["quarantine_notices"]) for c in cfgs),
        )
        self.assertEqual(
            self.conn.execute("SELECT COUNT(*) FROM family_gaps").fetchone()[0],
            len(self.inv["family_gaps"]),
        )

    def test_f01_unique_identities_and_generation_isolation(self) -> None:
        ids = [r[0] for r in self.conn.execute("SELECT config_id FROM configurations").fetchall()]
        self.assertEqual(len(ids), len(set(ids)))
        # Ensure Model 3 Highland and Pre-Highland remain distinct and unresolved observation is classified properly
        self.assertIsNotNone(self.conn.execute("SELECT 1 FROM configurations WHERE config_id='tesla.model-3.highland.standard-rwd.my2023.bev'").fetchone())
        self.assertIsNotNone(self.conn.execute("SELECT 1 FROM configurations WHERE config_id='tesla.model-3.pre-highland.standard-range-plus.rwd.my2021.bev'").fetchone())
        unres = self.conn.execute("SELECT identity_status FROM configurations WHERE config_id='tesla.model-3.standard-rwd.bev'").fetchone()
        self.assertIsNotNone(unres)
        self.assertEqual(unres["identity_status"], "UNRESOLVED_OBSERVATION")
        # R01: Model Y Pre-Juniper 2021 and 2024 do not collide
        self.assertIsNotNone(self.conn.execute("SELECT 1 FROM configurations WHERE config_id='tesla.model-y.pre-juniper.standard-rwd.my2021.bev'").fetchone())
        self.assertIsNotNone(self.conn.execute("SELECT 1 FROM configurations WHERE config_id='tesla.model-y.pre-juniper.standard-rwd.my2024.bev'").fetchone())

    def test_f02_tesla_model3_eigengewicht_not_conflated_with_adac_curb(self) -> None:
        row = self.conn.execute(
            "SELECT at_own_weight_kg, curb_weight_kg FROM configurations WHERE config_id='tesla.model-3.highland.standard-rwd.my2023.bev'"
        ).fetchone()
        self.assertIsNotNone(row)
        self.assertIsNone(row["at_own_weight_kg"])
        self.assertEqual(row["curb_weight_kg"], 1847.0)

    def test_f03_model_y_standard_rwd_does_not_inherit_max_range_consumption(self) -> None:
        for cid in ("tesla.model-y.juniper.standard-rwd.my2025.bev", "tesla.model-y.juniper.standard-rwd.bev"):
            row = self.conn.execute(
                "SELECT measured_consumption_kwh_100km FROM configurations WHERE config_id=?", (cid,)
            ).fetchone()
            self.assertIsNotNone(row, f"Missing {cid}")
            self.assertIsNone(row["measured_consumption_kwh_100km"])

    def test_r02_no_issue93_make_contamination_and_unique_obs_ids(self) -> None:
        obs = self.nexus["observations"]
        self.assertEqual(len({o["obs_id"] for o in obs}), len(obs))
        bad_peugeot = [
            o for o in obs
            if o.get("make") == "Peugeot" and any(k in str(o.get("variant", "")).lower() for k in ("grande panda", "corsa"))
        ]
        self.assertEqual(bad_peugeot, [])

    def test_r03_all_nexus_payload_digests_verified(self) -> None:
        self.assertEqual(self.nexus["digest_mismatch_issues"], [])
        self.assertEqual(self.nexus["digest_verified_issues"], self.nexus["eligible_issues_count"])

    def test_f04_no_electric_power_on_pure_ice_vehicles(self) -> None:
        bad = self.conn.execute(
            """
            SELECT config_id, powertrain, electric_peak_power_kw, electric_continuous_power_kw
            FROM configurations
            WHERE powertrain IN ('ICE Petrol', 'ICE Diesel', 'ICE')
              AND (electric_peak_power_kw IS NOT NULL OR electric_continuous_power_kw IS NOT NULL)
            """
        ).fetchall()
        self.assertEqual(len(bad), 0, f"Pure ICE vehicles have electric power populated: {[dict(r) for r in bad]}")

    def test_f06_and_f07_strict_public_only_and_s024_isolation(self) -> None:
        self.assertEqual(self.nexus["scope"], "PUBLIC_ONLY")
        self.assertFalse(self.nexus.get("owner_authorized_issues"))
        self.assertGreater(self.nexus["eligible_issues_count"], self.nexus["issues_contributing_observations"])

        raw_nexus = NEXUS_JSON_PATH.read_text(encoding="utf-8")
        raw_inv = INV_JSON_PATH.read_text(encoding="utf-8")
        for needle in ("LOCAL_ONLY", "282:", "#282"):
            self.assertEqual(raw_nexus.count(needle), 0, f"Found {needle} in nexus_public_observations.json")
            self.assertEqual(raw_inv.count(needle), 0, f"Found {needle} in consolidated_vehicle_inventory.json")

        for blocked in (213, 216, 218, 222, 223, 224):
            hits = self.conn.execute(
                "SELECT COUNT(*) FROM spec_assertions WHERE source_id LIKE ? OR source_id LIKE ?",
                (f"{blocked}:%", f"%#{blocked}%"),
            ).fetchone()[0]
            self.assertEqual(hits, 0, f"Blocked S024 issue {blocked} leaked into spec_assertions")


if __name__ == "__main__":
    unittest.main()
