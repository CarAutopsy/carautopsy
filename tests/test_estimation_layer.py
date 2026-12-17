"""Negative-test suite for Estimation Layer & Statutory Firewall (Issue #536)."""

import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from estimation_layer import (
    EstimateRecord,
    EstimationStore,
    StatutoryFirewallError,
    assert_statutory_ready,
    compute_e1_vat_proxy,
    compute_preview_tco_status,
)


class TestEstimationLayer(unittest.TestCase):
    def test_e1_vat_proxy_rounding(self):
        # €40,995 * 1.20 / 1.19 = €41,339.50 -> €41,340
        self.assertEqual(compute_e1_vat_proxy(40995), 41340)

    def test_prohibited_statutory_tax_fields(self):
        for field_name in ("at_own_weight_kg", "electric_continuous_power_kw"):
            with self.assertRaises(ValueError):
                EstimateRecord(
                    estimate_id="est-1",
                    config_id="forthing.5er.eu-2026.5-bev-200-kw-75-kwh-lfp.fwd.my2026.bev",
                    field=field_name,
                    value=100,
                    estimation_tier="E3_PRESS_OR_DEALER",
                    estimation_basis="press",
                    estimation_model_version="e3-v1",
                    target_market="AT",
                    source_market="DE",
                    source_observation_ids=[],
                    source_effective_date="2026-12-01",
                    evidence_ref="https://example.com",
                    estimated_at="2026-12-17T00:00:00Z",
                )

    def test_statutory_unconditional_rejection_regardless_of_flag(self):
        statuses = {
            "at_eur_price": "ESTIMATED",
            "de_eur_price": "VERIFIED",
            "at_own_weight_kg": "VERIFIED",
            "electric_continuous_power_kw": "VERIFIED",
            "consumption_kwh_100km": "VERIFIED",
        }
        for flag in (True, False, None):
            with self.assertRaises(StatutoryFirewallError):
                assert_statutory_ready(statuses, include_estimated=flag)

    def test_atomic_supersession_and_signed_error(self):
        store = EstimationStore()
        rec = EstimateRecord(
            estimate_id="est-forthing-at",
            config_id="forthing.5er.eu-2026.5-bev-200-kw-75-kwh-lfp.fwd.my2026.bev",
            field="at_eur_price",
            value=41340,
            estimation_tier="E1_CROSS_MARKET",
            estimation_basis="VAT-adjusted proxy from DE €40,995",
            estimation_model_version="e1-vat-v1",
            target_market="AT",
            source_market="DE",
            source_observation_ids=["obs-de-1"],
            source_effective_date="2026-10-01",
            evidence_ref="https://example.com",
            estimated_at="2026-12-17T00:00:00Z",
        )
        store.add_estimate(rec)
        superseded = store.ingest_verified(
            config_id="forthing.5er.eu-2026.5-bev-200-kw-75-kwh-lfp.fwd.my2026.bev",
            field_name="at_eur_price",
            target_market="AT",
            verified_value=42990,
            observation_id="obs-at-1",
        )
        self.assertIsNotNone(superseded)
        self.assertEqual(superseded.status, "SUPERSEDED")
        self.assertEqual(superseded.superseding_observation_id, "obs-at-1")
        self.assertEqual(superseded.signed_error_pct, -3.84)
        self.assertEqual(len(store.active), 0)
        self.assertEqual(len(store.history), 1)

    def test_preview_taint_propagation(self):
        res = compute_preview_tco_status({"de_eur_price": "VERIFIED", "at_eur_price": "ESTIMATED"})
        self.assertEqual(res["tco_status"], "ESTIMATED")
        self.assertEqual(res["tainted_fields"], ["at_eur_price"])


if __name__ == "__main__":
    unittest.main()
