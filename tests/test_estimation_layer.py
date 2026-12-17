"""Negative-test suite for Estimation Layer & Statutory Firewall (Issue #536)."""

from datetime import datetime, timezone
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from estimation_layer import (
    EstimateRecord,
    EstimateStatus,
    EstimationStore,
    EstimationTier,
    EvidenceClass,
    StatutoryFirewallError,
    ValueStatus,
    assert_statutory_ready,
    compute_e1_at_to_de,
    compute_e1_de_to_at,
    compute_preview_tco_status,
)


class TestEstimationLayer(unittest.TestCase):
    def test_e1_vat_proxy_both_directions(self):
        # SYNTHETIC_TEST_ONLY: €40,995 * 1.20 / 1.19 = €41,339.50 -> €41,340
        self.assertEqual(compute_e1_de_to_at(40995), 41340)
        self.assertEqual(compute_e1_at_to_de(41340), 41000)

    def test_non_allowlisted_field_raises(self):
        for field_name in ("at_own_weight_kg", "electric_continuous_power_kw", "gross_vehicle_weight_kg", "battery_usable_kwh"):
            with self.assertRaises(ValueError):
                EstimateRecord(
                    estimate_id="est-synth-1",
                    config_id="synthetic.test.bev",
                    field=field_name,
                    value=100,
                    estimation_tier=EstimationTier.E3_PRESS_OR_DEALER,
                    estimation_basis="SYNTHETIC_TEST_ONLY",
                    estimation_model_version="e3-v1",
                    target_market="AT",
                    source_market="DE",
                    source_observation_ids=[],
                    source_effective_date="2026-12-01",
                    evidence_ref="https://example.com",
                    estimated_at="2026-12-17T00:00:00Z",
                )

    def test_required_fields_subset_or_empty_rejected(self):
        statuses = {
            "at_eur_price": "VERIFIED",
            "de_eur_price": "VERIFIED",
            "at_own_weight_kg": "VERIFIED",
            "electric_continuous_power_kw": "VERIFIED",
            "consumption_kwh_100km": "VERIFIED",
        }
        with self.assertRaises(StatutoryFirewallError):
            assert_statutory_ready(statuses, required_fields=frozenset())
        with self.assertRaises(StatutoryFirewallError):
            assert_statutory_ready(statuses, required_fields=frozenset({"at_eur_price"}))

    def test_statutory_unconditional_rejection_regardless_of_flag(self):
        statuses = {
            "at_eur_price": ValueStatus.ESTIMATED,
            "de_eur_price": ValueStatus.VERIFIED,
            "at_own_weight_kg": ValueStatus.VERIFIED,
            "electric_continuous_power_kw": ValueStatus.VERIFIED,
            "consumption_kwh_100km": ValueStatus.VERIFIED,
        }
        for flag in (True, False, None):
            with self.assertRaises(StatutoryFirewallError):
                assert_statutory_ready(statuses, include_estimated=flag)

    def test_duplicate_add_estimate_raises(self):
        store = EstimationStore()
        rec = EstimateRecord(
            estimate_id="est-synth-dup",
            config_id="synthetic.test.bev",
            field="at_eur_price",
            value=41340,
            estimation_tier=EstimationTier.E1_CROSS_MARKET,
            estimation_basis="SYNTHETIC_TEST_ONLY",
            estimation_model_version="e1-vat-v1",
            target_market="AT",
            source_market="DE",
            source_observation_ids=["obs-synth-1"],
            source_effective_date="2026-10-01",
            evidence_ref="https://example.com",
            estimated_at="2026-12-17T00:00:00Z",
        )
        store.add_estimate(rec)
        with self.assertRaises(ValueError):
            store.add_estimate(rec)

    def test_omitted_model_year_supersedes_and_requires_priority_1_or_2(self):
        store = EstimationStore()
        rec = EstimateRecord(
            estimate_id="est-synth-my",
            config_id="synthetic.test.bev",
            field="at_eur_price",
            value=41340,
            estimation_tier=EstimationTier.E1_CROSS_MARKET,
            estimation_basis="SYNTHETIC_TEST_ONLY",
            estimation_model_version="e1-vat-v1",
            target_market="AT",
            source_market="DE",
            source_observation_ids=["obs-synth-de"],
            source_effective_date="2026-10-01",
            evidence_ref="https://example.com",
            estimated_at="2026-12-17T00:00:00Z",
            model_year="2026",
        )
        store.add_estimate(rec)
        with self.assertRaises(ValueError):
            store.ingest_verified(
                config_id="synthetic.test.bev",
                field_name="at_eur_price",
                target_market="AT",
                verified_value=42990,
                observation_id="obs-synth-p3",
                evidence_class="PRIORITY_3",
            )
        superseded = store.ingest_verified(
            config_id="synthetic.test.bev",
            field_name="at_eur_price",
            target_market="AT",
            verified_value=42990,  # SYNTHETIC_TEST_ONLY
            observation_id="obs-synth-at",
            evidence_class="PRIORITY_2",
            model_year=None,
        )
        self.assertIsNotNone(superseded)
        self.assertEqual(superseded.status, EstimateStatus.SUPERSEDED)
        self.assertEqual(superseded.signed_error_pct, -3.84)

    def test_mismatched_model_year_returns_none(self):
        store = EstimationStore()
        rec = EstimateRecord(
            estimate_id="est-synth-my26",
            config_id="synthetic.test.bev",
            field="at_eur_price",
            value=41340,
            estimation_tier=EstimationTier.E1_CROSS_MARKET,
            estimation_basis="SYNTHETIC_TEST_ONLY",
            estimation_model_version="e1-vat-v1",
            target_market="AT",
            source_market="DE",
            source_observation_ids=["obs-synth-de"],
            source_effective_date="2026-10-01",
            evidence_ref="https://example.com",
            estimated_at="2026-12-17T00:00:00Z",
            model_year="2026",
        )
        store.add_estimate(rec)
        res = store.ingest_verified(
            config_id="synthetic.test.bev",
            field_name="at_eur_price",
            target_market="AT",
            verified_value=42990,
            observation_id="obs-synth-my27",
            evidence_class=EvidenceClass.PRIORITY_2,
            model_year="2027",
        )
        self.assertIsNone(res)
        self.assertEqual(len(store.active), 1)
        self.assertEqual(len(store.history), 0)

    def test_ambiguous_fallback_raises(self):
        store = EstimationStore()
        for my in ("2025", "2026"):
            store.add_estimate(
                EstimateRecord(
                    estimate_id=f"est-synth-{my}",
                    config_id="synthetic.test.bev",
                    field="at_eur_price",
                    value=41340,
                    estimation_tier=EstimationTier.E1_CROSS_MARKET,
                    estimation_basis="SYNTHETIC_TEST_ONLY",
                    estimation_model_version="e1-vat-v1",
                    target_market="AT",
                    source_market="DE",
                    source_observation_ids=["obs-synth-de"],
                    source_effective_date="2026-10-01",
                    evidence_ref="https://example.com",
                    estimated_at="2026-12-17T00:00:00Z",
                    model_year=my,
                )
            )
        with self.assertRaises(ValueError):
            store.ingest_verified(
                config_id="synthetic.test.bev",
                field_name="at_eur_price",
                target_market="AT",
                verified_value=42990,
                observation_id="obs-synth-ambig",
                evidence_class=EvidenceClass.PRIORITY_2,
                model_year=None,
            )
        self.assertEqual(len(store.active), 2)

    def test_get_active_and_naive_utc_normalization(self):
        store = EstimationStore()
        rec = EstimateRecord(
            estimate_id="est-synth-naive",
            config_id="synthetic.test.bev",
            field="at_eur_price",
            value=30000,
            estimation_tier=EstimationTier.E3_PRESS_OR_DEALER,
            estimation_basis="SYNTHETIC_TEST_ONLY",
            estimation_model_version="e3-v1",
            target_market="AT",
            source_market="AT",
            source_observation_ids=[],
            source_effective_date="2026-09-01",
            evidence_ref="https://example.com",
            estimated_at="2026-09-01T00:00:00",  # naive
        )
        self.assertTrue(rec.estimated_at.endswith("+00:00"))
        store.add_estimate(rec)
        self.assertEqual(len(store.get_active(now=datetime(2026, 9, 15, tzinfo=timezone.utc))), 1)
        exp_boundary = datetime.fromisoformat(rec.expires_at)
        self.assertEqual(len(store.get_active(now=exp_boundary)), 0)
        self.assertEqual(len(store.sweep_expired(now=exp_boundary)), 1)

    def test_consumption_allowed_for_e3_rejected_for_e1(self):
        rec_e3 = EstimateRecord(
            estimate_id="est-synth-cons-e3",
            config_id="synthetic.test.bev",
            field="consumption_kwh_100km",
            value=15.6,
            estimation_tier=EstimationTier.E3_PRESS_OR_DEALER,
            estimation_basis="SYNTHETIC_TEST_ONLY",
            estimation_model_version="e3-v1",
            target_market="AT",
            source_market="AT",
            source_observation_ids=[],
            source_effective_date="2026-12-01",
            evidence_ref="https://example.com",
            estimated_at="2026-12-17T00:00:00Z",
        )
        self.assertEqual(rec_e3.value, 15.6)
        with self.assertRaises(ValueError):
            EstimateRecord(
                estimate_id="est-synth-cons-e1",
                config_id="synthetic.test.bev",
                field="consumption_kwh_100km",
                value=15.6,
                estimation_tier=EstimationTier.E1_CROSS_MARKET,
                estimation_basis="SYNTHETIC_TEST_ONLY",
                estimation_model_version="e1-v1",
                target_market="AT",
                source_market="DE",
                source_observation_ids=[],
                source_effective_date="2026-12-01",
                evidence_ref="https://example.com",
                estimated_at="2026-12-17T00:00:00Z",
            )

    def test_e3_expiry_after_90_days(self):
        store = EstimationStore()
        rec = EstimateRecord(
            estimate_id="est-synth-e3",
            config_id="synthetic.test.bev",
            field="at_eur_price",
            value=30000,
            estimation_tier=EstimationTier.E3_PRESS_OR_DEALER,
            estimation_basis="SYNTHETIC_TEST_ONLY",
            estimation_model_version="e3-v1",
            target_market="AT",
            source_market="AT",
            source_observation_ids=[],
            source_effective_date="2026-09-01",
            evidence_ref="https://example.com",
            estimated_at="2026-09-01T00:00:00+00:00",
        )
        store.add_estimate(rec)
        moved = store.sweep_expired(now=datetime(2026, 12, 17, tzinfo=timezone.utc))
        self.assertEqual(len(moved), 1)
        self.assertEqual(moved[0].status, EstimateStatus.EXPIRED)
        self.assertEqual(len(store.active), 0)

    def test_preview_missing_field_taints_status(self):
        res = compute_preview_tco_status({"de_eur_price": "VERIFIED", "at_eur_price": None})
        self.assertEqual(res["tco_status"], "INCOMPLETE")
        self.assertIn("at_eur_price", res["missing_fields"])

    def test_json_persistence_roundtrip(self):
        store = EstimationStore()
        rec = EstimateRecord(
            estimate_id="est-synth-json",
            config_id="synthetic.test.bev",
            field="at_eur_price",
            value=41340,
            estimation_tier=EstimationTier.E1_CROSS_MARKET,
            estimation_basis="SYNTHETIC_TEST_ONLY",
            estimation_model_version="e1-vat-v1",
            target_market="AT",
            source_market="DE",
            source_observation_ids=["obs-synth-1"],
            source_effective_date="2026-10-01",
            evidence_ref="https://example.com",
            estimated_at="2026-12-17T00:00:00Z",
        )
        store.add_estimate(rec)
        store.ingest_verified(
            config_id="synthetic.test.bev",
            field_name="at_eur_price",
            target_market="AT",
            verified_value=42990,
            observation_id="obs-synth-2",
            evidence_class=EvidenceClass.PRIORITY_2,
        )
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "estimates.json"
            store.save(p)
            loaded = EstimationStore.load(p)
            self.assertEqual(len(loaded.active), 0)
            self.assertEqual(len(loaded.history), 1)
            self.assertEqual(loaded.history[0].status.value, "SUPERSEDED")
            self.assertEqual(loaded.history[0].estimation_tier.value, "E1_CROSS_MARKET")
            self.assertEqual(loaded.history[0].value_status.value, "ESTIMATED")


if __name__ == "__main__":
    unittest.main()
