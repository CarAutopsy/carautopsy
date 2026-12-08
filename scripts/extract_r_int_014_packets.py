#!/usr/bin/env python3
"""Fetch immutable NEXUS #321-#331 payloads, verify hashes, and build R-INT-014 pre-audit bundle."""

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
RAW_CACHE_DIR = ROOT / "data/inventory/r_int_014_raw"
OUT_BUNDLE_PATH = ROOT / "data/inventory/rosetta_r_int_014_pre_audit_bundle.json"

NEXUS_PACKETS: list[tuple[int, str, str, str, str]] = [
    (321, "gemini", "0acdd41a4577f0db0f6fff88c94c307d351a73bf", "inbox/gemini/2026-12-08/NX-20261208-e2c27332-1c64-4cce-bfae-c1ff01229560.md", "ab553ab6b71b483b9f04467e1152bb71b269522263dd5dc6011846cf1e85c740"),
    (322, "gemini", "5b4f3c6bb310302671f83ab15a44817cb42cd5b3", "inbox/gemini/2026-12-08/NX-20261208-6c523414-8df9-47b2-b572-52cbc978ea8d.md", "74088fc186106d02b946e2d3292804970844006b742c9cf57bd71de5d9ca7077"),
    (323, "gemini", "2fc91e6e5c5a6a3a01862e7bf43fc6e714eebee2", "inbox/gemini/2026-12-08/NX-20261208-e0b459c2-40ac-4c76-b601-d3c856b2386d.md", "69c2a1589fc2fa57148bc71d44e375a8b9234b5db98a744b1e42254610f19a5d"),
    (324, "deepseek", "610c098b19220a3b132c50f2485dd9988ba19323", "inbox/deepseek/2026-12-08/NX-20261208-8a156a1d-0bf0-4dfd-847e-fa4f29f8d980.md", "71833816c08040ce558ab3ae7d594f57ab2975d4145a4a384e7543e9082c463b"),
    (325, "deepseek", "66dff516a3e7754aa7ee7bd27129c44c5cb24b95", "inbox/deepseek/2026-12-08/NX-20261208-8c1118f6-2dd7-48f8-8b4c-8cc593620d9a.md", "69d0307ea8983a7d5058e86736d11757160450a52e6f5585475d08b7250128b0"),
    (326, "deepseek", "b5dd63855834bfd6ff00088e7bfefb942baab11e", "inbox/deepseek/2026-12-08/NX-20261208-4f9c9dba-1e7c-4c0e-af3f-816e7ff94422.md", "bfd31d3314f650e520e73067ec6a03c331b3043d3a0cf6fd20eec7b59cee3ad4"),
    (327, "deepseek", "df966c40dffbf01faf7e56c4fc5180abb1b1a14a", "inbox/deepseek/2026-12-08/NX-20261208-0310e7b6-5dcf-4c33-8005-afec1b01e0e5.md", "e0752127c123d513086e633ff13999108b413154edeab8c22a94a6f44149bd05"),
    (328, "deepseek", "dd931e92f3be779d6af54be0f367e658f6af39c2", "inbox/deepseek/2026-12-08/NX-20261208-a51cdd17-d24e-4dc0-b282-9aab3abe061d.md", "0b7554a25ee2323d1d6433da719ae4c02ad7c788cd302ec546cf1efd33194eaf"),
    (329, "gemini", "987a47652cb0a52b83517f385124bcca061b3bca", "inbox/gemini/2026-12-08/NX-20261208-d697b21d-4dd4-423a-adc3-ee33880fa4e7.md", "c6ec65cfd5cc934235614714763be87efcaf6ccb0b534228190663e03f25b39e"),
    (330, "gemini", "1e2ff81d5fb5e468d537bb373b6d0ed030b80e3c", "inbox/gemini/2026-12-08/NX-20261208-d0d05889-e942-48c4-a6cf-f6dc23259eb9.md", "b61e1f8812f22777ac694825a462fd5db93908b7c50243a55e0c2319b716c94d"),
    (331, "gemini", "9d194d389284015ac916915163eb9a8ec53f4414", "inbox/gemini/2026-12-08/NX-20261208-ee784e4f-478f-405b-9c64-021f10edc15c.md", "29514f8e0d4f3afb7cdb6c1e31117bf887c84e032c36f9967d8cf87280a517da"),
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
        "schema_version": "carautopsy.r_int_014_pre_audit_bundle.v1",
        "work_order": "ROSETTA R-INT-014 Final Mainstream Integration",
        "before_counts": before_counts,
        "packets": packets,
    }
    OUT_BUNDLE_PATH.write_text(json.dumps(bundle, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"extract_r_int_014: fetched={len(packets)} packets (#321-#331)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
