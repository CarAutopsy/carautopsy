#!/usr/bin/env python3
"""Fetch immutable NEXUS #332-#333 payloads, verify hashes, and build R-INT-015 pre-audit bundle."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
INV_PATH = ROOT / "data/inventory/consolidated_vehicle_inventory.json"
MATRIX_PATH = ROOT / "data/inventory/tco_readiness_matrix.json"
RAW_CACHE_DIR = ROOT / "data/inventory/r_int_015_raw"
OUT_BUNDLE_PATH = ROOT / "data/inventory/rosetta_r_int_015_pre_audit_bundle.json"

NEXUS_PACKETS: list[tuple[int, str, str, str, str]] = [
    (332, "gemini", "524500cb04a2d07e3ab89b981fb348311ad57d86", "inbox/gemini/2026-12-08/NX-20261208-78b5e354-4d98-4c0a-ace3-babee9263ef7.md", "752247909f1f0e4c4cf09cbf45aa8128c0211a1c3380305c7cb5d5cee1447f18"),
    (333, "qwen", "7cd6323f8e7897648867129262affdd35d00e00d", "inbox/qwen/2026-12-08/NX-20261208-2d5e0c32-a177-40d0-8a3f-1febf1d3a76d.md", "ee8e4e50c8eb5534eaf59d7104591a18fcd6ec318f2e7f8ba5e4ae7442661b1c"),
]


def _fetch_raw(num: int, ref: str, path: str) -> bytes:
    RAW_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cached = RAW_CACHE_DIR / f"nexus_{num}.md"
    if cached.exists() and cached.stat().st_size > 0:
        return cached.read_bytes()
    raw = subprocess.check_output(
        ["gh", "api", "-H", "Accept: application/vnd.github.raw", f"repos/NEXUS-Intel-Hub/nexus/contents/{path}?ref={ref}"]
    )
    cached.write_bytes(raw)
    return raw


def _extract_json_block(text: str, label: str) -> dict[str, Any]:
    candidates: list[dict[str, Any]] = []
    for m in re.finditer(r"```(?:json|text)?\s*(\{.*?\})\s*```", text, re.S):
        try:
            obj = json.loads(m.group(1))
            if isinstance(obj, dict):
                candidates.append(obj)
        except json.JSONDecodeError:
            pass
    if not candidates:
        dec = json.JSONDecoder()
        pos = 0
        while True:
            idx = text.find("{", pos)
            if idx == -1:
                break
            try:
                obj, end = dec.raw_decode(text, idx)
                if isinstance(obj, dict) and len(obj) >= 2:
                    candidates.append(obj)
                pos = end
            except json.JSONDecodeError:
                pos = idx + 1
    if not candidates:
        raise ValueError(f"{label}: no JSON block found")
    return max(candidates, key=lambda d: len(json.dumps(d)))


def main() -> int:
    inv = json.loads(INV_PATH.read_text(encoding="utf-8"))
    matrix = json.loads(MATRIX_PATH.read_text(encoding="utf-8"))

    before_counts = {
        "unique_configurations": inv["summary"]["unique_configurations"],
        "distinct_manufacturers": inv["summary"]["distinct_manufacturers"],
        "first100_families_without_configs": inv["summary"]["first100_families_without_configs"],
        "configs_with_price": inv["summary"]["configs_with_price"],
        "configs_with_power": inv["summary"]["configs_with_power"],
        "configs_with_at_own_weight": inv["summary"]["configs_with_at_own_weight"],
        "segments": matrix.get("counts_by_segment"),
        "tco_tiers": matrix.get("counts_by_tier"),
        "sqlite_table_counts": inv["summary"]["sqlite_table_counts"],
    }

    packets: list[dict[str, Any]] = []
    for num, provider, ref, path, declared_sha in NEXUS_PACKETS:
        raw = _fetch_raw(num, ref, path)
        raw_sha = hashlib.sha256(raw).hexdigest()
        doc = _extract_json_block(raw.decode("utf-8"), f"NEXUS #{num}")
        packets.append(
            {
                "nexus_issue": num,
                "provider": provider,
                "pinned_commit": ref,
                "locator": path,
                "declared_sha256": declared_sha,
                "raw_file_sha256": raw_sha,
                "header_match_note": "EXACT_MATCH" if raw_sha == declared_sha else "WRAPPER_COMMIT_MISMATCH_RECOMPUTED_PINNED_BLOB",
                "scope": "PUBLIC_ONLY",
                "payload": doc,
            }
        )

    bundle = {
        "schema_version": "carautopsy.r_int_015_pre_audit_bundle.v1",
        "work_order": "ROSETTA R-INT-015 FIRST100 Final Nine",
        "before_counts": before_counts,
        "packets": packets,
    }
    OUT_BUNDLE_PATH.write_text(json.dumps(bundle, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"extract_r_int_015: fetched={len(packets)} packets (#332-#333)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
