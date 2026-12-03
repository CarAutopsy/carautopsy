"""Offline ASTRA IVZ / TARGA vehicle type-approval adapter and EEA enrichment bridge.

Parses locally staged Swiss Federal Roads Office (ASTRA / FEDRO) IVZ TARGA
exports (JSON array, NDJSON, or delimited CSV/TSV) under Swiss Federal OGD
(EMBAG) terms. Never performs live network requests, never accesses credentials,
and never writes to ``catalog/`` or ``staging/``.

Statutory weight & power separation invariants:
- ``Gesamtgewicht`` / ``total_weight_kg`` -> ``dimensions.max_permissible_mass_kg``
- ``Leergewicht`` / ``mass_in_running_order_kg`` -> ``dimensions.mass_in_running_order_kg``
  (NEVER silently mapped to Austrian ``own_weight_kg`` / Eigengewicht)
- ``Eigengewicht`` / ``unladen_weight_kg`` -> ``dimensions.own_weight_kg`` ONLY
  when explicitly present in a distinct statutory unladen column
- Continuous 30-min electric power -> ``performance.electric_motor_continuous_power_w``
  ONLY when explicitly supplied; never inferred from peak power.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import re
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
MAX_FILE_BYTES = 20 * 1024 * 1024  # 20 MiB hard offline bound
MAX_RECORDS = 50_000
CONFLICT_MASS_TOLERANCE_KG = 10.0

ASTRA_SOURCE_ID = "astra-ivz-targa"
ASTRA_SOURCE_URL = "https://opendata.astra.admin.ch/ivzod/"
ASTRA_LICENSE = "Swiss Federal OGD (EMBAG) — attribution: Bundesamt für Strassen ASTRA"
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
    """Raised fail-closed when ASTRA TARGA inputs or paths violate invariants."""


def _normalize_text(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "").strip())


def _normalize_key(value: Any) -> str:
    return re.sub(r"[^a-z0-9]+", " ", _normalize_text(value).lower()).strip()


def _slug(value: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return cleaned or "unknown"


def _parse_optional_positive_float(raw: Any, field_name: str) -> float | None:
    if raw is None or isinstance(raw, bool):
        return None
    text = _normalize_text(raw)
    if text.lower() in _NULL_TOKENS:
        return None
    normalized = text.replace(" ", "")
    if "," in normalized and "." not in normalized:
        normalized = normalized.replace(",", ".")
    try:
        value = float(normalized)
    except ValueError as exc:
        raise AstraValidationError(f"Invalid numeric value for {field_name}: {raw!r}") from exc
    if not math.isfinite(value) or value <= 0.0:
        raise AstraValidationError(f"Non-finite or non-positive value for {field_name}: {raw!r}")
    return round(value, 3)


def _parse_optional_non_negative_float(raw: Any, field_name: str) -> float | None:
    if raw is None or isinstance(raw, bool):
        return None
    text = _normalize_text(raw)
    if text.lower() in _NULL_TOKENS:
        return None
    normalized = text.replace(" ", "")
    if "," in normalized and "." not in normalized:
        normalized = normalized.replace(",", ".")
    try:
        value = float(normalized)
    except ValueError as exc:
        raise AstraValidationError(f"Invalid numeric value for {field_name}: {raw!r}") from exc
    if not math.isfinite(value) or value < 0.0:
        raise AstraValidationError(f"Non-finite or negative value for {field_name}: {raw!r}")
    return round(value, 3)


def _pick_first(row: dict[str, Any], aliases: tuple[str, ...]) -> Any:
    lowered = {str(k).strip().lower(): v for k, v in row.items()}
    for alias in aliases:
        if alias in row and row[alias] is not None and _normalize_text(row[alias]) != "":
            return row[alias]
        low = alias.lower()
        if low in lowered and lowered[low] is not None and _normalize_text(lowered[low]) != "":
            return lowered[low]
    return None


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
    raise AstraValidationError(f"Unsupported or unknown ASTRA fuel/powertrain value: {raw!r}")


def guard_safe_path(path: Path, *, is_output: bool = False, root: Path = ROOT) -> Path:
    """Block symlinks and prevent writes inside catalog/ or staging/ directories."""
    if path.exists() and path.is_symlink():
        raise AstraValidationError(f"Refusing symlink path: {path}")
    resolved = path.resolve()
    if is_output:
        for forbidden_name in ("catalog", "staging"):
            forbidden = (root / forbidden_name).resolve()
            if resolved == forbidden or forbidden in resolved.parents:
                raise AstraValidationError(f"Refusing write inside protected directory: {forbidden_name}/")
    return resolved


def normalize_astra_row(row: dict[str, Any], *, payload_sha256: str, retrieval_date: str | None = None) -> dict[str, Any]:
    """Normalize one ASTRA TARGA record with strict statutory weight and power invariants."""
    if not isinstance(row, dict):
        raise AstraValidationError("ASTRA row must be a JSON object or delimited dict")

    type_code = _normalize_text(_pick_first(row, ("type_approval_code", "typengenehmigung", "tg_nummer", "tg_nr")))
    make = _normalize_text(_pick_first(row, ("make", "marke", "brand")))
    model = _normalize_text(_pick_first(row, ("model", "typ", "modell", "handelsbezeichnung")))
    if not type_code or not make or not model:
        raise AstraValidationError("ASTRA row requires non-empty type_approval_code, make, and model")

    powertrain = _map_powertrain(_pick_first(row, ("powertrain", "treibstoff", "antrieb", "fuel_type")))

    gesamtgewicht = _parse_optional_positive_float(
        _pick_first(row, ("gesamtgewicht_kg", "total_weight_kg", "max_permissible_mass_kg", "gesamtgewicht")),
        "max_permissible_mass_kg",
    )
    leergewicht = _parse_optional_positive_float(
        _pick_first(row, ("leergewicht_kg", "mass_in_running_order_kg", "leergewicht")),
        "mass_in_running_order_kg",
    )
    # Only a distinct explicit unladen column populates own_weight_kg (Eigengewicht).
    eigengewicht = _parse_optional_positive_float(
        _pick_first(row, ("eigengewicht_kg", "unladen_weight_kg", "own_weight_kg", "eigengewicht")),
        "own_weight_kg",
    )

    if gesamtgewicht is not None and leergewicht is not None and gesamtgewicht < leergewicht:
        raise AstraValidationError(
            f"Inverted mass in ASTRA {type_code}: max_permissible_mass_kg ({gesamtgewicht}) < mass_in_running_order_kg ({leergewicht})"
        )
    if gesamtgewicht is not None and eigengewicht is not None and gesamtgewicht < eigengewicht:
        raise AstraValidationError(
            f"Inverted mass in ASTRA {type_code}: max_permissible_mass_kg ({gesamtgewicht}) < own_weight_kg ({eigengewicht})"
        )

    peak_kw = _parse_optional_positive_float(
        _pick_first(row, ("leistung_kw", "power_kw", "peak_power_kw")),
        "power_kw",
    )
    comb_kw = _parse_optional_positive_float(
        _pick_first(row, ("combustion_power_kw", "verbrennungsmotor_kw")),
        "combustion_power_kw",
    )
    cont_kw = _parse_optional_positive_float(
        _pick_first(row, ("dauerleistung_kw", "continuous_power_kw", "electric_continuous_power_kw")),
        "continuous_power_kw",
    )

    if powertrain == "bev" and comb_kw is not None:
        raise AstraValidationError(f"BEV record {type_code} must not define combustion power")
    if powertrain in ("ice_petrol", "ice_diesel") and comb_kw is None:
        comb_kw = peak_kw

    co2_wltp = _parse_optional_non_negative_float(
        _pick_first(row, ("co2_wltp_g_km", "co2_wltp_gpkm", "co2_g_km", "co2")),
        "co2_wltp_gpkm",
    )
    displacement_cc = _parse_optional_positive_float(
        _pick_first(row, ("hubraum_cm3", "displacement_cc", "engine_displacement_cc")),
        "engine_displacement_cc",
    )
    variant_detail = _normalize_text(_pick_first(row, ("version", "variant_name", "fahrzeugart"))) or None
    vehicle_class = _normalize_text(_pick_first(row, ("fahrzeugklasse", "vehicle_class"))) or "M1"
    model_year_raw = _pick_first(row, ("model_year", "jahrgang", "model_year_from"))
    model_year: int | None = None
    if model_year_raw is not None and _normalize_text(model_year_raw).lower() not in _NULL_TOKENS:
        try:
            model_year = int(str(model_year_raw).strip())
        except ValueError as exc:
            raise AstraValidationError(f"Invalid model_year: {model_year_raw!r}") from exc

    performance: dict[str, Any] = {
        "power_w": int(round(peak_kw * 1000)) if peak_kw is not None else None,
        "combustion_engine_power_w": int(round(comb_kw * 1000)) if comb_kw is not None else None,
        "electric_motor_continuous_power_w": int(round(cont_kw * 1000)) if cont_kw is not None else None,
    }
    if displacement_cc is not None:
        performance["displacement_cc"] = int(round(displacement_cc))

    emissions: dict[str, Any] = {"co2_wltp_gpkm": co2_wltp}
    if powertrain == "phev" and co2_wltp is not None:
        emissions["co2_wltp_weighted_combined_gpkm"] = co2_wltp

    variant_id = f"astra-{_slug(type_code)}-{_slug(make)}-{_slug(model)}"
    source_entry: dict[str, Any] = {
        "source_id": ASTRA_SOURCE_ID,
        "source_url": ASTRA_SOURCE_URL,
        "license": ASTRA_LICENSE,
        "record_id": type_code,
        "type_approval_code": type_code,
        "payload_sha256": payload_sha256,
    }
    if retrieval_date:
        source_entry["retrieval_date"] = retrieval_date

    return {
        "schema_version": SCHEMA_VERSION,
        "variant_id": variant_id,
        "status": "proposed",
        "tco_ready": False,
        "identity": {
            "make": make,
            "model": model,
            "variant_name": variant_detail,
            "powertrain": powertrain,
            "model_year_from": model_year,
            "vehicle_class": vehicle_class,
            "type_approval_code": type_code,
        },
        "dimensions": {
            "own_weight_kg": eigengewicht,
            "max_permissible_mass_kg": gesamtgewicht,
            "mass_in_running_order_kg": leergewicht,
        },
        "performance": performance,
        "emissions": emissions,
        "provenance": {
            "confidence": "official",
            "reviewed_by": None,
            "sources": [source_entry],
        },
    }


def _read_bounded_bytes(path: Path) -> bytes:
    resolved = guard_safe_path(path, is_output=False)
    if not resolved.is_file():
        raise AstraValidationError(f"ASTRA input file not found: {path}")
    raw = resolved.read_bytes()
    if len(raw) > MAX_FILE_BYTES:
        raise AstraValidationError(f"ASTRA input exceeds MAX_FILE_BYTES ({MAX_FILE_BYTES})")
    if not raw.strip():
        raise AstraValidationError(f"ASTRA input file is empty: {path}")
    return raw


def _parse_raw_rows(text: str, suffix: str) -> list[dict[str, Any]]:
    stripped = text.lstrip()
    if suffix == ".json" or stripped.startswith("["):
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError as exc:
            raise AstraValidationError(f"Malformed JSON in ASTRA file: {exc}") from exc
        if not isinstance(parsed, list):
            raise AstraValidationError("ASTRA JSON payload must be a list of records")
        return parsed

    if suffix in (".ndjson", ".jsonl"):
        rows: list[dict[str, Any]] = []
        for idx, line in enumerate(text.splitlines(), start=1):
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as exc:
                raise AstraValidationError(f"Malformed NDJSON line {idx}: {exc}") from exc
            if not isinstance(obj, dict):
                raise AstraValidationError(f"NDJSON line {idx} must be an object")
            rows.append(obj)
        return rows

    sample = text.splitlines()[0]
    delimiter = "\t" if "\t" in sample else (";" if ";" in sample else ",")
    reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)
    if not reader.fieldnames:
        raise AstraValidationError("ASTRA delimited file missing header row")
    return [dict(row) for row in reader]


def parse_astra_targa_file(path: Path, *, retrieval_date: str | None = None) -> dict[str, Any]:
    """Parse a staged ASTRA IVZ TARGA file into schema-compliant candidate variants."""
    raw = _read_bounded_bytes(path)
    payload_sha256 = hashlib.sha256(raw).hexdigest()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise AstraValidationError(f"ASTRA input is not valid UTF-8: {exc}") from exc

    raw_rows = _parse_raw_rows(text, path.suffix.lower())
    if len(raw_rows) > MAX_RECORDS:
        raise AstraValidationError(f"ASTRA record count {len(raw_rows)} exceeds MAX_RECORDS ({MAX_RECORDS})")
    if not raw_rows:
        raise AstraValidationError("ASTRA file yielded zero rows")

    records = [
        normalize_astra_row(row, payload_sha256=payload_sha256, retrieval_date=retrieval_date)
        for row in raw_rows
    ]
    records.sort(key=lambda r: r["variant_id"])
    return {
        "source_id": ASTRA_SOURCE_ID,
        "license": ASTRA_LICENSE,
        "input_sha256": payload_sha256,
        "record_count": len(records),
        "records": records,
    }


def _records_match(eea: dict[str, Any], astra: dict[str, Any]) -> bool:
    eea_id = eea.get("identity") or {}
    as_id = astra.get("identity") or {}
    if _normalize_key(eea_id.get("make")) != _normalize_key(as_id.get("make")):
        return False
    if _normalize_key(eea_id.get("powertrain")) != _normalize_key(as_id.get("powertrain")):
        return False

    eea_model = _normalize_key(eea_id.get("model"))
    as_model = _normalize_key(as_id.get("model"))
    if not eea_model or not as_model:
        return False
    if eea_model != as_model and eea_model not in as_model and as_model not in eea_model:
        return False

    eea_tg = _normalize_key(eea_id.get("type_approval_code"))
    as_tg = _normalize_key(as_id.get("type_approval_code"))
    if eea_tg and as_tg:
        return eea_tg == as_tg

    eea_pw = (eea.get("performance") or {}).get("power_w") or (eea.get("performance") or {}).get("combustion_engine_power_w")
    as_pw = (astra.get("performance") or {}).get("power_w") or (astra.get("performance") or {}).get("combustion_engine_power_w")
    if eea_pw is not None and as_pw is not None and abs(float(eea_pw) - float(as_pw)) > 1000.0:
        return False

    eea_co2 = (eea.get("emissions") or {}).get("co2_wltp_gpkm")
    as_co2 = (astra.get("emissions") or {}).get("co2_wltp_gpkm")
    if eea_co2 is not None and as_co2 is not None and abs(float(eea_co2) - float(as_co2)) > 2.0:
        return False
    return True


def enrich_eea_candidates_with_astra(
    eea_candidates: list[dict[str, Any]],
    astra_records: list[dict[str, Any]],
) -> dict[str, Any]:
    """Return non-mutating enriched copies plus deterministic conflict/ambiguity audit counts."""
    enriched: list[dict[str, Any]] = []
    stats = {"matched": 0, "unmatched": 0, "conflicts": 0, "ambiguous": 0}
    conflict_details: list[dict[str, Any]] = []

    for candidate in eea_candidates:
        copy = deepcopy(candidate)
        matches = [a for a in astra_records if _records_match(copy, a)]
        if not matches:
            stats["unmatched"] += 1
            enriched.append(copy)
            continue

        distinct_max = sorted({
            float(m["dimensions"]["max_permissible_mass_kg"])
            for m in matches
            if (m.get("dimensions") or {}).get("max_permissible_mass_kg") is not None
        })
        distinct_own = sorted({
            float(m["dimensions"]["own_weight_kg"])
            for m in matches
            if (m.get("dimensions") or {}).get("own_weight_kg") is not None
        })

        if len(distinct_max) > 1 and (max(distinct_max) - min(distinct_max)) > CONFLICT_MASS_TOLERANCE_KG:
            stats["conflicts"] += 1
            conflict_details.append({
                "variant_id": copy.get("variant_id"),
                "code": "STATUTORY_MASS_CONFLICT",
                "candidate_max_permissible_masses_kg": distinct_max,
            })
            enriched.append(copy)
            continue

        if len(matches) > 1 and (len(distinct_max) > 1 or len(distinct_own) > 1):
            stats["ambiguous"] += 1
            conflict_details.append({
                "variant_id": copy.get("variant_id"),
                "code": "AMBIGUOUS_ASTRA_MATCH",
                "matched_variant_ids": [m.get("variant_id") for m in matches],
            })
            enriched.append(copy)
            continue

        winner = matches[0]
        dims = copy.setdefault("dimensions", {})
        winner_dims = winner.get("dimensions") or {}
        if dims.get("max_permissible_mass_kg") is None and winner_dims.get("max_permissible_mass_kg") is not None:
            dims["max_permissible_mass_kg"] = winner_dims["max_permissible_mass_kg"]
        if dims.get("own_weight_kg") is None and winner_dims.get("own_weight_kg") is not None:
            dims["own_weight_kg"] = winner_dims["own_weight_kg"]

        prov = copy.setdefault("provenance", {"confidence": "official", "sources": []})
        prov.setdefault("sources", []).extend((winner.get("provenance") or {}).get("sources") or [])
        stats["matched"] += 1
        enriched.append(copy)

    return {
        "stats": stats,
        "conflicts": conflict_details,
        "records": enriched,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="Local staged ASTRA TARGA JSON/CSV file")
    parser.add_argument("--out", type=Path, required=True, help="Safe research output JSON path")
    parser.add_argument("--retrieval-date", default=None, help="ISO YYYY-MM-DD capture date of local export")
    parser.add_argument("--eea-candidates", type=Path, default=None, help="Optional EEA candidate JSON list to enrich")
    args = parser.parse_args(argv)

    out_path = guard_safe_path(args.out, is_output=True)
    parsed = parse_astra_targa_file(args.input, retrieval_date=args.retrieval_date)
    if args.eea_candidates is not None:
        raw_eea = json.loads(_read_bounded_bytes(args.eea_candidates).decode("utf-8"))
        if not isinstance(raw_eea, list):
            raise AstraValidationError("--eea-candidates must contain a JSON array")
        payload: dict[str, Any] = {
            "astra_summary": {k: v for k, v in parsed.items() if k != "records"},
            "enrichment": enrich_eea_candidates_with_astra(raw_eea, parsed["records"]),
        }
    else:
        payload = parsed

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
