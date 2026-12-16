#!/usr/bin/env python3
"""OPERATION PRICE ATLAS — census, evidence validation and idempotent ingestion.

This tool never creates a second catalogue or identity system. It reads the
existing consolidated ROSETTA research ledger, classifies every BEV
configuration/market pair, validates official source artifacts and adds dated
observations to the existing ``market_observations`` field. It can also mirror
new observations into the tracked research SQLite database and regenerate the
ROSETTA CSV projection through the existing loader helpers.

Design rules:
- Decimal parsing for source prices; the legacy ledger numeric field receives
  an exact value for whole-euro prices and the exact decimal string is kept.
- Existing observations are never modified or removed.
- Ingestion is deterministic and idempotent; duplicate observations are
  rejected, never appended twice.
- Historical and foreign-reference/BDP observations never become local current
  list prices.
- Publication authorization remains fail-closed (research records only).
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import re
import sqlite3
import sys
from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import rosetta_master_load as loader  # noqa: E402

INVENTORY = ROOT / "data" / "inventory" / "consolidated_vehicle_inventory.json"
INVENTORY_DB = ROOT / "data" / "inventory" / "carautopsy.db"
REGISTRY = ROOT / "data" / "master" / "ca_id_registry.jsonl"
CSV = ROOT / "data" / "master" / "rosetta_cars.csv"
EVIDENCE = ROOT / "data" / "research" / "price_atlas" / "b002a_evidence.json"
OUT_DIR = ROOT / "data" / "research" / "price_atlas"
REPORT_DATE = date(2026, 12, 15)
STALE_MONTHS = 18

VERIFIED_LOCAL_PRICE = "VERIFIED_LOCAL_PRICE"
LOCAL_PRICE_INCOMPLETE = "LOCAL_PRICE_INCOMPLETE"
LOCAL_PRICE_STALE = "LOCAL_PRICE_STALE"
FOREIGN_REFERENCE_AVAILABLE = "FOREIGN_REFERENCE_AVAILABLE"
BDP_ELIGIBLE = "BDP_ELIGIBLE"
BDP_INELIGIBLE = "BDP_INELIGIBLE"
HISTORICAL_PRICE_ONLY = "HISTORICAL_PRICE_ONLY"
PRICE_MISSING = "PRICE_MISSING"
IDENTITY_AMBIGUOUS = "IDENTITY_AMBIGUOUS"
SOURCE_CONFLICT = "SOURCE_CONFLICT"

CLASSIFICATIONS = (
    VERIFIED_LOCAL_PRICE, LOCAL_PRICE_INCOMPLETE, LOCAL_PRICE_STALE,
    FOREIGN_REFERENCE_AVAILABLE, BDP_ELIGIBLE, BDP_INELIGIBLE,
    HISTORICAL_PRICE_ONLY, PRICE_MISSING, IDENTITY_AMBIGUOUS, SOURCE_CONFLICT,
)

# ------------------------------------------------------------------ DACH readiness
# Mandatory CHRONOS vehicle inputs per market, read off the country adapters and
# the engine core (engine/countries/at.py, engine/countries/de.py,
# scripts/tco_engine.py). Field names are engine paths, not inventory keys.
#
# AT, BEV: motorbezogene Versicherungssteuer (motor_monthly) requires
#   dimensions.max_permissible_mass_kg (<= 3,500 kg),
#   performance.electric_motor_continuous_power_w and dimensions.own_weight_kg;
#   NoVA exempts BEV, so no AT/EUR offer is required for the one-off tax.
# DE, BEV: Kraftfahrzeugsteuer (electric_annual_tax) requires
#   dimensions.max_permissible_mass_kg (<= 3,500 kg) only.
# Both markets: BEV running cost requires finite positive
#   energy.consumption_wh_km.real_world or energy.consumption_wh_km.wltp_combined.
# registration.first_registration_date is a scenario input in the engine
# (calculate_tco accepts ownership_start; TRIDENT supplies REGISTRATION as an
# explicit assumption), so it is not counted as a per-configuration blocker.
DACH_MARKETS = ("AT", "DE")
DACH_TECHNICAL_REQUIREMENTS: dict[str, tuple[str, ...]] = {
    "AT": (
        "performance.electric_motor_continuous_power_w",
        "dimensions.own_weight_kg",
        "dimensions.max_permissible_mass_kg",
        "energy.consumption_wh_km",
    ),
    "DE": (
        "dimensions.max_permissible_mass_kg",
        "energy.consumption_wh_km",
    ),
}
# Engine path -> inventory spec keys that may satisfy it. A tuple means any one
# of the keys is enough (the engine reads real_world OR wltp_combined).
DACH_INVENTORY_SOURCES: dict[str, tuple[str, ...]] = {
    "performance.electric_motor_continuous_power_w": ("electric_continuous_power_kw",),
    "dimensions.own_weight_kg": ("at_own_weight_kg",),
    "dimensions.max_permissible_mass_kg": ("gross_vehicle_weight_kg",),
    "energy.consumption_wh_km": ("measured_consumption_kwh_100km", "wltp_consumption_kwh_100km"),
}
DACH_BLOCKER_MISSING = "missing_mandatory_input"
DACH_BLOCKER_PRICE = "no_verified_local_price"
DACH_BLOCKER_PRICE_DATE = "price_effective_date_incomplete"
DACH_BLOCKER_IDENTITY = "identity_ambiguous"
DACH_BLOCKER_CONFLICT = "price_source_conflict"


def _full_iso_date(value: Any) -> bool:
    return re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(value or "")) is not None


def _has_spec(specs: dict[str, Any], path: str) -> bool:
    keys = DACH_INVENTORY_SOURCES[path]
    return any(specs.get(key) is not None for key in keys)


def build_dach_readiness(inventory: dict[str, Any], census: dict[str, Any]) -> dict[str, Any]:
    """Per-configuration AT/DE readiness from the real CHRONOS input requirements.

    ``price_ready`` is the renamed former ``calculation_ready`` condition (new
    section, verified local price for the pair's own market, full price date).
    ``technical_ready`` requires every mandatory market input above.
    ``tco_ready`` requires both plus an unambiguous identity and no price-source
    conflict. Read-only: the inventory is never modified.
    """
    by_id = {str(c.get("config_id")): c for c in inventory.get("configurations") or []}
    rows: list[dict[str, Any]] = []
    for pair in census.get("pairs") or []:
        market = pair.get("target_market")
        config_id = pair.get("config_id")
        if market not in DACH_MARKETS or pair.get("section") != "new" or not config_id:
            continue
        cfg = by_id.get(str(config_id)) or {}
        specs = cfg.get("specs") or {}
        missing = [path for path in DACH_TECHNICAL_REQUIREMENTS[market] if not _has_spec(specs, path)]
        price_ready = (pair.get("price_classification") == VERIFIED_LOCAL_PRICE
                       and _full_iso_date(pair.get("price_effective_date")))
        technical_ready = not missing
        blockers: list[str] = []
        if not price_ready:
            basis = pair.get("price_classification")
            blockers.append(f"{DACH_BLOCKER_PRICE}:{basis}" if basis != VERIFIED_LOCAL_PRICE
                            else f"{DACH_BLOCKER_PRICE_DATE}:{pair.get('price_effective_date') or 'null'}")
        blockers.extend(f"{DACH_BLOCKER_MISSING}:{path}" for path in missing)
        if pair.get("identity_ambiguous"):
            blockers.append(DACH_BLOCKER_IDENTITY)
        if pair.get("conflict_observations"):
            blockers.append(DACH_BLOCKER_CONFLICT)
        rows.append({
            "ca_id": pair.get("ca_id") or "",
            "config_id": str(config_id),
            "market": market,
            "price_ready": price_ready,
            "technical_ready": technical_ready,
            "tco_ready": price_ready and technical_ready and not pair.get("identity_ambiguous")
                       and not pair.get("conflict_observations"),
            "missing_fields": missing,
            "blocking_reasons": blockers,
        })

    summary: dict[str, Any] = {}
    for market in DACH_MARKETS:
        subset = [r for r in rows if r["market"] == market]
        price_ready = [r for r in subset if r["price_ready"]]
        summary[market] = {
            "new_configurations": len(subset),
            "price_date_ready": len(price_ready),
            "technical_ready": sum(1 for r in subset if r["technical_ready"]),
            "tco_ready": sum(1 for r in subset if r["tco_ready"]),
            "technical_ready_among_price_date_ready": sum(1 for r in price_ready if r["technical_ready"]),
            "tco_ready_among_price_date_ready": sum(1 for r in price_ready if r["tco_ready"]),
            "missing_mandatory_inputs": {
                path: sum(1 for r in subset if path in r["missing_fields"])
                for path in DACH_TECHNICAL_REQUIREMENTS[market]
            },
            "missing_mandatory_inputs_among_price_date_ready": {
                path: sum(1 for r in price_ready if path in r["missing_fields"])
                for path in DACH_TECHNICAL_REQUIREMENTS[market]
            },
        }
    return {
        "schema_version": "price-atlas-dach-readiness-1",
        "operation": "OPERATION PRICE ATLAS",
        "issue": "ROSETTA DACH-001",
        "report_date": (census.get("summary") or {}).get("report_date"),
        # SHA-256 of the canonical JSON serialization (indent=2, LF) of the loaded
        # inventory, not of the checkout bytes, so it is line-ending independent.
        "inventory_content_sha256": sha256_bytes((json.dumps(inventory, ensure_ascii=False, indent=2) + "\n").encode("utf-8")),
        "requirements": {m: list(DACH_TECHNICAL_REQUIREMENTS[m]) for m in DACH_MARKETS},
        "inventory_sources": {k: list(v) for k, v in DACH_INVENTORY_SOURCES.items()},
        "requirements_source": {
            "AT": "engine/countries/at.py motor_monthly (BEV); NoVA exempts BEV",
            "DE": "engine/countries/de.py electric_annual_tax (BEV)",
            "energy": "scripts/tco_engine.py BEV consumption (real_world or wltp_combined)",
        },
        "summary": summary,
        "configurations": rows,
    }


def canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_inventory(path: Path = INVENTORY) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_inventory(path: Path, inventory: dict[str, Any]) -> bytes:
    text = json.dumps(inventory, ensure_ascii=False, indent=2) + "\n"
    data = text.encode("utf-8")
    Path(path).write_bytes(data)
    return data


def registry_lookup(path: Path = REGISTRY) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    if Path(path).exists():
        for line in Path(path).read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            rec = json.loads(line)
            cid = rec.get("current_config_id")
            if cid:
                out[cid] = rec
    return out


def _is_used(record: dict[str, Any]) -> bool:
    if record.get("market_status") in loader.USED_MARKET_STATUS:
        return True
    return loader.is_pre_2025_only(record)


def _price_decimal(value: Any, field: str = "price_value") -> Decimal:
    try:
        dec = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"invalid decimal {field}: {value!r}") from exc
    if not dec.is_finite() or dec <= 0:
        raise ValueError(f"non-positive or non-finite {field}: {value!r}")
    return dec


def _decimal_text(dec: Decimal) -> str:
    text = format(dec, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text


def parse_price_date(value: Any) -> tuple[int, int] | None:
    """Return (year, month) only for an ISO-like date stated in the observation."""
    text = str(value or "").strip()
    match = re.search(r"(?<!\d)(20\d{2})-(\d{2})(?:-\d{2})?(?!\d)", text)
    if not match:
        return None
    year, month = int(match.group(1)), int(match.group(2))
    if not (1 <= month <= 12):
        return None
    return year, month


def is_stale(value: Any, report_date: date = REPORT_DATE) -> bool:
    ym = parse_price_date(value)
    if ym is None:
        return False
    months = (report_date.year * 12 + report_date.month) - (ym[0] * 12 + ym[1])
    return months > STALE_MONTHS


def has_artifact_evidence(obs: dict[str, Any]) -> bool:
    digest = str(obs.get("source_artifact_sha256") or "")
    classification = str(obs.get("evidence_classification") or "")
    url = str(obs.get("source_url") or "")
    return bool(
        re.fullmatch(r"[0-9a-f]{64}", digest)
        and classification.startswith("official_")
        and url.startswith(("https://", "http://"))
    )


def _placeholder_url(url: Any) -> bool:
    return not url or "..." in str(url)


def has_publishable_provenance(obs: dict[str, Any]) -> bool:
    if has_artifact_evidence(obs):
        return True
    sid = str(obs.get("source_id") or "")
    url = str(obs.get("source_url") or "")
    if _placeholder_url(url):
        return False
    if str(obs.get("confidence") or "") in ("verified", "official"):
        return True
    return sid.startswith(("R-INT-", "NEXUS", "CARAUTOPSY-PR"))


def _active(observations: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [o for o in observations or [] if not o.get("superseded_by")]


def _current_list_candidates(obs: list[dict[str, Any]], market: str) -> list[dict[str, Any]]:
    target = market.upper()
    out = []
    for o in _active(obs):
        if str(o.get("market") or "").upper() != target:
            continue
        if str(o.get("currency") or "EUR").upper() != "EUR":
            continue
        src_market = str(o.get("source_market") or "").strip().upper()
        if src_market and src_market != target:
            continue
        if o.get("kind") in ("historical", "foreign_reference_estimate", "promotional_observation"):
            continue
        if not loader.is_list_price(o.get("price_basis")):
            continue
        if _price_decimal(o.get("price_value"), "observation.price_value") <= 0:
            continue
        out.append(o)
    return out


def _existing_foreign_reference(obs: list[dict[str, Any]]) -> dict[str, Any] | None:
    candidates = []
    for o in _active(obs):
        basis = str(o.get("price_basis") or "").strip().lower()
        if basis == "bdp" or o.get("kind") == "foreign_reference_estimate":
            candidates.append(o)
    return candidates[-1] if candidates else None


def _historical_price(obs: list[dict[str, Any]], market: str) -> dict[str, Any] | None:
    active = _active(obs)
    for o in active:
        if str(o.get("market") or "").upper() != market.upper():
            continue
        if o.get("kind") == "historical" or str(o.get("price_basis") or "").lower() == "historical":
            return o
    return None


def ambiguous_config_ids(configurations: list[dict[str, Any]]) -> set[str]:
    """Same commercial identity with overlapping year applicability is ambiguous."""
    groups: dict[tuple[Any, ...], list[dict[str, Any]]] = defaultdict(list)
    for cfg in configurations:
        if str(cfg.get("powertrain") or "").upper() != "BEV":
            continue
        key = (
            str(cfg.get("make") or "").lower(),
            str(cfg.get("model") or "").lower(),
            str(cfg.get("generation") or "").lower(),
            " ".join(str(cfg.get("variant") or "").lower().split()),
            str(cfg.get("drivetrain") or "").upper(),
        )
        groups[key].append(cfg)
    ambiguous: set[str] = set()
    for group in groups.values():
        if len(group) < 2:
            continue
        spans = set()
        for cfg in group:
            start = cfg.get("model_year_from") or cfg.get("model_year")
            end = cfg.get("model_year_to")
            spans.add((start, end))
        # Distinct non-overlapping year spans (e.g. Tesla pre-Juniper 2021-2023 vs 2024-2025) are valid separate cars.
        if len(spans) == len(group):
            continue
        ambiguous.update(c["config_id"] for c in group)
    return ambiguous


def _conflicts(candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
    values = sorted({_decimal_text(_price_decimal(o.get("price_value"))) for o in candidates})
    if len(values) <= 1:
        return []
    return [
        {
            "price_value": _decimal_text(_price_decimal(o.get("price_value"))),
            "price_date": o.get("price_date"),
            "source_id": o.get("source_id"),
            "source_url": o.get("source_url"),
            "price_basis": o.get("price_basis"),
        }
        for o in candidates
    ]


def _candidate_obs(observations: list[dict[str, Any]], market: str) -> dict[str, Any] | None:
    candidates = _current_list_candidates(observations, market)
    if not candidates:
        return None
    def key(o: dict[str, Any]):
        raw_date = str(o.get("price_date") or "").strip()
        rank = raw_date if re.fullmatch(r"\d{4}-\d{2}(-\d{2})?", raw_date) else ""
        # When values do not conflict, a hash-verified official artifact is the
        # better carrier of the same price than a newer placeholder record.
        return (
            1 if has_artifact_evidence(o) else 0,
            rank,
            str(o.get("source_id") or ""),
            float(_price_decimal(o.get("price_value"))),
        )
    return max(candidates, key=key)


def classify_pair(
    cfg: dict[str, Any],
    market: str,
    *,
    ambiguous: bool,
    de_price_available: bool,
) -> dict[str, Any]:
    obs = cfg.get("market_observations") or []
    used = _is_used(cfg)
    candidates = _current_list_candidates(obs, market)
    conflicts = _conflicts(candidates)
    local = _candidate_obs(obs, market)
    bdp_obs = _existing_foreign_reference(obs)
    historical = _historical_price(obs, market)
    missing_fields: list[str] = []

    bdp_eligibility = BDP_INELIGIBLE
    bdp_reason = ""
    if used:
        bdp_reason = "historical_or_used_configuration"
    elif ambiguous:
        bdp_reason = "identity_ambiguous"
    elif local is not None:
        bdp_reason = "verified_local_price_available"
    elif bdp_obs is not None:
        src = str(bdp_obs.get("source_market") or "").strip().upper()
        if src and src != "AT":
            bdp_eligibility = BDP_ELIGIBLE
            bdp_reason = f"existing_{src}_reference"
        else:
            bdp_reason = "foreign_source_market_not_stated"
    elif de_price_available:
        bdp_eligibility = BDP_ELIGIBLE
        bdp_reason = "equivalent_verified_DE_local_price_available"
    else:
        bdp_reason = "no_equivalent_verified_foreign_market_price"

    if ambiguous:
        classification = IDENTITY_AMBIGUOUS
    elif conflicts:
        classification = SOURCE_CONFLICT
    elif used:
        classification = HISTORICAL_PRICE_ONLY if historical is not None else PRICE_MISSING
        if historical is None:
            missing_fields.append("historical_list_price")
    elif local is not None:
        date_text = str(local.get("price_date") or "").strip()
        if parse_price_date(date_text) is None:
            classification = LOCAL_PRICE_INCOMPLETE
            missing_fields.append("price_effective_date")
        elif is_stale(date_text):
            classification = LOCAL_PRICE_STALE
        elif not has_publishable_provenance(local):
            classification = LOCAL_PRICE_INCOMPLETE
            missing_fields.append("source_provenance")
        else:
            classification = VERIFIED_LOCAL_PRICE
        if _placeholder_url(local.get("source_url")):
            missing_fields.append("source_url")
    elif bdp_obs is not None:
        classification = FOREIGN_REFERENCE_AVAILABLE
    else:
        classification = PRICE_MISSING
        missing_fields.append("current_local_list_price")
        if bdp_eligibility == BDP_ELIGIBLE:
            missing_fields.append("authorized_bdp_reference_not_yet_recorded")

    if classification == HISTORICAL_PRICE_ONLY:
        bdp_eligibility = BDP_INELIGIBLE
        bdp_reason = "historical_or_used_configuration"
    if classification in (IDENTITY_AMBIGUOUS, SOURCE_CONFLICT):
        pass
    if classification not in (PRICE_MISSING, FOREIGN_REFERENCE_AVAILABLE):
        bdp_eligibility = BDP_INELIGIBLE if classification != FOREIGN_REFERENCE_AVAILABLE else bdp_eligibility

    if classification in (PRICE_MISSING, BDP_ELIGIBLE, SOURCE_CONFLICT, IDENTITY_AMBIGUOUS):
        priority = "P1"
    elif classification in (LOCAL_PRICE_INCOMPLETE, LOCAL_PRICE_STALE, FOREIGN_REFERENCE_AVAILABLE):
        priority = "P2"
    else:
        priority = "P3"

    existing_price = None
    if local is not None:
        existing_price = _decimal_text(_price_decimal(local.get("price_value")))
    elif historical is not None:
        existing_price = _decimal_text(_price_decimal(historical.get("price_value")))
    elif bdp_obs is not None:
        existing_price = _decimal_text(_price_decimal(bdp_obs.get("price_value")))

    chosen = local or historical or bdp_obs
    specs = cfg.get("specs") or {}
    battery = specs.get("battery_usable_kwh") or specs.get("battery_gross_kwh") or specs.get("battery_unspecified_kwh")
    commercial = " / ".join(p for p in (str(cfg.get("variant") or "").strip(), str(cfg.get("trim") or "").strip()) if p)
    return {
        "ca_id": cfg.get("_ca_id") or "",
        "config_id": cfg["config_id"],
        "manufacturer": cfg.get("make"),
        "model": cfg.get("model"),
        "generation": cfg.get("generation"),
        "commercial_version": commercial,
        "model_year": cfg.get("model_year"),
        "model_year_from": cfg.get("model_year_from"),
        "model_year_to": cfg.get("model_year_to"),
        "powertrain": cfg.get("powertrain"),
        "battery_capacity_kwh": battery,
        "drivetrain": cfg.get("drivetrain"),
        "target_market": market,
        "existing_price": existing_price,
        "existing_price_source": (chosen or {}).get("source_url") or (chosen or {}).get("source_id"),
        "existing_price_source_id": (chosen or {}).get("source_id"),
        "existing_price_basis": (chosen or {}).get("price_basis"),
        "existing_price_kind": (chosen or {}).get("kind"),
        "price_effective_date": (chosen or {}).get("price_date"),
        "price_classification": classification,
        "classification": classification,
        "missing_fields": missing_fields,
        "bdp_eligibility": bdp_eligibility,
        "bdp_ineligibility_reason": bdp_reason if bdp_eligibility != BDP_ELIGIBLE else "",
        "research_priority": priority,
        "section": "used" if used else "new",
        "market_status": cfg.get("market_status") or "",
        "identity_ambiguous": ambiguous,
        "conflict_observations": conflicts,
        "historical_price": _decimal_text(_price_decimal(historical.get("price_value"))) if historical else None,
        "published_authorized": False,
    }


def build_census(
    inventory: dict[str, Any],
    *,
    registry: dict[str, dict[str, Any]] | None = None,
    evidence: dict[str, Any] | None = None,
    report_date: date = REPORT_DATE,
) -> dict[str, Any]:
    configurations = [c for c in inventory.get("configurations") or []
                      if str(c.get("powertrain") or "").upper() == "BEV"]
    reg = registry if registry is not None else registry_lookup()
    ambiguous = ambiguous_config_ids(configurations)
    pairs: list[dict[str, Any]] = []
    for cfg in sorted(configurations, key=lambda item: item["config_id"]):
        cfg = dict(cfg)
        cfg["_ca_id"] = (reg.get(cfg["config_id"]) or {}).get("ca_id") or cfg.get("ca_id") or ""
        markets = {"AT"}
        for o in cfg.get("market_observations") or []:
            mk = str(o.get("market") or "").strip().upper()
            if mk:
                markets.add(mk)
        de_price = _candidate_obs(cfg.get("market_observations") or [], "DE")
        for market in sorted(markets, key=lambda m: (m != "AT", m)):
            pairs.append(classify_pair(
                cfg, market,
                ambiguous=cfg["config_id"] in ambiguous,
                de_price_available=de_price is not None,
            ))

    # Recompute stale with the requested report date for deterministic tests.
    if report_date != REPORT_DATE:
        for pair in pairs:
            if pair["price_classification"] == VERIFIED_LOCAL_PRICE and is_stale(pair.get("price_effective_date"), report_date):
                pair["price_classification"] = LOCAL_PRICE_STALE
                pair["classification"] = LOCAL_PRICE_STALE

    def metric_subset(items: list[dict[str, Any]]) -> dict[str, Any]:
        total = len(items)
        counts = Counter(item["price_classification"] for item in items)
        metrics = {
            "vehicle_market_pairs": total,
            "verified_current_local_prices": counts[VERIFIED_LOCAL_PRICE],
            "local_price_incomplete": counts[LOCAL_PRICE_INCOMPLETE],
            "local_price_stale": counts[LOCAL_PRICE_STALE],
            "verified_historical_prices": counts[HISTORICAL_PRICE_ONLY],
            "accepted_bdp_estimates": sum(1 for item in items
                if item["price_classification"] == FOREIGN_REFERENCE_AVAILABLE),
            "missing_prices": counts[PRICE_MISSING],
            "ambiguous_identities": counts[IDENTITY_AMBIGUOUS],
            "unresolved_source_conflicts": counts[SOURCE_CONFLICT],
        }
        return metrics

    at_pairs = [p for p in pairs if p["target_market"] == "AT"]
    all_metrics = metric_subset(pairs)
    at_metrics = metric_subset(at_pairs)
    rejected_sources = (evidence or {}).get("rejected_sources") or []
    rejected_observations = int((evidence or {}).get("rejected_observations_prior_batches") or 0) + sum(
        len(s.get("price_rows") or []) for s in rejected_sources
    )
    # Renamed by ROSETTA DACH-001: this only ever meant "price and full price date
    # are ready"; it did not check any CHRONOS technical input. The old key is
    # kept below as a deprecated alias for existing consumers.
    price_date_ready = sum(
        1 for p in at_pairs
        if p["section"] == "new"
        and p["price_classification"] == VERIFIED_LOCAL_PRICE
        and re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(p.get("price_effective_date") or ""))
    )
    publication_authorized = 0
    by_country: dict[str, Any] = {}
    for market in sorted({p["target_market"] for p in pairs}):
        by_country[market] = metric_subset([p for p in pairs if p["target_market"] == market])
    by_manufacturer: dict[str, Any] = {}
    for make in sorted({str(p["manufacturer"] or "") for p in at_pairs}):
        subset = [p for p in at_pairs if str(p["manufacturer"] or "") == make]
        by_manufacturer[make] = metric_subset(subset)

    summary = {
        "report_date": report_date.isoformat(),
        "canonical_configurations": len(configurations),
        "vehicle_market_pairs": len(pairs),
        "verified_current_local_prices": at_metrics["verified_current_local_prices"],
        "verified_current_local_prices_all_markets": all_metrics["verified_current_local_prices"],
        "verified_historical_prices": at_metrics["verified_historical_prices"],
        "verified_historical_prices_all_markets": all_metrics["verified_historical_prices"],
        "accepted_bdp_estimates": at_metrics["accepted_bdp_estimates"],
        "accepted_bdp_estimates_all_markets": all_metrics["accepted_bdp_estimates"],
        "missing_prices": at_metrics["missing_prices"],
        "missing_prices_all_markets": all_metrics["missing_prices"],
        "ambiguous_identities": at_metrics["ambiguous_identities"],
        "ambiguous_configurations": len(ambiguous),
        "rejected_observations": rejected_observations,
        "unresolved_source_conflicts": at_metrics["unresolved_source_conflicts"],
        "unresolved_source_conflicts_all_markets": all_metrics["unresolved_source_conflicts"],
        "price_date_ready_configurations": price_date_ready,
        "calculation_ready_configurations": price_date_ready,  # deprecated alias, same value
        "publication_authorized_configurations": publication_authorized,
        "publication_gate": "fail_closed_research_only_until_owner_attestation",
        "at_market": at_metrics,
        "all_markets": all_metrics,
        "by_country": by_country,
        "by_manufacturer_at": by_manufacturer,
        "classification_vocabulary": list(CLASSIFICATIONS),
    }
    census = {
        "schema_version": "price-atlas-census-1",
        "operation": "OPERATION PRICE ATLAS",
        "batch": (evidence or {}).get("census_batch") or "B001/B002-A",
        "summary": summary,
        "pairs": pairs,
    }
    # Per-market technical/complete readiness from the real CHRONOS requirements.
    summary["dach_readiness"] = build_dach_readiness(inventory, census)["summary"]
    return census


def _dach_summary(summary: dict[str, Any]) -> dict[str, Any]:
    """DACH readiness summary with zero defaults for older census documents."""
    empty = {"new_configurations": 0, "price_date_ready": 0, "technical_ready": 0, "tco_ready": 0}
    readiness = summary.get("dach_readiness") or {}
    return {market: {**empty, **(readiness.get(market) or {})} for market in DACH_MARKETS}


def dashboard_markdown(before: dict[str, Any], after: dict[str, Any] | None = None) -> str:
    b = before["summary"]
    a = (after or before)["summary"]
    br, ar = _dach_summary(b), _dach_summary(a)
    def pct(n: int, d: int) -> str:
        return f"{(100.0 * n / d):.1f}%" if d else "n/a"
    rows = [
        ("Canonical configurations", b["canonical_configurations"], a["canonical_configurations"], b["canonical_configurations"]),
        ("Vehicle-market pairs", b["vehicle_market_pairs"], a["vehicle_market_pairs"], b["vehicle_market_pairs"]),
        ("Verified current local prices (AT)", b["verified_current_local_prices"], a["verified_current_local_prices"], b["canonical_configurations"]),
        ("Verified historical prices (AT)", b["verified_historical_prices"], a["verified_historical_prices"], b["canonical_configurations"]),
        ("Accepted BDP estimates (AT)", b["accepted_bdp_estimates"], a["accepted_bdp_estimates"], b["canonical_configurations"]),
        ("Missing prices (AT)", b["missing_prices"], a["missing_prices"], b["canonical_configurations"]),
        ("Ambiguous identities (AT pairs)", b["ambiguous_identities"], a["ambiguous_identities"], b["canonical_configurations"]),
        ("Rejected observations", b["rejected_observations"], a["rejected_observations"], b["vehicle_market_pairs"]),
        ("Unresolved source conflicts (AT)", b["unresolved_source_conflicts"], a["unresolved_source_conflicts"], b["canonical_configurations"]),
        ("Price-date-ready configurations (AT)", b["price_date_ready_configurations"], a["price_date_ready_configurations"], b["canonical_configurations"]),
        ("Technical-ready configurations (AT)", br["AT"]["technical_ready"], ar["AT"]["technical_ready"], br["AT"]["new_configurations"]),
        ("TCO-ready configurations (AT)", br["AT"]["tco_ready"], ar["AT"]["tco_ready"], br["AT"]["new_configurations"]),
        ("Price-date-ready configurations (DE)", br["DE"]["price_date_ready"], ar["DE"]["price_date_ready"], br["DE"]["new_configurations"]),
        ("Technical-ready configurations (DE)", br["DE"]["technical_ready"], ar["DE"]["technical_ready"], br["DE"]["new_configurations"]),
        ("TCO-ready configurations (DE)", br["DE"]["tco_ready"], ar["DE"]["tco_ready"], br["DE"]["new_configurations"]),
        ("Publication-authorized configurations", b["publication_authorized_configurations"], a["publication_authorized_configurations"], b["canonical_configurations"]),
    ]
    lines = [
        "# PRICE ATLAS — Coverage Dashboard",
        "",
        f"Report date: {a['report_date']}. Denominators are kept constant between before and after.",
        "Publication gate: fail-closed; all ROSETTA observations remain research records.",
        "",
        "| Metric | Before | After | % Before | % After | Denominator |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for label, bv, av, den in rows:
        lines.append(f"| {label} | {bv} | {av} | {pct(bv, den)} | {pct(av, den)} | {den} |")
    lines += ["", "## By country (AT primary market plus existing observation markets)", "",
              "| Market | Pairs | Verified current local | Incomplete | Stale | Historical | BDP ref | Missing | Ambiguous | Conflicts |",
              "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for market, m in sorted(a["by_country"].items()):
        lines.append(f"| {market} | {m['vehicle_market_pairs']} | {m['verified_current_local_prices']} | {m['local_price_incomplete']} | {m['local_price_stale']} | {m['verified_historical_prices']} | {m['accepted_bdp_estimates']} | {m['missing_prices']} | {m['ambiguous_identities']} | {m['unresolved_source_conflicts']} |")
    lines += ["", "## By manufacturer — AT primary pairs", "",
              "| Manufacturer | Pairs | Verified current local | Incomplete | Stale | Historical | BDP ref | Missing | Ambiguous | Conflicts |",
              "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for make, m in sorted(a["by_manufacturer_at"].items()):
        lines.append(f"| {make} | {m['vehicle_market_pairs']} | {m['verified_current_local_prices']} | {m['local_price_incomplete']} | {m['local_price_stale']} | {m['verified_historical_prices']} | {m['accepted_bdp_estimates']} | {m['missing_prices']} | {m['ambiguous_identities']} | {m['unresolved_source_conflicts']} |")
    lines += ["", "Coverage is not 100% merely because every configuration has an explicit disposition. Historical prices stay historical references and are never current new-car or used-car valuations."]
    return "\n".join(lines) + "\n"


def _observation_projection(config_id: str, obs: dict[str, Any]) -> dict[str, Any]:
    """Map one inventory observation to the persisted market_observations schema."""
    source_ids = obs.get("source_ids") or [obs.get("source_id")]
    vat_status = obs.get("vat_status")
    if vat_status is None:
        vat_status = obs.get("tax_treatment")
    return {
        "config_id": config_id,
        "market": obs.get("market"),
        "price_value": Decimal(str(obs.get("price_value"))),
        "currency": obs.get("currency"),
        "price_basis": obs.get("price_basis") or None,
        "price_date": obs.get("price_date") or None,
        "vat_status": vat_status,
        "source_ids_json": json.dumps(source_ids, ensure_ascii=False),
        "source_market": obs.get("source_market") or None,
    }


def _decimal_key(value: Any) -> str:
    return format(Decimal(str(value)).normalize(), "f")


def _observation_key(projection: dict[str, Any]) -> tuple[Any, ...]:
    return (
        projection["config_id"],
        projection["market"],
        _decimal_key(projection["price_value"]),
        projection["currency"],
        projection["price_basis"],
        projection["price_date"],
        projection["source_ids_json"],
    )


def _iter_json_observations(inventory: dict[str, Any]):
    for cfg in inventory.get("configurations") or []:
        cid = cfg.get("config_id")
        for obs in cfg.get("market_observations") or []:
            if not obs.get("market"):
                continue
            yield cid, obs


def _validate_evidence(evidence: dict[str, Any], inventory: dict[str, Any], *, root: Path | None = None) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    base = Path(root) if root is not None else ROOT
    sources = {s["source_id"]: s for s in evidence.get("sources") or []}
    by_id = {c["config_id"]: c for c in inventory.get("configurations") or []}
    batch_code = str(evidence.get("batch_code") or "B002A")
    source_checks: list[dict[str, Any]] = []
    artifact_presence: dict[str, dict[str, bool]] = {}
    for sid, source in sources.items():
        for required in ("url", "document_title", "publisher", "market", "publication_date",
                         "effective_date", "retrieved_at", "artifact_path", "sha256", "pdf_page",
                         "currency", "tax_treatment", "price_conditions", "evidence_classification"):
            if not source.get(required):
                raise ValueError(f"source {sid} missing required field {required}")
        pdf_path = base / source["artifact_path"]
        pdf_exists = pdf_path.is_file()
        extracted_rel = source.get("extracted_text_path")
        extraction_declared = bool(extracted_rel or source.get("extracted_text_sha256"))
        extracted_path = base / extracted_rel if extracted_rel else None
        extracted_exists = bool(extracted_path and extracted_path.is_file())
        pdf_only = source.get("pdf_only_evidence") is True or source.get("evidence_contract") == "pdf_only"
        if pdf_only and extraction_declared:
            raise ValueError(f"source {sid}: pdf_only evidence contract declares extracted_text")
        if not pdf_exists and not extracted_exists:
            raise ValueError(f"source {sid}: both original_pdf and extracted_text unavailable")
        if pdf_only and not pdf_exists:
            raise ValueError(f"source {sid}: original_pdf missing for pdf_only evidence contract")
        if pdf_exists:
            actual = sha256_bytes(pdf_path.read_bytes())
            if actual != source["sha256"]:
                raise ValueError(f"source {sid}: original_pdf SHA-256 mismatch: {actual} != {source['sha256']}")
        if extracted_exists:
            if not source.get("extracted_text_sha256"):
                raise ValueError(f"source {sid}: extracted_text_sha256 missing for declared extracted_text")
            actual_text = sha256_bytes(extracted_path.read_bytes())
            if actual_text != source.get("extracted_text_sha256"):
                raise ValueError(f"source {sid}: extracted_text SHA-256 mismatch: {actual_text} != {source['extracted_text_sha256']}")
        else:
            if pdf_exists and not pdf_only:
                if extraction_declared:
                    raise ValueError(f"source {sid}: required extracted_text missing for declared required extraction")
                raise ValueError(f"source {sid}: required extracted_text missing and no permitted pdf_only contract is declared")
        if pdf_exists and extracted_exists:
            verification = "source_artifact+extracted_text"
        elif pdf_exists:
            verification = "source_artifact"
        else:
            verification = "extracted_text"
        if source["currency"] != "EUR" or source["market"] != "AT":
            raise ValueError(f"source {sid} is outside the accepted EUR/AT batch scope")
        if not str(source["evidence_classification"]).startswith("official_"):
            raise ValueError(f"source {sid} is not official manufacturer evidence")
        artifact_presence[sid] = {"pdf": pdf_exists, "extracted": extracted_exists}
        source_checks.append({
            "source_id": sid,
            "verified": True,
            "sha256": source["sha256"],
            "verification": verification,
            "original_artifact_available": pdf_exists,
            "extracted_text_sha256": source.get("extracted_text_sha256"),
            "extracted_text_verified": extracted_exists,
            "artifact_availability": (
                "original_pdf_and_extracted_text" if pdf_exists and extracted_exists
                else ("original_pdf_only" if pdf_exists else "extracted_text_only")
            ),
        })

    accepted: list[dict[str, Any]] = []
    for row in evidence.get("observations") or []:
        cid = row.get("config_id")
        cfg = by_id.get(cid)
        if cfg is None:
            raise ValueError(f"evidence references unknown config_id {cid}")
        if str(cfg.get("powertrain") or "").upper() != "BEV":
            raise ValueError(f"evidence references non-BEV config {cid}")
        if _is_used(cfg):
            raise ValueError(f"evidence references historical/used config {cid}")
        sid = row.get("source_id")
        source = sources.get(sid)
        if source is None:
            raise ValueError(f"observation references unknown source {sid}")
        dec = _price_decimal(row.get("price_value"), "evidence.price_value")
        value_text = _decimal_text(dec)
        if not re.fullmatch(r"\d+(?:\.\d+)?", value_text):
            raise ValueError(f"price precision unsupported for {cid}: {value_text}")
        market = str(row.get("market") or "").upper()
        if market != source["market"]:
            raise ValueError(f"market mismatch for {cid}: {market} vs {source['market']}")
        price_date = str(source["effective_date"]) if source.get("price_date_source") else str(row.get("price_date") or source["effective_date"])
        if not re.match(r"^\d{4}-\d{2}(-\d{2})?$", price_date):
            raise ValueError(f"invalid price date for {cid}: {price_date}")
        price_basis = "uvp_gross_listenpreis"
        if not loader.is_list_price(price_basis):
            raise ValueError("accepted list-price basis is not accepted by the existing loader")
        observation_id = "pa-" + sha256_bytes(canonical_json({
            "config_id": cid,
            "market": market,
            "source_id": sid,
            "variant_exact": row.get("variant_exact"),
            "price_value": value_text,
            "price_date": price_date,
            "price_basis": price_basis,
        }).encode("utf-8"))[:24]
        source_id_full = f"PRICE-ATLAS:{batch_code}:{sid}:{re.sub(r'[^a-z0-9]+', '-', str(row.get('variant_exact') or '').lower()).strip('-')}"
        obs = {
            "observation_id": observation_id,
            "market": market,
            "currency": source["currency"],
            "price_value": float(dec) if dec != dec.to_integral_value() else int(dec),
            "price_value_decimal": value_text,
            "source_price_precision": "source_stated_exact",
            "price_date": price_date,
            "price_basis": price_basis,
            "kind": "verified_local_list_price",
            "confidence": "official",
            "source_id": source_id_full,
            "source_ids": [source_id_full],
            "source_url": source["url"],
            "source_market": source["market"],
            "source_document_title": source["document_title"],
            "source_publisher": source["publisher"],
            "source_publication_date": source["publication_date"],
            "source_effective_date": source["effective_date"],
            "retrieved_at": source["retrieved_at"],
            "source_page": source["pdf_page"],
            "source_section": source["section"],
            "source_currency": source["currency"],
            "tax_treatment": source["tax_treatment"],
            "price_conditions": source["price_conditions"],
            "evidence_classification": source["evidence_classification"],
            "source_artifact_sha256": source["sha256"],
            "source_artifact_path": source["artifact_path"],
            "source_artifact_available": artifact_presence.get(sid, {}).get("pdf", False),
            "source_extracted_text_sha256": source.get("extracted_text_sha256"),
            "source_extracted_text_available": artifact_presence.get(sid, {}).get("extracted", False),
            "variant_exact": row.get("variant_exact"),
            "publication_authorized": False,
            "rights_status": "research_only",
        }
        accepted.append({"config_id": cid, "observation": obs, "variant_exact": row.get("variant_exact")})
    return accepted, source_checks


def apply_evidence(
    inventory: dict[str, Any],
    evidence: dict[str, Any],
    *,
    dry_run: bool = True,
    root: Path | None = None,
) -> dict[str, Any]:
    """Validate evidence and append accepted observations in memory; pure and fail-closed."""
    accepted, source_checks = _validate_evidence(evidence, inventory, root=root)
    working = copy.deepcopy(inventory)
    by_id = {c["config_id"]: c for c in working.get("configurations") or []}
    added: list[dict[str, Any]] = []
    duplicates: list[dict[str, Any]] = []
    for item in accepted:
        cfg = by_id[item["config_id"]]
        obs_list = cfg.setdefault("market_observations", [])
        new = item["observation"]
        duplicate = False
        for existing in obs_list:
            if existing.get("observation_id") and existing.get("observation_id") == new["observation_id"]:
                duplicate = True
                break
            if (
                str(existing.get("market") or "").upper() == new["market"]
                and str(existing.get("source_id") or "") == new["source_id"]
                and str(existing.get("price_value")) == str(new["price_value"])
                and str(existing.get("price_date") or "") == new["price_date"]
                and str(existing.get("price_basis") or "") == new["price_basis"]
            ):
                duplicate = True
                break
        if duplicate:
            duplicates.append({"config_id": item["config_id"], "observation_id": new["observation_id"],
                               "source_id": new["source_id"]})
            continue
        obs_list.append(new)
        added.append({"config_id": item["config_id"], "observation_id": new["observation_id"],
                      "source_id": new["source_id"], "variant_exact": item["variant_exact"],
                      "price_value": new["price_value_decimal"], "price_date": new["price_date"]})
    return {
        "dry_run": dry_run,
        "sources_verified": len(source_checks),
        "source_checks": source_checks,
        "accepted_observations": len(accepted),
        "added_observations": len(added),
        "duplicates_rejected": len(duplicates),
        "added": sorted(added, key=lambda x: (x["config_id"], x["observation_id"])),
        "duplicates": duplicates,
        "inventory": working,
    }


def _find_db_matches(conn: sqlite3.Connection, projection: dict[str, Any]) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT id, market, price_value, currency, price_basis, price_date, vat_status, "
        "source_ids_json, source_market FROM market_observations "
        "WHERE config_id=? AND market=? AND currency=? AND source_ids_json=?",
        (projection["config_id"], projection["market"], projection["currency"], projection["source_ids_json"]),
    ).fetchall()
    cols = ("id", "market", "price_value", "currency", "price_basis", "price_date",
            "vat_status", "source_ids_json", "source_market")
    matches = []
    for row in rows:
        rec = dict(zip(cols, row))
        if (rec["price_basis"] or None) != projection["price_basis"]:
            continue
        if (rec["price_date"] or None) != projection["price_date"]:
            continue
        if _decimal_key(rec["price_value"]) != _decimal_key(projection["price_value"]):
            continue
        matches.append(rec)
    return matches


def _sync_one(conn: sqlite3.Connection, projection: dict[str, Any]) -> tuple[str, Any]:
    matches = _find_db_matches(conn, projection)
    if len(matches) > 1:
        return "ambiguous", [m["id"] for m in matches]
    if len(matches) == 1:
        row = matches[0]
        diffs: dict[str, Any] = {}
        if row["vat_status"] != projection["vat_status"]:
            diffs["vat_status"] = projection["vat_status"]
        if row["source_market"] != projection["source_market"]:
            diffs["source_market"] = projection["source_market"]
        if not diffs:
            return "unchanged", row["id"]
        assignments = ", ".join(f"{column}=?" for column in diffs)
        conn.execute(
            f"UPDATE market_observations SET {assignments} WHERE id=?",
            (*diffs.values(), row["id"]),
        )
        return "updated", row["id"]
    cur = conn.execute(
        "INSERT INTO market_observations (config_id, market, price_value, currency, price_basis, "
        "price_date, vat_status, source_ids_json, source_market) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            projection["config_id"], projection["market"], float(projection["price_value"]),
            projection["currency"], projection["price_basis"], projection["price_date"],
            projection["vat_status"], projection["source_ids_json"], projection["source_market"],
        ),
    )
    return "inserted", cur.lastrowid


def sync_inventory_db(
    item: dict[str, Any],
    obs: dict[str, Any],
    db_path: Path = INVENTORY_DB,
    *,
    conn: sqlite3.Connection | None = None,
) -> bool:
    """Idempotently insert or reconcile one observation in market_observations.

    Existing rows are matched uniquely by the persisted observation key. Only
    individually matched rows are updated (vat_status/source_market); collisions
    (multiple matching rows) are left untouched and return False.
    """
    projection = _observation_projection(item["config_id"], obs)
    if conn is not None:
        status, _ = _sync_one(conn, projection)
        return status in ("inserted", "updated")
    if not Path(db_path).exists():
        return False
    own = sqlite3.connect(str(db_path))
    try:
        own.execute("PRAGMA foreign_keys = ON")
        status, _ = _sync_one(own, projection)
        if status in ("inserted", "updated"):
            own.commit()
        return status in ("inserted", "updated")
    finally:
        own.close()


def reconcile_sqlite(inventory: dict[str, Any], db_path: Path = INVENTORY_DB) -> dict[str, Any]:
    """Reconcile all inventory observations to the existing research SQLite schema."""
    stats = {"inserted": 0, "updated": 0, "unchanged": 0, "ambiguous": 0,
             "ambiguous_collisions": [], "updated_fields": []}
    if not Path(db_path).exists():
        return stats
    conn = sqlite3.connect(str(db_path))
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("BEGIN IMMEDIATE")
        for cid, obs in _iter_json_observations(inventory):
            projection = _observation_projection(cid, obs)
            status, detail = _sync_one(conn, projection)
            stats[status] += 1
            if status == "ambiguous":
                stats["ambiguous_collisions"].append({
                    "config_id": cid,
                    "market": projection["market"],
                    "price_value": _decimal_key(projection["price_value"]),
                    "price_date": projection["price_date"],
                    "source_ids_json": projection["source_ids_json"],
                    "matched_row_ids": detail,
                })
            elif status == "updated":
                matches = _find_db_matches(conn, projection)
                stats["updated_fields"].append({
                    "config_id": cid,
                    "row_id": detail,
                    "source_market": projection["source_market"],
                    "vat_status": projection["vat_status"],
                })
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    return stats


def audit_parity(inventory: dict[str, Any], db_path: Path = INVENTORY_DB) -> dict[str, Any]:
    """Read-only multiset parity audit of inventory observations vs SQLite."""
    jp_list = [_observation_projection(cid, obs) for cid, obs in _iter_json_observations(inventory)]
    if not Path(db_path).exists():
        raise FileNotFoundError(f"research SQLite database not found: {db_path}")
    conn = sqlite3.connect(f"file:{Path(db_path).as_posix()}?mode=ro", uri=True)
    try:
        rows = conn.execute(
            "SELECT id, config_id, market, price_value, currency, price_basis, price_date, "
            "vat_status, source_ids_json, source_market FROM market_observations ORDER BY id"
        ).fetchall()
        integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
        fk_violations = len(conn.execute("PRAGMA foreign_key_check").fetchall())
    finally:
        conn.close()
    cols = ("id", "config_id", "market", "price_value", "currency", "price_basis",
            "price_date", "vat_status", "source_ids_json", "source_market")
    db_projs = []
    for row in rows:
        rec = dict(zip(cols, row))
        rec["price_value"] = Decimal(str(rec["price_value"]))
        db_projs.append(rec)
    jg: dict[tuple[Any, ...], list[dict[str, Any]]] = defaultdict(list)
    dg: dict[tuple[Any, ...], list[dict[str, Any]]] = defaultdict(list)
    for proj in jp_list:
        jg[_observation_key(proj)].append(proj)
    for proj in db_projs:
        dg[_observation_key(proj)].append(proj)
    missing: list[dict[str, Any]] = []
    unexpected: list[dict[str, Any]] = []
    ambiguous: list[dict[str, Any]] = []
    field_mismatches: list[dict[str, Any]] = []
    unexplained_nulls: list[dict[str, Any]] = []
    all_keys = sorted(set(jg) | set(dg), key=lambda k: tuple(str(x) for x in k))
    for k in all_keys:
        js = jg.get(k, [])
        ds = dg.get(k, [])
        if len(js) != len(ds):
            if len(js) > len(ds):
                missing.append({"key": list(k), "missing": len(js) - len(ds)})
            else:
                unexpected.append({"key": list(k), "unexpected": len(ds) - len(js)})
        if len(js) > 1 or len(ds) > 1:
            ambiguous.append({"key": list(k), "json_count": len(js), "sqlite_count": len(ds)})
        for j, d in zip(js, ds):
            for field in ("vat_status", "source_market"):
                if j[field] != d[field]:
                    entry = {
                        "config_id": j["config_id"], "market": j["market"],
                        "price_value": _decimal_key(j["price_value"]), "price_date": j["price_date"],
                        "source_ids_json": j["source_ids_json"], "field": field,
                        "json": j[field], "sqlite": d[field], "sqlite_row_id": d["id"],
                    }
                    field_mismatches.append(entry)
                    if j[field] is not None and d[field] is None:
                        unexplained_nulls.append(entry)
    active: dict[tuple[Any, ...], list[dict[str, Any]]] = defaultdict(list)
    for cid, obs in _iter_json_observations(inventory):
        if obs.get("superseded_by"):
            continue
        proj = _observation_projection(cid, obs)
        identity = (
            proj["config_id"], proj["market"], _decimal_key(proj["price_value"]),
            proj["currency"], proj["price_basis"], proj["price_date"], proj["source_market"],
        )
        active[identity].append(proj)
    duplicate_active_groups = [
        {"identity": list(identity), "count": len(items),
         "source_ids": [i["source_ids_json"] for i in items]}
        for identity, items in active.items() if len(items) > 1
    ]
    return {
        "TOTAL_JSON_OBSERVATIONS": len(jp_list),
        "TOTAL_SQLITE_OBSERVATIONS": len(db_projs),
        "MISSING_SQLITE_ROWS": sum(x["missing"] for x in missing),
        "UNEXPECTED_SQLITE_ROWS": sum(x["unexpected"] for x in unexpected),
        "AMBIGUOUS_MATCHES": len(ambiguous),
        "FIELD_MISMATCHES": len(field_mismatches),
        "UNEXPLAINED_NULL_VALUES": len(unexplained_nulls),
        "DUPLICATE_ACTIVE_OBSERVATIONS": sum(x["count"] for x in duplicate_active_groups),
        "duplicate_active_groups": len(duplicate_active_groups),
        "integrity_check": integrity,
        "foreign_key_violations": fk_violations,
        "schema_projection_fields": ["config_id", "market", "price_value", "currency",
                                     "price_basis", "price_date", "vat_status", "source_ids_json",
                                     "source_market"],
        "legitimate_projection_rules": {
            "vat_status": "JSON vat_status, else tax_treatment; NULL when neither is stated",
            "source_market": "JSON source_market; NULL when absent (foreign/local market not inferred from market)",
            "source_ids_json": "JSON source_ids, else [source_id]",
        },
        "details": {
            "missing": missing,
            "unexpected": unexpected,
            "ambiguous": ambiguous,
            "field_mismatches": field_mismatches,
            "unexplained_nulls": unexplained_nulls,
            "duplicate_active_groups": duplicate_active_groups,
        },
    }



def rebuild_csv(inventory: dict[str, Any], inventory_bytes: bytes, csv_path: Path = CSV) -> dict[str, Any]:
    rows = loader.build_rows(
        inventory,
        sha256_bytes(inventory_bytes),
        registry_path=REGISTRY,
        master=None,
    )
    missing = [row["config_id"] for row in rows if not row.get("ca_id")]
    if missing:
        raise ValueError(f"registry binding missing for configurations: {missing[:5]}")
    text = loader.csv_text(rows)
    Path(csv_path).write_text(text, encoding="utf-8", newline="\n")
    return {"rows": len(rows), "csv_sha256": sha256_bytes(text.encode("utf-8")), "rows_with_at_price": sum(1 for r in rows if r.get("at_price_eur"))}


def _receipt(before: dict[str, Any], after: dict[str, Any], ingest: dict[str, Any],
             inventory_sha: str, csv_info: dict[str, Any], sqlite_sha: str,
             batch: str = "B002-A", reconciliation: dict[str, Any] | None = None,
             parity: dict[str, Any] | None = None) -> dict[str, Any]:
    receipt = {
        "operation": "OPERATION PRICE ATLAS",
        "batch": batch,
        "inventory_sha256": inventory_sha,
        "csv_sha256": csv_info["csv_sha256"],
        "sqlite_sha256": sqlite_sha,
        "sources_verified": ingest["sources_verified"],
        "accepted_observations": ingest["accepted_observations"],
        "added_observations": ingest["added_observations"],
        "duplicates_rejected": ingest["duplicates_rejected"],
        "coverage_before": before["summary"],
        "coverage_after": after["summary"],
        "added": ingest["added"],
        "database_revision_note": "Tracked research inventory JSON, tracked research carautopsy.db market_observations parity rows, and committed ROSETTA CSV projection regenerated; live master DB not modified.",
    }
    if reconciliation is not None:
        receipt["sqlite_reconciliation"] = reconciliation
    if parity is not None:
        receipt["parity_audit"] = parity
    return receipt


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="PRICE ATLAS census and evidence ingestion")
    parser.add_argument("mode", choices=("census", "dry-run", "apply", "parity", "reconcile"))
    parser.add_argument("--inventory", type=Path, default=INVENTORY)
    parser.add_argument("--evidence", type=Path, default=EVIDENCE)
    parser.add_argument("--out-dir", type=Path, default=OUT_DIR)
    parser.add_argument("--db", type=Path, default=INVENTORY_DB, help="research SQLite DB path")
    parser.add_argument("--csv", type=Path, default=CSV, help="ROSETTA CSV projection path")
    parser.add_argument("--no-db", action="store_true", help="do not mirror/reconcile observations into the tracked research SQLite DB")
    args = parser.parse_args(argv)

    inventory = load_inventory(args.inventory)
    evidence = json.loads(args.evidence.read_text(encoding="utf-8")) if args.evidence.exists() else {}
    before = build_census(inventory, evidence=evidence)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    if args.mode == "census":
        (args.out_dir / "b001_census.json").write_text(json.dumps(before, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        (args.out_dir / "b001_dashboard.md").write_text(dashboard_markdown(before), encoding="utf-8")
        readiness = build_dach_readiness(inventory, before)
        (args.out_dir / "dach_readiness.json").write_text(
            json.dumps(readiness, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({**{k: before["summary"][k] for k in (
            "canonical_configurations", "vehicle_market_pairs", "verified_current_local_prices",
            "missing_prices", "ambiguous_identities", "unresolved_source_conflicts",
            "price_date_ready_configurations", "publication_authorized_configurations")},
            "dach_readiness": readiness["summary"]}, indent=2))
        return 0
    if args.mode == "parity":
        audit = audit_parity(inventory, args.db)
        (args.out_dir / "b012_parity_audit.json").write_text(
            json.dumps(audit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        print(json.dumps({k: v for k, v in audit.items() if k not in ("details", "legitimate_projection_rules", "schema_projection_fields")}, indent=2))
        return 0
    if args.mode == "reconcile":
        reconciliation = reconcile_sqlite(inventory, args.db)
        audit = audit_parity(inventory, args.db)
        (args.out_dir / "b012_parity_audit.json").write_text(
            json.dumps({"reconciliation": reconciliation, "parity_audit": audit}, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        print(json.dumps({"reconciliation": {k: v for k, v in reconciliation.items() if k != "updated_fields"},
                          "parity": {k: v for k, v in audit.items() if k not in ("details", "legitimate_projection_rules", "schema_projection_fields")}}, indent=2))
        return 0

    ingest = apply_evidence(inventory, evidence, dry_run=args.mode == "dry-run")
    if args.mode == "dry-run":
        receipt = {
            "mode": "dry-run",
            "would_add": ingest["added_observations"],
            "duplicates_rejected": ingest["duplicates_rejected"],
            "sources_verified": ingest["sources_verified"],
            "added": ingest["added"],
            "coverage_before": before["summary"],
        }
        (args.out_dir / (evidence.get("dry_run_receipt_file") or "b005_dry_run_receipt.json")).write_text(
            json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        print(json.dumps({"dry_run": True, "would_add": ingest["added_observations"],
                          "duplicates_rejected": ingest["duplicates_rejected"],
                          "sources_verified": ingest["sources_verified"]}, indent=2))
        return 0

    working = ingest["inventory"]
    inv_bytes = write_inventory(args.inventory, working)
    inv_sha = sha256_bytes(inv_bytes)
    csv_info = rebuild_csv(working, inv_bytes, args.csv)
    reconciliation = None
    parity = None
    if not args.no_db:
        reconciliation = reconcile_sqlite(working, args.db)
        parity = audit_parity(working, args.db)
    sqlite_sha = sha256_bytes(args.db.read_bytes()) if args.db.exists() else ""
    after = build_census(working, evidence=evidence)
    (args.out_dir / "b001_census.json").write_text(json.dumps(after, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (args.out_dir / "b001_dashboard.md").write_text(dashboard_markdown(before, after), encoding="utf-8")
    receipt = _receipt(before, after, ingest, inv_sha, csv_info, sqlite_sha,
                       batch=str(evidence.get("batch") or "B002-A"),
                       reconciliation=reconciliation, parity=parity)
    (args.out_dir / (evidence.get("receipt_file") or "b005_integration_receipt.json")).write_text(
        json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps({
        "added": ingest["added_observations"],
        "duplicates_rejected": ingest["duplicates_rejected"],
        "before": {k: before["summary"][k] for k in ("verified_current_local_prices", "missing_prices", "ambiguous_identities", "unresolved_source_conflicts")},
        "after": {k: after["summary"][k] for k in ("verified_current_local_prices", "missing_prices", "ambiguous_identities", "unresolved_source_conflicts")},
        "inventory_sha256": inv_sha,
        "csv_sha256": csv_info["csv_sha256"],
        "sqlite_reconciliation": ({k: v for k, v in reconciliation.items() if k != "updated_fields"} if reconciliation else None),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
