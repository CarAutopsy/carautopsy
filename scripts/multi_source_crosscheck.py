"""Offline multi-source vehicle specification cross-check and reconciliation engine.

Compares locally staged normalized records from EEA, ASTRA TARGA, ADEME Car
Labelling, and UK VCA Car Fuel Data using the shared ``catalog_quality``
canonical identity contract and per-field independent corroboration rules.

Audit & safety invariants:
- Genuine ``MAX_FILE_BYTES + 1`` bounded reads on regular non-symlink files.
- Rejects duplicate JSON keys, duplicate CSV headers, conflicting alias columns,
  non-finite/negative tolerances, and output overwrite.
- Uses ``catalog_quality.normalize_identity`` + powertrain + measurement_cycle +
  market scope (never coarse 5 kW buckets).
- Requires ``>= 2`` independently evidenced sources *per comparable field*
  before marking a field ``CORROBORATED`` or the group ``AGREED``.
- Detects intra-source duplicates with conflicting metrics (``INTRA_SOURCE_CONFLICT``).
- Preserves strict ``GB`` vs ``AT``/``DE`` pricing isolation.
"""
from __future__ import annotations

import argparse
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
from urllib.parse import urlsplit, urlunsplit

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import catalog_quality  # noqa: E402

MAX_FILE_BYTES = 20 * 1024 * 1024
MAX_RECORDS = 50_000
NULL_TOKENS = frozenset({"", "-", "--", "n/a", "na", "null", "none", "nc", "unknown"})
EU_WLTP_COMPATIBLE_MARKETS = frozenset({"EU", "AT", "DE", "CH", "FR", "GB"})
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")

DEFAULT_CO2_TOLERANCE_GKM = 3.0
DEFAULT_POWER_TOLERANCE_KW = 2.0
DEFAULT_MASS_TOLERANCE_KG = 25.0


class OfflineAdapterError(ValueError):
    """Sanitized fail-closed error for offline adapters and cross-checks."""


def normalize_text(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value if value is not None else "").strip())


