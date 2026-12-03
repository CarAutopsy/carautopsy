"""Adversarial & contract tests for cross-source reconciliation (A23)."""
from __future__ import annotations

import itertools
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from cross_source_reconciliation import (  # noqa: E402
    ReconciliationError,
    adapter_report_to_records,
    guard_safe_path,
    main,
    reconcile_sources,
)

FIXTURE = ROOT / "tests" / "fixtures" / "cross_source_reconciliation" / "sample_sources.json"


class CrossSourceReconciliationTests(unittest.TestCase):
    def test_exact_tvv_joins_and_preserves_unverified_gate_and_at_guard(self) -> None:
        payload = json.loads(FIXTURE.read_text(encoding="utf-8"))
        report = reconcile_sources(payload["records"])
        self.assertEqual(report["network_calls"], 0)
        self.assertEqual(report["catalog_writes"], 0)
        self.assertFalse(report["verified_retrieval_available"])
        self.assertEqual(report["entity_count"], 1)
        entity = report["entities"][0]
        self.assertEqual(entity["match_method"], "EXACT_TVV_MATCH")
        self.assertEqual(entity["sources"], ["ADEME", "EEA", "RDW"])
        self.assertIsNone(entity["at_eigengewicht_kg"])
        self.assertEqual(entity["reconciled_metrics"]["continuous_power_30min_kw"]["status"], "AGREED_UNVERIFIED")
        self.assertFalse(entity["corroboration_gate"]["can_promote_to_verified"])

    def test_ambiguous_fallback_and_multi_tvv_collision_enter_review(self) -> None:
        records = [
            {
                "provenance": {"evidence_class": "SYNTHETIC_FIXTURE_UNVERIFIED"},
                "source_system": "RDW",
                "market": "NL",
                "tvv": {"type_approval_number": "e2*2018/858*00093*11", "variant_code": "RBE", "version_code": "A1CEAAG50400"},
                "identity": {"make": "Renault", "model": "5 E-Tech", "generation": "MY26", "variant_name": "52 kWh 150", "model_year_from": 2026, "powertrain": "bev"},
                "specifications": {"continuous_power_30min_kw": 78.0, "mass_in_running_order_kg": 1504.0},
            },
            {
                "provenance": {"evidence_class": "SYNTHETIC_FIXTURE_UNVERIFIED"},
                "source_system": "ASTRA",
                "market": "CH",
                "tvv": {"type_approval_number": "e2*2018/858*00093*11", "variant_code": "RBE", "version_code": "A3CEABC50400"},
                "identity": {"make": "Renault", "model": "5 E-Tech", "generation": "MY26", "variant_name": "52 kWh 150", "model_year_from": 2026, "powertrain": "bev"},
                "specifications": {"continuous_power_30min_kw": 78.0, "mass_in_running_order_kg": 1447.0},
            },
            {
                "provenance": {"evidence_class": "SYNTHETIC_FIXTURE_UNVERIFIED"},
                "source_system": "MOTOR_ATLAS",
                "market": "DE",
                "evidence_status": "accepted",
                "provenance_by_field": {"mass_in_running_order_kg": {"review_status": "owner_reviewed"}},
                "identity": {"make": "Renault", "model": "5 E-Tech", "generation": "MY26", "variant_name": "52 kWh 150", "model_year_from": 2026, "powertrain": "bev"},
                "specifications": {"mass_in_running_order_kg": 1447.0},
            },
            {
                "provenance": {"evidence_class": "SYNTHETIC_FIXTURE_UNVERIFIED"},
                "source_system": "VCA",
                "market": "GB",
                "identity": {"make": "Fiat", "model": "500e", "powertrain": "bev"},
                "specifications": {"wltp_electric_wh_km": 141.0},
            },
        ]
        report = reconcile_sources(records)
        self.assertEqual(report["ambiguous_review_count"], 2)
        reasons = {e["ambiguity_reason"] for e in report["entities"] if e["reconciliation_status"] == "AMBIGUOUS_REVIEW_REQUIRED"}
        self.assertIn("MULTIPLE_TVV_COLLISION", reasons)
        self.assertIn("INSUFFICIENT_OR_AMBIGUOUS_COMMERCIAL_IDENTITY", reasons)

    def test_preserves_conflicts_market_prices_and_flags_foreign_eigengewicht(self) -> None:
        records = [
            {
                "provenance": {"evidence_class": "SYNTHETIC_FIXTURE_UNVERIFIED"},
                "source_system": "EEA",
                "market": "AT",
                "measurement_cycle": "WLTP",
                "tvv": {"type_approval_number": "e1*2018/858*00302*09", "variant_code": "ACDXPAX0", "version_code": "FD7"},
                "identity": {"make": "VW", "model": "Tiguan", "generation": "III", "variant_name": "2.0 TDI", "model_year_from": 2026, "powertrain": "ice_diesel"},
                "specifications": {"co2_wltp_gpkm": 139.0, "own_weight_kg": 1691.0},
                "price": {"market": "AT", "currency": "EUR", "list_price_minor": 4359000, "price_as_of": "2026-12-01"},
            },
            {
                "provenance": {"evidence_class": "SYNTHETIC_FIXTURE_UNVERIFIED"},
                "source_system": "VCA",
                "market": "GB",
                "measurement_cycle": "WLTP",
                "tvv": {"type_approval_number": "e1*2018/858*00302*09", "variant_code": "ACDXPAX0", "version_code": "FD7"},
                "identity": {"make": "VW", "model": "Tiguan", "generation": "III", "variant_name": "2.0 TDI", "model_year_from": 2026, "powertrain": "ice_diesel"},
                "specifications": {"co2_wltp_gpkm": 152.0},
                "price": {"market": "GB", "currency": "GBP", "list_price_minor": 3890000, "price_as_of": "2026-12-01"},
            },
        ]
        report = reconcile_sources(records)
        entity = report["entities"][0]
        self.assertEqual(entity["reconciliation_status"], "CONFLICT_PRESERVED")
        self.assertIsNone(entity["at_eigengewicht_kg"])
        self.assertEqual(entity["statutory_guard_flags"], ["FOREIGN_MASS_CANNOT_SUBSTITUTE_AT_EIGENGEWICHT:EEA:AT"])
        self.assertIn("AT:EUR", entity["market_isolated_prices"])
        self.assertIn("GB:GBP", entity["market_isolated_prices"])
        self.assertEqual(entity["conflicts"][0]["field"], "co2_wltp_gpkm")

    def test_rejects_self_attested_provenance_and_protected_writes(self) -> None:
        payload = json.loads(FIXTURE.read_text(encoding="utf-8"))
        payload["records"][0]["provenance"] = {"evidence_class": "SYNTHETIC_FIXTURE_UNVERIFIED", "confidence": "official", "license_verified": True}
        with self.assertRaisesRegex(ReconciliationError, "VERIFIED_RETRIEVAL_AVAILABLE"):
            reconcile_sources(payload["records"])

        with self.assertRaisesRegex(ReconciliationError, "protected directory"):
            guard_safe_path(ROOT / "catalog" / "variants" / "x.json", is_output=True)

        with tempfile.TemporaryDirectory() as tmp:
            out_file = Path(tmp) / "rec.json"
            rc = main(["--input", str(FIXTURE), "--out", str(out_file)])
            self.assertEqual(rc, 0)
            with self.assertRaisesRegex(ReconciliationError, "overwrite"):
                main(["--input", str(FIXTURE), "--out", str(out_file)])


