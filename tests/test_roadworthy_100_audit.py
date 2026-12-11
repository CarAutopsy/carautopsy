"""Unit tests for MISSION 4 — ROADWORTHY 100 audit (scripts/audit_roadworthy_100.py)."""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
for p in (str(ROOT), str(SCRIPTS)):
    if p not in sys.path:
        sys.path.insert(0, p)

import audit_roadworthy_100 as audit  # noqa: E402


class ProvenanceClassifierTests(unittest.TestCase):
    def test_public_source_kinds(self) -> None:
        for kind in ("NEXUS PUBLIC_ONLY", "RESEARCH PACKET PUBLIC_ONLY",
                     "NEXUS #299 (Swiss ASTRA TAS Register Only)", "NEXUS B003 correction addendum"):
            self.assertTrue(audit.source_kind_is_public(kind), kind)

    def test_internal_and_unknown_source_kinds_fail_closed(self) -> None:
        for kind in ("MOTOR ATLAS", "Canonical catalogue", "Approximate candidate", None, "mystery"):
            self.assertFalse(audit.source_kind_is_public(kind), kind)

    def test_source_id_prefix_fallback(self) -> None:
        for sid in ("atlas:spring-de", "catalog:kia.ev3.json", "curated:x", "candidate:y"):
            self.assertFalse(audit.source_id_is_public(sid), sid)
        for sid in ("196:FIRST100", "NEXUS-306:HON", "R17:bmw.ix1.de.pdf", "R-INT-010:x"):
            self.assertTrue(audit.source_id_is_public(sid), sid)

    def test_field_provenance_uses_chosen_source_id(self) -> None:
        cfg = {
            "spec_provenance": {"gross_vehicle_weight_kg": "atlas:foo"},
            "spec_assertions": [
                {"field": "gross_vehicle_weight_kg", "value": 2000, "source_kind": "MOTOR ATLAS", "source_id": "atlas:foo"},
                {"field": "gross_vehicle_weight_kg", "value": 2000, "source_kind": "NEXUS PUBLIC_ONLY", "source_id": "196:bar"},
            ],
        }
        prov = audit.field_provenance(cfg, "gross_vehicle_weight_kg")
        self.assertEqual(prov["source_id"], "atlas:foo")
        self.assertEqual(prov["source_kind"], "MOTOR ATLAS")
        self.assertFalse(prov["public"])

    def test_field_provenance_assertion_only_field(self) -> None:
        cfg = {"spec_assertions": [
            {"field": "co2_wltp_gpkm", "value": 108, "source_kind": "RESEARCH PACKET PUBLIC_ONLY", "source_id": "NEXUS-306:x"},
        ]}
        prov = audit.field_provenance(cfg, "co2_wltp_gpkm")
        self.assertTrue(prov["public"])
        self.assertEqual(prov["source_kind"], "RESEARCH PACKET PUBLIC_ONLY")

    def test_offer_provenance_matches_assertion_base(self) -> None:
        cfg = {"spec_assertions": [
            {"field": "combustion_power_kw", "value": 105, "source_kind": "RESEARCH PACKET PUBLIC_ONLY", "source_id": "NEXUS-306:HON"},
        ]}
        offer = {"source_id": "NEXUS-306:HON:AT", "source_url": "https://www.honda.at/x"}
        prov = audit.offer_provenance(cfg, offer)
        self.assertTrue(prov["public"])
        self.assertEqual(prov["source_kind"], "RESEARCH PACKET PUBLIC_ONLY")

    def test_offer_provenance_internal_prefix(self) -> None:
        cfg = {"spec_assertions": []}
        offer = {"source_id": "atlas:spring-de-expression", "source_url": "https://example.org"}
        self.assertFalse(audit.offer_provenance(cfg, offer)["public"])


