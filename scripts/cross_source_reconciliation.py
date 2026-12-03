"""Deterministic offline cross-source vehicle reconciliation (A23).

Reconciles normalized records across six documented sources:
``EEA``, ``RDW``, ``ADEME``, ``ASTRA``, ``VCA``, and ``MOTOR_ATLAS``.

Core invariants:
- Reuses ``catalog_quality.normalize_identity``, ``has_sufficient_identity``,
  and ``catalog_quality.GATES`` (`VERIFIED_RETRIEVAL_AVAILABLE`).
- Exact normalized EU TVV matching ``(type_approval_number, variant_code,
  version_code)`` takes priority over commercial identity matching. One TVV
  observed with more than one powertrain is a conflict routed to review.
- Ambiguous commercial-identity groups, multi-TVV collisions, probable
  commercial duplicates, or conflicting identity/powertrain records are routed
  to ``AMBIGUOUS_REVIEW_REQUIRED`` and never silently auto-merged.
- ``record_id`` values must be unique; default ids are content hashes, so the
  output is identical under any permutation of the input records.
- Conflicting metric observations and market-specific prices are preserved
  explicitly with strict ``AT`` / ``DE`` / ``CH`` / ``FR`` / ``GB`` / ``NL`` /
  ``EU`` isolation: a price must belong to its record's market and carry that
  market's currency.
- ``MOTOR_ATLAS`` records are accepted only as A11 ``accepted`` intake output
  and never count as independent corroboration.
- Foreign running-order or unladen masses (``EEA``, ``RDW``, ``ADEME``,
  ``ASTRA``, ``VCA``, ``MOTOR_ATLAS``) NEVER substitute Austrian statutory
  ``Eigengewicht`` (KDV 1967 § 1k).
- ``adapter_report_to_records`` maps A21 (RDW) and A22 (ADEME) adapter output
  onto the reconciliation input without inventing values: a field the adapter
  did not emit, or emitted only as an unresolved range or conflict, is omitted.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import stat
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
for _path in (str(SCRIPTS), str(ROOT)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import catalog_quality  # noqa: E402

SCHEMA_VERSION = "1.1"
SUPPORTED_SOURCES = frozenset({"EEA", "RDW", "ADEME", "ASTRA", "VCA", "MOTOR_ATLAS"})
MARKET_CURRENCY: dict[str, str] = {
    "AT": "EUR", "DE": "EUR", "FR": "EUR", "NL": "EUR", "EU": "EUR",
    "CH": "CHF", "GB": "GBP",
}
RESEARCH_ONLY_SOURCES = frozenset({"MOTOR_ATLAS"})
MASS_FIELDS = frozenset({"mass_in_running_order_kg", "max_permissible_mass_kg"})
ANALYTICAL_CANDIDATE_FLAGS: dict[str, Any] = {
    "value_kind": "ANALYTICAL_CANDIDATE_UNVERIFIED",
    "statutory_use_permitted": False,
    "selected_by_source_authority": False,
}
MAX_FILE_BYTES = 20 * 1024 * 1024
MAX_RECORDS = 50_000

FIELD_TOLERANCES: dict[str, float] = {
    "continuous_power_30min_kw": 1.0,
    "peak_power_kw": 2.0,
    "engine_displacement_cm3": 2.0,
    "mass_in_running_order_kg": 25.0,
    "max_permissible_mass_kg": 25.0,
    "wltp_electric_wh_km": 5.0,
    "wltp_fuel_l_per_100km": 0.3,
    "co2_wltp_gpkm": 3.0,
}


class ReconciliationError(ValueError):
    """Fail-closed error for cross-source reconciliation."""


def _norm(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "").strip())


def _norm_upper(value: Any) -> str | None:
    text = _norm(value).upper()
    return text or None


def _no_duplicate_json_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    obj: dict[str, Any] = {}
    for key, val in pairs:
        if key in obj:
            raise ReconciliationError(f"Duplicate JSON object key detected: {key}")
        obj[key] = val
    return obj


def guard_safe_path(
    path: Path,
    *,
    is_output: bool = False,
    allow_existing_output: bool = False,
    root: Path = ROOT,
) -> Path:
    if path.exists():
        st = path.lstat()
        if stat.S_ISLNK(st.st_mode):
            raise ReconciliationError("Refusing symlink path")
        if is_output and not allow_existing_output:
            raise ReconciliationError("Refusing to overwrite existing output path")
    resolved = path.resolve()
    if is_output:
        for protected in ("catalog", "staging"):
            base = (root / protected).resolve()
            if resolved == base or base in resolved.parents:
                raise ReconciliationError(f"Refusing write inside protected directory '{protected}/'")
    return resolved


def read_bounded_json(path: Path, *, max_bytes: int = MAX_FILE_BYTES, root: Path = ROOT) -> tuple[Any, str]:
    guard_safe_path(path, is_output=False, root=root)
    if not path.exists():
        raise ReconciliationError(f"Input file does not exist: {path}")
    st_link = path.lstat()
    if stat.S_ISLNK(st_link.st_mode) or not stat.S_ISREG(st_link.st_mode):
        raise ReconciliationError("Input path must be a regular non-symlink file")
    with path.open("rb") as fh:
        if not stat.S_ISREG(os.fstat(fh.fileno()).st_mode):
            raise ReconciliationError("Input descriptor is not a regular file")
        raw = fh.read(max_bytes + 1)
    if len(raw) > max_bytes:
        raise ReconciliationError("Input file exceeds MAX_FILE_BYTES bound")
    if not raw.strip():
        raise ReconciliationError("Input file is empty")
    try:
        parsed = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_no_duplicate_json_pairs)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ReconciliationError("Malformed UTF-8/JSON input") from exc
    return parsed, hashlib.sha256(raw).hexdigest()


def _validate_tolerance(name: str, val: float) -> float:
    if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(float(val)) or float(val) < 0.0:
        raise ReconciliationError(f"Invalid tolerance for '{name}'")
    return float(val)


def _asserts_verified(prov: dict[str, Any]) -> bool:
    """True when provenance claims anything stronger than unverified evidence."""
    if prov.get("license_verified") is True:
        return True
    if _norm(prov.get("confidence")).lower() in {"official", "high", "verified"}:
        return True
    evidence = _norm(prov.get("evidence_class")).upper()
    return "VERIFIED" in evidence and "UNVERIFIED" not in evidence


def _reject_verified_promotion(records: list[dict[str, Any]], verified_binding: Any) -> None:
    if catalog_quality.GATES.get("VERIFIED_RETRIEVAL_AVAILABLE") is True:
        return
    if verified_binding is not None:
        raise ReconciliationError("verified_binding rejected while VERIFIED_RETRIEVAL_AVAILABLE is False")
    for idx, rec in enumerate(records):
        prov = rec.get("provenance") if isinstance(rec, dict) and isinstance(rec.get("provenance"), dict) else {}
        if _asserts_verified(prov):
            raise ReconciliationError(
                f"Record {idx} asserts self-attested verified provenance while VERIFIED_RETRIEVAL_AVAILABLE is False"
            )


def _require_a11_acceptance(rec: dict[str, Any], idx: int) -> None:
    """MOTOR ATLAS research enters only in the shape of A11 accepted, owner-reviewed output.

    This is a shape check, not authentication: ``evidence_status`` and
    ``review_status`` are ordinary caller-supplied JSON. Passing it never makes
    a record trusted; observations stay ``UNAUTHENTICATED_A11_CLAIM`` and never
    count as corroboration.
    """
    if rec.get("evidence_status") != "accepted":
        raise ReconciliationError(f"Record {idx} MOTOR_ATLAS input must be A11 intake output with evidence_status 'accepted'")
    prov_by_field = rec.get("provenance_by_field")
    if not isinstance(prov_by_field, dict) or not prov_by_field:
        raise ReconciliationError(f"Record {idx} MOTOR_ATLAS input missing A11 provenance_by_field")
    for prov in prov_by_field.values():
        if not isinstance(prov, dict) or prov.get("review_status") != "owner_reviewed":
            raise ReconciliationError(f"Record {idx} MOTOR_ATLAS field provenance is not owner_reviewed")


def _extract_tvv(rec: dict[str, Any]) -> tuple[str, str, str] | None:
    tvv = rec.get("tvv") if isinstance(rec.get("tvv"), dict) else {}
    ta = _norm_upper(tvv.get("type_approval_number"))
    var = _norm_upper(tvv.get("variant_code"))
    ver = _norm_upper(tvv.get("version_code"))
    if ta and var and ver:
        return (ta, var, ver)
    return None


def _normalize_record_identity(rec: dict[str, Any], idx: int) -> dict[str, Any]:
    ident = rec.get("identity") if isinstance(rec.get("identity"), dict) else {}
    make = _norm(ident.get("make"))
    model = _norm(ident.get("model"))
    if not make or not model:
        raise ReconciliationError(f"Record {idx} missing identity.make/model")
    canon = catalog_quality.normalize_identity({"identity": ident}, variant_id=f"rec-{idx}")
    if not canon.get("powertrain"):
        raise ReconciliationError(f"Record {idx} missing identity.powertrain")
    return canon


def _extract_finite_metric(raw: Any, field: str) -> float | None:
    if raw is None or isinstance(raw, bool):
        return None
    try:
        val = float(raw)
    except (TypeError, ValueError) as exc:
        raise ReconciliationError(f"Invalid numeric value for '{field}'") from exc
    if not math.isfinite(val) or val < 0.0:
        raise ReconciliationError(f"Negative or non-finite value for '{field}'")
    return round(val, 4)


def _content_record_id(source_sys: str, rec: dict[str, Any]) -> str:
    digest = hashlib.sha256(
        json.dumps(rec, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    return f"{source_sys.lower()}-{digest[:16]}"


def _validate_price(raw_price: Any, market: str, idx: int) -> dict[str, Any] | None:
    if raw_price is None:
        return None
    if not isinstance(raw_price, dict):
        raise ReconciliationError(f"Record {idx} price must be an object")
    if raw_price.get("list_price_minor") is None:
        return None
    p_mkt = _norm_upper(raw_price.get("market")) or market
    if p_mkt != market:
        raise ReconciliationError(f"Record {idx} price market '{p_mkt}' differs from record market '{market}'")
    currency = _norm_upper(raw_price.get("currency"))
    if currency is None:
        raise ReconciliationError(f"Record {idx} price missing currency")
    if currency != MARKET_CURRENCY[market]:
        raise ReconciliationError(f"Record {idx} price currency '{currency}' is not valid for market '{market}'")
    amount = raw_price["list_price_minor"]
    if isinstance(amount, bool) or not isinstance(amount, int) or amount < 0:
        raise ReconciliationError(f"Record {idx} list_price_minor must be a non-negative integer")
    return {
        "market": market,
        "currency": currency,
        "list_price_minor": amount,
        "price_as_of": raw_price.get("price_as_of"),
        "price_tier": raw_price.get("price_tier"),
    }


def _sort_key(item: dict[str, Any]) -> tuple[str, str]:
    return (item["source_system"], item["record_id"])


def reconcile_sources(
    records: list[dict[str, Any]],
    *,
    tolerances: dict[str, float] | None = None,
    verified_binding: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Deterministically reconcile normalized multi-source vehicle records."""
    if not isinstance(records, list) or not records:
        raise ReconciliationError("Input records must be a non-empty list")
    if len(records) > MAX_RECORDS:
        raise ReconciliationError("Record count exceeds MAX_RECORDS bound")
    _reject_verified_promotion(records, verified_binding)

    tol_map = dict(FIELD_TOLERANCES)
    if tolerances:
        for k, v in tolerances.items():
            tol_map[k] = _validate_tolerance(k, v)

    prepared: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for idx, rec in enumerate(records):
        if not isinstance(rec, dict):
            raise ReconciliationError(f"Record {idx} must be a JSON object")
        source_sys = _norm_upper(rec.get("source_system"))
        if source_sys not in SUPPORTED_SOURCES:
            raise ReconciliationError(f"Record {idx} has unsupported source_system '{source_sys}'")
        if source_sys in RESEARCH_ONLY_SOURCES:
            _require_a11_acceptance(rec, idx)
        market = _norm_upper(rec.get("market"))
        if market not in MARKET_CURRENCY:
            raise ReconciliationError(f"Record {idx} market '{market}' is not one of {sorted(MARKET_CURRENCY)}")
        prov = rec.get("provenance")
        if not isinstance(prov, dict) or not _norm(prov.get("evidence_class")):
            raise ReconciliationError(f"Record {idx} missing provenance.evidence_class")
        canon = _normalize_record_identity(rec, idx)
        record_id = _norm(rec.get("record_id")) or _content_record_id(source_sys, rec)
        if record_id in seen_ids:
            raise ReconciliationError(f"Record {idx} duplicates record_id '{record_id}'")
        seen_ids.add(record_id)
        prepared.append({
            "source_system": source_sys,
            "market": market,
            "record_id": record_id,
            "canon": canon,
            "tvv": _extract_tvv(rec),
            "price": _validate_price(rec.get("price"), market, idx),
            "provenance": json.loads(json.dumps(prov, sort_keys=True)),
            "raw": rec,
        })
    prepared.sort(key=_sort_key)

    # Tier 1: group exact normalized full TVV. Powertrain is checked inside the
    # entity so that one TVV with contradictory powertrains is never split.
    tvv_buckets: dict[tuple[str, str, str], list[dict[str, Any]]] = defaultdict(list)
    no_tvv_records: list[dict[str, Any]] = []
    for item in prepared:
        if item["tvv"] is not None:
            tvv_buckets[item["tvv"]].append(item)
        else:
            no_tvv_records.append(item)

    # Tier 2: attach non-TVV records only when the commercial canonical key is
    # specific enough and maps to exactly one TVV with the same powertrain.
    tvv_by_commercial: dict[tuple[str, str], list[tuple[str, str, str]]] = defaultdict(list)
    for tvv in sorted(tvv_buckets):
        for item in tvv_buckets[tvv]:
            if catalog_quality.has_sufficient_identity(item["canon"]):
                ck_pt = (item["canon"]["canonical_key"], item["canon"]["powertrain"])
                if tvv not in tvv_by_commercial[ck_pt]:
                    tvv_by_commercial[ck_pt].append(tvv)

    commercial_review_buckets: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    tier2_buckets: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for item in no_tvv_records:
        ck_pt = (item["canon"]["canonical_key"], item["canon"]["powertrain"])
        if not catalog_quality.has_sufficient_identity(item["canon"]):
            commercial_review_buckets[ck_pt].append(item)
            continue
        candidate_tvvs = tvv_by_commercial.get(ck_pt, [])
        if len(candidate_tvvs) == 1:
            tvv_buckets[candidate_tvvs[0]].append(item)
        elif len(candidate_tvvs) > 1:
            commercial_review_buckets[ck_pt].append(item)
        else:
            tier2_buckets[ck_pt].append(item)

    # Probable duplicates: commercial-only groups that share make, model,
    # model year and powertrain but differ in trim/generation wording
    # (for example "Long Range" vs "LR") are never auto-merged or auto-split.
    family_of: dict[tuple[str, str], tuple[Any, ...]] = {}
    family_members: dict[tuple[Any, ...], set[tuple[str, str]]] = defaultdict(set)
    for ck_pt, items in tier2_buckets.items():
        canon = items[0]["canon"]
        family = (canon.get("make_slug"), canon.get("model_slug"), canon.get("model_year_from"), canon.get("powertrain"))
        family_of[ck_pt] = family
        family_members[family].add(ck_pt)

    entities: list[dict[str, Any]] = []
    for tvv in sorted(tvv_buckets):
        items = sorted(tvv_buckets[tvv], key=_sort_key)
        powertrains = sorted({i["canon"]["powertrain"] for i in items})
        conflicting_pt = len(powertrains) > 1
        entities.append(_build_entity(
            group_key=f"tvv:{'|'.join(tvv)}:{'+'.join(powertrains)}",
            match_method="EXACT_TVV_MATCH",
            items=items,
            tol_map=tol_map,
            force_ambiguous=conflicting_pt,
            ambiguity_reason="CONFLICTING_POWERTRAIN_ON_SAME_TVV" if conflicting_pt else None,
        ))
    for ck_pt in sorted(tier2_buckets):
        ck, pt = ck_pt
        probable = len(family_members[family_of[ck_pt]]) > 1
        entities.append(_build_entity(
            group_key=f"commercial:{ck}:{pt}",
            match_method="COMMERCIAL_IDENTITY_FALLBACK",
            items=sorted(tier2_buckets[ck_pt], key=_sort_key),
            tol_map=tol_map,
            force_ambiguous=probable,
            ambiguity_reason="PROBABLE_DUPLICATE_COMMERCIAL_IDENTITY" if probable else None,
            probable_duplicate_of=sorted(
                f"commercial:{other[0]}:{other[1]}" for other in family_members[family_of[ck_pt]] if other != ck_pt
            ),
        ))
    for ck_pt in sorted(commercial_review_buckets):
        ck, pt = ck_pt
        reason = (
            "MULTIPLE_TVV_COLLISION"
            if len(tvv_by_commercial.get(ck_pt, [])) > 1
            else "INSUFFICIENT_OR_AMBIGUOUS_COMMERCIAL_IDENTITY"
        )
        entities.append(_build_entity(
            group_key=f"review:{ck}:{pt}",
            match_method="AMBIGUOUS_REVIEW_QUEUE",
            items=sorted(commercial_review_buckets[ck_pt], key=_sort_key),
            tol_map=tol_map,
            force_ambiguous=True,
            ambiguity_reason=reason,
        ))

    ambiguous_count = sum(1 for e in entities if e["reconciliation_status"] == "AMBIGUOUS_REVIEW_REQUIRED")
    conflict_count = sum(1 for e in entities if e["reconciliation_status"] == "CONFLICT_PRESERVED")
    return {
        "schema_version": SCHEMA_VERSION,
        "engine": "cross-source-reconciliation",
        "network_calls": 0,
        "catalog_writes": 0,
        "verified_retrieval_available": bool(catalog_quality.GATES.get("VERIFIED_RETRIEVAL_AVAILABLE", False)),
        "input_record_count": len(prepared),
        "entity_count": len(entities),
        "ambiguous_review_count": ambiguous_count,
        "conflict_preserved_count": conflict_count,
        "entities": entities,
    }


