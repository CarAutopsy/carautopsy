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
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
for _path in (str(SCRIPTS), str(ROOT)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import catalog_quality  # noqa: E402

SCHEMA_VERSION = "1.2"
CONTRACT_NAME = "motor-atlas-common-observation"
MAX_FILE_BYTES = 20 * 1024 * 1024
MAX_RECORDS = 10_000
MAX_PLAUSIBLE_PRICE_MAJOR = 10_000_000.0
MAX_PLAUSIBLE_PRICE_MINOR = 1_000_000_000
_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_CURRENCY_RE = re.compile(r"^[A-Z]{3}$")

MARKET_EXPECTED_CURRENCY: dict[str, str] = {
    "AT": "EUR",
    "DE": "EUR",
    "FR": "EUR",
    "NL": "EUR",
    "EU": "EUR",
    "CH": "CHF",
    "GB": "GBP",
}

_POWERTRAIN_MAP = {
    "bev": "bev",
    "electric": "bev",
    "elektro": "bev",
    "phev": "phev",
    "plug-in hybrid": "phev",
    "hev": "hev",
    "full hybrid": "hev",
    "vollhybrid": "hev",
    "mhev": "mhev",
    "mild hybrid": "mhev",
    "hybrid": "hev",
    "diesel": "ice_diesel",
    "ice_diesel": "ice_diesel",
    "petrol": "ice_petrol",
    "benzin": "ice_petrol",
    "ice_petrol": "ice_petrol",
}

_EXACT_PRICE_TYPES = frozenset({"exact", "exact_trim", "trim_list", "list_price", "fixed"})
_STARTING_PRICE_TYPES = frozenset({"starting_from", "from", "ab", "starting", "base_from", "starting_price"})


class MotorAtlasNormalizerError(ValueError):
    """Fail-closed error for MOTOR ATLAS normalization."""


def _norm(value: Any) -> str:
    text = unicodedata.normalize("NFC", str(value or ""))
    return re.sub(r"\s+", " ", text.strip())


def _nfc_obj(value: Any) -> Any:
    if isinstance(value, str):
        return unicodedata.normalize("NFC", value)
    if isinstance(value, list):
        return [_nfc_obj(v) for v in value]
    if isinstance(value, dict):
        return {
            (unicodedata.normalize("NFC", k) if isinstance(k, str) else k): _nfc_obj(v)
            for k, v in value.items()
        }
    return value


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
    if raw is None:
        return None
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        raise MotorAtlasNormalizerError(f"Non-numeric value for '{field}' (strings/booleans rejected)")
    val = float(raw)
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


def _extract_price_block(raw_price: dict[str, Any], *, date_key: str, market: str) -> dict[str, Any]:
    minor: int | None = None
    if "amount_minor" in raw_price and raw_price["amount_minor"] is not None:
        raw_minor = raw_price["amount_minor"]
        if isinstance(raw_minor, bool) or not isinstance(raw_minor, int):
            raise MotorAtlasNormalizerError("Non-integer value for 'price.amount_minor'")
        minor = raw_minor
    elif "list_price_minor" in raw_price and raw_price["list_price_minor"] is not None:
        raw_minor = raw_price["list_price_minor"]
        if isinstance(raw_minor, bool) or not isinstance(raw_minor, int):
            raise MotorAtlasNormalizerError("Non-integer value for 'price.list_price_minor'")
        minor = raw_minor
    else:
        for candidate in ("amount", "value_eur", "amount_eur", "gross_eur", "price_eur"):
            val = _finite_float(raw_price.get(candidate), f"price.{candidate}")
            if val is not None:
                if val > MAX_PLAUSIBLE_PRICE_MAJOR:
                    raise MotorAtlasNormalizerError(f"Price amount out of plausible bounds: {val}")
                minor = int(round(val * 100))
                break
    if minor is not None and (minor < 0 or minor > MAX_PLAUSIBLE_PRICE_MINOR):
        raise MotorAtlasNormalizerError(f"Price minor amount out of plausible bounds: {minor}")

    raw_cur = _norm(raw_price.get("currency")).upper()
    currency = raw_cur if _CURRENCY_RE.match(raw_cur) else "UNKNOWN"
    expected_cur = MARKET_EXPECTED_CURRENCY.get(market)
    currency_mismatch = bool(
        currency != "UNKNOWN" and expected_cur is not None and currency != expected_cur
    )
    price_flags = ["MARKET_CURRENCY_MISMATCH"] if currency_mismatch else []

    raw_vat = _norm(raw_price.get("vat_status") or raw_price.get("vat_basis"))
    if raw_vat:
        vat_status = raw_vat
    elif raw_price.get("vat_included") is True:
        vat_status = "incl_vat"
    elif raw_price.get("vat_included") is False:
        vat_status = "excl_vat"
    else:
        vat_status = "UNKNOWN"

    ptype = _norm(raw_price.get("price_class") or raw_price.get("price_type") or raw_price.get("pricing_basis")).lower()
    if raw_price.get("is_starting_price") is True or ptype in _STARTING_PRICE_TYPES:
        price_class = "STARTING_FROM"
    elif ptype in _EXACT_PRICE_TYPES or raw_price.get("is_starting_price") is False:
        price_class = "EXACT"
    else:
        price_class = "UNKNOWN"

    currency_valid = currency != "UNKNOWN" and not currency_mismatch
    list_price_minor = minor if (minor is not None and price_class == "EXACT" and currency_valid) else None
    starting_price_minor = minor if (minor is not None and price_class == "STARTING_FROM" and currency_valid) else None
    price_date = _norm(raw_price.get(date_key) or raw_price.get("price_date") or raw_price.get("price_as_of")) or None

    return {
        "price": {
            "amount_minor": minor,
            "price_class": price_class,
            "currency": currency,
            "vat_status": vat_status,
            "price_date": price_date,
            "currency_market_mismatch": currency_mismatch,
            "price_flags": price_flags,
        },
        "list_price_minor": list_price_minor,
        "starting_price_minor": starting_price_minor,
        "price_class": price_class,
        "currency": currency,
        "vat_status": vat_status,
        "price_date": price_date,
    }


def _detect_format(rec: dict[str, Any]) -> str:
    task = _norm(rec.get("task")).upper()
    agent = _norm(rec.get("research_agent")).lower()
    if task.startswith("MOTOR-ATLAS-MISTRAL") or ("mass_measurements" in rec and "wltp" in rec and "identity" in rec):
        return "mistral"
    if (
        agent == "qwen"
        or ("manufacturer" in rec and "model_family" in rec)
        or ("vehicle" in rec and "specs" in rec)
    ):
        return "qwen"
    raise MotorAtlasNormalizerError("Unrecognized MOTOR ATLAS research format (expected Mistral or Qwen)")


def _build_power_dict(
    *,
    system_power_kw: float | None,
    ice_power_kw: float | None,
    electric_motor_power_kw: float | None,
    peak_power_kw: float | None,
    continuous_power_30min_kw: float | None,
    unclassified_power_kw: float | None = None,
) -> dict[str, float | None]:
    return {
        "system_power_kw": system_power_kw,
        "ice_power_kw": ice_power_kw,
        "electric_motor_power_kw": electric_motor_power_kw,
        "peak_power_kw": peak_power_kw,
        "continuous_power_30min_kw": continuous_power_30min_kw,
        "unclassified_power_kw": unclassified_power_kw,
    }


def _extract_mistral(
    rec: dict[str, Any],
    canonical_record_sha: str,
    canonical_content_sha: str,
    artifact_raw_sha: str | None,
    idx: int,
) -> dict[str, Any]:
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
    if not make or not model or len(market) != 2 or not market.isalpha():
        raise MotorAtlasNormalizerError(f"Mistral record {idx} missing required make/model/market")

    obs_id = _norm(rec.get("record_id")) or f"mistral-{canonical_record_sha[:12]}"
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
        variant_id=obs_id,
    )

    power = _build_power_dict(
        system_power_kw=_finite_float(
            pt.get("system_power_kW") if pt.get("system_power_kW") is not None else pt.get("system_power_kw"),
            "system_power_kW",
        ),
        ice_power_kw=_finite_float(
            pt.get("ice_power_kW") if pt.get("ice_power_kW") is not None else pt.get("ice_power_kw"),
            "ice_power_kW",
        ),
        electric_motor_power_kw=_finite_float(
            pt.get("electric_motor_power_kW")
            if pt.get("electric_motor_power_kW") is not None
            else pt.get("electric_motor_power_kw"),
            "electric_motor_power_kW",
        ),
        peak_power_kw=_finite_float(
            pt.get("peak_power_kW") if pt.get("peak_power_kW") is not None else pt.get("peak_power_kw"),
            "peak_power_kW",
        ),
        continuous_power_30min_kw=_finite_float(
            pt.get("continuous_power_30min_kW")
            if pt.get("continuous_power_30min_kW") is not None
            else pt.get("continuous_power_30min_kw"),
            "continuous_power_30min_kW",
        ),
    )

    curb_kg = _finite_float(
        masses.get("curb_weight_kg") if masses.get("curb_weight_kg") is not None else masses.get("curb_mass_kg"),
        "curb_weight_kg",
    )
    mro_kg = _finite_float(masses.get("mass_in_running_order_kg"), "mass_in_running_order_kg")
    explicit_basis = _norm(masses.get("curb_mass_basis") or masses.get("mass_definition"))
    curb_basis = explicit_basis or ("UNKNOWN" if (curb_kg is not None or mro_kg is not None) else None)
    gvw_kg = _finite_float(
        masses.get("gross_vehicle_weight_kg")
        if masses.get("gross_vehicle_weight_kg") is not None
        else masses.get("max_permissible_mass_kg"),
        "gross_vehicle_weight_kg",
    )

    price_info = _extract_price_block(pricing, date_key="price_date", market=market)
    doc_dates = sorted({_norm(s.get("document_date")) for s in sources if isinstance(s, dict) and _ISO_DATE_RE.match(_norm(s.get("document_date")))})
    rights_terms = sorted({_norm(s.get("license_terms")) for s in sources if isinstance(s, dict) and _norm(s.get("license_terms"))})

    unresolved = rec.get("unresolved_fields") if isinstance(rec.get("unresolved_fields"), list) else []
    missing = rec.get("missing_fields") if isinstance(rec.get("missing_fields"), list) else list(unresolved)

    return {
        "schema_version": SCHEMA_VERSION,
        "contract": CONTRACT_NAME,
        "source_format": "mistral",
        "upstream_task": _norm(rec.get("task")) or "MOTOR-ATLAS-MISTRAL",
        "observation_id": obs_id,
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
            **power,
            "power": power,
            "displacement_cm3": _finite_float(pt.get("displacement_cm3"), "displacement_cm3"),
            "curb_mass_kg": curb_kg,
            "mass_in_running_order_kg": mro_kg,
            "max_permissible_mass_kg": gvw_kg,
            "own_weight_kg": None,
            "masses": {
                "curb_mass_kg": curb_kg,
                "curb_mass_basis": curb_basis,
                "mass_in_running_order_kg": mro_kg,
                "max_permissible_mass_kg": gvw_kg,
                "at_eigengewicht_kg": None,
            },
            "wltp_consumption_l_100km": _finite_float(wltp.get("consumption_combined_l_100km"), "wltp_l_100km"),
            "wltp_consumption_wh_km": _finite_float(wltp.get("consumption_combined_wh_km"), "wltp_wh_km"),
            "co2_wltp_gpkm": _finite_float(wltp.get("co2_combined_g_km"), "co2_g_km"),
            "price": price_info["price"],
            "list_price_minor": price_info["list_price_minor"],
            "starting_price_minor": price_info["starting_price_minor"],
            "price_class": price_info["price_class"],
            "currency": price_info["currency"],
            "vat_status": price_info["vat_status"],
        },
        "dates": {
            "retrieved_at": _norm(prov.get("retrieved_at")) or None,
            "price_date": price_info["price_date"],
            "document_dates": doc_dates,
        },
        "rights": {
            "redistribution_allowed": False,
            "rights_status": "RESEARCH_ONLY_UNVERIFIED",
            "declared_rights_status_ignored": None,
            "license_terms": rights_terms,
            "declared_confidence_ignored": _norm(prov.get("confidence_tier")) or None,
        },
        "field_provenance": prov.get("field_provenance") if isinstance(prov.get("field_provenance"), dict) else {},
        "sources": sources,
        "conflicts": rec.get("conflicts") if isinstance(rec.get("conflicts"), list) else [],
        "missing_fields": missing,
        "unresolved_fields": unresolved,
        "evidence_gate": {
            "evidence_class": "UNVERIFIED_RESEARCH_OBSERVATION",
            "verified_retrieval_available": bool(catalog_quality.GATES.get("VERIFIED_RETRIEVAL_AVAILABLE", False)),
            "can_promote": False,
        },
        "artifact_raw_sha256": artifact_raw_sha,
        "canonical_record_sha256": canonical_record_sha,
        "canonical_content_sha256": canonical_content_sha,
    }


