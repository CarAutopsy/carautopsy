"""Regression tests for R-INT-032 (Renault line-up Austria from the official price lists, round 9).

Round-9 vetting (derive-inputs/RESEARCH_ROUND9_RENAULT_VETTING_2026-12-14.md): the Gemini
rows are the official renault.at price lists (PRIMARY), DeepSeek rows fill only the listed
gaps (secondary + needs_research), merged multi-trim/multi-engine rows are rejected. The
ledger must hold one canonical config per price-list row (model x trim x engine) with one
current AT list-price observation, overlapping old rows folded (every old config_id still
resolvable via merged_from), unmatched rows marked market_status historical, hybrids
labelled HEV/MHEV/PHEV (never "ICE"), and the five R-INT-031 Renault 5 rows untouched.
"""
from __future__ import annotations

import json
import sqlite3
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INV = ROOT / "data/inventory/consolidated_vehicle_inventory.json"
DB = ROOT / "data/inventory/carautopsy.db"
DIGEST = ROOT / "data/inventory/rosetta_r_int_032_digest.json"
BASE_COMMIT = "c2ffc0d7"  # head of R-INT-031 (feat/r-int-031-renault5-prices), the pre-R-INT-032 ledger

CANONICAL_MODELS = {
    "Renault 4 E-Tech", "Renault 5 E-Tech", "Twingo E-Tech", "Megane E-Tech",
    "Scenic E-Tech", "Clio", "Captur", "Symbioz", "Arkana", "Austral", "Rafale",
    "Espace", "Kangoo",
}

# the three prices the work order pins
PINNED_PRICES = {
    "renault.clio.vi-sechste-generation.evolution-tce-115.fwd.my2026.ice-petrol": 19990.00,
    "renault.megane.i-e-tech-elektrisch-seit-2022.techno-e-tech-elektrisch-220.fwd.bev": 38490.00,
    "renault.r4.i-e-tech-elektrisch-seit-2025.iconic-e-tech-elektrisch-150-comfort-range.fwd.bev": 36790.00,
}

# price-list rows ingested with an odd-cent brutto price (vetting rule 2)
ODD_CENT = {
    "renault.clio.vi-sechste-generation.techno-tce-115-edc.fwd.my2026.ice-petrol": 23796.83,
    "renault.clio.vi-sechste-generation.esprit-alpine-tce-115-edc.fwd.my2026.ice-petrol": 25780.95,
    "renault.captur.ii-aktuelle-baureihe-generationsbezeichnung-im-dokument-nicht-ausgewiesen.techno-mild-hybrid-140-edc.fwd.my2026.ice-petrol": 29260.47,
    "renault.symbioz.i.evolution-full-hybrid-160.fwd.my2026.ice-petrol": 31908.19,
}

