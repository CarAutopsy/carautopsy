"""Crosswalk contract between a pinned inventory snapshot and ``ca_id`` (WO-1b item 6).

Records the outcome of the exact matcher; it never matches by itself and never
mints a ``ca_id`` (issuance belongs to WO-1c).
"""
from __future__ import annotations

import re
from typing import Any

_STATUS = {"resolved": "accepted", "quarantined": "rejected", "ambiguous": "ambiguous", "no_match": "unresolved"}
_SHA256 = re.compile(r"[0-9a-f]{64}")


def crosswalk_row(resolution: dict[str, Any], *, config_id: str, snapshot_sha256: str,
                  row_sha256: str, ca_id: str | None = None) -> dict[str, Any]:
    """One crosswalk row; only a unique exact match may carry a ``ca_id``."""
    status = _STATUS.get(resolution.get("status"))
    if status is None:
        raise ValueError(f"resolution cannot be recorded: {resolution.get('status')}")
    if not config_id or not _SHA256.fullmatch(snapshot_sha256 or "") or not _SHA256.fullmatch(row_sha256 or ""):
        raise ValueError("config_id and snapshot and row digests are required")
    if (status == "accepted") != bool(ca_id):
        raise ValueError("a ca_id is required for, and only for, an accepted exact match")
    return {"snapshot_sha256": snapshot_sha256, "config_id": config_id, "row_sha256": row_sha256,
            "market": resolution["market"], "mapping_status": status, "ca_id": ca_id,
            "candidates": sorted(resolution.get("candidates") or [])}
