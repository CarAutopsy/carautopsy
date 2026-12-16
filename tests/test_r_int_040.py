"""R-INT-040: derived FWD for the Fiat 600e aggregate BEV row (gap only)."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import consolidate_vehicle_inventory as cvi  # noqa: E402

FIAT600E = "fiat.600.alle-trims-pop-icon-la-prima-sport-elettrica-54-kwh.bev"
FIAT600E_ICE = "fiat.600.alle-trims-pop-icon-la-prima-sport-1-2-turbo-100.ice-petrol"
DUSTER_MHEV = ("dacia.duster-expression-mild-hybrid-140-my26-103-kw-140-ps-1-199-ccm-6-gang-manual-fwd."
               "duster-expression-mild-hybrid-140-my26-103-kw-140-ps-1-199-ccm-6-gang-manual-fwd.bev")


class RInt040(unittest.TestCase):
    def test_fills_gap_with_derived_label(self):
        c = {"config_id": FIAT600E, "drivetrain": None}
        other = {"config_id": FIAT600E_ICE, "drivetrain": None}
        inv = {"configurations": [c, other], "summary": {}}
        cvi.r_int_040_integrate(inv)
        self.assertEqual(c["drivetrain"], "FWD")
        self.assertEqual(c["drivetrain_provenance"], "derived:R-INT-040:fiat.600e siblings state FWD")
        self.assertEqual(c["drivetrain_confidence"], "derived")
        self.assertTrue(c["drivetrain_needs_research"])
        self.assertIsNone(other["drivetrain"])
        self.assertEqual(inv["summary"]["r_int_040"],
                         {"present": True, "drivetrain_filled": 1, "powertrain_corrected": 0})

    def test_duster_powertrain_corrected_to_mhev_with_flag(self):
        c = {"config_id": DUSTER_MHEV, "powertrain": "BEV", "drivetrain": "FWD"}
        inv = {"configurations": [c], "summary": {}}
        cvi.r_int_040_integrate(inv)
        self.assertEqual(c["powertrain"], "MHEV")
        self.assertEqual(c["evidence_flags"],
                         ["R-INT-040: powertrain corrected BEV->MHEV (Mild Hybrid 140, 1,199 ccm)"])
        self.assertEqual(c["drivetrain"], "FWD")
        self.assertEqual(inv["summary"]["r_int_040"]["powertrain_corrected"], 1)

    def test_duster_powertrain_already_mhev_is_noop(self):
        c = {"config_id": DUSTER_MHEV, "powertrain": "MHEV"}
        inv = {"configurations": [c], "summary": {}}
        cvi.r_int_040_integrate(inv)
        self.assertEqual(c["powertrain"], "MHEV")
        self.assertNotIn("evidence_flags", c)
        self.assertEqual(inv["summary"]["r_int_040"]["powertrain_corrected"], 0)

    def test_existing_value_never_overwritten(self):
        c = {"config_id": FIAT600E, "drivetrain": "AWD"}
        inv = {"configurations": [c], "summary": {}}
        cvi.r_int_040_integrate(inv)
        self.assertEqual(c["drivetrain"], "AWD")
        self.assertNotIn("drivetrain_provenance", c)
        self.assertEqual(inv["summary"]["r_int_040"]["drivetrain_filled"], 0)

    def test_artifact_state(self):
        inv = json.loads((ROOT / "data/inventory/consolidated_vehicle_inventory.json").read_text(encoding="utf-8"))
        self.assertEqual(inv["summary"]["r_int_040"],
                         {"present": True, "drivetrain_filled": 1, "powertrain_corrected": 1})
        by_id = {c["config_id"]: c for c in inv["configurations"]}
        self.assertEqual(by_id[FIAT600E]["drivetrain"], "FWD")
        self.assertEqual(by_id[FIAT600E]["drivetrain_provenance"],
                         "derived:R-INT-040:fiat.600e siblings state FWD")
        self.assertEqual(by_id[DUSTER_MHEV]["powertrain"], "MHEV")
        self.assertIn("R-INT-040: powertrain corrected BEV->MHEV (Mild Hybrid 140, 1,199 ccm)",
                      by_id[DUSTER_MHEV]["evidence_flags"])
        # the R-INT-038 sibling fills and the R-INT-039 drivetrains are unchanged
        self.assertEqual(by_id["fiat.600e.600-elektro-pop.bev"]["drivetrain"], "FWD")
        self.assertTrue(by_id["fiat.600e.600-elektro-pop.bev"]["drivetrain_provenance"].startswith("agent_research:R-INT-038:"))
        # R-INT-044 (owner decision 2026-12-15): BYD Atto 2 is front-wheel drive
        self.assertEqual(by_id["byd.atto-2.active.bev"]["drivetrain"], "FWD")


if __name__ == "__main__":
    unittest.main()