def _build_entity(
    *,
    group_key: str,
    match_method: str,
    items: list[dict[str, Any]],
    tol_map: dict[str, float],
    force_ambiguous: bool,
    ambiguity_reason: str | None,
    probable_duplicate_of: list[str] | None = None,
) -> dict[str, Any]:
    make_slugs = sorted({i["canon"]["make_slug"] for i in items if i["canon"].get("make_slug")})
    model_slugs = sorted({i["canon"]["model_slug"] for i in items if i["canon"].get("model_slug")})
    if len(make_slugs) > 1 or len(model_slugs) > 1:
        force_ambiguous = True
        ambiguity_reason = "CONFLICTING_COMMERCIAL_IDENTITY_ON_SAME_TVV"

    field_observations: dict[str, list[dict[str, Any]]] = defaultdict(list)
    market_prices: dict[str, list[dict[str, Any]]] = defaultdict(list)
    guard_flags: list[str] = []

    for item in items:
        raw = item["raw"]
        specs = raw.get("specifications") if isinstance(raw.get("specifications"), dict) else {}
        cycle = _norm_upper(raw.get("measurement_cycle") or specs.get("measurement_cycle")) or "UNSPECIFIED"
        mass_defs = raw.get("mass_definitions") if isinstance(raw.get("mass_definitions"), dict) else {}
        source_paths = raw.get("source_field_paths") if isinstance(raw.get("source_field_paths"), dict) else {}
        base_obs = {
            "source_system": item["source_system"],
            "record_id": item["record_id"],
            "market": item["market"],
            "measurement_cycle": cycle,
            # Original provenance travels with every observation, unchanged.
            "provenance": item["provenance"],
            "trust": (
                "UNAUTHENTICATED_A11_CLAIM" if item["source_system"] in RESEARCH_ONLY_SOURCES
                else "UNVERIFIED_SOURCE_RECORD"
            ),
        }

        if specs.get("own_weight_kg") is not None:
            guard_flags.append(f"FOREIGN_MASS_CANNOT_SUBSTITUTE_AT_EIGENGEWICHT:{item['source_system']}:{item['market']}")

        for field in FIELD_TOLERANCES:
            raw_value = specs.get(field)
            val = _extract_finite_metric(raw_value, field)
            if val is not None:
                obs = {**base_obs, "value": val, "original_value": raw_value}
                if field in source_paths:
                    obs["source_field_path"] = source_paths[field]
                if field in MASS_FIELDS:
                    obs["mass_definition"] = _norm_upper(mass_defs.get(field)) or "UNSPECIFIED"
                field_observations[field].append(obs)

        price = item["price"]
        if price is not None:
            market_prices[f"{price['market']}:{price['currency']}"].append({
                "source_system": item["source_system"],
                "record_id": item["record_id"],
                **price,
            })

    conflicts: list[dict[str, Any]] = []
    reconciled_metrics: dict[str, Any] = {}
    for field in sorted(field_observations):
        obs_list = field_observations[field]
        values = sorted(o["value"] for o in obs_list)
        span = round(values[-1] - values[0], 4)
        tol = tol_map[field]
        cycles = {o["measurement_cycle"] for o in obs_list if o["measurement_cycle"] != "UNSPECIFIED"}
        cycle_conflict = len(cycles) > 1
        # Mass values are only comparable under one definition; an unspecified
        # definition is never assumed to match a declared one.
        definitions = {o["mass_definition"] for o in obs_list if "mass_definition" in o}
        definition_conflict = len(definitions) > 1
        # Research-only sources (MOTOR ATLAS) never count as independent corroboration.
        sources = sorted({o["source_system"] for o in obs_list if o["source_system"] not in RESEARCH_ONLY_SOURCES})
        if span > tol or cycle_conflict or definition_conflict:
            conflicts.append({
                "field": field,
                "min_value": values[0],
                "max_value": values[-1],
                "span": span,
                "tolerance": tol,
                "cycle_conflict": cycle_conflict,
                "definition_conflict": definition_conflict,
                "observations": obs_list,
            })
            reconciled_metrics[field] = None
        elif not sources:
            # Only unauthenticated research observations: nothing to reconcile.
            reconciled_metrics[field] = {
                "candidate_value": None,
                "independent_sources": [],
                "status": "RESEARCH_ONLY_UNAUTHENTICATED",
                **ANALYTICAL_CANDIDATE_FLAGS,
            }
        else:
            reconciled_metrics[field] = {
                # An analytical candidate only: never a statutory input, never a
                # verified value, never selected by source authority.
                "candidate_value": round(math.fsum(values) / len(values), 3) if len(set(values)) > 1 else values[0],
                "candidate_method": "MEAN_WITHIN_TOLERANCE" if len(set(values)) > 1 else "SINGLE_DISTINCT_VALUE",
                "independent_sources": sources,
                "status": "AGREED_UNVERIFIED" if len(sources) >= 2 else "SINGLE_SOURCE_UNVERIFIED",
                **ANALYTICAL_CANDIDATE_FLAGS,
            }

    # Within-market price conflicts only (never across GB/AT/DE).
    for mkey, p_list in sorted(market_prices.items()):
        pvals = {p["list_price_minor"] for p in p_list}
        if len(pvals) > 1:
            conflicts.append({
                "field": f"price.{mkey}",
                "min_value": min(pvals),
                "max_value": max(pvals),
                "observations": p_list,
            })

    if force_ambiguous:
        status = "AMBIGUOUS_REVIEW_REQUIRED"
    elif conflicts:
        status = "CONFLICT_PRESERVED"
    else:
        status = "UNVERIFIED_OFFLINE_CANDIDATE"

    entity = {
        "group_key": group_key,
        "match_method": match_method,
        "reconciliation_status": status,
        "ambiguity_reason": ambiguity_reason,
        "sources": sorted({i["source_system"] for i in items}),
        "record_ids": [i["record_id"] for i in items],
        "markets_observed": sorted({i["market"] for i in items}),
        "powertrains_observed": sorted({i["canon"]["powertrain"] for i in items}),
        "a11_acceptance_authenticated": False,
        "unauthenticated_research_record_ids": [
            i["record_id"] for i in items if i["source_system"] in RESEARCH_ONLY_SOURCES
        ],
        "at_eigengewicht_kg": None,
        "austrian_statutory_status": "UNKNOWN_PENDING_AT_COC_OR_ZULASSUNGSSCHEIN",
        "statutory_guard_flags": sorted(set(guard_flags)),
        "reconciled_metrics": reconciled_metrics,
        "preserved_observations": dict(sorted(field_observations.items())),
        "market_isolated_prices": dict(sorted(market_prices.items())),
        "conflicts": conflicts,
        "corroboration_gate": {
            "verified_retrieval_available": bool(catalog_quality.GATES.get("VERIFIED_RETRIEVAL_AVAILABLE", False)),
            "can_promote_to_verified": False,
        },
    }
    if probable_duplicate_of:
        entity["probable_duplicate_of"] = probable_duplicate_of
    return entity


