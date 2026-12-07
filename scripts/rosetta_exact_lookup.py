"""Deterministic ROSETTA exact national-code lookup module (Wave 2).

Read-only, fail-closed exact lookup of national/EU vehicle identifiers against the
consolidated SQLite database (``data/inventory/carautopsy.db``). This is the Python
counterpart of ``apps/web/ledger-data.mjs``'s ``lookupExactNationalCode`` and matches its
behaviour strictly:

  * exact ``raw_code`` matching only (never substring / prefix / fuzzy),
  * an explicit ``TSN:<code>`` prefix to reach ``DE_KBA_HHN_PARTIAL`` rows (a bare
    3-letter string such as ``BMW`` is rejected, never silently matched to a partial TSN),
  * strict leading-zero preservation for Austrian Natcodes and German HSNs
    (``0603/CKV`` is valid, ``603/CKV`` is rejected for a missing leading zero),
  * strict fail-closed rights gating when ``owner_internal`` is false (a row is only
    exported when it is public-export-allowed, its ``rights_status`` is in the public
    allowlist, and its ``source_scope`` is not ``LOCAL_ONLY``),
  * zero silent candidate truncation (every matching/linked candidate is preserved).

This module never mutates the database: it opens the SQLite file with ``mode=ro``.
"""

from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB_PATH = ROOT / "data/inventory/carautopsy.db"
DEFAULT_INV_PATH = ROOT / "data/inventory/consolidated_vehicle_inventory.json"

# Mirrors ``PUBLIC_EXPORT_RIGHTS_ALLOWLIST`` in ``scripts/consolidate_vehicle_inventory.py``.
# Keep these in lock-step: this is the single authoritative public-rights allowlist.
PUBLIC_EXPORT_RIGHTS_ALLOWLIST = frozenset({
    "CC BY 4.0",
    "CC BY 4.0 (EEA type-approval microdata)",
    "CC0 1.0",
    "DL_DE_BY_2_0",
})

# Identifier systems (mirrors the ``system`` column in ``identifier_observations``).
SYSTEM_AT_NATCODE = "AT_NATCODE"
SYSTEM_CH_TG = "CH_TG"
SYSTEM_DE_HSN_TSN = "DE_HSN_TSN"
SYSTEM_DE_KBA_HHN_PARTIAL = "DE_KBA_HHN_PARTIAL"
SYSTEM_EU_TYPE_APPROVAL_TVV = "EU_TYPE_APPROVAL_TVV"

# Link ``match_status`` taxonomy (from ``configuration_identifier_links``).
MATCH_EXACT_CONFIGURATION = "EXACT_CONFIGURATION"
MATCH_FAMILY_CANDIDATE = "FAMILY_CANDIDATE"
MATCH_AMBIGUOUS = "AMBIGUOUS"
MATCH_UNMATCHED_STAGED = "UNMATCHED_STAGED"
MATCH_NO_MATCH = "NO_MATCH"

# --- Query normalization patterns (order matters: most specific first) -----------

# Explicit partial-KBA lookup: ``TSN:ABK`` (3 alphanumeric chars). Case-insensitive.
_TSN_PREFIX_RE = re.compile(r"^TSN:([A-Za-z0-9]{3})$", re.IGNORECASE)

# Austrian Natcode: exactly six digits, leading zeros preserved verbatim.
_AT_NATCODE_RE = re.compile(r"^\d{6}$")

# German KBA HSN/TSN: ``NNNN/AAA`` — HSN is exactly four digits (leading zeros
# significant), TSN is exactly three alphanumeric characters.
_DE_HSN_TSN_RE = re.compile(r"^(\d{4})/([A-Za-z0-9]{3})$")

# Swiss Typengenehmigung (standard): ``[1-9]LLXXX`` (digit, two letters, three alphanum).
_CH_TG_STD_RE = re.compile(r"^[1-9][A-Za-z]{2}[A-Za-z0-9]{3}$")

# Swiss Typengenehmigung (``AX*`` form): ``LLLNNN`` (three letters, three digits),
# e.g. ``AXK103``.
_CH_TG_AX_RE = re.compile(r"^[A-Za-z]{3}\d{3}$")

# EU WVTA / TVV token: ``eN*...`` (leading ``e`` case-insensitive), e.g. ``e9*2007/46*6537*00``.
_EU_WVTA_RE = re.compile(r"^[eE]\d+\*[^\s]+$")