TVV_A = {"type_approval_number": "e6*2018/858*00331*01", "variant_code": "F5E22", "version_code": "E11AZ1"}


def _rec(source, market, *, tvv=None, pt="bev", variant="Air Long Range FWD", specs=None, price=None, record_id=None):
    rec = {
        "source_system": source,
        "market": market,
        "identity": {"make": "Kia", "model": "EV3", "generation": "MY27", "variant_name": variant,
                     "model_year_from": 2027, "powertrain": pt},
        "specifications": specs or {},
        "provenance": {"evidence_class": "SYNTHETIC_FIXTURE_UNVERIFIED"},
    }
    if tvv:
        rec["tvv"] = dict(tvv)
    if price:
        rec["price"] = price
    if record_id:
        rec["record_id"] = record_id
    return rec


class ReconciliationAuditRegressionTests(unittest.TestCase):
    """Regressions for the independent A23 audit findings on #244."""

    def test_same_tvv_contradictory_powertrains_enter_review(self) -> None:
        report = reconcile_sources([_rec("RDW", "NL", tvv=TVV_A, pt="bev"), _rec("EEA", "EU", tvv=TVV_A, pt="phev")])
        self.assertEqual(report["entity_count"], 1)
        entity = report["entities"][0]
        self.assertEqual(entity["reconciliation_status"], "AMBIGUOUS_REVIEW_REQUIRED")
        self.assertEqual(entity["ambiguity_reason"], "CONFLICTING_POWERTRAIN_ON_SAME_TVV")
        self.assertEqual(entity["powertrains_observed"], ["bev", "phev"])

    def test_duplicate_record_ids_and_identical_rows_rejected(self) -> None:
        with self.assertRaisesRegex(ReconciliationError, "duplicates record_id"):
            reconcile_sources([_rec("RDW", "NL", tvv=TVV_A, record_id="x"), _rec("EEA", "EU", tvv=TVV_A, record_id="x")])
        with self.assertRaisesRegex(ReconciliationError, "duplicates record_id"):
            reconcile_sources([_rec("RDW", "NL", tvv=TVV_A), _rec("RDW", "NL", tvv=TVV_A)])

    def test_output_identical_under_every_input_permutation(self) -> None:
        records = [
            _rec("RDW", "NL", tvv=TVV_A, specs={"peak_power_kw": 150.0}),
            _rec("EEA", "EU", tvv=TVV_A, specs={"peak_power_kw": 151.0}),
            _rec("ADEME", "FR", specs={"peak_power_kw": 149.0}),
        ]
        outputs = {
            json.dumps(reconcile_sources(list(perm)), sort_keys=True)
            for perm in itertools.permutations(records)
        }
        self.assertEqual(len(outputs), 1)

    def test_market_and_currency_isolation_fails_closed(self) -> None:
        cases = [
            ({"list_price_minor": 4274000, "currency": "EUR", "market": "AT"}, "NL", "differs from record market"),
            ({"list_price_minor": 4274000}, "NL", "missing currency"),
            ({"list_price_minor": 4274000, "currency": "GBP"}, "AT", "not valid for market"),
            ({"list_price_minor": 4274000.9, "currency": "EUR"}, "NL", "non-negative integer"),
            ({"list_price_minor": "abc", "currency": "EUR"}, "NL", "non-negative integer"),
        ]
        for price, market, message in cases:
            with self.subTest(price=price):
                with self.assertRaisesRegex(ReconciliationError, message):
                    reconcile_sources([_rec("RDW", market, tvv=TVV_A, price=price)])
        with self.assertRaisesRegex(ReconciliationError, "market 'ZZ'"):
            reconcile_sources([_rec("RDW", "ZZ", tvv=TVV_A)])

    def test_probable_commercial_duplicates_enter_review(self) -> None:
        report = reconcile_sources([_rec("EEA", "EU", variant="Long Range"), _rec("ADEME", "FR", variant="LR")])
        self.assertEqual(report["entity_count"], 2)
        for entity in report["entities"]:
            self.assertEqual(entity["reconciliation_status"], "AMBIGUOUS_REVIEW_REQUIRED")
            self.assertEqual(entity["ambiguity_reason"], "PROBABLE_DUPLICATE_COMMERCIAL_IDENTITY")
            self.assertEqual(len(entity["probable_duplicate_of"]), 1)

    def test_motor_atlas_requires_a11_and_never_corroborates(self) -> None:
        raw_atlas = _rec("MOTOR_ATLAS", "DE", tvv=TVV_A, specs={"peak_power_kw": 150.0})
        with self.assertRaisesRegex(ReconciliationError, "A11"):
            reconcile_sources([raw_atlas, _rec("RDW", "NL", tvv=TVV_A, specs={"peak_power_kw": 150.0})])
        accepted = dict(raw_atlas, evidence_status="accepted",
                        provenance_by_field={"peak_power_kw": {"review_status": "owner_reviewed"}})
        report = reconcile_sources([accepted, _rec("RDW", "NL", tvv=TVV_A, specs={"peak_power_kw": 150.0})])
        metric = report["entities"][0]["reconciled_metrics"]["peak_power_kw"]
        self.assertEqual(metric["independent_sources"], ["RDW"])
        self.assertEqual(metric["status"], "SINGLE_SOURCE_UNVERIFIED")

    def test_any_verified_evidence_class_is_rejected(self) -> None:
        for prov in ({"evidence_class": "VERIFIED_PRIMARY"}, {"confidence": "high"}):
            with self.subTest(prov=prov):
                with self.assertRaisesRegex(ReconciliationError, "VERIFIED_RETRIEVAL_AVAILABLE"):
                    reconcile_sources([dict(_rec("RDW", "NL", tvv=TVV_A), provenance=prov)])
        report = reconcile_sources([dict(_rec("RDW", "NL", tvv=TVV_A),
                                         provenance={"evidence_class": "SYNTHETIC_FIXTURE_UNVERIFIED"})])
        self.assertEqual(report["entity_count"], 1)

    def test_adapter_reports_reconcile_without_inventing_fields(self) -> None:
        rdw_report = {
            "adapter": "rdw-offline-adapter",
            "records": [{
                "provenance": {"evidence_class": "SYNTHETIC_FIXTURE_UNVERIFIED"},
                "source_system": "RDW", "market": "NL",
                "tvv": dict(TVV_A, type_code="CV", eu_vehicle_category="M1"),
                "identity": {"make": "Kia", "model": "EV3", "powertrain": "bev"},
                "powertrain_specs": {"continuous_power_30min_kw": 50.0, "peak_power_kw": 150.0},
                "dimensions": {"mass_in_running_order_kg": 1885.0, "own_weight_kg": None,
                               "max_permissible_mass_kg": None},
                "wltp": {"electric_consumption_wh_km": 149.0, "co2_wltp_gpkm": 0.0},
                "intra_tvv_conflicts": ["co2_wltp_gpkm"],
                "provenance": {"evidence_class": "SYNTHETIC_FIXTURE_UNVERIFIED", "confidence": "low",
                               "license_verified": False},
            }],
        }
        ademe_report = {
            "adapter": "ademe-offline-adapter",
            "records": [{
                "provenance": {"evidence_class": "SYNTHETIC_FIXTURE_UNVERIFIED"},
                "source_system": "ADEME", "market": "FR", "source_row_id": "row-1",
                "identity": {"make": "Kia", "model": "EV3", "commercial_description": "Air Long Range FWD",
                             "model_year": 2027, "powertrain": "bev", "tvv": dict(TVV_A)},
                "engine_specifications": {"continuous_power_30min_kw": 50.0, "peak_power_kw": 150.0},
                "mass_definitions": {"mass_in_running_order_kg_min": 1885.0,
                                     "mass_in_running_order_kg_max": 2005.0, "own_weight_kg": None},
                "wltp_ranges": {"electric_consumption_wh_km": {"min": 149.0, "max": 149.0}},
                "emissions": {"co2_wltp_gpkm": {"min": None, "max": None}},
                "provenance": {"evidence_class": "SYNTHETIC_FIXTURE_UNVERIFIED", "confidence": "low",
                               "license_verified": False},
            }],
        }
        rdw_records = adapter_report_to_records(rdw_report)
        ademe_records = adapter_report_to_records(ademe_report)
        # The conflicted RDW CO2 value and the unresolved ADEME mass range are omitted, not chosen.
        self.assertNotIn("co2_wltp_gpkm", rdw_records[0]["specifications"])
        self.assertNotIn("mass_in_running_order_kg", ademe_records[0]["specifications"])
        self.assertNotIn("own_weight_kg", rdw_records[0]["specifications"])
        report = reconcile_sources(rdw_records + ademe_records)
        self.assertEqual(report["entity_count"], 1)
        entity = report["entities"][0]
        self.assertEqual(entity["match_method"], "EXACT_TVV_MATCH")
        self.assertEqual(entity["sources"], ["ADEME", "RDW"])
        self.assertEqual(entity["reconciled_metrics"]["continuous_power_30min_kw"]["status"], "AGREED_UNVERIFIED")
        self.assertEqual(entity["reconciled_metrics"]["wltp_electric_wh_km"]["candidate_value"], 149.0)
        self.assertIsNone(entity["at_eigengewicht_kg"])
        with self.assertRaisesRegex(ReconciliationError, "Unsupported adapter"):
            adapter_report_to_records({"adapter": "unknown", "records": []})


