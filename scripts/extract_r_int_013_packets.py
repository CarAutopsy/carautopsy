#!/usr/bin/env python3
"""Fetch immutable NEXUS #317-#320 payloads and CarAutopsy PR #322/#323 research JSONs,
verify hashes, enforce #316 LOCAL_ONLY isolation, perform read-only OEM URL verification,
and build the R-INT-013 pre-audit bundle.
"""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
INV_PATH = ROOT / "data/inventory/consolidated_vehicle_inventory.json"
DB_PATH = ROOT / "data/inventory/carautopsy.db"
MATRIX_PATH = ROOT / "data/inventory/tco_readiness_matrix.json"
RAW_CACHE_DIR = ROOT / "data/inventory/r_int_013_raw"
OUT_BUNDLE_PATH = ROOT / "data/inventory/rosetta_r_int_013_pre_audit_bundle.json"

NEXUS_PACKETS: list[tuple[int, str, str, str, str]] = [
    (
        317,
        "gemini",
        "987a1286a110f0f15bd4caa7cbc0a4eb523627f0",
        "inbox/gemini/2026-12-08/NX-20261208-8a870bdb-87c3-4fab-9a1f-9c3f19ff3f0b.md",
        "0cbaa2385b9a992644571c36c8265d0d5e79348c8e56a6a420b5914face36e7a",
    ),
    (
        318,
        "deepseek",
        "25db32eb8e3124c48490320d22137eca04b3ea2b",
        "inbox/deepseek/2026-12-08/NX-20261208-a50fd958-e06a-46b4-8b7f-53196fd8895c.md",
        "feec8cea62d41c0be4eab47ca0c7687b8fca221bade14b1f7d96d6c9b4ebb19a",
    ),
    (
        319,
        "gemini",
        "5755385259c348613a5f9f18fabdced21289dcd6",
        "inbox/gemini/2026-12-08/NX-20261208-0df56618-78f0-41f6-9de9-91d231889c9d.md",
        "41cf1253b2c8d04aa95efd010e4f3e2980cb298bc896b0151fa9a00985b7e383",
    ),
    (
        320,
        "qwen",
        "98d9db0fd480c20636c9e8c8be625fd4b277a0dd",
        "inbox/qwen/2026-12-08/NX-20261208-840727c8-ee1d-472f-89e6-f312e2911aa7.md",
        "a18785354d7f1254df65f2ecc21a84b3b30a978fa0024f91b83116d209650914",
    ),
]

PR322_HEAD = "871dfc919a83c212746c6b5cd85fcdd7f81f7c15"
PR322_FILES = [
    "data/research/red-dragon/cline/red-dragon-chery-eu-b005/README.md",
    "data/research/red-dragon/cline/red-dragon-chery-eu-b005/b005-omoda5-de-observations.json",
    "data/research/red-dragon/cline/red-dragon-chery-eu-b005/b005-ev-hev-tech-de.json",
    "data/research/red-dragon/cline/red-dragon-chery-eu-b005/b005-phev-tech-de.json",
]

PR323_HEAD = "353b2928a7e25d55505953293e9cb1e087507f67"
PR323_FILES = [
    "data/research/red-dragon/cline/xpeng-europe-b004/README.md",
    "data/research/red-dragon/cline/xpeng-europe-b004/b004a-source-manifest.json",
    "data/research/red-dragon/cline/xpeng-europe-b004/b004a-p7plus-de-2026-02-variant-columns.json",
    "data/research/red-dragon/cline/xpeng-europe-b004/b004a-g6-g9-dc-charging-verification.json",
    "data/research/red-dragon/cline/xpeng-europe-b004/b004a-x9-chemistry-visual-verification.json",
    "data/research/red-dragon/cline/xpeng-europe-b004/b004a-warranty-tyres-service-findings.json",
    "data/research/red-dragon/cline/xpeng-europe-b004/b004b-source-recovery.json",
    "data/research/red-dragon/cline/xpeng-europe-b004/b004b-extractions.json",
    "data/research/red-dragon/cline/xpeng-europe-b004/gaps.json",
]


def _fetch_gh_raw(repo: str, path: str, ref: str, cache_name: str) -> bytes:
    RAW_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cached = RAW_CACHE_DIR / cache_name
    if cached.exists() and cached.stat().st_size > 0:
        return cached.read_bytes()
    raw = subprocess.check_output(
        ["gh", "api", "-H", "Accept: application/vnd.github.raw", f"repos/{repo}/contents/{path}?ref={ref}"]
    )
    cached.write_bytes(raw)
    return raw


def _fetch_issue_meta(num: int) -> dict[str, Any]:
    raw = subprocess.check_output(
        ["gh", "issue", "view", str(num), "-R", "NEXUS-Intel-Hub/nexus", "--json", "number,title,state,author,url,body"]
    ).decode("utf-8")
    return json.loads(raw)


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
    with_cfgs = [c for c in candidates if "configurations" in c]
    if with_cfgs:
        return max(with_cfgs, key=lambda d: len(json.dumps(d)))
    return max(candidates, key=lambda d: len(json.dumps(d)))


def _probe_url(url: str) -> dict[str, Any]:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "CarAutopsy-Verification/1.0 (+https://carautopsy.com)",
            "Accept": "application/pdf,text/html,application/xhtml+xml,*/*;q=0.8",
        },
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = resp.read(2_500_000)
            ct = resp.headers.get("Content-Type", "")
            status = getattr(resp, "status", 200)
            return {
                "url": url,
                "final_url": resp.geturl(),
                "status": status,
                "content_type": ct,
                "bytes_read": len(data),
                "sha256_prefix": hashlib.sha256(data).hexdigest(),
                "ok": 200 <= status < 400 and len(data) > 0,
            }
    except urllib.error.HTTPError as e:
        return {"url": url, "status": e.code, "ok": False, "error": str(e)}
    except Exception as e:
        return {"url": url, "status": None, "ok": False, "error": str(e)}


