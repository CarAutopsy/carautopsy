"""Regression tests for OPERATION ROSETTA R-INT-010 Wave 2 deliverables."""
from __future__ import annotations

import json
import math
import sys
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
for p in (str(ROOT), str(SCRIPTS)):
    if p not in sys.path:
        sys.path.insert(0, p)

import tco_engine  # noqa: E402
import build_r_int_010_tco_suite as builder  # noqa: E402


class RosettaRInt010TcoSuiteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.inv = json.loads((ROOT / "data/inventory/consolidated_vehicle_inventory.json").read_text(encoding="utf-8"))
        cls.mat = json.loads((ROOT / "data/inventory/tco_readiness_matrix.json").read_text(encoding="utf-8"))
        cls.scen = json.loads((ROOT / "data/inventory/ev_tco_scenarios_expanded.json").read_text(encoding="utf-8"))
        cls.queue = json.loads((ROOT / "data/inventory/tco_near_ready_queue.json").read_text(encoding="utf-8"))
        cls.mat_by_id = {e["config_id"]: e for e in cls.mat["entries"]}
        cls.cfg_by_id = {c["config_id"]: c for c in cls.inv["configurations"]}

    def test_expanded_scenarios_count_uniqueness_and_visibility(self) -> None:
        scenarios = self.scen["scenarios"]
        self.assertGreaterEqual(len(scenarios), 18)
        self.assertLessEqual(len(scenarios), builder.MAX_SCENARIOS)
        self.assertEqual(self.scen["scenarios_count"], len(scenarios))

        pairs = [(s["config_id"], s["market"]) for s in scenarios]
        self.assertEqual(len(pairs), len(set(pairs)))

        is_public = self.inv.get("nexus_scope") == "PUBLIC_ONLY"
        visibility = [s["visibility"] for s in scenarios]
        self.assertTrue(set(visibility) <= set(builder.VISIBILITY_DEFINITION))
        self.assertIn("PUBLIC_ONLY", visibility)
        if is_public:
            self.assertEqual(set(visibility), {"PUBLIC_ONLY"})
        else:
            self.assertIn("INTERNAL", visibility)
        self.assertEqual(self.scen["visibility_counts"], dict(sorted(Counter(visibility).items())))
        self.assertEqual(self.scen["markets"], dict(sorted(Counter(s["market"] for s in scenarios).items())))

        for s in scenarios:
            entry = self.mat_by_id[s["config_id"]]
            self.assertEqual(entry["segment"], "European commercial")
            self.assertEqual(entry["powertrain"], "BEV")
            self.assertIn(entry["tier"], builder.READY_TIERS)
            self.assertEqual(entry["tier"], s["readiness_tier"])
            if s["market"] == "AT":
                self.assertTrue(entry["at_ready"])
            else:
                self.assertTrue(entry["de_ready"])
            self.assertEqual(s["country_pack_status"], "draft")
            self.assertEqual(s["total_5y_eur_label"], builder.TOTAL_5Y_LABEL)
            self.assertIn("5y Operating + Tax", builder.TOTAL_5Y_LABEL)
            self.assertIn(s["consumption_basis"], ("real_world", "wltp_combined"))
            self.assertGreater(s["consumption_kwh_100km"], 0)
            self.assertGreater(s["list_price_eur"], 0)
            self.assertGreater(s["total_5y_eur"], 0)
            self.assertGreater(s["monthly_eur"], 0)
            for key in ("total_5y_eur", "monthly_eur", "energy_5y_eur", "motor_tax_horizon_eur",
                        "maintenance_5y_eur", "insurance_5y_eur", "tyres_5y_eur", "inspection_5y_eur"):
                self.assertTrue(math.isfinite(s[key]), f"{key} is not finite for {s['config_id']}")
            cfg = self.cfg_by_id[s["config_id"]]
            self.assertEqual(s["make"], cfg["make"])
            self.assertEqual(s["model"], cfg["model"])
            self.assertEqual(s["variant"], cfg["variant"])

        # Maximum BEV family coverage: every field-authorized BEV make+model family among the
        # TCO-ready matrix entries is represented in the expanded EV suite.
        ready_families = {
            (e["make"], e["model"])
            for e in self.mat["entries"]
            for mkt_flag, mkt in (("at_ready", "AT"), ("de_ready", "DE"))
            if e.get(mkt_flag)
            and e["tier"] in builder.READY_TIERS
            and str(e.get("powertrain") or "").upper() == "BEV"
            and (not is_public or builder.scenario_visibility(self.cfg_by_id[e["config_id"]], mkt) == "PUBLIC_ONLY")
        }
        self.assertEqual(self.scen["distinct_make_model_families"], min(builder.MAX_SCENARIOS, len(ready_families)))
        self.assertGreaterEqual(self.scen["distinct_make_model_families"], 13 if is_public else 15)
        if is_public:
            for s in scenarios:
                self.assertTrue(s.get("source_ids"), f"Missing public source_ids on {s['config_id']}")
                self.assertTrue(all(builder.scenario_visibility(self.cfg_by_id[s["config_id"]], s["market"]) == "PUBLIC_ONLY" for _ in [0]))

    def test_expanded_scenarios_recompute_live_match_engine(self) -> None:
        packs = {c: tco_engine.load_country_config(ROOT, c) for c in ("AT", "DE")}
        for s in self.scen["scenarios"]:
            cfg = self.cfg_by_id[s["config_id"]]
            payload = builder.build_engine_payload(
                cfg, s["market"], s["list_price_eur"], s["consumption_basis"], s["consumption_kwh_100km"],
            )
            t, d, i = packs[s["market"]]
            live = tco_engine.calculate_tco(
                payload, t, d, i,
                allow_draft=True,
                country=s["market"],
                scenario_registration_date=builder.SCENARIO_REGISTRATION_DATE,
            )
            for key in ("total_5y_eur", "monthly_eur", "energy_5y_eur", "motor_tax_horizon_eur",
                        "list_price_eur", "nova_eur", "motor_tax_monthly_eur",
                        "maintenance_5y_eur", "insurance_5y_eur", "tyres_5y_eur", "inspection_5y_eur"):
                self.assertEqual(s[key], live[key], f"{key} mismatch for {s['config_id']} ({s['market']})")
            self.assertEqual(s["nova_eur"], 0.0)
            if s["market"] == "DE":
                self.assertEqual(s["motor_tax_horizon_eur"], 0.0)
            else:
                self.assertGreater(s["motor_tax_horizon_eur"], 0.0)
            self.assertEqual(s["country_pack"], live["country_pack"])
            self.assertEqual(s["operating_5y_excl_list_eur"], round(
                s["nova_eur"] + s["motor_tax_horizon_eur"] + s["energy_5y_eur"]
                + s["maintenance_5y_eur"] + s["insurance_5y_eur"] + s["tyres_5y_eur"] + s["inspection_5y_eur"], 2))

    def test_near_ready_queue_one_field_away_integrity(self) -> None:
        rows = self.queue["entries"]
        self.assertGreater(len(rows), 0)
        catalog_fields = {f["field"] for f in builder.MISSING_FIELD_CATALOG}
        for row in rows:
            self.assertEqual(row["powertrain"], "BEV")
            entry = self.mat_by_id[row["config_id"]]
            self.assertEqual(entry["segment"], "European commercial")
            self.assertEqual(row["tier"], entry["tier"])
            self.assertIn(row["missing_count"], (1, 2))
            self.assertEqual(row["missing_count"], len(row["missing_fields"]))
            source = entry["missing_at_fields"] if row["market"] == "AT" else entry["missing_de_fields"]
            self.assertEqual(row["missing_fields"], source)
            # Strictly from non-ready market flags: the row's market must not be ready
            if row["market"] == "AT":
                self.assertFalse(entry["at_ready"])
                self.assertEqual(row["non_ready_market_flag"], "at_ready")
            else:
                self.assertFalse(entry["de_ready"])
                self.assertEqual(row["non_ready_market_flag"], "de_ready")
            # Blocking fields come from the fixed statutory field catalog
            self.assertTrue(set(row["missing_fields"]) <= catalog_fields)
            self.assertEqual(len(row["blocking_field_details"]), row["missing_count"])
            self.assertEqual([d["field"] for d in row["blocking_field_details"]], row["missing_fields"])
            # The tier is the partial-missing tier or a ready tier for the OTHER market
            if row["tier"] != "PARTIAL_MISSING_STATUTORY_FIELDS":
                self.assertIn(row["tier"], builder.READY_TIERS)
                self.assertTrue(entry["de_ready"] if row["market"] == "AT" else entry["at_ready"])
            self.assertEqual(row["research_priority"], "P1" if row["missing_count"] == 1 else "P2")

        one_field_rows = [r for r in rows if r["missing_count"] == 1]
        self.assertGreater(len(one_field_rows), 0)
        for row in one_field_rows:
            self.assertEqual(len(row["missing_fields"]), 1)

        # Clean ordering: 1-field rows first, then 2-field; AT before DE within a count
        order_keys = [(r["missing_count"], 0 if r["market"] == "AT" else 1) for r in rows]
        self.assertEqual(order_keys, sorted(order_keys))

        # Separate AT / DE summaries mirror the combined queue
        self.assertEqual([r["config_id"] for r in self.queue["at_near_ready"]],
                         [r["config_id"] for r in rows if r["market"] == "AT"])
        self.assertEqual([r["config_id"] for r in self.queue["de_near_ready"]],
                         [r["config_id"] for r in rows if r["market"] == "DE"])

        counts = self.queue["counts"]
        self.assertEqual(counts["total_entries"], len(rows))
        self.assertEqual(counts["by_missing_count"]["1"], len(one_field_rows))
        self.assertEqual(counts["by_missing_count"]["2"], len(rows) - len(one_field_rows))
        self.assertEqual(counts["one_field_away"], len(one_field_rows))
        self.assertEqual(counts["two_fields_away"], len(rows) - len(one_field_rows))
        self.assertEqual(counts["by_market"]["AT"], len(self.queue["at_near_ready"]))
        self.assertEqual(counts["by_market"]["DE"], len(self.queue["de_near_ready"]))

    def test_markdown_artifacts_exist_and_match_counts(self) -> None:
        scen_md = (ROOT / "data/inventory/ev_tco_scenarios_expanded.md").read_text(encoding="utf-8")
        queue_md = (ROOT / "data/inventory/tco_near_ready_queue.md").read_text(encoding="utf-8")
        self.assertIn("Expanded European EV TCO Scenarios", scen_md)
        self.assertIn("5y Operating + Tax", scen_md)
        scenario_rows = [ln for ln in scen_md.splitlines() if ln.startswith("| ") and "€" in ln]
        self.assertEqual(len(scenario_rows), self.scen["scenarios_count"])
        self.assertIn("TCO Near-Ready Research Queue", queue_md)
        self.assertIn("AT near-ready", queue_md)
        self.assertIn("DE near-ready", queue_md)
        self.assertIn(f"**{self.queue['counts']['total_entries']}**", queue_md)

    def test_field_level_provenance_denies_mixed_source_and_allows_fully_public(self) -> None:
        mixed_offer_cfg = {
            "config_id": "test.mixed.offer.bev",
            "make": "Test",
            "model": "Mixed",
            "variant": "Offer",
            "source_kinds": ["NEXUS PUBLIC_ONLY", "Canonical catalogue"],
            "provenance": ["NEXUS #301", "catalog:test.json"],
            "specs": {
                "wltp_consumption_kwh_100km": 16.0,
                "gross_vehicle_weight_kg": 2200.0,
                "at_own_weight_kg": 1700.0,
                "electric_continuous_power_kw": 70.0,
            },
            "spec_provenance": {
                "wltp_consumption_kwh_100km": "NEXUS-301:test",
                "gross_vehicle_weight_kg": "NEXUS-301:test",
                "at_own_weight_kg": "NEXUS-301:test",
                "electric_continuous_power_kw": "NEXUS-301:test",
            },
            "market_observations": [
                {"market": "AT", "currency": "EUR", "price_value": 40000.0, "price_basis": "oem_list_price_brutto_eur", "source_id": "catalog:test.json"},
                {"market": "DE", "currency": "EUR", "price_value": 39000.0, "price_basis": "oem_list_price_brutto_eur", "source_id": "NEXUS-301:test"},
            ],
        }
        mixed_spec_cfg = {
            **mixed_offer_cfg,
            "config_id": "test.mixed.spec.bev",
            "spec_provenance": {**mixed_offer_cfg["spec_provenance"], "wltp_consumption_kwh_100km": "curated:136:mixed"},
        }
        fully_public_cfg = {
            **mixed_offer_cfg,
            "config_id": "test.full.pub.bev",
            "market_observations": [
                {"market": "AT", "currency": "EUR", "price_value": 40000.0, "price_basis": "oem_list_price_brutto_eur", "source_id": "NEXUS-301:test"},
                {"market": "DE", "currency": "EUR", "price_value": 39000.0, "price_basis": "oem_list_price_brutto_eur", "source_id": "NEXUS-301:test"},
            ],
        }
        syn_matrix = {
            "entries": [
                {"config_id": "test.mixed.offer.bev", "make": "Test", "model": "Mixed", "variant": "Offer", "segment": "European commercial", "powertrain": "BEV", "tier": "TCO_READY_AT_AND_DE", "at_ready": True, "de_ready": True},
                {"config_id": "test.mixed.spec.bev", "make": "Test", "model": "Mixed", "variant": "Spec", "segment": "European commercial", "powertrain": "BEV", "tier": "TCO_READY_DE", "at_ready": False, "de_ready": True},
                {"config_id": "test.full.pub.bev", "make": "Test", "model": "Pure", "variant": "Pub", "segment": "European commercial", "powertrain": "BEV", "tier": "TCO_READY_AT_AND_DE", "at_ready": True, "de_ready": True},
            ]
        }
        by_id = {c["config_id"]: c for c in (mixed_offer_cfg, mixed_spec_cfg, fully_public_cfg)}
        selected = builder.candidate_pairs(syn_matrix, by_id=by_id, public_only=True)
        self.assertEqual([(e["config_id"], m) for e, m in selected], [("test.mixed.offer.bev", "DE"), ("test.full.pub.bev", "AT"), ("test.full.pub.bev", "DE")])
        self.assertEqual(builder.scenario_visibility(mixed_offer_cfg, "AT"), "INTERNAL")
        self.assertEqual(builder.scenario_visibility(mixed_spec_cfg, "DE"), "INTERNAL")
        self.assertEqual(builder.scenario_visibility(fully_public_cfg, "AT"), "PUBLIC_ONLY")


if __name__ == "__main__":
    unittest.main()