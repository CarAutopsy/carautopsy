#!/usr/bin/env python3
"""Fetch immutable NEXUS #334-#335 payloads, verify hashes, and build R-INT-016 pre-audit bundle."""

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
RAW_CACHE_DIR = ROOT / "data/inventory/r_int_016_raw"
OUT_BUNDLE_PATH = ROOT / "data/inventory/rosetta_r_int_016_pre_audit_bundle.json"

NEXUS_PACKETS: list[tuple[int, str, str, str, str]] = [
    (
        334,
        "gemini",
        "afd7debf424d47f91f1a5e5c4fd31173b332394e",
        "inbox/gemini/2026-12-08/NX-20261208-6ad1edd2-0a15-4bfb-9d3a-30f9aed7dafb.md",
        "c0129f8dea6d8e0b73b9b8e40ca3b8d703e93514111638cf2e3eac88b63dc8fa",
    ),
    (
        335,
        "qwen",
        "e969a5e59b2842c40c42787073e4efe162e6a4af",
        "inbox/qwen/2026-12-08/NX-20261208-9296ba5a-b168-4214-b386-2606dd6c8ac6.md",
        "a6d5fe3258565d9142fbd52725dacfcf5129a8380f0adcbcf3d2a4970d139206",
    ),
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


def _extract_inner_text(text: str, label: str) -> str:
    m = re.search(r"## Raw sanitized response\s*```(?:text|markdown|md)?\s*\n(.*?)\n```", text, re.S)
    if m:
        return m.group(1)
    m2 = re.search(r"```(?:text|markdown|md)?\s*\n(.*?)\n```", text, re.S)
    if m2:
        return m2.group(1)
    raise ValueError(f"{label}: no inner text block found")


def _split_pipe_row(line: str) -> list[str]:
    stripped = line.strip()
    if stripped.startswith("|"):
        stripped = stripped[1:]
    if stripped.endswith("|"):
        stripped = stripped[:-1]
    return [cell.strip() for cell in stripped.split("|")]


def _parse_markdown_tables(inner_text: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    lines = inner_text.splitlines()
    current_section = "root"
    i = 0
    while i < len(lines):
        line = lines[i]
        heading_match = re.match(r"^(#{1,4})\s+(.*)$", line.strip())
        if heading_match:
            current_section = heading_match.group(2).strip()
            i += 1
            continue
        if line.strip().startswith("|") and i + 1 < len(lines) and re.match(r"^\|\s*[-: ]+\|", lines[i + 1].strip()):
            headers = _split_pipe_row(line)
            i += 2
            while i < len(lines) and lines[i].strip().startswith("|"):
                cells = _split_pipe_row(lines[i])
                if len(cells) < len(headers):
                    cells.extend([""] * (len(headers) - len(cells)))
                row_dict = {headers[idx]: cells[idx] for idx in range(len(headers))}
                row_dict["_section"] = current_section
                rows.append(row_dict)
                i += 1
            continue
        i += 1
    return rows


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
        text = raw.decode("utf-8", errors="replace")
        inner_text = _extract_inner_text(text, f"NEXUS #{num}")
        inner_sha = hashlib.sha256(inner_text.encode("utf-8")).hexdigest()
        table_rows = _parse_markdown_tables(inner_text)
        sha_status = (
            "RAW_EXACT_MATCH"
            if raw_sha == declared_sha
            else ("INNER_TEXT_EXACT_MATCH" if inner_sha == declared_sha else "WRAPPER_COMMIT_MISMATCH_RECOMPUTED_PINNED_BLOB")
        )
        packets.append(
            {
                "nexus_issue": num,
                "provider": provider,
                "pinned_commit": ref,
                "locator": path,
                "declared_sha256": declared_sha,
                "raw_file_sha256": raw_sha,
                "inner_text_sha256": inner_sha,
                "header_match_note": sha_status,
                "scope": "PUBLIC_ONLY",
                "table_row_count": len(table_rows),
                "table_rows": table_rows,
            }
        )

    bundle = {
        "schema_version": "carautopsy.r_int_016_pre_audit_bundle.v1",
        "work_order": "ROSETTA R-INT-016 1-Field-Away Statutory TCO Promotion + Final Public Gaps",
        "before_counts": before_counts,
        "packets": packets,
    }
    OUT_BUNDLE_PATH.write_text(json.dumps(bundle, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    counts_summary = ", ".join(f"#{p['nexus_issue']}={p['table_row_count']} rows ({p['header_match_note']})" for p in packets)
    print(f"extract_r_int_016: fetched={len(packets)} packets ({counts_summary})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
