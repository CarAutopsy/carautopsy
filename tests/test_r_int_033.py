"""Regression tests for R-INT-033 (round-10 consensus fills for the 224 app-gap configs).

Owner pilot rule: best available value for every field, flagged; nothing left empty
that any source or sibling can fill. The digest (scripts/r_int_033_consensus.py) maps
every gap config of GAPS_R10_IDS.json, applies the source classes (A official AT,
B official DE/CH or ev.guru citing the AT list, C ADAC/press, D dealer/marketplace
-> rejected for price), consensus tech values (>=2 sources within 2 percent -> secondary),
model ab prices, sibling fallbacks and the historical known facts. No rejected price
class may become a list price, verified values and existing class-A list prices are
never overwritten, and no config_id is lost (Tesla 26).
"""
from __future__ import annotations

import json
import re
import sqlite3
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INV = ROOT / "data/inventory/consolidated_vehicle_inventory.json"
DB = ROOT / "data/inventory/carautopsy.db"
DIGEST = ROOT / "data/inventory/rosetta_r_int_033_digest.json"
GAPS = ROOT / "tests/fixtures/GAPS_R10_IDS.json"
R_INT_032_HEAD = "035e2aec49afc81d52c460a00a2e3a876d4f434a"

Q6_185 = "audi.q6-e-tron.elektro-185-kw-252-ps-automatik-heckantrieb.rwd.bev"
CAPRI_SR = ("ford.capri-ev.capri-standard-range-140-kw-190-ps-bev-58-kwh-nutzbar-"
            "lfp-rwd-1-gang-automatik-my27-2.bev")
POLO_TREND = "volkswagen.polo.id-trend-85-kw-115-ps-37-kwh.bev"

HISTORICAL = {
    "skoda.citigo-e-iv.gen1-2019.bev.fwd.hatchback.my2019.bev",
    "bmw.ix.xdrive40-240-kw-326-ps-bev-74-1-kwh-awd-1-gang-vorfacelift-07-2021-01-2025-run-out.bev",
    "tesla.model-s.facelift-2016.75d.awd.bev",
    "tesla.model-s.facelift-2016.100d.awd.bev",
    "tesla.model-s.facelift-2016.p100d.awd.bev",
    "tesla.model-x.original-2016.75d.awd.bev",
    "tesla.model-x.original-2016.100d.awd.bev",
    "tesla.model-x.original-2016.p100d.awd.bev",
    "skoda.rs.live-page-undated.bev",
    "mercedes-benz.v-class.eqv-300-lang-90-kwh-bev-150-kw-204-ps-01-2024-07-2026-ausgelaufen.fwd.my2024.bev",
}

REJECTED_URLS = ("autoscout", "autouncle", "gebrauchtwagen", "marktplatz",
                 "laendleauto", "bodner.", "angebote-und-aktionen")


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))

