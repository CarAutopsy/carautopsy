"""Offline French ADEME Car Labelling adapter (Licence Ouverte / Etalab v2.0).

Processes locally staged ADEME Car Labelling Data Fair JSON or CSV exports
without network requests, catalog/staging mutations, or source activation.

Invariants:
- Reuses ``catalog_quality.normalize_identity`` and ``catalog_quality.GATES``.
- Enforces bounded reads, symlink/overwrite/protected-path guards, and
  duplicate JSON key / CSV header rejection.
- Preserves French mass definitions strictly isolated from Austrian statutory
  ``Eigengewicht`` (``FR_POIDS_A_VIDE_NOT_AT_EIGENGEWICHT``, ``own_weight_kg=None``).
- Enforces Etalab v2.0 Licence Ouverte attribution metadata and fails closed on
  missing/mismatched dataset version or observation date.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import os
import re
import stat
import sys
import unicodedata
from datetime import date, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
for _path in (str(SCRIPTS), str(ROOT)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import catalog_quality  # noqa: E402

SCHEMA_VERSION = "1.0"
ADEME_SOURCE_ID = "ademe-car-labelling"
ADEME_DATASET_ID = "ademe-car-labelling"
ADEME_SOURCE_URL = "https://data.ademe.fr/datasets/ademe-car-labelling"
ETALAB_LICENCE_NAME = "Licence Ouverte / Etalab v2.0"
ETALAB_LICENCE_URL = "https://www.etalab.gouv.fr/licence-ouverte-open-licence"
MASS_DEFINITION_NOTE = "FR_POIDS_A_VIDE_NOT_AT_EIGENGEWICHT"

MAX_FILE_BYTES = 20 * 1024 * 1024
MAX_RECORDS = 50_000
NULL_TOKENS = frozenset({"", "-", "--", "n/a", "na", "null", "none", "nc", "unknown"})
_DECIMAL_RE = re.compile(r"^\d+(?:[.,]\d+)?$")
_NON_FINITE_TOKENS = frozenset({"nan", "inf", "infinity"})
MIN_OBSERVATION_YEAR = 1990

# Licence Ouverte / Etalab version 2.0 only. Identifiers follow data.gouv.fr.
ETALAB_V2_IDS = frozenset({"lov2", "etalab-2.0", "licence-ouverte-2.0", "fr-lo-2.0"})
ETALAB_V2_URLS = frozenset({
    "https://www.etalab.gouv.fr/licence-ouverte-open-licence",
    "https://www.etalab.gouv.fr/licence-ouverte-open-licence/",
    "https://www.etalab.gouv.fr/wp-content/uploads/2017/04/ETALAB-Licence-Ouverte-v2.0.pdf",
})
_VERSION_IN_TITLE_RE = re.compile(r"(?:\bv(?:ersion)?\s*|\b)(\d+(?:\.\d+)?)\b", re.I)
_OTHER_LICENCE_RE = re.compile(r"\b(odbl|cc[- ]?by|cc0|creative commons|gpl|proprietary|all rights reserved)\b", re.I)

# Plausibility bounds (inclusive) for passenger-car label values, in source units.
PLAUSIBLE_RANGES: dict[str, tuple[float, float]] = {
    "puissance_nominale_electrique": (0.0, 1500.0),
    "puissance_maximale": (0.0, 1500.0),
    "cylindree": (0.0, 10000.0),
    "nombre_rapports": (0.0, 12.0),
    "model_year": (1990.0, 2100.0),
    "poids_a_vide": (300.0, 4500.0),
    "mass_in_running_order_kg_min": (300.0, 4500.0),
    "mass_in_running_order_kg_max": (300.0, 4500.0),
    "wltp_electric_wh_km_min": (50.0, 600.0),
    "wltp_electric_wh_km_max": (50.0, 600.0),
    "wltp_fuel_l_per_100km_min": (0.0, 40.0),
    "wltp_fuel_l_per_100km_max": (0.0, 40.0),
    "wltp_electric_range_km_min": (0.0, 1500.0),
    "wltp_electric_range_km_max": (0.0, 1500.0),
    "co2_wltp_gpkm_min": (0.0, 700.0),
    "co2_wltp_gpkm_max": (0.0, 700.0),
}

_REQUIRED_SCHEMA_KEYS = frozenset({
    "marque",
    "energie",
    "puissance_nominale_électrique",
    "poids_à_vide",
})


class AdemeAdapterError(ValueError):
    """Fail-closed error for ADEME offline adapter operations."""


def _normalize_text(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "").strip())


def _no_duplicate_json_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    obj: dict[str, Any] = {}
    for key, val in pairs:
        if key in obj:
            raise AdemeAdapterError(f"Duplicate JSON key detected: {key}")
        obj[key] = val
    return obj


def guard_safe_path(
    path: Path,
    *,
    is_output: bool = False,
    allow_existing_output: bool = False,
    root: Path = ROOT,
) -> Path:
    """Reject symlinks, existing outputs, and protected catalog/ or staging/ writes."""
    if path.exists():
        st = path.lstat()
        if stat.S_ISLNK(st.st_mode):
            raise AdemeAdapterError("Refusing symlink path")
        if is_output and not allow_existing_output:
            raise AdemeAdapterError("Refusing to overwrite existing output path")
    resolved = path.resolve()
    if is_output:
        for protected in ("catalog", "staging"):
            base = (root / protected).resolve()
            if resolved == base or base in resolved.parents:
                raise AdemeAdapterError(f"Refusing write inside protected directory '{protected}/'")
    return resolved


def read_bounded_utf8(path: Path, *, max_bytes: int = MAX_FILE_BYTES, root: Path = ROOT) -> tuple[str, str]:
    """Perform a MAX_FILE_BYTES + 1 bounded read on a regular non-symlink file."""
    guard_safe_path(path, is_output=False, root=root)
    if not path.exists():
        raise AdemeAdapterError(f"Input file does not exist: {path}")
    st_link = path.lstat()
    if stat.S_ISLNK(st_link.st_mode) or not stat.S_ISREG(st_link.st_mode):
        raise AdemeAdapterError("Input path must be a regular non-symlink file")
    with path.open("rb") as fh:
        st_fd = os.fstat(fh.fileno())
        if not stat.S_ISREG(st_fd.st_mode):
            raise AdemeAdapterError("Input descriptor is not a regular file")
        raw = fh.read(max_bytes + 1)
    if len(raw) > max_bytes:
        raise AdemeAdapterError("Input file exceeds MAX_FILE_BYTES bound")
    if not raw.strip():
        raise AdemeAdapterError("Input file is empty")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise AdemeAdapterError("Input is not valid UTF-8") from exc
    return text, hashlib.sha256(raw).hexdigest()


def _parse_optional_float(raw: Any, field_name: str, *, allow_zero: bool = True) -> float | None:
    if raw is None or isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float)):
        value = float(raw)
    else:
        text = _normalize_text(raw)
        if text.lower() in NULL_TOKENS:
            return None
        if text.lower().lstrip("+-") in _NON_FINITE_TOKENS:
            raise AdemeAdapterError(f"Invalid range or non-finite value for field '{field_name}'")
        # Strict plain decimal: no sign, exponent, underscore or thousands grouping.
        if not _DECIMAL_RE.match(text):
            raise AdemeAdapterError(f"Invalid numeric value for field '{field_name}'")
        value = float(text.replace(",", "."))
    if not math.isfinite(value) or value < 0.0 or (not allow_zero and value == 0.0):
        raise AdemeAdapterError(f"Invalid range or non-finite value for field '{field_name}'")
    bounds = PLAUSIBLE_RANGES.get(field_name)
    if bounds is not None and not (bounds[0] <= value <= bounds[1]):
        raise AdemeAdapterError(
            f"Implausible value for field '{field_name}': {value} outside [{bounds[0]}, {bounds[1]}]"
        )
    return round(value, 3)


def _parse_optional_int(raw: Any, field_name: str, *, allow_zero: bool = True) -> int | None:
    val = _parse_optional_float(raw, field_name, allow_zero=allow_zero)
    if val is None:
        return None
    return int(round(val))


def _pick_unique(row: dict[str, Any], aliases: tuple[str, ...], field_name: str) -> Any:
    lowered: dict[str, Any] = {}
    for k, v in row.items():
        lk = str(k).strip().lower()
        if lk in lowered and _normalize_text(lowered[lk]) != _normalize_text(v):
            raise AdemeAdapterError(f"Case-colliding keys for field '{field_name}'")
        lowered[lk] = v
    found: list[Any] = []
    for alias in aliases:
        val = lowered.get(alias.lower())
        if val is not None and _normalize_text(val) != "":
            found.append(val)
    if len(found) > 1 and len({_normalize_text(x) for x in found}) > 1:
        raise AdemeAdapterError(f"Conflicting alias columns supplied for field '{field_name}'")
    return found[0] if found else None


def _reject_unverified_binding_promotion(verified_binding: Any) -> None:
    if verified_binding is None:
        return
    if catalog_quality.GATES.get("VERIFIED_RETRIEVAL_AVAILABLE") is not True:
        raise AdemeAdapterError(
            "Verified official provenance rejected while VERIFIED_RETRIEVAL_AVAILABLE is False"
        )
    raise AdemeAdapterError("Caller-supplied verified_binding cannot assert official provenance offline")


def _validate_observation_date(text: str) -> None:
    """Accept a real calendar date (YYYY-MM-DD) or ISO-8601 timestamp, nothing else."""
    if not text or not re.match(r"^\d{4}-\d{2}-\d{2}(?:$|T)", text):
        raise AdemeAdapterError("ADEME metadata missing valid ISO observation_date / dataUpdatedAt")
    try:
        if "T" in text:
            parsed = datetime.fromisoformat(text.replace("Z", "+00:00")).date()
        else:
            parsed = date.fromisoformat(text)
    except ValueError as exc:
        raise AdemeAdapterError(f"ADEME observation_date is not a real calendar date: '{text}'") from exc
    if parsed.year < MIN_OBSERVATION_YEAR:
        raise AdemeAdapterError(f"ADEME observation_date before {MIN_OBSERVATION_YEAR}: '{text}'")


def _validate_etalab_v2(lic_id: str, lic_title: str, lic_href: str) -> None:
    """Fail closed unless the licence is unambiguously Licence Ouverte / Etalab v2.0."""
    if _OTHER_LICENCE_RE.search(lic_title):
        raise AdemeAdapterError("ADEME metadata must declare Etalab Licence Ouverte; another licence is named")
    title_low = lic_title.lower()
    if "licence ouverte" not in title_low and "open licence" not in title_low:
        raise AdemeAdapterError("ADEME metadata must declare Etalab Licence Ouverte applicability")
    versions = {m.group(1) for m in _VERSION_IN_TITLE_RE.finditer(lic_title)}
    if versions and versions != {"2.0"} and versions != {"2"}:
        raise AdemeAdapterError(f"ADEME licence version must be Etalab v2.0; title declares {sorted(versions)}")
    if lic_id and lic_id not in ETALAB_V2_IDS:
        raise AdemeAdapterError(f"ADEME licence id '{lic_id}' is not Etalab Licence Ouverte v2.0")
    if lic_href not in ETALAB_V2_URLS:
        raise AdemeAdapterError("ADEME metadata must reference the Etalab Licence Ouverte v2.0 URL exactly")


def validate_ademe_metadata(meta: dict[str, Any]) -> dict[str, Any]:
    """Validate Data Fair / Etalab dataset metadata, version, and observation date."""
    if not isinstance(meta, dict):
        raise AdemeAdapterError("ADEME metadata must be a JSON object")
    dataset_id = _normalize_text(meta.get("id") or meta.get("dataset_id"))
    if dataset_id != ADEME_DATASET_ID:
        raise AdemeAdapterError(f"Unexpected ADEME dataset id '{dataset_id}'; expected '{ADEME_DATASET_ID}'")

    # The dataset version must be declared explicitly; a modification timestamp
    # is not a version and must not stand in for one.
    dataset_version = _normalize_text(meta.get("dataset_version") or meta.get("version"))
    if not dataset_version:
        raise AdemeAdapterError("ADEME metadata missing explicit dataset_version")
    observation_date = _normalize_text(meta.get("observation_date") or meta.get("dataUpdatedAt"))
    _validate_observation_date(observation_date)

    lic = meta.get("license") if "license" in meta else meta.get("licence")
    lic_id = ""
    if isinstance(lic, dict):
        lic_id = _normalize_text(lic.get("id")).lower()
        lic_title = _normalize_text(lic.get("title") or lic.get("name"))
        lic_href = _normalize_text(lic.get("href") or lic.get("url"))
    else:
        lic_title = _normalize_text(lic)
        lic_href = _normalize_text(meta.get("licence_url") or meta.get("license_url"))
    _validate_etalab_v2(lic_id, lic_title, lic_href)

    schema = meta.get("schema")
    if not isinstance(schema, list) or not schema:
        raise AdemeAdapterError("ADEME metadata missing dataset field definitions (schema)")
    schema_keys = {
        _normalize_text(item.get("key")).lower()
        for item in schema
        if isinstance(item, dict) and item.get("key")
    }
    missing_cols = sorted(_REQUIRED_SCHEMA_KEYS - schema_keys)
    if missing_cols:
        raise AdemeAdapterError(f"ADEME metadata missing required schema columns: {', '.join(missing_cols)}")

    return {
        "dataset_id": dataset_id,
        "dataset_version": dataset_version,
        "observation_date": observation_date,
        "attribution": {
            "attribution_required": True,
            "source": "ADEME",
            "licence": ETALAB_LICENCE_NAME,
            "declared_title": lic_title,
            "licence_url": lic_href or ETALAB_LICENCE_URL,
            "attribution_text": f"Source: ADEME ({ADEME_DATASET_ID}, version {dataset_version}), {ETALAB_LICENCE_NAME}.",
        },
        "schema_field_count": len(schema_keys),
    }


def _map_ademe_powertrain(raw_energy: Any) -> str:
    token = _normalize_text(raw_energy).lower()
    folded = unicodedata.normalize("NFKD", token).encode("ascii", "ignore").decode("ascii")
    words = set(re.split(r"[^a-z0-9]+", folded))
    if token in {"electric", "el", "electrique", "électrique"}:
        return "bev"
    # "non rechargeable" must be tested before "rechargeable": it is a HEV.
    if re.search(r"\bnon[\s-]*rechargeable\b", folded) or words & {"hnr", "nr", "novc"}:
        return "hev"
    if "rechargeable" in folded or token == "ee" or "phev" in words or words & {"hr", "ovc"}:
        return "phev"
    if "ess+elec" in token or "go+elec" in token or "hybride" in token or token in {"eh", "hev", "hnr"}:
        return "hev"
    if token in {"es", "essence", "petrol"} or "essence" in token:
        return "ice_petrol"
    if token in {"go", "gazole", "diesel"} or "gazole" in token or "diesel" in token:
        return "ice_diesel"
    raise AdemeAdapterError(f"Unsupported ADEME energy classification: '{raw_energy}'")


def _parse_ademe_payload(text: str, suffix: str) -> tuple[list[dict[str, Any]], int | None]:
    stripped = text.lstrip()
    if suffix.lower() == ".json" or stripped.startswith("{") or stripped.startswith("["):
        try:
            parsed = json.loads(text, object_pairs_hook=_no_duplicate_json_pairs)
        except AdemeAdapterError:
            raise
        except json.JSONDecodeError as exc:
            raise AdemeAdapterError("Malformed ADEME JSON payload") from exc
        if isinstance(parsed, dict):
            results = parsed.get("results")
            total = parsed.get("total")
            if not isinstance(results, list):
                raise AdemeAdapterError("ADEME Data Fair object payload must include 'results' list")
            rows = results
            reported_total = int(total) if isinstance(total, int) and not isinstance(total, bool) else None
        elif isinstance(parsed, list):
            rows = parsed
            reported_total = len(rows)
        else:
            raise AdemeAdapterError("ADEME JSON payload must be a list or Data Fair results object")
    else:
        lines = text.splitlines()
        if not lines:
            raise AdemeAdapterError("Empty ADEME delimited payload")
        delimiter = "\t" if "\t" in lines[0] else (";" if ";" in lines[0] else ",")
        reader = csv.reader(io.StringIO(text), delimiter=delimiter)
        try:
            headers = [h.strip() for h in next(reader)]
        except StopIteration as exc:
            raise AdemeAdapterError("ADEME CSV missing header row") from exc
        seen: set[str] = set()
        for h in headers:
            low = h.lower()
            if not low:
                raise AdemeAdapterError("ADEME CSV contains empty header")
            if low in seen:
                raise AdemeAdapterError(f"Duplicate CSV header detected: {h}")
            seen.add(low)
        rows = []
        for idx, values in enumerate(reader, start=2):
            if not any(v.strip() for v in values):
                continue
            if len(values) != len(headers):
                raise AdemeAdapterError(f"CSV column count mismatch at row {idx}")
            rows.append(dict(zip(headers, values, strict=True)))
        reported_total = len(rows)

    if not rows:
        raise AdemeAdapterError("ADEME input yielded zero records")
    if len(rows) > MAX_RECORDS:
        raise AdemeAdapterError("ADEME record count exceeds MAX_RECORDS bound")
    return rows, reported_total


def _normalize_range_pair(
    row: dict[str, Any],
    min_aliases: tuple[str, ...],
    max_aliases: tuple[str, ...],
    label: str,
) -> dict[str, float | None]:
    lo = _parse_optional_float(_pick_unique(row, min_aliases, f"{label}_min"), f"{label}_min")
    hi = _parse_optional_float(_pick_unique(row, max_aliases, f"{label}_max"), f"{label}_max")
    if lo is not None and hi is not None and lo > hi:
        raise AdemeAdapterError(f"Invalid range bounds for {label}: min {lo} > max {hi}")
    return {"min": lo, "max": hi}


def normalize_ademe_row(
    row: dict[str, Any],
    *,
    row_index: int,
    payload_sha256: str,
    meta_info: dict[str, Any],
    verified_binding: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Normalize one ADEME Car Labelling row preserving mass definitions and ranges."""
    _reject_unverified_binding_promotion(verified_binding)
    if not isinstance(row, dict):
        raise AdemeAdapterError(f"ADEME row {row_index} must be a JSON object")

    make = _normalize_text(_pick_unique(row, ("Marque", "make", "brand"), "make"))
    model = _normalize_text(_pick_unique(row, ("Modèle", "Modele", "Libellé_modèle", "model"), "model"))
    if not make or not model:
        raise AdemeAdapterError(f"ADEME row {row_index} missing required make/model")

    desc = _normalize_text(_pick_unique(row, ("Description_Commerciale", "designation_commerciale", "variant_name"), "variant_name"))
    generation = _normalize_text(_pick_unique(row, ("generation",), "generation")) or None
    body_style = _normalize_text(_pick_unique(row, ("Carrosserie", "body_style"), "body_style")) or None
    raw_energy = _pick_unique(row, ("Energie", "energy"), "energy")
    if raw_energy is None:
        raise AdemeAdapterError(f"ADEME row {row_index} missing required Energie")
    powertrain = _map_ademe_powertrain(raw_energy)

    model_year = _parse_optional_int(_pick_unique(row, ("model_year", "annee_modele"), "model_year"), "model_year", allow_zero=False)
    cnit = _normalize_text(_pick_unique(row, ("CNIT", "cnit"), "cnit")) or None
    tvv = {
        "type_approval_number": _normalize_text(_pick_unique(row, ("typegoedkeuringsnummer", "type_approval_number", "tvv_ta"), "type_approval_number")) or None,
        "variant_code": _normalize_text(_pick_unique(row, ("variant_code", "tvv_variant"), "variant_code")) or None,
        "version_code": _normalize_text(_pick_unique(row, ("version_code", "tvv_version"), "version_code")) or None,
    }

    variant_slug_source = desc or cnit or model
    canon = catalog_quality.normalize_identity(
        {
            "identity": {
                "make": make,
                "model": model,
                "generation": generation,
                "variant_name": variant_slug_source,
                "model_year_from": model_year,
                "powertrain": powertrain,
            }
        },
        variant_id=f"ademe-{row_index}",
    )

    nom_elec_kw = _parse_optional_float(
        _pick_unique(row, ("Puissance_nominale_électrique", "puissance_nominale_electrique"), "puissance_nominale_electrique"),
        "puissance_nominale_electrique",
    )
    peak_kw = _parse_optional_float(
        _pick_unique(row, ("Puissance_maximale", "puissance_maximale"), "puissance_maximale"),
        "puissance_maximale",
    )
    displacement_cm3 = _parse_optional_int(
        _pick_unique(row, ("Cylindrée", "Cylindree", "cylindree"), "cylindree"),
        "cylindree",
    )
    gearbox = _normalize_text(_pick_unique(row, ("Type_de_boite", "Type_boîte", "type_boite"), "type_de_boite")) or None
    gears = _parse_optional_int(_pick_unique(row, ("Nombre_rapports", "nombre_rapports"), "nombre_rapports"), "nombre_rapports")

    mro_range = _normalize_range_pair(row, ("Masse_OM_Min", "masse_ordma_min"), ("Masse_OM_Max", "masse_ordma_max"), "mass_in_running_order_kg")
    poids_a_vide = _parse_optional_float(_pick_unique(row, ("Poids_à_vide", "poids_a_vide"), "poids_a_vide"), "poids_a_vide", allow_zero=False)

    wltp_elec_range_wh = _normalize_range_pair(row, ("Conso_elec_Min",), ("Conso_elec_Max",), "wltp_electric_wh_km")
    wltp_fuel_range_l = _normalize_range_pair(row, ("Conso_vitesse_mixte_Min",), ("Conso_vitesse_mixte_Max",), "wltp_fuel_l_per_100km")
    wltp_range_km = _normalize_range_pair(row, ("Autonomie_elec_Min",), ("Autonomie_elec_Max",), "wltp_electric_range_km")
    co2_range = _normalize_range_pair(row, ("CO2_vitesse_mixte_Min",), ("CO2_vitesse_mixte_Max",), "co2_wltp_gpkm")

    source_row_id = _normalize_text(row.get("_id") or cnit or f"row-{row_index}")
    return {
        "source_system": "ADEME",
        "source_id": ADEME_SOURCE_ID,
        "dataset_id": meta_info["dataset_id"],
        "dataset_version": meta_info["dataset_version"],
        "observation_date": meta_info["observation_date"],
        "source_row_id": source_row_id,
        "market": "FR",
        "austrian_statutory_equivalent": False,
        "canonical_identity": canon,
        "identity": {
            "make": make,
            "model": model,
            "generation": generation,
            "commercial_description": desc or None,
            "body_style": body_style,
            "powertrain": powertrain,
            "raw_energy": _normalize_text(raw_energy),
            "model_year": model_year,
            "cnit": cnit,
            "tvv": tvv,
        },
        "engine_specifications": {
            "continuous_power_30min_kw": nom_elec_kw if powertrain in {"bev", "phev"} else None,
            "continuous_power_30min_w": int(round(nom_elec_kw * 1000)) if (nom_elec_kw is not None and powertrain in {"bev", "phev"}) else None,
            "raw_nominal_electric_power_kw": nom_elec_kw,
            "peak_power_kw": peak_kw,
            "peak_power_w": int(round(peak_kw * 1000)) if peak_kw is not None else None,
            "engine_displacement_cm3": displacement_cm3,
            "transmission_type": gearbox,
            "gears": gears,
        },
        "mass_definitions": {
            "mass_in_running_order_kg_min": mro_range["min"],
            "mass_in_running_order_kg_max": mro_range["max"],
            "mro_definition": "EU Mass in Running Order incl. 75 kg driver (Masse_OM)",
            "fr_unladen_mass_kg": poids_a_vide,
            "fr_unladen_definition_tag": MASS_DEFINITION_NOTE,
            "own_weight_kg": None,
        },
        "wltp_ranges": {
            "electric_consumption_wh_km": wltp_elec_range_wh,
            "fuel_consumption_l_per_100km": wltp_fuel_range_l,
            "electric_range_km": wltp_range_km,
            "measurement_cycle": "WLTP",
        },
        "emissions": {
            "co2_wltp_gpkm": co2_range,
        },
        "provenance": {
            "evidence_class": "SYNTHETIC_FIXTURE_UNVERIFIED",
            "verified_retrieval_available": bool(catalog_quality.GATES.get("VERIFIED_RETRIEVAL_AVAILABLE", False)),
            "confidence": "low",
            "license_verified": False,
            "etalab_attribution": meta_info["attribution"],
            "payload_sha256": payload_sha256,
            "source_url": ADEME_SOURCE_URL,
            "dataset_version": meta_info["dataset_version"],
            "observation_date": meta_info["observation_date"],
        },
    }


