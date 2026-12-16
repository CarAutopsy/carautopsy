#!/usr/bin/env python3
"""OPERATION GULF deterministic research intake (FALCON B002 / OASIS B003 / B001).

Validates and stages GCC vehicle-market and statutory-cost research records
submitted as JSONL, a single JSON object/array, or Markdown (fenced ```jsonl
blocks and pipe tables with dotted canonical column names; see
research/gulf/README.md). This tool:

* never writes the production inventory or database (read-only canonical index;
  output paths under data/inventory are refused),
* never converts currency and never rounds money (Decimal only; excess
  precision for the market exponent is rejected),
* separates canonical vehicle specifications from country-specific market
  observations (local trim, price, VAT basis, distributor warranty),
* reuses an existing canonical ``config_id`` only when equivalence is proven
  (single candidate, no conflicting comparable specification),
* quarantines regional variants, ambiguous identities, conflicting
  specifications, incomplete/non-official provenance and temporary ca.tmp ids,
* is deterministic and idempotent: identical inputs produce byte-identical
  staging outputs, and re-merging the same records is a counted no-op
  (duplicate rejection, never double-append).

Synthetic fixtures must set ``test_only: true``; such records are staged in a
separate test-only bucket and can never become accepted evidence.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CANONICAL_INDEX = ROOT / "data/inventory/consolidated_vehicle_inventory.json"
DEFAULT_MARKETS = ROOT / "research/gulf/gcc_markets.json"
SCHEMA_VERSION = "gulf-intake-1"

RECORD_VEHICLE = "vehicle_market_observation"
RECORD_COST = "statutory_cost_pack"

# Dispositions
ACCEPTED = "ACCEPTED"
QUARANTINED = "QUARANTINED"
REJECTED = "REJECTED"
TEST_ONLY = "TEST_ONLY"

# Quarantine / reject reason codes (stable; used in reports and tests)
Q_AMBIGUOUS_IDENTITY = "AMBIGUOUS_IDENTITY"
Q_CONFLICTING_SPECIFICATION = "CONFLICTING_SPECIFICATION"
Q_REGIONAL_VARIANT = "REGIONAL_VARIANT"
Q_INCOMPLETE_PROVENANCE = "INCOMPLETE_PROVENANCE"
Q_NON_OFFICIAL_SOURCE = "NON_OFFICIAL_SOURCE"
Q_UNKNOWN_CANONICAL_ID = "UNKNOWN_CANONICAL_ID"
Q_TEMPORARY_CA_ID = "TEMPORARY_CA_ID"
Q_CA_ID_MISMATCH = "CA_ID_MISMATCH"
Q_UNKNOWN_POWERTRAIN = "UNKNOWN_POWERTRAIN"
R_DUPLICATE_SUBMISSION_ID = "DUPLICATE_SUBMISSION_ID"
R_DUPLICATE_SUBMISSION_CONFLICT = "DUPLICATE_SUBMISSION_CONFLICT"
R_INVALID_RECORD = "INVALID_RECORD"
R_CURRENCY_MARKET_MISMATCH = "CURRENCY_MARKET_MISMATCH"
R_PRICE_PRECISION = "PRICE_PRECISION"
R_PRICE_MINOR_MISMATCH = "PRICE_MINOR_MISMATCH"
R_INVALID_AMOUNT = "INVALID_AMOUNT"

POWERTRAIN_MAP = {
    "bev": "BEV", "electric": "BEV", "elektro": "BEV", "battery-electric": "BEV",
    "elektrizitaet": "BEV", "strom": "BEV",
    "phev": "PHEV", "plug-in hybrid": "PHEV", "plug-in-hybrid": "PHEV",
    "hev": "HEV", "hybrid": "HEV", "full hybrid": "HEV", "full-hybrid": "HEV",
    "mhev": "MHEV", "mild hybrid": "MHEV", "mild-hybrid": "MHEV",
    "erev": "EREV", "reev": "EREV", "range extender": "EREV",
    "ice": "ICE", "ice petrol": "ICE", "petrol": "ICE", "benzin": "ICE",
    "ice_petrol": "ICE", "ice diesel": "ICE", "diesel": "ICE",
}
ALLOWED_POWERTRAINS = {"ICE", "HEV", "PHEV", "BEV", "MHEV", "EREV"}

# Canonical spec fields an intake record may assert/comparison may use.
# Consumption is comparable only under its stated standard (see map_specs).
SPEC_ALIASES = {
    "battery_usable_kwh": "battery_usable_kwh",
    "battery_gross_kwh": "battery_gross_kwh",
    "battery_kwh": "battery_unspecified_kwh",
    "electric_peak_power_kw": "electric_peak_power_kw",
    "electric_continuous_power_kw": "electric_continuous_power_kw",
    "system_power_kw": "system_power_kw",
    "combustion_power_kw": "combustion_power_kw",
    "engine_displacement_cm3": "engine_displacement_cm3",
    "curb_weight_kg": "curb_weight_kg",
    "gross_vehicle_weight_kg": "gross_vehicle_weight_kg",
}
COMPARABLE_SPEC_FIELDS = tuple(SPEC_ALIASES.values())
# Relative tolerance for provenance-grade spec equivalence (documented in FIELD_MAPPING.md).
SPEC_REL_TOLERANCE = Decimal("0.001")

PROVENANCE_REQUIRED = ("source_id", "source_url", "retrieval_date", "source_sha256", "publisher", "evidence_classification")
VEHICLE_RESEARCH_FIELDS = (
    "vehicle.generation", "vehicle.model_year", "vehicle.drivetrain",
    "vehicle.specs.battery_usable_kwh", "vehicle.specs.battery_gross_kwh",
    "market_observation.price", "market_observation.vat_inclusion",
    "market_observation.effective_date", "market_observation.warranty.years",
)
COST_ITEM_RESEARCH_FIELDS = ("amount", "unit", "effective_from", "authority")

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_CA_ID_RE = re.compile(r"^ca\.[a-z0-9.]+$")
_SLUG_STRIP_RE = re.compile(r"[^a-z0-9]+")


def canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def slugify(value: Any) -> str:
    text = unicodedata.normalize("NFKD", str(value or ""))
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return _SLUG_STRIP_RE.sub("-", text.lower()).strip("-")


def normalise_powertrain(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip().lower()
    if text in POWERTRAIN_MAP:
        return POWERTRAIN_MAP[text]
    upper = text.upper()
    return upper if upper in ALLOWED_POWERTRAINS else None


def load_markets(path: Path = DEFAULT_MARKETS) -> dict[str, dict[str, Any]]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    markets = data.get("markets")
    if not isinstance(markets, dict) or not markets:
        raise ValueError(f"{path}: missing 'markets' object")
    for code, row in markets.items():
        if not re.fullmatch(r"[A-Z]{2}", code) or not re.fullmatch(r"[A-Z]{3}", str(row.get("currency", ""))):
            raise ValueError(f"{path}: invalid market/currency entry for {code!r}")
        if row.get("minor_exponent") not in (0, 2, 3):
            raise ValueError(f"{path}: unsupported minor_exponent for {code}")
    return markets


def load_canonical_index(path: Path = DEFAULT_CANONICAL_INDEX) -> dict[str, Any]:
    """Read the consolidated ROSETTA inventory read-only. Never mutated by intake."""
    return json.loads(Path(path).read_text(encoding="utf-8"))


def load_ca_registry(path: Path | None) -> dict[str, str]:
    """Optional FINGERPRINT registry (config_id -> ca_id), #423 shape. Empty if absent."""
    if path is None:
        return {}
    out: dict[str, str] = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        rec = json.loads(line)
        ca_id, cfg = rec.get("ca_id"), rec.get("current_config_id") or rec.get("config_id")
        if ca_id and cfg:
            out[str(cfg)] = str(ca_id)
    return out