R5_ROWS = [
    "renault.r5.evolution-120-ps-urban-range.fwd.my2026.bev",
    "renault.r5.techno-120-ps-urban-range.fwd.my2026.bev",
    "renault.r5.techno-150-ps-comfort-range.fwd.my2026.bev",
    "renault.r5.iconic-five-150-ps-comfort-range.fwd.my2026.bev",
    "renault.r5.roland-garros-150-ps-comfort-range.fwd.my2026.bev",
]
R5_PRICES = {
    "renault.r5.evolution-120-ps-urban-range.fwd.my2026.bev": 27590.0,
    "renault.r5.techno-120-ps-urban-range.fwd.my2026.bev": 29690.0,
    "renault.r5.techno-150-ps-comfort-range.fwd.my2026.bev": 32690.0,
    "renault.r5.iconic-five-150-ps-comfort-range.fwd.my2026.bev": 34890.0,
    "renault.r5.roland-garros-150-ps-comfort-range.fwd.my2026.bev": 36590.0,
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
                cls.merged.setdefault(m, c["config_id"])

    def _resolve(self, cid):
        if cid in self.by_id:
            return self.by_id[cid]
        surv = self.merged.get(cid)
        return self.by_id.get(surv) if surv else None

    def _current_at(self, cid):
        row = self.by_id[cid]
        return [m for m in (row.get("market_observations") or [])
                if m.get("market") == "AT" and "superseded_by" not in m]

    # -- the pinned prices -------------------------------------------------------

    def test_clio_evolution_tce_115_is_19990(self):
        cid = "renault.clio.vi-sechste-generation.evolution-tce-115.fwd.my2026.ice-petrol"
        current = self._current_at(cid)
        self.assertEqual(len(current), 1, (cid, current))
        self.assertEqual(current[0]["price_value"], PINNED_PRICES[cid], cid)
        self.assertEqual(current[0]["price_basis"], "list", cid)
        self.assertEqual(current[0]["source_id"], "R-INT-032", cid)
        self.assertEqual(current[0]["confidence"], "secondary-official", cid)

    def test_megane_techno_220_comfort_range_is_38490(self):
        cid = "renault.megane.i-e-tech-elektrisch-seit-2022.techno-e-tech-elektrisch-220.fwd.bev"
        current = self._current_at(cid)
        self.assertEqual(len(current), 1, (cid, current))
        self.assertEqual(current[0]["price_value"], PINNED_PRICES[cid], cid)
        self.assertEqual(current[0]["price_basis"], "list", cid)
        self.assertEqual(current[0]["price_date"], "2026-11-02", cid)
        self.assertIn("0 % NoVA", current[0]["note"], cid)

    def test_renault_4_iconic_150_comfort_range_is_36790(self):
        cid = "renault.r4.i-e-tech-elektrisch-seit-2025.iconic-e-tech-elektrisch-150-comfort-range.fwd.bev"
        current = self._current_at(cid)
        self.assertEqual(len(current), 1, (cid, current))
        self.assertEqual(current[0]["price_value"], PINNED_PRICES[cid], cid)
        self.assertEqual(current[0]["price_basis"], "list", cid)
        self.assertEqual(current[0]["price_date"], "2026-10-16", cid)

    # -- one current AT list observation per priced config -----------------------

    def test_one_current_at_list_observation_per_priced_config(self):
        for c in self.digest["configs"]:
            if not c.get("price"):
                continue
            current = self._current_at(c["config_id"])
            self.assertEqual(len(current), 1, (c["config_id"], current))
            mo = current[0]
            self.assertEqual(mo["price_value"], float(c["price"]["gross_eur"]), c["config_id"])
            self.assertEqual(mo["price_basis"], "list", c["config_id"])
            self.assertEqual(mo["currency"], "EUR", c["config_id"])
            self.assertEqual(mo["vat_status"], "brutto_incl_vat", c["config_id"])
            self.assertEqual(mo["price_date"], c["price"]["price_date"], c["config_id"])
            self.assertEqual(mo["source_id"], "R-INT-032", c["config_id"])
            self.assertIn("R-INT-032", mo.get("source_ids") or [], c["config_id"])
            self.assertEqual(mo.get("confidence"), c["price"]["confidence"], c["config_id"])
            self.assertIn("needs_research", mo.get("note", ""), c["config_id"])
            self.assertEqual(mo.get("kind"), "list_price_observation", c["config_id"])

    def test_older_at_prices_kept_as_history_but_superseded(self):
        for c in self.digest["configs"]:
            if not c.get("price"):
                continue
            old = [m for m in self.by_id[c["config_id"]].get("market_observations") or []
                   if m.get("market") == "AT" and m.get("source_id") != "R-INT-032"]
            for m in old:
                self.assertEqual(m.get("superseded_by"), "R-INT-032",
                                 (c["config_id"], m.get("source_id")))
                self.assertIsInstance(m.get("price_value"), (int, float),
                                      (c["config_id"], m.get("source_id")))

    def test_odd_cent_prices_are_flagged(self):
        for cid, value in ODD_CENT.items():
            current = self._current_at(cid)
            self.assertEqual(len(current), 1, (cid, current))
            self.assertEqual(current[0]["price_value"], value, cid)
            self.assertEqual(current[0]["confidence"], "secondary", cid)
            self.assertIn("odd-cent price, check list", current[0]["note"], cid)
            self.assertIn("needs_research=true", current[0]["note"], cid)

    def test_deepseek_fills_are_secondary(self):
        for cid in ("renault.espace.techno-full-hybrid-e-tech-200.fwd.hev",
                    "renault.espace.esprit-alpine-full-hybrid-e-tech-200.fwd.hev",
                    "renault.espace.iconic-full-hybrid-e-tech-200.fwd.hev",
                    "renault.arkana.equilibre-mild-hybrid-140-edc.fwd.mhev",
                    "renault.arkana.r-s-line-tce-140-edc.fwd.ice-petrol",
                    "renault.austral.i-seit-2022.techno-mild-hybrid-150-automatik.fwd.mhev",
                    "renault.austral.i-seit-2022.iconic-full-hybrid-e-tech-200.fwd.hev",
                    "renault.kangoo.techno-tce-130.fwd.ice-petrol"):
            current = self._current_at(cid)
            self.assertEqual(len(current), 1, (cid, current))
            self.assertEqual(current[0]["confidence"], "secondary", cid)
            self.assertIn("DeepSeek round 9", current[0]["note"], cid)

    # -- hybrids are HEV / MHEV / PHEV, never ICE --------------------------------

    def test_hybrid_is_hev_not_ice(self):
        for c in self.digest["configs"]:
            row = self.by_id[c["config_id"]]
            self.assertEqual(row["powertrain"], c["powertrain"], c["config_id"])
        # no Renault row with a hybrid engine label may stay "ICE"
        for row in self.inv["configurations"]:
            if row.get("make_slug") != "renault":
                continue
            label = (str(row.get("variant") or "") + " " + str(row.get("trim") or "")).lower()
            pt = row.get("powertrain")
            if "full hybrid" in label or "e-tech hybrid" in label or "e-tech full" in label:
                self.assertEqual(pt, "HEV", row["config_id"])
            elif "mild hybrid" in label:
                self.assertIn(pt, ("MHEV", "HEV"), row["config_id"])
            elif "plug-in" in label or "hyper hybrid" in label:
                self.assertEqual(pt, "PHEV", row["config_id"])

    # -- canonical identity ------------------------------------------------------

    def test_every_canonical_config_resolves_with_full_identity(self):
        for c in self.digest["configs"]:
            row = self.by_id[c["config_id"]]
            self.assertEqual(row["model"], c["model"], c["config_id"])
            self.assertEqual(row["trim"], c["trim"], c["config_id"])
            self.assertEqual(row["variant"], c["variant"], c["config_id"])
            self.assertEqual(row["powertrain"], c["powertrain"], c["config_id"])
            self.assertEqual(row["drivetrain"], c["drivetrain"], c["config_id"])
            self.assertEqual(row.get("gearbox"), c["gearbox"], c["config_id"])
            self.assertEqual(row["model_year"], c["model_year"], c["config_id"])
            self.assertEqual(row["identity_status"], "RESOLVED_CONFIGURATION", c["config_id"])
            self.assertTrue(row.get("gearbox"), c["config_id"])

    def test_one_model_name_per_model(self):
        models = {c["model"] for c in self.inv["configurations"] if c.get("make_slug") == "renault"}
        self.assertEqual(models, CANONICAL_MODELS)
        for row in self.inv["configurations"]:
            if row.get("make_slug") == "renault":
                self.assertIn(row["model"], CANONICAL_MODELS, row["config_id"])

    # -- folds, lineage and safety ----------------------------------------------

    def test_no_config_id_lost_vs_r_int_031_head(self):
        raw = subprocess.run(
            ["git", "show", f"{BASE_COMMIT}:data/inventory/consolidated_vehicle_inventory.json"],
            cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=True).stdout
        base = json.loads(raw)
        base_renault = [c["config_id"] for c in base["configurations"]
                        if c.get("make_slug") == "renault"]
        self.assertEqual(len(base_renault), 58)
        for cid in base_renault:
            self.assertIsNotNone(self._resolve(cid), cid)
        # and the global build-time guard reported nothing lost (all makes)
        self.assertEqual(self.inv["summary"]["r_int_032"]["pre_existing_ids_lost"], 0)

    def test_every_digest_fold_source_resolves(self):
        folded = 0
        for c in self.digest["configs"]:
            for old in (c.get("fold") or []):
                folded += 1
                self.assertNotIn(old, self.by_id, old)
                self.assertIn(old, self.merged, old)
                self.assertEqual(self.by_id[self.merged[old]]["make"], "Renault", old)
        self.assertEqual(folded, 14)
        self.assertEqual(self.inv["summary"]["r_int_032"]["folded"], 14)
        self.assertEqual(self.inv["summary"]["r_int_032"]["created"], 23)
        self.assertEqual(self.inv["summary"]["r_int_032"]["prices_added"], 35)

    def test_unmatched_rows_are_historical_and_kept(self):
        for h in self.digest["historical"]:
            row = self.by_id[h["config_id"]]
            self.assertEqual(row.get("market_status"), "historical", h["config_id"])
            self.assertEqual(row.get("market_status_reason"), h["reason"], h["config_id"])
        self.assertEqual(self.inv["summary"]["r_int_032"]["historical"], 10)

    def test_renault_5_rows_unchanged(self):
        self.assertEqual(
            sorted(c["config_id"] for c in self.inv["configurations"]
                   if str(c["config_id"]).startswith("renault.r5.")),
            sorted(R5_ROWS))
        for cid in R5_ROWS:
            row = self.by_id[cid]
            current = [m for m in row["market_observations"]
                       if m.get("market") == "AT" and "superseded_by" not in m]
            self.assertEqual(len(current), 1, cid)
            self.assertEqual(current[0]["price_value"], R5_PRICES[cid], cid)
            self.assertEqual(current[0]["confidence"], "verified", cid)
            self.assertEqual(current[0]["source_id"], "R-INT-031", cid)
            self.assertEqual(row["model_year"], 2026, cid)
            self.assertEqual(row["powertrain"], "BEV", cid)
            # no R-INT-032 footprint on the owner-verified rows
            for m in row["market_observations"]:
                self.assertNotEqual(m.get("superseded_by"), "R-INT-032", cid)
            for f in row.get("evidence_flags") or []:
                self.assertFalse(str(f).startswith("R-INT-032"), (cid, f))

    # -- ledger invariants --------------------------------------------------------

    def test_json_and_sqlite_agree_and_tesla_baseline_intact(self):
        conn = sqlite3.connect(f"file:{DB.as_posix()}?mode=ro", uri=True)
        try:
            db_ids = {r[0] for r in conn.execute("SELECT config_id FROM configurations")}
            db_mo = conn.execute(
                "SELECT COUNT(*) FROM market_observations WHERE source_ids_json LIKE '%R-INT-032%'"
            ).fetchone()[0]
            db_hist = conn.execute(
                "SELECT COUNT(*) FROM configurations WHERE market_status = 'historical'"
            ).fetchone()[0]
        finally:
            conn.close()
        self.assertEqual(db_ids, set(self.by_id))
        self.assertEqual(db_mo, 35)
        self.assertEqual(db_hist, 21)  # R-INT-033 marked 10 vetted known facts historical (incl. EQV 300); R-INT-034 marked the run-out E-408 historical
        self.assertEqual(sum(1 for c in self.inv["configurations"] if c["make"] == "Tesla"), 26)
        self.assertEqual(len(self.inv["configurations"]), 1801)  # R-INT-035 folded 2 iX1 duplicates

    def test_verified_values_survive(self):
        # R4 Evolution 120: the verified atlas GVW and the derived own weight are untouched
        c = self.by_id["renault.r4.i-e-tech-elektrisch-seit-2025.evolution-e-tech-elektrisch-120-urban-range.fwd.bev"]
        self.assertEqual(c["specs"]["gross_vehicle_weight_kg"], 1895.0)
        self.assertEqual(c["spec_confidence"]["gross_vehicle_weight_kg"], "verified")
        self.assertEqual(c["specs"]["at_own_weight_kg"], 1410.0)
        # Megane Techno: verified GVW untouched, price added alongside
        m = self.by_id["renault.megane.i-e-tech-elektrisch-seit-2022.techno-e-tech-elektrisch-220.fwd.bev"]
        self.assertEqual(m["specs"]["gross_vehicle_weight_kg"], 2265.0)
        self.assertEqual(m["spec_confidence"]["gross_vehicle_weight_kg"], "verified")

    def test_price_source_conflicts_recorded(self):
        # Twingo: the price-list consumption/range replace the older NEXUS values as conflicts
        t = self.by_id["renault.twingo.evolution-80-ps-urban-range.fwd.my2026.bev"]
        fields = {c["field"] for c in t.get("conflicts") or []}
        self.assertIn("wltp_consumption_kwh_100km", fields)
        self.assertIn("wltp_range_km", fields)
        self.assertEqual(t["specs"]["wltp_consumption_kwh_100km"], 12.2)
        self.assertEqual(t["specs"]["wltp_range_km"], 262.0)
        # Captur Techno MHEV: price-list 104 kW replaces the atlas 103 kW
        cap = self.by_id["renault.captur.ii-aktuelle-baureihe-generationsbezeichnung-im-dokument-nicht-ausgewiesen.techno-mild-hybrid-140-edc.fwd.my2026.ice-petrol"]
        self.assertEqual(cap["specs"]["combustion_power_kw"], 104.0)
        self.assertIn("combustion_power_kw", {c["field"] for c in cap.get("conflicts") or []})


if __name__ == "__main__":
    unittest.main()


class SupersededNeverPrefilled(unittest.TestCase):
    """A superseded AT price keeps its value as a reference but its basis says so, so no list-price rule picks it."""

    def test_superseded_basis_and_renault4_prices(self):
        import sqlite3
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
        import shadow_pack
        db = sqlite3.connect(Path(__file__).resolve().parents[1] / "data/inventory/carautopsy.db")
        bases = [r[0] for r in db.execute("SELECT price_basis FROM market_observations WHERE price_basis LIKE 'superseded:%'")]
        self.assertTrue(bases)
        self.assertTrue(all(shadow_pack.list_price_basis(b) is None for b in bases))
        want = {"techno-e-tech-elektrisch-150-comfort-range": 34790.0, "evolution-e-tech-elektrisch-120-urban-range": 29690.0}
        for tail, price in want.items():
            rows = db.execute("SELECT m.price_value FROM market_observations m JOIN configurations c ON c.config_id = m.config_id"
                              " WHERE c.config_id LIKE ? AND m.market = 'AT' AND m.price_basis = 'list'", (f"renault.r4.%{tail}%",)).fetchall()
            self.assertEqual([r[0] for r in rows], [price], tail)
