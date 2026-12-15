"""Regression tests for R-INT-031 (Renault 5 E-Tech: canonical trims + official AT prices).

The owner supplied the official AT price list (Renault Österreich Preisliste Renault 5
E-Tech, unverbindlich empfohlener Verkaufspreis, supplied by the owner 2026-12-14;
confidence verified, needs_research=false; brutto inkl. 20 % USt, NoVA-Satz 0 %; zzgl.
EUR 350 netto Auslieferungspauschale). The ledger must hold exactly five visible R5
trims (MY2026, BEV, FWD) with one current AT list-price observation each, every old R5
config_id must stay resolvable via merged_from, and specs per hardware (own weight, GVW,
WLTP, continuous power) must be shared across the trims of the same hardware.
"""
from __future__ import annotations

import json
import sqlite3
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INV = ROOT / "data/inventory/consolidated_vehicle_inventory.json"
DB = ROOT / "data/inventory/carautopsy.db"
DIGEST = ROOT / "data/inventory/rosetta_r_int_031_digest.json"

CANONICAL = {
    "renault.r5.evolution-120-ps-urban-range.fwd.my2026.bev": ("Evolution 120 PS urban range", 27590.00),
    "renault.r5.techno-120-ps-urban-range.fwd.my2026.bev": ("Techno 120 PS urban range", 29690.00),
    "renault.r5.techno-150-ps-comfort-range.fwd.my2026.bev": ("Techno 150 PS comfort range", 32690.00),
    "renault.r5.iconic-five-150-ps-comfort-range.fwd.my2026.bev": ("Iconic Five 150 PS comfort range", 34890.00),
    "renault.r5.roland-garros-150-ps-comfort-range.fwd.my2026.bev": ("Roland Garros 150 PS comfort range", 36590.00),
}
HARDWARE_URBAN_40 = {
    "electric_continuous_power_kw": 78.0, "electric_peak_power_kw": 90.0, "system_power_kw": 90.0,
    "battery_usable_kwh": 40.0, "wltp_consumption_kwh_100km": 14.1, "wltp_range_km": 315.0,
    "at_own_weight_kg": 1381.0, "gross_vehicle_weight_kg": 1865.0,
}
HARDWARE_COMFORT_52 = {
    "electric_continuous_power_kw": 78.0, "electric_peak_power_kw": 110.0, "system_power_kw": 110.0,
    "battery_usable_kwh": 52.0, "battery_gross_kwh": 55.2,
    "wltp_consumption_kwh_100km": 14.2, "wltp_range_km": 430.0,
    "at_own_weight_kg": 1524.0, "gross_vehicle_weight_kg": 1920.0,
}


