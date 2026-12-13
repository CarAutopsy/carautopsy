"""Regression tests for R-INT-024."""
from __future__ import annotations
import json, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
INV = ROOT / "data/inventory/consolidated_vehicle_inventory.json"
class T(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inv = json.loads(INV.read_text(encoding="utf-8"))
        cls.by_id = {c["config_id"]: c for c in cls.inv["configurations"]}
    def test_prices(self):
        c = self.by_id["renault.r5.i-e-tech-elektrisch-seit-2024.evolution-e-tech-elektrisch-120-urban-range.fwd.bev"]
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
if __name__ == "__main__":
    unittest.main()