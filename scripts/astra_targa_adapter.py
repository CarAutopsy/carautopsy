"""Offline ASTRA IVZ / TARGA vehicle type-approval adapter and EEA enrichment bridge.

Parses locally staged Swiss Federal Roads Office (ASTRA / FEDRO) IVZ TARGA
exports (JSON list, NDJSON, or delimited CSV/TSV) strictly offline. Never
performs network calls, never accesses secrets, and never writes to
``catalog/`` or ``staging/``.

Audit & safety invariants:
- Genuine ``MAX_FILE_BYTES + 1`` bounded read on regular non-symlink files.
- Rejects duplicate JSON keys, duplicate CSV headers, conflicting row aliases,
  duplicate ``type_approval_code``/``variant_id`` rows, and output overwrite.
- Never infers ``vehicle_class``, ``co2_wltp_weighted_combined_gpkm``,
  continuous motor power, or Austrian statutory weights from Swiss labels.
- Preserves Swiss TARGA weights separately under ``extensions.astra_ch_weights``
  with ``austrian_statutory_equivalence_verified = False``.
- Marks arbitrary unverified local files as ``SYNTHETIC_FIXTURE_UNVERIFIED``
  with ``confidence = "low"`` unless a digest-matched verified binding exists.
- Uses ``catalog_quality.normalize_identity`` exact matching during enrichment,
  quarantines any multi-match or existing-value conflict, and resets
  ``gate.passed = False`` / ``tco_ready = False``.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import csv
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import stat
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import catalog_quality  # noqa: E402

MAX_FILE_BYTES = 20 * 1024 * 1024  # 20 MiB hard offline bound
MAX_RECORDS = 50_000
CONFLICT_MASS_TOLERANCE_KG = 10.0

ASTRA_SOURCE_ID = "astra-ivz-targa"
ASTRA_SOURCE_URL = "https://opendata.astra.admin.ch/ivzod/"
UNVERIFIED_ASTRA_LICENSE = "UNVERIFIED_LOCAL_INPUT (Swiss Federal OGD EMBAG attribution required upon verification)"
SCHEMA_VERSION = "1.0"

_NULL_TOKENS = frozenset({"", "-", "--", "n/a", "na", "null", "none", "nc", "unknown"})

_POWERTRAIN_MAP: dict[str, str] = {
    "benzin": "ice_petrol",
    "petrol": "ice_petrol",
    "gasoline": "ice_petrol",
    "ottokraftstoff": "ice_petrol",
    "diesel": "ice_diesel",
    "elektro": "bev",
    "elektrisch": "bev",
    "electric": "bev",
    "bev": "bev",
    "rein elektrisch": "bev",
    "plug-in hybrid": "phev",
    "plug-in-hybrid": "phev",
    "phev": "phev",
    "benzin/elektro": "phev",
    "diesel/elektro": "phev",
    "hybrid": "hev",
    "hev": "hev",
    "vollhybrid": "hev",
    "mild-hybrid": "mhev",
    "mild hybrid": "mhev",
    "mhev": "mhev",
}


class AstraValidationError(ValueError):
    """Sanitized fail-closed error for ASTRA TARGA parsing and enrichment."""


def _normalize_text(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value if value is not None else "").strip())


def _slug(value: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return cleaned or "unknown"


def _normalize_numeric_text(text: str, *, allow_grouping: bool) -> str:
    normalized = re.sub(r"[\s\u00a0]", "", text)
    # A grouped thousands number such as "1,650" or "1.650" is 1650, not 1.65.
    # Grouping is only meaningful for mass-like fields; a fuel value "5,125"
    # is a decimal comma.
    if allow_grouping and re.fullmatch(r"\d{1,3}(?:([.,])\d{3})(?:\1\d{3})*", normalized):
        return normalized.replace(",", "").replace(".", "")
    if "," in normalized and "." in normalized:
        # The rightmost separator is the decimal separator; the other is grouping.
        if normalized.rfind(",") > normalized.rfind("."):
            return normalized.replace(".", "").replace(",", ".")
        return normalized.replace(",", "")
    if "," in normalized:
        return normalized.replace(",", ".")
    return normalized


def _mass_text_to_float(text: str) -> float:
    text = re.sub(r"[\u00a0]", " ", text).strip()
    if " " in text:
        decimal = "," if text.rfind(",") > text.rfind(".") else ("." if "." in text or "," in text else None)
        if decimal:
            integer_part, fraction = text.rsplit(decimal, 1)
        else:
            integer_part, fraction = text, None
        if not re.fullmatch(r"\d{1,3}(?: \d{3})+", integer_part):
            raise ValueError("Malformed spaced mass")
        if fraction is not None and not fraction.isdigit():
            raise ValueError("Malformed spaced mass fraction")
        text = integer_part.replace(" ", "") + ((decimal + fraction) if decimal else "")
    normalized = re.sub(r"[\s\u00a0]", "", text)
    if "," in normalized and "." in normalized:
        decimal = "," if normalized.rfind(",") > normalized.rfind(".") else "."
        grouping = "." if decimal == "," else ","
        integer_part, fraction = normalized.rsplit(decimal, 1)
        if (
            not re.fullmatch(r"\d{1,3}(?:" + re.escape(grouping) + r"\d{3})+", integer_part)
            or not fraction.isdigit()
        ):
            raise ValueError("Malformed grouped mass")
        return float(integer_part.replace(grouping, "") + "." + fraction)
    if ("," in normalized) ^ ("." in normalized):
        separator = "," if "," in normalized else "."
        if re.fullmatch(r"\d{1,3}(?:" + re.escape(separator) + r"\d{3})+", normalized):
            grouped = float(normalized.replace(separator, ""))
            decimal = float(normalized.replace(separator, "."))
            # "1.650" is 1650 kg; "950.125" is 950.125 kg because 950125 kg
            # is outside the plausible M1 mass range.
            if 100.0 <= grouped <= 10000.0:
                return grouped
            if 100.0 <= decimal <= 10000.0:
                return decimal
            return grouped
        return float(normalized.replace(",", "."))
    return float(normalized)


def _parse_optional_float(raw: Any, field_name: str, *, allow_zero: bool) -> float | None:
    if raw is None or isinstance(raw, bool):
        return None
    is_mass = (field_name.endswith("_kg") and "gewicht" in field_name) or field_name.startswith("mass")
    if isinstance(raw, (int, float)):
        value = float(raw)
    else:
        text = _normalize_text(raw)
        if text.lower() in _NULL_TOKENS:
            return None
        try:
            if is_mass:
                value = _mass_text_to_float(text)
            else:
                value = float(_normalize_numeric_text(text, allow_grouping=False))
        except ValueError as exc:
            raise AstraValidationError(f"Invalid numeric value for field '{field_name}'") from exc
    if not math.isfinite(value) or value < 0.0 or (not allow_zero and value == 0.0):
        raise AstraValidationError(f"Invalid range or non-finite value for field '{field_name}'")
    if is_mass:
        if value != 0.0 and not (100.0 <= value <= 10000.0):
            raise AstraValidationError(f"Implausible M1 mass value for field '{field_name}'")
    return round(value, 3)


def _pick_unique(row: dict[str, Any], aliases: tuple[str, ...], field_name: str) -> Any:
    wanted = {alias.strip().lower() for alias in aliases}
    found: list[Any] = []
    # Match every raw key case- and whitespace-insensitively so that a JSON
    # object containing both "marke" and "MARKE" is a conflict, not a silent
    # last-key-wins overwrite.
    for key, val in row.items():
        if str(key).strip().lower() not in wanted:
            continue
        if val is not None and _normalize_text(val) != "":
            found.append(val)
    if len(found) > 1:
        raise AstraValidationError(f"Conflicting alias columns supplied for field '{field_name}'")
    return found[0] if found else None


def _map_powertrain(raw: Any) -> str:
    token = _normalize_text(raw).lower()
    if token in _POWERTRAIN_MAP:
        return _POWERTRAIN_MAP[token]
    if "plug" in token or "phev" in token:
        return "phev"
    if "elektro" in token or "electric" in token or token == "ev":
        return "bev"
    if "diesel" in token:
        return "ice_diesel"
    if "benzin" in token or "petrol" in token:
        return "ice_petrol"
    if "hybrid" in token:
        return "hev"
    raise AstraValidationError("Unsupported or missing ASTRA fuel/powertrain classification")


def guard_safe_path(path: Path, *, is_output: bool = False, allow_existing_output: bool = False, root: Path = ROOT) -> Path:
    """Block symlinks, non-regular inputs, output overwrite, and protected catalog/ or staging/ writes."""
    if path.exists():
        st = path.lstat()
        if stat.S_ISLNK(st.st_mode):
            raise AstraValidationError("Refusing symlink path")
        if is_output and not allow_existing_output:
            raise AstraValidationError("Refusing to overwrite existing output path")
    resolved = path.resolve()
    if is_output:
        for forbidden_name in ("catalog", "staging"):
            forbidden = (root / forbidden_name).resolve()
            if resolved == forbidden or forbidden in resolved.parents:
                raise AstraValidationError(f"Refusing write inside protected directory '{forbidden_name}/'")
    return resolved


def _no_duplicate_json_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    obj: dict[str, Any] = {}
    for key, val in pairs:
        if key in obj:
            raise AstraValidationError("Duplicate JSON object key detected")
        obj[key] = val
    return obj


def _read_bounded_bytes(path: Path) -> bytes:
    guard_safe_path(path, is_output=False)
    if not path.exists():
        raise AstraValidationError("ASTRA input file does not exist")
    st_link = path.lstat()
    if stat.S_ISLNK(st_link.st_mode) or not stat.S_ISREG(st_link.st_mode):
        raise AstraValidationError("ASTRA input path must be a regular non-symlink file")
    with path.open("rb") as fh:
        st_fd = os.fstat(fh.fileno())
        if not stat.S_ISREG(st_fd.st_mode):
            raise AstraValidationError("ASTRA input descriptor is not a regular file")
        raw = fh.read(MAX_FILE_BYTES + 1)
    if len(raw) > MAX_FILE_BYTES:
        raise AstraValidationError("ASTRA input file exceeds MAX_FILE_BYTES bound")
    if not raw.strip():
        raise AstraValidationError("ASTRA input file is empty")
    return raw


def _parse_raw_rows(text: str, suffix: str) -> list[dict[str, Any]]:
    stripped = text.lstrip()
    if suffix == ".json" or stripped.startswith("["):
        try:
            parsed = json.loads(text, object_pairs_hook=_no_duplicate_json_pairs)
        except AstraValidationError:
            raise
        except json.JSONDecodeError as exc:
            raise AstraValidationError("Malformed JSON in ASTRA file") from exc
        if not isinstance(parsed, list):
            raise AstraValidationError("ASTRA JSON payload must be a list of records")
        return parsed

    if suffix in (".ndjson", ".jsonl"):
        rows: list[dict[str, Any]] = []
        for idx, line in enumerate(text.splitlines(), start=1):
            if not line.strip():
                continue
            try:
                obj = json.loads(line, object_pairs_hook=_no_duplicate_json_pairs)
            except AstraValidationError:
                raise
            except json.JSONDecodeError as exc:
                raise AstraValidationError(f"Malformed NDJSON line {idx}") from exc
            if not isinstance(obj, dict):
                raise AstraValidationError(f"NDJSON line {idx} must be a JSON object")
            rows.append(obj)
        return rows

    first_line = text.splitlines()[0]
    delimiter = "\t" if "\t" in first_line else (";" if ";" in first_line else ",")
    csv_reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    try:
        raw_headers = next(csv_reader)
    except StopIteration as exc:
        raise AstraValidationError("ASTRA delimited file missing header row") from exc

    norm_headers = [h.strip() for h in raw_headers]
    seen_headers: set[str] = set()
    for header in norm_headers:
        low = header.lower()
        if not low:
            raise AstraValidationError("ASTRA delimited file contains empty column header")
        if low in seen_headers:
            raise AstraValidationError("Duplicate column header detected in ASTRA delimited file")
        seen_headers.add(low)

    dict_rows: list[dict[str, Any]] = []
    for row_num, values in enumerate(csv_reader, start=2):
        if not any(v.strip() for v in values):
            continue
        if len(values) != len(norm_headers):
            raise AstraValidationError(f"Column count mismatch at row {row_num}")
        dict_rows.append(dict(zip(norm_headers, values, strict=True)))
    return dict_rows


def normalize_astra_row(
    row: dict[str, Any],
    *,
    payload_sha256: str,
    retrieval_date: str | None = None,
    verified_binding: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Normalize one ASTRA TARGA record with strict Swiss/Austrian mass & non-inference guards."""
    if not isinstance(row, dict):
        raise AstraValidationError("ASTRA row must be an object or delimited dict")

    type_code = _normalize_text(_pick_unique(row, ("type_approval_code", "typengenehmigung", "tg_nummer", "tg_nr"), "type_approval_code"))
    make = _normalize_text(_pick_unique(row, ("make", "marke", "brand"), "make"))
    model = _normalize_text(_pick_unique(row, ("model", "typ", "modell", "handelsbezeichnung"), "model"))
    if not type_code or not make or not model:
        raise AstraValidationError("ASTRA row requires non-empty type_approval_code, make, and model")

    powertrain = _map_powertrain(_pick_unique(row, ("powertrain", "treibstoff", "antrieb", "fuel_type"), "powertrain"))

    ch_gesamtgewicht = _parse_optional_float(
        _pick_unique(row, ("gesamtgewicht_kg", "total_weight_kg", "max_permissible_mass_kg", "gesamtgewicht"), "gesamtgewicht_kg"),
        "gesamtgewicht_kg",
        allow_zero=False,
    )
    ch_leergewicht = _parse_optional_float(
        _pick_unique(row, ("leergewicht_kg", "mass_in_running_order_kg", "leergewicht"), "leergewicht_kg"),
        "leergewicht_kg",
        allow_zero=False,
    )
    ch_eigengewicht = _parse_optional_float(
        _pick_unique(row, ("eigengewicht_kg", "unladen_weight_kg", "eigengewicht"), "eigengewicht_kg"),
        "eigengewicht_kg",
        allow_zero=False,
    )

    if ch_gesamtgewicht is not None and ch_leergewicht is not None and ch_gesamtgewicht < ch_leergewicht:
        raise AstraValidationError("Inverted mass invariant violated: ch_gesamtgewicht_kg < ch_leergewicht_kg")
    if ch_gesamtgewicht is not None and ch_eigengewicht is not None and ch_gesamtgewicht < ch_eigengewicht:
        raise AstraValidationError("Inverted mass invariant violated: ch_gesamtgewicht_kg < ch_eigengewicht_kg")

    peak_kw = _parse_optional_float(_pick_unique(row, ("leistung_kw", "power_kw", "peak_power_kw"), "power_kw"), "power_kw", allow_zero=False)
    comb_kw = _parse_optional_float(_pick_unique(row, ("combustion_power_kw", "verbrennungsmotor_kw"), "combustion_power_kw"), "combustion_power_kw", allow_zero=False)
    cont_kw = _parse_optional_float(
        _pick_unique(row, ("dauerleistung_kw", "continuous_power_kw", "electric_continuous_power_kw"), "continuous_power_kw"),
        "continuous_power_kw",
        allow_zero=False,
    )

    if powertrain == "bev" and comb_kw is not None:
        raise AstraValidationError("BEV record must not define combustion engine power")
    if powertrain in ("ice_petrol", "ice_diesel") and comb_kw is None:
        comb_kw = peak_kw

    co2_wltp = _parse_optional_float(_pick_unique(row, ("co2_wltp_g_km", "co2_wltp_gpkm", "co2_g_km", "co2"), "co2_wltp_gpkm"), "co2_wltp_gpkm", allow_zero=True)
    co2_weighted = _parse_optional_float(
        _pick_unique(row, ("co2_wltp_weighted_combined_g_km", "co2_wltp_weighted_combined_gpkm"), "co2_wltp_weighted_combined_gpkm"),
        "co2_wltp_weighted_combined_gpkm",
        allow_zero=True,
    )
    displacement_cc = _parse_optional_float(_pick_unique(row, ("hubraum_cm3", "displacement_cc", "engine_displacement_cc"), "displacement_cc"), "displacement_cc", allow_zero=False)

    generation = _normalize_text(_pick_unique(row, ("generation",), "generation")) or None
    variant_name = _normalize_text(_pick_unique(row, ("variant_name", "version", "fahrzeugart"), "variant_name")) or None
    vehicle_class = _normalize_text(_pick_unique(row, ("fahrzeugklasse", "vehicle_class"), "vehicle_class")) or None
    model_year_raw = _pick_unique(row, ("model_year", "jahrgang", "model_year_from"), "model_year_from")
    model_year: int | None = None
    if model_year_raw is not None and _normalize_text(model_year_raw).lower() not in _NULL_TOKENS:
        try:
            model_year = int(str(model_year_raw).strip())
        except ValueError as exc:
            raise AstraValidationError("Invalid model_year integer value") from exc

    performance: dict[str, Any] = {
        "power_w": int(round(peak_kw * 1000)) if peak_kw is not None else None,
        "combustion_engine_power_w": int(round(comb_kw * 1000)) if comb_kw is not None else None,
        "electric_motor_continuous_power_w": int(round(cont_kw * 1000)) if cont_kw is not None else None,
    }
    if displacement_cc is not None:
        performance["displacement_cc"] = int(round(displacement_cc))

    emissions: dict[str, Any] = {
        "co2_wltp_gpkm": co2_wltp,
        "co2_wltp_weighted_combined_gpkm": co2_weighted,
    }

    if verified_binding is not None:
        if catalog_quality.GATES.get("VERIFIED_RETRIEVAL_AVAILABLE") is not True:
            raise AstraValidationError(
                "Verified official provenance rejected while VERIFIED_RETRIEVAL_AVAILABLE is False"
            )
        raise AstraValidationError("Caller-supplied verified_binding cannot assert official provenance offline")

    is_verified = False
    evidence_class = "SYNTHETIC_FIXTURE_UNVERIFIED"
    confidence = "low"
    license_text = UNVERIFIED_ASTRA_LICENSE

    source_entry: dict[str, Any] = {
        "source_id": ASTRA_SOURCE_ID,
        "url": ASTRA_SOURCE_URL,
        "license": license_text,
        "license_verified": is_verified,
        "evidence_class": evidence_class,
        "record_id": type_code,
        "type_approval_code": type_code,
        "payload_sha256": payload_sha256,
    }
    if retrieval_date:
        source_entry["retrieval_date"] = retrieval_date

    variant_id = f"astra-{_slug(type_code)}-{_slug(make)}-{_slug(model)}"
    return {
        "schema_version": SCHEMA_VERSION,
        "variant_id": variant_id,
        "status": "proposed",
        "gate": {"passed": False, "findings": ["PROPOSED_CANDIDATE_UNREVIEWED"]},
        "tco_ready": False,
        "market": "CH",
        "identity": {
            "make": make,
            "model": model,
            "generation": generation,
            "variant_name": variant_name,
            "powertrain": powertrain,
            "model_year_from": model_year,
            "vehicle_class": vehicle_class,
            "type_approval_code": type_code,
        },
        # Austrian statutory own_weight_kg and max_permissible_mass_kg remain None here;
        # Swiss TARGA statutory masses are isolated under extensions.astra_ch_weights.
        "dimensions": {
            "own_weight_kg": None,
            "max_permissible_mass_kg": None,
            "mass_in_running_order_kg": ch_leergewicht,
        },
        "extensions": {
            "astra_ch_weights": {
                "ch_gesamtgewicht_kg": ch_gesamtgewicht,
                "ch_leergewicht_kg": ch_leergewicht,
                "ch_eigengewicht_kg": ch_eigengewicht,
                "swiss_statutory_only": True,
                "austrian_statutory_equivalence_verified": False,
            }
        },
        "performance": performance,
        "emissions": emissions,
        "provenance": {
            "confidence": confidence,
            "evidence_class": evidence_class,
            "reviewed_by": None,
            "sources": [source_entry],
        },
    }