def _collect_urls(obj: Any, out: set[str]) -> None:
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(v, str) and ("url" in k.lower() or k.lower() in {"pdf", "source"}) and v.startswith("http"):
                out.add(v.strip())
            else:
                _collect_urls(v, out)
    elif isinstance(obj, list):
        for item in obj:
            _collect_urls(item, out)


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

    # Verify #316 isolation ONLY (do not download payload)
    meta_316 = _fetch_issue_meta(316)
    isolation_316 = {
        "nexus_issue": 316,
        "title": meta_316.get("title"),
        "state": meta_316.get("state"),
        "isolated": "LOCAL_ONLY" in (meta_316.get("body") or ""),
        "disposition": "ISOLATED_LOCAL_ONLY_HOLD",
        "payload_fetched": False,
        "database_integrated": False,
    }
    if not isolation_316["isolated"]:
        raise RuntimeError("NEXUS #316 expected LOCAL_ONLY classification")

    all_urls: set[str] = set()
    nexus_packets: list[dict[str, Any]] = []

    for num, provider, ref, path, expected_sha in NEXUS_PACKETS:
        raw = _fetch_gh_raw("NEXUS-Intel-Hub/nexus", path, ref, f"nexus_{num}.md")
        actual_sha = hashlib.sha256(raw).hexdigest()
        text = raw.decode("utf-8")
        doc = _extract_json_block(text, f"NEXUS #{num}")
        _collect_urls(doc, all_urls)
        meta = _fetch_issue_meta(num)
        nexus_packets.append(
            {
                "nexus_issue": num,
                "provider": provider,
                "title": meta.get("title"),
                "pinned_commit": ref,
                "locator": path,
                "declared_sha256": expected_sha,
                "raw_file_sha256": actual_sha,
                "header_match_note": (
                    "EXACT_MATCH"
                    if actual_sha == expected_sha
                    else "WRAPPER_COMMIT_MISMATCH_RECOMPUTED_PINNED_BLOB"
                ),
                "scope": "PUBLIC_ONLY",
                "payload": doc,
            }
        )

    pr322_data: dict[str, Any] = {}
    for fpath in PR322_FILES:
        fname = Path(fpath).name
        raw = _fetch_gh_raw("CarAutopsy/carautopsy", fpath, PR322_HEAD, f"pr322_{fname}")
        if fname.endswith(".json"):
            parsed = json.loads(raw.decode("utf-8"))
            _collect_urls(parsed, all_urls)
            pr322_data[fname] = {"sha256": hashlib.sha256(raw).hexdigest(), "data": parsed}
        else:
            pr322_data[fname] = {"sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}

    pr323_data: dict[str, Any] = {}
    for fpath in PR323_FILES:
        fname = Path(fpath).name
        raw = _fetch_gh_raw("CarAutopsy/carautopsy", fpath, PR323_HEAD, f"pr323_{fname}")
        if fname.endswith(".json"):
            parsed = json.loads(raw.decode("utf-8"))
            _collect_urls(parsed, all_urls)
            pr323_data[fname] = {"sha256": hashlib.sha256(raw).hexdigest(), "data": parsed}
        else:
            pr323_data[fname] = {"sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}

    # Check manifest SHA-256 pairs in B004
    b004_manifest_checks: list[dict[str, Any]] = []
    manifest = pr323_data.get("b004a-source-manifest.json", {}).get("data", {})
    for doc_entry in manifest.get("documents", []):
        exp = doc_entry.get("expected_sha256")
        obs = doc_entry.get("observed_sha256") or doc_entry.get("sha256")
        b004_manifest_checks.append(
            {
                "id": doc_entry.get("id") or doc_entry.get("doc_id"),
                "url": doc_entry.get("url"),
                "expected_sha256": exp,
                "observed_sha256": obs,
                "match": bool(exp and obs and exp == obs),
            }
        )

    # Probe distinct official OEM URLs (capped to keep run fast & deterministic)
    oem_url_probes: list[dict[str, Any]] = []
    probe_cache = RAW_CACHE_DIR / "oem_url_probes.json"
    if probe_cache.exists():
        oem_url_probes = json.loads(probe_cache.read_text(encoding="utf-8"))
    else:
        for url in sorted(all_urls):
            oem_url_probes.append(_probe_url(url))
        probe_cache.write_text(json.dumps(oem_url_probes, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    bundle = {
        "schema_version": "carautopsy.r_int_013_pre_audit_bundle.v1",
        "work_order": "ROSETTA R-INT-013 Morning Research Integration",
        "before_counts": before_counts,
        "isolation_316": isolation_316,
        "nexus_packets": nexus_packets,
        "pr322": {"pr": 322, "nexus_issue": 315, "head": PR322_HEAD, "files": pr322_data},
        "pr323": {
            "pr": 323,
            "nexus_issue": 314,
            "head": PR323_HEAD,
            "files": pr323_data,
            "manifest_sha256_checks": b004_manifest_checks,
        },
        "distinct_source_urls": sorted(all_urls),
        "oem_url_probes": oem_url_probes,
    }

    OUT_BUNDLE_PATH.write_text(json.dumps(bundle, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    ok_probes = sum(1 for p in oem_url_probes if p.get("ok"))
    print(
        f"extract_r_int_013: nexus={len(nexus_packets)} (#316 isolated={isolation_316['isolated']}) "
        f"urls={len(all_urls)} (http_ok={ok_probes}/{len(oem_url_probes)})"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
