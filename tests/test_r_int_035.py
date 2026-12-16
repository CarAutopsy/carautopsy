"""R-INT-035: BMW BEV generation / model-year identity (derived, labelled) + iX1 folds."""
import json
import unittest
from pathlib import Path

INV = Path(__file__).resolve().parents[1] / "data/inventory/consolidated_vehicle_inventory.json"


class RInt035(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inv = json.loads(INV.read_text(encoding="utf-8"))
        cls.by_id = {c["config_id"]: c for c in cls.inv["configurations"]}

    def test_derived_values_are_labelled(self):
        filled = 0
        for c in self.inv["configurations"]:
            if c.get("make_slug") != "bmw" or c.get("powertrain") != "BEV":
                continue
            for f in ("generation", "model_year"):
                prov = c.get(f + "_provenance")
                if prov and not prov.startswith("recovered:"):  # ROSETTA final: sibling/record-text recovery
                    self.assertTrue(prov.startswith("derived:R-INT-035") or prov.startswith("derived:R-INT-037"),
                                    (c["config_id"], prov))
                    if prov.startswith("derived:R-INT-035"):
                        self.assertEqual(c.get(f + "_confidence"), "derived")
                    else:
                        self.assertEqual(c.get(f + "_confidence"), "derived_weak")
                    self.assertIn(f, c.get("needs_research_fields") or [])
                    filled += 1
        self.assertGreaterEqual(filled, 30)

    def test_chassis_codes(self):
        expect = {"bmw.i5.": "G60", "bmw.i7.": "G70", "bmw.ix2.": "U10", "bmw.ix1.": "U11",
                  "bmw.i4.": "G26", "bmw.ix3-": "NA5", "bmw.ix.": "I20", "bmw.x5.i-60": "G65"}
        for c in self.inv["configurations"]:
            for pre, gen in expect.items():
                if c["config_id"].startswith(pre) and c.get("powertrain") == "BEV":
                    self.assertEqual(c.get("generation"), gen, c["config_id"])

    def test_ix1_duplicates_folded(self):
        for keep, gone in (("bmw.ix1.u11.edrive20.bev", "bmw.ix1.edrive20-150-kw-204-ps-1-stufen-getriebe.bev"),
                           ("bmw.ix1.u11.xdrive30.bev", "bmw.ix1.xdrive30-225-kw-306-ps-1-stufen-getriebe.awd.bev")):
            self.assertNotIn(gone, self.by_id)
            self.assertIn(gone, self.by_id[keep].get("merged_from") or [])

    def test_no_year_invented_without_a_current_price(self):
        c = next(c for c in self.inv["configurations"] if c["config_id"].startswith("bmw.ix.xdrive60"))
        self.assertTrue(str(c.get("model_year_provenance", "")).startswith("derived:R-INT-037"))


if __name__ == "__main__":
    unittest.main()
