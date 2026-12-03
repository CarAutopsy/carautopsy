"""Adversarial & contract tests for cross-source reconciliation (A23)."""
from __future__ import annotations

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
                "source_system": "RDW",
                "market": "NL",
                "tvv": {"type_approval_number": "e2*2018/858*00093*11", "variant_code": "RBE", "version_code": "A1CEAAG50400"},
                "identity": {"make": "Renault", "model": "5 E-Tech", "generation": "MY26", "variant_name": "52 kWh 150", "model_year_from": 2026, "powertrain": "bev"},
                "specifications": {"continuous_power_30min_kw": 78.0, "mass_in_running_order_kg": 1504.0},
            },
            {
                "source_system": "ASTRA",
                "market": "CH",
                "tvv": {"type_approval_number": "e2*2018/858*00093*11", "variant_code": "RBE", "version_code": "A3CEABC50400"},
                "identity": {"make": "Renault", "model": "5 E-Tech", "generation": "MY26", "variant_name": "52 kWh 150", "model_year_from": 2026, "powertrain": "bev"},
                "specifications": {"continuous_power_30min_kw": 78.0, "mass_in_running_order_kg": 1447.0},
            },
            {
                "source_system": "MOTOR_ATLAS",
                "market": "DE",
                "identity": {"make": "Renault", "model": "5 E-Tech", "generation": "MY26", "variant_name": "52 kWh 150", "model_year_from": 2026, "powertrain": "bev"},
                "specifications": {"mass_in_running_order_kg": 1447.0},
            },
            {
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
                "source_system": "EEA",
                "market": "EU",
                "measurement_cycle": "WLTP",
                "tvv": {"type_approval_number": "e1*2018/858*00302*09", "variant_code": "ACDXPAX0", "version_code": "FD7"},
                "identity": {"make": "VW", "model": "Tiguan", "generation": "III", "variant_name": "2.0 TDI", "model_year_from": 2026, "powertrain": "ice_diesel"},
                "specifications": {"co2_wltp_gpkm": 139.0, "own_weight_kg": 1691.0},
                "price": {"market": "AT", "currency": "EUR", "list_price_minor": 4359000, "price_as_of": "2026-12-01"},
            },
            {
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
        self.assertEqual(entity["statutory_guard_flags"], ["FOREIGN_MASS_CANNOT_SUBSTITUTE_AT_EIGENGEWICHT:EEA:EU"])
        self.assertIn("AT:EUR", entity["market_isolated_prices"])
        self.assertIn("GB:GBP", entity["market_isolated_prices"])
        self.assertEqual(entity["conflicts"][0]["field"], "co2_wltp_gpkm")

    def test_rejects_self_attested_provenance_and_protected_writes(self) -> None:
        payload = json.loads(FIXTURE.read_text(encoding="utf-8"))
        payload["records"][0]["provenance"] = {"confidence": "official", "license_verified": True}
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


if __name__ == "__main__":
    unittest.main()