# --------------------------------------------------------------------------
# Adapter output mapping (A21 RDW, A22 ADEME) — no value is inferred.
# --------------------------------------------------------------------------

_RDW_FIELD_MAP: tuple[tuple[str, str, str], ...] = (
    ("powertrain_specs", "continuous_power_30min_kw", "continuous_power_30min_kw"),
    ("powertrain_specs", "peak_power_kw", "peak_power_kw"),
    ("powertrain_specs", "engine_displacement_cm3", "engine_displacement_cm3"),
    ("dimensions", "mass_in_running_order_kg", "mass_in_running_order_kg"),
    ("dimensions", "max_permissible_mass_kg", "max_permissible_mass_kg"),
    ("wltp", "electric_consumption_wh_km", "wltp_electric_wh_km"),
    ("wltp", "fuel_consumption_l_per_100km", "wltp_fuel_l_per_100km"),
    ("wltp", "co2_wltp_gpkm", "co2_wltp_gpkm"),
)
_ADEME_SCALAR_MAP: tuple[tuple[str, str], ...] = (
    ("continuous_power_30min_kw", "continuous_power_30min_kw"),
    ("peak_power_kw", "peak_power_kw"),
    ("engine_displacement_cm3", "engine_displacement_cm3"),
)
_ADEME_RANGE_MAP: tuple[tuple[str, str, str], ...] = (
    ("mass_definitions", "mass_in_running_order_kg", "mass_in_running_order_kg"),
    ("wltp_ranges", "electric_consumption_wh_km", "wltp_electric_wh_km"),
    ("wltp_ranges", "fuel_consumption_l_per_100km", "wltp_fuel_l_per_100km"),
    ("emissions", "co2_wltp_gpkm", "co2_wltp_gpkm"),
)