def slugify(value: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return cleaned or "unknown"


def guard_safe_path(
    path: Path,
    *,
    is_output: bool = False,
    allow_existing_output: bool = False,
    root: Path = ROOT,
) -> Path:
    """Block symlinks, output overwrite, and writes inside catalog/ or staging/."""
    if path.exists():
        st = path.lstat()
        if stat.S_ISLNK(st.st_mode):
            raise OfflineAdapterError("Refusing symlink path")
        if is_output and not allow_existing_output:
            raise OfflineAdapterError("Refusing to overwrite existing output path")
    resolved = path.resolve()
    if is_output:
        for protected in ("catalog", "staging"):
            base = (root / protected).resolve()
            if resolved == base or base in resolved.parents:
                raise OfflineAdapterError(f"Refusing write inside protected directory '{protected}/'")
    return resolved


def no_duplicate_json_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    obj: dict[str, Any] = {}
    for key, val in pairs:
        if key in obj:
            raise OfflineAdapterError("Duplicate JSON object key detected")
        obj[key] = val
    return obj


def read_bounded_utf8(path: Path) -> tuple[str, str]:
    """Perform a genuine MAX_FILE_BYTES + 1 bounded read on a regular non-symlink file."""
    guard_safe_path(path, is_output=False)
    if not path.exists():
        raise OfflineAdapterError("Input file does not exist")
    st_link = path.lstat()
    if stat.S_ISLNK(st_link.st_mode) or not stat.S_ISREG(st_link.st_mode):
        raise OfflineAdapterError("Input path must be a regular non-symlink file")
    with path.open("rb") as fh:
        st_fd = os.fstat(fh.fileno())
        if not stat.S_ISREG(st_fd.st_mode):
            raise OfflineAdapterError("Input descriptor is not a regular file")
        raw = fh.read(MAX_FILE_BYTES + 1)
    if len(raw) > MAX_FILE_BYTES:
        raise OfflineAdapterError("Input file exceeds MAX_FILE_BYTES bound")
    if not raw.strip():
        raise OfflineAdapterError("Input file is empty")
    sha256 = hashlib.sha256(raw).hexdigest()
    try:
        return raw.decode("utf-8-sig"), sha256
    except UnicodeDecodeError as exc:
        raise OfflineAdapterError("Input is not valid UTF-8") from exc


def parse_delimited_or_json(text: str, suffix: str) -> list[dict[str, Any]]:
    """Parse JSON list or CSV/TSV strictly, rejecting duplicate keys and duplicate headers."""
    stripped = text.lstrip()
    if suffix == ".json" or stripped.startswith("["):
        try:
            parsed = json.loads(text, object_pairs_hook=no_duplicate_json_pairs)
        except OfflineAdapterError:
            raise
        except json.JSONDecodeError as exc:
            raise OfflineAdapterError("Malformed JSON payload") from exc
        if not isinstance(parsed, list):
            raise OfflineAdapterError("JSON payload must be a list of records")
        if len(parsed) > MAX_RECORDS:
            raise OfflineAdapterError("Record count exceeds MAX_RECORDS bound")
        if not parsed:
            raise OfflineAdapterError("Input yielded zero records")
        return parsed

    lines = text.splitlines()
    if not lines:
        raise OfflineAdapterError("Empty delimited payload")
    header = lines[0]
    delimiter = "\t" if "\t" in header else (";" if ";" in header else ",")
    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    try:
        raw_headers = next(reader)
    except StopIteration as exc:
        raise OfflineAdapterError("Delimited file missing header row") from exc

    headers = [h.strip() for h in raw_headers]
    seen_headers: set[str] = set()
    for h in headers:
        low = h.lower()
        if not low:
            raise OfflineAdapterError("Delimited file contains empty column header")
        if low in seen_headers:
            raise OfflineAdapterError("Duplicate column header detected")
        seen_headers.add(low)

    rows: list[dict[str, Any]] = []
    for row_num, values in enumerate(reader, start=2):
        if not any(v.strip() for v in values):
            continue
        if len(values) != len(headers):
            raise OfflineAdapterError(f"Column count mismatch at row {row_num}")
        rows.append(dict(zip(headers, values, strict=True)))
        if len(rows) > MAX_RECORDS:
            raise OfflineAdapterError("Record count exceeds MAX_RECORDS bound")
    if not rows:
        raise OfflineAdapterError("Input yielded zero rows")
    return rows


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
            if 100.0 <= grouped <= 10000.0:
                return grouped
            if 100.0 <= decimal <= 10000.0:
                return decimal
            return grouped
        return float(normalized.replace(",", "."))
    return float(normalized)


def parse_optional_float(raw: Any, field_name: str, *, allow_zero: bool = True) -> float | None:
    if raw is None or isinstance(raw, bool):
        return None
    is_mass = field_name.startswith("mass") or field_name in ("mass_in_running_order_kg", "mass_in_running_order_max_kg")
    if isinstance(raw, (int, float)):
        value = float(raw)
    else:
        text = normalize_text(raw)
        if text.lower() in NULL_TOKENS:
            return None
        try:
            if is_mass:
                value = _mass_text_to_float(text)
            else:
                value = float(_normalize_numeric_text(text, allow_grouping=False))
        except ValueError as exc:
            raise OfflineAdapterError(f"Invalid numeric value for field '{field_name}'") from exc
    if not math.isfinite(value) or value < 0.0 or (not allow_zero and value == 0.0):
        raise OfflineAdapterError(f"Invalid range or non-finite value for field '{field_name}'")
    if is_mass:
        if value != 0.0 and not (100.0 <= value <= 10000.0):
            raise OfflineAdapterError(f"Implausible M1 mass value for field '{field_name}'")
    return round(value, 3)


def pick_unique(row: dict[str, Any], aliases: tuple[str, ...], field_name: str) -> Any:
    wanted = {alias.strip().lower() for alias in aliases}
    found: list[Any] = []
    # Match every raw key case- and whitespace-insensitively so that JSON
    # objects containing both "marque" and "MARQUE" are conflicts, not silent
    # last-key-wins overwrites.
    for key, val in row.items():
        if str(key).strip().lower() not in wanted:
            continue
        if val is not None and normalize_text(val) != "":
            found.append(val)
    if len(found) > 1:
        raise OfflineAdapterError(f"Conflicting alias columns supplied for field '{field_name}'")
    return found[0] if found else None


def reject_unverified_binding_promotion(verified_binding: Any) -> None:
    """Reuse catalog_quality trust gate to forbid self-attested official provenance offline."""
    if verified_binding is not None:
        if catalog_quality.GATES.get("VERIFIED_RETRIEVAL_AVAILABLE") is not True:
            raise OfflineAdapterError(
                "Verified official provenance rejected while VERIFIED_RETRIEVAL_AVAILABLE is False"
            )
        raise OfflineAdapterError("Caller-supplied verified_binding cannot assert official provenance offline")


def _validate_tolerance(value: float, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)) or float(value) < 0.0:
        raise OfflineAdapterError(f"Invalid tolerance '{name}': must be finite and >= 0")
    return float(value)


