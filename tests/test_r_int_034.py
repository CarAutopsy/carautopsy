"""Regression tests for R-INT-034 (round-11/12/13 AT prices + current Enyaq/G9 configs).

The digest (scripts/r_int_034_round11.py) consumes only the Accept tables of the
four vetting files. It carries every accepted price, the observed-only and DE-only
values, the two current-generation families (Skoda Enyaq / Enyaq Coupe facelift,
XPeng G9 MY2026) and the vetted not-sold-new statuses. A marketplace, dealer or
stock-car URL may never become a price, and the old Enyaq/G9 generations keep no
current price.
"""
from __future__ import annotations

import json
import sqlite3
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INV = ROOT / "data/inventory/consolidated_vehicle_inventory.json"
DB = ROOT / "data/inventory/carautopsy.db"
DIGEST = ROOT / "data/inventory/rosetta_r_int_034_digest.json"

BAD_MARKERS = ("marktplatz.", "gebrauchtwagen.", "/inventory", "/shop/")

NEW_ENYAQ_60 = "skoda.enyaq.gen2-facelift-2025.60.rwd.suv.my2026.bev"
NEW_ENYAQ_85 = "skoda.enyaq.gen2-facelift-2025.85.rwd.suv.my2026.bev"
NEW_ENYAQ_85X = "skoda.enyaq.gen2-facelift-2025.85x.awd.suv.my2026.bev"
NEW_ENYAQ_RS = "skoda.enyaq.gen2-facelift-2025.rs.awd.suv.my2026.bev"
NEW_COUPE_85 = "skoda.enyaq-coupe.gen2-facelift-2025.85.rwd.suv.my2026.bev"
NEW_COUPE_85X = "skoda.enyaq-coupe.gen2-facelift-2025.85x.awd.suv.my2026.bev"
NEW_COUPE_RS = "skoda.enyaq-coupe.gen2-facelift-2025.rs.awd.suv.my2026.bev"
# The current G9 is the existing xpeng.g9.oct-2026-facelift.* family (locked prices);
# R-INT-034 creates no duplicate G9 config.
G9_CURRENT = {"xpeng.g9.oct-2026-facelift.rwd-standard-range.bev": 59600.0,
              "xpeng.g9.oct-2026-facelift.rwd-long-range.bev": 63600.0,
              "xpeng.g9.oct-2026-facelift.awd-performance.bev": 72600.0}

NEW_IDS = (NEW_ENYAQ_60, NEW_ENYAQ_85, NEW_ENYAQ_85X, NEW_ENYAQ_RS,
           NEW_COUPE_85, NEW_COUPE_85X, NEW_COUPE_RS)

NOT_SOLD = (
    "mercedes-benz.citan.e-eqt-200-90-kw-122-ps-bev-45-kwh-netto-eingang-reduktionsgetriebe-fwd-auslauf-05-2.bev",
    "skoda.enyaq.gen1-2021.50.rwd.suv.my2021.bev",
    "skoda.enyaq.gen1-2021.60.rwd.suv.my2021.bev",
    "skoda.enyaq.gen1-2021.80.rwd.suv.my2021.bev",
    "skoda.enyaq.gen1-2021.80x.awd.suv.my2021.bev",
    "skoda.enyaq-coupe.gen1-2021.80.rwd.suv.my2022.bev",
    "skoda.enyaq-coupe.gen1-2021.80x.awd.suv.my2022.bev",
    "bmw.i4.m50-xdrive-gran-coup-400-kw-544-ps-techdaten-block-nicht-in-aktueller-at-preisliste.awd.my2025.bev",
)

OLD_ENYAQ_G9 = (
    "skoda.enyaq.gen1-2021.50.rwd.suv.my2021.bev",
    "skoda.enyaq.gen1-2021.60.rwd.suv.my2021.bev",
    "skoda.enyaq.gen1-2021.80.rwd.suv.my2021.bev",
    "skoda.enyaq.gen1-2021.80x.awd.suv.my2021.bev",
    "skoda.enyaq.gen1-2021.85.rwd.suv.my2023.bev",
    "skoda.enyaq.gen1-2021.85x.awd.suv.my2023.bev",
    "skoda.enyaq.gen1-2021.rs.awd.suv.my2022.bev",
    "skoda.enyaq-coupe.gen1-2021.85.rwd.suv.my2023.bev",
    "skoda.enyaq-coupe.gen1-2021.85x.awd.suv.my2023.bev",
    "skoda.enyaq-coupe.gen1-2021.rs.awd.suv.my2022.bev",
    "xpeng.g9.oct-2025-historical.awd-performance.bev",
    "xpeng.g9.oct-2025-historical.rwd-long-range.bev",
    "xpeng.g9.oct-2025-historical.rwd-standard-range.bev",
)

