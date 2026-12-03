"""Offline multi-source vehicle specification cross-check and reconciliation engine.

Compares locally staged normalized records from EEA, ASTRA TARGA, ADEME Car
Labelling, and UK VCA Car Fuel Data on canonical identity tuples without making
network calls or writing to ``catalog/`` or ``staging/``.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import re
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
MAX_FILE_BYTES = 20 * 1024 * 1024
MAX_RECORDS = 50_000
NULL_TOKENS = frozenset({"", "-", "--", "n/a", "na", "null", "none", "nc", "unknown"})

DEFAULT_CO2_TOLERANCE_GKM = 3.0
DEFAULT_POWER_TOLERANCE_KW = 2.0
DEFAULT_MASS_TOLERANCE_KG = 25.0


class OfflineAdapterError(ValueError):
    """Fail-closed error for offline vehicle source parsing and cross-checking."""


def normalize_text(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "").strip())


def normalize_key(value: Any) -> str:
    return re.sub(r"[^a-z0-9]+", " ", normalize_text(value).lower()).strip()


def slugify(value: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return cleaned or "unknown"


def guard_safe_path(path: Path, *, is_output: bool = False, root: Path = ROOT) -> Path:
    """Block symlinks and prevent writes inside protected catalog/ or staging/ directories."""
    if path.exists() and path.is_symlink():
        raise OfflineAdapterError(f"Refusing symlink path: {path}")
    resolved = path.resolve()
    if is_output:
        for protected in ("catalog", "staging"):
            base = (root / protected).resolve()
            if resolved == base or base in resolved.parents:
                raise OfflineAdapterError(f"Refusing write inside protected directory: {protected}/")
    return resolved


def read_bounded_utf8(path: Path) -> tuple[str, str]:
    """Read local file up to MAX_FILE_BYTES and return (utf8_text, sha256_hex)."""
    resolved = guard_safe_path(path, is_output=False)
    if not resolved.is_file():
        raise OfflineAdapterError(f"Input file not found: {path}")
    raw = resolved.read_bytes()
    if len(raw) > MAX_FILE_BYTES:
        raise OfflineAdapterError(f"Input file exceeds MAX_FILE_BYTES ({MAX_FILE_BYTES})")
    if not raw.strip():
        raise OfflineAdapterError(f"Input file is empty: {path}")
    sha256 = hashlib.sha256(raw).hexdigest()
    try:
        return raw.decode("utf-8-sig"), sha256
    except UnicodeDecodeError as exc:
        raise OfflineAdapterError(f"Input is not valid UTF-8: {exc}") from exc


def parse_delimited_or_json(text: str, suffix: str) -> list[dict[str, Any]]:
    """Parse JSON list, NDJSON, or comma/semicolon/tab delimited CSV text cleanly."""
    stripped = text.lstrip()
    if suffix == ".json" or stripped.startswith("["):
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError as exc:
            raise OfflineAdapterError(f"Malformed JSON payload: {exc}") from exc
        if not isinstance(parsed, list):
            raise OfflineAdapterError("JSON payload must be an array of records")
        return parsed

    lines = text.splitlines()
    if not lines:
        raise OfflineAdapterError("Empty delimited payload")
    header = lines[0]
    delimiter = "\t" if "\t" in header else (";" if ";" in header else ",")
    reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)
    if not reader.fieldnames:
        raise OfflineAdapterError("Delimited file missing header row")
    rows = [dict(row) for row in reader]
    if len(rows) > MAX_RECORDS:
        raise OfflineAdapterError(f"Record count {len(rows)} exceeds MAX_RECORDS ({MAX_RECORDS})")
    if not rows:
        raise OfflineAdapterError("Input yielded zero rows")
    return rows


def parse_optional_float(raw: Any, field_name: str, *, allow_zero: bool = True) -> float | None:
    if raw is None or isinstance(raw, bool):
        return None
    text = normalize_text(raw)
    if text.lower() in NULL_TOKENS:
        return None
    normalized = text.replace(" ", "")
    if "," in normalized and "." not in normalized:
        normalized = normalized.replace(",", ".")
    try:
        value = float(normalized)
    except ValueError as exc:
        raise OfflineAdapterError(f"Invalid number for {field_name}: {raw!r}") from exc
    if not math.isfinite(value) or value < 0.0 or (not allow_zero and value == 0.0):
        raise OfflineAdapterError(f"Invalid range/non-finite value for {field_name}: {raw!r}")
    return round(value, 3)


def pick_first(row: dict[str, Any], aliases: tuple[str, ...]) -> Any:
    lowered = {str(k).strip().lower(): v for k, v in row.items()}
    for alias in aliases:
        if alias in row and row[alias] is not None and normalize_text(row[alias]) != "":
            return row[alias]
        low = alias.lower()
        if low in lowered and lowered[low] is not None and normalize_text(lowered[low]) != "":
            return lowered[low]
    return None


def _source_label(record: dict[str, Any]) -> str:
    sources = (record.get("provenance") or {}).get("sources") or []
    if sources and isinstance(sources[0], dict):
        return str(sources[0].get("source_id") or "unknown")
    return "unknown"


def _power_kw(record: dict[str, Any]) -> float | None:
    perf = record.get("performance") or {}
    pw = perf.get("power_w") or perf.get("combustion_engine_power_w")
    return None if pw is None else round(float(pw) / 1000.0, 2)


def _canonical_group_key(record: dict[str, Any]) -> str:
    ident = record.get("identity") or {}
    make = normalize_key(ident.get("make"))
    model = normalize_key(ident.get("model"))
    powertrain = normalize_text(ident.get("powertrain")).lower()
    kw = _power_kw(record)
    kw_bucket = f"{int(round(kw / 5.0) * 5)}kw" if kw is not None else "unk_kw"
    return f"{make}|{model}|{powertrain}|{kw_bucket}"


def _evaluate_group(
    group_key: str,
    records: list[dict[str, Any]],
    *,
    co2_tolerance_gkm: float,
    power_tolerance_kw: float,
    mass_tolerance_kg: float,
) -> dict[str, Any]:
    sources_present = sorted({_source_label(r) for r in records})
    if len(sources_present) < 2:
        return {
            "group_key": group_key,
            "verdict": "MISSING_CORROBORATION",
            "sources": sources_present,
            "record_count": len(records),
            "findings": ["Fewer than two independent sources available for comparison"],
        }

    findings: list[str] = []
    co2_vals = [
        float((r.get("emissions") or {})["co2_wltp_gpkm"])
        for r in records
        if (r.get("emissions") or {}).get("co2_wltp_gpkm") is not None
    ]
    power_vals = [p for p in (_power_kw(r) for r in records) if p is not None]
    mro_vals = [
        float((r.get("dimensions") or {})["mass_in_running_order_kg"])
        for r in records
        if (r.get("dimensions") or {}).get("mass_in_running_order_kg") is not None
    ]

    verdict = "AGREED"
    if len(power_vals) >= 2 and (max(power_vals) - min(power_vals)) > power_tolerance_kw:
        verdict = "POWER_MISMATCH"
        findings.append(f"Power spread {min(power_vals)}..{max(power_vals)} kW exceeds {power_tolerance_kw} kW")
    if len(co2_vals) >= 2 and (max(co2_vals) - min(co2_vals)) > co2_tolerance_gkm:
        if verdict == "AGREED":
            verdict = "CO2_DELTA_EXCEEDS_TOLERANCE"
        findings.append(f"WLTP CO2 spread {min(co2_vals)}..{max(co2_vals)} g/km exceeds {co2_tolerance_gkm} g/km")
    if len(mro_vals) >= 2 and (max(mro_vals) - min(mro_vals)) > mass_tolerance_kg:
        if verdict == "AGREED":
            verdict = "RUNNING_ORDER_MASS_MISMATCH"
        findings.append(f"Running-order mass spread {min(mro_vals)}..{max(mro_vals)} kg exceeds {mass_tolerance_kg} kg")

    return {
        "group_key": group_key,
        "verdict": verdict,
        "sources": sources_present,
        "record_count": len(records),
        "co2_range_gpkm": [min(co2_vals), max(co2_vals)] if co2_vals else None,
        "power_range_kw": [min(power_vals), max(power_vals)] if power_vals else None,
        "running_order_mass_range_kg": [min(mro_vals), max(mro_vals)] if mro_vals else None,
        "findings": findings,
    }


def reconcile_multi_source_candidates(
    candidate_sets: list[list[dict[str, Any]]],
    *,
    co2_tolerance_gkm: float = DEFAULT_CO2_TOLERANCE_GKM,
    power_tolerance_kw: float = DEFAULT_POWER_TOLERANCE_KW,
    mass_tolerance_kg: float = DEFAULT_MASS_TOLERANCE_KG,
) -> dict[str, Any]:
    """Deterministically cross-check candidate variants from multiple vehicle data sources."""
    grouped: dict[str, list[dict[str, Any]]] = {}
    for batch in candidate_sets:
        for rec in batch:
            grouped.setdefault(_canonical_group_key(rec), []).append(rec)

    comparisons = [
        _evaluate_group(
            key,
            grouped[key],
            co2_tolerance_gkm=co2_tolerance_gkm,
            power_tolerance_kw=power_tolerance_kw,
            mass_tolerance_kg=mass_tolerance_kg,
        )
        for key in sorted(grouped)
    ]

    verdict_counts: dict[str, int] = {}
    for row in comparisons:
        verdict_counts[row["verdict"]] = verdict_counts.get(row["verdict"], 0) + 1

    body = {
        "tolerances": {
            "co2_tolerance_gkm": co2_tolerance_gkm,
            "power_tolerance_kw": power_tolerance_kw,
            "mass_tolerance_kg": mass_tolerance_kg,
        },
        "group_count": len(comparisons),
        "verdict_counts": verdict_counts,
        "comparisons": comparisons,
    }
    canonical = json.dumps(body, sort_keys=True, ensure_ascii=False).encode("utf-8")
    body["report_sha256"] = hashlib.sha256(canonical).hexdigest()
    return body


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, nargs="+", required=True, help="Normalized JSON output files to compare")
    parser.add_argument("--out", type=Path, required=True, help="Safe report output path")
    args = parser.parse_args(argv)

    out_path = guard_safe_path(args.out, is_output=True)
    batches: list[list[dict[str, Any]]] = []
    for src_path in args.inputs:
        text, _ = read_bounded_utf8(src_path)
        loaded = json.loads(text)
        records = loaded["records"] if isinstance(loaded, dict) and isinstance(loaded.get("records"), list) else loaded
        if not isinstance(records, list):
            raise OfflineAdapterError(f"Expected candidate record list in {src_path}")
        batches.append(records)

    report = reconcile_multi_source_candidates(batches)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