class CanonicalIndex:
    """Deterministic in-memory index over consolidated-inventory configurations."""

    def __init__(self, inventory: dict[str, Any]):
        self.configurations = list(inventory.get("configurations") or [])
        self.by_id: dict[str, dict[str, Any]] = {}
        self.by_key: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
        self.gcc_observations = 0
        for cfg in self.configurations:
            cid = cfg.get("config_id")
            if cid:
                self.by_id[str(cid)] = cfg
            make_slug = str(cfg.get("make_slug") or slugify(cfg.get("make")))
            model_slug = str(cfg.get("model_slug") or slugify(cfg.get("model")))
            if make_slug and model_slug:
                self.by_key[(make_slug, model_slug)].append(cfg)
            for obs in cfg.get("market_observations") or []:
                if str(obs.get("market") or "").upper() in GCC_MARKET_CODES:
                    self.gcc_observations += 1

    def candidates(self, vehicle: dict[str, Any]) -> list[dict[str, Any]]:
        make_slug = slugify(vehicle.get("make"))
        model_slug = slugify(vehicle.get("model"))
        return list(self.by_key.get((make_slug, model_slug), []))


GCC_MARKET_CODES = frozenset({"AE", "SA", "QA", "KW", "BH", "OM"})


def _decimal(value: Any) -> Decimal | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        dec = Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None
    return dec if dec.is_finite() else None


