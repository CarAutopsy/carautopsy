"""Regression tests for OPERATION ROSETTA R-INT-017 (Database Gap-Fill & Public OEM Quick Wins)."""
from __future__ import annotations

import json
import sqlite3
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INV_PATH = ROOT / "data/inventory/consolidated_vehicle_inventory.json"
DB_PATH = ROOT / "data/inventory/carautopsy.db"
MATRIX_PATH = ROOT / "data/inventory/tco_readiness_matrix.json"
DIGEST_PATH = ROOT / "data/inventory/rosetta_r_int_017_digest.json"
STAGED_PATH = ROOT / "data/inventory/rosetta_r_int_017_staged_observations.json"


class RInt017IntakeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not INV_PATH.exists() or not DB_PATH.exists() or not MATRIX_PATH.exists():
            raise unittest.SkipTest("Consolidated inventory artifacts not present")
        if not DIGEST_PATH.exists() or not STAGED_PATH.exists():
            raise unittest.SkipTest("R-INT-017 digest/staged artifacts not present")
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

    def _resolve_id(self, cid):
        return self.merged.get(cid, cid)

    def _resolve(self, cid):
        return self.by_id.get(self._resolve_id(cid))

    @classmethod
    def tearDownClass(cls) -> None:
        if hasattr(cls, "conn"):
            cls.conn.close()

    def _de_prices(self, cid: str) -> list[float]:
        return [m["price_value"] for m in self.by_id[cid]["market_observations"] if m.get("market") == "DE"]

    def _at_prices(self, cid: str) -> list[float]:
        return [m["price_value"] for m in self.by_id[cid]["market_observations"] if m.get("market") == "AT"]

    def test_digest_independence_and_schema(self) -> None:
        self.assertIs(self.digest.get("independent_of_submitter"), True)
        self.assertEqual(self.digest.get("schema_version"), "carautopsy.r_int_017_digest.v1")
        self.assertEqual(self.staged.get("work_order"), "R-INT-017")
        self.assertEqual(self.digest["summary"]["p1_at_fields_promoted"], 0)

    def test_fiat_at_uvp_promoted_gvw_stays_null(self) -> None:
        for cid, price in (
            ("fiat.600e.600-elektro-icon.bev", 34900.0),
            ("fiat.600e.600-elektro-pop.bev", 33400.0),
        ):
            cfg = self.by_id[cid]
            self.assertIn(price, self._at_prices(cid), cid)
            # Pilot mode (R-INT-025): GVW may be filled as derived; verified value stays null.
            _gvw = cfg["specs"].get("gross_vehicle_weight_kg")
            if _gvw is not None:
                self.assertNotEqual(cfg.get("spec_confidence", {}).get("gross_vehicle_weight_kg"), "verified", f"Fiat AT GVW verified value must stay NULL for {cid}")
                self.assertIn("gross_vehicle_weight_kg", cfg.get("needs_research_fields") or [], f"Fiat AT GVW filled value must need research for {cid}")
            self.assertEqual(cfg["specs"].get("battery_usable_kwh"), 51.0, cid)
            self.assertEqual(cfg["specs"].get("battery_gross_kwh"), 54.0, cid)
            self.assertEqual(cfg["specs"].get("electric_peak_power_kw"), 115.0, cid)
            self.assertEqual(cfg["specs"].get("at_own_weight_kg"), 1520.0, cid)

    def test_de_gvw_promotions(self) -> None:
        expected_gvw = {
            "mg.im5.100-kwh-premium.rwd.bev": 2640.0,
            "mg.im5.100-kwh-premium-awd.bev": 2730.0,
            "kia.ev6.cv-pe-2025-2026.gt-84-0-kwh-awd-448-kw.crossover-suv.my2026.bev": 2660.0,
            "kia.ev3.58-3-kwh-air.bev": 2270.0,
            "kia.ev3.58-3-kwh-earth.bev": 2270.0,
            "kia.ev3.81-4-kwh-air.bev": 2355.0,
        }
        for cid, gvw in expected_gvw.items():
            cfg = self._resolve(cid)
            self.assertIsNotNone(cfg, cid)
            self.assertEqual(cfg["specs"].get("gross_vehicle_weight_kg"), gvw, cid)

    def test_de_uvp_promotions(self) -> None:
        expected_de_uvp = {
            "skoda.enyaq.85-suv.bev": 50990.0,
            "skoda.enyaq.85-selection-suv.bev": 50990.0,
            "skoda.enyaq.85x-suv.bev": 53790.0,
            "skoda.enyaq.85x-selection-suv.bev": 53790.0,
            "skoda.enyaq.coup-85.bev": 53690.0,
            "skoda.enyaq.85x-sportline.bev": 57270.0,
            "skoda.elroq.85.bev": 46890.0,
            "skoda.elroq.85x.bev": 49190.0,
            "citroen.c5-aircross.elektro-210-standard-range.bev": 42590.0,
            "citroen.c5-aircross.elektro-230-long-range.bev": 49690.0,
            "bmw.ix1.u11.edrive20.bev": 49400.0,
            "bmw.ix1.u11.xdrive30.bev": 56600.0,
            "kia.ev3.58-3-kwh-air.bev": 36190.0,
            "kia.ev3.58-3-kwh-earth.bev": 38490.0,
            "kia.ev3.81-4-kwh-air.bev": 41590.0,
        }
        for cid, price in expected_de_uvp.items():
            rid = self._resolve_id(cid)
            self.assertIn(price, self._de_prices(rid), cid)

    def test_hygiene_spec_fills(self) -> None:
        expected = {
            "bmw.ix1.u11.edrive20.bev": {"electric_continuous_power_kw": 68.0, "battery_usable_kwh": 65.2},
            "bmw.ix1.u11.xdrive30.bev": {"electric_continuous_power_kw": 110.0, "battery_usable_kwh": 65.0},
            "citroen.c5-aircross.elektro-210-standard-range.bev": {"battery_usable_kwh": 73.0, "battery_gross_kwh": 78.0},
            "citroen.c5-aircross.elektro-230-long-range.bev": {"battery_usable_kwh": 97.0, "battery_gross_kwh": 104.0},
        }
        for cid, fills in expected.items():
            cfg = self._resolve(cid)
            self.assertIsNotNone(cfg, cid)
            for k, v in fills.items():
                self.assertEqual(cfg["specs"].get(k), v, f"{cid}.{k}")

    def test_ford_explorer_de_my27_75_ladder(self) -> None:
        ladder = {
            "ford.explorer-ev.my27-75.style-standard-range-58-kwh-rwd-140-kw.my2027.bev": (39900.0, 70.0, 58.0),
            "ford.explorer-ev.my27-75.select-extended-range-79-kwh-rwd-210-kw.my2027.bev": (49900.0, 89.0, 79.0),
            "ford.explorer-ev.my27-75.select-extended-range-77-kwh-awd-250-kw.my2027.bev": (53900.0, 119.0, 77.0),
            "ford.explorer-ev.my27-75.premium-standard-range-58-kwh-rwd-140-kw.my2027.bev": (46100.0, 70.0, 58.0),
            "ford.explorer-ev.my27-75.premium-extended-range-79-kwh-rwd-210-kw.my2027.bev": (52100.0, 89.0, 79.0),
            "ford.explorer-ev.my27-75.premium-extended-range-77-kwh-awd-250-kw.my2027.bev": (56100.0, 119.0, 77.0),
        }
        for cid, (price, cont, bat) in ladder.items():
            cfg = self.by_id.get(cid)
            self.assertIsNotNone(cfg, f"Missing Ford DE MY27.75 ladder config {cid}")
            self.assertIn(price, self._de_prices(cid), cid)
            self.assertEqual(cfg["specs"].get("electric_continuous_power_kw"), cont, cid)
            self.assertEqual(cfg["specs"].get("battery_usable_kwh"), bat, cid)
            # Pilot mode (R-INT-025): GVW may be filled as inferred; verified value stays null.
            _gvw = cfg["specs"].get("gross_vehicle_weight_kg")
            if _gvw is not None:
                self.assertNotEqual(cfg.get("spec_confidence", {}).get("gross_vehicle_weight_kg"), "verified", f"Ford DE GVW verified value must stay NULL for {cid}")
                # R-INT-033 consensus fills (>=2 sources within 2 %) are settled; every
                # other fill must keep needing research.
                if (cfg.get("spec_confidence") or {}).get("gross_vehicle_weight_kg") != "secondary":
                    self.assertIn("gross_vehicle_weight_kg", cfg.get("needs_research_fields") or [], f"Ford DE GVW filled value must need research for {cid}")
            # R-INT-033 filled the AT WLTP from the round-10 research (EU specs,
            # flagged needs_research); the DE range-only source must still never fill it.
            w_val = cfg["specs"].get("wltp_consumption_kwh_100km")
            if w_val is not None:
                w_prov = str((cfg.get("spec_provenance") or {}).get("wltp_consumption_kwh_100km") or "")
                self.assertIn("R-INT-033", w_prov, f"Ford WLTP filled from an unexpected source for {cid}: {w_prov}")
                w_conf = (cfg.get("spec_confidence") or {}).get("wltp_consumption_kwh_100km")
                if w_conf != "secondary":   # consensus fills are settled (needs_research=false)
                    self.assertIn("wltp_consumption_kwh_100km", cfg.get("needs_research_fields") or [],
                                  f"single-source WLTP fill must need research for {cid}")
        # C8: no DE price cross-bound onto AT20250901 / MY27.25 editions
        for cid in (
            "ford.explorer-ev.at20250901.style-standard-range-52-kwh-rwd-125-kw.my2026.bev",
            "ford.explorer-ev.at20250901.extended-range-77-kwh-rwd-210-kw.my2026.bev",
            "ford.explorer-ev.at20250901.extended-range-79-kwh-awd-250-kw.my2026.bev",
            "ford.explorer-ev.my27-25.style-standard-range-58-kwh-rwd-140-kw.my2027.bev",
        ):
            self.assertEqual(self._de_prices(cid), [], f"DE price must not cross-bind onto {cid}")

    def test_staged_holds_and_zero_fabrication(self) -> None:
        staged_ids = {s["id"] for s in self.staged.get("staged_items") or []}
        self.assertTrue(
            {"R17-FIAT-AT-GVW", "R17-FORD-DE-GVW-WLTP", "R17-KIA-EV6-30MIN", "R17-SKODA-BATTERY-JS", "R17-HYUNDAI-KONA-TRIM-MISMATCH", "R17-AT-BOUNDARY-CARRYFORWARD"}.issubset(staged_ids)
        )
        for s in self.staged.get("staged_items") or []:
            if s["type"] in ("FIELD_HELD_NULL", "JS_GATED_FETCH", "TRIM_MISMATCH_HELD"):
                self.assertTrue(s.get("missing_reason"), f"staged item {s['id']} lacks missing_reason")
        # EV6 continuous power stays NULL (42 kW secondary candidate excluded)
        for cid in (
            "kia.ev6.cv-pe-2025-2026.air-62-9-kwh-rwd-125-kw.crossover-suv.my2026.bev",
            "kia.ev6.cv-pe-2025-2026.gt-line-84-0-kwh-awd-239-kw.crossover-suv.my2026.bev",
        ):
            self.assertIsNone(self.by_id[cid]["specs"].get("electric_continuous_power_kw"), cid)
        # Skoda JS-gated battery: R-INT-026 round 8 quoted the official Škoda technical-data PDF
        # ("82 (77)"), so the value is now filled as a researched secondary value that needs
        # research — never a fabricated verified value. Where still NULL it stays NULL.
        for cid in ("skoda.enyaq.85-suv.bev", "skoda.elroq.85x.bev"):
            _bat = self.by_id[cid]["specs"].get("battery_usable_kwh")
            if _bat is not None:
                self.assertNotEqual(self.by_id[cid].get("spec_confidence", {}).get("battery_usable_kwh"), "verified", cid)
                self.assertIn("battery_usable_kwh", self.by_id[cid].get("needs_research_fields") or [], cid)
        # Hyundai Kona AT-trim configs: no DE binding
        for cid in (
            "hyundai.kona.kona-ii-sx2-my26.elektro-go-64-8-kwh-150-kw-204-ps-k6eg2.unknown",
            "hyundai.kona.kona-ii-sx2-my26.elektro-prestige-line-64-8-kwh-150-kw-204-ps-k6ep2.unknown",
            "hyundai.kona.kona-ii-sx2-my26.elektro-smart-line-48-6-kwh-99-kw-135-ps-k6es1.unknown",
        ):
            self.assertEqual(self._de_prices(cid), [], cid)
        # R-INT-016 AT P1 boundary unchanged
        for cid in (
            "volkswagen.id-3.neo-50-kwh-life.bev",
            "tesla.model-3.highland.standard-rwd.bev",
            "skoda.enyaq.facelift-2025.85.rwd.suv.my2025.bev",
        ):
            cfg = self.by_id.get(cid)
            if cfg is None:
                continue
            # Pilot mode (R-INT-025): filled values (if any) carry confidence != verified.
            _aow = cfg["specs"].get("at_own_weight_kg")
            if _aow is not None:
                self.assertNotEqual(cfg.get("spec_confidence", {}).get("at_own_weight_kg"), "verified", cid)
                self.assertIn("at_own_weight_kg", cfg.get("needs_research_fields") or [], cid)
        for cid in (
            "tesla.model-y.juniper.long-range-rwd.bev",
            "tesla.model-y.juniper.standard-rwd.bev",
        ):
            # The AT hard boundary: the research packet itself never writes a GVW.
            self.assertFalse([a for a in self.by_id[cid]["spec_assertions"] if a["field"] == "gross_vehicle_weight_kg" and a["source_kind"] == "RESEARCH PACKET PUBLIC_ONLY"], f"AT GVW must not come from the research packet for {cid}")
            pinned = {  # one car, one ID: the merged Juniper cars keep exactly the GVW their earlier sources evidenced
                "tesla.model-y.juniper.long-range-rwd.bev": (2445.0, [("NEXUS PUBLIC_ONLY", "281:tesla.model-y.juniper.long-range-rwd")]),
                "tesla.model-y.juniper.standard-rwd.bev": (2416.0, [("Canonical catalogue", "catalog:tesla.model-y.hinterradantrieb.rwd.json"),
                                                             ("NEXUS PUBLIC_ONLY", "281:tesla.model-y.juniper.standard-rwd")]),
            }
            if cid in pinned:
                value, sources = pinned[cid]
                self.assertEqual(self.by_id[cid]["specs"]["gross_vehicle_weight_kg"], value, cid)
                self.assertEqual(sorted((a["source_kind"], a["source_id"]) for a in self.by_id[cid]["spec_assertions"] if a["field"] == "gross_vehicle_weight_kg"), sources, cid)
            else:
                self.assertIsNone(self.by_id[cid]["specs"].get("gross_vehicle_weight_kg"), cid)

    def test_tco_ready_floor_and_sqlite_integrity(self) -> None:
        tiers = self.matrix.get("counts_by_tier") or {}
        tco_ready_total = tiers.get("TCO_READY_AT", 0) + tiers.get("TCO_READY_DE", 0) + tiers.get("TCO_READY_AT_AND_DE", 0)
        self.assertGreaterEqual(tco_ready_total, 70 if self.is_public else 70)
        self.assertEqual(self.conn.execute("PRAGMA integrity_check").fetchall(), [("ok",)])
        self.assertEqual(self.conn.execute("PRAGMA foreign_key_check").fetchall(), [])


if __name__ == "__main__":
    unittest.main()
