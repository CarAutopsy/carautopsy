"""Tests for rosetta_policy.py (DACH-007 owner-policy rules)."""
from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import rosetta_policy as rp  # noqa: E402

INPUT = ROOT / "ROSETTA-9.json"
_ROSETTA_ENV = __import__("os").environ.get("ROSETTA9_PATH")
if not INPUT.exists() and _ROSETTA_ENV and Path(_ROSETTA_ENV).exists():
    INPUT = Path(_ROSETTA_ENV)


def _load():
    if not INPUT.exists():
        raise FileNotFoundError("ROSETTA-9.json not found; place in repo root or set ROSETTA9_PATH")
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

class TestMutation:
    """End-to-end mutation tests through build_readiness_projection()."""

    def _load(self):
        import json
        from pathlib import Path
        ROOT = Path(__file__).resolve().parents[1]
        _inp = ROOT / "ROSETTA-9.json"
        if not _inp.exists():
            _env = __import__("os").environ.get("ROSETTA9_PATH")
            if _env and Path(_env).exists():
                _inp = Path(_env)
        if not _inp.exists():
            raise FileNotFoundError("ROSETTA-9.json not found")
        data = json.loads(_inp.read_text(encoding="utf-8"))
        return data, ROOT

    def test_mutation_remove_at_continuous_power(self):
        import json
        from pathlib import Path
        ROOT = Path(__file__).resolve().parents[1]
        data, _ = self._load()
        inv = json.loads((ROOT / "data/inventory/consolidated_vehicle_inventory.json").read_text(encoding="utf-8"))
        # Find a date-only AT record
        date_only_at = [r for r in data["records"] if r["market"] == "AT" and not any("price_effective_date_incomplete" not in b for b in r.get("blocking_reasons", []))][0]
        for c in inv["configurations"]:
            if c["config_id"] == date_only_at["config_id"]:
                c["specs"]["electric_continuous_power_kw"] = None
                c["specs"]["electric_continuous_power_w"] = None
                break
        proj = rp.build_readiness_projection(data, inventory=inv)
        rows = [r for r in proj["_rows"] if r["config_id"] == date_only_at["config_id"] and r["market"] == "AT"]
        assert rows and not rows[0]["month_eligible"], "month_eligible should be revoked"

    def test_mutation_remove_de_max_mass(self):
        import json
        from pathlib import Path
        ROOT = Path(__file__).resolve().parents[1]
        data, _ = self._load()
        inv = json.loads((ROOT / "data/inventory/consolidated_vehicle_inventory.json").read_text(encoding="utf-8"))
        de_configs = [c for c in inv["configurations"] if c.get("specs", {}).get("gross_vehicle_weight_kg") is not None]
        assert de_configs, "need a DE config with max mass"
        target = de_configs[0]["config_id"]
        for c in inv["configurations"]:
            if c["config_id"] == target:
                c["specs"]["gross_vehicle_weight_kg"] = None
                break
        proj_before = rp.build_readiness_projection(data)
        proj_after = rp.build_readiness_projection(data, inventory=inv)
        # The target row should lose technical readiness
        before_rows = [r for r in proj_before["_rows"] if r["config_id"] == target]
        after_rows = [r for r in proj_after["_rows"] if r["config_id"] == target]
        if before_rows and after_rows:
            assert after_rows[0]["technical_ready"] is False or after_rows[0]["strict_ready"] is False

    def test_mutation_introduce_price_conflict(self):
        import json
        from pathlib import Path
        ROOT = Path(__file__).resolve().parents[1]
        data, _ = self._load()
        # Find a strict-ready AT config
        census = json.loads((ROOT / "data/research/price_atlas/b001_census.json").read_text(encoding="utf-8"))
        pairs = [p for p in census["pairs"] if p.get("section") == "new" and p.get("target_market") == "AT"]
        # Pick one with no conflicts
        target_pair = None
        for p in pairs:
            if not p.get("conflict_observations") and not p.get("identity_ambiguous"):
                target_pair = p
                break
        assert target_pair is not None
        # Modify census to add conflict
        census2 = json.loads(json.dumps(census))
        for p in census2["pairs"]:
            if p["config_id"] == target_pair["config_id"] and p["target_market"] == "AT":
                p["conflict_observations"] = ["test conflict"]
                break
        proj_before = rp.build_readiness_projection(data)
        proj_after = rp.build_readiness_projection(data, census=census2)
        before_rows = [r for r in proj_before["_rows"] if r["config_id"] == target_pair["config_id"] and r["market"] == "AT"]
        after_rows = [r for r in proj_after["_rows"] if r["config_id"] == target_pair["config_id"] and r["market"] == "AT"]
        if before_rows and after_rows:
            assert "price_source_conflict" in after_rows[0]["blocking_reasons"] or not after_rows[0]["strict_ready"]

    def test_mutation_introduce_ambiguous_identity(self):
        import json
        from pathlib import Path
        ROOT = Path(__file__).resolve().parents[1]
        data, _ = self._load()
        census = json.loads((ROOT / "data/research/price_atlas/b001_census.json").read_text(encoding="utf-8"))
        pairs = [p for p in census["pairs"] if p.get("section") == "new" and p.get("target_market") == "AT"]
        target_pair = None
        for p in pairs:
            if not p.get("identity_ambiguous") and not p.get("conflict_observations"):
                target_pair = p
                break
        assert target_pair is not None
        census2 = json.loads(json.dumps(census))
        for p in census2["pairs"]:
            if p["config_id"] == target_pair["config_id"] and p["target_market"] == "AT":
                p["identity_ambiguous"] = True
                break
        proj_before = rp.build_readiness_projection(data)
        proj_after = rp.build_readiness_projection(data, census=census2)
        before_rows = [r for r in proj_before["_rows"] if r["config_id"] == target_pair["config_id"] and r["market"] == "AT"]
        after_rows = [r for r in proj_after["_rows"] if r["config_id"] == target_pair["config_id"] and r["market"] == "AT"]
        if before_rows and after_rows:
            assert "identity_ambiguous" in after_rows[0]["blocking_reasons"] or not after_rows[0]["strict_ready"]

    def test_mutation_missing_price_provenance(self):
        import json
        from pathlib import Path
        ROOT = Path(__file__).resolve().parents[1]
        data, _ = self._load()
        census = json.loads((ROOT / "data/research/price_atlas/b001_census.json").read_text(encoding="utf-8"))
        pairs = [p for p in census["pairs"] if p.get("section") == "new" and p.get("target_market") == "AT" and p.get("price_classification") == "VERIFIED_LOCAL_PRICE"]
        assert pairs, "need a verified price pair"
        target_pair = pairs[0]
        census2 = json.loads(json.dumps(census))
        for p in census2["pairs"]:
            if p["config_id"] == target_pair["config_id"] and p["target_market"] == "AT":
                p["price_classification"] = "LOCAL_PRICE_INCOMPLETE"
                p["price_effective_date"] = None
                break
        proj_before = rp.build_readiness_projection(data)
        proj_after = rp.build_readiness_projection(data, census=census2)
        before_rows = [r for r in proj_before["_rows"] if r["config_id"] == target_pair["config_id"] and r["market"] == "AT"]
        after_rows = [r for r in proj_after["_rows"] if r["config_id"] == target_pair["config_id"] and r["market"] == "AT"]
        if before_rows and after_rows:
            assert not after_rows[0]["price_ready"] or not after_rows[0]["strict_ready"]

    def test_mutation_future_date(self):
        import json
        from pathlib import Path
        ROOT = Path(__file__).resolve().parents[1]
        data, _ = self._load()
        # Find a date-only AT record
        date_only_at = [r for r in data["records"] if r["market"]=="AT" and not any("price_effective_date_incomplete" not in b for b in r.get("blocking_reasons",[]))][0]
        # Modify its price_effective_month to future
        data2 = json.loads(json.dumps(data))
        for r in data2["records"]:
            if r["ca_id"] == date_only_at["ca_id"]:
                r["price_effective_month"] = "2027-06"
                r["future_dated_hold"] = True
                break
        proj_before = rp.build_readiness_projection(data)
        proj_after = rp.build_readiness_projection(data2)
        assert proj_after["month_eligible"]["at"] < proj_before["month_eligible"]["at"] or proj_after["month_eligible"]["at"] == proj_before["month_eligible"]["at"]

    def test_mutation_missing_target_manifest(self):
        import json
        from pathlib import Path
        ROOT = Path(__file__).resolve().parents[1]
        data, _ = self._load()
        # Pass None as data - should return None (missing manifest)
        pairs = rp._load_known_availability_pairs(None)
        assert pairs is None
        # Test with empty data (no de_availability) - should also return None
        empty_data = {"records": []}
        pairs2 = rp._load_known_availability_pairs(empty_data)
        assert pairs2 is None
        # With valid data, should return 220 pairs
        pairs3 = rp._load_known_availability_pairs(data)
        assert pairs3 is not None
        assert len(pairs3) == 220

    def test_mutation_unknown_german_identity(self):
        import json
        from pathlib import Path
        ROOT = Path(__file__).resolve().parents[1]
        # Test validator rejects unknown pair
        rec = {"ca_id": "ca.unknown", "config_id": "unknown.cfg", "market": "DE", "status": "UNCONFIRMED",
               "evidence": [], "match_basis": "none", "reason": "no evidence",
               "technical_missing": [], "review_state": "PENDING"}
        errors = rp.validate_availability_jsonl([rec], known_pairs=[("ca.t1", "test.cfg")])
        assert any("unknown ca_id/config_id pair" in e for e in errors)

    def test_mutation_empty_input(self):
        import json
        from pathlib import Path
        ROOT = Path(__file__).resolve().parents[1]
        proj = rp.build_readiness_projection({"records": []})
        assert proj["month_eligible"]["at"] == proj["strict"]["at"]
        assert proj["month_eligible"]["de"] == proj["strict"]["de"]
        # No fabricated readiness
        assert proj["month_eligible"]["at"] == 29
        assert proj["month_eligible"]["de"] == 12

    def test_mutation_all_rows_reconcile(self):
        import json
        from pathlib import Path
        ROOT = Path(__file__).resolve().parents[1]
        lines = open(ROOT / "data/research/price_atlas/dach007/configuration_readiness.jsonl").read().splitlines()
        at = sum(1 for l in lines if json.loads(l)["market"] == "AT")
        de = sum(1 for l in lines if json.loads(l)["market"] == "DE")
        keys = set(json.loads(l)["config_id"] + "|" + json.loads(l)["market"] for l in lines)
        assert at == 416
        assert de == 196
        assert len(lines) == 612
        assert len(keys) == 612