def parse_astra_targa_file(
    path: Path,
    *,
    retrieval_date: str | None = None,
    verified_binding: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Parse a local staged ASTRA IVZ TARGA file into candidate variants with strict bounds."""
    raw = _read_bounded_bytes(path)
    payload_sha256 = hashlib.sha256(raw).hexdigest()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise AstraValidationError("ASTRA input is not valid UTF-8") from exc

    raw_rows = _parse_raw_rows(text, path.suffix.lower())
    if len(raw_rows) > MAX_RECORDS:
        raise AstraValidationError("ASTRA record count exceeds MAX_RECORDS bound")
    if not raw_rows:
        raise AstraValidationError("ASTRA input yielded zero rows")

    records: list[dict[str, Any]] = []
    seen_codes: set[str] = set()
    seen_ids: set[str] = set()
    for row in raw_rows:
        rec = normalize_astra_row(
            row,
            payload_sha256=payload_sha256,
            retrieval_date=retrieval_date,
            verified_binding=verified_binding,
        )
        code = rec["identity"]["type_approval_code"]
        code_key = code.upper()
        if code_key in seen_codes or rec["variant_id"] in seen_ids:
            raise AstraValidationError("Duplicate type_approval_code or variant_id in ASTRA input")
        seen_codes.add(code_key)
        seen_ids.add(rec["variant_id"])
        records.append(rec)

    records.sort(key=lambda r: r["variant_id"])
    first_src = records[0]["provenance"]["sources"][0]
    return {
        "source_id": ASTRA_SOURCE_ID,
        "evidence_class": first_src["evidence_class"],
        "license_verified": first_src["license_verified"],
        "input_sha256": payload_sha256,
        "record_count": len(records),
        "records": records,
    }


def _match_reason(candidate: dict[str, Any], astra: dict[str, Any]) -> tuple[bool, str | None]:
    c_norm = catalog_quality.normalize_identity(candidate, str(candidate.get("variant_id") or ""))
    a_norm = catalog_quality.normalize_identity(astra, str(astra.get("variant_id") or ""))

    if (
        c_norm["make_slug"] is None
        or c_norm["model_slug"] is None
        or c_norm["powertrain"] is None
        or c_norm["make_slug"] != a_norm["make_slug"]
        or c_norm["model_slug"] != a_norm["model_slug"]
        or c_norm["powertrain"] != a_norm["powertrain"]
    ):
        return False, "CONFLICTING_OR_MISSING_CORE_IDENTITY"

    c_market = _normalize_text(candidate.get("market")).upper()
    if not c_market or c_market not in ("CH", "EU", "AT", "DE"):
        return False, "MISSING_OR_UNKNOWN_MARKET"

    c_tg = _normalize_text((candidate.get("identity") or {}).get("type_approval_code")).upper()
    a_tg = _normalize_text((astra.get("identity") or {}).get("type_approval_code")).upper()
    if c_tg and a_tg:
        if c_tg != a_tg:
            return False, None
        # Even when type-approval codes match, reject conflicting identity metadata.
        for key in ("generation_slug", "variant_slug", "model_year_from"):
            if c_norm[key] is not None and a_norm[key] is not None and c_norm[key] != a_norm[key]:
                return False, "CONFLICTING_IDENTITY_FIELD"
    else:
        required_keys = ("make_slug", "model_slug", "generation_slug", "variant_slug", "model_year_from", "powertrain")
        if any(c_norm[k] is None or a_norm[k] is None or c_norm[k] != a_norm[k] for k in required_keys):
            return False, "INSUFFICIENT_OR_MISMATCHED_IDENTITY"

    c_perf = candidate.get("performance") or {}
    a_perf = astra.get("performance") or {}
    c_pw = c_perf.get("power_w") or c_perf.get("combustion_engine_power_w")
    a_pw = a_perf.get("power_w") or a_perf.get("combustion_engine_power_w")
    if c_pw is None or a_pw is None or not math.isfinite(float(c_pw)) or not math.isfinite(float(a_pw)):
        return False, "MISSING_POWER_EVIDENCE"
    if abs(float(c_pw) - float(a_pw)) > 1000.0:
        return False, None

    c_co2 = (candidate.get("emissions") or {}).get("co2_wltp_gpkm")
    a_co2 = (astra.get("emissions") or {}).get("co2_wltp_gpkm")
    if c_co2 is None or a_co2 is None or not math.isfinite(float(c_co2)) or not math.isfinite(float(a_co2)):
        return False, "MISSING_CO2_EVIDENCE"
    if abs(float(c_co2) - float(a_co2)) > 2.0:
        return False, None
    return True, None


def enrich_eea_candidates_with_astra(
    eea_candidates: list[dict[str, Any]],
    astra_records: list[dict[str, Any]],
) -> dict[str, Any]:
    """Return non-mutating enriched copies with strict Swiss-weight isolation & conflict quarantining."""
    enriched: list[dict[str, Any]] = []
    stats = {"matched": 0, "unmatched": 0, "conflicts": 0, "ambiguous": 0, "quarantined": 0}
    findings: list[dict[str, Any]] = []

    for candidate in eea_candidates:
        copy = deepcopy(candidate)
        copy["gate"] = {"passed": False, "findings": ["UNREVIEWED_CANDIDATE"]}
        copy["tco_ready"] = False
        c_market = _normalize_text(copy.get("market")).upper()

        matches: list[dict[str, Any]] = []
        for astra_rec in astra_records:
            ok, _reason = _match_reason(copy, astra_rec)
            if ok:
                matches.append(astra_rec)

        if not matches:
            stats["unmatched"] += 1
            stats["quarantined"] += 1
            findings.append({"variant_id": copy.get("variant_id"), "code": "NO_EXACT_ASTRA_MATCH"})
            enriched.append(copy)
            continue

        if len(matches) > 1:
            stats["ambiguous"] += 1
            stats["quarantined"] += 1
            findings.append({
                "variant_id": copy.get("variant_id"),
                "code": "AMBIGUOUS_ASTRA_MATCH",
                "matched_variant_ids": sorted(str(m.get("variant_id")) for m in matches),
            })
            enriched.append(copy)
            continue

        winner = matches[0]
        w_dims = winner.get("dimensions") or {}
        c_dims = copy.setdefault("dimensions", {})
        w_ch = (winner.get("extensions") or {}).get("astra_ch_weights") or {}

        # Existing non-null candidate values must never disagree with winner.
        existing_mro = c_dims.get("mass_in_running_order_kg")
        winner_mro = w_dims.get("mass_in_running_order_kg")
        if existing_mro is not None and winner_mro is not None and abs(float(existing_mro) - float(winner_mro)) > CONFLICT_MASS_TOLERANCE_KG:
            stats["conflicts"] += 1
            stats["quarantined"] += 1
            findings.append({
                "variant_id": copy.get("variant_id"),
                "code": "EXISTING_CANDIDATE_CONFLICT",
                "field": "dimensions.mass_in_running_order_kg",
            })
            enriched.append(copy)
            continue

        existing_max = c_dims.get("max_permissible_mass_kg")
        ch_gesamt = w_ch.get("ch_gesamtgewicht_kg")
        if existing_max is not None and ch_gesamt is not None and float(existing_max) != float(ch_gesamt):
            stats["conflicts"] += 1
            stats["quarantined"] += 1
            findings.append({
                "variant_id": copy.get("variant_id"),
                "code": "EXISTING_CANDIDATE_CONFLICT",
                "field": "dimensions.max_permissible_mass_kg",
            })
            enriched.append(copy)
            continue

        # Post-join invariant: if candidate already carries a statutory weight, ch_gesamt cannot be less
        if ch_gesamt is not None and existing_mro is not None and float(ch_gesamt) < float(existing_mro):
            stats["conflicts"] += 1
            stats["quarantined"] += 1
            findings.append({
                "variant_id": copy.get("variant_id"),
                "code": "POST_JOIN_MASS_INVARIANT_FAILED",
            })
            enriched.append(copy)
            continue

        # Swiss TARGA masses are not Austrian/German running-order masses. Keep them
        # under extensions for every non-CH record so market isolation is preserved.
        if c_market == "CH" and c_dims.get("mass_in_running_order_kg") is None and winner_mro is not None:
            if existing_max is not None and float(winner_mro) > float(existing_max):
                stats["conflicts"] += 1
                stats["quarantined"] += 1
                findings.append({
                    "variant_id": copy.get("variant_id"),
                    "code": "POST_JOIN_MASS_INVARIANT_FAILED",
                })
                enriched.append(copy)
                continue
            c_dims["mass_in_running_order_kg"] = winner_mro

        copy.setdefault("extensions", {})["astra_ch_weights"] = deepcopy(w_ch)

        prov = copy.setdefault("provenance", {"confidence": "low", "sources": []})
        prov["confidence"] = "low"
        prov.setdefault("sources", []).extend(deepcopy((winner.get("provenance") or {}).get("sources") or []))
        copy["gate"] = {"passed": False, "findings": ["ASTRA_CH_ENRICHED_PENDING_AT_VERIFICATION"]}
        stats["matched"] += 1
        enriched.append(copy)

    return {
        "stats": stats,
        "findings": findings,
        "records": enriched,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="Local staged ASTRA TARGA JSON/CSV file")
    parser.add_argument("--out", type=Path, required=True, help="New non-existing safe research JSON output path")
    parser.add_argument("--retrieval-date", default=None, help="ISO YYYY-MM-DD capture date")
    parser.add_argument("--eea-candidates", type=Path, default=None, help="Optional EEA candidate JSON array")
    args = parser.parse_args(argv)

    out_path = guard_safe_path(args.out, is_output=True)
    parsed = parse_astra_targa_file(args.input, retrieval_date=args.retrieval_date)
    if args.eea_candidates is not None:
        raw_eea_bytes = _read_bounded_bytes(args.eea_candidates)
        raw_eea = json.loads(raw_eea_bytes.decode("utf-8"), object_pairs_hook=_no_duplicate_json_pairs)
        if not isinstance(raw_eea, list):
            raise AstraValidationError("--eea-candidates must contain a JSON array")
        payload: dict[str, Any] = {
            "astra_summary": {k: v for k, v in parsed.items() if k != "records"},
            "enrichment": enrich_eea_candidates_with_astra(raw_eea, parsed["records"]),
        }
    else:
        payload = parsed

    out_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with out_path.open("x", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n")
    except FileExistsError as exc:
        raise AstraValidationError("Refusing to overwrite existing output path") from exc
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
