"""Deterministic offline cross-source vehicle reconciliation (A23).

Reconciles normalized records across six documented sources:
``EEA``, ``RDW``, ``ADEME``, ``ASTRA``, ``VCA``, and ``MOTOR_ATLAS``.

Core invariants:
- Reuses ``catalog_quality.normalize_identity``, ``has_sufficient_identity``,
  and ``catalog_quality.GATES`` (`VERIFIED_RETRIEVAL_AVAILABLE`).
- Exact normalized EU TVV matching ``(type_approval_number, variant_code,
  version_code)`` takes priority over commercial identity matching.
- Ambiguous commercial-identity groups, multi-TVV collisions, or conflicting
  identity/powertrain records are routed to ``AMBIGUOUS_REVIEW_REQUIRED``
  and never silently auto-merged.
- Conflicting metric observations and market-specific prices/weights are
  preserved explicitly (strict ``AT`` / ``DE`` / ``CH`` / ``FR`` / ``GB`` / ``NL`` / ``EU`` isolation).
- Foreign running-order or unladen masses (``EEA``, ``RDW``, ``ADEME``,
  ``ASTRA``, ``VCA``, ``MOTOR_ATLAS``) NEVER substitute Austrian statutory
  ``Eigengewicht`` (KDV 1967 § 1k).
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

SCHEMA_VERSION = "1.0"
SUPPORTED_SOURCES = frozenset({"EEA", "RDW", "ADEME", "ASTRA", "VCA", "MOTOR_ATLAS"})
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


def _reject_verified_promotion(records: list[dict[str, Any]], verified_binding: Any) -> None:
    if catalog_quality.GATES.get("VERIFIED_RETRIEVAL_AVAILABLE") is True:
        return
    if verified_binding is not None:
        raise ReconciliationError("verified_binding rejected while VERIFIED_RETRIEVAL_AVAILABLE is False")
    for idx, rec in enumerate(records):
        prov = rec.get("provenance") if isinstance(rec.get("provenance"), dict) else {}
        if prov.get("confidence") == "official" or prov.get("license_verified") is True or prov.get("evidence_class") == "VERIFIED_OFFICIAL_SOURCE":
            raise ReconciliationError(
                f"Record {idx} asserts self-attested verified provenance while VERIFIED_RETRIEVAL_AVAILABLE is False"
            )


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
    for idx, rec in enumerate(records):
        if not isinstance(rec, dict):
            raise ReconciliationError(f"Record {idx} must be a JSON object")
        source_sys = _norm_upper(rec.get("source_system"))
        if source_sys not in SUPPORTED_SOURCES:
            raise ReconciliationError(f"Record {idx} has unsupported source_system '{source_sys}'")
        market = _norm_upper(rec.get("market"))
        if not market or len(market) != 2:
            raise ReconciliationError(f"Record {idx} missing valid 2-letter market")
        canon = _normalize_record_identity(rec, idx)
        tvv = _extract_tvv(rec)
        prepared.append({
            "index": idx,
            "source_system": source_sys,
            "market": market,
            "record_id": _norm(rec.get("record_id") or f"{source_sys.lower()}-{idx}"),
            "canon": canon,
            "tvv": tvv,
            "raw": rec,
        })

    # Tier 1: Group exact normalized full TVV + powertrain first.
    tvv_buckets: dict[tuple[tuple[str, str, str], str], list[dict[str, Any]]] = defaultdict(list)
    no_tvv_records: list[dict[str, Any]] = []
    for item in prepared:
        if item["tvv"] is not None:
            tvv_buckets[(item["tvv"], item["canon"]["powertrain"])].append(item)
        else:
            no_tvv_records.append(item)

    # Tier 2: Attach non-TVV records strictly only when commercial canonical key
    # has sufficient specificity and maps uniquely to 0 or 1 TVV bucket; any
    # multi-TVV collision or underspecified identity forces AMBIGUOUS_REVIEW_REQUIRED.
    tvv_by_commercial: dict[tuple[str, str], list[tuple[tuple[str, str, str], str]]] = defaultdict(list)
    for (tvv, pt) in sorted(tvv_buckets):
        bucket = tvv_buckets[(tvv, pt)]
        for item in bucket:
            ck = item["canon"]["canonical_key"]
            if catalog_quality.has_sufficient_identity(item["canon"]):
                pair = (tvv, pt)
                if pair not in tvv_by_commercial[(ck, pt)]:
                    tvv_by_commercial[(ck, pt)].append(pair)

    commercial_review_buckets: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    tier2_buckets: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for item in no_tvv_records:
        ck = item["canon"]["canonical_key"]
        pt = item["canon"]["powertrain"]
        if not catalog_quality.has_sufficient_identity(item["canon"]):
            commercial_review_buckets[(ck, pt)].append(item)
            continue
        candidate_tvvs = tvv_by_commercial.get((ck, pt), [])
        if len(candidate_tvvs) == 1:
            tvv_buckets[candidate_tvvs[0]].append(item)
        elif len(candidate_tvvs) > 1:
            commercial_review_buckets[(ck, pt)].append(item)
        else:
            tier2_buckets[(ck, pt)].append(item)

    entities: list[dict[str, Any]] = []
    for key in sorted(tvv_buckets):
        tvv, pt = key
        entities.append(_build_entity(
            group_key=f"tvv:{'|'.join(tvv)}:{pt}",
            match_method="EXACT_TVV_MATCH",
            items=tvv_buckets[key],
            tol_map=tol_map,
            force_ambiguous=False,
            ambiguity_reason=None,
        ))
    for key in sorted(tier2_buckets):
        ck, pt = key
        entities.append(_build_entity(
            group_key=f"commercial:{ck}:{pt}",
            match_method="COMMERCIAL_IDENTITY_FALLBACK",
            items=tier2_buckets[key],
            tol_map=tol_map,
            force_ambiguous=False,
            ambiguity_reason=None,
        ))
    for key in sorted(commercial_review_buckets):
        ck, pt = key
        items = commercial_review_buckets[key]
        reason = (
            "MULTIPLE_TVV_COLLISION"
            if len(tvv_by_commercial.get(key, [])) > 1
            else "INSUFFICIENT_OR_AMBIGUOUS_COMMERCIAL_IDENTITY"
        )
        entities.append(_build_entity(
            group_key=f"review:{ck}:{pt}",
            match_method="AMBIGUOUS_REVIEW_QUEUE",
            items=items,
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
) -> dict[str, Any]:
    make_slugs = sorted({i["canon"]["make_slug"] for i in items if i["canon"].get("make_slug")})
    model_slugs = sorted({i["canon"]["model_slug"] for i in items if i["canon"].get("model_slug")})
    identity_conflict = len(make_slugs) > 1 or len(model_slugs) > 1
    if identity_conflict:
        force_ambiguous = True
        ambiguity_reason = "CONFLICTING_COMMERCIAL_IDENTITY_ON_SAME_TVV"

    field_observations: dict[str, list[dict[str, Any]]] = defaultdict(list)
    market_prices: dict[str, list[dict[str, Any]]] = defaultdict(list)
    guard_flags: list[str] = []
    at_eigengewicht_observations: list[Any] = []

    for item in items:
        raw = item["raw"]
        specs = raw.get("specifications") if isinstance(raw.get("specifications"), dict) else {}
        cycle = _norm_upper(raw.get("measurement_cycle") or specs.get("measurement_cycle")) or "UNSPECIFIED"
        base_obs = {
            "source_system": item["source_system"],
            "record_id": item["record_id"],
            "market": item["market"],
            "measurement_cycle": cycle,
        }

        if specs.get("own_weight_kg") is not None:
            guard_flags.append(f"FOREIGN_MASS_CANNOT_SUBSTITUTE_AT_EIGENGEWICHT:{item['source_system']}:{item['market']}")

        for field in FIELD_TOLERANCES:
            val = _extract_finite_metric(specs.get(field), field)
            if val is not None:
                field_observations[field].append({**base_obs, "value": val})

        price = raw.get("price")
        if isinstance(price, dict) and price.get("list_price_minor") is not None:
            p_mkt = _norm_upper(price.get("market") or item["market"])
            p_curr = _norm_upper(price.get("currency")) or "UNKNOWN"
            market_prices[f"{p_mkt}:{p_curr}"].append({
                "source_system": item["source_system"],
                "record_id": item["record_id"],
                "market": p_mkt,
                "currency": p_curr,
                "list_price_minor": int(price["list_price_minor"]),
                "price_as_of": price.get("price_as_of"),
                "price_tier": price.get("price_tier"),
            })

    conflicts: list[dict[str, Any]] = []
    reconciled_metrics: dict[str, Any] = {}
    for field in sorted(field_observations):
        obs_list = field_observations[field]
        values = [o["value"] for o in obs_list]
        span = round(max(values) - min(values), 4)
        tol = tol_map[field]
        cycles = {o["measurement_cycle"] for o in obs_list if o["measurement_cycle"] != "UNSPECIFIED"}
        cycle_conflict = len(cycles) > 1
        sources = sorted({o["source_system"] for o in obs_list})
        if span > tol or cycle_conflict:
            conflicts.append({
                "field": field,
                "min_value": min(values),
                "max_value": max(values),
                "span": span,
                "tolerance": tol,
                "cycle_conflict": cycle_conflict,
                "observations": obs_list,
            })
            reconciled_metrics[field] = None
        else:
            reconciled_metrics[field] = {
                "value": round(sum(values) / len(values), 3) if len(set(values)) > 1 else values[0],
                "independent_sources": sources,
                "status": "AGREED_UNVERIFIED" if len(sources) >= 2 else "SINGLE_SOURCE_UNVERIFIED",
            }

    # Check within-market price conflicts separately (never across GB/AT/DE).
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

    return {
        "group_key": group_key,
        "match_method": match_method,
        "reconciliation_status": status,
        "ambiguity_reason": ambiguity_reason,
        "sources": sorted({i["source_system"] for i in items}),
        "markets_observed": sorted({i["market"] for i in items}),
        "at_eigengewicht_kg": None if not at_eigengewicht_observations else at_eigengewicht_observations[0],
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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)

    out_path = guard_safe_path(args.out, is_output=True, allow_existing_output=False)
    payload, in_sha = read_bounded_json(args.input)
    records = payload.get("records") if isinstance(payload, dict) else payload
    if not isinstance(records, list):
        raise ReconciliationError("Input JSON must contain a list or {'records': [...]} object")
    report = reconcile_sources(records)
    report["input_sha256"] = in_sha
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"cross_source_reconciliation: entities={report['entity_count']} out={out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