def _carry_provenance(rec: dict[str, Any]) -> dict[str, Any]:
    """Copy the adapter's provenance block unchanged (no field is dropped or added)."""
    prov = rec.get("provenance") if isinstance(rec.get("provenance"), dict) else {}
    return json.loads(json.dumps(prov))


# Source mass definitions. They are labels, not conversions: values under
# different definitions are never averaged (they become a definition conflict).
RDW_MASS_DEFINITIONS = {
    "mass_in_running_order_kg": "NL_RDW_MASSA_RIJKLAAR",
    "max_permissible_mass_kg": "TECHNICALLY_PERMISSIBLE_MAX_LADEN_MASS",
}
ADEME_MASS_DEFINITIONS = {
    "mass_in_running_order_kg": "EU_MRO_MASSE_OM_INCL_75KG_DRIVER",
}


def _identity_subset(ident: dict[str, Any]) -> dict[str, Any]:
    keys = ("make", "model", "generation", "variant_name", "model_year_from", "powertrain")
    return {k: ident[k] for k in keys if ident.get(k) is not None}


def _map_rdw_record(rec: dict[str, Any], idx: int) -> dict[str, Any]:
    ident = rec.get("identity") if isinstance(rec.get("identity"), dict) else {}
    tvv = rec.get("tvv") if isinstance(rec.get("tvv"), dict) else {}
    conflicted = set(rec.get("intra_tvv_conflicts") or [])
    specs: dict[str, Any] = {}
    paths: dict[str, str] = {}
    for section, src_field, dst_field in _RDW_FIELD_MAP:
        block = rec.get(section) if isinstance(rec.get(section), dict) else {}
        if dst_field in conflicted or src_field in conflicted:
            continue
        if block.get(src_field) is not None:
            specs[dst_field] = block[src_field]
            paths[dst_field] = f"{section}.{src_field}"
    tvv_key = "|".join(_norm(tvv.get(k)) for k in ("type_approval_number", "variant_code", "version_code"))
    return {
        "record_id": (
            f"rdw-{tvv_key}|{_norm(ident.get('powertrain'))}" if tvv_key.strip("|") else f"rdw-adapter-{idx}"
        ),
        "source_system": "RDW",
        "market": rec.get("market"),
        "measurement_cycle": "WLTP",
        "tvv": {k: tvv.get(k) for k in ("type_approval_number", "variant_code", "version_code")},
        "identity": _identity_subset(ident),
        "specifications": specs,
        "source_field_paths": paths,
        "mass_definitions": {k: v for k, v in RDW_MASS_DEFINITIONS.items() if k in specs},
        "provenance": _carry_provenance(rec),
    }