ACCEPT_ROWS = 69  # + 9 round-14 Mercedes configurator rows
ACCEPTED_TARGETS = 69  # + 9 round-14 Mercedes rows

PROMOTABLE = ("uvp", "upe", "list", "ab", "starting_from", "richtpreis",
              "listenpreis", "kaufpreis", "configurator_gross")


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def promotable(basis) -> bool:
    """The production prefill rule (shadow_pack.list_price_basis): list or from tier."""
    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    from shadow_pack import list_price_basis
    if str(basis or "").startswith("superseded"):
        return False
    return list_price_basis(basis) is not None


class RInt034(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inv = load(INV)
        cls.digest = load(DIGEST)
        cls.by_id = {c["config_id"]: c for c in cls.inv["configurations"]}
        cls.merged = {}
        for c in cls.inv["configurations"]:
            for m in (c.get("merged_from") or []):
                cls.merged[m] = c["config_id"]
        cls.new = {c["config_id"]: c for c in cls.digest["new_configs"]}

    def _resolve(self, cid):
        if cid in self.by_id:
            return self.by_id[cid]
        surv = self.merged.get(cid)
        return self.by_id.get(surv) if surv else None

    def at(self, cid):
        return [o for o in (self.by_id[cid].get("market_observations") or [])
                if o.get("market") == "AT"
                and not str(o.get("price_basis") or "").startswith("superseded")]

    def r034(self, cid):
        return [m for m in (self.by_id[cid].get("market_observations") or [])
                if m.get("source_id") == "R-INT-034"
                or "R-INT-034" in (m.get("source_ids") or [])]

    # -- digest coverage -------------------------------------------------------------

    def test_digest_work_order_and_counts(self):
        self.assertEqual(self.digest["work_order"], "R-INT-034")
        self.assertTrue(self.digest.get("independent_of_submitter"))
        s = self.digest["summary"]
        self.assertEqual(s["accept_rows"], ACCEPT_ROWS)  # incl. 12 round-13 Peugeot rows
        self.assertEqual(s["accepted_targets"], ACCEPTED_TARGETS)
        self.assertEqual(s["new_configs"], 7)
        self.assertEqual(s["not_sold_new"], 8)
        self.assertEqual(len(self.digest["unmatched"]), 5)
        for u in self.digest["unmatched"]:
            self.assertTrue(u.get("reason"), u)

    def test_every_accepted_price_is_in_the_ledger(self):
        checked = 0
        for c in self.digest["configs"] + self.digest["new_configs"]:
            for o in c.get("observations") or []:
                if o["kind"] != "accepted":
                    continue
                cid = c["config_id"]
                cfg = self._resolve(cid)
                self.assertIsNotNone(cfg, cid)
                # recorded on the config; a later round (e.g. round 14) may supersede it
                at = [m for m in (cfg.get("market_observations") or [])
                      if m.get("market") == "AT"]
                self.assertTrue(
                    any(abs(float(m.get("price_value") or 0) - o["gross_eur"]) <= 0.005
                        for m in at),
                    f"{cid}: accepted {o['gross_eur']} ({o['basis']}) missing")
                checked += 1
        self.assertEqual(checked, self.digest["summary"]["accepted_targets"])

    def test_every_observed_de_promo_and_historical_value_is_recorded(self):
        for c in self.digest["configs"]:
            for o in c.get("observations") or []:
                if o["kind"] == "accepted":
                    continue
                market = o.get("market") or "AT"
                found = [m for m in (self.by_id[c["config_id"]].get("market_observations") or [])
                         if m.get("market") == market
                         and abs(float(m.get("price_value") or 0) - o["gross_eur"]) <= 0.005]
                self.assertTrue(found, f"{c['config_id']}: {market} {o['gross_eur']} missing")

    # -- no marketplace / dealer price -------------------------------------------------

    def test_no_marketplace_url_is_used_as_a_price(self):
        for c in self.digest["configs"] + self.digest["new_configs"]:
            for o in c.get("observations") or []:
                blob = (str(o.get("source") or "") + " " + str(o.get("source_url") or "")).lower()
                for marker in BAD_MARKERS:
                    self.assertNotIn(marker, blob, (c["config_id"], o.get("gross_eur")))
        for cid in NEW_IDS:
            for m in self.r034(cid):
                blob = (str(m.get("source_url") or "") + " " + str(m.get("note") or "")).lower()
                for marker in BAD_MARKERS:
                    self.assertNotIn(marker, blob, (cid, m.get("price_value")))

    def test_rejected_marketplace_values_never_became_list_prices(self):
        applied = {round(float(m.get("price_value") or 0), 2)
                   for c in self.inv["configurations"]
                   for m in (c.get("market_observations") or [])
                   if (m.get("source_id") == "R-INT-034"
                       or "R-INT-034" in (m.get("source_ids") or []))
                   and m.get("market") == "AT" and promotable(m.get("price_basis"))}
        rejects = [r for r in self.digest["rejected"]
                   if any(t in str(r.get("source") or "").lower()
                          for t in ("marktplatz", "gebrauchtwagen"))]
        self.assertGreaterEqual(len(rejects), 7)
        for r in rejects:
            self.assertNotIn(round(float(r["value"]), 2), applied, r)

    # -- new current-generation configs ------------------------------------------------

    def test_new_configs_exist(self):
        for cid in NEW_IDS:
            self.assertIn(cid, self.by_id, cid)
            self.assertEqual(self.by_id[cid].get("identity_status"), "RESOLVED_CONFIGURATION")

    def test_new_config_prices(self):
        expected = {
            NEW_ENYAQ_60: (44780.0, "ab"), NEW_ENYAQ_RS: (60390.0, "ab"),
            NEW_COUPE_85: (57890.0, "list"), NEW_COUPE_85X: (60690.0, "list"),
            NEW_COUPE_RS: (63090.0, "ab"),
        }
        for cid, (value, basis) in expected.items():
            at = self.at(cid)
            self.assertTrue(at, f"{cid}: no AT price")
            self.assertEqual(at[0]["price_value"], value, cid)
            self.assertEqual(at[0]["price_basis"], basis, cid)
        # no current price was invented for the two trims without a vetted value
        self.assertEqual(self.at(NEW_ENYAQ_85), [])
        self.assertEqual(self.at(NEW_ENYAQ_85X), [])
        for cid in (NEW_ENYAQ_85, NEW_ENYAQ_85X):
            self.assertTrue(self.by_id[cid].get("needs_research_fields"), cid)

    def test_new_config_hardware_is_labelled_copies(self):
        for cid in NEW_IDS:
            row = self.by_id[cid]
            prov = row.get("spec_provenance") or {}
            self.assertTrue(prov, cid)
            for field, p in prov.items():
                if str(p) == "R-INT-034:r12-vetting":
                    continue
                self.assertTrue(str(p).startswith("copied:same_hardware:"), (cid, field, p))
                self.assertIn(field, row.get("needs_research_fields") or [], (cid, field))
        # round 12 vets 58/61 kWh for the priced MY2026 Enyaq 60 (not the MY2025 59/63)
        specs = self.by_id[NEW_ENYAQ_60]["specs"]
        self.assertEqual((specs["battery_usable_kwh"], specs["battery_gross_kwh"]), (58.0, 61.0))

    def test_current_g9_keeps_its_locked_official_prices(self):
        self.assertFalse([c for c in self.by_id if c.startswith("xpeng.g9.current")])
        for cid, value in G9_CURRENT.items():
            live = [m for m in self.at(cid) if promotable(m.get("price_basis"))]
            self.assertTrue(live and all(m["price_value"] == value for m in live), (cid, live))

    # -- price tier: what the calculator would prefill ---------------------------------

    def test_exact_prefill_tiers(self):
        """The live (non-superseded, promotable) AT price is the vetted one."""
        expected = {
            "porsche.macan.gts-electric-420-kw-571-ps-overboost-awd.my2027.bev": 108873.12,
            "mercedes-benz.eqs-limousine.eqs-450.rwd.bev": 115090.0,
            "peugeot.3008.iii-seit-2023.style-elektromotor-210.fwd.bev": 42950.0,
        }
        turbo = next(c for c in self.by_id if c.startswith("porsche.cayenne.turbo-electric"))
        expected[turbo] = 169058.33
        for cid, value in expected.items():
            live = [m["price_value"] for m in self.at(cid) if promotable(m.get("price_basis"))]
            self.assertEqual(live, [value], cid)
        # no stale (pre-2024-12) AT/DE price stays live next to a vetted R-INT-034 price
        for c in self.inv["configurations"]:
            if not self.r034(c["config_id"]):
                continue
            for m in c.get("market_observations") or []:
                if m.get("market") in ("AT", "DE") and promotable(m.get("price_basis")):
                    self.assertGreaterEqual(str(m.get("price_date") or "9999")[:7], "2024-12",
                                            (c["config_id"], m.get("price_value")))

    def test_non_accepted_values_never_prefill(self):
        for c in self.digest["configs"]:
            for o in c.get("observations") or []:
                if o["kind"] == "accepted":
                    continue
                market = o.get("market") or "AT"
                for m in self.by_id[c["config_id"]].get("market_observations") or []:
                    if (m.get("market") == market and m.get("source_id") == "R-INT-034"
                            and abs(float(m.get("price_value") or 0) - o["gross_eur"]) <= 0.005):
                        self.assertFalse(promotable(m.get("price_basis")),
                                         (c["config_id"], o["kind"], m.get("price_basis")))

    def test_elroq_85_old_period_is_observed_only(self):
        cid = "skoda.elroq.elroq-i-model-period-01-2025-04-2026.85-210-kw.bev"
        # R-INT-045 (owner 2026-12-15): a current config with no live AT list/ab price gets the
        # closest market's list price as a "bdp" AT observation; the R-INT-034 observed-only
        # ruling still holds for R-INT-034's own rows, so "bdp" is excluded here.
        self.assertEqual([m for m in self.at(cid)
                          if promotable(m.get("price_basis")) and m.get("price_basis") != "bdp"], [])

    # -- old Enyaq/G9 generations keep no current price --------------------------------

    def test_old_enyaq_and_g9_have_no_current_prefill(self):
        for cid in OLD_ENYAQ_G9:
            self.assertIn(cid, self.by_id, cid)
            self.assertEqual(self.r034(cid), [], f"{cid}: R-INT-034 wrote a price")
            self.assertEqual([m for m in self.at(cid) if promotable(m.get("price_basis"))],
                             [], f"{cid}: current prefill price")

    # -- statuses and technical data ---------------------------------------------------

    def test_not_sold_new_statuses(self):
        for cid in NOT_SOLD:
            self.assertEqual(self.by_id[cid].get("market_status"), "not_sold_new", cid)
            self.assertTrue(self.by_id[cid].get("market_status_reason"), cid)

    def test_e408_is_historical_with_historical_price(self):
        cid = next(c for c in self.by_id if c.startswith("peugeot.408.e-58-kwh"))
        row = self.by_id[cid]
        self.assertEqual(row.get("market_status"), "historical")
        hist = [m for m in row.get("market_observations") or []
                if m.get("price_basis") == "historical_list_price"]
        self.assertTrue(hist)
        self.assertEqual(hist[0]["price_value"], 47070.0)

    def test_e208_technical_data(self):
        style136 = "peugeot.208.ii-seit-2019.style-elektromotor-136.fwd.bev"
        row = self._resolve(style136)
        self.assertIsNotNone(row, style136)
        self.assertEqual(row["specs"]["at_own_weight_kg"], 1455.0)
        self.assertEqual(row["specs"]["gross_vehicle_weight_kg"], 1910.0)
        gt156 = "peugeot.208.ii-seit-2019.gt-plus-elektromotor-156.fwd.bev"
        row = self.by_id[gt156]
        self.assertEqual(row["specs"]["at_own_weight_kg"], 1510.0)
        self.assertEqual(row["specs"]["gross_vehicle_weight_kg"], 1910.0)
        self.assertEqual(row["spec_confidence"]["at_own_weight_kg"], "secondary")

    # -- safety ------------------------------------------------------------------------

    def test_summary_block_and_no_id_lost(self):
        s = self.inv["summary"].get("r_int_034")
        self.assertIsNotNone(s)
        self.assertTrue(s.get("present"))
        self.assertEqual(s.get("created"), 7)
        self.assertEqual(s.get("not_sold_new"), 8)
        self.assertEqual(s.get("pre_existing_ids_lost"), 0)
        self.assertEqual(len(self.inv["configurations"]), 1763)  # R-INT-037 folded 37, R-INT-041 one

    def test_json_and_sqlite_agree_and_tesla_baseline_intact(self):
        conn = sqlite3.connect(f"file:{DB.as_posix()}?mode=ro", uri=True)
        try:
            db_ids = {r[0] for r in conn.execute("SELECT config_id FROM configurations")}
        finally:
            conn.close()
        self.assertEqual(db_ids, set(self.by_id))
        self.assertEqual(sum(1 for c in self.inv["configurations"]
                             if c["make"] == "Tesla"), 26)


if __name__ == "__main__":
    unittest.main()


class RInt034Peugeot(unittest.TestCase):
    """Round-13 Peugeot rows come from the official peugeot.at price lists (Stand 01.12.2026)."""

    def test_peugeot_list_and_ab_prices(self):
        import json
        from pathlib import Path
        d = json.loads((Path(__file__).resolve().parents[1] / "data/inventory/rosetta_r_int_034_digest.json").read_text(encoding="utf-8"))
        obs = {}
        for c in d["configs"]:
            for o in c.get("observations") or []:
                if str(o.get("row_key", "")).startswith("r13:peugeot:"):
                    obs[c["config_id"]] = o
        self.assertEqual(len(obs), 12)
        s = obs["peugeot.3008.iii-seit-2023.style-elektromotor-210.fwd.bev"]
        self.assertEqual((s["gross_eur"], s["basis"], s["needs_research"]), (42950.0, "list", False))
        t = obs["peugeot.2008.elektro-156-51-kwh.bev"]
        self.assertEqual((t["gross_eur"], t["basis"], t["needs_research"]), (34500.0, "ab", True))
        self.assertFalse(any(k.startswith("peugeot.3008.e-") and "my2024" in k for k in obs))


class RInt034Mercedes(unittest.TestCase):
    """Round 14: Mercedes-Benz AT configurator prices (footnote: list price incl. NoVA + 20% VAT)."""

    def test_live_mercedes_prices(self):
        inv = load(INV)
        by_id = {c["config_id"]: c for c in inv["configurations"]}
        expected = {
            "mercedes-benz.eqs-limousine.eqs-450.rwd.bev": (115090.0, "list"),
            "mercedes-benz.eqs-limousine.eqs-500-4matic.awd.bev": (130610.0, "list"),
            "mercedes-benz.eqs-limousine.eqs-580-4matic.awd.bev": (142280.0, "list"),
            "mercedes-benz.gla-elektrisch.gla-200-elektrisch.rwd.bev": (48580.0, "ab"),
            "mercedes-benz.glc-elektrisch.glc-250-elektrisch-mit-eq-technologie.rwd.bev": (64770.0, "ab"),
        }
        g580 = next(c for c in by_id if c.startswith("mercedes-benz.g-class.g-580"))
        expected[g580] = (152480.0, "ab")
        for cid, want in expected.items():
            live = [(m["price_value"], m["price_basis"])
                    for m in by_id[cid].get("market_observations") or []
                    if m.get("market") == "AT" and promotable(m.get("price_basis"))]
            self.assertEqual(live, [want], cid)

    def test_eqe_stock_prices_never_applied(self):
        d = load(DIGEST)
        for c in d["configs"]:
            if ".eqe." in c["config_id"]:
                self.assertFalse([o for o in c.get("observations") or []
                                  if str(o.get("row_key", "")).startswith("r14")], c["config_id"])
