"""Regression tests for OPERATION ROSETTA R-INT-022 (BEV round-5: BYD AT values, not-offered flags).

Table A = the 13 primary (canonical) values of the vetted packet: 8 type-approval
spec fills (continuous power, WLTP consumption) and 5 AT manufacturer price-list
observations with their document dates (50990/53990/49990/56490 @ 2026-09-01 and
42990 @ 2025-01-01).
Table B = the 6 secondary values: 4 labelled AT own-weight prefills (applied to
the ledger with their label as provenance) and 2 staged secondary power values
(carwow DE, 3ve blog) that must stay out of the canonical ledger.
"""
from __future__ import annotations

import json
import sqlite3
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INV_PATH = ROOT / "data/inventory/consolidated_vehicle_inventory.json"
DB_PATH = ROOT / "data/inventory/carautopsy.db"
DIGEST_PATH = ROOT / "data/inventory/rosetta_r_int_022_digest.json"

SOURCE = "ROSETTA-R-INT-022"
PRICE_SOURCE = "R-INT-022"

# --- Table A: primary values (canonical, exact) -----------------------------
PRIMARY_SPECS = {
    ("byd.atto-2.standard.bev", "electric_continuous_power_kw"): 65.0,
    ("byd.atto-2.standard.bev", "wltp_consumption_kwh_100km"): 16.0,
    ("byd.seal.design-rwd.sedan.bev", "wltp_consumption_kwh_100km"): 16.6,
    ("byd.seal.excellence-awd.sedan.bev", "wltp_consumption_kwh_100km"): 18.2,
    ("byd.sealion-7.comfort.suv-coupe.bev", "electric_continuous_power_kw"): 70.0,
    ("byd.sealion-7.comfort.suv-coupe.bev", "wltp_consumption_kwh_100km"): 19.9,
    ("byd.sealion-7.excellence.suv-coupe.bev", "electric_continuous_power_kw"): 145.0,
    ("byd.sealion-7.excellence.suv-coupe.bev", "wltp_consumption_kwh_100km"): 21.9,
}

PRIMARY_PRICES = [
    ("byd.atto-3.design.fwd.bev", 42990.0, "2025-01-01"),
    ("byd.seal.design-rwd.sedan.bev", 50990.0, "2026-09-01"),
    ("byd.seal.excellence-awd.sedan.bev", 53990.0, "2026-09-01"),
    ("byd.sealion-7.comfort.suv-coupe.bev", 49990.0, "2026-09-01"),
    ("byd.sealion-7.excellence.suv-coupe.bev", 56490.0, "2026-09-01"),
]

ENRICHED_CONFIGS = {
    "byd.atto-2.standard.bev",
    "byd.atto-3.design.fwd.bev",
    "byd.seal.design-rwd.sedan.bev",
    "byd.seal.excellence-awd.sedan.bev",
    "byd.sealion-7.comfort.suv-coupe.bev",
    "byd.sealion-7.excellence.suv-coupe.bev",
}

# --- Table B: secondary values ----------------------------------------------
WEIGHT_PREFILL = [
    ("byd.atto-2.standard.bev", 1570,
     "AT price list weight, called Eigengewicht by ÖAMTC test"),
    ("byd.seal.excellence-awd.sedan.bev", 2185,
     "AT price list weight, called Eigengewicht by Das WeltAuto listing"),
    ("byd.sealion-7.comfort.suv-coupe.bev", 2225,
     "AT price list weight, called Eigengewicht by Raiffeisen Leasing + motorprofis.at"),
    ("byd.sealion-7.excellence.suv-coupe.bev", 2435,
     "AT price list weight, called Eigengewicht by motorprofis.at"),
]

STAGED_SECONDARY = [
    ("byd.atto-3.ev-design.bev", 65),
    ("xpeng.g9l.long-range-2wd-7-seat-ultra.rwd.bev", 110),
]

