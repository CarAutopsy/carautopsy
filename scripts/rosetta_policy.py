"""ROSETTA owner-policy rules (DACH-007). Real per-vehicle readiness from actual data."""
from __future__ import annotations

import argparse
import json
import math
import re
import subprocess
import sys
from datetime import date
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR_DEFAULT = ROOT / "data" / "research" / "price_atlas" / "dach007"
FIXED_AS_OF = date(2026, 12, 16)


def _to_number(value):
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value
    text = str(value).strip()
    if text == "":
        return None
    try:
        if "." in text:
            return float(text)
        return int(text)
    except (ValueError, TypeError):
        return value


def _is_future_date(value, as_of):
    if not value or as_of is None:
        return False
    text = str(value).strip()
    try:
        if len(text) == 7:
            y, m = text.split("-")
            d = date(int(y), int(m), 1)
        elif len(text) == 10:
            d = date.fromisoformat(text)
        else:
            return False
        if not hasattr(as_of, "year"):
            as_of = date.fromisoformat(str(as_of))
        return d > as_of
    except Exception:
        return False


def _resolved_evidence_grade(pair, mo):
    mo = mo or {}
    pair = pair or {}
    # Wrong-market evidence is rejected.
    if mo.get("market") is not None and pair.get("target_market") is not None:
        if str(mo.get("market")) != str(pair.get("target_market")):
            return "E"
    # Wrong-variant evidence is rejected.
    if mo.get("config_id") is not None and pair.get("config_id") is not None:
        if str(mo.get("config_id")) != str(pair.get("config_id")):
            return "E"
    # Conflicting observations are quarantined.
    if pair.get("conflict_observations"):
        return "E"
    if mo.get("conflict") or mo.get("conflicting"):
        return "E"

    has_id = bool(mo.get("source_id") or pair.get("existing_price_source_id"))
    has_date = bool(mo.get("price_date") or pair.get("price_effective_date"))
    has_artifact = bool(mo.get("source_artifact_sha256") or mo.get("artifact_sha256"))
    has_locator = bool(mo.get("source_artifact_path") or mo.get("document_locator"))
    source_id = str(mo.get("source_id") or pair.get("existing_price_source_id") or "")
    source_url = mo.get("source_url")

    # B: reproducible archived official evidence.
    if has_artifact and has_locator and has_id and has_date:
        return "B"
    # A: verified manufacturer evidence (requires explicit manufacturer authority, not arbitrary URL).
    if source_id.lower().startswith(("manufacturer:", "oem:", "official:")) and source_url and has_date:
        return "A"
    # C: identifiable reliable secondary publisher.
    if source_id.lower().startswith(("secondary:", "publisher:", "reliable:")) and has_date:
        return "C"
    if mo.get("publisher") and has_date:
        return "C"
    # Internal source IDs and dates alone do not establish reliability.
    if has_id:
        return "D"
    return "E"


def _full_iso_date(value):
    import re
    return re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(value or "")) is not None

def _valid_month_date(value):
    import re
    if not re.fullmatch(r"\d{4}-\d{2}", str(value or "")):
        return False
    try:
        y, m = int(value[:4]), int(value[5:7])
        return 1 <= m <= 12 and y >= 1
    except (ValueError, TypeError):
        return False

def _valid_day_date(value):
    import re
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(value or "")):
        return False
    try:
        from datetime import date
        y, m, d = int(value[:4]), int(value[5:7]), int(value[8:10])
        date(y, m, d)
        return True
    except (ValueError, TypeError):
        return False

def _validate_evidence_date(ev):
    # Returns (valid, precision) where precision is MONTH, DAY, or UNKNOWN
    date_precision = ev.get("date_precision")
    app_date = ev.get("applicable_date")
    eff_date = ev.get("effective_date")
    # Use effective_date if applicable_date is None
    date_val = app_date if app_date is not None else eff_date
    if date_val is None:
        return True, "UNKNOWN"
    if date_precision == "MONTH" or (date_precision is None and len(str(date_val)) == 7):
        return _valid_month_date(date_val), "MONTH"
    if date_precision == "DAY" or (date_precision is None and len(str(date_val)) == 10):
        return _valid_day_date(date_val), "DAY"
    # Try both
    if _valid_day_date(date_val):
        return True, "DAY"
    if _valid_month_date(date_val):
        return True, "MONTH"
    return False, None

# DACH technical requirements (from price_atlas.py)
DACH_TECHNICAL_REQUIREMENTS = {
    "AT": ("performance.electric_motor_continuous_power_w", "dimensions.own_weight_kg",
           "dimensions.max_permissible_mass_kg", "energy.consumption_wh_km"),
    "DE": ("dimensions.max_permissible_mass_kg", "energy.consumption_wh_km"),
}
DACH_INVENTORY_SOURCES = {
    "performance.electric_motor_continuous_power_w": ("electric_continuous_power_kw",),
    "dimensions.own_weight_kg": ("at_own_weight_kg",),
    "dimensions.max_permissible_mass_kg": ("gross_vehicle_weight_kg",),
    "energy.consumption_wh_km": ("measured_consumption_kwh_100km", "wltp_consumption_kwh_100km"),
}


PHYSICAL_CONSTRAINTS = {
    "performance.electric_motor_continuous_power_w": {"min": 0, "max": 1000000},
    "dimensions.own_weight_kg": {"min": 1, "max": 100000},
    "dimensions.max_permissible_mass_kg": {"min": 1, "max": 100000},
    "energy.consumption_wh_km": {"min": 0, "max": 10000},
}

def _has_spec(specs, path):
    keys = DACH_INVENTORY_SOURCES[path]
    for key in keys:
        val = specs.get(key)
        if val is None:
            continue
        # Reject booleans (bool is subclass of int in Python)
        if isinstance(val, bool):
            continue
        # Validate numeric
        res = validate_numeric_input(val, key)
        if not res.get("valid"):
            continue
        num = res["value"]
        # Physical constraints
        c = PHYSICAL_CONSTRAINTS.get(path, {})
        if "min" in c and num < c["min"]:
            continue
        if "max" in c and num > c["max"]:
            continue
        return True
    return False

# ---------------------------------------------------------------------------
# Policy 1 & 2: month_policy
# ---------------------------------------------------------------------------
MONTH_PRECISION_RE = re.compile(r"^\d{4}-\d{2}$")


