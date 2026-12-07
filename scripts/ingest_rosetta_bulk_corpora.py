"""Stream & normalize frozen ROSETTA bulk corpora (#314 Cline CH/EU, #315 Recovered OpenCode DE).

Reads directly from pinned immutable Git commits:
  - PR #314: commit `1f2640da2b99d708149233a10b1fb48787d6295a` (CH ASTRA TAS + EU EEA)
  - PR #315: commit `8819633e23f9e36c3e0a201dd3fb640a60bac25a` (DE KBA FZ 6.1, recovery commit `2b6a58cd58fbe16901c5c1bbaaedcba7e4edb23f`)

Verifies every shard's SHA-256 against its pinned `manifest.json` without altering
frozen evidence. Preserves:
  - 9 non-M1 Swiss records separately (`NON_M1_EXCLUDED`, excluded from passenger-car links)
  - DE `vehicle_class = UNKNOWN` metadata
  - All leading zeros (`"0001/096"`, `"0603/CKV"`, etc.)
  - Source-specific rights & pinned byte hashes
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import fetch_public_nexus_observations as fpn  # noqa: E402

CLINE_314_COMMIT = "1f2640da2b99d708149233a10b1fb48787d6295a"
CLINE_314_FROZEN_PRIMARY = "645bcb1ecd073ae77b676855d680110981ae1ffc"
OPENCODE_315_COMMIT = "8819633e23f9e36c3e0a201dd3fb640a60bac25a"
OPENCODE_315_RECOVERY = "2b6a58cd58fbe16901c5c1bbaaedcba7e4edb23f"
CLINE_316_COMMIT = "9a1a6be287c18716e5838d2b7ba9136e62cd2d34"
GALLIA_318_COMMIT = "104c8836f24bebd371d90d62cf4ebf603386174b"


def _git_show_bytes(commit: str, repo_rel: str) -> bytes:
    return subprocess.run(
        ["git", "-C", str(ROOT), "show", f"{commit}:{repo_rel}"],
        capture_output=True,
        check=True,
    ).stdout


def load_314_cline_corpus() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    base_rel = "data/research/rosetta/cline"
    manifest = json.loads(_git_show_bytes(CLINE_314_COMMIT, f"{base_rel}/manifest.json").decode("utf-8"))
    files_map: dict[str, str] = manifest["files"]
    out: list[dict[str, Any]] = []
    non_m1_swiss = 0
    shard_hashes: dict[str, str] = {}

    for rel, expected_sha in sorted(files_map.items()):
        raw_bytes = _git_show_bytes(CLINE_314_COMMIT, f"{base_rel}/{rel}")
        actual_sha = hashlib.sha256(raw_bytes).hexdigest()
        if actual_sha != expected_sha:
            raise ValueError(f"PR #314 shard SHA-256 mismatch on {rel}: {actual_sha} != {expected_sha}")
        shard_hashes[rel] = actual_sha
        for line in raw_bytes.decode("utf-8").splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            cc = r.get("code_components") or {}
            ident = r.get("identity") or {}
            src_ref = r.get("source_ref") or {}
            country = r["country"]
            system = r["system"]
            if system == "CH_TG":
                raw_code = fpn.clean_str(cc.get("swiss_type_approval_number"))
                is_non_m1 = cc.get("vehicle_category_code") != "M1"
                if is_non_m1:
                    non_m1_swiss += 1
                    match_status = "NON_M1_EXCLUDED"
                    note = f"NON_M1_SWISS_RECORD (vehicle_category_code={cc.get('vehicle_category_code')!r}); excluded from M1 config linking"
                else:
                    match_status = r.get("identity_match_status") or "UNMATCHED"
                    note = fpn.clean_str(r.get("evidence"))
            else:
                raw_code = fpn.clean_str(cc.get("eu_type_approval_number"))
                is_non_m1 = False
                match_status = r.get("identity_match_status") or "UNMATCHED"
                note = fpn.clean_str(r.get("evidence"))

            out.append({
                "observation_id": f"PR314-{r['observation_id']}",
                "source_issue": 314,
                "country": country,
                "system": system,
                "raw_code": raw_code,
                "code_parts": cc,
                "status": r.get("status") or "OBSERVED",
                "make": fpn.norm_make(ident.get("make")),
                "model": fpn.clean_str(ident.get("model")),
                "generation": fpn.clean_str(ident.get("generation")),
                "variant": fpn.clean_str(ident.get("variant")),
                "model_year": ident.get("model_year") if isinstance(ident.get("model_year"), int) else None,
                "drivetrain": fpn.clean_str(ident.get("drivetrain")),
                "powertrain": fpn.clean_str(ident.get("powertrain")),
                "source_ref": {
                    "source_id": f"PR #314 ({src_ref.get('source_id') or 'cline'})",
                    "url": fpn.clean_str(src_ref.get("url")),
                    "document_date": fpn.clean_str(src_ref.get("release_date")),
                    "pointer": f"{CLINE_314_COMMIT[:8]}:{rel}",
                    "artifact_sha256": actual_sha,
                },
                "source_scope": r.get("source_scope") or "PUBLIC_ONLY",
                "rights_status": fpn.clean_str(r.get("rights_status")),
                "candidate_config_ids": [],
                "identity_match_status": match_status,
                "evidence_note": note,
                "non_m1_excluded": is_non_m1,
            })

    meta = {
        "pr": 314,
        "commit": CLINE_314_COMMIT,
        "frozen_primary": CLINE_314_FROZEN_PRIMARY,
        "manifest_sha256": manifest.get("manifest_sha256"),
        "shards_verified": len(shard_hashes),
        "rows_loaded": len(out),
        "ch_non_m1_excluded": non_m1_swiss,
        "peer_verification_status": "PENDING_REPLACEMENT_AUDITOR_OPENCODE_INACTIVE",
    }
    return out, meta


def load_315_opencode_recovered_corpus() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    base_rel = "data/research/rosetta/opencode"
    manifest = json.loads(_git_show_bytes(OPENCODE_315_COMMIT, f"{base_rel}/manifest.json").decode("utf-8"))
    ind_peer = json.loads(_git_show_bytes(OPENCODE_315_COMMIT, f"{base_rel}/peer-check/independent_extraction.json").decode("utf-8"))
    if not ind_peer.get("xlsx_sha_match") or not ind_peer.get("byte_set_equal"):
        raise ValueError("PR #315 peer-check/independent_extraction.json failed verification check")

    out: list[dict[str, Any]] = []
    shard_hashes: dict[str, str] = {}
    for ent in manifest["files"]:
        rel = ent["path"]
        expected_sha = ent["sha256"]
        raw_bytes = _git_show_bytes(OPENCODE_315_COMMIT, f"{base_rel}/{rel}")
        actual_sha = hashlib.sha256(raw_bytes).hexdigest()
        if actual_sha != expected_sha:
            raise ValueError(f"PR #315 shard SHA-256 mismatch on {rel}: {actual_sha} != {expected_sha}")
        shard_hashes[rel] = actual_sha
        for line in raw_bytes.decode("utf-8").splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            cc = r.get("code_components") or {}
            ident = r.get("identity") or {}
            src_ref = r.get("source_ref") or {}
            hsn = str(cc.get("hsn") or "").strip()
            tsn = str(cc.get("tsn") or "").strip()
            raw_code = f"{hsn}/{tsn}" if hsn and tsn else None
            # Explicitly preserve DE unknown vehicle class metadata without inventing model rows
            cc_enriched = {**cc, "vehicle_class": "UNKNOWN"}
            out.append({
                "observation_id": f"PR315-{r['observation_id']}",
                "source_issue": 315,
                "country": r["country"],
                "system": r["system"],
                "raw_code": raw_code,
                "code_parts": cc_enriched,
                "status": r.get("status") or "OBSERVED",
                "make": fpn.norm_make(ident.get("make")),
                "model": fpn.clean_str(ident.get("model")),
                "generation": fpn.clean_str(ident.get("generation")),
                "variant": fpn.clean_str(ident.get("variant")),
                "model_year": ident.get("model_year") if isinstance(ident.get("model_year"), int) else None,
                "drivetrain": fpn.clean_str(ident.get("drivetrain")),
                "powertrain": fpn.clean_str(ident.get("powertrain")),
                "source_ref": {
                    "source_id": f"PR #315 ({src_ref.get('source_id') or 'kba-fz6-2024'})",
                    "url": fpn.clean_str(src_ref.get("url")),
                    "document_date": fpn.clean_str(src_ref.get("release_date")),
                    "pointer": f"{OPENCODE_315_COMMIT[:8]}:{rel}",
                    "artifact_sha256": actual_sha,
                    "source_xlsx_sha256": ind_peer.get("xlsx_sha256"),
                },
                "source_scope": r.get("source_scope") or "PUBLIC_ONLY",
                "rights_status": fpn.clean_str(r.get("rights_status") or manifest.get("rights")),
                "candidate_config_ids": [],
                "identity_match_status": "UNMATCHED",
                "evidence_note": f"vehicle_class=UNKNOWN; verified_against_kba_fz6_xlsx={ind_peer.get('xlsx_sha256')[:12]}",
                "non_m1_excluded": False,
            })

    meta = {
        "pr": 315,
        "commit": OPENCODE_315_COMMIT,
        "recovery_commit": OPENCODE_315_RECOVERY,
        "xlsx_sha256": ind_peer.get("xlsx_sha256"),
        "shards_verified": len(shard_hashes),
        "rows_loaded": len(out),
        "de_unknown_vehicle_class_rows": len(out),
        "peer_verification_status": "VERIFIED_BY_R_CL_004_100PCT_BYTE_SET_EQUAL_OPENCODE_INACTIVE",
    }
    return out, meta


def load_316_cline_de_hhn_corpus() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    base_rel = "data/research/rosetta/cline-at-de"
    manifest = json.loads(_git_show_bytes(CLINE_316_COMMIT, f"{base_rel}/manifest.json").decode("utf-8"))
    files_map: dict[str, str] = manifest["files"]
    out: list[dict[str, Any]] = []
    shard_hashes: dict[str, str] = {}

    for rel, expected_sha in sorted(files_map.items()):
        raw_bytes = _git_show_bytes(CLINE_316_COMMIT, f"{base_rel}/{rel}")
        actual_sha = hashlib.sha256(raw_bytes).hexdigest()
        if actual_sha != expected_sha:
            raise ValueError(f"PR #316 shard SHA-256 mismatch on {rel}: {actual_sha} != {expected_sha}")
        shard_hashes[rel] = actual_sha
        for line in raw_bytes.decode("utf-8").splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            cc = r.get("code_components") or {}
            ident = r.get("identity") or {}
            src_ref = r.get("source_ref") or {}
            tsn = fpn.clean_str(cc.get("tsn"))
            out.append({
                "observation_id": f"PR316-{r['observation_id']}",
                "source_issue": 316,
                "country": r["country"],
                "system": "DE_KBA_HHN_PARTIAL",
                "raw_code": tsn,
                "code_parts": {
                    "hsn": None,
                    "tsn": tsn,
                    "partial_pair": True,
                    "hsn_note": cc.get("hsn_note"),
                },
                "status": r.get("status") or "OBSERVED",
                "make": fpn.norm_make(ident.get("make")),
                "model": fpn.clean_str(ident.get("model")),
                "generation": fpn.clean_str(ident.get("generation")),
                "variant": fpn.clean_str(ident.get("variant")),
                "model_year": ident.get("model_year") if isinstance(ident.get("model_year"), int) else None,
                "drivetrain": fpn.clean_str(ident.get("drivetrain")),
                "powertrain": fpn.clean_str(ident.get("powertrain")),
                "source_ref": {
                    "source_id": f"PR #316 ({src_ref.get('source_id') or 'kba-fz-hhn'})",
                    "url": fpn.clean_str(src_ref.get("url")),
                    "document_date": fpn.clean_str(src_ref.get("release_date")),
                    "pointer": f"{CLINE_316_COMMIT[:8]}:{rel}",
                    "artifact_sha256": actual_sha,
                },
                "source_scope": r.get("source_scope") or "PUBLIC_ONLY",
                "rights_status": fpn.clean_str(r.get("rights_status")),
                "candidate_config_ids": [],
                "identity_match_status": r.get("identity_match_status") or "UNMATCHED",
                "evidence_note": fpn.clean_str(r.get("evidence")) or "Partial TSN without HSN (KBA FZ HHN Pkw bestand)",
                "non_m1_excluded": False,
            })

    meta = {
        "pr": 316,
        "commit": CLINE_316_COMMIT,
        "manifest_sha256": manifest.get("manifest_sha256"),
        "shards_verified": len(shard_hashes),
        "rows_loaded": len(out),
        "partial_tsn_only_rows": len(out),
    }
    return out, meta


def load_318_gallia_ademe_corpus() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    rel = "data/research/rosetta/gallia/ademe/ademe-normalized.json"
    raw_bytes = _git_show_bytes(GALLIA_318_COMMIT, rel)
    actual_sha = hashlib.sha256(raw_bytes).hexdigest()
    doc = json.loads(raw_bytes.decode("utf-8"))
    records = doc.get("records", [])
    pg = doc.get("provenance_gate") or {}
    meta = {
        "pr": 318,
        "commit": GALLIA_318_COMMIT,
        "artifact_sha256": actual_sha,
        "dataset_id": doc.get("dataset_id"),
        "dataset_version": doc.get("dataset_version"),
        "reported_total": doc.get("reported_total"),
        "record_count": len(records),
        "provenance_gate": pg,
        "etalab_attribution": doc.get("etalab_attribution"),
    }
    return records, meta


def load_all_bulk_corpora() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    rows_314, meta_314 = load_314_cline_corpus()
    rows_315, meta_315 = load_315_opencode_recovered_corpus()
    rows_316, meta_316 = load_316_cline_de_hhn_corpus()
    return rows_314 + rows_315 + rows_316, {"pr_314": meta_314, "pr_315": meta_315, "pr_316": meta_316}


if __name__ == "__main__":
    all_rows, summary = load_all_bulk_corpora()
    print(f"Verified & loaded {len(all_rows)} bulk ROSETTA rows:", json.dumps(summary, indent=2))