class ReconciliationTrustBoundaryTests(unittest.TestCase):
    """GPT conditional-pass boundaries on #244: no trust from caller JSON, no statutory means."""

    def test_missing_provenance_rejected(self) -> None:
        rec = _rec("RDW", "NL", tvv=TVV_A)
        del rec["provenance"]
        with self.assertRaisesRegex(ReconciliationError, "missing provenance.evidence_class"):
            reconcile_sources([rec])
        rec["provenance"] = {"confidence": "low"}
        with self.assertRaisesRegex(ReconciliationError, "missing provenance.evidence_class"):
            reconcile_sources([rec])

    def test_caller_supplied_a11_acceptance_is_never_authenticated(self) -> None:
        atlas = dict(_rec("MOTOR_ATLAS", "DE", tvv=TVV_A, specs={"peak_power_kw": 150.0}),
                     evidence_status="accepted",
                     provenance_by_field={"peak_power_kw": {"review_status": "owner_reviewed"}})
        report = reconcile_sources([atlas])
        entity = report["entities"][0]
        self.assertFalse(entity["a11_acceptance_authenticated"])
        self.assertEqual(len(entity["unauthenticated_research_record_ids"]), 1)
        metric = entity["reconciled_metrics"]["peak_power_kw"]
        self.assertEqual(metric["status"], "RESEARCH_ONLY_UNAUTHENTICATED")
        self.assertIsNone(metric["candidate_value"])
        obs = entity["preserved_observations"]["peak_power_kw"][0]
        self.assertEqual(obs["trust"], "UNAUTHENTICATED_A11_CLAIM")
        self.assertFalse(entity["corroboration_gate"]["can_promote_to_verified"])

    def test_averaged_values_are_analytical_candidates_only(self) -> None:
        report = reconcile_sources([
            _rec("RDW", "NL", tvv=TVV_A, specs={"peak_power_kw": 150.0}),
            _rec("EEA", "EU", tvv=TVV_A, specs={"peak_power_kw": 151.0}),
        ])
        metric = report["entities"][0]["reconciled_metrics"]["peak_power_kw"]
        self.assertNotIn("value", metric)
        self.assertEqual(metric["candidate_value"], 150.5)
        self.assertEqual(metric["candidate_method"], "MEAN_WITHIN_TOLERANCE")
        self.assertEqual(metric["value_kind"], "ANALYTICAL_CANDIDATE_UNVERIFIED")
        self.assertFalse(metric["statutory_use_permitted"])
        self.assertFalse(metric["selected_by_source_authority"])
        self.assertIsNone(report["entities"][0]["at_eigengewicht_kg"])

    def test_original_observations_and_provenance_preserved(self) -> None:
        prov = {"evidence_class": "SYNTHETIC_FIXTURE_UNVERIFIED", "confidence": "low",
                "payload_sha256": {"core": "a" * 64}, "license": "CC0 Public Domain"}
        rec = dict(_rec("RDW", "NL", tvv=TVV_A, specs={"peak_power_kw": "150.00"}), provenance=prov,
                   source_field_paths={"peak_power_kw": "powertrain_specs.peak_power_kw"})
        obs = reconcile_sources([rec])["entities"][0]["preserved_observations"]["peak_power_kw"][0]
        self.assertEqual(obs["provenance"], prov)
        self.assertEqual(obs["original_value"], "150.00")
        self.assertEqual(obs["value"], 150.0)
        self.assertEqual(obs["source_field_path"], "powertrain_specs.peak_power_kw")

    def test_incompatible_mass_definitions_never_averaged(self) -> None:
        rdw = dict(_rec("RDW", "NL", tvv=TVV_A, specs={"mass_in_running_order_kg": 1885.0}),
                   mass_definitions={"mass_in_running_order_kg": "NL_RDW_MASSA_RIJKLAAR"})
        ademe = dict(_rec("ADEME", "FR", tvv=TVV_A, specs={"mass_in_running_order_kg": 1885.0}),
                     mass_definitions={"mass_in_running_order_kg": "EU_MRO_MASSE_OM_INCL_75KG_DRIVER"})
        entity = reconcile_sources([rdw, ademe])["entities"][0]
        self.assertIsNone(entity["reconciled_metrics"]["mass_in_running_order_kg"])
        conflict = next(c for c in entity["conflicts"] if c["field"] == "mass_in_running_order_kg")
        self.assertTrue(conflict["definition_conflict"])
        self.assertEqual(entity["reconciliation_status"], "CONFLICT_PRESERVED")
        undeclared = _rec("EEA", "EU", tvv=TVV_A, specs={"mass_in_running_order_kg": 1885.0})
        entity = reconcile_sources([rdw, undeclared])["entities"][0]
        self.assertIsNone(entity["reconciled_metrics"]["mass_in_running_order_kg"])


if __name__ == "__main__":
    unittest.main()