def run_ademe_offline_adapter(
    data_path: Path,
    metadata_path: Path,
    *,
    verified_binding: dict[str, Any] | None = None,
    root: Path = ROOT,
) -> dict[str, Any]:
    """Load, validate, and normalize staged ADEME Data Fair or CSV fixtures offline."""
    _reject_unverified_binding_promotion(verified_binding)
    meta_text, meta_sha = read_bounded_utf8(metadata_path, root=root)
    try:
        meta_obj = json.loads(meta_text, object_pairs_hook=_no_duplicate_json_pairs)
    except json.JSONDecodeError as exc:
        raise AdemeAdapterError("Malformed ADEME metadata JSON") from exc
    meta_info = validate_ademe_metadata(meta_obj)

    data_text, data_sha = read_bounded_utf8(data_path, root=root)
    expected_sha = _normalize_text(meta_obj.get("payload_sha256")).lower()
    if expected_sha and expected_sha != data_sha:
        raise AdemeAdapterError("ADEME payload SHA-256 does not match metadata payload_sha256")
    raw_rows, reported_total = _parse_ademe_payload(data_text, data_path.suffix)
    export_scope = _normalize_text(meta_obj.get("export_scope") or "full").lower()
    if export_scope not in {"full", "partial"}:
        raise AdemeAdapterError(f"Unsupported ADEME export_scope '{export_scope}'")
    if export_scope == "full" and reported_total is not None and reported_total != len(raw_rows):
        raise AdemeAdapterError(
            f"ADEME Data Fair total {reported_total} does not match {len(raw_rows)} rows in a full export"
        )
    records = [
        normalize_ademe_row(
            row,
            row_index=idx,
            payload_sha256=data_sha,
            meta_info=meta_info,
            verified_binding=verified_binding,
        )
        for idx, row in enumerate(raw_rows)
    ]

    return {
        "schema_version": SCHEMA_VERSION,
        "adapter": "ademe-offline-adapter",
        "network_calls": 0,
        "catalog_writes": 0,
        "dataset_id": meta_info["dataset_id"],
        "dataset_version": meta_info["dataset_version"],
        "observation_date": meta_info["observation_date"],
        "reported_total": reported_total,
        "export_scope": export_scope,
        "payload_bound_to_metadata": bool(expected_sha),
        "record_count": len(records),
        "input_sha256": {"data": data_sha, "metadata": meta_sha},
        "etalab_attribution": meta_info["attribution"],
        "provenance_gate": {
            "verified_retrieval_available": bool(catalog_quality.GATES.get("VERIFIED_RETRIEVAL_AVAILABLE", False)),
            "evidence_class": "SYNTHETIC_FIXTURE_UNVERIFIED",
            "license_verified": False,
        },
        "records": records,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--metadata", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)

    out_path = guard_safe_path(args.out, is_output=True, allow_existing_output=False)
    report = run_ademe_offline_adapter(args.data, args.metadata)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"ademe_offline_adapter: records={report['record_count']} out={out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