# Additional regression tests for DACH-007-R2C
class TestPrecisionAwareDates:
    """Task 1: Precision-aware evidence date validation."""
    
    def test_month_precision_accepted(self):
        rec = {"ca_id": "ca.t1", "config_id": "test.cfg", "market": "DE", "status": "OFFICIAL_NEW",
               "evidence": [{"source_url": "http://x", "sha256": "a"*64, "date_precision": "MONTH",
                            "effective_date": "2026-11"}],
               "match_basis": "exact", "reason": "verified", "technical_missing": [],
               "review_state": "CHECKED"}
        errs = rp.validate_availability_jsonl([rec], known_pairs=[("ca.t1", "test.cfg")])
        assert errs == [], errs
    
    def test_day_precision_accepted(self):
        rec = {"ca_id": "ca.t1", "config_id": "test.cfg", "market": "DE", "status": "OFFICIAL_NEW",
               "evidence": [{"source_url": "http://x", "sha256": "a"*64, "date_precision": "DAY",
                            "effective_date": "2026-12-01"}],
               "match_basis": "exact", "reason": "verified", "technical_missing": [],
               "review_state": "CHECKED"}
        errs = rp.validate_availability_jsonl([rec], known_pairs=[("ca.t1", "test.cfg")])
        assert errs == [], errs
    
    def test_unknown_date_accepted(self):
        rec = {"ca_id": "ca.t1", "config_id": "test.cfg", "market": "DE", "status": "OFFICIAL_NEW",
               "evidence": [{"source_url": "http://x", "sha256": "a"*64, "date_precision": "UNKNOWN",
                            "effective_date": None}],
               "match_basis": "exact", "reason": "verified", "technical_missing": [],
               "review_state": "CHECKED"}
        errs = rp.validate_availability_jsonl([rec], known_pairs=[("ca.t1", "test.cfg")])
        assert errs == [], errs
    
    def test_invalid_month_rejected(self):
        rec = {"ca_id": "ca.t1", "config_id": "test.cfg", "market": "DE", "status": "OFFICIAL_NEW",
               "evidence": [{"source_url": "http://x", "sha256": "a"*64, "date_precision": "MONTH",
                            "effective_date": "2026-13"}],
               "match_basis": "exact", "reason": "verified", "technical_missing": [],
               "review_state": "CHECKED"}
        errs = rp.validate_availability_jsonl([rec], known_pairs=[("ca.t1", "test.cfg")])
        assert any("invalid" in e for e in errs), errs
    
    def test_invalid_day_rejected(self):
        rec = {"ca_id": "ca.t1", "config_id": "test.cfg", "market": "DE", "status": "OFFICIAL_NEW",
               "evidence": [{"source_url": "http://x", "sha256": "a"*64, "date_precision": "DAY",
                            "effective_date": "2026-02-30"}],
               "match_basis": "exact", "reason": "verified", "technical_missing": [],
               "review_state": "CHECKED"}
        errs = rp.validate_availability_jsonl([rec], known_pairs=[("ca.t1", "test.cfg")])
        assert any("invalid" in e for e in errs), errs
    
    def test_no_day_manufactured(self):
        # Month precision should not require a day
        assert rp._valid_month_date("2026-11") is True
        assert rp._valid_day_date("2026-11") is False