class T(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inv = json.loads(INV.read_text(encoding="utf-8"))
        cls.by_id = {c["config_id"]: c for c in cls.inv["configurations"]}
        cls.digest = json.loads(DIGEST.read_text(encoding="utf-8"))
        cls.merged = {}
        for c in cls.inv["configurations"]:
            for m in (c.get("merged_from") or []):
                cls.merged[m] = c["config_id"]

    def _resolve(self, cid):
        if cid in self.by_id:
            return self.by_id[cid]
        surv = self.merged.get(cid)
        return self.by_id.get(surv) if surv else None

    # -- exactly five visible trims with the five owner-verified prices --------

    def test_exactly_five_visible_r5_trims(self):
        r5 = [c for c in self.inv["configurations"] if str(c["config_id"]).startswith("renault.r5.")]
        self.assertEqual(sorted(c["config_id"] for c in r5), sorted(CANONICAL))
        for c in r5:
            self.assertEqual(c.get("research_visibility"), "INTERNAL_PREVIEW", c["config_id"])
            self.assertFalse(c.get("hidden_shell"), c["config_id"])

    def test_trim_identity_my2026_bev_fwd(self):
        for cid, (trim, _price) in CANONICAL.items():
            c = self.by_id[cid]
            self.assertEqual(c["make"], "Renault", cid)
            self.assertEqual(c["model"], "Renault 5 E-Tech", cid)
            self.assertEqual(c["trim"], trim, cid)
            self.assertEqual(c["variant"], trim, cid)
            self.assertEqual(c["model_year"], 2026, cid)
            self.assertEqual(c["powertrain"], "BEV", cid)
            self.assertEqual(c["drivetrain"], "FWD", cid)
            self.assertEqual((c["body_style"] or "").lower(), "hatchback", cid)
            self.assertEqual(c["identity_status"], "RESOLVED_CONFIGURATION", cid)

    def test_one_current_at_list_observation_per_trim(self):
        for cid, (_trim, price) in CANONICAL.items():
            mos = self.by_id[cid].get("market_observations") or []
            current = [m for m in mos if m.get("market") == "AT" and "superseded_by" not in m]
            self.assertEqual(len(current), 1, (cid, current))
            mo = current[0]
            self.assertEqual(mo["price_value"], price, cid)
            self.assertEqual(mo["price_basis"], "list", cid)
            self.assertEqual(mo["price_date"], "2026-12", cid)
            self.assertEqual(mo["currency"], "EUR", cid)
            self.assertEqual(mo["vat_status"], "brutto_incl_vat", cid)
            self.assertEqual(mo["source_id"], "R-INT-031", cid)
            self.assertIn("R-INT-031", mo.get("source_ids") or [], cid)
            self.assertEqual(mo.get("confidence"), "verified", cid)
            self.assertIn("supplied by the owner 2026-12-14", mo.get("note", ""), cid)
            self.assertIn("Renault Österreich Preisliste", mo.get("note", ""), cid)
            self.assertIn("NoVA-Satz 0 %", mo.get("note", ""), cid)
            self.assertIn("350 netto Auslieferungspauschale", mo.get("note", ""), cid)

    def test_older_at_prices_kept_as_history_but_superseded(self):
        for cid in CANONICAL:
            old = [m for m in self.by_id[cid].get("market_observations") or []
                   if m.get("market") == "AT" and m.get("source_id") != "R-INT-031"]
            for m in old:
                self.assertEqual(m.get("superseded_by"), "R-INT-031", (cid, m.get("source_id")))
                # history is intact: the value stays a number and the row keeps its basis
                self.assertIsInstance(m.get("price_value"), (int, float), (cid, m.get("source_id")))
                self.assertTrue(m.get("price_basis"), (cid, m.get("source_id")))

    # -- every old R5 config_id resolves --------------------------------------

    def test_every_old_r5_config_id_resolves(self):
        old_ids = [old for t in self.digest["trims"] for old in t["fold"]]
        self.assertEqual(len(old_ids), 13)
        for old in old_ids:
            self.assertNotIn(old, self.by_id, old)
            self.assertIn(old, self.merged, old)
            self.assertEqual(self.by_id[self.merged[old]]["make"], "Renault", old)
        # the lineage in SQLite mirrors the JSON
        conn = sqlite3.connect(f"file:{DB.as_posix()}?mode=ro", uri=True)
        try:
            db_lineage = {}
            for cid, mf in conn.execute("SELECT config_id, merged_from_json FROM configurations WHERE merged_from_json IS NOT NULL"):
                for old in json.loads(mf):
                    db_lineage.setdefault(old, []).append(cid)
        finally:
            conn.close()
        for old in old_ids:
            self.assertEqual(db_lineage.get(old), [self.merged[old]], old)

    # -- specs shared per hardware ---------------------------------------------

    def test_specs_shared_per_hardware(self):
        groups = {"urban-40": HARDWARE_URBAN_40, "comfort-52": HARDWARE_COMFORT_52}
        hw_of = {t["config_id"]: t["hardware"] for t in self.digest["trims"]}
        for cid, (_trim, _price) in CANONICAL.items():
            hw = groups[hw_of[cid]]
            for field, value in hw.items():
                self.assertEqual(self.by_id[cid]["specs"].get(field), value, f"{cid}.{field}")

    def test_created_rows_carry_hardware_from_the_techno_150_row(self):
        techno = self.by_id["renault.r5.techno-150-ps-comfort-range.fwd.my2026.bev"]
        for cid in ("renault.r5.iconic-five-150-ps-comfort-range.fwd.my2026.bev",
                    "renault.r5.roland-garros-150-ps-comfort-range.fwd.my2026.bev"):
            c = self.by_id[cid]
            for field, value in HARDWARE_COMFORT_52.items():
                self.assertEqual(c["specs"].get(field), value, f"{cid}.{field}")
                self.assertEqual(c["specs"].get(field), techno["specs"].get(field), f"{cid}.{field}")
            # the copied values are marked as sibling inferences, never "verified"
            for field in HARDWARE_COMFORT_52:
                prov = c["spec_provenance"].get(field, "")
                if prov.startswith("inferred:sibling_hardware:"):
                    self.assertEqual(c["spec_confidence"].get(field), "inferred", f"{cid}.{field}")
                    self.assertIn(field, c.get("needs_research_fields") or [], f"{cid}.{field}")
            self.assertTrue(
                any("inferred:sibling_hardware:renault.r5.techno-150-ps-comfort-range.fwd.my2026.bev"
                    in str(p) for p in (c.get("spec_provenance") or {}).values()),
                cid,
            )

    def test_iconic_five_and_roland_garros_are_new_rows(self):
        iconic = self.by_id["renault.r5.iconic-five-150-ps-comfort-range.fwd.my2026.bev"]
        self.assertEqual(iconic["merged_from"], [])
        rg = self.by_id["renault.r5.roland-garros-150-ps-comfort-range.fwd.my2026.bev"]
        self.assertIn("renault.r5.i-e-tech-elektrisch-seit-2024.roland-garros-e-tech-elektrisch-150-comfort-range.fwd.bev",
                      rg.get("merged_from") or [])

    # -- ledger invariants ------------------------------------------------------

    def test_json_and_sqlite_agree_and_tesla_baseline_intact(self):
        conn = sqlite3.connect(f"file:{DB.as_posix()}?mode=ro", uri=True)
        try:
            db_ids = {r[0] for r in conn.execute("SELECT config_id FROM configurations")}
            db_r5 = [r[0] for r in conn.execute(
                "SELECT config_id FROM configurations WHERE config_id LIKE 'renault.r5.%'")]
            db_mo = conn.execute(
                "SELECT COUNT(*) FROM market_observations WHERE config_id LIKE 'renault.r5.%' "
                "AND market='AT' AND source_ids_json LIKE '%R-INT-031%'").fetchone()[0]
        finally:
            conn.close()
        self.assertEqual(db_ids, set(self.by_id))
        self.assertEqual(sorted(db_r5), sorted(CANONICAL))
        self.assertEqual(db_mo, 5)
        self.assertEqual(sum(1 for c in self.inv["configurations"] if c["make"] == "Tesla"), 26)

    def test_verified_hardware_values_are_kept(self):
        # the verified catalog values survive the fold on the Techno 150 row
        c = self.by_id["renault.r5.techno-150-ps-comfort-range.fwd.my2026.bev"]
        self.assertEqual(c["specs"]["at_own_weight_kg"], 1524.0)
        self.assertEqual(c["specs"]["gross_vehicle_weight_kg"], 1920.0)
        self.assertEqual(c["spec_confidence"]["at_own_weight_kg"], "verified")
        self.assertEqual(c["spec_confidence"]["gross_vehicle_weight_kg"], "verified")
        # the verified atlas GVW survives on the Roland Garros row (same value, own source)
        rg = self.by_id["renault.r5.roland-garros-150-ps-comfort-range.fwd.my2026.bev"]
        self.assertEqual(rg["specs"]["gross_vehicle_weight_kg"], 1920.0)
        self.assertEqual(rg["spec_confidence"]["gross_vehicle_weight_kg"], "verified")

    def test_price_source_recorded_in_the_digest(self):
        src = self.digest["source"]
        self.assertEqual(src["supplied_by"], "owner")
        self.assertEqual(src["supplied_date"], "2026-12-14")
        self.assertEqual(src["confidence"], "verified")
        self.assertFalse(src["needs_research"])
        prices = sorted((t["trim"], t["brutto_eur"]) for t in self.digest["trims"])
        self.assertEqual([p for _t, p in prices], [p for _t, p in sorted(CANONICAL.values())])
        self.assertEqual([t for t, _p in prices], [t for t, _p in sorted(CANONICAL.values())])


if __name__ == "__main__":
    unittest.main()
