"""Regression tests for OPERATION ROSETTA R-INT-020 (hybrid/ICE ingest)."""
from __future__ import annotations

import json
import sqlite3
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INV_PATH = ROOT / "data/inventory/consolidated_vehicle_inventory.json"
DB_PATH = ROOT / "data/inventory/carautopsy.db"
DIGEST_PATH = ROOT / "data/inventory/rosetta_r_int_020_digest.json"


class RInt020Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not INV_PATH.exists() or not DB_PATH.exists():
            raise unittest.SkipTest("artifacts not present")
        if not DIGEST_PATH.exists():
            raise unittest.SkipTest("R-INT-020 digest not present")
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
        self.assertEqual(self.digest.get("schema_version"), "carautopsy.r_int_020_digest.v1")
        self.assertEqual(self.digest["summary"]["rows_ingested"], 97)
        self.assertEqual(self.digest["summary"]["primary_values"], 93)
        self.assertEqual(self.digest["summary"]["secondary_values"], 4)

    def test_no_rejected_values(self):
        # Tiggo 8 CO2 from autoscout24.es (56) should not be in spec_assertions
        rows = self.conn.execute(
            "SELECT COUNT(*) FROM spec_assertions WHERE source_id='ROSETTA-R-INT-020' AND field_name='wltp_co2_g_km' AND value_num=56"
        ).fetchone()[0]
        self.assertEqual(rows, 0)

    def test_jaecoo7_phev_co2_weighted(self):
        cfg = self.by_id["jaecoo.7.phev-4x2.fwd.phev"]
        self.assertEqual(cfg["specs"].get("wltp_co2_weighted_g_km"), 54.0)

    def test_tiggo8_specs(self):
        cfg = self.by_id["chery.tiggo-8.phev-7-seater.phev"]
        self.assertEqual(cfg["specs"].get("wltp_co2_weighted_g_km"), 56.0)
        self.assertEqual(cfg["specs"].get("wltp_consumption_l_100km"), 2.5)
        self.assertEqual(cfg["specs"].get("wltp_consumption_kwh_100km"), 15.5)
        self.assertEqual(cfg["specs"].get("wltp_range_km"), 90.0)

    def test_secondary_not_canonical(self):
        # OMODA 5 HEV and OMODA 9 kW should not be in spec_assertions
        for cid in ("omoda.5-hybrid-shs-comfort-premium.standard.hev",
                    "omoda.9.phev.awd.phev"):
            cfg = self.by_id.get(cid)
            if cfg is None:
                continue
            promoted = [a for a in (cfg.get("spec_assertions") or [])
                        if a.get("field") == "combustion_power_kw"
                        and a.get("source_id") == "ROSETTA-R-INT-020"]
            self.assertEqual(promoted, [], f"{cid}: secondary kW must not be canonical")

    def test_at_prices_have_date(self):
        for c in self.inv["configurations"]:
            for mo in (c.get("market_observations") or []):
                if mo.get("source_id") == "R-INT-020" or "R-INT-020" in (mo.get("source_ids") or []):
                    self.assertIsNotNone(mo.get("price_date"), f"{c['config_id']}: null price_date")

    def test_at_own_weight_untouched(self):
        # at_own_weight_kg should not be written from R-INT-020
        rows = self.conn.execute(
            "SELECT COUNT(*) FROM spec_assertions WHERE source_id='ROSETTA-R-INT-020' AND field_name='at_own_weight_kg'"
        ).fetchone()[0]
        self.assertEqual(rows, 0)

    def test_sqlite_integrity(self):
        self.assertEqual(self.conn.execute("PRAGMA integrity_check").fetchone()[0], "ok")
        fk = self.conn.execute("PRAGMA foreign_key_check").fetchall()
        self.assertEqual(fk, [])

    def test_new_spec_fields_exist(self):
        cols = [r[1] for r in self.conn.execute("PRAGMA table_info(configurations)").fetchall()]
        for f in ("wltp_co2_g_km", "wltp_co2_weighted_g_km", "fuel_type", "phev_discharged_l_100km"):
            self.assertIn(f, cols, f"missing column {f}")

    def test_not_sold_market_status(self):
        for cid in ("jaecoo.7.hev.hev", "jaecoo.7.phev-4x4.awd.phev"):
            cfg = self.by_id.get(cid)
            if cfg is not None:
                self.assertEqual(cfg.get("market_status"), "not_offered_in_AT")


if __name__ == "__main__":
    unittest.main()