# SQL wildcard characters that must never reach the query layer as query text.
_WILDCARD_CHARS = ("%", "_", "?")


def clean_str(value: Any) -> str | None:
    """Return a non-empty whitespace-collapsed string, or ``None``."""
    if isinstance(value, str):
        s = re.sub(r"\s+", " ", value.strip())
        return s if s else None
    return None


def is_public_export_allowed(rights_status: Any, source_scope: Any) -> bool:
    """Mirror of ``consolidate_vehicle_inventory.is_public_export_allowed``."""
    if source_scope != "PUBLIC_ONLY":
        return False
    r = clean_str(rights_status)
    return bool(r and r in PUBLIC_EXPORT_RIGHTS_ALLOWLIST)


def _case_variants(token: str) -> list[str]:
    """Return the deduplicated case variants used for an exact ``raw_code`` match.

    Mirrors ``lookupExactNationalCode``'s ``[q, q.toUpperCase(), q.toLowerCase()]``.
    """
    out: list[str] = []
    for variant in (token, token.upper(), token.lower()):
        if variant not in out:
            out.append(variant)
    return out


def normalize_lookup_query(raw_query: str) -> dict[str, Any]:
    """Normalize a raw lookup string into a deterministic, typed identifier query.

    Returns a dict with ``status == "VALID"`` (plus ``system``, ``normalized_code``,
    ``lookup_tokens``) or ``status == "INVALID_QUERY"`` (plus ``reason``). Blank,
    too-short, wildcard-bearing, or otherwise malformed inputs are rejected cleanly;
    bare 3-letter strings (which would otherwise collide with ``DE_KBA_HHN_PARTIAL``
    TSNs) are rejected unless prefixed with ``TSN:``.
    """
    q = clean_str(raw_query)
    if q is None:
        return {"status": "INVALID_QUERY", "query": raw_query, "reason": "blank query"}

    # SQL wildcard characters are never legitimate identifier text.
    if any(ch in q for ch in _WILDCARD_CHARS):
        return {
            "status": "INVALID_QUERY",
            "query": raw_query,
            "reason": "query contains a wildcard character",
        }

    # 1. Explicit partial-KBA lookup (TSN only).
    m = _TSN_PREFIX_RE.match(q)
    if m:
        tsn = m.group(1).upper()
        return {
            "status": "VALID",
            "query": raw_query,
            "system": SYSTEM_DE_KBA_HHN_PARTIAL,
            "normalized_code": tsn,
            "lookup_tokens": _case_variants(tsn),
        }

    # A bare 3-letter token would otherwise match partial-KBA TSN rows; require TSN:.
    if re.fullmatch(r"[A-Za-z]{3}", q):
        return {
            "status": "INVALID_QUERY",
            "query": raw_query,
            "reason": "bare 3-letter token requires an explicit TSN: prefix",
        }

    # 2. Austrian Natcode (exactly six digits, leading zeros preserved).
    if _AT_NATCODE_RE.fullmatch(q):
        return {
            "status": "VALID",
            "query": raw_query,
            "system": SYSTEM_AT_NATCODE,
            "normalized_code": q,
            "lookup_tokens": [q],
        }

    # 3. German HSN/TSN (4-digit HSN + 3-char TSN; missing leading zeros rejected).
    m = _DE_HSN_TSN_RE.fullmatch(q)
    if m:
        hsn, tsn = m.group(1), m.group(2)
        normalized = f"{hsn}/{tsn.upper()}"
        return {
            "status": "VALID",
            "query": raw_query,
            "system": SYSTEM_DE_HSN_TSN,
            "normalized_code": normalized,
            "lookup_tokens": _case_variants(f"{hsn}/{tsn}"),
        }

    # 4. Swiss Typengenehmigung (standard ``[1-9]LLXXX`` and ``AX*`` forms).
    if _CH_TG_STD_RE.fullmatch(q) or _CH_TG_AX_RE.fullmatch(q):
        return {
            "status": "VALID",
            "query": raw_query,
            "system": SYSTEM_CH_TG,
            "normalized_code": q.upper(),
            "lookup_tokens": _case_variants(q),
        }

    # 5. EU WVTA / TVV token.
    if _EU_WVTA_RE.fullmatch(q):
        return {
            "status": "VALID",
            "query": raw_query,
            "system": SYSTEM_EU_TYPE_APPROVAL_TVV,
            "normalized_code": q,
            "lookup_tokens": _case_variants(q),
        }

    return {
        "status": "INVALID_QUERY",
        "query": raw_query,
        "reason": "malformed or unsupported identifier",
    }