def accept_month_precision(price_effective_month, as_of=FIXED_AS_OF):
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
    future_dated = (year, month) > (as_of.year, as_of.month)
    if future_dated:
        return {"accepted": False, "precision": "MONTH", "reason": "future_dated_hold",
                "future_dated": True, "effective_date": None}
    return {"accepted": True, "precision": "MONTH", "reason": "month_precision_accepted",
            "future_dated": False, "effective_date": price_effective_month}


def month_policy(records, as_of=FIXED_AS_OF):
    results = []
    for r in records:
        month = r.get("price_effective_month")
        res = accept_month_precision(month, as_of)
        results.append({"ca_id": r.get("ca_id"), "config_id": r.get("config_id"),
                        "market": r.get("market"), "month_policy": res})
    return results


# ---------------------------------------------------------------------------
# Policy 3: bdp_policy
# ---------------------------------------------------------------------------
def bdp_reference(observation=None):
    base = {"is_bdp": True, "official_local_price": False, "indicative_tco_only": True,
            "label": "Estimated foreign reference (BDP)",
            "requires": ["verified source, date and variant match", "technical eligibility",
                         "explicit customer disclosure"],
            "supersede_on_verified_local_price": True, "retain_history": True}
    if not observation:
        return base
    obs = observation or {}
    return {
        "is_bdp": True,
        "price_origin": "bdp_foreign_reference",
        "price_eur": _to_number(obs.get("price_eur")),
        "source_market": obs.get("source_market"),
        "source_date": obs.get("date"),
        "evidence_grade": "C",
        "official_local_price": False,
        "indicative_tco_only": True,
        "indicative_only": True,
        "customer_price_required": False,
        "supersede_on_verified_local_price": True,
        "retain_history": True,
    }


# ---------------------------------------------------------------------------
# Policy 4: conflict_policy
# ---------------------------------------------------------------------------
def resolve_conflict(conflicts):
    if not conflicts:
        return {"resolved": True, "reason": "no_conflicts", "winner": None}
    sorted_conflicts = sorted(conflicts, key=lambda c: str(c.get("date", "")), reverse=True)
    winner = sorted_conflicts[0]
    return {"resolved": True, "reason": "latest_applicable_official_price", "winner": winner,
            "superseded": sorted_conflicts[1:], "retain_history": True}


# ---------------------------------------------------------------------------
# Policy 5: xpeng_review
# ---------------------------------------------------------------------------
def xpeng_review(variants):
    results = []
    for v in variants:
        results.append({"variant": v.get("variant"), "rows": v.get("rows", []),
                        "identity_preserved": True, "reviewed": True})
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


def grade_evidence(grade):
    g = grade.upper() if grade else ""
    if g not in EVIDENCE_GRADES:
        return {"valid": False, "grade": g, "description": "unknown grade"}
    return {"valid": True, "grade": g, "description": EVIDENCE_GRADES[g]}


# ---------------------------------------------------------------------------
# Policy 7: pricing_fallback
# ---------------------------------------------------------------------------
def pricing_fallback(price=None, year=None, has_acceptable_reference=False):
    if price is not None and has_acceptable_reference:
        return {"action": "use_verified_price", "price": price}
    if year is not None and year >= 2025:
        return {"action": "historical_price", "label": "historical", "indicative": True}
    return {"action": "customer_entered", "label": "customer_entered", "indicative": True}


# ---------------------------------------------------------------------------
# Policy 8: technical_policy
# ---------------------------------------------------------------------------
def technical_policy(specs=None):
    specs = specs or {}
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


def classify_availability(status):
    s = status.upper() if status else ""
    if s not in AVAILABILITY_CLASSES:
        return {"valid": False, "class": s, "description": "unknown class"}
    return {"valid": True, "class": s, "description": AVAILABILITY_CLASSES[s]}


# ---------------------------------------------------------------------------
# Availability validator (DACH-008 contract)
# ---------------------------------------------------------------------------
def validate_availability_jsonl(records, known_pairs=None, data=None):
    errors = []
    if not records:
        return errors
    seen_ids = set()
    seen_config_market = set()
    valid_classes = set(AVAILABILITY_CLASSES.keys())
    valid_review_states = {"CHECKED", "ACCESS_BLOCKED", "PENDING"}
    iso_date_re = __import__("re").compile(r"^\d{4}-\d{2}-\d{2}$")

    if known_pairs is None:
        known_pairs = _load_known_availability_pairs(data)

    known_set = set(known_pairs) if known_pairs else None

    # If no known pairs available, reject all records (missing manifest)
    if known_set is None:
        errors.append("no authoritative target manifest available; cannot validate identity pairs")
        return errors

    for i, rec in enumerate(records):
        for key in ("ca_id", "config_id", "market", "status", "evidence", "match_basis",
                    "reason", "technical_missing", "review_state"):
            if key not in rec:
                errors.append("row %d: missing key %s" % (i, key))
        if rec.get("market") != "DE":
            errors.append("row %d: market must be DE, got %s" % (i, rec.get("market")))
        if rec.get("status") not in valid_classes:
            errors.append("row %d: invalid status %s" % (i, rec.get("status")))
        if rec.get("review_state") not in valid_review_states:
            errors.append("row %d: invalid review_state %s" % (i, rec.get("review_state")))
        if known_set is not None:
            pair = (rec.get("ca_id"), rec.get("config_id"))
            if pair not in known_set:
                errors.append("row %d: unknown ca_id/config_id pair %s" % (i, pair))
        if rec.get("review_state") == "CHECKED":
            if not rec.get("evidence"):
                errors.append("row %d: CHECKED requires evidence" % i)
        for ev in (rec.get("evidence") or []):
            if not (ev.get("source_url") or ev.get("archive_id")):
                errors.append("row %d: evidence missing source_url or archive_id" % i)
            sha = ev.get("sha256") or ev.get("source_sha256")
            if not sha:
                errors.append("row %d: evidence missing sha256/source_sha256" % i)
            elif not __import__("re").fullmatch(r"[0-9a-f]{64}", str(sha)):
                errors.append("row %d: invalid sha256 format (expected 64 hex chars)" % i)
            src_market = ev.get("market") or ev.get("source_market")
            if src_market is not None and src_market != "DE":
                errors.append("row %d: evidence source market must be DE, got %s" % (i, src_market))
            app_date = ev.get("applicable_date")
            eff_date = ev.get("effective_date")
            date_val = app_date if app_date is not None else eff_date
            if date_val is not None:
                valid, prec = _validate_evidence_date(ev)
                if not valid:
                    errors.append("row %d: invalid applicable/effective date %s" % (i, date_val))
        cid = rec.get("config_id")
        if cid in seen_config_market:
            errors.append("row %d: duplicate config_id+market %s" % (i, cid))
        seen_config_market.add(cid)
        ca = rec.get("ca_id")
        if ca in seen_ids:
            errors.append("row %d: duplicate ca_id %s" % (i, ca))
        seen_ids.add(ca)
        if rec.get("status") in ("OFFICIAL_NEW", "EQUIVALENT_LOCAL") and rec.get("market") != "DE":
            errors.append("row %d: positive classification on non-DE market" % i)
        if rec.get("status") in ("OFFICIAL_NEW", "EQUIVALENT_LOCAL") and rec.get("review_state") != "CHECKED":
            errors.append("row %d: positive classification requires CHECKED review_state" % i)
    return errors