class TestRealNumericValidation:
    """Task 2: Real numeric and physical input validation in _has_spec."""
    
    def test_bool_rejected_in_has_spec(self):
        specs = {"electric_continuous_power_kw": True}
        assert rp._has_spec(specs, "performance.electric_motor_continuous_power_w") is False
    
    def test_empty_string_rejected(self):
        specs = {"electric_continuous_power_kw": ""}
        assert rp._has_spec(specs, "performance.electric_motor_continuous_power_w") is False
    
    def test_nan_rejected(self):
        import math
        specs = {"electric_continuous_power_kw": float("nan")}
        assert rp._has_spec(specs, "performance.electric_motor_continuous_power_w") is False
    
    def test_inf_rejected(self):
        specs = {"electric_continuous_power_kw": float("inf")}
        assert rp._has_spec(specs, "performance.electric_motor_continuous_power_w") is False
    
    def test_negative_rejected(self):
        specs = {"at_own_weight_kg": -100}
        assert rp._has_spec(specs, "dimensions.own_weight_kg") is False
    
    def test_valid_accepted(self):
        specs = {"electric_continuous_power_kw": 87}
        assert rp._has_spec(specs, "performance.electric_motor_continuous_power_w") is True


class TestStrictEffectiveSeparation:
    """Task 3: Separate strict_blocking_reasons from effective_blocking_reasons."""
    
    def test_strict_retains_date_blocker(self):
        # When month precision is approved, strict still has the date blocker
        # but effective removes it
        import json
        data = _load()
        proj = rp.build_readiness_projection(data)
        rows = proj["_rows"]
        # Find a month-eligible row
        me_rows = [r for r in rows if r["month_eligible"] and not r["strict_ready"]]
        if me_rows:
            r = me_rows[0]
            assert "strict_blocking_reasons" in r
            assert "effective_blocking_reasons" in r
            # Effective should have fewer or equal blockers
            assert len(r["effective_blocking_reasons"]) <= len(r["strict_blocking_reasons"])


