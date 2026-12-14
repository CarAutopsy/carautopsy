"""Regression tests for R-INT-026 (round-8 Qwen ingest, R-INT-025 pilot rules)."""
from __future__ import annotations
import json, sqlite3, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INV = ROOT / "data/inventory/consolidated_vehicle_inventory.json"
DB = ROOT / "data/inventory/carautopsy.db"
DIGEST = ROOT / "data/inventory/rosetta_r_int_026_digest.json"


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

    def test_elroq_85_continuous_power_89(self):
        for cid in ("skoda.elroq.gen1-2024.85.rwd.suv.my2024.bev", "skoda.elroq.koda-85.bev"):
            c = self._resolve(cid)
            self.assertIsNotNone(c, cid)
            self.assertEqual(c["specs"].get("electric_continuous_power_kw"), 89.0, cid)
            self.assertEqual(c["spec_confidence"].get("electric_continuous_power_kw"), "secondary", cid)
            self.assertIn("electric_continuous_power_kw", c.get("needs_research_fields", []), cid)

    def test_enyaq_85x_continuous_power_77(self):
        for cid in ("skoda.enyaq.85x-suv.bev", "skoda.enyaq.85x-awd.bev",
                    "skoda.enyaq.facelift-2025.85x.awd.suv.my2025.bev"):
            c = self._resolve(cid)
            self.assertIsNotNone(c, cid)
            self.assertEqual(c["specs"].get("electric_continuous_power_kw"), 77.0, cid)
            self.assertIn("electric_continuous_power_kw", c.get("needs_research_fields", []), cid)

    def test_vw_id3_neo_value_present_with_needs_research(self):
        c = self._resolve("volkswagen.id-3.neo-125-kw-50-kwh.rwd.bev")
        self.assertIsNotNone(c)
        # WLTP consumption filled from the official AT page, labelled and flagged.
        self.assertEqual(c["specs"].get("wltp_consumption_kwh_100km"), 14.1)
        self.assertIn("wltp_consumption_kwh_100km", c.get("needs_research_fields", []))
        self.assertEqual(c["spec_confidence"].get("wltp_consumption_kwh_100km"), "secondary")
        # "Tatsächliche Masse" 1899 kg includes the 75 kg driver -> statutory own weight 1824 kg.
        self.assertEqual(c["specs"].get("at_own_weight_kg"), 1824.0)
        self.assertIn("at_own_weight_kg", c.get("needs_research_fields", []))

    def test_no_verified_value_changed(self):
        # Verified sentinels on rows R8 touched (fields R8 did not fill) stay verified and unchanged.
        for cid, f, val in (("skoda.elroq.85x.bev", "gross_vehicle_weight_kg", 2719.0),
                            ("skoda.enyaq.85x-suv.bev", "gross_vehicle_weight_kg", 2750.0)):
            c = self.by_id[cid]
            self.assertEqual(c["specs"].get(f), val, cid)
            self.assertEqual(c["spec_confidence"].get(f), "verified", cid)
        # R8 never writes a verified value: every R8-sourced field is secondary + needs_research.
        for c in self.inv["configurations"]:
            prov = c.get("spec_provenance") or {}
            conf = c.get("spec_confidence") or {}
            nr = c.get("needs_research_fields") or []
            for f, p in prov.items():
                if str(p).startswith("R-INT-026"):
                    self.assertEqual(conf.get(f), "secondary", (c["config_id"], f))
                    self.assertIn(f, nr, (c["config_id"], f))

    def test_no_config_lost(self):
        # Every round-8 config_id still resolves (own row or the row it was folded into).
        for e in self.digest["configs"]:
            self.assertIsNotNone(self._resolve(e["config_id"]), e["config_id"])
        # JSON and SQLite agree; Tesla baseline intact. R-INT-026 itself added/removed no
        # configuration; the ledger total reflects the later R-INT-028/029 top-200 ingests,
        # the R-INT-031 Renault 5 fold (13 overlapping R5 rows -> 5 canonical trims,
        # 1795 -> 1787) and the R-INT-032 Renault line-up round (14 rows folded,
        # 23 created -> 1796); R-INT-034 added 9 current-generation Enyaq/G9 configs
        # -> 1803 (R-INT-034: 7 Enyaq configs; the current G9 already exists).
        self.assertEqual(len(self.inv["configurations"]), 1801)  # R-INT-035 folded 2 iX1 duplicates
        conn = sqlite3.connect(f"file:{DB.as_posix()}?mode=ro", uri=True)
        try:
            db_ids = {r[0] for r in conn.execute("SELECT config_id FROM configurations")}
        finally:
            conn.close()
        self.assertEqual(db_ids, set(self.by_id))
        self.assertEqual(sum(1 for c in self.inv["configurations"] if c["make"] == "Tesla"), 26)

    def test_at_price_observation_recorded(self):
        c = self.by_id["bmw.i5.m60-xdrive-442-kw-601-ps-at.awd.bev"]
        obs = [m for m in c.get("market_observations", []) if m.get("source_id") == "R-INT-026"]
        self.assertTrue(any(m["market"] == "AT" and m["price_value"] == 99360.0 and m["price_date"] for m in obs))


if __name__ == "__main__":
    unittest.main()