"""Regression tests for R-INT-023 EU5 cleanup."""
from __future__ import annotations

import json
import sqlite3
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INV_PATH = ROOT / "data/inventory/consolidated_vehicle_inventory.json"
DB_PATH = ROOT / "data/inventory/carautopsy.db"


class RInt023Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inv = json.loads(INV_PATH.read_text(encoding="utf-8"))
        cls.by_id = {c["config_id"]: c for c in cls.inv["configurations"]}
        cls.conn = sqlite3.connect(str(DB_PATH))

    @classmethod
    def tearDownClass(cls):
        cls.conn.close()

    def test_makes_list(self):
        import sys
        sys.path.insert(0, str(ROOT / "scripts"))
        import shadow_pack
        for m in ("RENAULT", "SKODA", "VOLKSWAGEN", "BMW", "MERCEDES-BENZ"):
            self.assertIn(m, shadow_pack.MAKES)

    def test_powertrain_label_mapping(self):
        # Strom / Elektrizitaet -> BEV via POWERTRAIN_MAP
        import sys
        sys.path.insert(0, str(ROOT / "scripts"))
        import consolidate_vehicle_inventory as c
        self.assertEqual(c.POWERTRAIN_MAP.get("strom"), "BEV")
        self.assertEqual(c.POWERTRAIN_MAP.get("elektrizitaet"), "BEV")
        self.assertEqual(c.POWERTRAIN_MAP.get("super/strom"), "PHEV")
        self.assertEqual(c.POWERTRAIN_MAP.get("super"), "ICE Petrol")

    def test_wrong_rows(self):
        x1 = "bmw.x1-sdrive18i-steptronic-100-kw-136-ps-petrol-fwd-xdrive30e-240-kw-326-ps-phev-awd.x1-sdrive18i-steptronic-100-kw-136-ps-petrol-fwd-xdrive30e-240-kw-326-ps-phev-awd.bev"
        cfg = self.by_id[x1]
        self.assertEqual(cfg.get("market_status"), "quarantined")
        self.assertNotEqual(cfg.get("powertrain"), "BEV")
        clio = "renault.clio.evolution-tce-115-my26-84-kw-115-ps-6-speed-manual-petrol.bev"
        self.assertEqual(self.by_id[clio].get("powertrain"), "ICE Petrol")

    def test_enyaq_couple_not_folded(self):
        # both families still present
        enyaq = [r[0] for r in self.conn.execute("SELECT config_id FROM configurations WHERE lower(model)='enyaq'").fetchall()]
        coupe = [r[0] for r in self.conn.execute("SELECT config_id FROM configurations WHERE lower(model)='enyaq coupe'").fetchall()]
        self.assertGreater(len(enyaq), 0)
        self.assertGreater(len(coupe), 0)

    def test_elroq_85_derived(self):
        cid = "skoda.elroq-85-77-kwh-net-210-kw-max-89-kw-30-min-my2026.standard.bev"
        cfg = self.by_id[cid]
        self.assertEqual(cfg["specs"].get("battery_usable_kwh"), 77.0)
        self.assertEqual(cfg["specs"].get("electric_peak_power_kw"), 210.0)
        self.assertEqual(cfg["specs"].get("electric_continuous_power_kw"), 89.0)


if __name__ == "__main__":
    unittest.main()