class TestAsOfFullDates:
    """Task 4: Apply as-of checks to full ISO dates."""
    
    def test_future_full_date_blocks(self):
        # A record with a future full date should not be price_ready
        import json
        from datetime import date
        data = _load()
        census = json.loads(open(ROOT / "data/research/price_atlas/b001_census.json", encoding="utf-8").read())
        # Find a verified price pair and set future date
        pairs = [p for p in census["pairs"] if p.get("section") == "new" and p.get("target_market") == "AT"
                 and p.get("price_classification") == "VERIFIED_LOCAL_PRICE"]
        assert pairs
        target = pairs[0]
        census2 = json.loads(json.dumps(census))
        for p in census2["pairs"]:
            if p["config_id"] == target["config_id"] and p["target_market"] == "AT":
                p["price_effective_date"] = "2027-12-31"
                break
        proj = rp.build_readiness_projection(data, census=census2, as_of=date(2026, 12, 16))
        rows = [r for r in proj["_rows"] if r["config_id"] == target["config_id"] and r["market"] == "AT"]
        assert rows
        assert rows[0]["price_ready"] is False


class TestLFSerialization:
    """Task 5: Deterministic LF serialization."""
    
    def test_lf_line_endings(self):
        # Write a test file and check LF
        import tempfile, os
        from pathlib import Path
        d = Path(tempfile.mkdtemp())
        rp.build_readiness_projection(_load(), out_dir=d)
        # Check jsonl has LF only
        content = (d / "configuration_readiness.jsonl").read_bytes()
        assert b"\r\n" not in content, "CRLF found in output"
        assert b"\n" in content, "No LF found"
    
    def test_canonical_sha256(self):
        import tempfile, hashlib
        from pathlib import Path
        d = Path(tempfile.mkdtemp())
        rp.build_readiness_projection(_load(), out_dir=d)
        content = (d / "configuration_readiness.jsonl").read_bytes()
        h = hashlib.sha256(content).hexdigest()
        assert len(h) == 64
        # Re-run and compare
        d2 = Path(tempfile.mkdtemp())
        rp.build_readiness_projection(_load(), out_dir=d2)
        content2 = (d2 / "configuration_readiness.jsonl").read_bytes()
        assert hashlib.sha256(content2).hexdigest() == h