def _map_ademe_record(rec: dict[str, Any], idx: int) -> dict[str, Any]:
    ident = rec.get("identity") if isinstance(rec.get("identity"), dict) else {}
    specs: dict[str, Any] = {}
    paths: dict[str, str] = {}
    engine = rec.get("engine_specifications") if isinstance(rec.get("engine_specifications"), dict) else {}
    for src_field, dst_field in _ADEME_SCALAR_MAP:
        if engine.get(src_field) is not None:
            specs[dst_field] = engine[src_field]
            paths[dst_field] = f"engine_specifications.{src_field}"
    for section, src_field, dst_field in _ADEME_RANGE_MAP:
        block = rec.get(section) if isinstance(rec.get(section), dict) else {}
        if section == "mass_definitions":
            lo, hi = block.get(f"{src_field}_min"), block.get(f"{src_field}_max")
            path = f"{section}.{src_field}_min==_max"
        else:
            rng = block.get(src_field) if isinstance(block.get(src_field), dict) else {}
            lo, hi = rng.get("min"), rng.get("max")
            path = f"{section}.{src_field}.min==max"
        # A published range is only a single value when both bounds agree.
        if lo is not None and lo == hi:
            specs[dst_field] = lo
            paths[dst_field] = path
    identity = _identity_subset({
        **ident,
        "variant_name": ident.get("commercial_description"),
        "model_year_from": ident.get("model_year"),
    })
    tvv = ident.get("tvv") if isinstance(ident.get("tvv"), dict) else {}
    return {
        "record_id": f"ademe-{_norm(rec.get('source_row_id')) or idx}",
        "source_system": "ADEME",
        "market": rec.get("market"),
        "measurement_cycle": "WLTP",
        "tvv": {k: tvv.get(k) for k in ("type_approval_number", "variant_code", "version_code")},
        "identity": identity,
        "specifications": specs,
        "source_field_paths": paths,
        "mass_definitions": {k: v for k, v in ADEME_MASS_DEFINITIONS.items() if k in specs},
        "provenance": _carry_provenance(rec),
    }


