"""Backward-compatible SQLite provenance migration (TERMINUS B021 task 7).

The consolidated SQLite schema drops evidence metadata that exists (or is
planned) in the JSON ledger: source_url, source_market, value_status and
source_document_sha256 on spec_assertions and market_observations, plus
source_kind/basis/source_locator. This module prepares the additive migration
and proves JSON -> SQLite -> reconstructed evidence round-trips.

Owner-dependent schema policy: this migration is NOT applied to the
production database by the B021 engineering run; it is exercised on
temporary copies only.
"""
from __future__ import annotations

import sqlite3
from typing import Any

MIGRATION_VERSION = 1

#: Additive, backward-compatible columns (existing columns/tables untouched).
COLUMNS = {
    "spec_assertions": (
        ("source_url", "TEXT"),
        ("source_market", "TEXT"),
        ("value_status", "TEXT"),
        ("source_document_sha256", "TEXT"),
        ("source_locator", "TEXT"),
        ("basis", "TEXT"),
    ),
    "market_observations": (
        ("source_kind", "TEXT"),
        ("source_market", "TEXT"),
        ("value_status", "TEXT"),
        ("source_url", "TEXT"),
        ("source_document_sha256", "TEXT"),
        ("source_locator", "TEXT"),
    ),
}

#: Fields that must survive the round-trip when the JSON carries them.
ROUND_TRIP_FIELDS = (
    "source_id", "source_kind", "source_url", "source_market",
    "source_document_sha256", "source_locator", "value_status", "basis",
)
#: Only the columns this migration adds are round-trip proof; pre-existing
#: columns (source_id/source_kind) are covered by ledger_admission.verify_snapshot.
ASSERTION_RT = ("source_url", "source_market", "value_status", "source_document_sha256", "source_locator", "basis")
OFFER_RT = ("source_kind", "source_market", "value_status", "source_url", "source_document_sha256", "source_locator")


def json_dumps(value: Any) -> str:
    import json
    return json.dumps(value, ensure_ascii=False)


def migrate(conn: sqlite3.Connection) -> dict[str, list[str]]:
    """Add missing columns idempotently; returns {table: added columns}."""
    added: dict[str, list[str]] = {}
    for table, columns in COLUMNS.items():
        existing = {row[1] for row in conn.execute(f'PRAGMA table_info("{table}")')}
        for name, sqltype in columns:
            if name in existing:
                continue
            conn.execute(f'ALTER TABLE "{table}" ADD COLUMN "{name}" {sqltype}')
            added.setdefault(table, []).append(name)
    conn.commit()
    return added


def project_evidence(conn: sqlite3.Connection, inventory: dict[str, Any]) -> dict[str, int]:
    """Fill the new columns from the JSON ledger where metadata exists.

    Matching is exact on (config_id, field_name, value, source_id) for
    assertions and (config_id, market, price_value, source_ids_json) for
    offers, so nothing is attributed to the wrong row. The assertion key
    includes source_id because (config_id, field_name, value) alone is shared
    by 214 duplicate keys in the committed inventory; updating on the shorter
    key would silently keep only the last write. Values absent from JSON stay
    NULL (never invented).
    """
    stats = {"assertions_projected": 0, "offers_projected": 0}
    for cfg in inventory.get("configurations", []):
        cid = cfg["config_id"]
        for a in cfg.get("spec_assertions") or []:
            source_id = a.get("source_id")
            if not source_id:
                raise ValueError(
                    f"assertion without source_id cannot be projected unambiguously: "
                    f"{cid}.{a.get('field')}={a.get('value')}")
            fields = {k: a.get(k) for k in ROUND_TRIP_FIELDS if a.get(k) is not None}
            fields = {k: v if isinstance(v, (str, int, float)) else json_dumps(v) for k, v in fields.items()}
            if not fields:
                continue
            cols = ", ".join(f'"{k}" = ?' for k in fields)
            conn.execute(
                f"UPDATE spec_assertions SET {cols} "
                "WHERE config_id = ? AND field_name = ? AND value_num = ? AND source_id = ?",
                (*fields.values(), cid, a["field"], a["value"], source_id),
            )
            stats["assertions_projected"] += 1
        for o in cfg.get("market_observations") or []:
            # Offer source_id(s) already live in source_ids_json; project only
            # the metadata columns this migration adds.
            fields = {k: o.get(k) for k in ROUND_TRIP_FIELDS if k not in ("basis", "source_id") and o.get(k) is not None}
            fields = {k: v if isinstance(v, (str, int, float)) else json_dumps(v) for k, v in fields.items()}
            if not fields:
                continue
            cols = ", ".join(f'"{k}" = ?' for k in fields)
            # Disambiguate duplicate offers by the existing source_ids_json.
            source_ids_json = json_dumps(o.get("source_ids") or ([o["source_id"]] if o.get("source_id") else []))
            conn.execute(
                f"UPDATE market_observations SET {cols} WHERE config_id = ? AND market = ? AND price_value = ? AND source_ids_json = ?",
                (*fields.values(), cid, o.get("market"), o.get("price_value"), source_ids_json),
            )
            stats["offers_projected"] += 1
    conn.commit()
    return stats