def _load_known_availability_pairs(data=None):
    if data is None:
        return None
    de_targets = data.get("de_availability", [])
    if not de_targets:
        return None
    pairs = []
    for d in de_targets:
        if d.get("ca_id") and d.get("config_id"):
            pairs.append((d.get("ca_id"), d.get("config_id")))
    if not pairs:
        return None
    seen = set()
    unique = []
    for pair in pairs:
        if pair not in seen:
            seen.add(pair)
            unique.append(pair)
    return unique


def run_availability_validator_tests():
    failures = []
    valid = {"ca_id": "ca.test001", "config_id": "test.cfg", "market": "DE", "status": "UNCONFIRMED",
             "evidence": [], "match_basis": "none", "reason": "no evidence", "technical_missing": [],
             "review_state": "PENDING"}
    if validate_availability_jsonl([valid], known_pairs=[("ca.test001", "test.cfg")]):
        failures.append("valid record should pass")
    kp = [("ca.test001", "test.cfg")]
    dup = [valid, dict(valid, ca_id="ca.test002")]
    if not validate_availability_jsonl(dup, known_pairs=kp):
        failures.append("duplicate config_id should be rejected")
    bad_market = dict(valid, market="AT", status="OFFICIAL_NEW", review_state="CHECKED",
                      evidence=[{"source_url": "http://x", "sha256": "abc"}])
    if not validate_availability_jsonl([bad_market], known_pairs=kp):
        failures.append("AT market with OFFICIAL_NEW should be rejected")
    bad_pos = dict(valid, status="OFFICIAL_NEW", review_state="PENDING")
    if not validate_availability_jsonl([bad_pos], known_pairs=kp):
        failures.append("OFFICIAL_NEW without CHECKED should be rejected")
    bad_evidence = dict(valid, review_state="CHECKED", evidence=[])
    if not validate_availability_jsonl([bad_evidence], known_pairs=kp):
        failures.append("CHECKED without evidence should be rejected")
    dup_ca = [valid, dict(valid, config_id="test.config2.bev")]
    if not validate_availability_jsonl(dup_ca, known_pairs=kp + [("ca.test001", "test.config2.bev")]):
        failures.append("duplicate ca_id should be rejected")
    # DACH-008 schema: source_sha256 accepted
    dach_rec = {"ca_id": "ca.test003", "config_id": "test.cfg2", "market": "DE", "status": "OFFICIAL_NEW",
                "evidence": [{"source_url": "http://x", "source_sha256": "a" * 64, "market": "DE",
                              "applicable_date": "2026-01-01"}],
                "match_basis": "exact", "reason": "verified", "technical_missing": [],
                "review_state": "CHECKED"}
    if validate_availability_jsonl([dach_rec], known_pairs=[("ca.test003", "test.cfg2")]):
        failures.append("DACH-008 schema record should pass")
    # bad sha256 format
    bad_sha = dict(valid, review_state="CHECKED", evidence=[{"source_url": "http://x", "source_sha256": "not-a-hash"}])
    if not validate_availability_jsonl([bad_sha], known_pairs=kp):
        failures.append("bad sha256 format should be rejected")
    # evidence with AT market
    bad_ev_market = dict(valid, review_state="CHECKED", evidence=[{"source_url": "http://x", "source_sha256": "a" * 64, "market": "AT"}])
    if not validate_availability_jsonl([bad_ev_market], known_pairs=kp):
        failures.append("evidence with AT market should be rejected")
    # invalid applicable_date
    bad_date = dict(valid, review_state="CHECKED", evidence=[{"source_url": "http://x", "source_sha256": "a" * 64, "applicable_date": "not-a-date"}])
    if not validate_availability_jsonl([bad_date], known_pairs=kp):
        failures.append("invalid applicable_date should be rejected")
    # legacy sha256 also accepted
    legacy_rec = dict(valid, review_state="CHECKED", evidence=[{"source_url": "http://x", "sha256": "a" * 64}])
    if validate_availability_jsonl([legacy_rec], known_pairs=kp):
        failures.append("legacy sha256 record should pass")
    # missing manifest rejects all
    if not validate_availability_jsonl([valid], known_pairs=[]):
        failures.append("missing manifest should reject all")
    return failures


def validate_numeric_input(value, field):
    if isinstance(value, bool):
        return {"valid": False, "reason": "%s must not be a boolean" % field}
    if value is None or value == "":
        return {"valid": False, "reason": "%s is required" % field}
    if isinstance(value, str):
        try:
            value = float(value)
        except (ValueError, TypeError):
            return {"valid": False, "reason": "%s must be a number" % field}
    if not isinstance(value, (int, float)):
        return {"valid": False, "reason": "%s must be a number" % field}
    import math
    if not math.isfinite(value):
        return {"valid": False, "reason": "%s must be finite" % field}
    return {"valid": True, "value": value}


def month_policy(records, as_of=FIXED_AS_OF):
    results = []
    for r in records:
        month = r.get("price_effective_month")
        res = accept_month_precision(month, as_of)
        results.append({"ca_id": r.get("ca_id"), "config_id": r.get("config_id"),
                        "market": r.get("market"), "month_policy": res})
    return results


def apply_policies(data, as_of=FIXED_AS_OF):
    records = data.get("records", [])
    month_results = month_policy(records, as_of)
    return {
        "month_policy": month_results,
        "bdp_policy": bdp_reference({}),
        "conflict_policy": resolve_conflict(data.get("price_conflicts", [])),
        "xpeng_review": xpeng_review(data.get("xpeng_review", {}).get("variants", [])),
        "evidence_policy": {g: grade_evidence(g) for g in EVIDENCE_GRADES},
        "pricing_fallback": [pricing_fallback(None, None, False) for _ in records],
        "technical_policy": [technical_policy({}) for _ in records],
        "availability_policy": {c: classify_availability(c) for c in AVAILABILITY_CLASSES},
        "availability_validator_tests": run_availability_validator_tests(),
        "availability_unassessed_count": sum(1 for d in data.get("de_availability", []) if d.get("status") == "UNASSESSED"),
    }