def _publicly_visible(public_export_allowed: Any, rights_status: Any, source_scope: Any) -> bool:
    """Fail-closed visibility gate for non-internal lookups.

    A row is exported only when *all* of the following hold (defence in depth beyond the
    precomputed ``public_export_allowed`` column):

      1. ``public_export_allowed`` is truthy,
      2. ``rights_status`` is in ``PUBLIC_EXPORT_RIGHTS_ALLOWLIST``,
      3. ``source_scope`` is not ``LOCAL_ONLY``.

    This never leaks ``EUROTAX_RESTRICTED``, ``LOCAL_ONLY``, ``1AA101``, ``0001/096``,
    or any other restricted/staged observation.
    """
    if not public_export_allowed:
        return False
    if clean_str(rights_status) not in PUBLIC_EXPORT_RIGHTS_ALLOWLIST:
        return False
    if source_scope == "LOCAL_ONLY":
        return False
    return True


def _overall_match_status(candidates: list[dict[str, Any]], unmatched: list[dict[str, Any]]) -> str:
    """Best (most-confident) match status across all preserved candidates / staged rows."""
    statuses = {c["match_status"] for c in candidates}
    if MATCH_EXACT_CONFIGURATION in statuses:
        return MATCH_EXACT_CONFIGURATION
    if MATCH_FAMILY_CANDIDATE in statuses:
        return MATCH_FAMILY_CANDIDATE
    if MATCH_AMBIGUOUS in statuses:
        return MATCH_AMBIGUOUS
    if unmatched:
        return MATCH_UNMATCHED_STAGED
    return MATCH_NO_MATCH


def _open_ro(db_path: Path) -> sqlite3.Connection:
    """Open the SQLite database read-only (``mode=ro``)."""
    return sqlite3.connect(f"file:{db_path.resolve().as_posix()}?mode=ro", uri=True)


_SELECT_SQL = """
SELECT
    o.observation_id, o.source_issue, o.country, o.system, o.raw_code,
    o.status, o.make, o.model, o.generation, o.variant, o.model_year,
    o.drivetrain, o.powertrain, o.source_id, o.source_url, o.document_date,
    o.source_scope, o.rights_status, o.public_export_allowed,
    o.identity_match_status, o.evidence_note,
    l.config_id, l.match_status AS link_match_status,
    c.make AS c_make, c.model AS c_model, c.generation AS c_generation,
    c.variant AS c_variant, c.trim AS c_trim, c.model_year AS c_model_year,
    c.powertrain AS c_powertrain, c.drivetrain AS c_drivetrain,
    c.body_style AS c_body_style, c.completeness_score AS c_completeness_score,
    c.confidence AS c_confidence, c.identity_status AS c_identity_status
FROM identifier_observations o
LEFT JOIN configuration_identifier_links l ON l.observation_id = o.observation_id
LEFT JOIN configurations c ON c.config_id = l.config_id
WHERE o.system = ? AND o.raw_code IN ({placeholders})
"""


