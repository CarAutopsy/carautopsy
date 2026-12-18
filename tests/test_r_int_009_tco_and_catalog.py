"""Regression tests for OPERATION ROSETTA R-INT-009 deliverables."""
from __future__ import annotations

import json
import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
for p in (str(ROOT), str(SCRIPTS)):
    if p not in sys.path:
        sys.path.insert(0, p)

import tco_engine  # noqa: E402


class RosettaRInt009Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.inv = json.loads((ROOT / "data/inventory/consolidated_vehicle_inventory.json").read_text(encoding="utf-8"))
        cls.a41 = json.loads((ROOT / "data/inventory/first100_missing_41_assignments.json").read_text(encoding="utf-8"))
        cls.mat = json.loads((ROOT / "data/inventory/tco_readiness_matrix.json").read_text(encoding="utf-8"))
        cls.sc10 = json.loads((ROOT / "data/inventory/ev_tco_scenarios_10.json").read_text(encoding="utf-8"))

    def test_41_missing_first100_families_disjoint_assignments(self) -> None:
        self.assertIn(self.a41["total_missing_families"], (40, 41, 43))
        self.assertTrue(self.a41["non_overlapping_verified"])
        assigned_fams = [r["canonical_family"] for r in self.a41["assignments"]]
        self.assertEqual(len(assigned_fams), len(set(assigned_fams)))
        gap_fams = {g["canonical_family"] for g in self.inv["family_gaps"]}
        self.assertTrue(gap_fams.issubset(set(assigned_fams)))

    def test_segment_separation_and_tco_readiness_matrix(self) -> None:
        self.assertEqual(self.mat["total_configurations"], len(self.inv["configurations"]))
        self.assertEqual(sum(self.mat["counts_by_segment"].values()), len(self.inv["configurations"]))
        by_id = {e["config_id"]: e for e in self.mat["entries"]}

        # Non-European research isolation (EXEED CN)
        for cid, ent in by_id.items():
            if cid.startswith("exeed."):
                self.assertEqual(ent["segment"], "Non-European research")
                self.assertEqual(ent["tier"], "NON_EU_OR_HISTORICAL_RESEARCH")
                self.assertFalse(ent["at_ready"])
                self.assertFalse(ent["de_ready"])

        # Historical research isolation (Tesla Pre-Highland, XPeng Original P7, XPeng G9 Oct 2025 Historical)
        self.assertEqual(by_id["tesla.model-3.pre-highland.standard-range-plus.rwd.my2021.bev"]["segment"], "Historical research")
        self.assertEqual(by_id["xpeng.p7.original-2023-2024.rwd-long-range.bev"]["segment"], "Historical research")
        self.assertEqual(by_id["xpeng.g9.oct-2025-historical.rwd-long-range.my2025.bev"]["segment"], "Historical research")

        # Active European commercial models
        self.assertEqual(by_id["tesla.model-y.juniper.long-range-awd.my2025.bev"]["segment"], "European commercial")
        self.assertEqual(by_id["xpeng.g6.oct-2026-facelift.rwd-long-range.my2026.bev"]["segment"], "European commercial")
        self.assertEqual(by_id["renault.r5.i.techno-150-comfort-range.hatchback.my2026.bev"]["segment"], "European commercial")

        # Ready checks never pass with missing statutory inputs
        for ent in self.mat["entries"]:
            if ent["at_ready"]:
                self.assertEqual(ent["missing_at_fields"], [])
                self.assertEqual(ent["segment"], "European commercial")
            if ent["de_ready"]:
                self.assertEqual(ent["missing_de_fields"], [])
                self.assertEqual(ent["segment"], "European commercial")

    def test_10_european_ev_tco_scenarios_match_engine(self) -> None:
        # Policy-based membership (owner directive point 5): the suite must
        # contain exactly the EV_TCO_SCENARIO_TARGETS pairs that are ready in
        # the matrix. A fixed count of 10 is obsolete once a target is
        # quarantined (e.g. Tesla Model 3 Highland DE, withheld in B009);
        # withheld targets must be non-ready, never silently included.
        import build_r_int_009_artifacts as baseline

        by_id_mat = {e["config_id"]: e for e in self.mat["entries"]}
        expected = {
            (cid, market)
            for cid, market, _label in baseline.EV_TCO_SCENARIO_TARGETS
            if cid in by_id_mat and by_id_mat[cid][market.lower() + "_ready"]
        }
        actual = {(s["config_id"], s["market"]) for s in self.sc10["scenarios"]}
        self.assertEqual(actual, expected)
        self.assertEqual(self.sc10["scenarios_count"], len(expected))
        self.assertEqual(sum(self.sc10["markets"].values()), len(expected))
        for cid, market, _label in baseline.EV_TCO_SCENARIO_TARGETS:
            if (cid, market) not in expected:
                self.assertFalse(by_id_mat[cid][market.lower() + "_ready"], cid)
        cids = [s["config_id"] for s in self.sc10["scenarios"]]
        self.assertEqual(len(cids), len(set(cids)))

        by_cfg = {c["config_id"]: c for c in self.inv["configurations"]}
        packs = {c: tco_engine.load_country_config(ROOT, c) for c in ("AT", "DE")}

        for sc in self.sc10["scenarios"]:
            self.assertEqual(sc["country_pack_status"], "draft")
            self.assertIn(sc["consumption_basis"], ("real_world", "wltp_combined"))
            self.assertTrue(math.isfinite(sc["total_5y_eur"]) and sc["total_5y_eur"] > 0)
            self.assertTrue(math.isfinite(sc["monthly_eur"]) and sc["monthly_eur"] > 0)
            cfg = by_cfg[sc["config_id"]]
            self.assertEqual(sc["nova_eur"], 0.0)
            if sc["market"] == "DE":
                self.assertEqual(sc["motor_tax_horizon_eur"], 0.0)
            else:
                self.assertGreater(sc["motor_tax_horizon_eur"], 0.0)
            t, d, i = packs[sc["market"]]
            vat_div = 1.20 if sc["market"] == "AT" else 1.19
            payload = {
                "variant_id": sc["config_id"],
                "identity": {"make": cfg["make"], "model": cfg["model"], "variant_name": cfg["variant"], "powertrain": "bev", "vehicle_class": "M1"},
                "dimensions": {
                    **({"own_weight_kg": cfg["specs"]["at_own_weight_kg"]} if cfg["specs"].get("at_own_weight_kg") else {}),
                    "max_permissible_mass_kg": cfg["specs"]["gross_vehicle_weight_kg"],
                },
                "performance": (
                    {"electric_motor_continuous_power_w": cfg["specs"]["electric_continuous_power_kw"] * 1000.0}
                    if cfg["specs"].get("electric_continuous_power_kw")
                    else {"power_w": cfg["specs"]["electric_peak_power_kw"] * 1000.0}
                ),
                "emissions": {"co2_wltp_gpkm": 0},
                "energy": {"consumption_wh_km": {sc["consumption_basis"]: round(sc["consumption_kwh_100km"] * 10.0, 2)}},
                "offers": [{"country": sc["market"], "currency": "EUR", "list_price_minor": int(round(sc["list_price_eur"] * 100)), "purchase_price_excl_vat_eur": round(sc["list_price_eur"] / vat_div, 2)}],
                "provenance": {"confidence": cfg.get("confidence", "research")},
            }
            live = tco_engine.calculate_tco(payload, t, d, i, allow_draft=True, country=sc["market"], scenario_registration_date="2026-01-15")
            self.assertEqual(sc["total_5y_eur"], live["total_5y_eur"])
            self.assertEqual(sc["monthly_eur"], live["monthly_eur"])


if __name__ == "__main__":
    unittest.main()