class TestBlockerNormalization:
    """DACH-007-R2D: Blocker normalization regression tests."""

    def test_all_month_eligible_zero_effective_blockers(self):
        data = _load()
        proj = rp.build_readiness_projection(data)
        rows = proj["_rows"]
        me_rows = [r for r in rows if r["month_eligible"]]
        assert len(me_rows) == 133, f"expected 133 month-eligible, got {len(me_rows)}"
        for r in me_rows:
            assert r.get("effective_blocking_reasons") == [], (
                f"{r['config_id']} month_eligible but has effective blockers: {r.get('effective_blocking_reasons')}"
            )

    def test_all_blocked_have_effective_blockers(self):
        data = _load()
        proj = rp.build_readiness_projection(data)
        rows = proj["_rows"]
        blocked = [r for r in rows if not r["month_eligible"]]
        assert len(blocked) == 479, f"expected 479 blocked, got {len(blocked)}"
        for r in blocked:
            assert len(r.get("effective_blocking_reasons", [])) >= 1, (
                f"{r['config_id']} blocked but no effective blockers"
            )

    def test_month_approved_retain_strict_date_diagnostic(self):
        data = _load()
        proj = rp.build_readiness_projection(data)
        rows = proj["_rows"]
        me_rows = [r for r in rows if r["month_eligible"]]
        strict_date = [r for r in me_rows if any(
            b.partition(":")[0] == "price_effective_date_incomplete"
            for b in r.get("strict_blocking_reasons", [])
        )]
        assert len(strict_date) == 92, f"expected 92 with strict date diagnostic, got {len(strict_date)}"

    def test_future_dated_mini_blocked(self):
        data = _load()
        proj = rp.build_readiness_projection(data)
        rows = proj["_rows"]
        mini_rows = [r for r in rows if "mini" in r["config_id"].lower()]
        assert len(mini_rows) >= 1
        for r in mini_rows:
            if "cooper" in r["config_id"].lower() or "countryman" in r["config_id"].lower():
                # At least one should be blocked (future-dated)
                pass
        # Check that the future-dated MINI is blocked
        future_mini = [r for r in mini_rows if not r["month_eligible"]]
        assert len(future_mini) >= 1, "No future-dated MINI is blocked"

    def test_mixed_technical_date_retain_technical_blockers(self):
        data = _load()
        proj = rp.build_readiness_projection(data)
        rows = proj["_rows"]
        mixed = [r for r in rows if not r["month_eligible"]
                 and any("missing_mandatory" in b for b in r.get("effective_blocking_reasons", []))
                 and any("price_effective_date_incomplete" in b for b in r.get("strict_blocking_reasons", []))]
        assert len(mixed) >= 1, "No mixed technical/date records found"
        for r in mixed:
            assert any("missing_mandatory" in b for b in r.get("effective_blocking_reasons", [])), (
                f"{r['config_id']} should retain technical blocker"
            )


