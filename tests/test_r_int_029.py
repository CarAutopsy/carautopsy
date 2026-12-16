"""Regression tests for R-INT-029 (top-200 research batches 6-7, R-INT-025 pilot rules)."""
from __future__ import annotations
import json, sqlite3, subprocess, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INV = ROOT / "data/inventory/consolidated_vehicle_inventory.json"
DB = ROOT / "data/inventory/carautopsy.db"
DIGEST = ROOT / "data/inventory/rosetta_r_int_029_digest.json"
TOP200 = ROOT / "data/autobahn/top200_de_at_ch.json"
BASE_COMMIT = "98b52d8b"  # head of PR #381, the pre-ingest ledger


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
        c = self.by_id["polestar.4.long-range-single-motor-rear-motor-200-kw-272-ps-rwd-9-kwh-nutzbar.bev"]
        self.assertEqual(c["powertrain"], "BEV")
        self.assertEqual(c["make"], "Polestar")
        self.assertEqual(c["specs"].get("electric_peak_power_kw"), 200.0)
        self.assertEqual(c["specs"].get("battery_usable_kwh"), 94.0)
        self.assertEqual(c["specs"].get("at_own_weight_kg"), 2230.0)
        self.assertEqual(c["spec_confidence"].get("electric_peak_power_kw"), "secondary")
        self.assertIn("electric_peak_power_kw", c.get("needs_research_fields", []))
        mos = {(m["market"], m["price_value"]) for m in c.get("market_observations", [])
               if str(m.get("source_id", "")).startswith("R-INT-029")}
        self.assertIn(("AT", 59990.0), mos)
        self.assertIn(("DE", 61900.0), mos)

    def test_new_phev_config_has_values(self):
        c = self.by_id["toyota.rav4.2-5-plug-in-hybrid-200-kw-272-ps-fwd-stufenlose-cvt-automatik-22-7-kwh-brutto-eaer-137.phev"]
        self.assertEqual(c["powertrain"], "PHEV")
        self.assertEqual(c["specs"].get("system_power_kw"), 200.0)
        self.assertEqual(c["specs"].get("battery_usable_kwh"), 22.7)
        # PHEV weighted CO2 lands in the weighted field the AT engine reads.
        self.assertEqual(c["specs"].get("wltp_co2_weighted_g_km"), 30.0)
        self.assertIn("wltp_co2_weighted_g_km", c.get("needs_research_fields", []))

    def test_new_ice_config_has_values_and_tax_fields(self):
        c = self.by_id["bmw.z4.sdrive20i-145-kw-197-ps-2-0-r4-benzin-rwd-6-gang-manuell-8-gang-steptronic-sport.ice-petrol"]
        self.assertEqual(c["powertrain"], "ICE Petrol")
        self.assertEqual(c["specs"].get("combustion_power_kw"), 145.0)
        # ICE CO2 + fuel consumption go to the existing spec fields the AT/DE engines use.
        self.assertEqual(c["specs"].get("wltp_co2_g_km"), 162.5)
        self.assertEqual(c["specs"].get("wltp_consumption_l_100km"), 7.25)
        # displacement is stored as the engine_displacement_cm3 assertion (DE tax path).
        disp = [a["value"] for a in c.get("spec_assertions", [])
                if a["field"] == "engine_displacement_cm3" and str(a.get("source_id", "")).startswith("R-INT-029")]
        self.assertIn(1998.0, disp)
        # pure ICE keeps no electric power
        self.assertIsNone(c["specs"].get("electric_peak_power_kw"))
        self.assertIsNone(c["specs"].get("electric_continuous_power_kw"))

    def test_existing_config_got_a_filled_field(self):
        c = self.by_id["audi.q7.diesel-mild-hybrid-180-kw-245-ps-automatik-quattro.awd.ice-diesel"]
        # ADAC Leergewicht (EU) 2455 kg -> at_own_weight_kg minus the 75 kg driver.
        self.assertEqual(c["specs"].get("at_own_weight_kg"), 2380.0)
        self.assertTrue(str(c["spec_provenance"].get("at_own_weight_kg", "")).startswith("R-INT-029:"))
        self.assertIn(c["spec_confidence"].get("at_own_weight_kg"), ("secondary", "secondary-low"))
        self.assertIn("at_own_weight_kg", c.get("needs_research_fields", []))
        disp = [a["value"] for a in c.get("spec_assertions", [])
                if a["field"] == "engine_displacement_cm3" and str(a.get("source_id", "")) == "R-INT-029"]
        self.assertIn(2967.0, disp)

    def test_ch_price_stored_with_chf(self):
        # Research batches 6-7 record no CH price (the researcher stored none), so nothing may
        # be fabricated. The CH storage contract stays proven on the ledger: every CH-market
        # list observation carries currency CHF - including the R-INT-028 one that must survive
        # this ingest - and every R-INT-029 observation is AT/DE in EUR.
        ch = [m for c in self.inv["configurations"] for m in c.get("market_observations", [])
              if m.get("market") == "CH"]
        self.assertTrue(ch)
        self.assertTrue(all(m["currency"] == "CHF" for m in ch))
        astra = self.by_id["opel.astra.l-seit-2021-facelift-2026.start-hybrid-145.fwd.ice-petrol"]
        ch28 = [m for m in astra.get("market_observations", [])
                if m.get("market") == "CH" and str(m.get("source_id", "")).startswith("R-INT-028")]
        self.assertTrue(any(m["currency"] == "CHF" and m["price_value"] == 35710.0 and m.get("price_date")
                            for m in ch28))
        r29 = [m for c in self.inv["configurations"] for m in c.get("market_observations", [])
               if str(m.get("source_id", "")).startswith("R-INT-029")]
        self.assertTrue(r29)
        self.assertTrue(all(m["market"] in ("AT", "DE") and m["currency"] == "EUR" for m in r29))

    def test_matched_trims_did_not_duplicate_hardware(self):
        # every matched trim filled an existing row; the digest records 16 matches and the
        # ledger must not hold a second row for the same hardware (e.g. MG HS PHEV, Jeep
        # Compass 1.2 e-Hybrid / 1.6 PHEV, Peugeot 5008 Hybrid/PHEV, Leapmotor T03).
        self.assertEqual(self.digest["summary"]["matched_trims"], 16)
        mg_phev = [c for c in self.inv["configurations"] if c["make"] == "MG"
                   and c["powertrain"] == "PHEV" and "hs" in c["model"].lower()]
        self.assertEqual(len(mg_phev), 1)
        self.assertEqual(mg_phev[0]["config_id"], "mg.hs-phev-comfort-luxury.standard.phev")
        compass = [c for c in self.inv["configurations"]
                   if c["make"] == "Jeep" and c["model"] == "Compass"]
        self.assertEqual(len(compass), 5)

    def test_no_config_id_lost_vs_baseline(self):
        raw = subprocess.run(["git", "show", f"{BASE_COMMIT}:data/inventory/consolidated_vehicle_inventory.json"],
                             cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=True).stdout
        base = json.loads(raw)
        base_ids = {c["config_id"] for c in base["configurations"]}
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

    def test_no_verified_value_changed_and_filled_counts_not_lower(self):
        # R-INT-029 never writes a verified value: every R-INT-029-sourced field is
        # non-verified and flagged needs_research.
        for c in self.inv["configurations"]:
            prov = c.get("spec_provenance") or {}
            conf = c.get("spec_confidence") or {}
            nr = c.get("needs_research_fields") or []
            for f, p in prov.items():
                if str(p).startswith("R-INT-029:"):
                    self.assertNotEqual(conf.get(f), "verified", (c["config_id"], f))
                    self.assertIn(f, nr, (c["config_id"], f))
        # the verified-field count: 311 before R-INT-031; the Renault 5 fold consolidated
        # duplicate verified pairs of folded rows onto the surviving canonical rows (311 -> 308); the R-INT-032 Renault fold retired the duplicate Scenic Iconic row (one verified GVW pair), 308 -> 307).
        verified = sum(1 for c in self.inv["configurations"]
                       for v in (c.get("spec_confidence") or {}).values() if v == "verified")
        self.assertEqual(verified, 295)  # R-INT-037 folds consolidated verified pairs
        # R-INT-031 folded duplicate rows, so per-row filled counts legitimately consolidate.
        # Nothing may be LOST: every spec field a baseline row carried must still have a
        # value on the row it resolves to, and every baseline price observation must still
        # exist (same market and value) on that row.
        raw = subprocess.run(["git", "show", f"{BASE_COMMIT}:data/inventory/consolidated_vehicle_inventory.json"],
                             cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=True).stdout
        base = json.loads(raw)
        for c in base["configurations"]:
            surv = self._resolve(c["config_id"])
            self.assertIsNotNone(surv, c["config_id"])
            for f, v in (c.get("specs") or {}).items():
                if v is None:
                    continue
                # R-INT-041 clears the 338 kW peak power on these two rows: it is the
                # Performance value, not a Long Range one, so it is not a lost datum.
                if f == "electric_peak_power_kw" and c["config_id"] in (
                        "tesla.model-3.pre-highland.long-range-awd.bev",
                        "tesla.model-y.pre-juniper.long-range-awd.2021-2023.bev"):
                    continue
                # R-INT-046 clears two implausible values (X5 i60 usable battery 141.2 kWh,
                # iX xDrive45 WLTP 58.9 kWh/100km): flagged needs_research, not lost data.
                if f == "battery_usable_kwh" and c["config_id"] == "bmw.x5.i-60-xdrive-g65-bev.awd.my2027.bev":
                    continue
                if f == "wltp_consumption_kwh_100km" and c["config_id"].startswith(
                        "bmw.ix.xdrive45-300-kw-408-ps-bev-94-8-kwh-netto-awd-1-"):
                    continue
                self.assertIsNotNone((surv.get("specs") or {}).get(f),
                                     f"{c['config_id']}.{f} lost on {surv['config_id']}")
            for m in (c.get("market_observations") or []):
                if m.get("price_value") is None:
                    continue
                kept = any(o.get("market") == m.get("market") and o.get("price_value") == m.get("price_value")
                           for o in (surv.get("market_observations") or []))
                self.assertTrue(kept, f"{c['config_id']} price {m.get('market')} {m.get('price_value')} lost")

    def test_top200_table_extended_not_recreated(self):
        top = json.loads(TOP200.read_text(encoding="utf-8"))
        self.assertEqual(len(top["models"]), 200)
        self.assertTrue(top.get("sources"))
        m = next(x for x in top["models"] if x["family"] == "RX6")
        self.assertEqual(m["rank"], 135)
        for k in ("de", "at", "ch"):
            self.assertIsInstance(m[k], int)
        # R-INT-028 entries (e.g. T-Roc rank 2) are still present untouched.
        m2 = next(x for x in top["models"] if x["family"] == "T-Roc")
        self.assertEqual(m2["rank"], 2)


if __name__ == "__main__":
    unittest.main()
