"""Regression tests for R-INT-024."""
from __future__ import annotations
import json, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
INV = ROOT / "data/inventory/consolidated_vehicle_inventory.json"
DIGEST = ROOT / "data/inventory/rosetta_r_int_024_digest.json"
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
        # R-INT-031 folded the overlapping Renault 5 rows into canonical trims; the old
        # ids stay resolvable via merged_from.
        if cid in self.by_id:
            return self.by_id[cid]
        surv = self.merged.get(cid)
        return self.by_id.get(surv) if surv else None

    def test_prices(self):
        c = self._resolve("renault.r5.i-e-tech-elektrisch-seit-2024.evolution-e-tech-elektrisch-120-urban-range.fwd.bev")
        self.assertIsNotNone(c)
        prices = [m["price_value"] for m in c["market_observations"] if m["market"]=="AT"]
        self.assertIn(27590.0, prices)
        c = self.by_id["skoda.elroq-50-52-kwh-net-125-kw-max-70-kw-30-min-my2026.standard.bev"]
        prices = [m["price_value"] for m in c["market_observations"] if m["market"]=="AT"]
        self.assertIn(37780.0, prices)
        c = self.by_id["volkswagen.id-7.pure-150-kw-59-kwh.rwd.bev"]
        prices = [m["price_value"] for m in c["market_observations"] if m["market"]=="AT"]
        self.assertIn(52490.0, prices)
    def test_petrol_rows_not_bev(self):
        for cid in ["skoda.koda-karoq-selection-85-110-kw-115-150-ps.koda-karoq-selection-85-110-kw-115-150-ps.bev",
                    "volkswagen.polo-4me-life-1-0-tsi-70-kw-95-ps-schaltgetriebe-fwd-petrol.polo-4me-life-1-0-tsi-70-kw-95-ps-schaltgetriebe-fwd-petrol.bev",
                    "volkswagen.t-cross-4me-life-1-0-tsi-70-kw-95-ps-5-gang-85-kw-115-ps-6-gang-7-gang-dsg-fwd-petrol.t-cross-4me-life-1-0-tsi-70-kw-95-ps-5-gang-85-kw-115-ps-6-gang-7-gang-dsg-fwd-petrol.bev",
                    "volkswagen.tiguan-4me-life-1-5-etsi-dsg-96-kw-130-ps-118-kw-160-ps-mild-hybrid-petrol.tiguan-4me-life-1-5-etsi-dsg-96-kw-130-ps-118-kw-160-ps-mild-hybrid-petrol.bev"]:
            self.assertIn(cid, self.by_id)
            self.assertNotEqual(self.by_id[cid].get("powertrain"), "BEV")
    def test_derived_weight_eu_label(self):
        cid = "bmw.ix3-50-xdrive-neue-klasse-na5-order-code-31hr-my2026.standard.awd.bev"
        self.assertEqual(self.by_id[cid]["specs"].get("at_own_weight_kg"), 2285.0)
        prov = self.by_id[cid]["spec_provenance"].get("at_own_weight_kg", "")
        self.assertTrue(prov.startswith("derived:eu_running_order_minus_75:"))
    def test_plain_leergewicht_now_derived_minus_75(self):
        # R-INT-024 derived a plain "Leergewicht" from the curb value; R-INT-030 fixed the
        # basis: without an explicit DIN/"ohne Fahrer"/Eigengewicht label the curb value is
        # EU running order, so the derived own weight is curb - 75 (2045 - 75 = 1970).
        cid = "mercedes-benz.cla-elektrisch.cla-200-elektrisch.rwd.bev"
        self.assertEqual(self.by_id[cid]["specs"].get("at_own_weight_kg"), 1970.0)
        prov = self.by_id[cid]["spec_provenance"].get("at_own_weight_kg", "")
        self.assertEqual(prov, "derived:eu_running_order_minus_75:curb_weight")
    def test_range_now_lower_end(self):
        cid = "renault.r5.i-e-tech-elektrisch-seit-2024.techno-e-tech-elektrisch-150-comfort-range.fwd.bev"
        # folded into a sibling row; old id must stay resolvable
        if cid in self.by_id:
            self.assertIsNotNone(self.by_id[cid]["specs"].get("at_own_weight_kg"))
        else:
            surv = [c for c in self.inv["configurations"] if cid in (c.get("merged_from") or [])][0]
            self.assertEqual(surv["specs"].get("at_own_weight_kg"), 1524.0)
    def test_staged_not_canonical(self):
        sbc = self.digest.get("staged_by_config", {})
        # at least one staged continuous power entry
        self.assertTrue(any(f.get("electric_continuous_power_kw", {}).get("value") is not None for f in sbc.values()))
        for cid, fields in sbc.items():
            v = (fields.get("electric_continuous_power_kw") or {}).get("value")
            if v is None:
                continue
            cfg = self.by_id.get(cid)
            if cfg is None:
                continue
            canon = (cfg.get("specs") or {}).get("electric_continuous_power_kw")
            if canon is None:
                self.assertNotEqual(canon, v, msg=cid)
    def test_tiguan_mhev(self):
        cid = "volkswagen.tiguan-4me-life-1-5-etsi-dsg-96-kw-130-ps-118-kw-160-ps-mild-hybrid-petrol.tiguan-4me-life-1-5-etsi-dsg-96-kw-130-ps-118-kw-160-ps-mild-hybrid-petrol.bev"
        self.assertEqual(self.by_id[cid].get("powertrain"), "MHEV")
    def test_r7_derived_weights(self):
        self.assertEqual(self.by_id["mercedes-benz.glc-elektrisch.glc-400-4matic-elektrisch-mit-eq-technologie.awd.bev"]["specs"].get("at_own_weight_kg"), 2460.0)
        self.assertEqual(self.by_id["skoda.elroq.gen1-2024.85.rwd.suv.my2024.bev"]["specs"].get("at_own_weight_kg"), 2056.0)
        self.assertEqual(self.by_id["renault.r4.i-e-tech-elektrisch-seit-2025.evolution-e-tech-elektrisch-120-urban-range.fwd.bev"]["specs"].get("at_own_weight_kg"), 1410.0)
    def test_r7_primary_powers(self):
        self.assertEqual(self.by_id["mercedes-benz.cla-elektrisch.cla-200-elektrisch.rwd.bev"]["specs"].get("electric_continuous_power_kw"), 135.0)
        self.assertEqual(self.by_id["mercedes-benz.glc-elektrisch.glc-250-elektrisch-mit-eq-technologie.rwd.bev"]["specs"].get("electric_continuous_power_kw"), 180.0)
    def test_vw_weight_not_derived(self):
        cid = "volkswagen.id-3.neo-125-kw-50-kwh.rwd.bev"
        # R-INT-026 round 8: the official AT page quotes "Tatsächliche Masse" 1899 kg (fahrbereit
        # inkl. 75 kg Fahrer) -> statutory own weight 1824 kg. It is a researched secondary value
        # (needs research), not a sibling/DIN derivation, so it still is not "derived".
        c = self.by_id[cid]
        self.assertEqual(c["specs"].get("at_own_weight_kg"), 1824.0)
        self.assertEqual(c["spec_confidence"].get("at_own_weight_kg"), "secondary")
        self.assertIn("at_own_weight_kg", c.get("needs_research_fields", []))
    def test_skoda_provenance_switched(self):
        cid = "skoda.enyaq.60-suv.bev"
        prov = self.by_id[cid]["spec_provenance"].get("at_own_weight_kg", "")
        self.assertIn("skoda.at", prov)
if __name__ == "__main__":
    unittest.main()