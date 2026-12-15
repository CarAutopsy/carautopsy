"""R-INT-044: BYD Atto 2 is front-wheel drive (owner decision 2026-12-15, official source)."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import consolidate_vehicle_inventory as cvi  # noqa: E402

URL = "https://www.byd.com/sg/car/atto2"


class RInt044(unittest.TestCase):
    def test_sets_fwd_official_on_every_atto2_config(self):
        rwd = {"config_id": "byd.atto-2.active.bev", "drivetrain": "RWD",
               "drivetrain_provenance": "derived:R-INT-039:byd-atto-2-rear-driven",
               "drivetrain_confidence": "derived", "drivetrain_needs_research": True}
        gap = {"config_id": "byd.atto-2.standard.bev", "drivetrain": None,
               "needs_research_fields": ["drivetrain", "price"]}
        phev = {"config_id": "byd.atto-2-dm-i.standard.phev", "drivetrain": "AWD"}  # not an atto-2.* BEV row
        other = {"config_id": "byd.atto-3.design.fwd.bev", "drivetrain": "FWD"}
        inv = {"configurations": [rwd, gap, phev, other], "summary": {}}
        cvi.r_int_044_integrate(inv)
        for c in (rwd, gap):
            self.assertEqual(c["drivetrain"], "FWD")
            self.assertEqual(c["drivetrain_provenance"], "official:R-INT-044:" + URL)
            self.assertEqual(c["drivetrain_confidence"], "official")
            self.assertFalse(c["drivetrain_needs_research"])
            self.assertTrue(any("R-INT-044" in f and "front-wheel drive" in f
                                for f in c["evidence_flags"]))
        self.assertNotIn("drivetrain", gap["needs_research_fields"])
        self.assertIn("price", gap["needs_research_fields"])
        self.assertEqual(phev["drivetrain"], "AWD")
        self.assertNotIn("drivetrain_provenance", other)
        self.assertEqual(inv["summary"]["r_int_044"], {"present": True, "drivetrain_set": 2})

    def test_artifact_state(self):
        inv = json.loads((ROOT / "data/inventory/consolidated_vehicle_inventory.json").read_text(encoding="utf-8"))
        s = inv["summary"]["r_int_044"]
        self.assertEqual(s["present"], True)
        self.assertEqual(s["drivetrain_set"], 2)
        by_id = {c["config_id"]: c for c in inv["configurations"]}
        for cid in ("byd.atto-2.active.bev", "byd.atto-2.standard.bev"):
            c = by_id[cid]
            self.assertEqual(c["drivetrain"], "FWD")
            self.assertEqual(c["drivetrain_provenance"], "official:R-INT-044:" + URL)
            self.assertEqual(c["drivetrain_confidence"], "official")
            self.assertFalse(c["drivetrain_needs_research"])
            self.assertNotIn("drivetrain", c.get("needs_research_fields") or [])
            self.assertTrue(any(f.startswith("R-INT-044:") for f in c["evidence_flags"]))


if __name__ == "__main__":
    unittest.main()
