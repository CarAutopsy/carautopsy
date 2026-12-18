"""Proposed market-specific readiness contract (TERMINUS B021 task 6).

SHADOW / PROPOSED ONLY: this module defines and evaluates a contract; it does
not change admission, readiness thresholds or production behavior.

Gates are evaluated independently per (configuration, market). AT and DE
requirements differ, and OPERATING vs OWNERSHIP modes are separated. Policies
without a repository definition are explicit ``UNDEFINED_POLICY`` values, not
silent zero-failure.
"""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]

GATES = (
    "MARKET_APPLICABLE",
    "IDENTITY_RESOLVED",
    "TECHNICAL_INPUTS_COMPLETE",
    "PRICE_EVIDENCE_COMPLETE",
    "STATUTORY_EVIDENCE_COMPLETE",
    "HUMAN_REVIEW_APPROVED",
    "ENGINE_SMOKE_PASS",
    "CUSTOMER_CALCULATION_ELIGIBLE",
)

#: Market-specific requirements. AT carries Austrian statutory fields; DE
#: carries the German weight ceiling and does not require an AT own weight.
MARKET_REQUIREMENTS: dict[str, dict[str, Any]] = {
    "AT": {
        "technical_fields": ["electric_peak_power_kw", "electric_continuous_power_kw", "curb_weight_kg",
                             "gross_vehicle_weight_kg", "wltp_consumption_kwh_100km", "battery(usable/gross)", "at_own_weight_kg"],
        "statutory_basis": {"at_own_weight_kg": "AT_EIGENGEWICHT", "electric_continuous_power_kw": "30_MIN"},
        "price_source_kinds": ["OEM"],
        "gvw_ceiling_kg": None,
        "policy_status": "DEFINED_BY_LEDGER_ADMISSION",
    },
    "DE": {
        "technical_fields": ["electric_peak_power_kw", "electric_continuous_power_kw", "curb_weight_kg",
                             "gross_vehicle_weight_kg", "wltp_consumption_kwh_100km", "battery(usable/gross)"],
        "statutory_basis": {"electric_continuous_power_kw": "30_MIN"},
        "price_source_kinds": ["OEM", "ADAC"],
        "gvw_ceiling_kg": 3500,
        "at_own_weight_required": False,
        "policy_status": "DEFINED_BY_LEDGER_ADMISSION",
    },
}

MODES: dict[str, dict[str, Any]] = {
    "operating": {
        "description": "5-year operating + statutory tax cost (list price excluded).",
        "gates": ["MARKET_APPLICABLE", "IDENTITY_RESOLVED", "TECHNICAL_INPUTS_COMPLETE", "PRICE_EVIDENCE_COMPLETE",
                  "STATUTORY_EVIDENCE_COMPLETE", "HUMAN_REVIEW_APPROVED", "ENGINE_SMOKE_PASS", "CUSTOMER_CALCULATION_ELIGIBLE"],
        "policy_status": "DEFINED_BY_THIS_PROPOSAL",
    },
    "ownership": {
        "description": "Operating costs plus purchase price, depreciation/financing.",
        "gates": ["MARKET_APPLICABLE", "IDENTITY_RESOLVED", "TECHNICAL_INPUTS_COMPLETE", "PRICE_EVIDENCE_COMPLETE",
                  "STATUTORY_EVIDENCE_COMPLETE", "HUMAN_REVIEW_APPROVED", "ENGINE_SMOKE_PASS", "CUSTOMER_CALCULATION_ELIGIBLE"],
        "additional_inputs": ["depreciation/residual policy", "financing policy", "ownership price basis"],
        "policy_status": "UNDEFINED_POLICY",
        "note": "The engine models no depreciation; an ownership price requirement must not silently become operating-only.",
    },
}

UNDEFINED_POLICIES = (
    "strict_calculation_ready aggregate (B017 composite is not repository policy)",
    "ownership-mode eligibility (no depreciation/residual/financing policy in repository)",
    "market applicability approval (observed offer is not owner-approved applicability)",
    "legacy price-basis to canonical mapping (requires document verification)",
    "multi-offer active-offer rule",
    "DE-only scope own-weight rule (AT own weight not required once DE-only is approved)",
)