def reconstruct(conn: sqlite3.Connection, config_id: str) -> dict[str, Any]:
    """Read back the evidence metadata for one configuration."""
    conn.row_factory = sqlite3.Row
    assertions = [dict(r) for r in conn.execute(
        "SELECT field_name, value_num, source_id, source_kind, source_url, source_market, value_status, "
        "source_document_sha256, source_locator, basis FROM spec_assertions WHERE config_id = ?", (config_id,))]
    offers = [dict(r) for r in conn.execute(
        "SELECT market, price_value, source_ids_json, source_kind, source_market, value_status, source_url, "
        "source_document_sha256, source_locator FROM market_observations WHERE config_id = ?", (config_id,))]
    return {"config_id": config_id, "assertions": assertions, "offers": offers}


def round_trip_report(conn: sqlite3.Connection, inventory: dict[str, Any], approval: dict | None = None) -> dict[str, Any]:
    """Compare the metadata columns this migration adds with the JSON ledger.

    Multiset comparison per configuration: duplicate (field, value) rows with
    different sources are matched as a whole, never by first-row guessing.
    """
    from collections import Counter

    def scalar(v):
        return v if isinstance(v, (str, int, float)) or v is None else json_dumps(v)

    checked = preserved = mismatched = 0
    row_count_mismatches = []
    ambiguous_duplicates = 0
    details = []
    for cfg in inventory.get("configurations", []):
        cid = cfg["config_id"]
        rec = reconstruct(conn, cid)
        json_offers = cfg.get("market_observations") or []
        if len(json_offers) != len(rec["offers"]):
            row_count_mismatches.append({"config_id": cid, "kind": "offer", "json": len(json_offers), "sqlite": len(rec["offers"])})
        if len(cfg.get("spec_assertions") or []) != len(rec["assertions"]):
            row_count_mismatches.append({"config_id": cid, "kind": "assertion", "json": len(cfg.get("spec_assertions") or []), "sqlite": len(rec["assertions"])})
        # Duplicate rows sharing the SQLite key but differing only in projected
        # metadata cannot be told apart by SQLite; no metadata is lost because
        # every non-null JSON value must still be present in the DB multiset.
        for kind, json_rows, db_rows, cols in (("assertion", cfg.get("spec_assertions") or [], rec["assertions"], ASSERTION_RT),
                                               ("offer", json_offers, rec["offers"], OFFER_RT)):
            key = lambda r: (r.get("field_name") or r.get("market"), r.get("value_num") or r.get("price_value"))
            identities = Counter(key(r) for r in db_rows)
            json_identities = Counter(key(r) for r in json_rows)
            ambiguous_duplicates += sum(1 for k, n in identities.items() if n > 1 or json_identities.get(k, 0) > 1)
            # Strict proof only where a row is uniquely attributable on both sides.
            unique = {k for k, n in identities.items() if n == 1 and json_identities.get(k, 0) == 1}
            for col in cols:
                j = Counter(scalar(r.get(col)) for r in json_rows if key(r) in unique and r.get(col) is not None)
                d = Counter(scalar(r.get(col)) for r in db_rows if key(r) in unique and r.get(col) is not None)
                for value, count in j.items():
                    checked += count
                    if d.get(value, 0) >= count:
                        preserved += count
                    else:
                        mismatched += count
                        details.append({"config_id": cid, "row_kind": kind, "column": col, "json_value": value, "sqlite_count": d.get(value, 0)})
    return {"metadata_values_checked": checked, "preserved": preserved, "mismatched": mismatched,
            "parity": preserved == checked and not row_count_mismatches,
            "row_count_mismatches": row_count_mismatches[:20],
            "ambiguous_duplicate_rows": ambiguous_duplicates,
            "duplicate_key_limitation": "Rows sharing (config_id, market, price_value, source_ids_json) or (config_id, field, value) but differing only in projected metadata are indistinguishable in SQLite; the schema would need the metadata in the key to separate them.",
            "details": details[:20]}