def _extract_qwen(
    rec: dict[str, Any],
    canonical_record_sha: str,
    canonical_content_sha: str,
    artifact_raw_sha: str | None,
    idx: int,
) -> dict[str, Any]:
    veh = rec.get("vehicle") if isinstance(rec.get("vehicle"), dict) else {}
    specs = rec.get("specs") if isinstance(rec.get("specs"), dict) else {}
    masses = rec.get("masses") if isinstance(rec.get("masses"), dict) else {}
    wltp = rec.get("wltp") if isinstance(rec.get("wltp"), dict) else {}
    pt_raw = rec.get("powertrain")
    pt = pt_raw if isinstance(pt_raw, dict) else {}
    price = rec.get("price") if isinstance(rec.get("price"), dict) else {}
    prov = rec.get("provenance") if isinstance(rec.get("provenance"), dict) else {}
    rights = rec.get("rights") if isinstance(rec.get("rights"), dict) else {}

    make = _norm(rec.get("manufacturer") or veh.get("make"))
    model = _norm(rec.get("model_family") or veh.get("model"))
    market = _norm(rec.get("market") or veh.get("market")).upper()
    if not make or not model or len(market) != 2 or not market.isalpha():
        raise MotorAtlasNormalizerError(f"Qwen record {idx} missing required manufacturer/model_family/market")

    obs_id = _norm(rec.get("record_id") or rec.get("id")) or f"qwen-{canonical_record_sha[:12]}"
    generation = _norm(rec.get("generation") or veh.get("generation")) or None
    trim = _norm(rec.get("trim") or veh.get("trim")) or None
    pt_name = _norm(
        pt.get("label") or pt.get("name") or (pt_raw if isinstance(pt_raw, str) else "") or veh.get("powertrain")
    ) or None
    powertrain_slug = _norm_powertrain(
        pt.get("type"),
        pt.get("powertrain"),
        pt.get("fuel"),
        pt_raw if isinstance(pt_raw, str) else None,
        veh.get("powertrain"),
        specs.get("fuel_type"),
    )
    model_year = rec.get("model_year") if rec.get("model_year") is not None else veh.get("model_year")
    canon = catalog_quality.normalize_identity(
        {
            "identity": {
                "make": make,
                "model": model,
                "generation": generation,
                "variant_name": " ".join(x for x in (trim, pt_name) if x) or None,
                "model_year_from": model_year if isinstance(model_year, int) and not isinstance(model_year, bool) else None,
                "powertrain": powertrain_slug,
            }
        },
        variant_id=obs_id,
    )

    power = _build_power_dict(
        system_power_kw=_finite_float(
            pt.get("system_power_kw") if pt.get("system_power_kw") is not None else specs.get("system_power_kw"),
            "powertrain.system_power_kw",
        ),
        ice_power_kw=_finite_float(
            pt.get("ice_power_kw") if pt.get("ice_power_kw") is not None else specs.get("ice_power_kw"),
            "powertrain.ice_power_kw",
        ),
        electric_motor_power_kw=_finite_float(
            pt.get("electric_motor_power_kw")
            if pt.get("electric_motor_power_kw") is not None
            else specs.get("electric_motor_power_kw"),
            "powertrain.electric_motor_power_kw",
        ),
        peak_power_kw=_finite_float(
            pt.get("peak_power_kw") if pt.get("peak_power_kw") is not None else specs.get("peak_power_kw"),
            "powertrain.peak_power_kw",
        ),
        continuous_power_30min_kw=_finite_float(
            pt.get("continuous_power_30min_kw")
            if pt.get("continuous_power_30min_kw") is not None
            else specs.get("continuous_power_30min_kw"),
            "powertrain.continuous_power_30min_kw",
        ),
        unclassified_power_kw=_finite_float(
            pt.get("power_kw") if pt.get("power_kw") is not None else specs.get("power_kw"),
            "specs.power_kw",
        ),
    )

    curb_kg = _finite_float(
        masses.get("curb_mass_kg") if masses.get("curb_mass_kg") is not None else specs.get("curb_mass_kg"),
        "masses.curb_mass_kg",
    )
    mro_kg = _finite_float(
        masses.get("mass_in_running_order_kg")
        if masses.get("mass_in_running_order_kg") is not None
        else specs.get("mass_in_running_order_kg"),
        "masses.mass_in_running_order_kg",
    )
    explicit_basis = _norm(masses.get("curb_mass_basis") or specs.get("curb_mass_basis") or masses.get("mass_definition"))
    curb_basis = explicit_basis or ("UNKNOWN" if (curb_kg is not None or mro_kg is not None) else None)
    gvw_kg = _finite_float(
        masses.get("max_permissible_mass_kg")
        if masses.get("max_permissible_mass_kg") is not None
        else specs.get("max_permissible_mass_kg"),
        "masses.max_permissible_mass_kg",
    )

    price_info = _extract_price_block(price, date_key="price_as_of", market=market)

    sources: list[dict[str, Any]] = []
    if isinstance(prov.get("sources"), list):
        sources = [s for s in prov["sources"] if isinstance(s, dict)]
    elif isinstance(rec.get("source"), dict):
        sources = [rec["source"]]

    fprov = (
        prov.get("field_provenance")
        if isinstance(prov.get("field_provenance"), dict)
        else (
            prov.get("field_sources")
            if isinstance(prov.get("field_sources"), dict)
            else (rec.get("field_provenance") if isinstance(rec.get("field_provenance"), dict) else {})
        )
    )

    doc_dates = sorted(
        {
            _norm(s.get("document_date"))
            for s in sources
            if _ISO_DATE_RE.match(_norm(s.get("document_date")))
        }
    )
    rights_terms = sorted(
        {t for t in (_norm(rights.get("license_terms")), *[_norm(s.get("license_terms")) for s in sources]) if t}
    )
    retrieved_at = _norm(prov.get("retrieved_at")) or (_norm(sources[0].get("retrieved_at")) if sources else "") or None

    unresolved = rec.get("unresolved_fields") if isinstance(rec.get("unresolved_fields"), list) else []
    missing = rec.get("missing_fields") if isinstance(rec.get("missing_fields"), list) else list(unresolved)

    return {
        "schema_version": SCHEMA_VERSION,
        "contract": CONTRACT_NAME,
        "source_format": "qwen",
        "upstream_task": _norm(rec.get("task")) or "MOTOR-ATLAS-QWEN",
        "observation_id": obs_id,
        "market": market,
        "canonical_identity": canon,
        "identity": {
            "make": make,
            "model": model,
            "generation": generation,
            "trim": trim,
            "powertrain_name": pt_name,
            "powertrain": powertrain_slug,
            "model_year": canon["model_year_from"],
        },
        "observations": {
            **power,
            "power": power,
            "displacement_cm3": _finite_float(
                pt.get("displacement_cm3") if pt.get("displacement_cm3") is not None else specs.get("displacement_cm3"),
                "displacement_cm3",
            ),
            "curb_mass_kg": curb_kg,
            "mass_in_running_order_kg": mro_kg,
            "max_permissible_mass_kg": gvw_kg,
            "own_weight_kg": None,
            "masses": {
                "curb_mass_kg": curb_kg,
                "curb_mass_basis": curb_basis,
                "mass_in_running_order_kg": mro_kg,
                "max_permissible_mass_kg": gvw_kg,
                "at_eigengewicht_kg": None,
            },
            "wltp_consumption_l_100km": _finite_float(
                wltp.get("consumption_l_100km")
                if wltp.get("consumption_l_100km") is not None
                else specs.get("wltp_l_100km"),
                "wltp_l_100km",
            ),
            "wltp_consumption_wh_km": _finite_float(
                wltp.get("consumption_wh_km")
                if wltp.get("consumption_wh_km") is not None
                else specs.get("wltp_wh_km"),
                "wltp_wh_km",
            ),
            "co2_wltp_gpkm": _finite_float(
                wltp.get("co2_g_km") if wltp.get("co2_g_km") is not None else specs.get("co2_g_km"),
                "co2_g_km",
            ),
            "price": price_info["price"],
            "list_price_minor": price_info["list_price_minor"],
            "starting_price_minor": price_info["starting_price_minor"],
            "price_class": price_info["price_class"],
            "currency": price_info["currency"],
            "vat_status": price_info["vat_status"],
        },
        "dates": {
            "retrieved_at": retrieved_at,
            "price_date": price_info["price_date"],
            "document_dates": doc_dates,
        },
        "rights": {
            "redistribution_allowed": False,
            "rights_status": "RESEARCH_ONLY_UNVERIFIED",
            "declared_rights_status_ignored": _norm(rights.get("status")) or None,
            "license_terms": rights_terms,
            "declared_confidence_ignored": _norm(prov.get("confidence_tier") or rec.get("confidence")) or None,
        },
        "field_provenance": fprov,
        "sources": sources,
        "conflicts": rec.get("conflicts") if isinstance(rec.get("conflicts"), list) else [],
        "missing_fields": missing,
        "unresolved_fields": unresolved,
        "evidence_gate": {
            "evidence_class": "UNVERIFIED_RESEARCH_OBSERVATION",
            "verified_retrieval_available": bool(catalog_quality.GATES.get("VERIFIED_RETRIEVAL_AVAILABLE", False)),
            "can_promote": False,
        },
        "artifact_raw_sha256": artifact_raw_sha,
        "canonical_record_sha256": canonical_record_sha,
        "canonical_content_sha256": canonical_content_sha,
    }


