"""Tests for rosetta_policy.py (DACH-007 owner-policy rules)."""
from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import rosetta_policy as rp  # noqa: E402

INPUT = ROOT / "ROSETTA-9.json" if (ROOT / "ROSETTA-9.json").exists() else Path(r"C:\Temp\Temp\rosetta9\ROSETTA-9.json")


def _load():
    return json.loads(INPUT.read_text(encoding="utf-8"))


class TestMonthPolicy:
    def test_accept_month_precision_valid(self):
        r = rp.accept_month_precision("2026-11")
        assert r["accepted"] is True
        assert r["precision"] == "MONTH"
        assert r["future_dated"] is False

    def test_accept_month_precision_future_hold(self):
        r = rp.accept_month_precision("2027-01", date(2026, 12, 16))
        assert r["accepted"] is False
        assert r["future_dated"] is True
        assert r["reason"] == "future_dated_hold"

    def test_accept_month_precision_none(self):
        r = rp.accept_month_precision(None)
        assert r["accepted"] is False
        assert r["reason"] == "missing_price_effective_month"

    def test_accept_month_precision_invalid(self):
        r = rp.accept_month_precision("2026-13")
        assert r["accepted"] is False

    def test_month_policy_count(self):
        data = _load()
        res = rp.month_policy(data["records"])
        assert len(res) == 137
        accepted = sum(1 for r in res if r["month_policy"]["accepted"])
        future = sum(1 for r in res if r["month_policy"].get("future_dated"))
        assert accepted == 136, f"expected 136 accepted, got {accepted}"
        assert future == 1, f"expected 1 future-dated, got {future}"


class TestBdpPolicy:
    def test_bdp_reference(self):
        r = rp.bdp_reference({})
        assert r["official_local_price"] is False
        assert r["indicative_tco_only"] is True
        assert r["retain_history"] is True


class TestConflictPolicy:
    def test_resolve_conflict_empty(self):
        r = rp.resolve_conflict([])
        assert r["resolved"] is True
        assert r["winner"] is None

    def test_resolve_conflict_picks_latest(self):
        conflicts = [{"date": "2026-01"}, {"date": "2026-06"}]
        r = rp.resolve_conflict(conflicts)
        assert r["winner"]["date"] == "2026-06"


class TestEvidencePolicy:
    def test_grade_evidence_valid(self):
        for g in "ABCDE":
            r = rp.grade_evidence(g)
            assert r["valid"] is True

    def test_grade_evidence_invalid(self):
        r = rp.grade_evidence("Z")
        assert r["valid"] is False


class TestAvailabilityPolicy:
    def test_classify_availability_valid(self):
        for c in rp.AVAILABILITY_CLASSES:
            r = rp.classify_availability(c)
            assert r["valid"] is True

    def test_classify_availability_invalid(self):
        r = rp.classify_availability("BOGUS")
        assert r["valid"] is False


class TestAvailabilityValidator:
    def test_synthetic(self):
        failures = rp.run_availability_validator_tests()
        assert failures == [], failures


class TestNumericValidation:
    def test_bool_rejected(self):
        r = rp.validate_numeric_input(True, "x")
        assert r["valid"] is False

    def test_none_rejected(self):
        r = rp.validate_numeric_input(None, "x")
        assert r["valid"] is False

    def test_nonfinite_rejected(self):
        import math
        r = rp.validate_numeric_input(float("nan"), "x")
        assert r["valid"] is False
        r = rp.validate_numeric_input(float("inf"), "x")
        assert r["valid"] is False

    def test_valid_accepted(self):
        r = rp.validate_numeric_input(42, "x")
        assert r["valid"] is True
        assert r["value"] == 42

    def test_string_number_accepted(self):
        r = rp.validate_numeric_input("3.14", "x")
        assert r["valid"] is True


class TestTechnicalPolicy:
    def test_peak_substituted_rejected(self):
        r = rp.technical_policy({"electric_motor_continuous_power_kw": 100, "electric_motor_peak_power_kw": 100})
        assert r["valid"] is False

    def test_different_accepted(self):
        r = rp.technical_policy({"electric_motor_continuous_power_kw": 87, "electric_motor_peak_power_kw": 210})
        assert r["valid"] is True


