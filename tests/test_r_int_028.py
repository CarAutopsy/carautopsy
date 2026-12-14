"""Regression tests for R-INT-028 (top-200 research batches 1-5, R-INT-025 pilot rules)."""
from __future__ import annotations
import json, sqlite3, subprocess, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INV = ROOT / "data/inventory/consolidated_vehicle_inventory.json"
DB = ROOT / "data/inventory/carautopsy.db"
DIGEST = ROOT / "data/inventory/rosetta_r_int_028_digest.json"
TOP200 = ROOT / "data/autobahn/top200_de_at_ch.json"
BASE_COMMIT = "e254042c"  # head of PR #380, the pre-ingest ledger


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

    def test_new_bev_config_has_values(self):
        c = self.by_id["bmw.i4.edrive40-gran-coup-250-kw-340-ps.rwd.my2026.bev"]
        self.assertEqual(c["powertrain"], "BEV")
        self.assertEqual(c["specs"].get("electric_peak_power_kw"), 250.0)
        self.assertEqual(c["specs"].get("battery_usable_kwh"), 81.3)
        self.assertEqual(c["specs"].get("at_own_weight_kg"), 2120.0)
        self.assertEqual(c["spec_confidence"].get("electric_peak_power_kw"), "secondary")
        self.assertIn("electric_peak_power_kw", c.get("needs_research_fields", []))

    def test_new_phev_config_has_values(self):
        c = self.by_id["audi.a6.avant-e-hybrid-quattro-220-kw-299-ps-s-tronic-7-gang-c9-ab-07-2025.awd.my2025.phev"]
        self.assertEqual(c["powertrain"], "PHEV")
        self.assertEqual(c["specs"].get("system_power_kw"), 220.0)
        self.assertEqual(c["specs"].get("battery_usable_kwh"), 22.0)
        # PHEV weighted CO2 lands in the weighted field the AT engine reads.
        self.assertEqual(c["specs"].get("wltp_co2_weighted_g_km"), 52.5)
        self.assertIn("wltp_co2_weighted_g_km", c.get("needs_research_fields", []))

    def test_new_ice_config_has_values_and_tax_fields(self):
        c = self.by_id["audi.a1.sportback-30-tfsi-116-6-gang-my26.fwd.my2026.ice-petrol"]
        self.assertEqual(c["powertrain"], "ICE Petrol")
        self.assertEqual(c["specs"].get("combustion_power_kw"), 85.0)
        # ICE CO2 + fuel consumption go to the existing spec fields the AT/DE engines use.
        self.assertEqual(c["specs"].get("wltp_co2_g_km"), 123.0)
        self.assertEqual(c["specs"].get("wltp_consumption_l_100km"), 5.45)
        # displacement is stored as the engine_displacement_cm3 assertion (DE tax path).
        disp = [a["value"] for a in c.get("spec_assertions", [])
                if a["field"] == "engine_displacement_cm3" and str(a.get("source_id", "")).startswith("R-INT-028")]
        self.assertIn(999.0, disp)
        # pure ICE keeps no electric power
        self.assertIsNone(c["specs"].get("electric_peak_power_kw"))

    def test_existing_config_got_a_filled_field(self):
        c = self.by_id["audi.a3-sportback.benzin-110-kw-150-ps-schaltgetriebe.fwd.ice-petrol"]
        # own weight was empty before R-INT-028; now filled, labelled and flagged.
        self.assertEqual(c["specs"].get("at_own_weight_kg"), 1325.0)
        self.assertTrue(str(c["spec_provenance"].get("at_own_weight_kg", "")).startswith("R-INT-028:"))
        self.assertIn(c["spec_confidence"].get("at_own_weight_kg"), ("secondary", "secondary-low"))
        self.assertIn("at_own_weight_kg", c.get("needs_research_fields", []))

    def test_ch_price_stored_with_chf(self):
        c = self.by_id["opel.astra.l-seit-2021-facelift-2026.start-hybrid-145.fwd.ice-petrol"]
        ch = [m for m in c.get("market_observations", [])
              if m.get("market") == "CH" and str(m.get("source_id", "")).startswith("R-INT-028")]
        self.assertTrue(any(m["currency"] == "CHF" and m["price_value"] == 35710.0 and m.get("price_date") for m in ch))

    def test_no_config_id_lost_vs_baseline(self):
        raw = subprocess.run(["git", "show", f"{BASE_COMMIT}:data/inventory/consolidated_vehicle_inventory.json"],
                             cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=True).stdout
        base_ids = {c["config_id"] for c in json.loads(raw)["configurations"]}
        now_ids = set(self.by_id)
        # R-INT-031 folded the 13 overlapping Renault 5 rows into 5 canonical trims; a base
        # id counts as kept when it is still its own row or resolves via merged_from.
        lost = [cid for cid in base_ids
                if cid not in now_ids and self.merged.get(cid) not in now_ids]
        self.assertEqual(lost, [], f"lost ids: {sorted(lost)[:10]}")
        # every digest fill target still resolves (own row or the row it was folded into)
        for e in self.digest["fills"]:
            self.assertIsNotNone(self._resolve(e["config_id"]), e["config_id"])
        # JSON and SQLite agree; Tesla baseline intact.
        conn = sqlite3.connect(f"file:{DB.as_posix()}?mode=ro", uri=True)
        try:
            db_ids = {r[0] for r in conn.execute("SELECT config_id FROM configurations")}
        finally:
            conn.close()
        self.assertEqual(db_ids, now_ids)
        self.assertEqual(sum(1 for c in self.inv["configurations"] if c["make"] == "Tesla"), 26)

    def test_no_verified_value_changed(self):
        # R-INT-028 never writes a verified value: every R-INT-028-sourced field is non-verified
        # and flagged needs_research.
        for c in self.inv["configurations"]:
            prov = c.get("spec_provenance") or {}
            conf = c.get("spec_confidence") or {}
            nr = c.get("needs_research_fields") or []
            for f, p in prov.items():
                if str(p).startswith("R-INT-028:"):
                    self.assertNotEqual(conf.get(f), "verified", (c["config_id"], f))
                    self.assertIn(f, nr, (c["config_id"], f))
        # the verified-field count: 311 before R-INT-031; the Renault 5 fold consolidated
        # duplicate verified pairs of folded rows onto the surviving canonical rows (311 -> 308); the R-INT-032 Renault fold retired the duplicate Scenic Iconic row (one verified GVW pair), 308 -> 307).
        verified = sum(1 for c in self.inv["configurations"]
                       for v in (c.get("spec_confidence") or {}).values() if v == "verified")
        self.assertEqual(verified, 295)  # R-INT-037 folds consolidated verified pairs

    def test_top200_table_stored_with_sources(self):
        top = json.loads(TOP200.read_text(encoding="utf-8"))
        self.assertEqual(len(top["models"]), 200)
        self.assertTrue(top.get("sources"))
        m = next(x for x in top["models"] if x["family"] == "T-Roc")
        self.assertEqual(m["rank"], 2)
        for k in ("de", "at", "ch"):
            self.assertIsInstance(m[k], int)


if __name__ == "__main__":
    unittest.main()