NOT_OFFERED_IN_AT = {
    "byd.sealion-7.design.suv-coupe.bev": "BYD AT list: only Comfort RWD / Excellence AWD",
    "xpeng.g9l.standard.rwd.bev": "not in the EU lineup",
    "omoda.5-ev.b005-de-2026.exclusive-61-kwh.fwd.bev": "omodajaecoo.at: OMODA 5 in AT = Hybrid SHS only",
}

# Atto 3 FL (EV Design), Atto 3 Design FWD and Seal Design RWD: no AT Eigengewicht
# source, so R-INT-022 leaves them NULL (pilot-mode derived/inferred fills may apply).
WEIGHT_STILL_NULL = (
    "byd.atto-3.ev-design.bev",
    "byd.atto-3.design.fwd.bev",
    "byd.seal.design-rwd.sedan.bev",
)

# not_offered_in_AT statuses that predate R-INT-022 (R-INT-021).
NOT_OFFERED_BEFORE = {
    "byd.seal.eu-2026.comfort-rwd-82-5-kwh-lfp.bev",
    "byd.sealion-7.eu-2026.design-awd.bev",
}

class RInt022Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inv = json.loads(INV_PATH.read_text(encoding="utf-8"))
        cls.digest = json.loads(DIGEST_PATH.read_text(encoding="utf-8"))
        cls.by_id = {c["config_id"]: c for c in cls.inv["configurations"]}
        cls.conn = sqlite3.connect(str(DB_PATH))
        cls.merged = {}
        for c in cls.inv["configurations"]:
            for m in (c.get("merged_from") or []):
                cls.merged[m] = c["config_id"]
        cls.db_merged = {}
        for sid, mf in cls.conn.execute("SELECT config_id, merged_from_json FROM configurations WHERE merged_from_json IS NOT NULL"):
            for old in json.loads(mf or "[]"):
                cls.db_merged[old] = sid

    @classmethod
    def tearDownClass(cls):
        cls.conn.close()

    def _resolve(self, cid):
        if cid in self.by_id:
            return self.by_id[cid]
        surv = self.merged.get(cid)
        return self.by_id.get(surv) if surv else None

    def _resolve_db(self, cid):
        return self.db_merged.get(cid, cid)

    # -- digest (audit trail of tables A/B) ----------------------------------

    def test_digest_is_independent_and_complete(self):
        self.assertIs(self.digest["independent_of_submitter"], True)
        self.assertEqual(self.digest["work_order"], "R-INT-022")
        s = self.digest["summary"]
        self.assertEqual(s["rows_ingested"], 19)
        self.assertEqual(s["primary_values"], 13)
        self.assertEqual(s["secondary_values"], 6)
        self.assertEqual(s["configs_touched"], 8)
        self.assertEqual(s["enrichments"], 6)
        self.assertEqual(s["records"], 0)
        self.assertEqual(s["staged_items"], 6)
        self.assertEqual(s["at_own_weight_prefill_count"], 4)
        self.assertEqual(s["not_sold_count"], 3)
        self.assertEqual(s["rejected_count"], 0)
        self.assertEqual(s["duplicate_count"], 0)
        self.assertEqual(s["still_missing_count"], 0)

    def test_digest_carries_every_table_a_value_exact(self):
        enr = {e["target_config_id"]: e for e in self.digest["enrichments"]}
        self.assertEqual(set(enr), ENRICHED_CONFIGS)
        for e in enr.values():
            self.assertEqual(e["source_id"], SOURCE)
            self.assertEqual(e["flags"], ["ROSETTA_R_INT_022", "PUBLIC_ONLY_CORROBORATED"])
            self.assertEqual(e["notices"], [])
        for (cid, field), value in PRIMARY_SPECS.items():
            self.assertEqual(enr[cid]["specs_fill"][field], value, f"{cid}.{field}")
            self.assertEqual(enr[cid]["assertions"][field], value, f"{cid}.{field}")
        for cid, price, date in PRIMARY_PRICES:
            mos = enr[cid]["market_observations"]
            self.assertEqual(len(mos), 1, cid)
            mo = mos[0]
            self.assertEqual(mo["market"], "AT")
            self.assertEqual(mo["currency"], "EUR")
            self.assertEqual(mo["price_value"], price, cid)
            self.assertEqual(mo["price_basis"], "uvp_gross")
            self.assertEqual(mo["price_date"], date, cid)
            self.assertEqual(mo["vat_status"], "brutto_incl_vat")
            self.assertEqual(mo["source_ids"], [PRICE_SOURCE])
        # exactness also means: nothing extra was filled
        self.assertEqual(enr["byd.atto-2.standard.bev"]["market_observations"], [])
        self.assertEqual(enr["byd.atto-3.design.fwd.bev"]["specs_fill"], {})
        self.assertEqual(enr["byd.atto-3.design.fwd.bev"]["assertions"], {})

    def test_digest_carries_every_table_b_value_exact(self):
        staged = {(i["config_id"], i["field"]): i for i in self.digest["staged"]}
        self.assertEqual(len(staged), 6)
        for cid, weight, label in WEIGHT_PREFILL:
            item = staged[(cid, "at_own_weight_kg")]
            self.assertEqual(item["value"], weight, cid)
            self.assertEqual(item["source_type"], "secondary")
            self.assertEqual(item["ledger_field"], "at_own_weight_kg")
            self.assertEqual(item["label"], label, cid)
        for cid, power in STAGED_SECONDARY:
            item = staged[(cid, "electric_continuous_power_kw")]
            self.assertEqual(item["value"], power, cid)
            self.assertEqual(item["source_type"], "secondary")
            self.assertEqual(item["label"], "unconfirmed, one source")
        self.assertEqual(len(self.digest["staged_secondary_c"]), 2)
        self.assertEqual({(i["config_id"], i["value"]) for i in self.digest["staged_secondary_c"]},
                         set(STAGED_SECONDARY))
        prefill = {i["config_id"]: i for i in self.digest["at_own_weight_prefill"]}
        self.assertEqual(set(prefill), {cid for cid, _w, _l in WEIGHT_PREFILL})
        for cid, weight, label in WEIGHT_PREFILL:
            self.assertEqual(prefill[cid]["value"], weight, cid)
            self.assertEqual(prefill[cid]["label"], label, cid)
            self.assertEqual(prefill[cid]["source_id"], SOURCE)

    # -- ledger (consolidated_vehicle_inventory.json) -------------------------

    def test_primary_specs_canonical_and_exact(self):
        for (cid, field), value in PRIMARY_SPECS.items():
            cfg = self._resolve(cid)
            self.assertIsNotNone(cfg, cid)
            self.assertEqual(cfg["specs"][field], value, f"{cid}.{field}")
            if cid not in self.merged:
                self.assertEqual(cfg["spec_provenance"][field], SOURCE, f"{cid}.{field}")
            self.assertIn("ROSETTA_R_INT_022", cfg.get("evidence_flags") or [], cid)

    def test_primary_prices_canonical_and_exact(self):
        for cid, price, date in PRIMARY_PRICES:
            cfg = self._resolve(cid)
            self.assertIsNotNone(cfg, cid)
            mos = [m for m in (cfg.get("market_observations") or [])
                   if PRICE_SOURCE in (m.get("source_ids") or [])]
            self.assertEqual(len(mos), 1, cid)
            mo = mos[0]
            self.assertEqual(mo["market"], "AT")
            self.assertEqual(mo["price_value"], price, cid)
            self.assertEqual(mo["price_date"], date, cid)
            self.assertEqual(mo["price_basis"], "uvp_gross")

    def test_weights_are_secondary_prefill_with_label(self):
        for cid, weight, label in WEIGHT_PREFILL:
            cfg = self._resolve(cid)
            self.assertIsNotNone(cfg, cid)
            if cfg["specs"].get("at_own_weight_kg") == weight:
                self.assertEqual(cfg["specs"]["at_own_weight_kg"], weight, cid)
                self.assertEqual(cfg["spec_provenance"]["at_own_weight_kg"], label, cid)
            else:
                self.assertEqual(cfg["specs"].get("curb_weight_kg"), weight, cid)

    def test_blocked_weights_still_null(self):
        # R-INT-022 fills no weight here. Pilot mode (R-INT-025) may fill a
        # derived/inferred value (confidence != verified, needs_research=True);
        # the verified R-INT-022 value stays null.
        for cid in WEIGHT_STILL_NULL:
            cfg = self._resolve(cid)
            self.assertIsNotNone(cfg, cid)
            aow = cfg["specs"].get("at_own_weight_kg")
            prov = str((cfg.get("spec_provenance") or {}).get("at_own_weight_kg", ""))
            self.assertNotIn("R-INT-022", prov, cid)
            if aow is not None:
                self.assertIn(cfg.get("spec_confidence", {}).get("at_own_weight_kg"), ("derived", "inferred"), cid)
                self.assertTrue(prov.startswith(("derived:", "inferred:")), cid)
                self.assertIn("at_own_weight_kg", cfg.get("needs_research_fields") or [], cid)

    def test_not_offered_marks(self):
        for cid, reason in NOT_OFFERED_IN_AT.items():
            cfg = self._resolve(cid)
            self.assertIsNotNone(cfg, cid)
            self.assertEqual(cfg["market_status"], "not_offered_in_AT", cid)
            if cid not in self.merged:
                self.assertEqual(cfg["market_status_reason"], reason, cid)
        self.assertEqual(self.digest["not_sold_in_AT"], NOT_OFFERED_IN_AT)
        exc = {e["config_id"]: e["reason"] for e in self.digest["market_status_exceptions"]}
        self.assertEqual(exc, NOT_OFFERED_IN_AT)

    def test_at_market_status_counts(self):
        counts = {}
        for c in self.inv["configurations"]:
            counts[c.get("market_status")] = counts.get(c.get("market_status"), 0) + 1
        # Integrated chain (R-INT-027): 2 before + 3 new + 2 R-INT-020 JAECOO
        # exceptions; the None bucket grows with the R-INT-028/029 top-200 ingests, shrinks
        # by 8 with the R-INT-031 Renault 5 fold (13 overlapping R5 rows -> 5 canonical
        # trims, 1787 rows) and by 1 net with the R-INT-032 Renault line-up round
        # (14 rows folded, 23 created, 10 unmatched rows marked historical -> 1796 rows).
        # R-INT-034 adds 7 current-generation Enyaq configs -> 1803; 8 rows get
        # not_sold_new (old Enyaq 50/60/80/80x, Citane/EQT, i4 M50) and the run-out
        # E-408 becomes historical.
        self.assertEqual(counts.get("not_offered_in_AT"), 6)
        self.assertEqual(counts.get("used_market_only"), 16)  # R-INT-033 historical known facts
        self.assertEqual(counts.get("price_outdated"), 2)
        self.assertEqual(counts.get("quarantined"), 1)
        self.assertEqual(counts.get("not_sold_new"), 8)  # R-INT-034
        self.assertEqual(counts.get("historical"), 43)  # R-INT-037 + 1 R-INT-038 agent research
        # R-INT-041 folded one Skoda Enyaq 85 SUV duplicate into skoda.enyaq.85-suv.bev.
        self.assertEqual(counts.get(None), 1687)  # R-INT-037 + R-INT-038 + R-INT-041 fold
        self.assertEqual(sum(counts.values()), len(self.inv["configurations"]))

    def test_atto3_evo_config_untouched(self):
        # Atto 3 FL / EV Design folded into byd.atto-3.design.fwd.bev (R-INT-037):
        # the staged secondary power must not become canonical, and the R-INT-018
        # price observation survives on the survivor.
        cfg = self._resolve("byd.atto-3.ev-design.bev")
        self.assertIsNotNone(cfg)
        self.assertIsNone(cfg["specs"].get("electric_continuous_power_kw"))
        for field, prov in (cfg.get("spec_provenance") or {}).items():
            if field == "electric_continuous_power_kw":
                self.assertNotIn("R-INT-022", str(prov), field)
        at18 = [m for m in (cfg.get("market_observations") or [])
                if m.get("market") == "AT" and "R-INT-018" in (m.get("source_ids") or [])]
        self.assertEqual(len(at18), 1)
        self.assertEqual(at18[0].get("price_value"), 42990.0)
        self.assertEqual(at18[0].get("price_date"), "2025-02")
        self.assertNotIn(PRICE_SOURCE, at18[0].get("source_ids") or [])

    def test_staged_secondary_values_not_canonical(self):
        for cid, power in STAGED_SECONDARY:
            cfg = self._resolve(cid)
            self.assertIsNotNone(cfg, cid)
            self.assertIsNone(cfg["specs"].get("electric_continuous_power_kw"), cid)
            prov = str((cfg.get("spec_provenance") or {}).get("electric_continuous_power_kw", ""))
            self.assertNotIn("R-INT-022", prov, cid)

    def test_no_config_outside_the_round_was_touched(self):
        marked = set()
        for c in self.inv["configurations"]:
            blob = json.dumps(c, ensure_ascii=False)
            if "R-INT-022" in blob or "R_INT_022" in blob:
                marked.add(c["config_id"])
        expected_marked = {self._resolve(cid)["config_id"] if self._resolve(cid) else cid for cid in ENRICHED_CONFIGS}
        self.assertEqual(marked, expected_marked)
        not_offered = {c["config_id"] for c in self.inv["configurations"]
                       if c.get("market_status") == "not_offered_in_AT"}
        # R-INT-020 (integrated via R-INT-027) adds two JAECOO not-offered exceptions.
        r_int_020_not_offered = {"jaecoo.7.hev.hev", "jaecoo.7.phev-4x4.awd.phev"}
        expected_not_offered = {self._resolve(cid)["config_id"] if self._resolve(cid) else cid
                                for cid in (set(NOT_OFFERED_IN_AT) | NOT_OFFERED_BEFORE | r_int_020_not_offered)}
        self.assertEqual(not_offered, expected_not_offered)

    def test_atto3_design_fwd_got_only_the_price(self):
        cfg = self.by_id["byd.atto-3.design.fwd.bev"]
        self.assertIsNone(cfg["specs"].get("electric_continuous_power_kw"))
        # Pilot mode (R-INT-025) + R-INT-030: derived from curb as the EU running order
        # (curb - 75, confidence inferred - the curb label does not say DIN).
        self.assertEqual(cfg["specs"].get("at_own_weight_kg"), 1675.0)
        self.assertEqual(cfg["spec_confidence"].get("at_own_weight_kg"), "inferred")
        self.assertIn("at_own_weight_kg", cfg.get("needs_research_fields") or [])
        mos = [m for m in (cfg.get("market_observations") or [])
               if PRICE_SOURCE in (m.get("source_ids") or [])]
        self.assertEqual(len(mos), 1)
        self.assertEqual(mos[0]["price_value"], 42990.0)
        self.assertEqual(mos[0]["price_date"], "2025-01-01")

    # -- SQLite inventory (engine artefact) -----------------------------------

    def test_db_prices_exact(self):
        rows = self.conn.execute(
            "select config_id, price_value, price_date from market_observations "
            "where market = 'AT' and source_ids_json like '%R-INT-022%'").fetchall()
        expected = sorted((self._resolve_db(cid), price, date) for cid, price, date in PRIMARY_PRICES)
        self.assertEqual(sorted(rows), expected)

    def test_db_weights_applied_and_blocked_null(self):
        for cid, weight, _label in WEIGHT_PREFILL:
            db_cid = self._resolve_db(cid)
            row = self.conn.execute(
                "select at_own_weight_kg, curb_weight_kg from configurations where config_id = ?",
                (db_cid,)).fetchone()
            self.assertIsNotNone(row, cid)
            if row[0] == weight:
                self.assertEqual(row[0], weight, cid)
            else:
                self.assertEqual(row[1], weight, cid)
        for cid in WEIGHT_STILL_NULL:
            db_cid = self._resolve_db(cid)
            row = self.conn.execute(
                "select at_own_weight_kg from configurations where config_id = ?",
                (db_cid,)).fetchone()
            self.assertIsNotNone(row, cid)
            # Pilot mode (R-INT-025): derived/inferred fills may apply; the
            # verified R-INT-022 value stays null (checked in the ledger test).
            cfg = self._resolve(cid)
            self.assertIsNotNone(cfg, cid)
            self.assertEqual(row[0], cfg["specs"].get("at_own_weight_kg"), cid)
            if row[0] is not None:
                self.assertIn(cfg.get("spec_confidence", {}).get("at_own_weight_kg"), ("derived", "inferred"), cid)

    def test_db_primary_spec_assertions_exact(self):
        rows = self.conn.execute(
            "select config_id, field_name, value_num from spec_assertions "
            "where source_id = ?", (SOURCE,)).fetchall()
        expected = sorted((self._resolve_db(cid), field, float(value))
                          for (cid, field), value in PRIMARY_SPECS.items())
        self.assertEqual(sorted(rows), expected)

    def test_db_primary_spec_columns_exact(self):
        for (cid, field), value in PRIMARY_SPECS.items():
            db_cid = self._resolve_db(cid)
            row = self.conn.execute(
                f"select {field} from configurations where config_id = ?", (db_cid,)).fetchone()
            self.assertIsNotNone(row, cid)
            self.assertEqual(row[0], float(value), f"{cid}.{field}")

    def test_db_staged_power_not_applied(self):
        for cid, _power in STAGED_SECONDARY:
            db_cid = self._resolve_db(cid)
            row = self.conn.execute(
                "select electric_continuous_power_kw from configurations where config_id = ?",
                (db_cid,)).fetchone()
            self.assertIsNotNone(row, cid)
            self.assertIsNone(row[0], cid)

    def test_db_market_status_counts(self):
        rows = dict(self.conn.execute(
            "select market_status, count(*) from configurations group by market_status"))
        # Integrated chain (R-INT-027): counts match test_at_market_status_counts.
        self.assertEqual(rows.get("not_offered_in_AT"), 6)
        self.assertEqual(rows.get("used_market_only"), 16)  # R-INT-033 historical known facts
        self.assertEqual(rows.get("price_outdated"), 2)
        self.assertEqual(rows.get("quarantined"), 1)
        self.assertEqual(rows.get("not_sold_new"), 8)  # R-INT-034
        self.assertEqual(rows.get("historical"), 43)  # R-INT-037 + 1 R-INT-038 agent research
        # R-INT-041 folded one Skoda Enyaq 85 SUV duplicate into skoda.enyaq.85-suv.bev.
        self.assertEqual(rows.get(None), 1687)  # R-INT-037 + R-INT-038 + R-INT-041 fold
        for cid in NOT_OFFERED_IN_AT:
            db_cid = self._resolve_db(cid)
            row = self.conn.execute(
                "select market_status from configurations where config_id = ?",
                (db_cid,)).fetchone()
            self.assertEqual(row[0], "not_offered_in_AT", cid)


if __name__ == "__main__":
    unittest.main()