class TestApplyPolicies:
    def test_apply_policies(self):
        data = _load()
        res = rp.apply_policies(data)
        assert res["availability_validator_tests"] == []
        assert res["availability_unassessed_count"] == 220


class TestReadinessProjection:
    def test_build_projection(self):
        data = _load()
        proj = rp.build_readiness_projection(data)
        assert proj["strict"]["at"] == 29
        assert proj["strict"]["de"] == 12
        assert proj["counts"]["records_total"] == 137
        assert proj["counts"]["de_availability_targets"] == 220
        assert proj["counts"]["de_unassessed"] == 220
        assert proj["reconciliation"]["future_hold"] == "ca.786af1606d79"
        assert proj["reconciliation"]["date_only"] == 93
        assert proj["reconciliation"]["mixed_and_future"] == 44


class TestAvailabilityValidator2:
    def test_validate_empty(self):
        assert rp.validate_availability_jsonl([]) == []

    def test_missing_manifest_rejects_all(self):
        rec = {"ca_id": "ca.t1", "config_id": "test.cfg", "market": "DE", "status": "UNCONFIRMED",
               "evidence": [], "match_basis": "none", "reason": "no evidence",
               "technical_missing": [], "review_state": "PENDING"}
        # With known_pairs=None and no manifest available, should reject
        # We simulate by passing known_pairs=None but the function tries to load from disk
        # If census exists, it derives pairs. To test rejection, pass empty known_pairs.
        errors = rp.validate_availability_jsonl([rec], known_pairs=[])
        assert any("no authoritative target manifest" in e for e in errors)

    def test_validate_valid_record(self):
        rec = {"ca_id": "ca.t1", "config_id": "test.cfg", "market": "DE", "status": "UNCONFIRMED",
               "evidence": [], "match_basis": "none", "reason": "no evidence",
               "technical_missing": [], "review_state": "PENDING"}
        assert rp.validate_availability_jsonl([rec], known_pairs=[("ca.t1", "test.cfg")]) == []

    def test_validate_duplicate_config(self):
        rec = {"ca_id": "ca.t1", "config_id": "test.cfg", "market": "DE", "status": "UNCONFIRMED",
               "evidence": [], "match_basis": "none", "reason": "no evidence",
               "technical_missing": [], "review_state": "PENDING"}
        rec2 = dict(rec, ca_id="ca.t2")
        errors = rp.validate_availability_jsonl([rec, rec2], known_pairs=[("ca.t1", "test.cfg")])
        assert any("duplicate config_id" in e for e in errors)

    def test_validate_unknown_pair_rejected(self):
        rec = {"ca_id": "ca.unknown", "config_id": "unknown.cfg", "market": "DE", "status": "UNCONFIRMED",
               "evidence": [], "match_basis": "none", "reason": "no evidence",
               "technical_missing": [], "review_state": "PENDING"}
        errors = rp.validate_availability_jsonl([rec], known_pairs=[("ca.t1", "test.cfg")])
        assert any("unknown ca_id/config_id pair" in e for e in errors)

    def test_validate_checked_requires_evidence(self):
        rec = {"ca_id": "ca.t1", "config_id": "test.cfg", "market": "DE", "status": "UNCONFIRMED",
               "evidence": [], "match_basis": "none", "reason": "no evidence",
               "technical_missing": [], "review_state": "CHECKED"}
        errors = rp.validate_availability_jsonl([rec], known_pairs=[("ca.t1", "test.cfg")])
        assert any("CHECKED requires evidence" in e for e in errors)

    def test_validate_cross_market_leakage(self):
        rec = {"ca_id": "ca.t1", "config_id": "test.cfg", "market": "AT", "status": "OFFICIAL_NEW",
               "evidence": [{"source_url": "http://x", "sha256": "abc"}], "match_basis": "none",
               "reason": "test", "technical_missing": [], "review_state": "CHECKED"}
        errors = rp.validate_availability_jsonl([rec], known_pairs=[("ca.t1", "test.cfg")])
        assert any("market must be DE" in e for e in errors)

    def test_validate_dach008_schema(self):
        rec = {"ca_id": "ca.t1", "config_id": "test.cfg", "market": "DE", "status": "OFFICIAL_NEW",
               "evidence": [{"source_url": "http://x", "source_sha256": "a" * 64, "market": "DE",
                             "applicable_date": "2026-01-01"}],
               "match_basis": "exact", "reason": "verified", "technical_missing": [],
               "review_state": "CHECKED"}
        assert rp.validate_availability_jsonl([rec], known_pairs=[("ca.t1", "test.cfg")]) == []

    def test_validate_bad_sha256_format(self):
        rec = {"ca_id": "ca.t1", "config_id": "test.cfg", "market": "DE", "status": "OFFICIAL_NEW",
               "evidence": [{"source_url": "http://x", "source_sha256": "not-a-hash"}],
               "match_basis": "exact", "reason": "verified", "technical_missing": [],
               "review_state": "CHECKED"}
        errors = rp.validate_availability_jsonl([rec], known_pairs=[("ca.t1", "test.cfg")])
        assert any("invalid sha256 format" in e for e in errors)

    def test_validate_evidence_at_market(self):
        rec = {"ca_id": "ca.t1", "config_id": "test.cfg", "market": "DE", "status": "OFFICIAL_NEW",
               "evidence": [{"source_url": "http://x", "source_sha256": "a" * 64, "market": "AT"}],
               "match_basis": "exact", "reason": "verified", "technical_missing": [],
               "review_state": "CHECKED"}
        errors = rp.validate_availability_jsonl([rec], known_pairs=[("ca.t1", "test.cfg")])
        assert any("evidence source market must be DE" in e for e in errors)

    def test_validate_invalid_applicable_date(self):
        rec = {"ca_id": "ca.t1", "config_id": "test.cfg", "market": "DE", "status": "OFFICIAL_NEW",
               "evidence": [{"source_url": "http://x", "source_sha256": "a" * 64, "applicable_date": "not-a-date"}],
               "match_basis": "exact", "reason": "verified", "technical_missing": [],
               "review_state": "CHECKED"}
        errors = rp.validate_availability_jsonl([rec], known_pairs=[("ca.t1", "test.cfg")])
        assert any("invalid applicable/effective date" in e for e in errors)

    def test_validate_missing_manifest_rejects_all(self):
        rec = {"ca_id": "ca.t1", "config_id": "test.cfg", "market": "DE", "status": "UNCONFIRMED",
               "evidence": [], "match_basis": "none", "reason": "no evidence",
               "technical_missing": [], "review_state": "PENDING"}
        errors = rp.validate_availability_jsonl([rec], known_pairs=[])
        assert any("no authoritative target manifest" in e for e in errors)

    def test_validate_dach008_schema(self):
        rec = {"ca_id": "ca.t1", "config_id": "test.cfg", "market": "DE", "status": "OFFICIAL_NEW",
               "evidence": [{"source_url": "http://x", "source_sha256": "a" * 64, "market": "DE",
                             "applicable_date": "2026-01-01"}],
               "match_basis": "exact", "reason": "verified", "technical_missing": [],
               "review_state": "CHECKED"}
        assert rp.validate_availability_jsonl([rec], known_pairs=[("ca.t1", "test.cfg")]) == []

    def test_validate_legacy_sha256(self):
        rec = {"ca_id": "ca.t1", "config_id": "test.cfg", "market": "DE", "status": "OFFICIAL_NEW",
               "evidence": [{"source_url": "http://x", "sha256": "a" * 64}],
               "match_basis": "exact", "reason": "verified", "technical_missing": [],
               "review_state": "CHECKED"}
        assert rp.validate_availability_jsonl([rec], known_pairs=[("ca.t1", "test.cfg")]) == []


if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v"])
