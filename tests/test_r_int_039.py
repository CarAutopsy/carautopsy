"""R-INT-039: derived drivetrains (gap only), powertrain fixes.

The former BYD Atto 2 FWD->RWD correction was removed by the owner decision of
2026-12-15 (R-INT-044: the car is front-wheel drive).
"""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import consolidate_vehicle_inventory as cvi  # noqa: E402

VITARA_AWD = ("suzuki.vitara-e-vitara.vitara-ii-facelift-ab-07-2024-e-vitara-ab-01-2026."
              "e-vitara-61-kwh-allgrip-e-shine-135-kw-183-ps-stand-jan-2026.bev")
OPEL_FWD = "opel.corsa.electric-long-range.bev"
YARIS = ("toyota.yaris-cross-teamplayer-1-5l-hybrid-2wd-automatik-e-cvt-96-kw-130-ps-hev."
         "yaris-cross-teamplayer-1-5l-hybrid-2wd-automatik-e-cvt-96-kw-130-ps-hev.bev")
XPENG_EREV = "xpeng.l03-d03v.powerx-long-range-erev.rwd.bev"


class RInt039(unittest.TestCase):
    def test_fills_only_gaps_with_derived_labels(self):
        c = {"config_id": OPEL_FWD, "drivetrain": None}
        kept = {"config_id": VITARA_AWD, "drivetrain": "RWD"}  # existing value wins
        inv = {"configurations": [c, kept], "summary": {}}
        cvi.r_int_039_integrate(inv)
        self.assertEqual(c["drivetrain"], "FWD")
        self.assertEqual(c["drivetrain_provenance"], "derived:R-INT-039:siblings-state-fwd")
        self.assertEqual(c["drivetrain_confidence"], "derived")
        self.assertTrue(c["drivetrain_needs_research"])
        self.assertEqual(kept["drivetrain"], "RWD")
        self.assertEqual(inv["summary"]["r_int_039"]["drivetrain_filled"], 1)

    def test_atto2_no_longer_corrected_to_rwd(self):
        # owner decision 2026-12-15 (R-INT-044): BYD Atto 2 is FWD; R-INT-039 must
        # leave atto-2 drivetrains untouched now.
        c = {"config_id": "byd.atto-2.active.bev", "drivetrain": "FWD"}
        other = {"config_id": "byd.atto-2-dm-i.standard.phev", "drivetrain": "FWD"}
        inv = {"configurations": [c, other], "summary": {}}
        cvi.r_int_039_integrate(inv)
        self.assertEqual(c["drivetrain"], "FWD")
        self.assertNotIn("drivetrain_provenance", c)
        self.assertEqual(other["drivetrain"], "FWD")
        self.assertNotIn("atto2_fwd_to_rwd", inv["summary"]["r_int_039"])

    def test_powertrain_fixes_flagged(self):
        yaris = {"config_id": YARIS, "powertrain": "BEV"}
        erev = {"config_id": XPENG_EREV, "make_slug": "xpeng", "powertrain": "BEV",
                "variant": "PowerX Long Range (EREV)"}
        stays = {"config_id": "xpeng.g6.oct-2026-facelift.rwd-long-range.bev",
                 "make_slug": "xpeng", "powertrain": "BEV", "variant": "RWD Long Range"}
        inv = {"configurations": [yaris, erev, stays], "summary": {}}
        cvi.r_int_039_integrate(inv)
        self.assertEqual(yaris["powertrain"], "HEV")
        self.assertTrue(any("BEV->HEV" in f for f in yaris["evidence_flags"]))
        self.assertEqual(erev["powertrain"], "EREV")
        self.assertTrue(any("BEV->EREV" in f for f in erev["evidence_flags"]))
        self.assertEqual(stays["powertrain"], "BEV")

    def test_artifact_state(self):
        inv = json.loads((ROOT / "data/inventory/consolidated_vehicle_inventory.json").read_text(encoding="utf-8"))
        s = inv["summary"]["r_int_039"]
        self.assertEqual(s, {"present": True, "drivetrain_filled": 6,
                             "powertrain_corrected": 3})
        by_id = {c["config_id"]: c for c in inv["configurations"]}
        self.assertEqual(by_id[VITARA_AWD]["drivetrain"], "AWD")
        # final artifact state: FWD via R-INT-044 (owner decision 2026-12-15)
        self.assertEqual(by_id["byd.atto-2.active.bev"]["drivetrain"], "FWD")
        self.assertEqual(by_id[YARIS]["powertrain"], "HEV")
        self.assertEqual(by_id[XPENG_EREV]["powertrain"], "EREV")
        sandero = next(c for c in inv["configurations"] if c["config_id"].startswith("dacia.sandero-my26-at-lineup"))
        self.assertEqual(sandero["powertrain"], "ICE")


if __name__ == "__main__":
    unittest.main()