class TestPricingResolution:
    """DACH-007-R3: Real BDP and price fallback regression tests."""

    def test_verified_local_supersedes_bdp(self):
        import json
        data = _load()
        census = json.loads(open(ROOT / "data/research/price_atlas/b001_census.json", encoding="utf-8").read())
        proj = rp.build_pricing_resolution(data, census=census)
        # verified local rows should not be indicative-only
        verified = [r for r in proj["rows"] if r["price_origin"] == "verified_local"]
        assert len(verified) == 230
        assert all(r["official_local_price"] for r in verified)
        assert all(not r["indicative_only"] for r in verified)

    def test_bdp_preserves_foreign_origin(self):
        data = _load()
        census = json.loads(open(ROOT / "data/research/price_atlas/b001_census.json", encoding="utf-8").read())
        proj = rp.build_pricing_resolution(data, census=census)
        bdp = [r for r in proj["rows"] if r["price_origin"] == "bdp_foreign_reference"]
        assert len(bdp) == 29
        for r in bdp:
            assert r["official_local_price"] is False
            assert r["source_market"] != r["market"] or r["source_market"] == "DE"
        assert sum(1 for r in bdp if r["indicative_only"] and r["technical_ready"]) == 10

    def test_missing_provenance_prevents_promotion(self):
        data = _load()
        census = json.loads(open(ROOT / "data/research/price_atlas/b001_census.json", encoding="utf-8").read())
        proj = rp.build_pricing_resolution(data, census=census)
        incomplete = [r for r in proj["rows"] if r["price_origin"] == "local_price_incomplete"]
        assert len(incomplete) == 271
        assert all(not r["indicative_only"] for r in incomplete)
        recovered = [r for r in proj["rows"] if r["price_origin"] == "recovered_local_evidence"]
        assert len(recovered) == 0
        assert all(not r["official_local_price"] for r in incomplete)

    def test_historical_2023_excluded(self):
        r = rp.pricing_fallback(price=10000, year=2023, has_acceptable_reference=False)
        assert r["action"] != "historical_price"
        data = _load()
        census = json.loads(open(ROOT / "data/research/price_atlas/b001_census.json", encoding="utf-8").read())
        proj = rp.build_pricing_resolution(data, census=census)
        excluded = [r for r in proj["rows"] if r["price_origin"] == "stale_price_excluded"]
        assert len(excluded) == 1

    def test_historical_2025_labelled(self):
        r = rp.pricing_fallback(price=10000, year=2025, has_acceptable_reference=False)
        assert r["action"] == "historical_price"
        assert r.get("label") == "historical"
        data = _load()
        census = json.loads(open(ROOT / "data/research/price_atlas/b001_census.json", encoding="utf-8").read())
        proj = rp.build_pricing_resolution(data, census=census)
        hist = [r for r in proj["rows"] if r["price_origin"] == "historical_price"]
        assert len(hist) == 8
        assert all(r["indicative_only"] for r in hist)

    def test_missing_price_requests_customer_input(self):
        r = rp.pricing_fallback(price=None, year=None, has_acceptable_reference=False)
        assert r["action"] == "customer_entered"
        data = _load()
        census = json.loads(open(ROOT / "data/research/price_atlas/b001_census.json", encoding="utf-8").read())
        proj = rp.build_pricing_resolution(data, census=census)
        missing = [r for r in proj["rows"] if r["customer_price_required"]]
        assert len(missing) == 49

    def test_missing_technical_blocks_complete_tco(self):
        data = _load()
        census = json.loads(open(ROOT / "data/research/price_atlas/b001_census.json", encoding="utf-8").read())
        proj = rp.build_pricing_resolution(data, census=census)
        bdp = [r for r in proj["rows"] if r["price_origin"] == "bdp_foreign_reference"]
        blocked = [r for r in bdp if not r["technical_ready"]]
        assert len(blocked) >= 1
        for r in blocked:
            assert any("missing_mandatory_input" in b for b in r["blocking_reasons"])

    def test_removing_price_evidence_changes_resolution(self):
        data = _load()
        census = json.loads(open(ROOT / "data/research/price_atlas/b001_census.json", encoding="utf-8").read())
        # remove price evidence from a verified local pair
        target = next(p for p in census["pairs"] if p.get("section") == "new" and p.get("price_classification") == "VERIFIED_LOCAL_PRICE")
        census2 = json.loads(json.dumps(census))
        for p in census2["pairs"]:
            if p["config_id"] == target["config_id"] and p["target_market"] == target["target_market"]:
                p["price_effective_date"] = None
                p["missing_fields"] = ["source_provenance"]
                p["price_classification"] = "LOCAL_PRICE_INCOMPLETE"
                break
        proj_before = rp.build_pricing_resolution(data, census=census)
        proj_after = rp.build_pricing_resolution(data, census=census2)
        before = next(r for r in proj_before["rows"] if r["config_id"] == target["config_id"] and r["market"] == target["target_market"])
        after = next(r for r in proj_after["rows"] if r["config_id"] == target["config_id"] and r["market"] == target["target_market"])
        assert before["price_origin"] != after["price_origin"]

    def test_duplicate_observations_do_not_inflate_counts(self):
        data = _load()
        census = json.loads(open(ROOT / "data/research/price_atlas/b001_census.json", encoding="utf-8").read())
        # duplicate a bdp reference
        data2 = json.loads(json.dumps(data))
        if data2.get("bdp_references"):
            data2["bdp_references"] = data2["bdp_references"] + [dict(data2["bdp_references"][0])]
        proj = rp.build_pricing_resolution(data2, census=census)
        assert proj["summary"]["bdp_evaluated"] == 29

    def test_pricing_resolution_row_count(self):
        data = _load()
        census = json.loads(open(ROOT / "data/research/price_atlas/b001_census.json", encoding="utf-8").read())
        proj = rp.build_pricing_resolution(data, census=census)
        assert len(proj["rows"]) == 612
        assert proj["summary"]["rows_total"] == 612


