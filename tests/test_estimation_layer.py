"""Negative-test suite for Estimation Layer & Statutory Firewall (Issue #536)."""

from datetime import datetime, timezone
from pathlib import Path
from dataclasses import FrozenInstanceError, replace
from decimal import Decimal
from unittest.mock import patch
import json
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from estimation_layer import (
    EstimateQualifierMismatch,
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

    def test_exact_model_year_supersedes_and_requires_priority_1_or_2(self):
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
            effective_period="2026-12",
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
            model_year="2026",
            effective_period="2026-12",
        )
        self.assertIsNotNone(superseded)
        self.assertEqual(superseded.status, EstimateStatus.SUPERSEDED)
        self.assertEqual(superseded.signed_error_pct, -3.84)

    def test_mismatched_model_year_reports_candidate(self):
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
        with self.assertRaises(EstimateQualifierMismatch) as caught:
            store.ingest_verified(
                config_id="synthetic.test.bev",
                field_name="at_eur_price",
                target_market="AT",
                verified_value=42990,
                observation_id="obs-synth-my27",
                evidence_class=EvidenceClass.PRIORITY_2,
                model_year="2027",
            )
        self.assertEqual(caught.exception.requested_key[3], "2027")
        self.assertEqual(caught.exception.candidate_keys, tuple(store.active))
        self.assertEqual(len(store.active), 1)
        self.assertEqual(len(store.history), 0)

    def test_unqualified_observation_leaves_both_years_active(self):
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
        with self.assertRaises(EstimateQualifierMismatch) as caught:
            store.ingest_verified(
                "synthetic.test.bev", "at_eur_price", "AT", 42990,
                "obs-synth-ambig", EvidenceClass.PRIORITY_2,
            )
        self.assertEqual(caught.exception.candidate_keys, tuple(store.active))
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


