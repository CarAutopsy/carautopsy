#!/usr/bin/env python3
"""Pinned snapshot references and the read-only reconciliation report (#357).

The inventory is opened read-only and identified by its SHA-256. Rows are
compared by exact ``config_id`` only; there is no matching logic here.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import index_db  # noqa: E402

STATUSES = ("accepted", "ambiguous", "unresolved", "rejected", "superseded")
RIGHTS_RANK = {"restricted": 0, "unknown": 1, "research_only": 2, "attribution": 3, "open": 4}


def snapshot_digest(inventory: Path) -> str:
    return hashlib.sha256(Path(inventory).read_bytes()).hexdigest()


def read_snapshot(inventory: Path, expected_sha256: str) -> dict[str, dict]:
    """``config_id -> {row_sha256, conflicts, rights}``; fails closed on a hash mismatch."""
    inventory = Path(inventory).resolve()
    if inventory.with_name(inventory.name + "-wal").exists():
        raise index_db.MasterError("snapshot has an uncheckpointed WAL")
    if snapshot_digest(inventory) != expected_sha256:
        raise index_db.MasterError("snapshot digest mismatch")
    conn = sqlite3.connect(f"{inventory.as_uri()}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        rows = {}
        for row in conn.execute("SELECT * FROM configurations ORDER BY config_id"):
            body = json.dumps(dict(row), sort_keys=True, ensure_ascii=False, separators=(",", ":"))
            rows[row["config_id"]] = {"row_sha256": hashlib.sha256(body.encode()).hexdigest(),
                                      "conflicts": 0, "rights": "unknown"}
        if "conflicts" in tables:
            for config_id, count in conn.execute("SELECT config_id, COUNT(*) FROM conflicts GROUP BY config_id"):
                if config_id in rows:
                    rows[config_id]["conflicts"] = count
        if "configuration_identifier_links" in tables:
            strictest: dict[str, str] = {}
            for config_id, rights in conn.execute("SELECT config_id, rights_status FROM configuration_identifier_links"):
                rights = rights if rights in RIGHTS_RANK else "unknown"
                if config_id not in strictest or RIGHTS_RANK[rights] < RIGHTS_RANK[strictest[config_id]]:
                    strictest[config_id] = rights
            # Identifier-link rights say nothing about field values. They may only
            # narrow: without field-level proof a row is never above "unknown".
            for config_id, rights in strictest.items():
                if config_id in rows and RIGHTS_RANK[rights] < RIGHTS_RANK["unknown"]:
                    rows[config_id]["rights"] = rights
        return rows
    finally:
        conn.close()


def record_manifest(master: Path, inventory: Path, manifest: dict) -> dict[str, int]:
    """Record one reviewed import manifest: inventory to master, never back.

    ``manifest`` is ``{snapshot_sha256, label, reviewed_by, entries: {config_id:
    {status, ca_id?}}}`` and must list every configuration in the snapshot.
    A ca_id is issued beforehand; nothing is matched or minted here.
    """
    sha = manifest["snapshot_sha256"]
    rows = read_snapshot(inventory, sha)
    entries = manifest["entries"]
    if set(entries) != set(rows):
        raise index_db.MasterError(
            f"manifest must cover the snapshot exactly: missing {sorted(set(rows) - set(entries))[:5]},"
            f" unknown {sorted(set(entries) - set(rows))[:5]}")
    conn = index_db.connect(master)
    try:
        with index_db.transaction(conn):
            conn.execute("INSERT INTO research_snapshots (snapshot_sha256, label, reviewed_by) VALUES (?, ?, ?)",
                         (sha, manifest["label"], manifest["reviewed_by"]))
            for config_id, entry in sorted(entries.items()):
                row = rows[config_id]
                conn.execute(
                    "INSERT INTO snapshot_refs (snapshot_sha256, config_id, row_sha256, mapping_status, ca_id,"
                    " conflict_open, rights_status) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (sha, config_id, row["row_sha256"], entry["status"], entry.get("ca_id"),
                     int(row["conflicts"] > 0), row["rights"]))
    finally:
        conn.close()
    return {status: sum(e["status"] == status for e in entries.values()) for status in STATUSES}


def report(master: Path, inventory: Path) -> dict:
    """Account for every configuration of the given snapshot; changes nothing.

    A snapshot the master has not recorded is compared with the recorded
    references: changed or missing rows are flagged, never remapped.
    """
    sha = snapshot_digest(inventory)
    rows = read_snapshot(inventory, sha)
    conn = index_db.connect(master, readonly=True)
    try:
        recorded = bool(conn.execute("SELECT 1 FROM research_snapshots WHERE snapshot_sha256 = ?", (sha,)).fetchone())
        refs = conn.execute("SELECT * FROM snapshot_refs ORDER BY snapshot_sha256, config_id").fetchall()
        widened = [row[0] for row in conn.execute(
            "SELECT a.assertion_id FROM source_assertions a JOIN snapshot_refs r USING (snapshot_sha256, config_id)"
            " WHERE (CASE a.rights_status WHEN 'open' THEN 4 WHEN 'attribution' THEN 3 WHEN 'research_only' THEN 2"
            "        WHEN 'unknown' THEN 1 ELSE 0 END) >"
            "       (CASE r.rights_status WHEN 'open' THEN 4 WHEN 'attribution' THEN 3 WHEN 'research_only' THEN 2"
            "        WHEN 'unknown' THEN 1 ELSE 0 END) ORDER BY a.assertion_id")]
        inactive = [row[0] for row in conn.execute(
            "SELECT DISTINCT r.config_id FROM snapshot_refs r JOIN vehicle_config v USING (ca_id)"
            " WHERE v.lifecycle_status <> 'active' ORDER BY r.config_id")]
    finally:
        conn.close()
    here = {ref["config_id"]: ref for ref in refs if ref["snapshot_sha256"] == sha}
    counts = {status: sum(ref["mapping_status"] == status for ref in here.values()) for status in STATUSES}
    unrecorded = sorted(set(rows) - set(here))
    changed = sorted({ref["config_id"] for ref in refs if ref["config_id"] in rows
                      and ref["row_sha256"] != rows[ref["config_id"]]["row_sha256"]})
    orphaned = sorted({ref["config_id"] for ref in refs if ref["config_id"] not in rows})
    return {
        "snapshot_sha256": sha, "snapshot_recorded": recorded, "inventory_configurations": len(rows),
        "counts": counts, "unrecorded": unrecorded, "changed_rows": changed, "orphaned_references": orphaned,
        "rights_widened_assertions": widened, "references_to_inactive_ids": inactive,
        "reconciled": recorded and sum(counts.values()) + len(unrecorded) == len(rows)
                      and not unrecorded and not widened,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Read-only master/inventory reconciliation report")
    parser.add_argument("--master", type=Path, required=True)
    parser.add_argument("--inventory", type=Path, required=True)
    args = parser.parse_args(argv)
    result = report(args.master, args.inventory)
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if result["reconciled"] else 1


if __name__ == "__main__":
    sys.exit(main())