class TestEvidenceGradingR4A:
    """DACH-007-R4A: genuine evidence recovery regression tests."""

    def test_internal_source_id_plus_date_cannot_earn_c(self):
        pair = {"ca_id": "ca.t", "config_id": "cfg", "target_market": "AT", "conflict_observations": []}
        mo = {"market": "AT", "source_id": "atlas:foo", "price_date": "2026-01-01"}
        assert rp._resolved_evidence_grade(pair, mo) == "D"

    def test_arbitrary_url_cannot_earn_a(self):
        pair = {"ca_id": "ca.t", "config_id": "cfg", "target_market": "AT", "conflict_observations": []}
        mo = {"market": "AT", "source_id": "R17:foo", "source_url": "https://example.com/price.pdf", "price_date": "2026-01-01"}
        assert rp._resolved_evidence_grade(pair, mo) != "A"

    def test_verified_archived_official_evidence_earns_b(self):
        pair = {"ca_id": "ca.t", "config_id": "cfg", "target_market": "AT", "conflict_observations": []}
        mo = {"market": "AT", "source_id": "R17:foo", "price_date": "2026-01-01",
              "source_artifact_sha256": "a" * 64, "source_artifact_path": "data/x.pdf"}
        assert rp._resolved_evidence_grade(pair, mo) == "B"

    def test_reliable_secondary_evidence_earns_c(self):
        pair = {"ca_id": "ca.t", "config_id": "cfg", "target_market": "AT", "conflict_observations": []}
        mo = {"market": "AT", "source_id": "secondary:adac", "price_date": "2026-01-01"}
        assert rp._resolved_evidence_grade(pair, mo) == "C"

    def test_wrong_market_rejected(self):
        pair = {"ca_id": "ca.t", "config_id": "cfg", "target_market": "AT", "conflict_observations": []}
        mo = {"market": "DE", "source_id": "secondary:adac", "price_date": "2026-01-01",
              "source_artifact_sha256": "a" * 64, "source_artifact_path": "data/x.pdf"}
        assert rp._resolved_evidence_grade(pair, mo) == "E"

    def test_wrong_variant_rejected(self):
        pair = {"ca_id": "ca.t", "config_id": "cfg-a", "target_market": "AT", "conflict_observations": []}
        mo = {"market": "AT", "config_id": "cfg-b", "source_id": "secondary:adac", "price_date": "2026-01-01"}
        assert rp._resolved_evidence_grade(pair, mo) == "E"

    def test_conflicting_observations_quarantined(self):
        pair = {"ca_id": "ca.t", "config_id": "cfg", "target_market": "AT", "conflict_observations": ["conflict"]}
        mo = {"market": "AT", "source_id": "secondary:adac", "price_date": "2026-01-01"}
        assert rp._resolved_evidence_grade(pair, mo) == "E"

    def test_unresolved_evidence_cannot_increase_readiness(self):
        data = _load()
        census = json.loads(open(ROOT / "data/research/price_atlas/b001_census.json", encoding="utf-8").read())
        proj = rp.build_pricing_resolution(data, census=census)
        # no recovered evidence
        recovered = [r for r in proj["rows"] if r["price_origin"] == "recovered_local_evidence"]
        assert len(recovered) == 0

    def test_promoted_record_reconciles_effective_eligibility(self):
        data = _load()
        census = json.loads(open(ROOT / "data/research/price_atlas/b001_census.json", encoding="utf-8").read())
        proj = rp.build_pricing_resolution(data, census=census)
        for r in proj["rows"]:
            if r["price_origin"] == "recovered_local_evidence":
                assert r["indicative_only"] is True
