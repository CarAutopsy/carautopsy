"""Adversarial publication-isolation tests. Expected answers are written by hand."""
import copy
import json
import unittest
from pathlib import Path
from unittest import mock

from scripts import build_r_int_009_artifacts as r009
from scripts import build_r_int_010_tco_suite as r010

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = "NEXUS #101"
RESTRICTED = "catalog:private-record.json"
FIELDS = ("wltp_consumption_kwh_100km", "gross_vehicle_weight_kg",
          "at_own_weight_kg", "electric_continuous_power_kw")


def offer(market, source=PUBLIC):
    return {"market": market, "currency": "EUR", "price_value": 40000, "source_id": source}


def config():
    return {
        "config_id": "synthetic.bev", "make": "Synthetic", "model": "S", "variant": "V",
        "source_kinds": ["NEXUS PUBLIC_ONLY"], "provenance": [PUBLIC],
        "specs": {"wltp_consumption_kwh_100km": 16.0, "gross_vehicle_weight_kg": 2200,
                  "at_own_weight_kg": 1800, "electric_continuous_power_kw": 90},
        "spec_provenance": {field: PUBLIC for field in FIELDS},
        "market_observations": [offer("AT"), offer("DE")],
    }


def visibility(cfg, market):
    return r010.scenario_visibility(cfg, market, r010.pick_eu_offer(cfg, market))


class PublicationIsolationTests(unittest.TestCase):
    def test_fully_public_control(self):
        self.assertEqual(visibility(config(), "AT"), "PUBLIC_ONLY")
        self.assertEqual(visibility(config(), "DE"), "PUBLIC_ONLY")

    def test_missing_field_provenance_blocks(self):
        for field in FIELDS:
            with self.subTest(field=field):
                cfg = config()
                del cfg["spec_provenance"][field]
                self.assertEqual(visibility(cfg, "AT"), "INTERNAL")

    def test_restricted_selected_evidence_blocks_despite_public_observations(self):
        for field in FIELDS:
            with self.subTest(field=field):
                cfg = config()
                cfg["provenance"] = [PUBLIC, RESTRICTED]
                cfg["spec_provenance"][field] = RESTRICTED
                self.assertEqual(visibility(cfg, "AT"), "INTERNAL")

    def test_restricted_measured_consumption_is_not_covered_by_public_wltp(self):
        cfg = config()
        cfg["specs"]["measured_consumption_kwh_100km"] = 18.0
        cfg["spec_provenance"]["measured_consumption_kwh_100km"] = RESTRICTED
        self.assertEqual(visibility(cfg, "AT"), "INTERNAL")

    def test_authorized_at_offer_cannot_authorize_restricted_de(self):
        cfg = config()
        cfg["market_observations"] = [offer("AT"), offer("DE", RESTRICTED)]
        self.assertEqual(visibility(cfg, "DE"), "INTERNAL")
        self.assertEqual(r010.scenario_visibility(cfg, "DE", offer("AT")), "INTERNAL")

    def test_missing_eligible_offer_fails_closed(self):
        cfg = config()
        cfg["market_observations"] = []
        self.assertEqual(visibility(cfg, "AT"), "INTERNAL")
        self.assertEqual(r010.scenario_visibility(cfg), "INTERNAL")

    def test_fallback_generator_applies_the_per_field_gate(self):
        inventory = json.loads((ROOT / "data/inventory/consolidated_vehicle_inventory.json")
                               .read_text(encoding="utf-8"))
        base = next(c for c in inventory["configurations"] if c["config_id"] == "skoda.elroq.60.bev")
        for expected, source in (("PUBLIC_ONLY", None), ("INTERNAL", RESTRICTED)):
            with self.subTest(expected=expected):
                cfg = copy.deepcopy(base)
                if source:
                    cfg["spec_provenance"]["at_own_weight_kg"] = source
                with mock.patch.object(r009, "_active_scenario_targets",
                                       return_value=[(cfg["config_id"], "AT", "x")]):
                    out = r009.run_10_ev_tco_scenarios({"configurations": [cfg]})
                self.assertEqual(out["scenarios"][0]["visibility"], expected)

    def test_public_scenarios_disclose_only_public_source_ids(self):
        mixed = ["catalog:private.json", PUBLIC, "atlas:x.json", "NEXUS #316", "102"]
        self.assertEqual(r009.disclosed_source_ids("PUBLIC_ONLY", mixed), [PUBLIC, "102"])
        self.assertEqual(r009.disclosed_source_ids("INTERNAL", mixed), mixed)
        inventory = json.loads((ROOT / "data/inventory/consolidated_vehicle_inventory.json")
                               .read_text(encoding="utf-8"))
        cfg = copy.deepcopy(next(c for c in inventory["configurations"]
                                 if c["config_id"] == "skoda.elroq.60.bev"))
        cfg["provenance"] = mixed
        with mock.patch.object(r009, "_active_scenario_targets",
                               return_value=[(cfg["config_id"], "AT", "x")]):
            out = r009.run_10_ev_tco_scenarios({"configurations": [cfg]})
        self.assertEqual(out["scenarios"][0]["visibility"], "PUBLIC_ONLY")
        self.assertEqual(out["scenarios"][0]["source_ids"], [PUBLIC, "102"])

    def test_committed_public_scenarios_name_no_restricted_sources(self):
        for name in ("ev_tco_scenarios_10.json", "ev_tco_scenarios_expanded.json"):
            document = json.loads((ROOT / "data/inventory" / name).read_text(encoding="utf-8"))
            for scenario in document["scenarios"]:
                if scenario["visibility"] == "PUBLIC_ONLY":
                    for source in scenario["source_ids"]:
                        self.assertNotRegex(source, r"(?i)catalog|atlas|candidate|restricted|local_only")

    def test_committed_fallback_file_labels(self):
        document = json.loads((ROOT / "data/inventory/ev_tco_scenarios_10.json")
                              .read_text(encoding="utf-8"))
        public = {s["config_id"] for s in document["scenarios"] if s["visibility"] == "PUBLIC_ONLY"}
        self.assertEqual(public, {
            "skoda.elroq.85.bev",
            "skoda.elroq.60.bev",
            "tesla.model-3.highland.standard-rwd.my2023.bev",
            "xpeng.p7-plus.oct-2026.rwd-long-range.my2026.bev",
            "xpeng.g6.oct-2026-facelift.rwd-long-range.my2026.bev",
        })


if __name__ == "__main__":
    unittest.main()
