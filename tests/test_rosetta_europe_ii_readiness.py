"""Regression cases for evidence holds on the ROSETTA Europe II inventory."""
import copy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_r_int_009_artifacts as baseline
import build_r_int_010_tco_suite as expanded

DATA = ROOT / "data/inventory"


class EuropeReadinessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inv = json.loads((DATA / "consolidated_vehicle_inventory.json").read_text(encoding="utf-8"))
        cls.by_id = {row["config_id"]: row for row in cls.inv["configurations"]}

    def evaluate(self, row):
        return baseline.evaluate_tco_readiness({"configurations": [row]})["entries"][0]

    def test_quarantine_overrides_complete_inputs_and_scenario_membership(self):
        row = copy.deepcopy(self.by_id[baseline.EV_TCO_SCENARIO_TARGETS[0][0]])
        clean = self.evaluate(row)
        self.assertTrue(clean["at_ready"] and clean["de_ready"])
        row["quarantine_notices"] = [{"reason": "disputed price"}]
        blocked = self.evaluate(row)
        self.assertEqual(blocked["readiness_blockers"], ["QUARANTINED"])
        self.assertEqual(blocked["tier"], "BLOCKED_EVIDENCE")
        self.assertFalse(blocked["at_ready"] or blocked["de_ready"] or blocked["scenario_verified"])
        for market in ("AT", "DE"):
            self.assertEqual(blocked[f"missing_{market.lower()}_fields"], [])
            self.assertIsNone(baseline._pick_eu_offer(row, market))
            self.assertIsNone(expanded.pick_eu_offer(row, market))

    def test_unresolved_unknown_and_absent_identity_fail_closed(self):
        clean = self.by_id[baseline.EV_TCO_SCENARIO_TARGETS[0][0]]
        for identity in ("UNRESOLVED_OBSERVATION", "UNKNOWN", None):
            row = dict(clean, identity_status=identity)
            if identity is None:
                del row["identity_status"]
            result = self.evaluate(row)
            self.assertFalse(result["at_ready"] or result["de_ready"])
            self.assertIn("UNRESOLVED_IDENTITY", result["readiness_blockers"])

    def test_gvw_only_replay_all_37_without_mutating_inventory(self):
        path = DATA / "research_europe_ii/ROSETTA-Europe-II-B002-Recovery.json"
        recovery = json.loads(path.read_text(encoding="utf-8"))
        self.assertFalse(recovery["publish"])
        self.assertEqual(len({r["config_id"] for r in recovery["records"]}), 37)
        for record in recovery["records"]:
            with self.subTest(config_id=record["config_id"]):
                row = copy.deepcopy(self.by_id[record["config_id"]])
                row["identity_status"] = "UNRESOLVED_OBSERVATION"
                row["specs"]["gross_vehicle_weight_kg"] = record["adac"]["gross_vehicle_weight_kg"]
                result = self.evaluate(row)
                self.assertEqual(result["missing_de_fields"], [])
                self.assertIn("UNRESOLVED_IDENTITY", result["readiness_blockers"])
                self.assertFalse(result["at_ready"] or result["de_ready"])

    def test_recovery_keeps_german_specs_separate_from_austrian_weight(self):
        path = DATA / "research_europe_ii/ROSETTA-Europe-II-B002-Recovery.json"
        for record in json.loads(path.read_text(encoding="utf-8"))["records"]:
            row = self.by_id[record["config_id"]]
            with self.subTest(config_id=row["config_id"]):
                if not row["spec_provenance"].get("at_own_weight_kg"):
                    self.assertIsNone(row["specs"]["at_own_weight_kg"])
                    self.assertIn("at_own_weight_kg", self.evaluate(row)["missing_at_fields"])
                for key, source in [("curb_weight_kg", "eu_mass_kg"),
                                    ("electric_continuous_power_kw", "adac_nennleistung_kw"),
                                    ("gross_vehicle_weight_kg", "gross_vehicle_weight_kg")]:
                    self.assertEqual(row["specs"][key], record["adac"][source])
                    self.assertEqual(row["spec_provenance"][key], record["source_url"])

    def test_smart_pro_price_hold_survives_missing_local_notice(self):
        row = dict(self.by_id["smart.5.pro.rwd.my2026.bev"], quarantine_notices=[])
        result = self.evaluate(row)
        self.assertIn("SMART_5_PRO_DE_PRICE_CONFLICT", result["readiness_blockers"])
        self.assertFalse(result["at_ready"] or result["de_ready"])

    def test_materialized_matrix_and_scenarios(self):
        matrix = baseline.evaluate_tco_readiness(self.inv)
        self.assertEqual(matrix, json.loads((DATA / "tco_readiness_matrix.json").read_text(encoding="utf-8")))
        entries = {row["config_id"]: row for row in matrix["entries"]}
        for entry in entries.values():
            cfg = self.by_id[entry["config_id"]]
            if cfg.get("identity_status") != "RESOLVED_CONFIGURATION" or cfg.get("quarantine_notices"):
                self.assertFalse(entry["at_ready"] or entry["de_ready"] or entry["scenario_verified"])
        for name in ("ev_tco_scenarios_10", "ev_tco_scenarios_expanded"):
            for scenario in json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))["scenarios"]:
                key = scenario["market"].lower() + "_ready"
                self.assertTrue(entries[scenario["config_id"]][key])


if __name__ == "__main__":
    unittest.main()