def _valid_evidenced_source(record: dict[str, Any]) -> tuple[str, str] | None:
    if catalog_quality.GATES.get("VERIFIED_RETRIEVAL_AVAILABLE") is not True:
        return None
    prov = record.get("provenance")
    if not isinstance(prov, dict):
        return None
    if prov.get("confidence") not in ("official", "high"):
        return None
    reviewed_by = prov.get("reviewed_by")
    if not isinstance(reviewed_by, str) or not reviewed_by.strip():
        return None
    if prov.get("evidence_class") != "VERIFIED_OFFICIAL_SOURCE":
        return None
    sources = prov.get("sources") or []
    if not isinstance(sources, list) or not sources:
        return None
    src = sources[0]
    if not isinstance(src, dict):
        return None
    if src.get("license_verified") is not True or src.get("evidence_class") != "VERIFIED_OFFICIAL_SOURCE":
        return None
    source_id = normalize_text(src.get("source_id"))
    url = normalize_text(src.get("url") or src.get("source_url"))
    sha = normalize_text(src.get("payload_sha256")).lower()
    try:
        parsed = urlsplit(url)
        hostname = parsed.hostname
    except ValueError:
        return None
    if not source_id or parsed.scheme != "https" or not hostname or not _SHA256_RE.match(sha):
        return None
    # Fragments do not change the retrieved resource.
    return urlunsplit((parsed.scheme, parsed.netloc, parsed.path, parsed.query, "")), sha


def _power_kw(record: dict[str, Any]) -> float | None:
    perf = record.get("performance") or {}
    pw = perf.get("power_w") or perf.get("combustion_engine_power_w")
    if pw is None or isinstance(pw, bool):
        return None
    try:
        val = float(pw)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(val) or val < 0:
        return None
    return val / 1000.0


def _group_identity(record: dict[str, Any]) -> tuple[str, str | None]:
    norm = catalog_quality.normalize_identity(record, str(record.get("variant_id") or ""))
    req = ("make_slug", "model_slug", "variant_slug", "model_year_from", "powertrain")
    if any(norm[k] is None for k in req):
        return f"unresolved|{record.get('variant_id') or 'unknown'}", "UNRESOLVED_IDENTITY"

    cycle = normalize_text(record.get("measurement_cycle")).upper()
    if cycle != "WLTP":
        return f"cycle|{norm['canonical_key']}|{norm['powertrain']}|{cycle or 'MISSING'}", "INCOMPATIBLE_CYCLE_OR_MARKET"

    market = normalize_text(record.get("market")).upper()
    if not market or market not in EU_WLTP_COMPATIBLE_MARKETS:
        return f"market|{norm['canonical_key']}|{norm['powertrain']}|{market or 'MISSING'}", "INCOMPATIBLE_CYCLE_OR_MARKET"

    return f"{norm['canonical_key']}|{norm['powertrain']}|{cycle}|{market}", None