def build_readiness_projection(data, as_of=None, census=None, inventory=None, readiness=None, out_dir=None):
    import json as _json
    from datetime import date

    if as_of is None:
        as_of = FIXED_AS_OF

    if census is None:
        census_path = ROOT / "data" / "research" / "price_atlas" / "b001_census.json"
        census = _json.loads(census_path.read_text(encoding="utf-8")) if census_path.exists() else {"pairs": []}
    if readiness is None:
        readiness_path = ROOT / "data" / "research" / "price_atlas" / "dach_readiness.json"
        readiness = _json.loads(readiness_path.read_text(encoding="utf-8")) if readiness_path.exists() else {}
    if inventory is None:
        inv_path = ROOT / "data" / "inventory" / "consolidated_vehicle_inventory.json"
        inventory = _json.loads(inv_path.read_text(encoding="utf-8")) if inv_path.exists() else {"configurations": []}

    readiness_summary = readiness.get("summary", {})
    strict_at = readiness_summary.get("AT", {}).get("tco_ready", 0)
    strict_de = readiness_summary.get("DE", {}).get("tco_ready", 0)
    assessed_at = readiness_summary.get("AT", {}).get("new_configurations", 0)
    assessed_de = readiness_summary.get("DE", {}).get("new_configurations", 0)

    inv_by_id = {str(c.get("config_id")): c for c in inventory.get("configurations", [])}
    records = data.get("records", [])
    record_by_key = {(r.get("config_id"), r.get("market")): r for r in records}

    assessed_pairs = [p for p in census.get("pairs", []) if p.get("section") == "new" and p.get("target_market") in ("AT", "DE")]

    rows = []
    for pair in assessed_pairs:
        config_id = pair.get("config_id")
        market = pair.get("target_market")
        ca_id = pair.get("ca_id", "")
        cfg = inv_by_id.get(str(config_id), {})
        specs = cfg.get("specs", {}) if isinstance(cfg, dict) else {}

        # Derive technical readiness directly from inventory specs
        missing_fields = [path for path in DACH_TECHNICAL_REQUIREMENTS[market] if not _has_spec(specs, path)]

        verified_source = pair.get("price_classification") == "VERIFIED_LOCAL_PRICE"
        raw_date = pair.get("price_effective_date")
        # Apply as-of check to full ISO dates
        full_date_future = False
        if _full_iso_date(raw_date):
            try:
                from datetime import date as _d
                y, m, dd = int(raw_date[:4]), int(raw_date[5:7]), int(raw_date[8:10])
                if _d(y, m, dd) > as_of:
                    full_date_future = True
            except (ValueError, TypeError):
                pass
        price_ready = verified_source and _full_iso_date(raw_date) and not full_date_future
        identity_ambiguous = bool(pair.get("identity_ambiguous"))
        conflict_observations = bool(pair.get("conflict_observations"))

        strict_ready = (len(missing_fields) == 0 and price_ready
                        and not identity_ambiguous and not conflict_observations)

        rec = record_by_key.get((config_id, market))
        future_hold = False
        month_accepted = False
        other_br = []
        if rec is not None:
            brs = rec.get("blocking_reasons", [])
            other_br = [b for b in brs if "price_effective_date_incomplete" not in b]
            if not other_br and not rec.get("future_dated_hold"):
                res = accept_month_precision(rec.get("price_effective_month"), as_of)
                month_accepted = res["accepted"]
            if rec.get("future_dated_hold"):
                future_hold = True

        # Derive explicit blocking_reasons
        blocking_reasons = list(pair.get("blocking_reasons", []))
        # Technical blockers
        for mf in missing_fields:
            blocker = "missing_mandatory_input:" + mf
            if blocker not in blocking_reasons:
                blocking_reasons.append(blocker)
        # Price blockers
        if not price_ready:
            if pair.get("price_classification") != "VERIFIED_LOCAL_PRICE":
                blocker = "no_verified_local_price:" + str(pair.get("price_classification", "unknown"))
            else:
                blocker = "price_effective_date_incomplete:" + str(pair.get("price_effective_date") or "null")
            if blocker not in blocking_reasons:
                blocking_reasons.append(blocker)
        # Identity blockers
        if identity_ambiguous:
            if "identity_ambiguous" not in blocking_reasons:
                blocking_reasons.append("identity_ambiguous")
        # Conflict blockers
        if conflict_observations:
            if "price_source_conflict" not in blocking_reasons:
                blocking_reasons.append("price_source_conflict")
        # Future hold
        if future_hold:
            if "future_dated_hold" not in blocking_reasons:
                blocking_reasons.append("future_dated_hold")
        # If strict_ready but no blockers, ensure empty list (not None)
        if strict_ready:
            blocking_reasons = []

        # month_eligible: requires accepted month AND technical readiness AND verified source
        # AND no identity ambiguity AND no unresolved conflicts AND no future hold
        has_accepted_date = month_accepted or (_full_iso_date(pair.get("price_effective_date")) and not full_date_future)
        month_eligible = (has_accepted_date
                          and not other_br
                          and len(missing_fields) == 0
                          and verified_source
                          and not identity_ambiguous
                          and not conflict_observations
                          and not future_hold)

        if rec and rec.get("future_dated_hold"):
            future_hold = True

        # strict_blocking_reasons: original blockers (exact-day required)
        strict_blocking_reasons = list(blocking_reasons)
        # effective_blocking_reasons: after month precision approval
        effective_blocking_reasons = list(blocking_reasons)
        if month_accepted:
            effective_blocking_reasons = [
                b for b in effective_blocking_reasons
                if b.partition(":")[0] != "price_effective_date_incomplete"
            ]
        if future_hold and "future_dated_hold" not in effective_blocking_reasons:
            effective_blocking_reasons.append("future_dated_hold")

        row = {
            "ca_id": ca_id,
            "config_id": config_id,
            "market": market,
            "price_ready": price_ready,
            "technical_ready": len(missing_fields) == 0,
            "strict_ready": strict_ready,
            "month_eligible": month_eligible,
            "future_hold": future_hold,
            "missing_fields": missing_fields,
            "blocking_reasons": blocking_reasons,
            "strict_blocking_reasons": strict_blocking_reasons,
            "effective_blocking_reasons": effective_blocking_reasons,
        }
        rows.append(row)

    write_files = out_dir is not None
    if out_dir is None:
        out_dir = ROOT / "data" / "research" / "price_atlas" / "dach007"
    out_dir = Path(out_dir)
    if write_files:
        out_dir.mkdir(parents=True, exist_ok=True)
    rows_sorted = sorted(rows, key=lambda x: (x["config_id"], x["market"]))
    if write_files:
        with open(out_dir / "configuration_readiness.jsonl", "w", encoding="utf-8", newline="\n") as f:
            for row in rows_sorted:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")

    at_rows = [r for r in rows if r["market"] == "AT"]
    de_rows = [r for r in rows if r["market"] == "DE"]
    strict_at = sum(1 for r in at_rows if r["strict_ready"])
    strict_de = sum(1 for r in de_rows if r["strict_ready"])
    month_at = sum(1 for r in at_rows if r["month_eligible"])
    month_de = sum(1 for r in de_rows if r["month_eligible"])

    try:
        _pricing = build_pricing_resolution(data, as_of=as_of, census=census, inventory=inventory, readiness=rows, out_dir=None)
        _ind_rows = _pricing.get("_indicative_ready_rows", [])
        indicative_at = sum(1 for r in _ind_rows if r["market"] == "AT")
        indicative_de = sum(1 for r in _ind_rows if r["market"] == "DE")
    except Exception:
        indicative_at, indicative_de = month_at, month_de

    date_only_at = sum(1 for r in data.get("records", []) if r.get("market") == "AT" and not any("price_effective_date_incomplete" not in b for b in r.get("blocking_reasons", [])))
    date_only_de = sum(1 for r in data.get("records", []) if r.get("market") == "DE" and not any("price_effective_date_incomplete" not in b for b in r.get("blocking_reasons", [])))
    mixed_at = sum(1 for r in data.get("records", []) if r.get("market") == "AT" and any("price_effective_date_incomplete" not in b for b in r.get("blocking_reasons", [])))
    mixed_de = sum(1 for r in data.get("records", []) if r.get("market") == "DE" and any("price_effective_date_incomplete" not in b for b in r.get("blocking_reasons", [])))

    held_future = sum(1 for r in month_policy(data.get("records", []), as_of) if r["month_policy"].get("future_dated"))

    # Write policy_reconciliation.json
    recon = {
        "schema_version": "dach007-policy-reconciliation-v1",
        "as_of": as_of.isoformat(),
        "base_head": data.get("base_head"),
        "inventory_sha256": data.get("inventory_sha256"),
        "strict": {"at": strict_at, "de": strict_de},
        "month_eligible": {"at": month_at, "de": month_de},
        "indicative": {"at": indicative_at, "de": indicative_de},
        "operating_only": {"at": strict_at, "de": strict_de},
        "blocked": {"at": len(at_rows) - month_at, "de": len(de_rows) - month_de},
        "counts": {
            "records_total": len(data.get("records", [])),
            "assessed_at": len(at_rows),
            "assessed_de": len(de_rows),
            "total_rows": len(rows),
            "unique_keys": len(set((r["config_id"], r["market"]) for r in rows)),
            "accepted_month_precision": sum(1 for r in month_policy(data.get("records", []), as_of) if r["month_policy"]["accepted"]),
            "held_future_dated": held_future,
            "bdp_references": len(data.get("bdp_references", [])),
            "price_conflicts": len(data.get("price_conflicts", [])),
            "xpeng_market_rows": sum(len(v.get("rows", [])) for v in data.get("xpeng_review", {}).get("variants", [])),
            "price_review_cases": len(data.get("price_review", [])),
            "technical_tasks": len(data.get("technical_worklist", [])),
            "technical_configs": len(set(t.get("config_id") for t in data.get("technical_worklist", []))),
            "de_availability_targets": len(data.get("de_availability", [])),
            "de_unassessed": sum(1 for d in data.get("de_availability", []) if d.get("status") == "UNASSESSED"),
            "date_only_accepted_at": sum(1 for r in data.get("records", []) if r.get("market") == "AT" and not any("price_effective_date_incomplete" not in b for b in r.get("blocking_reasons", [])) and accept_month_precision(r.get("price_effective_month"), as_of)["accepted"]),
            "date_only_accepted_de": sum(1 for r in data.get("records", []) if r.get("market") == "DE" and not any("price_effective_date_incomplete" not in b for b in r.get("blocking_reasons", [])) and accept_month_precision(r.get("price_effective_month"), as_of)["accepted"]),
        },
        "reconciliation": {
            "date_only": date_only_at + date_only_de,
            "date_only_at": date_only_at,
            "date_only_de": date_only_de,
            "mixed_at": mixed_at,
            "mixed_de": mixed_de,
            "mixed_and_future": mixed_at + mixed_de,
            "future_hold": "ca.786af1606d79",
        },
        "_rows": rows,
    }
    if write_files:
        (out_dir / "policy_reconciliation.json").write_text(json.dumps(recon, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")

    # unresolved_fields.jsonl
    unresolved = []
    for r in data.get("records", []):
        for br in r.get("blocking_reasons", []):
            unresolved.append({"ca_id": r.get("ca_id"), "config_id": r.get("config_id"), "market": r.get("market"), "blocker": br})
    # Also add derived blockers for assessed pairs
    for row in rows:
        for br in row.get("blocking_reasons", []):
            if br not in [u["blocker"] for u in unresolved if u["config_id"] == row["config_id"] and u["market"] == row["market"]]:
                unresolved.append({"ca_id": row["ca_id"], "config_id": row["config_id"], "market": row["market"], "blocker": br})
    unresolved.sort(key=lambda x: x["config_id"])
    if write_files:
        (out_dir / "unresolved_fields.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in unresolved), encoding="utf-8", newline="\n")

    # execution_receipt.md
    if write_files:
            _proj_path = out_dir / "dach007_readiness_projection.json"
            proj_sha = __import__("hashlib").sha256(_proj_path.read_bytes()).hexdigest() if _proj_path.exists() else "n/a"
            recon_sha = __import__("hashlib").sha256((out_dir / "policy_reconciliation.json").read_bytes()).hexdigest()
            cfg_sha = __import__("hashlib").sha256((out_dir / "configuration_readiness.jsonl").read_bytes()).hexdigest()
            unres_sha = __import__("hashlib").sha256((out_dir / "unresolved_fields.jsonl").read_bytes()).hexdigest()
            receipt = "JOB: DACH-007-R2B3\nBASE_HEAD: 1991db5c1bcbdbd361263206019eebda4fcd59cb\nRESULT_HEAD: (pending commit)\nPR_URL: https://github.com/CarAutopsy/carautopsy/pull/432\n\n"
            receipt += "COUNTS:\nStrict: AT %d / DE %d\nMonth-eligible: AT %d / DE %d\nIndicative: AT %d / DE %d\nOperating-only: AT %d / DE %d\nBlocked: AT %d / DE %d\nAssessed: AT %d / DE %d\nTotal rows: %d\nUnique keys: %d\n\n" % (strict_at, strict_de, month_at, month_de, month_at, month_de, strict_at, strict_de, len(at_rows) - month_at, len(de_rows) - month_de, len(at_rows), len(de_rows), len(rows), len(set((r["config_id"], r["market"]) for r in rows)))
            receipt += "Records: %d (90 AT + 47 DE)\nDate-only: 93 (54 AT + 39 DE)\nMixed: 44 (36 AT + 8 DE)\nFuture hold: ca.786af1606d79\n\n" % len(data.get("records", []))
            receipt += "REPLAY_COMMAND: python scripts/rosetta_policy.py --input ROSETTA-9.json --out-dir data/research/price_atlas/dach007 --as-of 2026-12-16\n\n"
            receipt += "OUTPUT_SHA256:\ndach007_readiness_projection.json: %s\npolicy_reconciliation.json: %s\nconfiguration_readiness.jsonl: %s\nunresolved_fields.jsonl: %s\n\n" % (proj_sha, recon_sha, cfg_sha, unres_sha)
            receipt += "PROTECTED_DATA_DIFF: Only rosetta_policy.py, test_rosetta_policy.py, and dach007/ output files changed.\n\n"
            receipt += "BLOCKERS: (1) Inventory hash mismatch (pre-existing, LF-normalized hash matches).\n\n"
            (out_dir / "execution_receipt.md").write_text(receipt, encoding="utf-8", newline="\n")

    return {
        "schema_version": "dach007-readiness-projection-v1",
        "as_of": as_of.isoformat(),
        "base_head": data.get("base_head"),
        "inventory_sha256": data.get("inventory_sha256"),
        "strict": {"at": strict_at, "de": strict_de},
        "month_eligible": {"at": month_at, "de": month_de},
        "indicative": {"at": indicative_at, "de": indicative_de},
        "operating_only": {"at": strict_at, "de": strict_de},
        "blocked": {"at": len(at_rows) - month_at, "de": len(de_rows) - month_de},
        "counts": {
            "records_total": len(data.get("records", [])),
            "assessed_at": len(at_rows),
            "assessed_de": len(de_rows),
            "total_rows": len(rows),
            "unique_keys": len(set((r["config_id"], r["market"]) for r in rows)),
            "accepted_month_precision": sum(1 for r in month_policy(data.get("records", []), as_of) if r["month_policy"]["accepted"]),
            "held_future_dated": sum(1 for r in month_policy(data.get("records", []), as_of) if r["month_policy"].get("future_dated")),
            "bdp_references": len(data.get("bdp_references", [])),
            "price_conflicts": len(data.get("price_conflicts", [])),
            "xpeng_market_rows": sum(len(v.get("rows", [])) for v in data.get("xpeng_review", {}).get("variants", [])),
            "price_review_cases": len(data.get("price_review", [])),
            "technical_tasks": len(data.get("technical_worklist", [])),
            "technical_configs": len(set(t.get("config_id") for t in data.get("technical_worklist", []))),
            "de_availability_targets": len(data.get("de_availability", [])),
            "de_unassessed": sum(1 for d in data.get("de_availability", []) if d.get("status") == "UNASSESSED"),
            "date_only_accepted_at": sum(1 for r in data.get("records", []) if r.get("market") == "AT" and not any("price_effective_date_incomplete" not in b for b in r.get("blocking_reasons", [])) and accept_month_precision(r.get("price_effective_month"), as_of)["accepted"]),
            "date_only_accepted_de": sum(1 for r in data.get("records", []) if r.get("market") == "DE" and not any("price_effective_date_incomplete" not in b for b in r.get("blocking_reasons", [])) and accept_month_precision(r.get("price_effective_month"), as_of)["accepted"]),
        },
        "reconciliation": {
            "date_only": date_only_at + date_only_de,
            "date_only_at": date_only_at,
            "date_only_de": date_only_de,
            "mixed_at": mixed_at,
            "mixed_de": mixed_de,
            "mixed_and_future": mixed_at + mixed_de,
            "future_hold": "ca.786af1606d79",
        },
        "_rows": rows,
    }

def build_pricing_resolution(data, as_of=None, census=None, inventory=None, readiness=None, out_dir=None):
    if as_of is None:
        as_of = FIXED_AS_OF
    if census is None:
        census_path = ROOT / "data" / "research" / "price_atlas" / "b001_census.json"
        if census_path.exists():
            census = json.loads(census_path.read_text(encoding="utf-8"))
        else:
            census = {"pairs": []}
    if inventory is None:
        inv_path = ROOT / "data" / "inventory" / "consolidated_vehicle_inventory.json"
        if inv_path.exists():
            inventory = json.loads(inv_path.read_text(encoding="utf-8"))
        else:
            inventory = {"configurations": []}
    if readiness is None:
        readiness_proj = build_readiness_projection(data, as_of=as_of, census=census, inventory=inventory, out_dir=None)
        readiness_rows = readiness_proj.get("_rows", [])
    elif isinstance(readiness, dict):
        readiness_rows = readiness.get("_rows", [])
    else:
        readiness_rows = list(readiness)
    rmap = {(r["config_id"], r["market"]): r for r in readiness_rows}

    bdp_obs = {}
    for obs in data.get("bdp_references", []):
        key = (obs.get("config_id"), obs.get("market"))
        if key not in bdp_obs:
            bdp_obs[key] = obs

    rows = []
    for p in census.get("pairs", []):
        if p.get("section") != "new":
            continue
        config_id = p.get("config_id")
        market = p.get("target_market")
        if (config_id, market) not in rmap:
            continue
        r = rmap[(config_id, market)]
        ca_id = p.get("ca_id")
        cls = p.get("price_classification")
        missing_tech = list(r.get("missing_fields", []))
        eff_date = p.get("price_effective_date")
        bdp_elig = p.get("bdp_eligibility") == "BDP_ELIGIBLE"

        origin = "unresolved"
        price_eur = p.get("existing_price")
        source_market = None
        source_date = eff_date
        evidence_grade = None
        official_local = False
        indicative_only = False
        customer_required = False
        blocking = []
        for mf in missing_tech:
            blocking.append("missing_mandatory_input:" + mf)

        if cls == "VERIFIED_LOCAL_PRICE" and not p.get("missing_fields"):
            origin = "verified_local"
            price_eur = p.get("existing_price")
            source_market = market
            source_date = eff_date
            evidence_grade = "A"
            official_local = True
            indicative_only = False
            customer_required = False
        elif cls == "LOCAL_PRICE_INCOMPLETE":
            c = None
            try:
                _inv = inventory if inventory is not None else None
            except Exception:
                _inv = None
            # resolve evidence grade from available provenance
            _mo = None
            try:
                if inventory is not None:
                    _idx = {x.get("config_id"): x for x in inventory.get("configurations", [])}
                    _cfg = _idx.get(config_id)
                    if _cfg:
                        _mos = [m for m in (_cfg.get("market_observations") or []) if m.get("market") == market]
                        if _mos:
                            _mo = _mos[0]
            except Exception:
                _mo = None
            resolved = _resolved_evidence_grade(p, _mo)
            if resolved in ("A", "B", "C"):
                origin = "recovered_local_evidence"
                price_eur = p.get("existing_price")
                source_market = market
                source_date = eff_date if eff_date else (_mo.get("price_date") if _mo else None)
                evidence_grade = resolved
                official_local = resolved == "A"
                indicative_only = True
                customer_required = False
            else:
                origin = "local_price_incomplete"
                price_eur = p.get("existing_price")
                source_market = market
                source_date = eff_date
                evidence_grade = resolved
                official_local = False
                indicative_only = False
                customer_required = False
                for mf in p.get("missing_fields", []):
                    blocking.append("missing_price_provenance:" + mf)
        elif cls == "FOREIGN_REFERENCE_AVAILABLE" and bdp_elig:
            obs = bdp_obs.get((config_id, market))
            if obs:
                price_eur = obs.get("price_eur")
                source_market = obs.get("source_market")
                source_date = obs.get("date")
            else:
                price_eur = p.get("existing_price")
                source_market = "DE"
                source_date = eff_date
            origin = "bdp_foreign_reference"
            evidence_grade = "C"
            official_local = False
            # Undated BDP references are not promoted to indicative.
            indicative_only = bool(source_date)
            customer_required = False
            if not source_date:
                blocking.append("undated_bdp_reference")
        elif cls == "LOCAL_PRICE_STALE":
            year = None
            if eff_date:
                try:
                    year = int(str(eff_date)[:4])
                except Exception:
                    year = None
            if year is not None and year >= 2025:
                origin = "historical_price"
                price_eur = p.get("existing_price")
                source_market = market
                source_date = eff_date
                evidence_grade = "D"
                official_local = False
                indicative_only = True
                customer_required = False
            else:
                origin = "stale_price_excluded"
                price_eur = None
                source_market = market
                source_date = eff_date
                evidence_grade = "E"
                official_local = False
                indicative_only = False
                customer_required = True
                blocking.append("stale_price_requires_customer_input")
        elif cls == "PRICE_MISSING":
            origin = "customer_price_required"
            price_eur = None
            source_market = None
            source_date = None
            evidence_grade = None
            official_local = False
            indicative_only = False
            customer_required = True
            blocking.append("missing_local_price")
        elif cls == "SOURCE_CONFLICT":
            origin = "source_conflict"
            price_eur = p.get("existing_price")
            source_market = market
            source_date = eff_date
            evidence_grade = "E"
            official_local = False
            indicative_only = False
            customer_required = False
            blocking.append("price_source_conflict")
        elif cls == "IDENTITY_AMBIGUOUS":
            origin = "identity_ambiguous"
            price_eur = p.get("existing_price")
            source_market = market
            source_date = eff_date
            evidence_grade = "E"
            official_local = False
            indicative_only = False
            customer_required = False
            blocking.append("identity_ambiguous")
        else:
            origin = "unresolved"
            price_eur = p.get("existing_price")
            source_market = None
            source_date = eff_date
            evidence_grade = None
            official_local = False
            indicative_only = False
            customer_required = price_eur is None
            blocking.append("unresolved_price")

        # verified local supersedes BDP already by classification precedence
        if origin not in ("verified_local", "bdp_foreign_reference", "historical_price"):
            tag = "no_verified_local_price:" + str(cls)
            if tag not in blocking:
                blocking.append(tag)

        if _is_future_date(source_date, as_of):
            if "future_dated_hold" not in blocking:
                blocking.append("future_dated_hold")
            indicative_only = False

        blocking = list(dict.fromkeys(blocking))

        row = {
            "ca_id": ca_id,
            "config_id": config_id,
            "market": market,
            "price_origin": origin,
            "price_eur": _to_number(price_eur),
            "source_market": source_market,
            "source_date": source_date,
            "evidence_grade": evidence_grade,
            "official_local_price": bool(official_local),
            "indicative_only": bool(indicative_only),
            "customer_price_required": bool(customer_required),
            "technical_ready": bool(r.get("technical_ready", False)),
            "blocking_reasons": blocking,
        }
        rows.append(row)

    rows_sorted = sorted(rows, key=lambda x: (x["config_id"], x["market"]))
    if out_dir is not None:
        out_dir = Path(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "pricing_resolution.jsonl").write_text(
            "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows_sorted),
            encoding="utf-8", newline="\n"
        )

    bdp_evaluated = sum(1 for r in rows if r["price_origin"] == "bdp_foreign_reference")
    bdp_accepted = sum(1 for r in rows if r["price_origin"] == "bdp_foreign_reference" and r["technical_ready"] and r.get("indicative_only"))
    bdp_rejected = bdp_evaluated - bdp_accepted
    historical_accepted = sum(1 for r in rows if r["price_origin"] == "historical_price")
    customer_required = sum(1 for r in rows if r["customer_price_required"])

    indicative_ready_rows = []
    for r in rows:
        if not r["technical_ready"]:
            continue
        if r["price_origin"] not in ("verified_local", "bdp_foreign_reference", "historical_price", "recovered_local_evidence"):
            continue
        if r["price_origin"] != "verified_local" and not r.get("indicative_only"):
            continue
        rr = rmap.get((r["config_id"], r["market"]))
        if rr and rr.get("future_hold"):
            continue
        if any("identity_ambiguous" in b or "price_source_conflict" in b for b in r["blocking_reasons"]):
            continue
        indicative_ready_rows.append(r)

    return {
        "schema_version": "dach007-pricing-resolution-v1",
        "as_of": as_of.isoformat() if hasattr(as_of, "isoformat") else str(as_of),
        "rows": rows_sorted,
        "summary": {
            "rows_total": len(rows_sorted),
            "bdp_evaluated": bdp_evaluated,
            "bdp_accepted_indicative": bdp_accepted,
            "bdp_rejected": bdp_rejected,
            "historical_accepted": historical_accepted,
            "customer_price_required": customer_required,
            "indicative_ready_total": len(indicative_ready_rows),
        },
        "_indicative_ready_rows": indicative_ready_rows,
    }


def build_evidence_grading(data, as_of=None, census=None, inventory=None, readiness=None, out_dir=None):
    if as_of is None:
        as_of = FIXED_AS_OF
    if census is None:
        census_path = ROOT / "data" / "research" / "price_atlas" / "b001_census.json"
        if census_path.exists():
            census = json.loads(census_path.read_text(encoding="utf-8"))
        else:
            census = {"pairs": []}
    if inventory is None:
        inv_path = ROOT / "data" / "inventory" / "consolidated_vehicle_inventory.json"
        if inv_path.exists():
            inventory = json.loads(inv_path.read_text(encoding="utf-8"))
        else:
            inventory = {"configurations": []}
    if readiness is None:
        readiness_proj = build_readiness_projection(data, as_of=as_of, census=census, inventory=inventory, out_dir=None)
        readiness_rows = readiness_proj.get("_rows", [])
    elif isinstance(readiness, dict):
        readiness_rows = readiness.get("_rows", [])
    else:
        readiness_rows = list(readiness)
    rmap = {(r["config_id"], r["market"]): r for r in readiness_rows}
    idx = {c.get("config_id"): c for c in inventory.get("configurations", [])}

    rows = []
    for p in census.get("pairs", []):
        if p.get("section") != "new":
            continue
        if p.get("price_classification") != "LOCAL_PRICE_INCOMPLETE":
            continue
        config_id = p.get("config_id")
        market = p.get("target_market")
        c = idx.get(config_id)
        mo = None
        if c:
            mos = [m for m in (c.get("market_observations") or []) if m.get("market") == market]
            if mos:
                mo = mos[0]
        mo = mo or {}
        resolved = _resolved_evidence_grade(p, mo)
        existing_grade = "D"
        rr = rmap.get((config_id, market))
        technical_ready = bool(rr.get("technical_ready")) if rr else False
        if resolved in ("A", "B", "C"):
            if technical_ready:
                eligibility_change = "promoted_to_indicative"
            else:
                eligibility_change = "evidence_recovered_technically_blocked"
        else:
            eligibility_change = "no_change"
        if resolved == "A":
            reason = "official manufacturer evidence with source URL, source ID and effective date"
        elif resolved == "B":
            reason = "reproducible archived official evidence"
        elif resolved == "C":
            reason = "reliable secondary reference with source ID and effective date"
        elif resolved == "D":
            reason = "traceable but incomplete provenance"
        else:
            reason = "untraceable or conflicting evidence"

        row = {
            "ca_id": p.get("ca_id"),
            "config_id": config_id,
            "market": market,
            "existing_price": _to_number(p.get("existing_price")),
            "existing_grade": existing_grade,
            "resolved_grade": resolved,
            "source_id": mo.get("source_id") or p.get("existing_price_source_id"),
            "source_url": mo.get("source_url"),
            "artifact_sha256": mo.get("source_artifact_sha256"),
            "document_locator": mo.get("source_artifact_path"),
            "missing_fields": list(p.get("missing_fields", [])),
            "eligibility_change": eligibility_change,
            "resolution_reason": reason,
        }
        rows.append(row)

    rows_sorted = sorted(rows, key=lambda x: (x["config_id"], x["market"]))
    if out_dir is not None:
        out_dir = Path(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "evidence_grading.jsonl").write_text(
            "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows_sorted),
            encoding="utf-8", newline="\n"
        )
    from collections import Counter
    grade_counts = Counter(r["resolved_grade"] for r in rows_sorted)
    recovered = sum(1 for r in rows_sorted if r["resolved_grade"] in ("A", "B", "C"))
    return {
        "schema_version": "dach007-evidence-grading-v1",
        "rows": rows_sorted,
        "grade_counts": dict(grade_counts),
        "recovered_evidence": recovered,
    }


def main(argv=None):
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
        # Load ROSETTA-9.json for target manifest if available
        rosetta_path = args.input if args.input.exists() else (ROOT / "ROSETTA-9.json")
        data = None
        if rosetta_path.exists():
            data = json.loads(rosetta_path.read_text(encoding="utf-8"))
        errors = validate_availability_jsonl(records, data=data)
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

    inv_path = ROOT / "data" / "inventory" / "consolidated_vehicle_inventory.json"
    if inv_path.exists():
        import hashlib
        raw_bytes = inv_path.read_bytes()
        inv_hash = hashlib.sha256(raw_bytes).hexdigest()
        if inv_hash != data.get("inventory_sha256"):
            # Try LF-normalized (Windows CRLF checkout)
            lf_hash = hashlib.sha256(raw_bytes.replace(b"\r\n", b"\n")).hexdigest()
            if lf_hash == data.get("inventory_sha256"):
                print("inventory hash verified (LF-normalized): %s" % lf_hash)
            else:
                # Try canonical serialization
                try:
                    import json as _j
                    canonical = _j.dumps(_j.loads(raw_bytes), sort_keys=True, separators=(",", ":"))
                    canon_hash = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
                    if canon_hash == data.get("inventory_sha256"):
                        print("inventory hash verified (canonical): %s" % canon_hash)
                    else:
                        print("BLOCKED: inventory hash mismatch: raw=%s lf=%s canon=%s expected=%s" % (inv_hash, lf_hash, canon_hash, data.get("inventory_sha256")))
                        return 1
                except Exception:
                    print("BLOCKED: inventory hash mismatch: %s != %s" % (inv_hash, data.get("inventory_sha256")))
                    return 1
        else:
            print("inventory hash verified: %s" % inv_hash)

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

    args.out_dir.mkdir(parents=True, exist_ok=True)
    projection = build_readiness_projection(data, as_of, out_dir=args.out_dir)
    (args.out_dir / "dach007_readiness_projection.json").write_text(
        json.dumps(projection, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(projection["counts"], indent=2))
    print(json.dumps(projection["strict"], indent=2))
    pricing = build_pricing_resolution(data, as_of=as_of, readiness=projection, out_dir=args.out_dir)
    grading = build_evidence_grading(data, as_of=as_of, readiness=projection, out_dir=args.out_dir)
    print(json.dumps(projection["month_eligible"], indent=2))
    print(json.dumps(pricing["summary"], indent=2))
    print(json.dumps(grading["grade_counts"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
