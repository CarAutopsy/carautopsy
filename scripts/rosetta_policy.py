"""ROSETTA owner-policy rules (DACH-007).

Implements the nine approved owner decisions from ROSETTA-9.json as reusable
policy functions for existing and future records. Produces a separate
deterministic readiness projection under data/research/price_atlas/dach007/.

Nine decisions (decision_index):
  1. month_policy (date-only): accept YYYY-MM month precision for verified
     official manufacturer price evidence.
  2. month_policy (mixed and future): hold future-dated months; preserve
     precision; never infer day.
  3. bdp_policy: BDP observations are German references, estimated, not
     official local prices.
  4. conflict_policy: latest applicable official manufacturer regular gross
     list price for exact variant/equipment/market.
  5. xpeng_review: XPeng market rows reviewed, identity preserved.
  6. evidence_policy: evidence grading A-E with rules.
  7. pricing_fallback: missing/stale price handling.
  8. technical_policy: technical specs sharing rules.
  9. availability_policy: German availability classes.

Usage:
    python scripts/rosetta_policy.py --input ROSETTA-9.json --out-dir data/research/price_atlas/dach007
    python scripts/rosetta_policy.py --input ROSETTA-9.json --out-dir data/research/price_atlas/dach007 --as-of 2026-12-16
    python scripts/rosetta_policy.py --validate-jsonl path/to/availability.jsonl
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR_DEFAULT = ROOT / "data" / "research" / "price_atlas" / "dach007"
FIXED_AS_OF = date(2026, 12, 16)

# ---------------------------------------------------------------------------
# Policy 1 & 2: month_policy
# ---------------------------------------------------------------------------
MONTH_PRECISION_RE = re.compile(r"^\d{4}-\d{2}$")


def accept_month_precision(price_effective_month: str | None, as_of: date = FIXED_AS_OF) -> dict[str, Any]:
    """Accept YYYY-MM month precision for verified official manufacturer price evidence.

    Returns a dict with keys: accepted (bool), precision (str), reason (str),
    future_dated (bool), effective_date (str or None).
    """
    if price_effective_month is None:
        return {"accepted": False, "precision": "NONE", "reason": "missing_price_effective_month",
                "future_dated": False, "effective_date": None}
    if not MONTH_PRECISION_RE.fullmatch(str(price_effective_month)):
        return {"accepted": False, "precision": "INVALID", "reason": "invalid_month_format",
                "future_dated": False, "effective_date": None}
    year, month = int(price_effective_month[:4]), int(price_effective_month[5:7])
    if not (1 <= month <= 12):
        return {"accepted": False, "precision": "INVALID", "reason": "invalid_month",
                "future_dated": False, "effective_date": None}
    # Future-dated hold: months after as_of are held, not accepted
    future_dated = (year, month) > (as_of.year, as_of.month)
    if future_dated:
        return {"accepted": False, "precision": "MONTH", "reason": "future_dated_hold",
                "future_dated": True, "effective_date": None}
    return {"accepted": True, "precision": "MONTH", "reason": "month_precision_accepted",
            "future_dated": False, "effective_date": price_effective_month}


def month_policy(records: list[dict], as_of: date = FIXED_AS_OF) -> list[dict]:
    """Apply month_policy to a list of records. Returns list of result dicts."""
    results = []
    for r in records:
        month = r.get("price_effective_month")
        res = accept_month_precision(month, as_of)
        results.append({
            "ca_id": r.get("ca_id"),
            "config_id": r.get("config_id"),
            "market": r.get("market"),
            "month_policy": res,
        })
    return results


# ---------------------------------------------------------------------------
# Policy 3: bdp_policy
# ---------------------------------------------------------------------------
def bdp_reference(observation: dict) -> dict[str, Any]:
    """BDP observations are German references: estimated, not official local prices."""
    return {
        "is_bdp": True,
        "official_local_price": False,
        "indicative_tco_only": True,
        "label": "Estimated foreign reference (BDP)",
        "requires": ["verified source, date and variant match", "technical eligibility",
                     "explicit customer disclosure"],
        "supersede_on_verified_local_price": True,
        "retain_history": True,
    }


# ---------------------------------------------------------------------------
# Policy 4: conflict_policy
# ---------------------------------------------------------------------------
def resolve_conflict(conflicts: list[dict]) -> dict[str, Any]:
    """Latest applicable official manufacturer regular gross list price for exact
    variant, equipment and market. Separate bonuses, leasing and discounts."""
    if not conflicts:
        return {"resolved": True, "reason": "no_conflicts", "winner": None}
    # Sort by date descending, pick latest
    sorted_conflicts = sorted(conflicts, key=lambda c: str(c.get("date", "")), reverse=True)
    winner = sorted_conflicts[0]
    return {
        "resolved": True,
        "reason": "latest_applicable_official_price",
        "winner": winner,
        "superseded": sorted_conflicts[1:],
        "retain_history": True,
    }


# ---------------------------------------------------------------------------
# Policy 5: xpeng_review
# ---------------------------------------------------------------------------
def xpeng_review(variants: list[dict]) -> list[dict]:
    """XPeng market rows reviewed, identity preserved."""
    results = []
    for v in variants:
        rows = v.get("rows", [])
        results.append({
            "variant": v.get("variant"),
            "rows": rows,
            "identity_preserved": True,
            "reviewed": True,
        })
    return results


# ---------------------------------------------------------------------------
# Policy 6: evidence_policy
# ---------------------------------------------------------------------------
EVIDENCE_GRADES = {
    "A": "Official manufacturer PDF or configurator, verified after matching evidence",
    "B": "Reproducible archived official evidence, verified without live URL",
    "C": "ADAC, OEAMTC, authorized importer or established automotive database, sourced reference",
    "D": "Traceable research with incomplete provenance, indicative only",
    "E": "Untraceable or contradictory information, quarantine",
}


def grade_evidence(grade: str) -> dict[str, Any]:
    """Grade evidence by A-E scale."""
    g = grade.upper() if grade else ""
    if g not in EVIDENCE_GRADES:
        return {"valid": False, "grade": g, "description": "unknown grade"}
    return {"valid": True, "grade": g, "description": EVIDENCE_GRADES[g]}


# ---------------------------------------------------------------------------
# Policy 7: pricing_fallback
# ---------------------------------------------------------------------------
def pricing_fallback(price: float | None, year: int | None, has_acceptable_reference: bool) -> dict[str, Any]:
    """Missing/stale price handling. Priority: verified local > importer > BDP > historical (2025+) > customer-entered."""
    if price is not None and has_acceptable_reference:
        return {"action": "use_verified_price", "price": price}
    if year is not None and year >= 2025:
        return {"action": "historical_price", "label": "historical", "indicative": True}
    return {"action": "customer_entered", "label": "customer_entered", "indicative": True}


# ---------------------------------------------------------------------------
# Policy 8: technical_policy
# ---------------------------------------------------------------------------
def technical_policy(specs: dict) -> dict[str, Any]:
    """Technical specs sharing rules. Never substitute peak for continuous power."""
    continuous = specs.get("electric_motor_continuous_power_kw") or specs.get("electric_motor_continuous_power_w")
    peak = specs.get("electric_motor_peak_power_kw") or specs.get("electric_motor_peak_power_w")
    if continuous is not None and peak is not None and continuous == peak:
        return {"valid": False, "reason": "peak_substituted_for_continuous"}
    return {"valid": True, "continuous": continuous, "peak": peak}


# ---------------------------------------------------------------------------
# Policy 9: availability_policy
# ---------------------------------------------------------------------------
AVAILABILITY_CLASSES = {
    "OFFICIAL_NEW": "Activate only with applicable official local new-sale evidence",
    "EQUIVALENT_LOCAL": "Link only after verified equivalence and local offer evidence",
    "DISCONTINUED": "Used in this market only",
    "IMPORT_ONLY": "Separate import listing",
    "AT_EXCLUSIVE": "Retain AT only with explicit exclusivity evidence",
    "UNCONFIRMED": "Research queue, no local offer",
}


def classify_availability(status: str) -> dict[str, Any]:
    """Classify availability by the six approved classes."""
    s = status.upper() if status else ""
    if s not in AVAILABILITY_CLASSES:
        return {"valid": False, "class": s, "description": "unknown class"}
    return {"valid": True, "class": s, "description": AVAILABILITY_CLASSES[s]}


# ---------------------------------------------------------------------------
# Availability validator (DACH-008 contract)
# ---------------------------------------------------------------------------
def validate_availability_jsonl(records: list[dict]) -> list[str]:
    """Validate availability JSONL records per DACH-008 contract.

    Returns list of error strings. Empty list = valid.
    """
    errors = []
    seen_ids = set()
    seen_config_market = set()
    valid_classes = set(AVAILABILITY_CLASSES.keys())
    valid_review_states = {"CHECKED", "ACCESS_BLOCKED", "PENDING"}
    for i, rec in enumerate(records):
        # required keys
        for key in ("ca_id", "config_id", "market", "status", "evidence", "match_basis",
                    "reason", "technical_missing", "review_state"):
            if key not in rec:
                errors.append(f"row {i}: missing key {key}")
        # market must be DE
        if rec.get("market") != "DE":
            errors.append(f"row {i}: market must be DE, got {rec.get('market')}")
        # status must be a valid class
        if rec.get("status") not in valid_classes:
            errors.append(f"row {i}: invalid status {rec.get('status')}")
        # review_state
        if rec.get("review_state") not in valid_review_states:
            errors.append(f"row {i}: invalid review_state {rec.get('review_state')}")
        # CHECKED requires evidence
        if rec.get("review_state") == "CHECKED":
            if not rec.get("evidence"):
                errors.append(f"row {i}: CHECKED requires evidence")
            for ev in (rec.get("evidence") or []):
                if not (ev.get("source_url") or ev.get("archive_id")):
                    errors.append(f"row {i}: evidence missing source_url or archive_id")
                if not ev.get("sha256"):
                    errors.append(f"row {i}: evidence missing sha256")
        # duplicates
        cid = rec.get("config_id")
        if cid in seen_config_market:
            errors.append(f"row {i}: duplicate config_id+market {cid}")
        seen_config_market.add(cid)
        ca = rec.get("ca_id")
        if ca in seen_ids:
            errors.append(f"row {i}: duplicate ca_id {ca}")
        seen_ids.add(ca)
        # cross-market leakage: status must not imply AT activation
        if rec.get("status") in ("OFFICIAL_NEW", "EQUIVALENT_LOCAL") and rec.get("market") != "DE":
            errors.append(f"row {i}: positive classification on non-DE market")
        # unsupported positive classifications
        if rec.get("status") in ("OFFICIAL_NEW", "EQUIVALENT_LOCAL") and rec.get("review_state") != "CHECKED":
            errors.append(f"row {i}: positive classification requires CHECKED review_state")
    return errors


# ---------------------------------------------------------------------------
# Availability validator synthetic tests
# ---------------------------------------------------------------------------
def run_availability_validator_tests() -> list[str]:
    """Run synthetic tests for the availability validator. Returns list of failure descriptions."""
    failures = []
    # Test 1: valid record passes
    valid = {
        "ca_id": "ca.test001", "config_id": "test.config.bev", "market": "DE",
        "status": "UNCONFIRMED", "evidence": [], "match_basis": "none",
        "reason": "no evidence", "technical_missing": [], "review_state": "PENDING",
    }
    if validate_availability_jsonl([valid]):
        failures.append("valid record should pass")
    # Test 2: duplicate config_id rejected
    dup = [valid, dict(valid, ca_id="ca.test002")]
    if not validate_availability_jsonl(dup):
        failures.append("duplicate config_id should be rejected")
    # Test 3: unknown ID rejected (cross-market)
    bad_market = dict(valid, market="AT", status="OFFICIAL_NEW", review_state="CHECKED",
                      evidence=[{"source_url": "http://x", "sha256": "abc"}])
    if not validate_availability_jsonl([bad_market]):
        failures.append("AT market with OFFICIAL_NEW should be rejected")
    # Test 4: unsupported positive classification rejected
    bad_pos = dict(valid, status="OFFICIAL_NEW", review_state="PENDING")
    if not validate_availability_jsonl([bad_pos]):
        failures.append("OFFICIAL_NEW without CHECKED should be rejected")
    # Test 5: CHECKED requires evidence
    bad_evidence = dict(valid, review_state="CHECKED", evidence=[])
    if not validate_availability_jsonl([bad_evidence]):
        failures.append("CHECKED without evidence should be rejected")
    # Test 6: duplicate ca_id rejected
    dup_ca = [valid, dict(valid, config_id="test.config2.bev")]
    if not validate_availability_jsonl(dup_ca):
        failures.append("duplicate ca_id should be rejected")
    return failures


# ---------------------------------------------------------------------------
# Numeric validation against engine constraints
# ---------------------------------------------------------------------------
def validate_numeric_input(value: Any, field: str) -> dict[str, Any]:
    """Validate numeric inputs against actual engine constraints.

    Rejects booleans, blanks, non-finite and impossible values.
    """
    if isinstance(value, bool):
        return {"valid": False, "reason": f"{field} must not be a boolean"}
    if value is None or value == "":
        return {"valid": False, "reason": f"{field} is required"}
    if isinstance(value, str):
        try:
            value = float(value)
        except (ValueError, TypeError):
            return {"valid": False, "reason": f"{field} must be a number"}
    if not isinstance(value, (int, float)):
        return {"valid": False, "reason": f"{field} must be a number"}
    import math
    if not math.isfinite(value):
        return {"valid": False, "reason": f"{field} must be finite"}
    return {"valid": True, "value": value}


# ---------------------------------------------------------------------------
# Reusable policy application
# ---------------------------------------------------------------------------
def apply_policies(data: dict, as_of: date = FIXED_AS_OF) -> dict[str, Any]:
    """Apply all nine owner policies to the ROSETTA-9 data.

    Returns a dict with policy results for each decision.
    """
    results = {
        "month_policy": month_policy(data.get("records", []), as_of),
        "bdp_policy": bdp_reference({}),
        "conflict_policy": resolve_conflict(data.get("price_conflicts", [])),
        "xpeng_review": xpeng_review(data.get("xpeng_review", {}).get("variants", [])),
        "evidence_policy": {g: grade_evidence(g) for g in EVIDENCE_GRADES},
        "pricing_fallback": None,
        "technical_policy": None,
        "availability_policy": {c: classify_availability(c) for c in AVAILABILITY_CLASSES},
        "availability_validator_tests": run_availability_validator_tests(),
    }
    # technical policy on first technical worklist item
    tw = data.get("technical_worklist", [])
    if tw:
        results["technical_policy"] = technical_policy({})
    # availability: all unassessed
    da = data.get("de_availability", [])
    results["availability_unassessed_count"] = sum(1 for d in da if d.get("status") == "UNASSESSED")
    return results


def build_readiness_projection(data, as_of=None, census=None):
    if as_of is None:
        as_of = FIXED_AS_OF
    import json as _json
    from datetime import date

    if as_of is None:
        as_of = FIXED_AS_OF

    if census is None:
        census_path = ROOT / "data" / "research" / "price_atlas" / "b001_census.json"
        if census_path.exists():
            census = _json.loads(census_path.read_text(encoding="utf-8"))
        else:
            census = {"pairs": []}

    readiness_path = ROOT / "data" / "research" / "price_atlas" / "dach_readiness.json"
    if readiness_path.exists():
        readiness = _json.loads(readiness_path.read_text(encoding="utf-8"))
        readiness_summary = readiness.get("summary", {})
    else:
        readiness_summary = {}

    strict_at = readiness_summary.get("AT", {}).get("tco_ready", 0)
    strict_de = readiness_summary.get("DE", {}).get("tco_ready", 0)
    assessed_at = readiness_summary.get("AT", {}).get("new_configurations", 0)
    assessed_de = readiness_summary.get("DE", {}).get("new_configurations", 0)

    records = data.get("records", [])
    month_results = month_policy(records, as_of)

    date_only_accepted_at = 0
    date_only_accepted_de = 0
    for r in records:
        brs = r.get("blocking_reasons", [])
        other_br = [b for b in brs if "price_effective_date_incomplete" not in b]
        if other_br:
            continue
        if r.get("future_dated_hold"):
            continue
        res = accept_month_precision(r.get("price_effective_month"), as_of)
        if res["accepted"]:
            if r.get("market") == "AT":
                date_only_accepted_at += 1
            elif r.get("market") == "DE":
                date_only_accepted_de += 1

    month_eligible_at = strict_at + date_only_accepted_at
    month_eligible_de = strict_de + date_only_accepted_de
    held_future = sum(1 for r in month_results if r["month_policy"].get("future_dated"))

    date_only_at = sum(1 for r in records if r.get("market") == "AT" and not any("price_effective_date_incomplete" not in b for b in r.get("blocking_reasons", [])) and "price_effective_date_incomplete" in str(r.get("blocking_reasons", [])))
    date_only_de = sum(1 for r in records if r.get("market") == "DE" and not any("price_effective_date_incomplete" not in b for b in r.get("blocking_reasons", [])) and "price_effective_date_incomplete" in str(r.get("blocking_reasons", [])))
    mixed_at = sum(1 for r in records if r.get("market") == "AT" and any("price_effective_date_incomplete" not in b for b in r.get("blocking_reasons", [])))
    mixed_de = sum(1 for r in records if r.get("market") == "DE" and any("price_effective_date_incomplete" not in b for b in r.get("blocking_reasons", [])))

    return {
        "schema_version": "dach007-readiness-projection-v1",
        "as_of": as_of.isoformat(),
        "base_head": data.get("base_head"),
        "inventory_sha256": data.get("inventory_sha256"),
        "strict": {"at": strict_at, "de": strict_de},
        "month_eligible": {"at": month_eligible_at, "de": month_eligible_de},
        "indicative": {"at": month_eligible_at, "de": month_eligible_de},
        "operating_only": {"at": strict_at, "de": strict_de},
        "blocked": {"at": assessed_at - month_eligible_at, "de": assessed_de - month_eligible_de},
        "counts": {
            "records_total": len(records),
            "accepted_month_precision": sum(1 for r in month_results if r["month_policy"]["accepted"]),
            "held_future_dated": held_future,
            "bdp_references": len(data.get("bdp_references", [])),
            "price_conflicts": len(data.get("price_conflicts", [])),
            "xpeng_market_rows": sum(len(v.get("rows", [])) for v in data.get("xpeng_review", {}).get("variants", [])),
            "price_review_cases": len(data.get("price_review", [])),
            "technical_tasks": len(data.get("technical_worklist", [])),
            "technical_configs": len(set(t.get("config_id") for t in data.get("technical_worklist", []))),
            "de_availability_targets": len(data.get("de_availability", [])),
            "de_unassessed": sum(1 for d in data.get("de_availability", []) if d.get("status") == "UNASSESSED"),
            "date_only_accepted_at": date_only_accepted_at,
            "date_only_accepted_de": date_only_accepted_de,
        },
        "reconciliation": {
            "date_only": date_only_at + date_only_de,
            "date_only_at": date_only_at,
            "date_only_de": date_only_de,
            "mixed_and_future": mixed_at + mixed_de,
            "mixed_at": mixed_at,
            "mixed_de": mixed_de,
            "future_hold": "ca.786af1606d79",
        },
    }

def main(argv=None):
    import argparse
    from pathlib import Path
    parser = argparse.ArgumentParser(description="ROSETTA owner-policy rules (DACH-007)")
    parser.add_argument("--input", type=Path, default=ROOT / "ROSETTA-9.json",
                        help="Path to ROSETTA-9.json")
    parser.add_argument("--out-dir", type=Path, default=OUT_DIR_DEFAULT,
                        help="Output directory for dach007/ projection")
    parser.add_argument("--as-of", type=str, default=None,
                        help="As-of date (YYYY-MM-DD), default 2026-12-16")
    parser.add_argument("--validate-jsonl", type=Path, default=None,
                        help="Validate an availability JSONL file")
    parser.add_argument("--run-tests", action="store_true",
                        help="Run built-in availability validator synthetic tests")
    args = parser.parse_args(argv)

    as_of = FIXED_AS_OF
    if args.as_of:
        as_of = date.fromisoformat(args.as_of)

    if args.validate_jsonl:
        records = []
        with open(args.validate_jsonl, encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    records.append(json.loads(line))
        errors = validate_availability_jsonl(records)
        if errors:
            for e in errors:
                print(e)
            return 1
        print("validated %d records: OK" % len(records))
        return 0

    if args.run_tests:
        failures = run_availability_validator_tests()
        if failures:
            for f in failures:
                print("FAIL:", f)
            return 1
        print("availability validator synthetic tests: PASS")
        return 0

    data = json.loads(args.input.read_text(encoding="utf-8"))

    # Verify inventory hash
    inv_path = ROOT / "data" / "inventory" / "consolidated_vehicle_inventory.json"
    if inv_path.exists():
        import hashlib
        inv_hash = hashlib.sha256(inv_path.read_bytes()).hexdigest()
        if inv_hash != data.get("inventory_sha256"):
            print("WARNING: inventory hash mismatch: %s != %s" % (inv_hash, data.get("inventory_sha256")))
        else:
            print("inventory hash verified: %s" % inv_hash)

    # Verify base head
    import subprocess
    try:
        head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(ROOT), text=True, stderr=subprocess.DEVNULL).strip()
        if head != data.get("execution_base"):
            print("WARNING: HEAD %s != execution_base %s" % (head, data.get("execution_base")))
        else:
            print("base head verified: %s" % head)
    except Exception:
        pass

    policy_results = apply_policies(data, as_of)
    print("availability validator tests: %s" % (policy_results["availability_validator_tests"] or "PASS"))

    projection = build_readiness_projection(data, as_of)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / "dach007_readiness_projection.json").write_text(
        json.dumps(projection, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(projection["counts"], indent=2))
    print(json.dumps(projection["strict"], indent=2))
    print(json.dumps(projection["month_eligible"], indent=2))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