class RInt033(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inv = load(INV)
        cls.digest = load(DIGEST)
        cls.by_id = {c["config_id"]: c for c in cls.inv["configurations"]}

    def at_prices(self, cid):
        row = self.by_id[cid]
        return [o for o in row["market_observations"]
                if o.get("market") == "AT"
                and not str(o.get("price_basis") or "").startswith("superseded")]

    # -- digest coverage -------------------------------------------------------------

    def test_digest_covers_at_least_180_gap_configs(self):
        gap_ids = {g["config_id"] for g in load(GAPS)}
        mapped = {c["config_id"] for c in self.digest["configs"]} & gap_ids
        self.assertGreaterEqual(len(mapped), 180, f"only {len(mapped)} of {len(gap_ids)}")

    def test_digest_work_order_and_safety_fields(self):
        self.assertEqual(self.digest["work_order"], "R-INT-033")
        self.assertTrue(self.digest.get("independent_of_submitter"))
        self.assertIn("gap_baseline", self.digest)

    def test_no_rejected_price_class_became_a_list_price(self):
        bad = []
        for c in self.digest["configs"]:
            p = c.get("price")
            if not p or p["basis"] != "list":
                continue
            url = str(p.get("source_url") or "").lower()
            if any(m in url for m in REJECTED_URLS):
                bad.append((c["config_id"], p["gross_eur"], p["source_url"]))
        self.assertEqual(bad, [])

    def test_rejected_prices_are_recorded_with_reasons(self):
        reasons = {r["row_key"] for r in self.digest.get("rejected_prices", [])}
        for key in ("DEEPSEEK_3#9", "DEEPSEEK_3#10", "DEEPSEEK_3#4", "GEMINI_3#3"):
            self.assertIn(key, reasons, f"rejection of {key} not recorded")

    # -- pinned values -----------------------------------------------------------------

    def test_audi_q6_e_tron_185_kw_at_list_59365(self):
        at = self.at_prices(Q6_185)
        self.assertTrue(at, "no AT price observation on the Q6 e-tron 185 kW")
        self.assertEqual(at[0]["price_value"], 59365.0)

    def test_vw_id_polo_trend_85_kw_37_kwh_25490(self):
        if POLO_TREND not in self.by_id:
            self.skipTest("config not present")
        at = self.at_prices(POLO_TREND)
        self.assertTrue(at, "no AT price observation on the ID. Polo Trend")
        self.assertEqual(at[0]["price_value"], 25490.0)

    def test_ford_capri_standard_range_43700(self):
        at = self.at_prices(CAPRI_SR)
        self.assertTrue(at, "no AT price observation on the Capri Standard Range")
        self.assertEqual(at[0]["price_value"], 43700.0)
        self.assertEqual(at[0]["price_basis"], "list")

    def test_eu_running_order_mass_minus_75_on_one_row(self):
        row = self.by_id[Q6_185]
        self.assertEqual(row["specs"]["at_own_weight_kg"], 2328.0 - 75.0)
        prov = (row.get("spec_provenance") or {}).get("at_own_weight_kg", "")
        self.assertIn("eu_running_order_minus_75", prov)

    # -- historical known facts and known facts ---------------------------------------

    def test_known_facts_marked_historical(self):
        for cid in HISTORICAL:
            row = self.by_id.get(cid)
            self.assertIsNotNone(row, f"historical config missing: {cid}")
            self.assertEqual(row.get("market_status"), "historical", cid)

    def test_mg_im5_exists_with_ab_price(self):
        for cid in ("mg.im5.100-kwh-premium.rwd.bev", "mg.im5.100-kwh-premium-awd.bev"):
            at = self.at_prices(cid)
            self.assertTrue(at, f"MG IM5 unpriced: {cid}")
            self.assertEqual(at[0]["price_value"], 53990.0)
            self.assertEqual(at[0]["price_basis"], "ab")

    # -- safety --------------------------------------------------------------------------

    def test_tesla_baseline_intact(self):
        tesla = [c for c in self.inv["configurations"] if c.get("make") == "Tesla"]
        self.assertEqual(len(tesla), 26)

    def test_no_config_id_lost_vs_r_int_032_head(self):
        head = subprocess.run(
            ["git", "show",
             f"{R_INT_032_HEAD}:data/inventory/consolidated_vehicle_inventory.json"],
            cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(head.returncode, 0, head.stderr)
        old = json.loads(head.stdout)
        old_ids = {c["config_id"] for c in old["configurations"]}
        now = {c["config_id"] for c in self.inv["configurations"]}
        merged = set()
        for c in self.inv["configurations"]:
            merged.update(c.get("merged_from") or [])
        self.assertEqual(sorted(old_ids - now - merged), [])

    def test_json_and_sqlite_agree(self):
        conn = sqlite3.connect(str(DB))
        try:
            n_db = conn.execute("SELECT COUNT(*) FROM configurations").fetchone()[0]
        finally:
            conn.close()
        self.assertEqual(n_db, len(self.inv["configurations"]))

    def test_summary_block_present(self):
        stats = self.inv["summary"].get("r_int_033")
        self.assertIsNotNone(stats)
        self.assertTrue(stats.get("present"))
        self.assertEqual(stats.get("pre_existing_ids_lost"), 0)

    def test_gap_fills_carry_provenance_and_flags(self):
        for c in self.digest["configs"]:
            for field, meta in (c.get("fills") or {}).items():
                self.assertTrue(meta.get("provenance"), f"{c['config_id']} {field} no provenance")
                self.assertIsNotNone(meta.get("confidence"))
                self.assertIsInstance(meta.get("needs_research"), bool)

    # -- R-INT-033b fixes ---------------------------------------------------------------

    def digest_price(self, cid):
        row = next((c for c in self.digest["configs"] if c["config_id"] == cid), None)
        return (row or {}).get("price")

    def test_no_settled_fill_without_a_source_url(self):
        # fix 1: needs_research=false only for >=2 independent agreeing rows, one with a URL
        bad = []
        for c in self.digest["configs"]:
            for field, meta in (c.get("fills") or {}).items():
                if meta.get("needs_research") is False and not re.search(
                        r"https?://", str(meta.get("provenance") or "")):
                    bad.append((c["config_id"], field, meta.get("provenance")))
        self.assertEqual(bad, [])

    def test_old_generation_and_performance_line_get_no_price(self):
        # fix 2/5: an ab price never lands on an old generation or a performance line
        for cid in (
                "skoda.enyaq.gen1-2021.85.rwd.suv.my2023.bev",
                "hyundai.ioniq-5.n-84-kwh-448-kw-609-ps-n-grin-boost-478-kw-650-ps-awd.bev"):
            self.assertIsNone(self.digest_price(cid), cid)

    def test_no_rint033_price_from_a_stock_or_offer_page(self):
        # fix 3: inventory, marketplace, dealer and /angebote/ pages are class D
        markers = ("/inventory", "/shop/details", "marktplatz", "boerse",
                   "gebrauchtwagen", "autoscout", "willhaben", "/angebote/")
        bad = []
        for c in self.digest["configs"]:
            p = c.get("price")
            if p and any(m in str(p.get("source_url") or "").lower() for m in markers):
                bad.append((c["config_id"], p.get("source_url")))
        self.assertEqual(bad, [])

    def test_id3_neo_trend_list_and_q6_185_kw(self):
        # fix 6 pins: ID.3 Neo Trend is the list price; Q6 185 kW keeps 59,365
        id3 = self.at_prices("volkswagen.id-3.id-3-neo-trend.rwd.bev")
        self.assertTrue(id3, "no AT price observation on the ID.3 Neo Trend")
        self.assertEqual(id3[0]["price_value"], 34490.0)
        self.assertIn("list", str(id3[0]["price_basis"]).lower())
        self.assertEqual(self.at_prices(Q6_185)[0]["price_value"], 59365.0)

    def test_gaps_after_by_field_pin(self):
        # Re-pinned for R-INT-033c (review 389): the EQV 300 is historical (so its P is
        # resolved) while the Mokka GSE no longer takes the model ab price; the Born VZ
        # addendum price is a from price (bare domain) and the Macan Turbo price is no
        # longer settled. W/G/C/K are the consensus/sibling fills of the 224 gap configs.
        self.assertEqual(self.digest["gaps_after_by_field"],
                         {"P": 122, "K": 8, "W": 16, "G": 16, "C": 11})

    def test_sibling_fills_are_inferred_and_flagged(self):
        checked = 0
        for c in self.digest["configs"]:
            for field, sib_id in (c.get("sibling") or {}).items():
                meta = (c.get("fills") or {}).get(field)
                self.assertIsNotNone(meta, f"{c['config_id']} {field} sibling without fill")
                self.assertIn(sib_id, str(meta.get("provenance") or ""))
                self.assertEqual(meta.get("confidence"), "inferred")
                self.assertTrue(meta.get("needs_research"))
                checked += 1
        self.assertGreater(checked, 0)

    # -- R-INT-033c fixes (review 389) ---------------------------------------------------

    def active_r033_prices(self, cid):
        return [m for m in (self.by_id[cid].get("market_observations") or [])
                if m.get("market") == "AT"
                and not str(m.get("price_basis") or "").startswith("superseded")
                and ("R-INT-033" in (m.get("source_ids") or [])
                     or m.get("source_id") == "R-INT-033")]

    def test_eqv_300_is_historical_without_price(self):
        cid = ("mercedes-benz.v-class.eqv-300-lang-90-kwh-bev-150-kw-204-ps-"
               "01-2024-07-2026-ausgelaufen.fwd.my2024.bev")
        self.assertEqual(self.by_id[cid].get("market_status"), "historical")
        self.assertEqual(self.active_r033_prices(cid), [])

    def test_cupra_born_vz_is_a_from_price(self):
        at = self.at_prices("cupra.born.vz.bev")
        self.assertTrue(at, "no AT price observation on the Cupra Born VZ")
        self.assertEqual(at[0]["price_value"], 49500.0)
        self.assertEqual(at[0]["price_basis"], "ab")

    def test_mokka_gse_has_no_active_rint033_price(self):
        self.assertEqual(
            self.active_r033_prices("opel.mokka.b-seit-2020.gse-gse-281.fwd.bev"), [])

    def test_macan_turbo_price_is_not_settled(self):
        p = self.digest_price(
            "porsche.macan.turbo-electric-470-kw-639-ps-overboost-awd.my2027.bev")
        self.assertIsNotNone(p)
        self.assertEqual(p["gross_eur"], 108873.12)
        self.assertTrue(p["needs_research"])
        self.assertIn("Macan 4S page", p["note"])

    def test_no_sibling_fill_cites_a_rint033_sibling_inference(self):
        # a sibling chain must end at a real source, never at another R-INT-033 inference
        by_id = {c["config_id"]: c for c in self.digest["configs"]}
        for c in self.digest["configs"]:
            for field, sib_id in (c.get("sibling") or {}).items():
                src = by_id.get(sib_id)
                self.assertIsNotNone(src, f"{c['config_id']} cites unknown sibling {sib_id}")
                meta = (src.get("fills") or {}).get(field) or {}
                self.assertFalse(
                    str(meta.get("provenance") or "").startswith("inferred:sibling_hardware:"),
                    f"{c['config_id']} {field} cites sibling inference of {sib_id}")
        for cid in ("opel.corsa.f-seit-2019.start-electric-e-156.fwd.bev",
                    "opel.corsa.f-seit-2019.ultimate-electric-e-156.fwd.bev"):
            c = by_id[cid]
            self.assertEqual(c["sibling"]["wltp_consumption_kwh_100km"],
                             "opel.corsa.f-seit-2019.gse-gse-281.fwd.bev")
            self.assertIn("origin: atlas:",
                          c["fills"]["wltp_consumption_kwh_100km"]["provenance"])


if __name__ == "__main__":
    unittest.main()