def _check_field_corroboration(
    values_by_source: dict[str, list[float]],
    tolerance: float,
    conflict_code: str,
    field_name: str,
) -> tuple[str, dict[str, Any]]:
    # Check intra-source consistency first
    for src_id, vals in sorted(values_by_source.items()):
        if len(vals) > 1 and (max(vals) - min(vals)) > 0.0:
            return "INTRA_SOURCE_CONFLICT", {
                "field": field_name,
                "status": "INTRA_SOURCE_CONFLICT",
                "source_id": src_id,
                "range": [min(vals), max(vals)],
            }

    distinct_sources = sorted(values_by_source)
    if len(distinct_sources) < 2:
        return "MISSING_CORROBORATION", {
            "field": field_name,
            "status": "MISSING_CORROBORATION",
            "supporting_sources": distinct_sources,
        }

    all_vals = [vals[0] for vals in values_by_source.values()]
    spread = max(all_vals) - min(all_vals)
    if spread > tolerance:
        return conflict_code, {
            "field": field_name,
            "status": conflict_code,
            "supporting_sources": distinct_sources,
            "range": [min(all_vals), max(all_vals)],
            "tolerance": tolerance,
        }
    return "CORROBORATED", {
        "field": field_name,
        "status": "CORROBORATED",
        "supporting_sources": distinct_sources,
        "range": [min(all_vals), max(all_vals)],
    }


def _evaluate_group(
    group_key: str,
    records: list[dict[str, Any]],
    forced_status: str | None,
    *,
    co2_tolerance_gkm: float,
    power_tolerance_kw: float,
    mass_tolerance_kg: float,
) -> dict[str, Any]:
    if forced_status is not None:
        return {
            "group_key": group_key,
            "verdict": forced_status,
            "evidenced_sources": [],
            "record_count": len(records),
            "field_results": {},
            "findings": [forced_status],
        }

    sources = [_valid_evidenced_source(record) for record in records]
    url_by_sha: dict[str, str] = {}
    aliases: dict[str, str] = {}

    def canonical_source(url: str) -> str:
        while url in aliases:
            url = aliases[url]
        return url

    # Records that share a URL or payload belong to the same evidence source.
    valid_sources = {source for source in sources if source is not None}
    for url, sha in sorted(valid_sources):
        first_url = canonical_source(url_by_sha.setdefault(sha, url))
        current_url = canonical_source(url)
        if first_url != current_url:
            representative, alias = sorted((first_url, current_url))
            aliases[alias] = representative
    evidenced_sources = sorted({canonical_source(url) for url, _ in valid_sources})

    if None in sources:
        reason = (
            "Verified retrieval disabled (VERIFIED_RETRIEVAL_AVAILABLE=False); self-attested provenance rejected"
            if catalog_quality.GATES.get("VERIFIED_RETRIEVAL_AVAILABLE") is not True
            else "One or more records lack verified reviewer, official evidence_class, HTTPS URL, or SHA-256 digest"
        )
        return {
            "group_key": group_key,
            "verdict": "UNVERIFIED_SOURCE_PROVENANCE",
            "evidenced_sources": evidenced_sources,
            "record_count": len(records),
            "field_results": {},
            "findings": [reason],
        }

    field_collectors: dict[str, dict[str, list[float]]] = {
        "co2_wltp_gpkm": {},
        "power_kw": {},
        "mass_in_running_order_kg": {},
    }
    for rec, source in zip(records, sources):
        assert source is not None
        src_id = canonical_source(source[0])
        co2 = (rec.get("emissions") or {}).get("co2_wltp_gpkm")
        if isinstance(co2, (int, float)) and not isinstance(co2, bool) and math.isfinite(float(co2)) and float(co2) >= 0.0:
            field_collectors["co2_wltp_gpkm"].setdefault(src_id, []).append(float(co2))
        pw = _power_kw(rec)
        if pw is not None:
            field_collectors["power_kw"].setdefault(src_id, []).append(pw)
        mro = (rec.get("dimensions") or {}).get("mass_in_running_order_kg")
        if isinstance(mro, (int, float)) and not isinstance(mro, bool) and math.isfinite(float(mro)) and float(mro) >= 0.0:
            field_collectors["mass_in_running_order_kg"].setdefault(src_id, []).append(float(mro))

    specs = (
        ("power_kw", power_tolerance_kw, "POWER_MISMATCH"),
        ("co2_wltp_gpkm", co2_tolerance_gkm, "CO2_DELTA_EXCEEDS_TOLERANCE"),
        ("mass_in_running_order_kg", mass_tolerance_kg, "RUNNING_ORDER_MASS_MISMATCH"),
    )

    field_results: dict[str, Any] = {}
    conflicts: list[str] = []
    corroborated_count = 0
    for field_name, tol, conflict_code in specs:
        status, detail = _check_field_corroboration(field_collectors[field_name], tol, conflict_code, field_name)
        field_results[field_name] = detail
        if status == "CORROBORATED":
            corroborated_count += 1
        elif status != "MISSING_CORROBORATION":
            conflicts.append(status)

    if conflicts:
        verdict = conflicts[0]
    elif corroborated_count == len(specs):
        verdict = "AGREED"
    elif corroborated_count > 0:
        verdict = "PARTIALLY_CORROBORATED"
    elif len(evidenced_sources) < 2:
        verdict = "MISSING_CORROBORATION"
    else:
        verdict = "UNRESOLVED_NO_CORROBORATED_FIELDS"

    return {
        "group_key": group_key,
        "verdict": verdict,
        "evidenced_sources": evidenced_sources,
        "corroborated_fields": corroborated_count,
        "record_count": len(records),
        "field_results": field_results,
        "findings": conflicts,
    }