ISO_TODAY = dt.date(2026, 12, 18)


def _offer_gate(cfg: dict, market: str) -> tuple[bool, list[str]]:
    reasons = []
    offers = [o for o in cfg.get("market_observations") or [] if (o.get("market") or "").upper() == market]
    if not offers:
        return False, ["NO_MARKET_OFFER"]
    if len(offers) > 1:
        reasons.append("MULTIPLE_OFFERS_POLICY_UNDEFINED")
    allowed = set(MARKET_REQUIREMENTS[market]["price_source_kinds"])
    for o in offers:
        if o.get("price_basis") not in {"uvp_gross", "bdp_gross"}: reasons.append("PRICE_BASIS_LEGACY")
        if o.get("source_kind") not in allowed: reasons.append("SOURCE_KIND_MISSING_OR_NOT_ALLOWED")
        if o.get("source_market") != market: reasons.append("SOURCE_MARKET_MISSING_OR_MISMATCH")
        if o.get("value_status") != "VERIFIED": reasons.append("VALUE_STATUS_NOT_VERIFIED")
        if not (o.get("source_url") or "").startswith("https://"): reasons.append("SOURCE_URL_MISSING")
        try:
            d = dt.date.fromisoformat(o.get("price_date"))
            if not (2025 <= d.year and d <= ISO_TODAY): reasons.append("PRICE_DATE_OUT_OF_PERIOD")
        except (TypeError, ValueError):
            reasons.append("PRICE_DATE_NOT_ISO_DAY")
    return not reasons, sorted(set(reasons))


def _technical_gate(cfg: dict, market: str) -> tuple[bool, list[str]]:
    sp = cfg.get("specs") or {}
    prov = cfg.get("spec_provenance") or {}
    reasons = []
    for f in MARKET_REQUIREMENTS[market]["technical_fields"]:
        if f == "battery(usable/gross)":
            if not any(sp.get(k) is not None for k in ("battery_usable_kwh", "battery_gross_kwh")):
                reasons.append("battery")
            continue
        if sp.get(f) is None:
            reasons.append(f"{f}:missing")
            continue
        asserts = [a for a in cfg.get("spec_assertions") or [] if a.get("field") == f]
        if len(asserts) != 1 or asserts[0].get("value") != sp.get(f) or prov.get(f) != asserts[0].get("source_id"):
            reasons.append(f"{f}:unsupported")
    gvw = sp.get("gross_vehicle_weight_kg")
    ceiling = MARKET_REQUIREMENTS[market].get("gvw_ceiling_kg")
    if ceiling and isinstance(gvw, (int, float)) and gvw > ceiling:
        reasons.append("DE_GVW_ABOVE_3500")
    return not reasons, reasons


def _statutory_gate(cfg: dict, market: str) -> tuple[bool, list[str]]:
    sp = cfg.get("specs") or {}
    reasons = []
    for field, basis in MARKET_REQUIREMENTS[market]["statutory_basis"].items():
        asserts = [a for a in cfg.get("spec_assertions") or [] if a.get("field") == field]
        if len(asserts) != 1:
            reasons.append(f"{field}:assertion_count")
            continue
        a = asserts[0]
        if a.get("basis") != basis: reasons.append(f"{field}:basis")
        if a.get("value_status") != "VERIFIED": reasons.append(f"{field}:value_status")
        if not (a.get("source_url") or "").startswith("https://"): reasons.append(f"{field}:source_url")
        allowed = {"OEM", "COC", "REGISTRATION"} if field == "at_own_weight_kg" else {"ADAC", "OEM", "COC"}
        if a.get("source_kind") not in allowed: reasons.append(f"{field}:source_kind")
        want_market = "AT" if field == "at_own_weight_kg" else None
        if want_market and a.get("source_market") != want_market: reasons.append(f"{field}:source_market")
    return not reasons, reasons