class TestEstimateIntegrity(unittest.TestCase):
    def setUp(self):
        self.ids = ["source"]
        self.rec = EstimateRecord(
            "estimate", "car", "at_eur_price", 41340, "E1_CROSS_MARKET",
            "synthetic", "v1", "AT", "DE", self.ids, "2026-01-01", "ref",
            "2026-01-01", model_year="2026", effective_period="2026-01",
        )
        self.store = EstimationStore()
        self.store.add_estimate(self.rec)

    def ingest(self, **overrides):
        args = dict(model_year="2026", effective_period="2026-01", verified_value=40000,
                    observation_id="obs", evidence_class="PRIORITY_1")
        return self.store.ingest_verified("car", "at_eur_price", "AT", **(args | overrides))

    def test_forged_records_rejected_at_creation_insertion_and_reload(self):
        with self.assertRaises(ValueError):
            replace(self.rec, value_status="VERIFIED")
        with self.assertRaises(ValueError):
            EstimationStore().add_estimate(replace(self.rec, status="EXPIRED"))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "forged.json"
            for override in ({"value_status": "VERIFIED"}, {"status": "SUPERSEDED"}):
                data = self.store.to_dict()
                data["active"][0].update(override)
                path.write_text(json.dumps(data), encoding="utf-8")
                with self.assertRaises(ValueError):
                    EstimationStore.load(path)

    def test_mismatch_logs_only_live_candidates_for_same_market(self):
        with self.assertLogs("estimation_layer", level="WARNING") as logs:
            with self.assertRaises(EstimateQualifierMismatch) as caught:
                self.ingest(model_year=None)
        self.assertEqual(caught.exception.candidate_keys, tuple(self.store.active))
        self.assertIn("2026-01", logs.output[0])
        self.assertIn("gross_list_eur", logs.output[0])
        self.assertFalse(self.store.history)
        with self.assertNoLogs("estimation_layer"):
            self.assertIsNone(self.store.ingest_verified(
                "other", "at_eur_price", "AT", 40000, "obs", "PRIORITY_1"
            ))

    def test_statutory_fields_forbidden_even_if_active_policy_expands(self):
        for field in ("at_own_weight_kg", "electric_continuous_power_kw"):
            with patch("estimation_layer.ESTIMABLE_PRICE_FIELDS", {field}):
                for status in EstimateStatus:
                    for tier in EstimationTier:
                        with self.assertRaisesRegex(ValueError, "must never be estimated"):
                            replace(self.rec, field=field, status=status, estimation_tier=tier)

    def test_reject_tampered_history_fields_and_wrong_tiers(self):
        self.ingest()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "tampered.json"
            for status in ("EXPIRED", "SUPERSEDED"):
                for field in ("at_own_weight_kg", "electric_continuous_power_kw",
                              "unknown_field", "consumption_kwh_100km"):
                    data = self.store.to_dict()
                    data["history"][0].update(field=field, status=status)
                    path.write_text(json.dumps(data), encoding="utf-8")
                    with self.assertRaises(ValueError):
                        EstimationStore.load(path)

    def test_mismatch_excludes_expired_and_other_markets(self):
        self.store.add_estimate(replace(self.rec, model_year="2025", expires_at="2026-02-01"))
        self.store.add_estimate(replace(self.rec, target_market="DE"))
        before = self.store.to_dict()
        with self.assertRaises(EstimateQualifierMismatch) as caught:
            self.ingest(model_year=None, now=datetime(2026, 2, 1))
        self.assertEqual(caught.exception.candidate_keys, (
            ("car", "at_eur_price", "AT", "2026", "2026-01", "gross_list_eur"),
        ))
        self.assertEqual(self.store.to_dict(), before)

    def test_archived_field_survives_policy_change(self):
        original = self.ingest()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "history.json"
            self.store.save(path)
            with patch("estimation_layer.ESTIMABLE_PRICE_FIELDS", frozenset()):
                loaded = EstimationStore.load(path)
                self.assertEqual(loaded.history, (original,))
                with self.assertRaises(ValueError):
                    loaded.add_estimate(self.rec)
                data = self.store.to_dict()
                data["history"][0]["value_status"] = "VERIFIED"
                path.write_text(json.dumps(data), encoding="utf-8")
                with self.assertRaises(ValueError):
                    EstimationStore.load(path)

    def test_decimal_preview_inputs_and_persistence(self):
        self.store = EstimationStore()
        self.store.add_estimate(replace(self.rec, value=Decimal("41340.00")))
        result = self.ingest(verified_value=Decimal("40000.00"))
        self.assertEqual(result.signed_error_pct, 3.35)
        json.dumps(self.store.to_dict(), allow_nan=False)
        for value in (Decimal("NaN"), Decimal("Infinity"), Decimal("0"), Decimal("-1")):
            with self.assertRaises(ValueError):
                replace(self.rec, value=value)

    def test_batch_continues_after_conflict_and_invalid_input(self):
        self.assertFalse(issubclass(EstimateQualifierMismatch, ValueError))
        row = dict(config_id="car", field_name="at_eur_price", target_market="AT",
                   verified_value=40000, observation_id="obs", evidence_class="PRIORITY_1",
                   model_year="2026", effective_period="2026-01")
        keys = tuple(self.store.active)
        report = self.store.ingest_verified_batch([
            row | {"model_year": None, "observation_id": "mismatch"},
            row | {"verified_value": -1, "observation_id": "invalid"},
            row | {"config_id": "other", "observation_id": "none"},
            row,
        ])
        results = report["results"]
        self.assertEqual([r["status"] for r in results], [
            "QUALIFIER_MISMATCH", "INVALID_INPUT", "NO_LIVE_MATCH", "SUPERSEDED",
        ])
        self.assertEqual(results[0]["candidate_keys"], keys)
        self.assertEqual(results[0]["observation_id"], "mismatch")
        self.assertEqual(self.store.history[0].superseding_observation_id, "obs")
        self.assertEqual(len(self.store.history), 1)
        json.dumps(report, allow_nan=False)

    def test_missing_lifecycle_metadata_rejected_on_reload(self):
        self.ingest()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "incomplete.json"
            for status, field in (("SUPERSEDED", "superseding_observation_id"),
                                  ("EXPIRED", "expires_at")):
                for value in (None, "", "   "):
                    data = self.store.to_dict()
                    item = data["history"][0]
                    item.update(status=status, estimation_tier="E3_PRESS_OR_DEALER")
                    if value is None:
                        del item[field]
                    else:
                        item[field] = value
                    path.write_text(json.dumps(data), encoding="utf-8")
                    with self.assertRaises(ValueError):
                        EstimationStore.load(path)

    def test_expired_e3_metadata_roundtrip(self):
        store = EstimationStore()
        store.add_estimate(replace(self.rec, estimation_tier="E3_PRESS_OR_DEALER"))
        store.sweep_expired(datetime(2026, 4, 1))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "expired.json"
            store.save(path)
            self.assertEqual(EstimationStore.load(path).history, store.history)

    def test_exact_key_only(self):
        for mismatch in (dict(model_year=None), dict(effective_period=None),
                         dict(price_basis="net"), dict(model_year=None, effective_period=None)):
            with self.assertRaises(EstimateQualifierMismatch):
                self.ingest(**mismatch)
        self.assertEqual(len(self.store.active), 1)
        self.assertFalse(self.store.history)

    def test_invalid_values_leave_state_intact(self):
        before = self.store.to_dict()
        for bad in ("40000", True, None, 0, -1, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                self.ingest(verified_value=bad)
            with self.assertRaises(ValueError):
                replace(self.rec, value=bad)
            self.assertEqual(self.store.to_dict(), before)

    def test_history_is_immutable(self):
        self.ids.clear()
        result = self.ingest()
        self.assertEqual(result.source_observation_ids, ("source",))
        self.assertEqual(self.rec.status, EstimateStatus.ACTIVE)
        with self.assertRaises(FrozenInstanceError):
            result.value = 1
        self.assertEqual(self.store.history[0].value, 41340)
        self.assertIsNone(self.ingest())
        self.assertEqual(len(self.store.history), 1)

    def test_expired_at_ingest_boundary(self):
        self.store = EstimationStore()
        self.store.add_estimate(replace(self.rec, expires_at="2026-02-01"))
        self.assertIsNone(self.ingest(now=datetime(2026, 2, 1)))
        self.assertEqual(self.store.history[0].status, EstimateStatus.EXPIRED)
        self.assertIsNone(self.store.history[0].signed_error_pct)
        self.assertFalse(self.store.active)

    def test_unknown_period_has_no_calibration_error(self):
        self.store = EstimationStore()
        self.store.add_estimate(replace(self.rec, effective_period=None))
        self.assertIsNone(self.ingest(effective_period=None).signed_error_pct)

    def test_e3_explicit_expiry_cannot_extend_window(self):
        rec = replace(self.rec, estimation_tier="E3_PRESS_OR_DEALER", expires_at="2027-01-01")
        self.assertTrue(rec.is_expired(datetime(2026, 4, 1)))


if __name__ == "__main__":
    unittest.main()