def _decimal_text(dec: Decimal) -> str:
    text = format(dec, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text


def _amount_minor(major: Any, minor: Any, exponent: int) -> tuple[int | None, str | None, list[str]]:
    """Return (minor, major_decimal_text, errors). Never rounds."""
    errors: list[str] = []
    major_dec = _decimal(major) if major is not None else None
    if major is not None and major_dec is None:
        errors.append(R_INVALID_AMOUNT)
        return None, None, errors
    if major_dec is not None and major_dec <= 0:
        errors.append(R_INVALID_AMOUNT)
    computed_minor: int | None = None
    if major_dec is not None:
        scaled = major_dec * (Decimal(10) ** exponent)
        if scaled != scaled.to_integral_value():
            errors.append(R_PRICE_PRECISION)
        else:
            computed_minor = int(scaled)
    if minor is not None:
        if isinstance(minor, bool) or not isinstance(minor, int):
            errors.append(R_INVALID_AMOUNT)
            return None, None, errors
        if minor <= 0:
            errors.append(R_INVALID_AMOUNT)
        if computed_minor is not None and computed_minor != minor:
            errors.append(R_PRICE_MINOR_MISMATCH)
        computed_minor = int(minor)
        if major_dec is None:
            major_dec = Decimal(minor) / (Decimal(10) ** exponent)
    if errors:
        return None, None, errors
    return computed_minor, (_decimal_text(major_dec) if major_dec is not None else None), errors


def map_specs(raw_specs: Any) -> tuple[dict[str, Any], list[str]]:
    """Map submitted specs to canonical field names, preserving consumption standard."""
    assertions: dict[str, Any] = {}
    if not isinstance(raw_specs, dict):
        return assertions, []
    for submitted, canonical in SPEC_ALIASES.items():
        value = raw_specs.get(submitted)
        if value is not None:
            assertions[canonical] = value
    value, unit, standard = raw_specs.get("consumption_value"), raw_specs.get("consumption_unit"), raw_specs.get("consumption_standard")
    if value is not None and unit and standard:
        std = str(standard).strip().upper()
        if std == "WLTP" and unit == "kwh_100km":
            assertions["wltp_consumption_kwh_100km"] = value
        elif std == "WLTP" and unit == "l_100km":
            assertions["wltp_consumption_l_100km"] = value
        else:
            # Different test standard: kept as a labelled assertion, never merged into WLTP.
            key = f"consumption_{slugify(std)}_{unit}"
            assertions[key] = value
    elif value is not None:
        assertions["consumption_unlabelled"] = value
    if raw_specs.get("range_km") is not None:
        std = str(raw_specs.get("range_standard") or "").strip().upper()
        if std == "WLTP":
            assertions["wltp_range_km"] = raw_specs["range_km"]
        else:
            assertions[f"range_{slugify(std) or 'unlabelled'}_km"] = raw_specs["range_km"]
    return assertions, [k for k in COMPARABLE_SPEC_FIELDS if k in assertions]


def _spec_conflicts(submitted: dict[str, Any], comparable: list[str], canonical_cfg: dict[str, Any]) -> list[dict[str, Any]]:
    canonical_specs = canonical_cfg.get("specs") or {}
    # v2 vehicle_config style keys are tolerated if a future index carries them flat.
    merged = dict(canonical_specs)
    for key in COMPARABLE_SPEC_FIELDS + ("wltp_consumption_kwh_100km", "wltp_consumption_l_100km", "wltp_range_km"):
        if key in canonical_cfg and merged.get(key) is None:
            merged[key] = canonical_cfg[key]
    conflicts: list[dict[str, Any]] = []
    for field in comparable:
        sub_dec, can_dec = _decimal(submitted.get(field)), _decimal(merged.get(field))
        if sub_dec is None or can_dec is None:
            continue
        tolerance = max(abs(can_dec) * SPEC_REL_TOLERANCE, Decimal("1e-9"))
        if abs(sub_dec - can_dec) > tolerance:
            conflicts.append({"field": field, "submitted": _decimal_text(sub_dec), "canonical": _decimal_text(can_dec)})
    return conflicts


def _provenance_gaps(record: dict[str, Any]) -> list[str]:
    prov = record.get("provenance") or {}
    gaps: list[str] = []
    for field in PROVENANCE_REQUIRED:
        value = prov.get(field)
        if value is None or (isinstance(value, str) and not value.strip()):
            gaps.append(f"provenance.{field}")
    url = str(prov.get("source_url") or "")
    if url and not url.startswith(("https://", "http://")):
        gaps.append("provenance.source_url_format")
    if "..." in url:
        gaps.append("provenance.source_url_placeholder")
    if prov.get("retrieval_date") and not _DATE_RE.match(str(prov["retrieval_date"])):
        gaps.append("provenance.retrieval_date_format")
    sha = prov.get("source_sha256")
    if sha is not None and not _SHA256_RE.match(str(sha)):
        gaps.append("provenance.source_sha256_format")
    return gaps


def _missing_vehicle_fields(record: dict[str, Any], vehicle: dict[str, Any], norm_obs: dict[str, Any] | None) -> list[str]:
    missing: list[str] = []
    specs = vehicle.get("specs") or {}
    mo = record.get("market_observation") or {}
    warranty = mo.get("warranty") or {}
    checks = {
        "vehicle.generation": vehicle.get("generation"),
        "vehicle.model_year": vehicle.get("model_year"),
        "vehicle.drivetrain": vehicle.get("drivetrain"),
        "vehicle.specs.battery_usable_kwh": specs.get("battery_usable_kwh", specs.get("battery_kwh")),
        "vehicle.specs.battery_gross_kwh": specs.get("battery_gross_kwh"),
        "market_observation.price": (norm_obs or {}).get("price_minor"),
        "market_observation.vat_inclusion": mo.get("vat_inclusion"),
        "market_observation.effective_date": mo.get("effective_date"),
        "market_observation.warranty.years": warranty.get("years"),
    }
    for field in VEHICLE_RESEARCH_FIELDS:
        if checks.get(field) is None:
            missing.append(field)
    return missing


def legacy_price_basis(price_basis: Any, vat_inclusion: Any) -> str:
    """Map the GCC staging vocabulary onto the legacy/PRICE-ATLAS basis tokens.

    ``uvp_gross_listenpreis`` is the exact basis PRICE ATLAS (#423) accepts for
    unconditional gross list prices. Promotional/financing bases intentionally
    never map to a list-price token.
    """
    if price_basis == "list_price":
        return "uvp_gross_listenpreis" if vat_inclusion == "incl_vat" else "uvp_listenpreis_excl_vat"
    if price_basis == "promotional":
        return "promotional_observation"
    if price_basis == "financing":
        return "financing_linked"
    if price_basis == "transaction":
        return "transaction_observed"
    return "unlabelled"


def _identity_resolution(record: dict[str, Any], vehicle: dict[str, Any], index: CanonicalIndex,
                         ca_registry: dict[str, str]) -> dict[str, Any]:
    """Deterministic fail-closed identity proof. See FIELD_MAPPING.md."""
    reasons: list[str] = []
    declared = vehicle.get("canonical_config_id")
    powertrain = normalise_powertrain(vehicle.get("powertrain"))
    assertions, comparable = map_specs(vehicle.get("specs"))
    result: dict[str, Any] = {
        "canonical_config_id": None,
        "ca_id": vehicle.get("ca_id"),
        "match_status": None,
        "candidate_config_ids": [],
        "spec_conflicts": [],
        "powertrain_normalised": powertrain,
    }
    if powertrain is None:
        reasons.append(Q_UNKNOWN_POWERTRAIN)
    ca_id = vehicle.get("ca_id")
    if ca_id is not None:
        if str(ca_id).startswith("ca.tmp."):
            reasons.append(Q_TEMPORARY_CA_ID)
        elif not _CA_ID_RE.match(str(ca_id)):
            reasons.append(Q_CA_ID_MISMATCH)

    def compatible(cfg: dict[str, Any]) -> bool:
        if powertrain is not None:
            cfg_pt = normalise_powertrain(cfg.get("powertrain"))
            if cfg_pt is not None and cfg_pt != powertrain:
                return False
            if cfg_pt is None:
                return False  # unproven powertrain cannot prove identity
        gen_sub, gen_can = vehicle.get("generation"), cfg.get("generation")
        if gen_sub and gen_can and slugify(gen_sub) != slugify(gen_can):
            return False
        year_sub, year_can = vehicle.get("model_year"), cfg.get("model_year")
        if year_sub is not None and year_can is not None and int(year_sub) != int(year_can):
            return False
        drive_sub, drive_can = vehicle.get("drivetrain"), cfg.get("drivetrain")
        return not (drive_sub and drive_can and str(drive_sub).upper() != str(drive_can).upper())

    if declared:
        cfg = index.by_id.get(str(declared))
        if cfg is None:
            reasons.append(Q_UNKNOWN_CANONICAL_ID)
            result["match_status"] = "UNKNOWN_DECLARED_ID"
            result["quarantine_reasons"] = reasons
            return result
        result["candidate_config_ids"] = [str(declared)]
        if not compatible(cfg):
            reasons.append(Q_AMBIGUOUS_IDENTITY)
            result["match_status"] = "DECLARED_ID_INCOMPATIBLE"
            result["quarantine_reasons"] = reasons
            return result
        conflicts = _spec_conflicts(assertions, comparable, cfg)
        result["spec_conflicts"] = conflicts
        if conflicts:
            reasons.append(Q_CONFLICTING_SPECIFICATION)
            result["match_status"] = "CONFLICTING_SPECIFICATION"
        else:
            result["canonical_config_id"] = str(declared)
            result["match_status"] = "PROVEN_CANONICAL"
    else:
        cands = [c for c in index.candidates(vehicle) if compatible(c)]
        result["candidate_config_ids"] = sorted(str(c.get("config_id")) for c in cands)
        if len(cands) > 1:
            reasons.append(Q_AMBIGUOUS_IDENTITY)
            result["match_status"] = "AMBIGUOUS"
        elif len(cands) == 1:
            cfg = cands[0]
            conflicts = _spec_conflicts(assertions, comparable, cfg)
            result["spec_conflicts"] = conflicts
            if conflicts:
                reasons.append(Q_CONFLICTING_SPECIFICATION)
                result["match_status"] = "CONFLICTING_SPECIFICATION"
            else:
                result["canonical_config_id"] = str(cfg.get("config_id"))
                result["match_status"] = "PROVEN_CANONICAL"
                # Unverified ca reference: keep as supplied, flagged, never minted.
                result["ca_id_status"] = "UNVERIFIED_REFERENCE"
        else:
            result["match_status"] = "UNMATCHED_PROPOSED"
            result["proposed_identity_key"] = ".".join(slugify(vehicle.get(k)) for k in ("make", "model", "powertrain"))

    if result.get("canonical_config_id") and ca_id and ca_registry:
        expected = ca_registry.get(result["canonical_config_id"])
        result["ca_id_status"] = "REGISTRY_VERIFIED" if expected == str(ca_id) else "REGISTRY_MISMATCH"
        if expected != str(ca_id):
            reasons.append(Q_CA_ID_MISMATCH)
    if vehicle.get("regional_variant") is True and result.get("match_status") == "PROVEN_CANONICAL":
        reasons.append(Q_REGIONAL_VARIANT)
    result["quarantine_reasons"] = reasons
    return result


def _normalise_vehicle_record(record: dict[str, Any], markets: dict[str, Any], index: CanonicalIndex,
                              ca_registry: dict[str, str]) -> dict[str, Any]:
    errors: list[str] = []
    market = str(record.get("market") or "").upper()
    market_row = markets.get(market)
    if market_row is None:
        errors.append(R_INVALID_RECORD)
        market_row = {"currency": None, "minor_exponent": None}
    currency = market_row.get("currency")
    vehicle = record.get("vehicle") or {}
    mo_raw = record.get("market_observation") or {}
    mo_currency = mo_raw.get("currency")
    if mo_currency is not None and str(mo_currency).upper() != currency:
        errors.append(R_CURRENCY_MARKET_MISMATCH)
    norm_obs: dict[str, Any] | None = None
    if mo_raw:
        minor, major_text, amt_errors = _amount_minor(mo_raw.get("price_major"), mo_raw.get("price_minor"),
                                                      int(market_row.get("minor_exponent") or 2))
        errors.extend(amt_errors)
        norm_obs = {
            "market": market,
            "currency": currency,
            "price_minor": minor,
            "price_value_decimal": major_text,
            "minor_exponent": market_row.get("minor_exponent"),
            "price_basis": mo_raw.get("price_basis"),
            "legacy_price_basis": legacy_price_basis(mo_raw.get("price_basis"), mo_raw.get("vat_inclusion")),
            "vat_inclusion": mo_raw.get("vat_inclusion"),
            "effective_date": mo_raw.get("effective_date"),
            "distributor": mo_raw.get("distributor"),
            "promotion_conditions": mo_raw.get("promotion_conditions"),
            "local_trim": vehicle.get("local_trim"),
            "warranty": (mo_raw.get("warranty") or {}),
        }
        if mo_raw.get("effective_date") and not _DATE_RE.match(str(mo_raw["effective_date"])):
            errors.append(R_INVALID_RECORD)
    identity = _identity_resolution(record, vehicle, index, ca_registry) if vehicle else {}
    assertions, _ = map_specs(vehicle.get("specs"))
    gaps = _provenance_gaps(record)
    quarantine = list(identity.get("quarantine_reasons") or [])
    if gaps:
        quarantine.append(Q_INCOMPLETE_PROVENANCE)
    classification = str((record.get("provenance") or {}).get("evidence_classification") or "")
    if classification and not classification.startswith("official_"):
        quarantine.append(Q_NON_OFFICIAL_SOURCE)
    return {
        "errors": sorted(set(errors)),
        "market_row": market_row,
        "identity": identity,
        "spec_assertions": assertions,
        "market_observation": norm_obs,
        "provenance_gaps": gaps,
        "quarantine_reasons": sorted(set(quarantine)),
        "missing_fields": _missing_vehicle_fields(record, vehicle, norm_obs),
    }


def _normalise_cost_record(record: dict[str, Any], markets: dict[str, Any]) -> dict[str, Any]:
    errors: list[str] = []
    market = str(record.get("market") or "").upper()
    market_row = markets.get(market)
    if market_row is None:
        errors.append(R_INVALID_RECORD)
        market_row = {"currency": None, "minor_exponent": None}
    pack = record.get("cost_pack") or {}
    if pack.get("currency") is not None and str(pack["currency"]).upper() != market_row.get("currency"):
        errors.append(R_CURRENCY_MARKET_MISMATCH)
    items: list[dict[str, Any]] = []
    missing: list[str] = []
    exponent = int(market_row.get("minor_exponent") or 2)
    for i, item in enumerate(pack.get("items") or []):
        minor, major_text, amt_errors = _amount_minor(item.get("amount_major"), item.get("amount_minor"), exponent)
        errors.extend(amt_errors)
        for key, field in (("amount_minor", "amount"), ("unit", "unit"), ("effective_from", "effective_from"), ("authority", "authority")):
            if key == "amount_minor":
                if minor is None and amt_errors == []:
                    missing.append(f"cost_pack.items[{i}].{field}")
            elif item.get(key) is None:
                missing.append(f"cost_pack.items[{i}].{field}")
        for date_field in ("effective_from", "effective_to"):
            if item.get(date_field) and not _DATE_RE.match(str(item[date_field])):
                errors.append(R_INVALID_RECORD)
        if item.get("effective_from") and item.get("effective_to") and str(item["effective_to"]) < str(item["effective_from"]):
            errors.append(R_INVALID_RECORD)
        items.append({
            "item_type": item.get("item_type"),
            "amount_minor": minor,
            "amount_value_decimal": major_text,
            "currency": market_row.get("currency"),
            "minor_exponent": exponent,
            "unit": item.get("unit"),
            "effective_from": item.get("effective_from"),
            "effective_to": item.get("effective_to"),
            "authority": item.get("authority"),
            "estimate": bool(item.get("estimate")),
        })
    if not items:
        missing.append("cost_pack.items")
    gaps = _provenance_gaps(record)
    quarantine: list[str] = []
    if gaps:
        quarantine.append(Q_INCOMPLETE_PROVENANCE)
    classification = str((record.get("provenance") or {}).get("evidence_classification") or "")
    if classification and not classification.startswith("official_"):
        quarantine.append(Q_NON_OFFICIAL_SOURCE)
    return {
        "errors": sorted(set(errors)),
        "market_row": market_row,
        "cost_items": items,
        "provenance_gaps": gaps,
        "quarantine_reasons": quarantine,
        "missing_fields": missing,
    }


def observation_id_for(record: dict[str, Any], normalised_obs: dict[str, Any] | None, identity: dict[str, Any] | None) -> str:
    """PRICE-ATLAS-style deterministic id: gulf-<sha256(canonical payload)[:24]>."""
    payload = {
        "batch": record.get("batch"),
        "submission_id": record.get("submission_id"),
        "record_type": record.get("record_type"),
        "market": record.get("market"),
        "canonical_config_id": (identity or {}).get("canonical_config_id"),
        "candidate_config_ids": (identity or {}).get("candidate_config_ids"),
        "price_minor": (normalised_obs or {}).get("price_minor"),
        "price_value_decimal": (normalised_obs or {}).get("price_value_decimal"),
        "cost_items": (normalised_obs or {}).get("cost_items"),
        "source_id": (record.get("provenance") or {}).get("source_id"),
        "source_sha256": (record.get("provenance") or {}).get("source_sha256"),
    }
    return "gulf-" + sha256_bytes(canonical_json(payload).encode("utf-8"))[:24]


def process_record(record: Any, markets: dict[str, Any], index: CanonicalIndex,
                   ca_registry: dict[str, str] | None = None, seen_submission_ids: set[str] | None = None) -> dict[str, Any]:
    """Normalise one raw submission into a staging record. Pure (no I/O, no mutation of inputs/index)."""
    ca_registry = ca_registry or {}
    if not isinstance(record, dict):
        return {"disposition": REJECTED, "errors": [R_INVALID_RECORD], "raw": record}
    errors: list[str] = []
    for field in ("submission_id", "batch", "producer", "record_type", "market", "provenance"):
        if record.get(field) is None:
            errors.append(R_INVALID_RECORD)
    record_type = record.get("record_type")
    if record_type not in (RECORD_VEHICLE, RECORD_COST):
        errors.append(R_INVALID_RECORD)
    if record_type == RECORD_VEHICLE and not isinstance(record.get("vehicle"), dict):
        errors.append(R_INVALID_RECORD)
    if record_type == RECORD_COST and not isinstance(record.get("cost_pack"), dict):
        errors.append(R_INVALID_RECORD)
    market = str(record.get("market") or "").upper()
    if market not in markets:
        errors.append(R_INVALID_RECORD)

    norm: dict[str, Any]
    if record_type == RECORD_COST:
        norm = _normalise_cost_record(record, markets)
    elif record_type == RECORD_VEHICLE and isinstance(record.get("vehicle"), dict):
        norm = _normalise_vehicle_record(record, markets, index, ca_registry)
    else:
        norm = {"errors": [], "quarantine_reasons": [], "missing_fields": [], "provenance_gaps": [], "market_row": {}}
    errors = sorted(set(errors + list(norm.get("errors") or [])))

    submission_id = record.get("submission_id")
    duplicate = bool(seen_submission_ids is not None and submission_id in seen_submission_ids)
    if submission_id:
        if seen_submission_ids is not None:
            seen_submission_ids.add(str(submission_id))
        if duplicate:
            errors.append(R_DUPLICATE_SUBMISSION_ID)

    identity = norm.get("identity") or {}
    obs_id = None
    if not errors:
        obs_id = observation_id_for(record, norm.get("market_observation") or {"cost_items": norm.get("cost_items")}, identity or None)
    quarantine = sorted(set(norm.get("quarantine_reasons") or []))
    if errors:
        diagnostic = REJECTED
    elif quarantine:
        diagnostic = QUARANTINED
    else:
        diagnostic = ACCEPTED
    test_only = record.get("test_only") is True
    out: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "observation_id": obs_id,
        "submission_id": submission_id,
        "batch": record.get("batch"),
        "producer": record.get("producer"),
        "record_type": record_type,
        "market": market if market else None,
        "test_only": bool(test_only),
        "diagnostic_disposition": diagnostic,
        "quarantine_reasons": quarantine,
        "errors": errors,
        "missing_fields": sorted(set(norm.get("missing_fields") or [])),
        "provenance": copy.deepcopy(record.get("provenance") or {}),
        "provenance_gaps": norm.get("provenance_gaps") or [],
    }
    if record_type == RECORD_VEHICLE:
        vehicle = record.get("vehicle") or {}
        out["identity"] = identity
        out["canonical_spec_assertions"] = [{"field": k, "value": v} for k, v in sorted((norm.get("spec_assertions") or {}).items())]
        out["market_observation"] = norm.get("market_observation")
        out["vehicle"] = {k: vehicle.get(k) for k in ("make", "model", "generation", "local_trim", "variant", "model_year", "powertrain", "drivetrain", "body_style", "regional_variant")}
    else:
        out["cost_items"] = norm.get("cost_items") or []
    out["disposition"] = TEST_ONLY if (test_only and not errors) else diagnostic
    if errors and test_only:
        out["disposition"] = REJECTED
    return out


