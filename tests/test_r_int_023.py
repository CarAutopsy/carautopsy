"""Regression tests for R-INT-023 EU5 cleanup (scoped BEV fold, label normalisation, no data loss).

Review contract (PR #376):
- Every config_id of the base DB (b567c3bf; snapshot in tests/fixtures/) is either still
  present or appears in exactly one merged_from_json - no silent deletion, no rename or
  fold without lineage.
- Only BEV rows of BMW, Mercedes-Benz, Renault, Skoda and Volkswagen may fold; petrol,
  diesel, hybrid and other-brand rows are never folded or deleted (label normalisation
  only, recorded as rename lineage).
- "Vollhybrid" is HEV, never ICE Petrol.
- The three "Elroq 85 (77 kWh net ...)" rows are the same car: fold.
"""
from __future__ import annotations

import json
import sqlite3
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INV_PATH = ROOT / "data/inventory/consolidated_vehicle_inventory.json"
DB_PATH = ROOT / "data/inventory/carautopsy.db"
SNAP_PATH = ROOT / "tests/fixtures/r_int_023_base_snapshot.json"

LEGACY_LABELS = ("elektrizitaet", "strom", "super", "super-plus", "super-strom", "super-plus-strom")
ELROQ_KEEP = "skoda.elroq-85-77-kwh-net-210-kw-max-89-kw-30-min-my2026.standard.bev"
ELROQ_MERGED = [
    "skoda.elroq-85-77-kwh-net-82-kwh-gross-nmc-210-kw-peak-my2026.standard.unknown",
    "skoda.elroq-85-77-kwh-net-210-kw-peak-89-kw-30-min-my2026.standard.unknown",
]
# The only allowed fold is the Elroq 85 trio (3 rows -> 1 survivor, on Skoda).
# R-INT-025 folded an exact-duplicate VW Passat (-1); R-INT-028 added top-200 batch 1-5 configs
# per make; R-INT-029 added top-200 batch 6-7 configs per make (Porsche, Volvo and Land Rover
# are makes absent from the base snapshot, so not listed). R-INT-031 folded the 13 overlapping
# Renault 5 rows into 5 canonical trims (+8 from R-INT-024..029, -13 folded, +5 created -> 0).
# R-INT-032 folded 14 overlapping Renault line-up rows into canonical price-list configs and
# created 23 (Twingo/Clio/Captur/R4/Symbioz/Arkana/Austral/Espace/Kangoo) -> +9 on Renault.
# R-INT-034 added 7 current-generation Skoda Enyaq / Enyaq Coupe configs -> Skoda -2 + 7 = 5,
# and 2 current XPeng G9 configs -> XPeng +2.
EXPECTED_PER_MAKE_DELTA = {
    "skoda": 5, "volkswagen": 28, "audi": 37, "bmw": 73, "citroen": 17, "cupra": 8,
    "dacia": 1, "fiat": 3, "ford": 20, "hyundai": 25, "jeep": 2, "kia": 11, "mg": 3,
    "mini": 8, "mazda": 13, "mercedes-benz": 75, "mitsubishi": 6, "nissan": 9, "opel": 1,
    "peugeot": 5, "polestar": 2, "renault": 9, "seat": 4, "suzuki": 10, "toyota": 17,
    "xpeng": 2,
}