class ConsumedFieldsAndPayloadTests(unittest.TestCase):
    def test_bev_consumed_fields_exclude_missing(self) -> None:
        cfg = {"specs": {"gross_vehicle_weight_kg": 2435, "wltp_consumption_kwh_100km": 14.2,
                         "electric_continuous_power_kw": 68, "at_own_weight_kg": None}}
        fields = audit.consumed_spec_fields(cfg, "bev")
        self.assertIn("gross_vehicle_weight_kg", fields)
        self.assertIn("electric_continuous_power_kw", fields)
        self.assertIn("wltp_consumption_kwh_100km", fields)
        self.assertNotIn("at_own_weight_kg", fields)  # null -> not consumed, not invented

    def test_bev_peak_power_fallback(self) -> None:
        cfg = {"specs": {"electric_peak_power_kw": 150, "gross_vehicle_weight_kg": 2000,
                         "measured_consumption_kwh_100km": 15}}
        fields = audit.consumed_spec_fields(cfg, "bev")
        self.assertIn("electric_peak_power_kw", fields)
        self.assertIn("measured_consumption_kwh_100km", fields)
        self.assertNotIn("electric_continuous_power_kw", fields)

    def test_combustion_payload_does_not_invent_ignition_or_missing_fields(self) -> None:
        cfg = {
            "config_id": "x.hev", "make": "X", "model": "Y", "variant": "Z", "powertrain": "HEV",
            "specs": {"combustion_power_kw": 105, "wltp_consumption_l_100km": 4.7, "gross_vehicle_weight_kg": None},
            "spec_assertions": [
                {"field": "co2_wltp_gpkm", "value": 108, "source_kind": "RESEARCH PACKET PUBLIC_ONLY", "source_id": "NEXUS-306:x"},
                {"field": "engine_displacement_cm3", "value": 1993, "source_kind": "RESEARCH PACKET PUBLIC_ONLY", "source_id": "NEXUS-306:x"},
            ],
        }
        offer = {"price_value": 37900.0, "source_id": "NEXUS-306:x:DE"}
        payload = audit.build_combustion_payload(cfg, "DE", offer)
        self.assertEqual(payload["identity"]["powertrain"], "hev")
        self.assertNotIn("ignition_type", payload["extensions"])  # never invented
        self.assertNotIn("max_permissible_mass_kg", payload["dimensions"])  # null gvw stays absent
        self.assertEqual(payload["emissions"]["co2_wltp_gpkm"], 108.0)
        self.assertEqual(payload["extensions"]["engine_displacement_cm3"], 1993.0)
        self.assertEqual(payload["extensions"]["fuel_consumption_l_100km"]["wltp_combined"], 4.7)

    def test_ice_payload_maps_displacement_and_co2(self) -> None:
        cfg = {
            "config_id": "x.ice", "make": "X", "model": "Y", "variant": "Z", "powertrain": "ICE",
            "specs": {"combustion_power_kw": 85, "wltp_consumption_l_100km": 6.1},
            "spec_assertions": [
                {"field": "co2_wltp_gpkm", "value": 137, "source_kind": "RESEARCH PACKET PUBLIC_ONLY", "source_id": "NEXUS-322:x"},
                {"field": "engine_displacement_cm3", "value": 1498, "source_kind": "RESEARCH PACKET PUBLIC_ONLY", "source_id": "NEXUS-322:x"},
            ],
        }
        payload = audit.build_combustion_payload(cfg, "DE", {"price_value": 18190.0})
        self.assertEqual(payload["identity"]["powertrain"], "ice_petrol")
        self.assertEqual(payload["extensions"]["engine_displacement_cm3"], 1498.0)


class ConfigClassificationTests(unittest.TestCase):
    def _pair(self, accepted: bool, public: bool) -> dict:
        return {"engine_accepted": accepted, "provenance_pure_public": public}

    def test_all_blocked(self) -> None:
        self.assertEqual(audit.config_classification([self._pair(False, False)]), audit.ENGINE_BLOCKED)

    def test_all_public_accepted(self) -> None:
        self.assertEqual(audit.config_classification([self._pair(True, True), self._pair(True, True)]),
                         audit.ENGINE_ACCEPTED_PUBLIC_ONLY)

    def test_any_internal_accepted_is_mixed(self) -> None:
        self.assertEqual(audit.config_classification([self._pair(True, True), self._pair(True, False)]),
                         audit.ENGINE_ACCEPTED_MIXED_PROVENANCE)

    def test_blocked_market_does_not_downgrade_public(self) -> None:
        self.assertEqual(audit.config_classification([self._pair(True, True), self._pair(False, False)]),
                         audit.ENGINE_ACCEPTED_PUBLIC_ONLY)


class RealDataAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.audit = audit.run_audit()
        cls.summary = cls.audit["summary"]

    def test_headline_counts(self) -> None:
        s = self.summary
        self.assertEqual(s["statutory_ready_configs"], 75)
        self.assertEqual(s["ready_config_market_pairs"], 79)
        self.assertEqual(s["engine_accepted_pairs"], 75)
        self.assertEqual(s["engine_blocked_pairs"], 4)
        self.assertEqual(s["engine_accepted_configs"], 71)
        self.assertEqual(s["engine_accepted_public_only_configs"], 60)
        self.assertEqual(s["engine_accepted_mixed_provenance_configs"], 11)
        self.assertEqual(s["engine_blocked_configs"], 4)
        self.assertEqual(s["gap_to_100_engine_accepted"], 29)

    def test_blocked_pairs_are_de_hybrids_missing_ignition(self) -> None:
        blocked = [p for p in self.audit["pair_results"] if not p["engine_accepted"]]
        self.assertEqual(len(blocked), 4)
        for p in blocked:
            self.assertEqual(p["market"], "DE")
            self.assertEqual(p["engine_powertrain"], "hev")
            self.assertIn("ignition_type", p["blocking_error"])
            self.assertEqual(p["classification"], audit.ENGINE_BLOCKED)

    def test_accepted_pairs_have_finite_engine_totals(self) -> None:
        import math
        for p in self.audit["pair_results"]:
            if p["engine_accepted"]:
                self.assertIsNotNone(p["engine_result"])
                self.assertTrue(math.isfinite(p["engine_result"]["total_5y_eur"]))
                self.assertGreater(p["engine_result"]["total_5y_eur"], 0)
                self.assertIn(p["classification"],
                              (audit.ENGINE_ACCEPTED_PUBLIC_ONLY, audit.ENGINE_ACCEPTED_MIXED_PROVENANCE))

    def test_public_only_pairs_have_no_internal_consumed_fields(self) -> None:
        for p in self.audit["pair_results"]:
            if p["classification"] == audit.ENGINE_ACCEPTED_PUBLIC_ONLY:
                self.assertEqual(p["internal_consumed_fields"], [])
                self.assertTrue(p["offer_provenance"]["public"])
                self.assertTrue(all(c["public"] for c in p["consumed_provenance"]))

    def test_mixed_pairs_name_internal_fields(self) -> None:
        mixed = [p for p in self.audit["pair_results"]
                 if p["classification"] == audit.ENGINE_ACCEPTED_MIXED_PROVENANCE]
        self.assertEqual(len(mixed), 13)
        for p in mixed:
            self.assertTrue(p["internal_consumed_fields"])

    def test_pair_and_config_counts_reconcile(self) -> None:
        pc = self.summary["pairs_by_classification"]
        self.assertEqual(sum(pc.values()), 79)
        cc = self.summary["configs_by_classification"]
        self.assertEqual(sum(cc.values()), 75)
        self.assertEqual(len(self.audit["config_results"]), 75)
        self.assertEqual(len(self.audit["pair_results"]), 79)

    def test_deterministic(self) -> None:
        again = audit.run_audit()
        self.assertEqual(json.dumps(again, sort_keys=True), json.dumps(self.audit, sort_keys=True))

    def test_roadmap_zero_duplication_and_reaches_target(self) -> None:
        rm = self.audit["roadmap"]
        a = [t["config_id"] for t in rm["tier_a_engine_blocked_ready_configs"]]
        b = [t["config_id"] for t in rm["tier_b_one_field_away_new_configs"]]
        c = [t["config_id"] for t in rm["tier_c_two_field_away_fill_pool"]]
        accepted = {p["config_id"] for p in self.audit["pair_results"] if p["engine_accepted"]}
        all_targets = a + b + c
        self.assertEqual(len(all_targets), len(set(all_targets)), "roadmap must be zero-duplication")
        self.assertFalse(set(all_targets) & accepted, "roadmap must exclude already-accepted configs")
        self.assertEqual(len(a), 4)
        self.assertEqual(len(b), 24)
        proj = rm["projection"]
        self.assertEqual(proj["base_accepted"], 71)
        self.assertEqual(proj["after_tier_a"], 75)
        self.assertEqual(proj["after_tier_b"], 99)
        self.assertEqual(proj["tier_c_targets_needed_to_reach_100"], 1)
        self.assertTrue(proj["reaches_target_with_tier_c"])

    def test_written_artifacts_match_audit(self) -> None:
        on_disk = json.loads((ROOT / "data/inventory/roadworthy_100_audit.json").read_text(encoding="utf-8"))
        self.assertEqual(on_disk["summary"], self.summary)
        md = (ROOT / "data/inventory/roadworthy_100_audit.md").read_text(encoding="utf-8")
        self.assertIn("ROADWORTHY 100 Audit", md)
        self.assertIn("Research target roadmap to 100", md)


if __name__ == "__main__":
    unittest.main()
