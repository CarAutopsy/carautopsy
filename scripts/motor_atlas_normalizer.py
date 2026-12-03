"""Offline normalizer mapping Qwen and Mistral MOTOR ATLAS research into a common contract (A26).

Offline only: zero network requests, zero ``catalog/variants/`` writes, and
no automatic promotion. Reuses ``catalog_quality.normalize_identity`` and
``catalog_quality.GATES['VERIFIED_RETRIEVAL_AVAILABLE']``.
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
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
for _path in (str(SCRIPTS), str(ROOT)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import catalog_quality  # noqa: E402

SCHEMA_VERSION = "1.0"
CONTRACT_NAME = "motor-atlas-common-observation"
MAX_FILE_BYTES = 20 * 1024 * 1024
MAX_RECORDS = 10_000
_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

_POWERTRAIN_MAP = {
    "bev": "bev",
    "electric": "bev",
    "elektro": "bev",
    "phev": "phev",
    "plug-in hybrid": "phev",
    "hev": "hev",
    "full hybrid": "hev",
    "vollhybrid": "hev",
    "hybrid": "hev",
    "diesel": "ice_diesel",
    "ice_diesel": "ice_diesel",
    "petrol": "ice_petrol",
    "benzin": "ice_petrol",
    "ice_petrol": "ice_petrol",
}


class MotorAtlasNormalizerError(ValueError):
    """Fail-closed error for MOTOR ATLAS normalization."""


def _norm(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "").strip())


def _no_duplicate_json_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    obj: dict[str, Any] = {}
    for key, val in pairs:
        if key in obj:
            raise MotorAtlasNormalizerError(f"Duplicate JSON object key detected: {key}")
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
            raise MotorAtlasNormalizerError("Refusing symlink path")
        if is_output and not allow_existing_output:
            raise MotorAtlasNormalizerError("Refusing to overwrite existing output path")
    resolved = path.resolve()
    if is_output:
        for protected in ("catalog", "staging"):
            base = (root / protected).resolve()
            if resolved == base or base in resolved.parents:
                raise MotorAtlasNormalizerError(f"Refusing write inside protected directory '{protected}/'")
    return resolved


def read_bounded_json(path: Path, *, max_bytes: int = MAX_FILE_BYTES, root: Path = ROOT) -> tuple[Any, str]:
    guard_safe_path(path, is_output=False, root=root)
    if not path.exists():
        raise MotorAtlasNormalizerError(f"Input file does not exist: {path}")
    st_link = path.lstat()
    if stat.S_ISLNK(st_link.st_mode) or not stat.S_ISREG(st_link.st_mode):
        raise MotorAtlasNormalizerError("Input path must be a regular non-symlink file")
    with path.open("rb") as fh:
        if not stat.S_ISREG(os.fstat(fh.fileno()).st_mode):
            raise MotorAtlasNormalizerError("Input descriptor is not a regular file")
        raw = fh.read(max_bytes + 1)
    if len(raw) > max_bytes:
        raise MotorAtlasNormalizerError("Input file exceeds MAX_FILE_BYTES bound")
    if not raw.strip():
        raise MotorAtlasNormalizerError("Input file is empty")
    try:
        parsed = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_no_duplicate_json_pairs)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise MotorAtlasNormalizerError("Malformed UTF-8/JSON input") from exc
    return parsed, hashlib.sha256(raw).hexdigest()


def _finite_float(raw: Any, field: str) -> float | None:
    if raw is None or isinstance(raw, bool):
        return None
    try:
        val = float(raw)
    except (TypeError, ValueError) as exc:
        raise MotorAtlasNormalizerError(f"Invalid numeric value for '{field}'") from exc
    if not math.isfinite(val) or val < 0.0:
        raise MotorAtlasNormalizerError(f"Negative or non-finite value for '{field}'")
    return round(val, 4)


def _norm_powertrain(*tokens: Any) -> str:
    for tok in tokens:
        text = _norm(tok).lower()
        if not text:
            continue
        if text in _POWERTRAIN_MAP:
            return _POWERTRAIN_MAP[text]
        for key, mapped in _POWERTRAIN_MAP.items():
            if key in text:
                return mapped
    raise MotorAtlasNormalizerError("Unsupported or missing powertrain classification")


def _detect_format(rec: dict[str, Any]) -> str:
    task = _norm(rec.get("task")).upper()
    agent = _norm(rec.get("research_agent")).lower()
    if task.startswith("MOTOR-ATLAS-MISTRAL") or ("mass_measurements" in rec and "wltp" in rec):
        return "mistral"
    if agent == "qwen" or ("vehicle" in rec and "specs" in rec):
        return "qwen"
    raise MotorAtlasNormalizerError("Unrecognized MOTOR ATLAS research format (expected Mistral or Qwen)")


def _extract_mistral(rec: dict[str, Any], raw_sha: str, idx: int) -> dict[str, Any]:
    ident = rec.get("identity") if isinstance(rec.get("identity"), dict) else {}
    pt = rec.get("powertrain") if isinstance(rec.get("powertrain"), dict) else {}
    masses = rec.get("mass_measurements") if isinstance(rec.get("mass_measurements"), dict) else {}
    wltp = rec.get("wltp") if isinstance(rec.get("wltp"), dict) else {}
    pricing = rec.get("pricing") if isinstance(rec.get("pricing"), dict) else {}
    prov = rec.get("provenance") if isinstance(rec.get("provenance"), dict) else {}
    sources = prov.get("sources") if isinstance(prov.get("sources"), list) else []

    make = _norm(ident.get("make"))
    model = _norm(ident.get("model"))
    market = _norm(ident.get("market")).upper()
    if not make or not model or len(market) != 2:
        raise MotorAtlasNormalizerError(f"Mistral record {idx} missing required make/model/market")

    powertrain_slug = _norm_powertrain(pt.get("hybrid_system_type"), pt.get("fuel"), ident.get("powertrain_name"))
    model_year = ident.get("model_year")
    variant_name = " ".join(x for x in (_norm(ident.get("trim")), _norm(ident.get("powertrain_name"))) if x) or None
    canon = catalog_quality.normalize_identity(
        {
            "identity": {
                "make": make,
                "model": model,
                "generation": _norm(ident.get("generation")) or None,
                "variant_name": variant_name,
                "model_year_from": model_year if isinstance(model_year, int) and not isinstance(model_year, bool) else None,
                "powertrain": powertrain_slug,
            }
        },
        variant_id=f"mistral-{idx}",
    )

    val_eur = _finite_float(pricing.get("value_eur"), "pricing.value_eur")
    price_minor = int(round(val_eur * 100)) if val_eur is not None else None
    doc_dates = sorted({_norm(s.get("document_date")) for s in sources if isinstance(s, dict) and _ISO_DATE_RE.match(_norm(s.get("document_date")))})
    rights_terms = [_norm(s.get("license_terms")) for s in sources if isinstance(s, dict) and _norm(s.get("license_terms"))]

    return {
        "schema_version": SCHEMA_VERSION,
        "contract": CONTRACT_NAME,
        "source_format": "mistral",
        "upstream_task": _norm(rec.get("task")) or "MOTOR-ATLAS-MISTRAL",
        "observation_id": _norm(rec.get("record_id")) or f"mistral-{idx}",
        "market": market,
        "canonical_identity": canon,
        "identity": {
            "make": make,
            "model": model,
            "generation": _norm(ident.get("generation")) or None,
            "trim": _norm(ident.get("trim")) or None,
            "powertrain_name": _norm(ident.get("powertrain_name")) or None,
            "powertrain": powertrain_slug,
            "model_year": canon["model_year_from"],
        },
        "observations": {
            "system_power_kw": _finite_float(pt.get("system_power_kW"), "system_power_kW"),
            "continuous_power_30min_kw": _finite_float(pt.get("continuous_power_30min_kW"), "continuous_power_30min_kW"),
            "displacement_cm3": _finite_float(pt.get("displacement_cm3"), "displacement_cm3"),
            "curb_mass_kg": _finite_float(masses.get("curb_weight_kg"), "curb_weight_kg"),
            "max_permissible_mass_kg": _finite_float(masses.get("gross_vehicle_weight_kg"), "gross_vehicle_weight_kg"),
            "own_weight_kg": None,
            "wltp_consumption_l_100km": _finite_float(wltp.get("consumption_combined_l_100km"), "wltp_l_100km"),
            "wltp_consumption_wh_km": _finite_float(wltp.get("consumption_combined_wh_km"), "wltp_wh_km"),
            "co2_wltp_gpkm": _finite_float(wltp.get("co2_combined_g_km"), "co2_g_km"),
            "list_price_minor": price_minor,
            "currency": _norm(pricing.get("currency")).upper() or "EUR",
            "vat_status": _norm(pricing.get("vat_status")) or None,
        },
        "dates": {
            "retrieved_at": _norm(prov.get("retrieved_at")) or None,
            "price_date": _norm(pricing.get("price_date")) or None,
            "document_dates": doc_dates,
        },
        "rights": {
            "redistribution_allowed": False,
            "rights_status": "RESEARCH_ONLY_UNVERIFIED",
            "license_terms": rights_terms,
            "declared_confidence_ignored": _norm(prov.get("confidence_tier")) or None,
        },
        "field_provenance": prov.get("field_provenance") if isinstance(prov.get("field_provenance"), dict) else {},
        "sources": sources,
        "conflicts": rec.get("conflicts") if isinstance(rec.get("conflicts"), list) else [],
        "missing_fields": rec.get("missing_fields") if isinstance(rec.get("missing_fields"), list) else [],
        "evidence_gate": {
            "evidence_class": "UNVERIFIED_RESEARCH_OBSERVATION",
            "verified_retrieval_available": bool(catalog_quality.GATES.get("VERIFIED_RETRIEVAL_AVAILABLE", False)),
            "can_promote": False,
        },
        "raw_payload_sha256": raw_sha,
        "raw_payload": rec,
    }


def _extract_qwen(rec: dict[str, Any], raw_sha: str, idx: int) -> dict[str, Any]:
    veh = rec.get("vehicle") if isinstance(rec.get("vehicle"), dict) else {}
    specs = rec.get("specs") if isinstance(rec.get("specs"), dict) else {}
    price = rec.get("price") if isinstance(rec.get("price"), dict) else {}
    src = rec.get("source") if isinstance(rec.get("source"), dict) else {}
    rights = rec.get("rights") if isinstance(rec.get("rights"), dict) else {}
    fprov = rec.get("field_provenance") if isinstance(rec.get("field_provenance"), dict) else {}

    make = _norm(veh.get("make"))
    model = _norm(veh.get("model"))
    market = _norm(veh.get("market") or rec.get("market")).upper()
    if not make or not model or len(market) != 2:
        raise MotorAtlasNormalizerError(f"Qwen record {idx} missing required make/model/market")

    powertrain_slug = _norm_powertrain(veh.get("powertrain"), specs.get("fuel_type"))
    model_year = veh.get("model_year")
    canon = catalog_quality.normalize_identity(
        {
            "identity": {
                "make": make,
                "model": model,
                "generation": _norm(veh.get("generation")) or None,
                "variant_name": _norm(veh.get("trim")) or None,
                "model_year_from": model_year if isinstance(model_year, int) and not isinstance(model_year, bool) else None,
                "powertrain": powertrain_slug,
            }
        },
        variant_id=f"qwen-{idx}",
    )

    gross_eur = _finite_float(price.get("gross_eur"), "price.gross_eur")
    price_minor = int(price["list_price_minor"]) if isinstance(price.get("list_price_minor"), int) and not isinstance(price.get("list_price_minor"), bool) else (
        int(round(gross_eur * 100)) if gross_eur is not None else None
    )
    doc_date = _norm(src.get("document_date"))
    return {
        "schema_version": SCHEMA_VERSION,
        "contract": CONTRACT_NAME,
        "source_format": "qwen",
        "upstream_task": _norm(rec.get("task")) or "MOTOR-ATLAS-QWEN",
        "observation_id": _norm(rec.get("id") or rec.get("record_id")) or f"qwen-{idx}",
        "market": market,
        "canonical_identity": canon,
        "identity": {
            "make": make,
            "model": model,
            "generation": _norm(veh.get("generation")) or None,
            "trim": _norm(veh.get("trim")) or None,
            "powertrain_name": _norm(veh.get("powertrain")) or None,
            "powertrain": powertrain_slug,
            "model_year": canon["model_year_from"],
        },
        "observations": {
            "system_power_kw": _finite_float(specs.get("power_kw"), "specs.power_kw"),
            "continuous_power_30min_kw": _finite_float(specs.get("continuous_power_30min_kw"), "specs.continuous_power_30min_kw"),
            "displacement_cm3": _finite_float(specs.get("displacement_cm3"), "specs.displacement_cm3"),
            "curb_mass_kg": _finite_float(specs.get("curb_mass_kg"), "specs.curb_mass_kg"),
            "max_permissible_mass_kg": _finite_float(specs.get("max_permissible_mass_kg"), "specs.max_permissible_mass_kg"),
            "own_weight_kg": None,
            "wltp_consumption_l_100km": _finite_float(specs.get("wltp_l_100km"), "specs.wltp_l_100km"),
            "wltp_consumption_wh_km": _finite_float(specs.get("wltp_wh_km"), "specs.wltp_wh_km"),
            "co2_wltp_gpkm": _finite_float(specs.get("co2_g_km"), "specs.co2_g_km"),
            "list_price_minor": price_minor,
            "currency": _norm(price.get("currency")).upper() or "EUR",
            "vat_status": _norm(price.get("vat_basis")) or None,
        },
        "dates": {
            "retrieved_at": _norm(src.get("retrieved_at")) or None,
            "price_date": _norm(price.get("price_as_of")) or None,
            "document_dates": [doc_date] if _ISO_DATE_RE.match(doc_date) else [],
        },
        "rights": {
            "redistribution_allowed": False,
            "rights_status": _norm(rights.get("status")) or "RESEARCH_ONLY_UNVERIFIED",
            "license_terms": [_norm(rights.get("license_terms"))] if _norm(rights.get("license_terms")) else [],
            "declared_confidence_ignored": _norm(rec.get("confidence")) or None,
        },
        "field_provenance": fprov,
        "sources": [src] if src else [],
        "conflicts": rec.get("conflicts") if isinstance(rec.get("conflicts"), list) else [],
        "missing_fields": rec.get("missing_fields") if isinstance(rec.get("missing_fields"), list) else [],
        "evidence_gate": {
            "evidence_class": "UNVERIFIED_RESEARCH_OBSERVATION",
            "verified_retrieval_available": bool(catalog_quality.GATES.get("VERIFIED_RETRIEVAL_AVAILABLE", False)),
            "can_promote": False,
        },
        "raw_payload_sha256": raw_sha,
        "raw_payload": rec,
    }


def normalize_motor_atlas_payload(
    payload: Any,
    *,
    verified_binding: Any = None,
) -> dict[str, Any]:
    """Normalize a list or single dict of Mistral/Qwen research payloads offline."""
    if verified_binding is not None:
        raise MotorAtlasNormalizerError(
            "Caller-supplied verified_binding rejected while VERIFIED_RETRIEVAL_AVAILABLE is False"
        )
    records = payload if isinstance(payload, list) else ([payload] if isinstance(payload, dict) else None)
    if records is None or not records:
        raise MotorAtlasNormalizerError("MOTOR ATLAS input must be a non-empty list or JSON object")
    if len(records) > MAX_RECORDS:
        raise MotorAtlasNormalizerError("Record count exceeds MAX_RECORDS bound")

    normalized: list[dict[str, Any]] = []
    for idx, rec in enumerate(records):
        if not isinstance(rec, dict):
            raise MotorAtlasNormalizerError(f"Record {idx} must be a JSON object")
        raw_sha = hashlib.sha256(
            json.dumps(rec, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        ).hexdigest()
        fmt = _detect_format(rec)
        if fmt == "mistral":
            normalized.append(_extract_mistral(rec, raw_sha, idx))
        else:
            normalized.append(_extract_qwen(rec, raw_sha, idx))

    return {
        "schema_version": SCHEMA_VERSION,
        "contract": CONTRACT_NAME,
        "network_calls": 0,
        "catalog_writes": 0,
        "verified_retrieval_available": bool(catalog_quality.GATES.get("VERIFIED_RETRIEVAL_AVAILABLE", False)),
        "record_count": len(normalized),
        "observations": normalized,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, nargs="+", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)

    out_path = guard_safe_path(args.out, is_output=True, allow_existing_output=False)
    all_obs: list[dict[str, Any]] = []
    input_hashes: list[dict[str, str]] = []
    for p in args.input:
        payload, sha = read_bounded_json(p)
        res = normalize_motor_atlas_payload(payload)
        all_obs.extend(res["observations"])
        input_hashes.append({"path": p.name, "sha256": sha})

    bundle = {
        "schema_version": SCHEMA_VERSION,
        "contract": CONTRACT_NAME,
        "network_calls": 0,
        "catalog_writes": 0,
        "record_count": len(all_obs),
        "inputs": input_hashes,
        "observations": all_obs,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(bundle, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"motor_atlas_normalizer: observations={bundle['record_count']} out={out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