def adapter_report_to_records(report: dict[str, Any]) -> list[dict[str, Any]]:
    """Map an A21 RDW or A22 ADEME adapter report onto reconciliation input records."""
    if not isinstance(report, dict):
        raise ReconciliationError("Adapter report must be a JSON object")
    adapter = report.get("adapter")
    records = report.get("records")
    if not isinstance(records, list):
        raise ReconciliationError("Adapter report missing 'records' list")
    if adapter == "rdw-offline-adapter":
        mapper = _map_rdw_record
    elif adapter == "ademe-offline-adapter":
        mapper = _map_ademe_record
    else:
        raise ReconciliationError(f"Unsupported adapter report '{adapter}'")
    out: list[dict[str, Any]] = []
    for idx, rec in enumerate(records):
        if not isinstance(rec, dict):
            raise ReconciliationError(f"Adapter record {idx} must be a JSON object")
        out.append(mapper(rec, idx))
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, action="append", required=True,
                        help="Reconciliation input or A21/A22 adapter report; repeatable")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)

    out_path = guard_safe_path(args.out, is_output=True, allow_existing_output=False)
    records: list[dict[str, Any]] = []
    input_shas: list[str] = []
    for in_path in args.input:
        payload, in_sha = read_bounded_json(in_path)
        input_shas.append(in_sha)
        if isinstance(payload, dict) and "adapter" in payload:
            records.extend(adapter_report_to_records(payload))
            continue
        chunk = payload.get("records") if isinstance(payload, dict) else payload
        if not isinstance(chunk, list):
            raise ReconciliationError("Input JSON must contain a list or {'records': [...]} object")
        records.extend(chunk)
    report = reconcile_sources(records)
    report["input_sha256"] = input_shas[0] if len(input_shas) == 1 else sorted(input_shas)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"cross_source_reconciliation: entities={report['entity_count']} out={out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