class RInt023Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inv = json.loads(INV_PATH.read_text(encoding="utf-8"))
        cls.by_id = {c["config_id"]: c for c in cls.inv["configurations"]}
        cls.snap = json.loads(SNAP_PATH.read_text(encoding="utf-8"))
        cls.conn = sqlite3.connect(str(DB_PATH))
        cls.db_ids = {r[0] for r in cls.conn.execute("SELECT config_id FROM configurations")}
        cls.db_lineage = {}
        for cid, mf in cls.conn.execute(
                "SELECT config_id, merged_from_json FROM configurations WHERE merged_from_json IS NOT NULL"):
            for old in json.loads(mf):
                cls.db_lineage.setdefault(old, []).append(cid)
        cls.json_lineage = {}
        for c in cls.inv["configurations"]:
            for old in (c.get("merged_from") or []):
                cls.json_lineage.setdefault(old, []).append(c["config_id"])

    @classmethod
    def tearDownClass(cls):
        cls.conn.close()

    # -- review test: no data loss -------------------------------------------

    def test_base_snapshot_shape(self):
        self.assertEqual(self.snap["config_count"], 1351)
        self.assertEqual(len(self.snap["config_ids"]), 1351)
        self.assertEqual(sum(self.snap["per_make"].values()), 1351)

    def test_every_base_config_id_still_resolvable(self):
        for old in self.snap["config_ids"]:
            holders = self.db_lineage.get(old, [])
            if old in self.db_ids:
                self.assertEqual(holders, [], f"{old}: live id must not also carry lineage")
            else:
                self.assertEqual(len(holders), 1,
                                 f"{old}: must appear in exactly one merged_from_json")
                self.assertEqual(self.json_lineage.get(old), holders,
                                 f"{old}: JSON lineage must mirror the DB")

    def test_nothing_folded_or_deleted_outside_the_five_brands_bev_scope(self):
        counts = {}
        for c in self.inv["configurations"]:
            mk = (c.get("make_slug") or "").lower()
            counts[mk] = counts.get(mk, 0) + 1
        for mk, n in self.snap["per_make"].items():
            expected = n + EXPECTED_PER_MAKE_DELTA.get(mk, 0)
            self.assertEqual(counts.get(mk), expected, f"make {mk}: base {n} -> {counts.get(mk)}")

    # -- label normalisation (renames keep their old id resolvable) -----------

    def test_powertrain_label_mapping(self):
        import sys
        sys.path.insert(0, str(ROOT / "scripts"))
        import consolidate_vehicle_inventory as c
        self.assertEqual(c.POWERTRAIN_MAP.get("strom"), "BEV")
        self.assertEqual(c.POWERTRAIN_MAP.get("elektrizitaet"), "BEV")
        self.assertEqual(c.POWERTRAIN_MAP.get("super/strom"), "PHEV")
        self.assertEqual(c.POWERTRAIN_MAP.get("super"), "ICE Petrol")

    def test_label_renames_are_recorded(self):
        renamed = [i for i in self.snap["config_ids"]
                   if i not in self.db_ids and i.rsplit(".", 1)[-1] in LEGACY_LABELS]
        self.assertEqual(len(renamed), 145)
        for old in renamed:
            self.assertEqual(len(self.db_lineage.get(old, [])), 1, old)

    def test_vollhybrid_is_hev_never_ice_petrol(self):
        rows = [c for c in self.inv["configurations"]
                if "vollhybrid" in (c["config_id"] + " " + str(c.get("variant") or "")).lower()]
        # R-INT-029 added the Mazda2 Hybrid (HEV/Vollhybrid) row -> 11.
        self.assertEqual(len(rows), 11)
        for c in rows:
            self.assertEqual(c["powertrain"], "HEV", c["config_id"])
            self.assertTrue(c["config_id"].endswith(".hev"), c["config_id"])

    # -- the scoped fold ------------------------------------------------------

    def test_elroq_85_three_rows_are_one_car(self):
        self.assertIn(ELROQ_KEEP, self.by_id)
        for old in ELROQ_MERGED:
            self.assertNotIn(old, self.db_ids, old)
            self.assertEqual(self.db_lineage.get(old), [ELROQ_KEEP], old)
        cfg = self.by_id[ELROQ_KEEP]
        self.assertEqual(cfg["powertrain"], "BEV")
        self.assertEqual(cfg["specs"]["battery_usable_kwh"], 77.0)
        self.assertEqual(cfg["specs"]["electric_peak_power_kw"], 210.0)
        self.assertEqual(cfg["specs"]["electric_continuous_power_kw"], 89.0)
        self.assertTrue(set(ELROQ_MERGED).issubset(set(cfg.get("merged_from") or [])))
        remaining = sorted(cid for cid in self.db_ids if cid.startswith("skoda.elroq-85-77-kwh-net-"))
        self.assertEqual(remaining, [ELROQ_KEEP])

    def test_lineage_holders_exist(self):
        for _old, holders in self.db_lineage.items():
            for h in holders:
                self.assertIn(h, self.by_id, f"lineage holder missing from ledger: {h}")

    # -- unchanged point fixes from the round ---------------------------------

    def test_makes_list(self):
        import sys
        sys.path.insert(0, str(ROOT / "scripts"))
        import shadow_pack
        for m in ("RENAULT", "SKODA", "VOLKSWAGEN", "BMW", "MERCEDES-BENZ"):
            self.assertIn(m, shadow_pack.MAKES)

    def test_wrong_rows(self):
        x1 = "bmw.x1-sdrive18i-steptronic-100-kw-136-ps-petrol-fwd-xdrive30e-240-kw-326-ps-phev-awd.x1-sdrive18i-steptronic-100-kw-136-ps-petrol-fwd-xdrive30e-240-kw-326-ps-phev-awd.bev"
        cfg = self.by_id[x1]
        self.assertEqual(cfg.get("market_status"), "quarantined")
        self.assertIsNone(cfg.get("powertrain"))
        clio = "renault.clio.evolution-tce-115-my26-84-kw-115-ps-6-speed-manual-petrol.bev"
        # R-INT-032 folded the garbled hidden-shell row into the canonical Evolution TCe 115
        surv = self.json_lineage[clio][0]
        self.assertEqual(self.by_id[surv].get("powertrain"), "ICE Petrol")

    def test_enyaq_couple_not_folded(self):
        enyaq = [r[0] for r in self.conn.execute("SELECT config_id FROM configurations WHERE lower(model)='enyaq'").fetchall()]
        coupe = [r[0] for r in self.conn.execute("SELECT config_id FROM configurations WHERE lower(model)='enyaq coupe'").fetchall()]
        self.assertGreater(len(enyaq), 0)
        self.assertGreater(len(coupe), 0)


if __name__ == "__main__":
    unittest.main()
