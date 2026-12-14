"""Regression tests for OPERATION ROSETTA R-INT-016 (1-Field-Away TCO Promotion + Public Gaps)."""
from __future__ import annotations

import json
import sqlite3
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INV_PATH = ROOT / "data/inventory/consolidated_vehicle_inventory.json"
DB_PATH = ROOT / "data/inventory/carautopsy.db"
MATRIX_PATH = ROOT / "data/inventory/tco_readiness_matrix.json"
DIGEST_PATH = ROOT / "data/inventory/rosetta_r_int_016_digest.json"
STAGED_PATH = ROOT / "data/inventory/rosetta_r_int_016_staged_observations.json"


class RInt016IntakeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not INV_PATH.exists() or not DB_PATH.exists() or not MATRIX_PATH.exists():
            raise unittest.SkipTest("Consolidated inventory artifacts not present")
        if not DIGEST_PATH.exists() or not STAGED_PATH.exists():
            raise unittest.SkipTest("R-INT-016 digest/staged artifacts not present")
        cls.inv = json.loads(INV_PATH.read_text(encoding="utf-8"))
        cls.matrix = json.loads(MATRIX_PATH.read_text(encoding="utf-8"))
        cls.digest = json.loads(DIGEST_PATH.read_text(encoding="utf-8"))
        cls.staged = json.loads(STAGED_PATH.read_text(encoding="utf-8"))
        cls.is_public = cls.inv.get("nexus_scope") == "PUBLIC_ONLY"
        cls.by_id = {c["config_id"]: c for c in cls.inv["configurations"]}
        cls.merged = {}
        for c in cls.inv["configurations"]:
            for m in (c.get("merged_from") or []):
                cls.merged[m] = c["config_id"]
        cls.conn = sqlite3.connect(str(DB_PATH))

    @classmethod
    def tearDownClass(cls) -> None:
        if hasattr(cls, "conn"):
            cls.conn.close()

    def _resolve(self, cid: str):
        # R-INT-031 folded the overlapping Renault 5 rows into canonical trims; the old
        # ids stay resolvable via merged_from.
        if cid in self.by_id:
            return self.by_id[cid]
        surv = self.merged.get(cid)
        return self.by_id.get(surv) if surv else None

    def test_p1_austrian_hard_boundary_fields_remain_null(self) -> None:
        for cid in (
            "volkswagen.id-3.id-3-neo-trend.rwd.bev",
            "tesla.model-3.highland.standard-rwd.bev",
            "skoda.enyaq.facelift-2025.85.rwd.suv.my2025.bev",
        ):
            cfg = self.by_id.get(cid)
            self.assertIsNotNone(cfg, f"Missing P1 AT Eigengewicht target {cid}")
            # Pilot mode (R-INT-025): filled values (if any) carry confidence != verified.
            _aow = cfg["specs"].get("at_own_weight_kg")
            if _aow is not None:
                self.assertNotEqual(cfg.get("spec_confidence", {}).get("at_own_weight_kg"), "verified", f"AT Eigengewicht verified value must stay NULL for {cid}")
                self.assertIn("at_own_weight_kg", cfg.get("needs_research_fields") or [], f"AT Eigengewicht filled value must need research for {cid}")

        for cid in (
            "tesla.model-y.juniper.long-range-rwd.bev",
            "tesla.model-y.juniper.standard-rwd.bev",
            "fiat.600e.600-elektro-icon.bev",
            "fiat.600e.600-elektro-pop.bev",
        ):
            cfg = self.by_id.get(cid)
            self.assertIsNotNone(cfg, f"Missing P1 AT GVW target {cid}")
            # The AT hard boundary: the research packet itself never writes a GVW.
            self.assertFalse([a for a in cfg["spec_assertions"] if a["field"] == "gross_vehicle_weight_kg" and a["source_kind"] == "RESEARCH PACKET PUBLIC_ONLY"], f"AT GVW must not come from the research packet for {cid}")
            pinned = {  # one car, one ID: the merged Juniper cars keep exactly the GVW their earlier sources evidenced
                "tesla.model-y.juniper.long-range-rwd.bev": (2445.0, [("NEXUS PUBLIC_ONLY", "281:tesla.model-y.juniper.long-range-rwd")]),
                "tesla.model-y.juniper.standard-rwd.bev": (2416.0, [("Canonical catalogue", "catalog:tesla.model-y.hinterradantrieb.rwd.json"),
                                                             ("NEXUS PUBLIC_ONLY", "281:tesla.model-y.juniper.standard-rwd")]),
            }
            if cid in pinned:
                value, sources = pinned[cid]
                self.assertEqual(cfg["specs"]["gross_vehicle_weight_kg"], value, cid)
                self.assertEqual(sorted((a["source_kind"], a["source_id"]) for a in cfg["spec_assertions"] if a["field"] == "gross_vehicle_weight_kg"), sources, cid)
            else:
                _gvw = cfg["specs"].get("gross_vehicle_weight_kg")
                if _gvw is not None:
                    self.assertNotEqual(cfg.get("spec_confidence", {}).get("gross_vehicle_weight_kg"), "verified", cid)
                    self.assertIn("gross_vehicle_weight_kg", cfg.get("needs_research_fields") or [], cid)

    def test_p2_de_gvw_promotions_and_p3_de_uvp_promotions(self) -> None:
        expected_gvw = {
            "mercedes-benz.cla-200-elektrisch-mma-800v.standard.rwd.bev": 2500.0,
            "mercedes-benz.cla-250-elektrisch-mma-800v.standard.rwd.bev": 2510.0,
            "mercedes-benz.cla-350-4matic-elektrisch-mma-800v.standard.awd.bev": 2575.0,
            "renault.r5.i-e-tech-elektrisch-seit-2024.evolution-e-tech-elektrisch-120-urban-range.my2026.bev": 1865.0,
            "kia.ev6.cv-pe-2025-2026.air-62-9-kwh-rwd-125-kw.crossover-suv.my2026.bev": 2405.0,
            "kia.ev6.cv-pe-2025-2026.earth-63-0-kwh-rwd-125-kw.crossover-suv.my2026.bev": 2405.0,
            "kia.ev6.cv-pe-2025-2026.air-84-0-kwh-rwd-168-kw.crossover-suv.my2026.bev": 2495.0,
            "kia.ev6.cv-pe-2025-2026.gt-line-84-0-kwh-rwd-168-kw.crossover-suv.my2026.bev": 2495.0,
            "kia.ev6.cv-pe-2025-2026.air-84-0-kwh-awd-239-kw.crossover-suv.my2026.bev": 2600.0,
            "kia.ev6.cv-pe-2025-2026.gt-line-84-0-kwh-awd-239-kw.crossover-suv.my2026.bev": 2600.0,
            "nissan.leaf.gen3-2026.engage-75-kwh.fwd.my2026.bev": 2400.0,
            "nissan.leaf.gen3-2026.advance-75-kwh.fwd.my2026.bev": 2400.0,
            "nissan.leaf.gen3-2026.evolve-75-kwh.fwd.my2026.bev": 2400.0,
        }
        if not self.is_public:
            expected_gvw["nissan.leaf-gen-3-ze2a-ab-03-2026-current-vs-gen-2-ze1-discontinued.leaf-gen-3-ze2a-engage-52-kwh-at-2026.bev"] = 2305.0

        for cid, gvw in expected_gvw.items():
            cfg = self._resolve(cid)
            self.assertIsNotNone(cfg, cid)
            self.assertEqual(cfg["specs"].get("gross_vehicle_weight_kg"), gvw, cid)

        expected_de_uvp = {
            "volkswagen.id-3.id-3-neo-trend.rwd.bev": 33995.0,
            "renault.r5.i-e-tech-elektrisch-seit-2024.evolution-e-tech-elektrisch-120-urban-range.fwd.bev": 26490.0,
            "renault.megane.i-e-tech-elektrisch-seit-2022.techno-e-tech-elektrisch-220.fwd.bev": 35250.0,
            "tesla.model-3.highland.long-range-rwd.bev": 44990.0,
            "tesla.model-3.highland.long-range-awd.bev": 49990.0,
            "tesla.model-3.highland.performance.bev": 58490.0,
            "skoda.enyaq.60-suv.bev": 43490.0,
            "skoda.enyaq.rs-suv.bev": 59440.0,
            "skoda.enyaq.coup-85-selection.bev": 53690.0,
            "skoda.elroq.60.bev": 42390.0,
            "skoda.elroq.rs.bev": 55240.0,
            "renault.r4.i-e-tech-elektrisch-seit-2025.evolution-e-tech-elektrisch-120-urban-range.fwd.bev": 27690.0,
            "kia.ev3.sv.air-standard-range.suv.my2027.bev": 36190.0,
            "peugeot.2008.elektro-156-51-kwh.bev": 40700.0,
            "citroen.c3-aircross.elektro-113ps-standard-range.bev": 26640.0,
            "citroen.c3-aircross.elektro-113ps-extended-range.bev": 30840.0,
        }
        for cid, price in expected_de_uvp.items():
            cfg = self._resolve(cid)
            self.assertIsNotNone(cfg, cid)
            de_prices = [m["price_value"] for m in cfg["market_observations"] if m.get("market") == "DE"]
            self.assertIn(price, de_prices, cid)

        tiers = self.matrix.get("counts_by_tier") or {}
        tco_ready_total = tiers.get("TCO_READY_AT", 0) + tiers.get("TCO_READY_DE", 0) + tiers.get("TCO_READY_AT_AND_DE", 0)
        self.assertGreaterEqual(tco_ready_total, 70 if not self.is_public else 58)

    def test_p4_gap_closures_and_staged_exclusions(self) -> None:
        gap_names = [g["canonical_family"] for g in self.inv.get("family_gaps") or []]
        self.assertEqual(gap_names, ["Dongfeng Mage"])
        self.assertEqual(self.inv["summary"]["first100_families_without_configs"], 1)

        mg3 = self.by_id.get("mg.mg3-hybrid.zp22-2024-2026.hybrid-143-kw-74-kw-ice.fwd.hatchback.my2026.hev")
        self.assertIsNotNone(mg3)
        self.assertEqual(mg3["specs"].get("gross_vehicle_weight_kg"), 1733.0)
        self.assertIsNone(mg3["specs"].get("at_own_weight_kg"))

        explorer_cfgs = [c for c in self.inv["configurations"] if c["make"] == "Ford" and c["model"] == "Explorer EV"]
        self.assertGreaterEqual(len(explorer_cfgs), 4)
        buzz_bev = [c for c in self.inv["configurations"] if c["make"] == "Volkswagen" and c["model"] == "ID.Buzz" and c.get("powertrain") == "BEV"]
        self.assertGreaterEqual(len(buzz_bev), 5)

        mage_cfgs = [c for c in self.inv["configurations"] if c["make"] == "Dongfeng" and "Mage" in c["model"]]
        self.assertEqual(mage_cfgs, [])
        staged_ids = {s["id"] for s in self.staged.get("staged_items") or []}
        self.assertTrue({"R16-P1-AT-BOUNDARY", "R16-P3-R5-CONFLICT", "R16-P4-MG3-SECONDARY", "R16-DONGFENG-BALTIC"}.issubset(staged_ids))

    def test_sqlite_integrity_and_foreign_keys(self) -> None:
        self.assertEqual(self.conn.execute("PRAGMA integrity_check").fetchall(), [("ok",)])
        self.assertEqual(self.conn.execute("PRAGMA foreign_key_check").fetchall(), [])


if __name__ == "__main__":
    unittest.main()