def process_records(records: list[Any], markets: dict[str, Any], index: CanonicalIndex,
                    ca_registry: dict[str, str] | None = None) -> list[dict[str, Any]]:
    seen: set[str] = set()
    return [process_record(r, markets, index, ca_registry, seen) for r in records]


# ------------------------------------------------------------------ input parsing

def _coerce_md_value(value: str) -> Any:
    text = value.strip()
    if text == "":
        return None
    low = text.lower()
    if low in ("true", "false"):
        return low == "true"
    if re.fullmatch(r"-?\d+", text):
        return int(text)
    if re.fullmatch(r"-?\d+\.\d+", text):
        return text  # keep decimal text exact; money/validation converts via Decimal
    return text


def parse_markdown(text: str) -> tuple[list[Any], list[dict[str, Any]]]:
    """Deterministic Markdown intake: fenced jsonl blocks + dotted-key pipe tables."""
    records: list[Any] = []
    errors: list[dict[str, Any]] = []
    # Fenced jsonl blocks (```jsonl ... ```)
    for block in re.findall(r"```jsonl\s*\n(.*?)```", text, flags=re.DOTALL | re.IGNORECASE):
        for lineno, line in enumerate(block.splitlines(), start=1):
            if not line.strip():
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError as exc:
                errors.append({"source": "markdown_fenced_jsonl", "line": lineno, "error": str(exc)})
    # Pipe tables whose header contains dotted canonical keys.
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if line.startswith("|") and line.endswith("|"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            if cells and all(re.fullmatch(r":?-{3,}:?", c or "-") for c in cells):
                i += 1
                continue
            if i + 1 < len(lines) and re.match(r"^\s*\|?[\s:|-]+\|?\s*$", lines[i + 1]) and "---" in lines[i + 1]:
                header = cells
                if any("." in h for h in header):
                    i += 2
                    while i < len(lines) and lines[i].strip().startswith("|"):
                        row_cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                        if len(row_cells) != len(header):
                            errors.append({"source": "markdown_table", "line": i + 1, "error": "cell count != header count"})
                            i += 1
                            continue
                        record: dict[str, Any] = {}
                        for key, cell in zip(header, row_cells):
                            value = _coerce_md_value(cell)
                            if value is None:
                                continue
                            parts = [p.strip() for p in key.split(".")]
                            node = record
                            for part in parts[:-1]:
                                node = node.setdefault(part, {})
                            node[parts[-1]] = value
                        if record:
                            records.append(record)
                        i += 1
                    continue
        i += 1
    return records, errors


def parse_input_file(path: Path) -> tuple[list[Any], list[dict[str, Any]], str]:
    text = Path(path).read_text(encoding="utf-8")
    suffix = Path(path).suffix.lower()
    errors: list[dict[str, Any]] = []
    if suffix == ".md":
        records, errors = parse_markdown(text)
        return records, errors, sha256_bytes(text.encode("utf-8"))
    if suffix == ".jsonl":
        records = []
        for lineno, line in enumerate(text.splitlines(), start=1):
            if not line.strip():
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError as exc:
                errors.append({"source": str(path), "line": lineno, "error": str(exc)})
        return records, errors, sha256_bytes(text.encode("utf-8"))
    if suffix == ".json":
        data = json.loads(text)
        if isinstance(data, dict) and isinstance(data.get("records"), list):
            return list(data["records"]), errors, sha256_bytes(text.encode("utf-8"))
        if isinstance(data, list):
            return data, errors, sha256_bytes(text.encode("utf-8"))
        return [data], errors, sha256_bytes(text.encode("utf-8"))
    raise ValueError(f"unsupported input suffix {suffix!r} (expected .jsonl, .json or .md)")


# ------------------------------------------------------------------ coverage / staging

def build_coverage(results: list[dict[str, Any]], markets: dict[str, Any], index: CanonicalIndex,
                   inputs: list[dict[str, Any]]) -> dict[str, Any]:
    by_market: dict[str, dict[str, Any]] = {}
    manufacturers: dict[str, dict[str, dict[str, Any]]] = defaultdict(lambda: defaultdict(lambda: {
        "records": 0, "accepted": 0, "quarantined": 0, "rejected": 0, "test_only": 0, "with_price": 0, "missing_price": 0}))
    worklist: dict[tuple[str, str, str], dict[str, Any]] = {}
    for code in sorted(markets):
        by_market[code] = {
            "currency": markets[code].get("currency"), "minor_exponent": markets[code].get("minor_exponent"),
            "records": 0, "accepted": 0, "quarantined": 0, "rejected": 0, "test_only": 0, "with_price": 0,
            "diagnostic_quarantined": 0, "manufacturers": [],
        }
    for row in results:
        market = str(row.get("market") or "")
        if market not in by_market:
            continue
        bucket = by_market[market]
        bucket["records"] += 1
        disp = row.get("disposition")
        bucket[{"ACCEPTED": "accepted", "QUARANTINED": "quarantined", "REJECTED": "rejected", "TEST_ONLY": "test_only"}.get(disp, "rejected")] += 1
        if row.get("diagnostic_disposition") == QUARANTINED:
            bucket["diagnostic_quarantined"] += 1
        make = str((row.get("vehicle") or {}).get("make") or "").strip()
        mrow = manufacturers[market][make] if make else None
        if mrow is not None:
            mrow["records"] += 1
            mrow[{"ACCEPTED": "accepted", "QUARANTINED": "quarantined", "REJECTED": "rejected", "TEST_ONLY": "test_only"}.get(disp, "rejected")] += 1
            has_price = (row.get("market_observation") or {}).get("price_minor") is not None
            if has_price and disp != REJECTED:
                mrow["with_price"] += 1
                bucket["with_price"] += 1
            elif row.get("record_type") == RECORD_VEHICLE:
                mrow["missing_price"] += 1
        for field in row.get("missing_fields") or []:
            key = (market, make, field)
            entry = worklist.setdefault(key, {"market": market, "manufacturer": make or None, "missing_field": field, "count": 0, "submission_ids": []})
            entry["count"] += 1
            if row.get("submission_id"):
                entry["submission_ids"].append(str(row["submission_id"]))
    for market, makes in manufacturers.items():
        by_market[market]["manufacturers"] = sorted(makes)
    return {
        "schema_version": "gulf-coverage-1",
        "test_only_fixtures": bool(results) and all(r.get("test_only") for r in results),
        "inputs": inputs,
        "canonical_index": {
            "configurations": len(index.configurations),
            "manufacturers": len({c.get("make") for c in index.configurations if c.get("make")}),
            "gcc_market_observations": index.gcc_observations,
        },
        "markets": by_market,
        "manufacturers_by_market": {m: dict(sorted(makes.items())) for m, makes in sorted(manufacturers.items())},
        "totals": {
            "records": len(results),
            "accepted": sum(1 for r in results if r.get("disposition") == ACCEPTED),
            "quarantined": sum(1 for r in results if r.get("disposition") == QUARANTINED),
            "diagnostic_quarantined": sum(1 for r in results if r.get("diagnostic_disposition") == QUARANTINED),
            "rejected": sum(1 for r in results if r.get("disposition") == REJECTED),
            "test_only": sum(1 for r in results if r.get("disposition") == TEST_ONLY),
        },
        "missing_field_worklist": sorted(worklist.values(), key=lambda e: (e["market"], e["manufacturer"] or "", e["missing_field"])),
    }


def _write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    ordered = sorted(rows, key=lambda r: (str(r.get("observation_id") or ""), str(r.get("submission_id") or "")))
    path.write_text("".join(canonical_json(r) + "\n" for r in ordered), encoding="utf-8")


def _guard_out_dir(out_dir: Path) -> None:
    resolved = out_dir.resolve()
    for protected in ((ROOT / "data/inventory").resolve(), (ROOT / "db").resolve()):
        if resolved == protected or protected in resolved.parents:
            raise ValueError("refusing to write GCC staging output into the production inventory/database tree")


def stage_results(results: list[dict[str, Any]], out_dir: Path, *, skip_accepted: bool = False) -> dict[str, int]:
    """Write deterministic staging files. Returns disposition counts."""
    _guard_out_dir(Path(out_dir))
    buckets: dict[str, list[dict[str, Any]]] = {ACCEPTED: [], QUARANTINED: [], REJECTED: [], TEST_ONLY: []}
    for row in results:
        buckets.setdefault(str(row.get("disposition") or REJECTED), []).append(row)
    names = {"accepted": ACCEPTED, "quarantine": QUARANTINED, "rejected": REJECTED, "test_only": TEST_ONLY}
    for filename, disp in names.items():
        if skip_accepted and disp == ACCEPTED:
            continue  # --merge-accepted owns accepted.jsonl
        _write_jsonl(Path(out_dir) / f"{filename}.jsonl", buckets.get(disp, []))
    return {disp: len(rows) for disp, rows in buckets.items()}


def merge_into_staging(new_results: list[dict[str, Any]], accepted_path: Path) -> dict[str, Any]:
    """Idempotently merge accepted rows into an existing staging JSONL.

    Same observation_id (or same submission_id with identical payload) is a
    counted duplicate and leaves the file byte-identical; a reused
    submission_id with a different payload is rejected, never appended.
    """
    existing: dict[str, dict[str, Any]] = {}
    by_submission: dict[str, str] = {}
    if Path(accepted_path).exists():
        for line in Path(accepted_path).read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                existing[str(row.get("observation_id"))] = row
                if row.get("submission_id"):
                    by_submission[str(row["submission_id"])] = str(row.get("observation_id"))
    counts = Counter(added=0, duplicate_unchanged=0, duplicate_rejected=0)
    merged = dict(existing)
    for row in new_results:
        if row.get("disposition") != ACCEPTED:
            continue
        oid = str(row.get("observation_id"))
        sub = str(row.get("submission_id") or "")
        if oid in merged and canonical_json(merged[oid]) == canonical_json(row):
            counts["duplicate_unchanged"] += 1
        elif sub and sub in by_submission and by_submission[sub] != oid:
            counts["duplicate_rejected"] += 1
            row["merge_disposition"] = "REJECTED:" + R_DUPLICATE_SUBMISSION_CONFLICT
        elif oid in merged:
            counts["duplicate_rejected"] += 1
        else:
            merged[oid] = row
            if sub:
                by_submission[sub] = oid
            counts["added"] += 1
    if counts["added"] or not Path(accepted_path).exists():
        _write_jsonl(Path(accepted_path), list(merged.values()))  # always emit the file, even when empty
    return dict(counts)


def coverage_markdown(coverage: dict[str, Any]) -> str:
    lines = ["# OPERATION GULF — manufacturer / country coverage (generated)", ""]
    if coverage.get("test_only_fixtures"):
        lines.append("> Generated solely from synthetic test-only fixtures (`test_only: true`). "
                     "No record below is accepted evidence; accepted counts are therefore 0.")
        lines.append("")
    lines.append(f"Canonical index: {coverage['canonical_index']['configurations']} configurations, "
                 f"{coverage['canonical_index']['manufacturers']} manufacturers, "
                 f"{coverage['canonical_index']['gcc_market_observations']} GCC market observations.")
    lines.append("")
    lines.append("| Market | Currency | Exp | Records | Accepted | Quarantined (final) | Quarantine flags | Rejected | Test-only | With price | Manufacturers |")
    lines.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|")
    for code, row in sorted(coverage["markets"].items()):
        lines.append(f"| {code} | {row['currency']} | {row['minor_exponent']} | {row['records']} | {row['accepted']} | "
                     f"{row['quarantined']} | {row['diagnostic_quarantined']} | {row['rejected']} | {row['test_only']} | {row['with_price']} | "
                     f"{', '.join(row['manufacturers']) or '—'} |")
    lines.append("")
    lines.append("## Missing-field worklist")
    lines.append("")
    if coverage["missing_field_worklist"]:
        lines.append("| Market | Manufacturer | Missing field | Count | Submission IDs |")
        lines.append("|---|---|---|---:|---|")
        for entry in coverage["missing_field_worklist"]:
            lines.append(f"| {entry['market']} | {entry['manufacturer'] or '—'} | {entry['missing_field']} | {entry['count']} | "
                         f"{', '.join(entry['submission_ids']) or '—'} |")
    else:
        lines.append("No missing fields recorded.")
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="OPERATION GULF deterministic research intake (staging only; never writes production data).")
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("validate", "process"):
        p = sub.add_parser(name)
        p.add_argument("inputs", nargs="+", help=".jsonl/.json/.md submission files")
        p.add_argument("--canonical-index", default=str(DEFAULT_CANONICAL_INDEX))
        p.add_argument("--markets", default=str(DEFAULT_MARKETS))
        p.add_argument("--ca-registry", default=None, help="Optional FINGERPRINT ca_id_registry.jsonl (read-only verification)")
    proc = sub.choices["process"]
    proc.add_argument("--out-dir", required=True, help="Staging output directory (never data/inventory or db/)")
    proc.add_argument("--merge-accepted", action="store_true", help="Idempotently merge ACCEPTED rows into <out-dir>/accepted.jsonl if present")
    args = parser.parse_args(argv)

    markets = load_markets(Path(args.markets))
    index = CanonicalIndex(load_canonical_index(Path(args.canonical_index)))
    ca_registry = load_ca_registry(Path(args.ca_registry) if args.ca_registry else None)

    raw_records: list[Any] = []
    input_meta: list[dict[str, Any]] = []
    parse_errors: list[dict[str, Any]] = []
    for raw_path in args.inputs:
        path = Path(raw_path)
        records, errors, digest = parse_input_file(path)
        raw_records.extend(records)
        parse_errors.extend(errors)
        input_meta.append({"path": str(path), "sha256": digest, "records": len(records)})
    results = process_records(raw_records, markets, index, ca_registry)
    for err in parse_errors:
        results.append({"disposition": REJECTED, "errors": [R_INVALID_RECORD], "parse_error": err})
    coverage = build_coverage([r for r in results if "parse_error" not in r], markets, index, input_meta)

    if args.command == "validate":
        print(json.dumps({"totals": coverage["totals"], "parse_errors": parse_errors,
                          "quarantine_reasons": dict(Counter(r for row in results for r in (row.get("quarantine_reasons") or []))),
                         "errors": dict(Counter(e for row in results for e in (row.get("errors") or [])))},
                         indent=2, sort_keys=True, ensure_ascii=False))
        return 1 if coverage["totals"]["rejected"] or parse_errors else 0

    out_dir = Path(args.out_dir)
    _guard_out_dir(out_dir)
    merge_info = None
    if args.merge_accepted:
        accepted = [r for r in results if r.get("disposition") == ACCEPTED]
        merge_info = merge_into_staging(accepted, out_dir / "accepted.jsonl")
    counts = stage_results(results, out_dir, skip_accepted=bool(args.merge_accepted))
    _write_json(out_dir / "coverage.json", coverage)
    (out_dir / "coverage.md").parent.mkdir(parents=True, exist_ok=True)
    (out_dir / "coverage.md").write_text(coverage_markdown(coverage), encoding="utf-8")
    _write_json(out_dir / "missing_field_worklist.json", {"schema_version": "gulf-worklist-1", "entries": coverage["missing_field_worklist"]})
    summary = {"counts": counts, "parse_errors": parse_errors, "merge": merge_info, "out_dir": str(out_dir)}
    _write_json(out_dir / "intake_summary.json", summary)
    print(json.dumps(summary, indent=2, sort_keys=True, ensure_ascii=False))
    return 1 if coverage["totals"]["rejected"] or parse_errors else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