def reconcile_multi_source_candidates(
    candidate_sets: list[list[dict[str, Any]]],
    *,
    co2_tolerance_gkm: float = DEFAULT_CO2_TOLERANCE_GKM,
    power_tolerance_kw: float = DEFAULT_POWER_TOLERANCE_KW,
    mass_tolerance_kg: float = DEFAULT_MASS_TOLERANCE_KG,
) -> dict[str, Any]:
    """Cross-check candidates using shared canonical identity and per-field corroboration."""
    co2_tol = _validate_tolerance(co2_tolerance_gkm, "co2_tolerance_gkm")
    power_tol = _validate_tolerance(power_tolerance_kw, "power_tolerance_kw")
    mass_tol = _validate_tolerance(mass_tolerance_kg, "mass_tolerance_kg")

    grouped: dict[str, list[dict[str, Any]]] = {}
    forced: dict[str, str | None] = {}
    for batch in candidate_sets:
        for rec in batch:
            key, forced_status = _group_identity(rec)
            grouped.setdefault(key, []).append(rec)
            forced.setdefault(key, forced_status)

    comparisons = [
        _evaluate_group(
            key,
            grouped[key],
            forced[key],
            co2_tolerance_gkm=co2_tol,
            power_tolerance_kw=power_tol,
            mass_tolerance_kg=mass_tol,
        )
        for key in sorted(grouped)
    ]

    verdict_counts: dict[str, int] = {}
    for row in comparisons:
        verdict_counts[row["verdict"]] = verdict_counts.get(row["verdict"], 0) + 1

    body: dict[str, Any] = {
        "identity_contract": "catalog_quality.normalize_identity+powertrain+cycle+market",
        "tolerances": {
            "co2_tolerance_gkm": co2_tol,
            "power_tolerance_kw": power_tol,
            "mass_tolerance_kg": mass_tol,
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
    parser.add_argument("--out", type=Path, required=True, help="New non-existing safe report output path")
    args = parser.parse_args(argv)

    out_path = guard_safe_path(args.out, is_output=True)
    batches: list[list[dict[str, Any]]] = []
    for src_path in args.inputs:
        text, _ = read_bounded_utf8(src_path)
        loaded = json.loads(text, object_pairs_hook=no_duplicate_json_pairs)
        records = loaded["records"] if isinstance(loaded, dict) and isinstance(loaded.get("records"), list) else loaded
        if not isinstance(records, list):
            raise OfflineAdapterError("Expected candidate record list in input file")
        batches.append(records)

    report = reconcile_multi_source_candidates(batches)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