def normalize_motor_atlas_payload(
    payload: Any,
    *,
    artifact_sha256: str | None = None,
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
    seen_ids: dict[str, str] = {}
    ids_by_content: dict[str, list[str]] = defaultdict(list)

    for idx, raw_rec in enumerate(records):
        if not isinstance(raw_rec, dict):
            raise MotorAtlasNormalizerError(f"Record {idx} must be a JSON object")
        rec = _nfc_obj(raw_rec)
        canon_sha = hashlib.sha256(
            json.dumps(rec, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        ).hexdigest()
        content_body = {k: v for k, v in rec.items() if k not in {"record_id", "id"}}
        content_sha = hashlib.sha256(
            json.dumps(content_body, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        ).hexdigest()

        fmt = _detect_format(rec)
        obs = (
            _extract_mistral(rec, canon_sha, content_sha, artifact_sha256, idx)
            if fmt == "mistral"
            else _extract_qwen(rec, canon_sha, content_sha, artifact_sha256, idx)
        )
        norm_id = _norm(obs["observation_id"]).casefold()
        if norm_id in seen_ids:
            raise MotorAtlasNormalizerError(
                f"Duplicate observation_id detected: '{obs['observation_id']}' collides with '{seen_ids[norm_id]}'"
            )
        seen_ids[norm_id] = obs["observation_id"]
        ids_by_content[content_sha].append(obs["observation_id"])
        normalized.append(obs)

    for obs in normalized:
        peers = sorted(oid for oid in ids_by_content[obs["canonical_content_sha256"]] if oid != obs["observation_id"])
        obs["duplicate_flags"] = ["DUPLICATE_CANONICAL_CONTENT"] if peers else []
        obs["duplicate_content_peer_ids"] = peers

    normalized.sort(key=lambda o: (_norm(o["observation_id"]).casefold(), o["observation_id"], o["canonical_record_sha256"]))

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
        res = normalize_motor_atlas_payload(payload, artifact_sha256=sha)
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