def lookup_national_code(
    query: str,
    *,
    db_path: Path | str | None = None,
    inv_path: Path | str | None = None,
    owner_internal: bool = False,
) -> dict[str, Any]:
    """Perform an exact national/EU identifier lookup against the consolidated SQLite DB.

    ``inv_path`` is accepted for API parity with the consolidated inventory JSON; the
    authoritative configuration summary is read from the ``configurations`` table in the
    SQLite database itself.
    """
    del inv_path  # reserved for API parity; enrichment is sourced from SQLite.

    norm = normalize_lookup_query(query)

    base: dict[str, Any] = {
        "query": query,
        "owner_internal": bool(owner_internal),
        "match_status": None,
        "candidate_count": 0,
        "candidates": [],
        "unmatched": [],
        "matched_config_ids": [],
    }

    if norm["status"] == "INVALID_QUERY":
        base["status"] = "INVALID_QUERY"
        base["reason"] = norm["reason"]
        return base

    resolved_db = Path(db_path) if db_path is not None else DEFAULT_DB_PATH
    if not resolved_db.exists():
        base["status"] = "OK"
        base["system"] = norm["system"]
        base["normalized_code"] = norm["normalized_code"]
        base["lookup_tokens"] = norm["lookup_tokens"]
        base["match_status"] = MATCH_NO_MATCH
        return base

    tokens = norm["lookup_tokens"]
    placeholders = ",".join("?" for _ in tokens)
    sql = _SELECT_SQL.format(placeholders=placeholders)
    params = [norm["system"], *tokens]

    candidates: list[dict[str, Any]] = []
    unmatched_by_obs: dict[str, dict[str, Any]] = {}
    matched_config_ids: set[str] = set()

    conn = _open_ro(resolved_db)
    try:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(sql, params).fetchall()
    finally:
        conn.close()

    for row in rows:
        if not owner_internal and not _publicly_visible(
            row["public_export_allowed"], row["rights_status"], row["source_scope"]
        ):
            continue

        config_id = row["config_id"]
        observation_id = row["observation_id"]
        if config_id is not None:
            candidates.append({
                "config_id": config_id,
                "match_status": row["link_match_status"],
                "config": {
                    "make": row["c_make"],
                    "model": row["c_model"],
                    "generation": row["c_generation"],
                    "variant": row["c_variant"],
                    "trim": row["c_trim"],
                    "model_year": row["c_model_year"],
                    "powertrain": row["c_powertrain"],
                    "drivetrain": row["c_drivetrain"],
                    "body_style": row["c_body_style"],
                    "completeness_score": row["c_completeness_score"],
                    "confidence": row["c_confidence"],
                    "identity_status": row["c_identity_status"],
                },
                "provenance": {
                    "observation_id": observation_id,
                    "system": row["system"],
                    "source_issue": row["source_issue"],
                    "raw_code": row["raw_code"],
                    "status": row["status"],
                    "make": row["make"],
                    "model": row["model"],
                    "variant": row["variant"],
                    "model_year": row["model_year"],
                    "rights_status": row["rights_status"],
                    "source_scope": row["source_scope"],
                    "public_export_allowed": bool(row["public_export_allowed"]),
                    "evidence_note": row["evidence_note"],
                    "source_id": row["source_id"],
                    "source_url": row["source_url"],
                },
            })
            matched_config_ids.add(config_id)
        elif observation_id not in unmatched_by_obs:
            unmatched_by_obs[observation_id] = {
                "match_status": MATCH_UNMATCHED_STAGED,
                "observation_id": observation_id,
                "system": row["system"],
                "raw_code": row["raw_code"],
                "status": row["status"],
                "make": row["make"],
                "model": row["model"],
                "variant": row["variant"],
                "model_year": row["model_year"],
                "identity_match_status": row["identity_match_status"],
                "source_issue": row["source_issue"],
                "rights_status": row["rights_status"],
                "source_scope": row["source_scope"],
                "public_export_allowed": bool(row["public_export_allowed"]),
                "evidence_note": row["evidence_note"],
                "source_id": row["source_id"],
                "source_url": row["source_url"],
            }

    candidates.sort(key=lambda c: (c["config_id"], c["provenance"]["observation_id"]))
    unmatched = [unmatched_by_obs[oid] for oid in sorted(unmatched_by_obs)]

    base["status"] = "OK"
    base["system"] = norm["system"]
    base["normalized_code"] = norm["normalized_code"]
    base["lookup_tokens"] = norm["lookup_tokens"]
    base["match_status"] = _overall_match_status(candidates, unmatched)
    base["candidate_count"] = len(candidates)
    base["candidates"] = candidates
    base["unmatched"] = unmatched
    base["matched_config_ids"] = sorted(matched_config_ids)
    return base


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Deterministic ROSETTA exact national-code lookup (read-only, fail-closed)."
    )
    ap.add_argument("--code", required=True, help="National/EU identifier code to look up (e.g. AXK103, TSN:ABK).")
    ap.add_argument("--owner-internal", action="store_true", help="Include owner-internal (restricted) rows.")
    ap.add_argument("--db", default=str(DEFAULT_DB_PATH), help="Path to carautopsy.db (default: data/inventory/carautopsy.db).")
    ap.add_argument("--inv", default=str(DEFAULT_INV_PATH), help="Path to consolidated_vehicle_inventory.json (reserved).")
    args = ap.parse_args(argv)

    result = lookup_national_code(
        args.code,
        db_path=Path(args.db),
        inv_path=Path(args.inv),
        owner_internal=args.owner_internal,
    )
    print(json.dumps(result, indent=2, ensure_ascii=False, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
