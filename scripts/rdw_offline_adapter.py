"""Deterministic offline adapter for Dutch RDW Socrata JSON fixtures (A21).

Processes locally staged fixtures for RDW open-data datasets:
- ``m9d7-ebf2`` (Gekentekende_voertuigen: TVV, mass, displacement, category)
- ``8ys7-d773`` (Gekentekende_voertuigen_brandstof: P.2 30-min power, WLTP, CO2)

Security, PII & statutory invariants:
- Reuses ``catalog_quality.normalize_identity`` and ``catalog_quality.GATES``.
- Performs MAX_FILE_BYTES + 1 bounded reads on regular non-symlink files,
  rejects duplicate JSON object keys, output overwrite, and catalog/staging writes.
- Joins ``m9d7-ebf2`` and ``8ys7-d773`` strictly in memory on ``kenteken``, then
  strips all registration plates, VINs, chassis numbers, and meldcodes before
  aggregation. Emits zero PII (enforced recursively on output).
- Sets ``market = "NL"``, ``austrian_statutory_equivalent = False``, and
  ``dimensions.own_weight_kg = None``. Dutch ``massa_ledig_voertuig`` and
  ``massa_rijklaar`` must never populate Austrian statutory Eigengewicht.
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
RDW_SOURCE_ID = "nl-rdw-open-data"
RDW_BASE_URL = "https://opendata.rdw.nl/"
NL_MASS_DEFINITION_NOTE = "NL_MRO_MINUS_100KG_NOT_AT_EIGENGEWICHT"

CORE_DATASET_ID = "m9d7-ebf2"
FUEL_DATASET_ID = "8ys7-d773"
ALLOWED_LICENSES = frozenset({"public_domain", "cc0", "cc0-1.0", "cc0 public domain"})
MAX_FILE_BYTES = 20 * 1024 * 1024
MAX_RECORDS = 50_000
NULL_TOKENS = frozenset({"", "-", "--", "n/a", "na", "null", "none", "nc", "unknown"})
PII_FORBIDDEN_KEYS = frozenset({"kenteken", "vin", "chassisnummer", "meldcode", "license_plate", "plate"})
_DECIMAL_RE = re.compile(r"^\d+(?:[.,]\d+)?$")
# 17-character VIN alphabet (no I, O, Q) with at least one digit and one letter.
_VIN_RE = re.compile(r"(?<![A-Z0-9])(?=[A-Z0-9]*\d)(?=[A-Z0-9]*[A-HJ-NPR-Z])[A-HJ-NPR-Z0-9]{17}(?![A-Z0-9])")
_PII_SCAN_EXEMPT_KEY_SUFFIX = "sha256"
COMBUSTION_FUELS = frozenset({"benzine", "diesel"})

# Plausibility bounds (inclusive) for RDW passenger-car fields, with source units.
UNITS: dict[str, str] = {
    "massa_rijklaar": "kg",
    "massa_ledig_voertuig": "kg",
    "toegestane_maximum_massa_voertuig": "kg",
    "nominaal_continu_maximumvermogen": "kW",
    "peak_power_kw": "kW",
    "cilinderinhoud": "cm3",
    "elektrisch_verbruik_enkel_elektrisch_wltp": "Wh/km",
    "wltp_fuel_l_per_100km": "l/100km",
    "co2_wltp_gpkm": "g/km",
    "actie_radius_enkel_elektrisch_wltp": "km",
}
PLAUSIBLE_RANGES: dict[str, tuple[float, float]] = {
    "massa_rijklaar": (300.0, 4500.0),
    "massa_ledig_voertuig": (300.0, 4500.0),
    "toegestane_maximum_massa_voertuig": (300.0, 4500.0),
    "nominaal_continu_maximumvermogen": (0.0, 1500.0),
    "peak_power_kw": (0.0, 1500.0),
    "cilinderinhoud": (0.0, 10000.0),
    "elektrisch_verbruik_enkel_elektrisch_wltp": (0.0, 600.0),
    "wltp_fuel_l_per_100km": (0.0, 40.0),
    "co2_wltp_gpkm": (0.0, 700.0),
    "actie_radius_enkel_elektrisch_wltp": (0.0, 1500.0),
}

_CORE_REQUIRED_COLS = frozenset({
    "kenteken",
    "merk",
    "handelsbenaming",
    "typegoedkeuringsnummer",
    "variant",
    "uitvoering",
    "massa_rijklaar",
    "massa_ledig_voertuig",
    "toegestane_maximum_massa_voertuig",
})
_FUEL_REQUIRED_COLS = frozenset({
    "kenteken",
    "brandstof_omschrijving",
    "nominaal_continu_maximumvermogen",
    "elektrisch_verbruik_enkel_elektrisch_wltp",
})


class RdwAdapterError(ValueError):
    """Fail-closed error for RDW offline adapter operations."""


def _normalize_text(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "").strip())


def _no_duplicate_json_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    obj: dict[str, Any] = {}
    for key, val in pairs:
        if key in obj:
            raise RdwAdapterError(f"Duplicate JSON object key detected: {key}")
        obj[key] = val
    return obj


def guard_safe_path(
    path: Path,
    *,
    is_output: bool = False,
    allow_existing_output: bool = False,
    root: Path = ROOT,
) -> Path:
    """Reject symlinks, existing output overwrites, and catalog/ or staging/ writes."""
    if path.exists():
        st = path.lstat()
        if stat.S_ISLNK(st.st_mode):
            raise RdwAdapterError("Refusing symlink path")
        if is_output and not allow_existing_output:
            raise RdwAdapterError("Refusing to overwrite existing output path")
    resolved = path.resolve()
    if is_output:
        for protected in ("catalog", "staging"):
            base = (root / protected).resolve()
            if resolved == base or base in resolved.parents:
                raise RdwAdapterError(f"Refusing write inside protected directory '{protected}/'")
    return resolved


def read_bounded_json(path: Path, *, max_bytes: int = MAX_FILE_BYTES, root: Path = ROOT) -> tuple[Any, str]:
    """Read and strictly decode a bounded non-symlink UTF-8 JSON file."""
    guard_safe_path(path, is_output=False, root=root)
    if not path.exists():
        raise RdwAdapterError(f"Input file does not exist: {path}")
    st_link = path.lstat()
    if stat.S_ISLNK(st_link.st_mode) or not stat.S_ISREG(st_link.st_mode):
        raise RdwAdapterError("Input path must be a regular non-symlink file")
    with path.open("rb") as fh:
        st_fd = os.fstat(fh.fileno())
        if not stat.S_ISREG(st_fd.st_mode):
            raise RdwAdapterError("Input descriptor is not a regular file")
        raw = fh.read(max_bytes + 1)
    if len(raw) > max_bytes:
        raise RdwAdapterError("Input file exceeds MAX_FILE_BYTES bound")
    if not raw.strip():
        raise RdwAdapterError("Input file is empty")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise RdwAdapterError("Input is not valid UTF-8") from exc
    try:
        parsed = json.loads(text, object_pairs_hook=_no_duplicate_json_pairs)
    except RdwAdapterError:
        raise
    except json.JSONDecodeError as exc:
        raise RdwAdapterError("Malformed JSON payload") from exc
    return parsed, hashlib.sha256(raw).hexdigest()


def _parse_optional_float(raw: Any, field_name: str, *, allow_zero: bool = True) -> float | None:
    """Parse a plain decimal; error messages name the field, never the value."""
    if raw is None or isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float)):
        value = float(raw)
    else:
        text = _normalize_text(raw)
        if text.lower() in NULL_TOKENS:
            return None
        # Strict plain decimal: no sign, exponent, underscore or thousands grouping.
        if not _DECIMAL_RE.match(text):
            raise RdwAdapterError(f"Invalid numeric value for field '{field_name}'")
        value = float(text.replace(",", "."))
    if not math.isfinite(value) or value < 0.0 or (not allow_zero and value == 0.0):
        raise RdwAdapterError(f"Invalid range or non-finite value for field '{field_name}'")
    bounds = PLAUSIBLE_RANGES.get(field_name)
    if bounds is not None and not (bounds[0] <= value <= bounds[1]):
        raise RdwAdapterError(
            f"Implausible value for field '{field_name}' outside [{bounds[0]}, {bounds[1]}] ({UNITS[field_name]})"
        )
    return round(value, 3)


def _parse_optional_int(raw: Any, field_name: str, *, allow_zero: bool = True) -> int | None:
    val = _parse_optional_float(raw, field_name, allow_zero=allow_zero)
    if val is None:
        return None
    return int(round(val))


def _reject_unverified_binding_promotion(verified_binding: Any) -> None:
    if verified_binding is None:
        return
    if catalog_quality.GATES.get("VERIFIED_RETRIEVAL_AVAILABLE") is not True:
        raise RdwAdapterError(
            "Verified official provenance rejected while VERIFIED_RETRIEVAL_AVAILABLE is False"
        )
    raise RdwAdapterError("Caller-supplied verified_binding cannot assert official provenance offline")


def _extract_column_names(meta_entry: dict[str, Any], dataset_id: str) -> set[str]:
    cols = meta_entry.get("columns")
    if not isinstance(cols, list) or not cols:
        raise RdwAdapterError(f"RDW metadata for '{dataset_id}' missing column definitions")
    names: set[str] = set()
    for col in cols:
        if isinstance(col, dict):
            name = _normalize_text(col.get("fieldName") or col.get("name"))
        elif isinstance(col, str):
            name = _normalize_text(col)
        else:
            continue
        if name:
            names.add(name.lower())
    return names


def validate_rdw_metadata(meta: dict[str, Any]) -> dict[str, Any]:
    """Verify RDW Socrata metadata for m9d7-ebf2 and 8ys7-d773 datasets."""
    if not isinstance(meta, dict):
        raise RdwAdapterError("RDW metadata must be a JSON object")
    datasets = meta.get("datasets") if isinstance(meta.get("datasets"), dict) else meta
    if CORE_DATASET_ID not in datasets or FUEL_DATASET_ID not in datasets:
        raise RdwAdapterError(
            f"RDW metadata must include both '{CORE_DATASET_ID}' and '{FUEL_DATASET_ID}' definitions"
        )

    summary: dict[str, Any] = {}
    required_map = {
        CORE_DATASET_ID: _CORE_REQUIRED_COLS,
        FUEL_DATASET_ID: _FUEL_REQUIRED_COLS,
    }
    for ds_id, required_cols in required_map.items():
        entry = datasets[ds_id]
        if not isinstance(entry, dict):
            raise RdwAdapterError(f"RDW metadata entry '{ds_id}' must be an object")
        declared_id = _normalize_text(entry.get("id") or ds_id)
        if declared_id != ds_id:
            raise RdwAdapterError(f"RDW metadata id mismatch: '{declared_id}' != '{ds_id}'")
        license_id = _normalize_text(entry.get("licenseId") or entry.get("license")).lower()
        if license_id not in ALLOWED_LICENSES:
            raise RdwAdapterError(f"RDW dataset '{ds_id}' missing CC0/PUBLIC_DOMAIN license")
        col_names = _extract_column_names(entry, ds_id)
        missing = sorted(required_cols - col_names)
        if missing:
            raise RdwAdapterError(
                f"RDW dataset '{ds_id}' missing required field definitions: {', '.join(missing)}"
            )
        summary[ds_id] = {
            "id": ds_id,
            "license": "CC0 Public Domain",
            "rows_updated_at": entry.get("rowsUpdatedAt"),
            "column_count": len(col_names),
        }
    return summary


def _classify_fuel_and_powertrain(fuel_rows: list[dict[str, Any]]) -> tuple[str, list[str]]:
    fuels = sorted({
        _normalize_text(r.get("brandstof_omschrijving")).lower()
        for r in fuel_rows
        if _normalize_text(r.get("brandstof_omschrijving"))
    })
    hybrid_classes = {
        _normalize_text(r.get("klasse_hybride_elektrisch_voertuig")).upper()
        for r in fuel_rows
        if _normalize_text(r.get("klasse_hybride_elektrisch_voertuig"))
    }
    if not fuels:
        raise RdwAdapterError("RDW fuel rows missing brandstof_omschrijving")
    combustion = [f for f in fuels if f in COMBUSTION_FUELS]
    if len(combustion) > 1:
        raise RdwAdapterError(f"Conflicting RDW fuel records: several combustion fuels {combustion}")
    # A combustion + electric combination is only a hybrid when RDW says so;
    # without a hybrid class the rows contradict each other.
    if combustion and "elektriciteit" in fuels and not hybrid_classes:
        raise RdwAdapterError(
            "Conflicting RDW fuel records: combustion and electric rows without klasse_hybride_elektrisch_voertuig"
        )
    if fuels == ["elektriciteit"]:
        return "bev", fuels
    if "elektriciteit" in fuels and any(f in fuels for f in ("benzine", "diesel")):
        if any("OVC" in h and "NOVC" not in h for h in hybrid_classes):
            return "phev", fuels
        return "hev", fuels
    if "diesel" in fuels and len(fuels) == 1:
        return "ice_diesel", fuels
    if "benzine" in fuels and len(fuels) == 1:
        return "ice_petrol", fuels
    if "elektriciteit" in fuels:
        return "hev", fuels
    raise RdwAdapterError(f"Unsupported RDW fuel combination: {fuels}")


def _metric_summary(values: list[float | int | None]) -> tuple[Any, list[Any], bool]:
    present = sorted({v for v in values if v is not None})
    if not present:
        return None, [], False
    if len(present) == 1:
        return present[0], present, False
    return None, present, True


def _plate_forms(plate: str) -> set[str]:
    """A plate as written and without separators, both upper-case."""
    upper = plate.strip().upper()
    return {upper, re.sub(r"[^A-Z0-9]", "", upper)} - {""}


def _assert_no_pii(payload: Any, forbidden_plates: set[str], *, _key: str = "") -> None:
    """Guarantee no registration plate or VIN survives anywhere in RDW output.

    Every output string is checked for any seen plate as a substring (with and
    without separators) and for a VIN-shaped token. Digest fields are exempt.
    Errors never echo the offending value.
    """
    if isinstance(payload, dict):
        for k, v in payload.items():
            if str(k).lower() in PII_FORBIDDEN_KEYS:
                raise RdwAdapterError(f"Forbidden PII/plate key retained in output: {k}")
            _assert_no_pii(v, forbidden_plates, _key=str(k))
            if isinstance(k, str):
                _assert_no_pii(k, forbidden_plates, _key="<key>")
    elif isinstance(payload, list):
        for item in payload:
            _assert_no_pii(item, forbidden_plates, _key=_key)
    elif isinstance(payload, str):
        if _key.lower().endswith(_PII_SCAN_EXEMPT_KEY_SUFFIX):
            return
        upper = payload.upper()
        compact = re.sub(r"[^A-Z0-9]", "", upper)
        for plate in forbidden_plates:
            if plate in upper or plate in compact:
                raise RdwAdapterError(f"Registration plate leaked into serialized RDW output (field '{_key}')")
        if _VIN_RE.search(upper):
            raise RdwAdapterError(f"VIN-shaped value leaked into serialized RDW output (field '{_key}')")


def run_rdw_offline_adapter(
    core_path: Path,
    fuel_path: Path,
    metadata_path: Path,
    *,
    verified_binding: dict[str, Any] | None = None,
    root: Path = ROOT,
) -> dict[str, Any]:
    """Aggregate RDW m9d7-ebf2 & 8ys7-d773 fixtures by TVV with zero PII output."""
    _reject_unverified_binding_promotion(verified_binding)

    meta_raw, meta_sha = read_bounded_json(metadata_path, root=root)
    meta_summary = validate_rdw_metadata(meta_raw)

    core_rows, core_sha = read_bounded_json(core_path, root=root)
    fuel_rows, fuel_sha = read_bounded_json(fuel_path, root=root)
    if not isinstance(core_rows, list) or not core_rows:
        raise RdwAdapterError("RDW m9d7-ebf2 payload must be a non-empty JSON array")
    if not isinstance(fuel_rows, list) or not fuel_rows:
        raise RdwAdapterError("RDW 8ys7-d773 payload must be a non-empty JSON array")
    if len(core_rows) > MAX_RECORDS or len(fuel_rows) > MAX_RECORDS:
        raise RdwAdapterError("RDW input exceeds MAX_RECORDS bound")

    fuel_by_plate: dict[str, list[dict[str, Any]]] = defaultdict(list)
    seen_plates: set[str] = set()
    fuel_keys_seen: set[tuple[str, str]] = set()
    for idx, frow in enumerate(fuel_rows):
        if not isinstance(frow, dict):
            raise RdwAdapterError(f"RDW fuel row {idx} must be a dict")
        plate = _normalize_text(frow.get("kenteken")).upper()
        if not plate:
            raise RdwAdapterError(f"RDW fuel row {idx} missing join key 'kenteken'")
        seen_plates |= _plate_forms(plate)
        # One row per (plate, fuel sequence); fall back to fuel name without a sequence.
        seq = _normalize_text(frow.get("brandstof_volgnummer"))
        fuel_name = _normalize_text(frow.get("brandstof_omschrijving")).lower()
        for fuel_key in {(plate, f"seq:{seq}") if seq else None, (plate, f"fuel:{fuel_name}")} - {None}:
            if fuel_key in fuel_keys_seen:
                raise RdwAdapterError(f"RDW fuel row {idx} duplicates an earlier fuel record for the same vehicle")
            fuel_keys_seen.add(fuel_key)
        fuel_by_plate[plate].append(frow)

    groups: dict[tuple[str, str, str, str, tuple[str, ...]], list[tuple[dict[str, Any], list[dict[str, Any]], str]]] = defaultdict(list)
    core_plates_seen: set[str] = set()
    for idx, crow in enumerate(core_rows):
        if not isinstance(crow, dict):
            raise RdwAdapterError(f"RDW core row {idx} must be a dict")
        plate = _normalize_text(crow.get("kenteken")).upper()
        if not plate:
            raise RdwAdapterError(f"RDW core row {idx} missing join key 'kenteken'")
        if plate in core_plates_seen:
            raise RdwAdapterError(f"RDW core row {idx} duplicates an earlier vehicle registration")
        core_plates_seen.add(plate)
        seen_plates |= _plate_forms(plate)
        matched_fuels = fuel_by_plate.get(plate)
        if not matched_fuels:
            raise RdwAdapterError(f"RDW core row {idx} has no matching 8ys7-d773 fuel record")
        ta = _normalize_text(crow.get("typegoedkeuringsnummer"))
        var = _normalize_text(crow.get("variant"))
        ver = _normalize_text(crow.get("uitvoering"))
        if not ta or not var or not ver:
            raise RdwAdapterError(f"RDW core row {idx} missing required TVV identifiers")
        powertrain, fuels = _classify_fuel_and_powertrain(matched_fuels)
        # Strip temporary plate before storing row reference for aggregation.
        clean_core = {k: v for k, v in crow.items() if str(k).lower() not in PII_FORBIDDEN_KEYS}
        clean_fuels = [{k: v for k, v in fr.items() if str(k).lower() not in PII_FORBIDDEN_KEYS} for fr in matched_fuels]
        groups[(ta, var, ver, powertrain, tuple(fuels))].append((clean_core, clean_fuels, plate))

    aggregated: list[dict[str, Any]] = []
    for group_idx, key in enumerate(sorted(groups)):
        ta, var, ver, powertrain, fuels = key
        items = groups[key]
        makes = sorted({_normalize_text(c.get("merk")) for c, _, _ in items if _normalize_text(c.get("merk"))})
        models = sorted({_normalize_text(c.get("handelsbenaming")) for c, _, _ in items if _normalize_text(c.get("handelsbenaming"))})
        types = sorted({_normalize_text(c.get("type")) for c, _, _ in items if _normalize_text(c.get("type"))})
        categories = sorted({_normalize_text(c.get("europese_voertuigcategorie")) for c, _, _ in items if _normalize_text(c.get("europese_voertuigcategorie"))})
        drivetrains = sorted({_normalize_text(c.get("aandrijving")) for c, _, _ in items if _normalize_text(c.get("aandrijving"))})

        all_fuel_entries = [f for _, flist, _ in items for f in flist]
        cont_kw_val, cont_kw_obs, cont_conflict = _metric_summary([
            _parse_optional_float(f.get("nominaal_continu_maximumvermogen"), "nominaal_continu_maximumvermogen")
            for f in all_fuel_entries
        ])
        peak_kw_val, peak_kw_obs, peak_conflict = _metric_summary([
            _parse_optional_float(
                f.get("netto_max_vermogen_elektrisch") or f.get("nettomaximumvermogen"),
                "peak_power_kw",
            )
            for f in all_fuel_entries
        ])
        mro_val, mro_obs, mro_conflict = _metric_summary([
            _parse_optional_float(c.get("massa_rijklaar"), "massa_rijklaar", allow_zero=False)
            for c, _, _ in items
        ])
        nl_unladen_val, nl_unladen_obs, nl_unladen_conflict = _metric_summary([
            _parse_optional_float(c.get("massa_ledig_voertuig"), "massa_ledig_voertuig", allow_zero=False)
            for c, _, _ in items
        ])
        gvw_val, gvw_obs, gvw_conflict = _metric_summary([
            _parse_optional_float(c.get("toegestane_maximum_massa_voertuig"), "toegestane_maximum_massa_voertuig", allow_zero=False)
            for c, _, _ in items
        ])
        disp_val, disp_obs, disp_conflict = _metric_summary([
            _parse_optional_int(c.get("cilinderinhoud"), "cilinderinhoud")
            for c, _, _ in items
        ])
        elec_wh_val, elec_wh_obs, elec_wh_conflict = _metric_summary([
            _parse_optional_float(f.get("elektrisch_verbruik_enkel_elektrisch_wltp"), "elektrisch_verbruik_enkel_elektrisch_wltp")
            for f in all_fuel_entries
        ])
        fuel_l_val, fuel_l_obs, fuel_l_conflict = _metric_summary([
            _parse_optional_float(f.get("brandstof_verbruik_gecombineerd_wltp") or f.get("brandstofverbruik_gecombineerd"), "wltp_fuel_l_per_100km")
            for f in all_fuel_entries
        ])
        co2_val, co2_obs, co2_conflict = _metric_summary([
            _parse_optional_float(f.get("emissie_co2_gecombineerd_wltp") or f.get("co2_uitstoot_gecombineerd"), "co2_wltp_gpkm")
            for f in all_fuel_entries
        ])
        range_val, range_obs, range_conflict = _metric_summary([
            _parse_optional_float(f.get("actie_radius_enkel_elektrisch_wltp"), "actie_radius_enkel_elektrisch_wltp")
            for f in all_fuel_entries
        ])

        conflicts: list[str] = []
        for name, flag in (
            ("continuous_power_30min_kw", cont_conflict),
            ("peak_power_kw", peak_conflict),
            ("engine_displacement_cm3", disp_conflict),
            ("mass_in_running_order_kg", mro_conflict),
            ("nl_unladen_mass_kg", nl_unladen_conflict),
            ("max_permissible_mass_kg", gvw_conflict),
            ("wltp_electric_wh_km", elec_wh_conflict),
            ("wltp_fuel_l_per_100km", fuel_l_conflict),
            ("co2_wltp_gpkm", co2_conflict),
            ("wltp_electric_range_km", range_conflict),
        ):
            if flag:
                conflicts.append(name)

        make = makes[0] if len(makes) == 1 else None
        model = models[0] if len(models) == 1 else None
        canon = catalog_quality.normalize_identity(
            {
                "identity": {
                    "make": make,
                    "model": model,
                    "variant_name": f"{var}-{ver}",
                    "powertrain": powertrain,
                }
            },
            variant_id=f"rdw-{group_idx}",
        )

        aggregated.append({
            "source_system": "RDW",
            "source_id": RDW_SOURCE_ID,
            "market": "NL",
            "austrian_statutory_equivalent": False,
            "pii_stripped": True,
            "registration_sample_size": len(items),
            "canonical_identity": canon,
            "tvv": {
                "type_approval_number": ta,
                "type_code": types[0] if len(types) == 1 else None,
                "variant_code": var,
                "version_code": ver,
                "eu_vehicle_category": categories[0] if len(categories) == 1 else None,
            },
            "identity": {
                "make": make,
                "model": model,
                "powertrain": powertrain,
                "fuel_classes": list(fuels),
                "drivetrain": drivetrains[0] if len(drivetrains) == 1 else None,
            },
            "powertrain_specs": {
                "continuous_power_30min_kw": cont_kw_val,
                "continuous_power_30min_w": int(round(cont_kw_val * 1000)) if cont_kw_val is not None else None,
                "continuous_power_30min_observations_kw": cont_kw_obs,
                "peak_power_kw": peak_kw_val,
                "peak_power_w": int(round(peak_kw_val * 1000)) if peak_kw_val is not None else None,
                "peak_power_observations_kw": peak_kw_obs,
                "engine_displacement_cm3": disp_val,
                "engine_displacement_observations_cm3": disp_obs,
            },
            "dimensions": {
                "mass_in_running_order_kg": mro_val,
                "mass_in_running_order_observations_kg": mro_obs,
                "nl_unladen_mass_kg": nl_unladen_val,
                "nl_unladen_mass_observations_kg": nl_unladen_obs,
                "nl_unladen_definition_tag": NL_MASS_DEFINITION_NOTE,
                "max_permissible_mass_kg": gvw_val,
                "max_permissible_mass_observations_kg": gvw_obs,
                "own_weight_kg": None,
            },
            "wltp": {
                "measurement_cycle": "WLTP",
                "electric_consumption_wh_km": elec_wh_val,
                "electric_consumption_observations_wh_km": elec_wh_obs,
                "fuel_consumption_l_per_100km": fuel_l_val,
                "fuel_consumption_observations_l_per_100km": fuel_l_obs,
                "co2_wltp_gpkm": co2_val,
                "co2_wltp_observations_gpkm": co2_obs,
                "electric_range_km": range_val,
                "electric_range_observations_km": range_obs,
            },
            "intra_tvv_conflicts": conflicts,
            "provenance": {
                "evidence_class": "SYNTHETIC_FIXTURE_UNVERIFIED",
                "verified_retrieval_available": bool(catalog_quality.GATES.get("VERIFIED_RETRIEVAL_AVAILABLE", False)),
                "confidence": "low",
                "license": "CC0 Public Domain",
                "license_verified": False,
                "datasets": [CORE_DATASET_ID, FUEL_DATASET_ID],
                "payload_sha256": {CORE_DATASET_ID: core_sha, FUEL_DATASET_ID: fuel_sha},
                "source_url": RDW_BASE_URL,
            },
        })

    result = {
        "schema_version": SCHEMA_VERSION,
        "adapter": "rdw-offline-adapter",
        "network_calls": 0,
        "catalog_writes": 0,
        "pii_stripped": True,
        "market": "NL",
        "austrian_statutory_equivalent": False,
        "datasets": meta_summary,
        "input_sha256": {
            "core": core_sha,
            "fuel": fuel_sha,
            "metadata": meta_sha,
        },
        "source_row_counts": {"core": len(core_rows), "fuel": len(fuel_rows)},
        "tvv_group_count": len(aggregated),
        "provenance_gate": {
            "verified_retrieval_available": bool(catalog_quality.GATES.get("VERIFIED_RETRIEVAL_AVAILABLE", False)),
            "evidence_class": "SYNTHETIC_FIXTURE_UNVERIFIED",
            "license_verified": False,
        },
        "records": aggregated,
    }
    _assert_no_pii(result, seen_plates)
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--core", type=Path, required=True)
    parser.add_argument("--fuel", type=Path, required=True)
    parser.add_argument("--metadata", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)

    out_path = guard_safe_path(args.out, is_output=True, allow_existing_output=False)
    report = run_rdw_offline_adapter(args.core, args.fuel, args.metadata)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"rdw_offline_adapter: tvv_groups={report['tvv_group_count']} out={out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