def evaluate_pair(cfg: dict, market: str, matrix_entry: dict, reviews: dict, holds: dict) -> dict[str, Any]:
    gates: dict[str, dict[str, Any]] = {}
    offers = [o for o in cfg.get("market_observations") or [] if (o.get("market") or "").upper() == market]
    applicable = bool(offers) or market in (cfg.get("applicable_markets") or [])
    gates["MARKET_APPLICABLE"] = {"pass": applicable, "value": "OBSERVED_OFFER" if offers else "UNDETERMINED",
                                  "policy": "UNDEFINED_POLICY (owner approval of market scope required)" if applicable else "UNDEFINED_POLICY"}
    resolved = cfg.get("identity_status") == "RESOLVED_CONFIGURATION"
    gates["IDENTITY_RESOLVED"] = {"pass": resolved}
    tech_ok, tech_reasons = _technical_gate(cfg, market)
    gates["TECHNICAL_INPUTS_COMPLETE"] = {"pass": tech_ok, "rejected": tech_reasons}
    price_ok, price_reasons = _offer_gate(cfg, market)
    gates["PRICE_EVIDENCE_COMPLETE"] = {"pass": price_ok, "rejected": price_reasons}
    stat_ok, stat_reasons = _statutory_gate(cfg, market)
    gates["STATUTORY_EVIDENCE_COMPLETE"] = {"pass": stat_ok, "rejected": stat_reasons}
    review = reviews.get(cfg["config_id"]) or {}
    approved = review.get("decision") == "APPROVED" and review.get("sha256") is not None
    gates["HUMAN_REVIEW_APPROVED"] = {"pass": approved, "value": "APPROVED" if approved else "NONE", "policy": "REPAIR-07 digest-bound review"}
    prior = all(gates[g]["pass"] for g in ("MARKET_APPLICABLE", "IDENTITY_RESOLVED", "TECHNICAL_INPUTS_COMPLETE",
                                          "PRICE_EVIDENCE_COMPLETE", "STATUTORY_EVIDENCE_COMPLETE", "HUMAN_REVIEW_APPROVED"))
    gates["ENGINE_SMOKE_PASS"] = {"pass": False, "value": "NOT_EVALUATED" if not prior else "EVALUATION_REQUIRED",
                                 "policy": "run tco_engine only after all prior gates pass"}
    gates["CUSTOMER_CALCULATION_ELIGIBLE"] = {"pass": prior and gates["ENGINE_SMOKE_PASS"]["pass"],
                                              "policy": "all gates + engine smoke; ownership mode additional inputs UNDEFINED"}
    return {"config_id": cfg["config_id"], "market": market,
            "modes": {m: {"required_gates": MODES[m]["gates"], "operating_or_ownership": m,
                          "policy_status": MODES[m]["policy_status"],
                          "eligible": gates["CUSTOMER_CALCULATION_ELIGIBLE"]["pass"] if m == "operating" else "UNDEFINED_POLICY"}
                      for m in MODES},
            "gates": gates,
            "held": bool(holds.get(cfg["config_id"])),
            "matrix_ready": bool(matrix_entry.get(market.lower() + "_ready"))}


def evaluate_matrix(inventory: dict, matrix: dict, reviews: dict, holds: dict) -> dict[str, Any]:
    by = {c["config_id"]: c for c in inventory["configurations"]}
    mat = {e["config_id"]: e for e in matrix["entries"]}
    results = []
    for e in matrix["entries"]:
        for market in ("AT", "DE"):
            if e.get(market.lower() + "_ready"):
                results.append(evaluate_pair(by[e["config_id"]], market, e, reviews, holds))
    summary = {g: sum(1 for r in results if r["gates"][g]["pass"]) for g in GATES}
    summary["pairs"] = len(results)
    summary["by_market"] = {m: sum(1 for r in results if r["market"] == m) for m in ("AT", "DE")}
    summary["by_market_gate"] = {m: {g: sum(1 for r in results if r["market"] == m and r["gates"][g]["pass"]) for g in GATES} for m in ("AT", "DE")}
    return {"contract_status": "PROPOSED_SHADOW_ONLY", "gates": GATES, "market_requirements": MARKET_REQUIREMENTS,
            "modes": MODES, "undefined_policies": list(UNDEFINED_POLICIES), "summary": summary, "pairs": results}
