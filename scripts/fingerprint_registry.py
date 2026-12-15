#!/usr/bin/env python3
"""Deterministic ROSETTA permanent identity reconciliation & registry snapshot builder.

Implements Mission 1 of OPERATION FINGERPRINT (Work Order R-IDENTITY-002):
recovers and reconciles all 476 active ROSETTA BEV IDs, 6 historical/retired IDs,
283 legacy consolidated ``merged_from`` hash candidates (identifying exact cross-pool
overlaps), and 69 published ephemeral shadow IDs into an auditable JSON manifest and
derived JSONL snapshot.

Production CA ID minting is NOT performed here (and ``legacy_hash_ca_id`` is strictly
for offline reconciliation/reservation audit of legacy SHA-256 hashes, never for issuing
new IDs).
"""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
REFERENCE_MAIN_COMMIT = "f2f086764042f7982311209d612f047a09fdb2e5"
PREREQUISITE_PRS = ["#361", "#362"]
LIVE_LEDGER_COMMIT = "7c14354b3898280df3a802df5f80b19634fec7a7"
FROZEN_SPEC_COMMIT = "96adcb30aadfcd7f4e286145d4f3207b33ba2b6a"

ROSETTA_CSV_REL = "data/master/rosetta_cars.csv"
CONSOLIDATED_INVENTORY_REL = "data/inventory/consolidated_vehicle_inventory.json"
SHADOW_QUEUE_REL = "docs/shadow/repair_queue.json"

DEFAULT_REGISTRY_JSONL = ROOT / "data" / "master" / "ca_id_registry.jsonl"
DEFAULT_MANIFEST_JSON = ROOT / "data" / "master" / "fingerprint_identity_manifest.json"

ORIGIN_TO_CLASS_AND_STATUS: dict[str, tuple[str, str]] = {
    "grandfathered_active": ("confirmed_issued", "active"),
    "minted": ("confirmed_issued", "active"),
    "backfill": ("confirmed_issued", "active"),
    "retired_historical": ("confirmed_issued", "retired"),
    "reserved_legacy_do_not_reuse": ("calculated_unissued_legacy_hash", "reserved"),
    "reserved_shadow_leaked": ("leaked_shadow_ephemeral", "reserved"),
    "burned": ("burned_gap", "burned"),
}

_FORBIDDEN_TEXT_RE = re.compile(
    r"(https?://|restricted_source|local_only|password|secret_key|bearer\s+)",
    re.IGNORECASE,
)


class RegistryError(RuntimeError):
    """Raised when identity reconciliation or publication validation fails closed."""


def legacy_hash_ca_id(config_id: str) -> str:
    """Calculate a historical/legacy ``ca.<sha256[:12]>`` hash strictly for audit/reservation."""
    return "ca." + hashlib.sha256(config_id.encode("utf-8")).hexdigest()[:12]


def _git(repo_root: Path, *args: str) -> str:
    return subprocess.check_output(
        ["git", *args],
        cwd=str(repo_root),
        text=True,
    )


def _commit_utc(repo_root: Path, commit: str, cache: dict[str, str]) -> str:
    if commit not in cache:
        ts = int(_git(repo_root, "show", "-s", "--format=%ct", commit).strip())
        cache[commit] = datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return cache[commit]


def _resolve_rev(repo_root: Path, rev: str) -> str:
    return _git(repo_root, "rev-parse", f"{rev}^{{commit}}").strip()


def _parse_csv_bytes(text: str) -> list[dict[str, str]]:
    return list(csv.DictReader(io.StringIO(text)))


def collect_identity_pools(
    repo_root: Path = ROOT,
    base_commit: str = LIVE_LEDGER_COMMIT,
) -> dict:
    """Collect the four historical/active/legacy/shadow identity pools at ``base_commit``."""
    repo_root = Path(repo_root).resolve()
    resolved_base = _resolve_rev(repo_root, base_commit)
    ts_cache: dict[str, str] = {}

    csv_commits = [
        line.strip()
        for line in _git(
            repo_root, "log", "--reverse", "--format=%H", resolved_base, "--", ROSETTA_CSV_REL
        ).splitlines()
        if line.strip()
    ]
    if not csv_commits:
        raise RegistryError(f"no git history found for {ROSETTA_CSV_REL} at {resolved_base}")

    history_by_ca: dict[str, list[tuple[str, str]]] = {}
    snapshots: list[tuple[str, dict[str, str]]] = []
    for commit in csv_commits:
        rows = _parse_csv_bytes(_git(repo_root, "show", f"{commit}:{ROSETTA_CSV_REL}"))
        ca_map: dict[str, str] = {}
        for row in rows:
            ca_id = row["ca_id"]
            config_id = row["config_id"]
            if ca_id in ca_map and ca_map[ca_id] != config_id:
                raise RegistryError(
                    f"duplicate ca_id {ca_id} inside {commit}:{ROSETTA_CSV_REL}"
                )
            ca_map[ca_id] = config_id
            history_by_ca.setdefault(ca_id, []).append((commit, config_id))
        snapshots.append((commit, ca_map))

    base_csv_rows = _parse_csv_bytes(_git(repo_root, "show", f"{resolved_base}:{ROSETTA_CSV_REL}"))
    active_by_ca: dict[str, dict] = {}
    active_by_config: dict[str, str] = {}
    for row in base_csv_rows:
        ca_id = row["ca_id"]
        config_id = row["config_id"]
        if ca_id in active_by_ca:
            raise RegistryError(f"duplicate active ca_id {ca_id} in {ROSETTA_CSV_REL}")
        if config_id in active_by_config:
            raise RegistryError(f"duplicate active config_id {config_id} in {ROSETTA_CSV_REL}")
        if ca_id != legacy_hash_ca_id(config_id):
            raise RegistryError(
                f"active row {ca_id} ({config_id}) does not match expected legacy hash"
            )
        seen = history_by_ca[ca_id]
        first_commit, first_config = seen[0]
        last_commit, _ = seen[-1]
        active_by_ca[ca_id] = {
            "ca_id": ca_id,
            "original_config_id": first_config,
            "current_config_id": config_id,
            "issuance_origin": "grandfathered_active",
            "issuance_class": "confirmed_issued",
            "status": "active",
            "source_commit": first_commit,
            "last_seen_commit": last_commit,
            "evidence_ref": f"git:{ROSETTA_CSV_REL}@{resolved_base[:12]}",
            "issued_utc": _commit_utc(repo_root, first_commit, ts_cache),
        }
        active_by_config[config_id] = ca_id

    # Pool 2: historical/retired IDs present in earlier rosetta_cars.csv snapshots
    historical_by_ca: dict[str, dict] = {}
    for ca_id, seen in sorted(history_by_ca.items()):
        if ca_id in active_by_ca:
            continue
        first_commit, first_config = seen[0]
        last_commit, last_config = seen[-1]
        distinct_configs = sorted({cfg for _, cfg in seen})
        if len(distinct_configs) != 1:
            raise RegistryError(
                f"retired ca_id {ca_id} mapped to multiple configs in history: {distinct_configs}"
            )
        last_idx = csv_commits.index(last_commit)
        removed_commit = (
            csv_commits[last_idx + 1] if last_idx + 1 < len(csv_commits) else resolved_base
        )
        historical_by_ca[ca_id] = {
            "ca_id": ca_id,
            "original_config_id": first_config,
            "current_config_id": None,
            "issuance_origin": "retired_historical",
            "issuance_class": "confirmed_issued",
            "status": "retired",
            "source_commit": first_commit,
            "last_seen_commit": last_commit,
            "removed_in_commit": removed_commit,
            "evidence_ref": f"git:{ROSETTA_CSV_REL}@{first_commit[:12]}..{last_commit[:12]}",
            "issued_utc": _commit_utc(repo_root, first_commit, ts_cache),
        }

    # Pool 3: consolidated inventory merged_from hash candidates
    inv_commit = _git(
        repo_root, "log", "-n", "1", "--format=%H", resolved_base, "--", CONSOLIDATED_INVENTORY_REL
    ).strip()
    inv_data = json.loads(_git(repo_root, "show", f"{resolved_base}:{CONSOLIDATED_INVENTORY_REL}"))
    legacy_candidates_by_ca: dict[str, dict] = {}
    raw_legacy_count = 0
    for conf in sorted(inv_data.get("configurations") or [], key=lambda item: item["config_id"]):
        target_config_id = conf["config_id"]
        for old_id in conf.get("merged_from") or []:
            raw_legacy_count += 1
            legacy_ca_id = legacy_hash_ca_id(old_id)
            if legacy_ca_id in legacy_candidates_by_ca:
                existing = legacy_candidates_by_ca[legacy_ca_id]
                raise RegistryError(
                    f"hash collision inside merged_from pool: {legacy_ca_id} "
                    f"({existing['original_config_id']} vs {old_id})"
                )
            legacy_candidates_by_ca[legacy_ca_id] = {
                "ca_id": legacy_ca_id,
                "original_config_id": old_id,
                "current_config_id": None,
                "informational_surviving_config_id": target_config_id,
                "issuance_origin": "reserved_legacy_do_not_reuse",
                "issuance_class": "calculated_unissued_legacy_hash",
                "status": "reserved",
                "source_commit": inv_commit,
                "evidence_ref": f"git:{CONSOLIDATED_INVENTORY_REL}@{resolved_base[:12]}#merged_from",
                "issued_utc": _commit_utc(repo_root, inv_commit, ts_cache),
            }

    # Pool 4: published shadow temporary IDs leaked into docs/shadow/repair_queue.json
    shadow_commit = _git(
        repo_root, "log", "-n", "1", "--format=%H", resolved_base, "--", SHADOW_QUEUE_REL
    ).strip()
    rq_data = json.loads(_git(repo_root, "show", f"{resolved_base}:{SHADOW_QUEUE_REL}"))
    shadow_by_ca: dict[str, dict] = {}
    for entry in rq_data.get("queue") or []:
        ca_id = entry.get("ca_id")
        if not ca_id:
            continue
        if ca_id in shadow_by_ca:
            raise RegistryError(f"duplicate shadow ca_id {ca_id} in {SHADOW_QUEUE_REL}")
        shadow_by_ca[ca_id] = {
            "ca_id": ca_id,
            "original_config_id": entry.get("inventory_config_id"),
            "current_config_id": None,
            "issuance_origin": "reserved_shadow_leaked",
            "issuance_class": "leaked_shadow_ephemeral",
            "status": "reserved",
            "source_commit": shadow_commit,
            "evidence_ref": f"git:{SHADOW_QUEUE_REL}@{shadow_commit[:12]}",
            "issued_utc": _commit_utc(repo_root, shadow_commit, ts_cache),
        }

    return {
        "resolved_base_commit": resolved_base,
        "inventory_last_commit": inv_commit,
        "shadow_queue_commit": shadow_commit,
        "rosetta_csv_commits": csv_commits,
        "raw_legacy_count": raw_legacy_count,
        "active_rosetta": active_by_ca,
        "historical_retired_rosetta": historical_by_ca,
        "legacy_merged_from": legacy_candidates_by_ca,
        "published_shadow_leaked": shadow_by_ca,
    }


def detect_overlaps(pools: dict) -> list[dict]:
    """Detect and classify every overlap across the four identity pools before registration."""
    active = pools["active_rosetta"]
    historical = pools["historical_retired_rosetta"]
    legacy = pools["legacy_merged_from"]
    shadow = pools["published_shadow_leaked"]

    pool_map = {
        "active_rosetta": set(active),
        "historical_retired_rosetta": set(historical),
        "legacy_merged_from": set(legacy),
        "published_shadow_leaked": set(shadow),
    }

    all_ids = set().union(*pool_map.values())
    overlaps: list[dict] = []
    for ca_id in sorted(all_ids):
        members = [name for name, ids in pool_map.items() if ca_id in ids]
        if len(members) <= 1:
            continue
        # Only expected reconciliation overlap is retired_historical vs legacy_merged_from
        # where the exact same config_id was consolidated after earlier CSV issuance.
        if set(members) == {"historical_retired_rosetta", "legacy_merged_from"}:
            hist_cfg = historical[ca_id]["original_config_id"]
            leg_cfg = legacy[ca_id]["original_config_id"]
            if hist_cfg != leg_cfg:
                raise RegistryError(
                    f"hash collision across pools for {ca_id}: {hist_cfg!r} vs {leg_cfg!r}"
                )
            overlaps.append({
                "ca_id": ca_id,
                "original_config_id": hist_cfg,
                "pools": members,
                "resolved_origin": "retired_historical",
                "resolved_issuance_class": "confirmed_issued",
                "resolved_status": "retired",
                "informational_surviving_config_id": legacy[ca_id]["informational_surviving_config_id"],
                "note": (
                    "Confirmed issued in rosetta_cars.csv history before consolidation into "
                    f"{legacy[ca_id]['informational_surviving_config_id']}; preserved once as "
                    "retired_historical (neither duplicated nor auto-aliased)."
                ),
            })
        else:
            raise RegistryError(f"unexpected cross-pool overlap for {ca_id}: {members}")

    # Also fail closed if any active config_id equals any legacy merged_from old_id
    active_cfgs = {v["current_config_id"] for v in active.values()}
    legacy_old_cfgs = {v["original_config_id"] for v in legacy.values()}
    cfg_overlap = active_cfgs & legacy_old_cfgs
    if cfg_overlap:
        raise RegistryError(f"legacy merged_from config_id collides with active config: {sorted(cfg_overlap)}")

    return overlaps


def reconcile_pools(
    repo_root: Path = ROOT,
    base_commit: str = LIVE_LEDGER_COMMIT,
) -> tuple[dict, list[dict]]:
    """Produce the deterministic reconciliation manifest and ordered JSONL registry rows."""
    pools = collect_identity_pools(repo_root=repo_root, base_commit=base_commit)
    overlaps = detect_overlaps(pools)
    overlap_index = {item["ca_id"]: item for item in overlaps}

    active = pools["active_rosetta"]
    historical = pools["historical_retired_rosetta"]
    legacy = pools["legacy_merged_from"]
    shadow = pools["published_shadow_leaked"]

    ordered_entries: list[dict] = []
    for ca_id in sorted(active):
        ordered_entries.append({**active[ca_id], "overlap_pools": ["active_rosetta"]})
    for ca_id in sorted(historical):
        entry = {**historical[ca_id]}
        if ca_id in overlap_index:
            ov = overlap_index[ca_id]
            entry["overlap_pools"] = ov["pools"]
            entry["informational_surviving_config_id"] = ov["informational_surviving_config_id"]
            entry["note"] = ov["note"]
        else:
            entry["overlap_pools"] = ["historical_retired_rosetta"]
        ordered_entries.append(entry)
    for ca_id in sorted(legacy):
        if ca_id in overlap_index:
            continue
        ordered_entries.append({**legacy[ca_id], "overlap_pools": ["legacy_merged_from"]})
    for ca_id in sorted(shadow):
        ordered_entries.append({**shadow[ca_id], "overlap_pools": ["published_shadow_leaked"]})

    registry_rows: list[dict] = []
    manifest_entries: list[dict] = []
    seen_ca_ids: set[str] = set()
    for seq, item in enumerate(ordered_entries, start=1):
        ca_id = item["ca_id"]
        if ca_id in seen_ca_ids:
            raise RegistryError(f"duplicate ca_id during sequence assignment: {ca_id}")
        seen_ca_ids.add(ca_id)
        origin = item["issuance_origin"]
        expected_class, expected_status = ORIGIN_TO_CLASS_AND_STATUS[origin]
        if item["issuance_class"] != expected_class or item["status"] != expected_status:
            raise RegistryError(f"inconsistent origin/class/status for {ca_id}")

        registry_rows.append({
            "seq": seq,
            "ca_id": ca_id,
            "origin": origin,
            "issuance_class": expected_class,
            "status": expected_status,
            "initial_config_id": item["original_config_id"],
            "current_config_id": item["current_config_id"],
            "source_commit": item["source_commit"],
            "evidence_ref": item["evidence_ref"],
            "issued_utc": item["issued_utc"],
        })
        manifest_entry = {
            "seq": seq,
            "ca_id": ca_id,
            "original_config_id": item["original_config_id"],
            "current_config_id": item["current_config_id"],
            "issuance_origin": origin,
            "issuance_class": expected_class,
            "status": expected_status,
            "source_commit": item["source_commit"],
            "evidence_ref": item["evidence_ref"],
            "overlap_pools": item["overlap_pools"],
        }
        if "informational_surviving_config_id" in item:
            manifest_entry["informational_surviving_config_id"] = item["informational_surviving_config_id"]
        if "removed_in_commit" in item:
            manifest_entry["removed_in_commit"] = item["removed_in_commit"]
        if "note" in item:
            manifest_entry["note"] = item["note"]
        manifest_entries.append(manifest_entry)

    counts = {
        "active_rosetta_preserved": len(active),
        "historical_retired_preserved": len(historical),
        "total_confirmed_issued_permanent_ids": len(active) + len(historical),
        "legacy_merged_from_total_candidates": pools["raw_legacy_count"],
        "legacy_merged_from_non_overlapping_reserved": sum(
            1 for r in registry_rows if r["origin"] == "reserved_legacy_do_not_reuse"
        ),
        "shadow_leaked_reserved": len(shadow),
        "cross_pool_overlaps": len(overlaps),
        "id_collisions": 0,
        "total_registry_entries": len(registry_rows),
        "pending_aliases_activated": 0,
        "highest_seq": len(registry_rows),
        "next_permanent_ca_id_preview": f"ca.v2.{len(registry_rows) + 1:012d}",
    }

    manifest = {
        "schema": "carautopsy.fingerprint.identity_manifest.v1",
        "work_order": "R-IDENTITY-002",
        "pinned_references": {
            "reference_main_commit": REFERENCE_MAIN_COMMIT,
            "prerequisite_prs": PREREQUISITE_PRS,
            "live_ledger_commit": pools["resolved_base_commit"],
            "frozen_spec_commit": FROZEN_SPEC_COMMIT,
            "inventory_last_commit": pools["inventory_last_commit"],
            "shadow_queue_commit": pools["shadow_queue_commit"],
        },
        "counts": counts,
        "overlaps": overlaps,
        "entries": manifest_entries,
    }
    return manifest, registry_rows


def load_registry_jsonl(path: Path) -> list[dict]:
    """Read and validate a deterministic ``ca_id_registry.jsonl`` snapshot."""
    lines = path.read_text(encoding="utf-8").splitlines()
    entries: list[dict] = []
    seen_seqs: set[int] = set()
    seen_ids: set[str] = set()
    seen_active_configs: set[str] = set()
    for idx, line in enumerate(lines, start=1):
        if not line.strip():
            raise RegistryError(f"blank line in {path} at line {idx}")
        row = json.loads(line)
        seq = row.get("seq")
        ca_id = row.get("ca_id")
        origin = row.get("origin")
        if not isinstance(seq, int) or seq <= 0 or seq in seen_seqs:
            raise RegistryError(f"invalid or duplicate seq at line {idx}: {seq!r}")
        if not isinstance(ca_id, str) or not ca_id.startswith("ca.") or ca_id != ca_id.lower():
            raise RegistryError(f"invalid ca_id at line {idx}: {ca_id!r}")
        if ca_id.startswith("ca.tmp."):
            raise RegistryError(f"prohibited temporary ca.tmp.* id in permanent registry: {ca_id}")
        if ca_id in seen_ids:
            raise RegistryError(f"duplicate ca_id in registry: {ca_id}")
        if origin not in ORIGIN_TO_CLASS_AND_STATUS:
            raise RegistryError(f"unknown origin at line {idx}: {origin!r}")
        exp_class, exp_status = ORIGIN_TO_CLASS_AND_STATUS[origin]
        if row.get("issuance_class") != exp_class:
            raise RegistryError(f"invalid issuance_class for {ca_id}: {row.get('issuance_class')!r}")
        if row.get("status") not in (exp_status, "retired"):
            raise RegistryError(f"invalid status for {ca_id}: {row.get('status')!r}")
        if origin == "reserved_legacy_do_not_reuse" and row.get("current_config_id") is not None:
            raise RegistryError(f"reserved legacy hash must not hold an active config_id: {ca_id}")
        if row.get("current_config_id") is not None:
            cfg = row["current_config_id"]
            if cfg in seen_active_configs:
                raise RegistryError(f"duplicate active current_config_id in registry: {cfg}")
            seen_active_configs.add(cfg)
        seen_seqs.add(seq)
        seen_ids.add(ca_id)
        entries.append(row)
    return entries


def verify_publication_rights(
    registry_rows: list[dict],
    manifest: dict | None = None,
) -> list[str]:
    """Verify neither the registry JSONL nor the manifest exports restricted source/commercial bytes."""
    violations: list[str] = []
    allowed_registry_keys = {
        "seq", "ca_id", "origin", "issuance_class", "status",
        "initial_config_id", "current_config_id", "source_commit", "evidence_ref", "issued_utc",
    }
    for row in registry_rows:
        extra = set(row) - allowed_registry_keys
        if extra:
            violations.append(f"{row.get('ca_id')}: unexpected keys {sorted(extra)}")
        for k, v in row.items():
            if isinstance(v, str) and _FORBIDDEN_TEXT_RE.search(v):
                violations.append(f"{row.get('ca_id')}.{k}: forbidden pattern in value")
        if str(row.get("ca_id") or "").startswith("ca.tmp."):
            violations.append(f"{row.get('ca_id')}: temporary ca.tmp.* leaked to registry")

    if manifest is not None:
        raw = json.dumps(manifest, ensure_ascii=False, sort_keys=True)
        if _FORBIDDEN_TEXT_RE.search(raw):
            violations.append("manifest contains forbidden URL/restricted/secret pattern")
        if int(manifest.get("counts", {}).get("pending_aliases_activated", 0)) != 0:
            violations.append("manifest reports activated aliases")
    return violations


def write_artifacts(
    manifest: dict,
    registry_rows: list[dict],
    manifest_path: Path = DEFAULT_MANIFEST_JSON,
    registry_path: Path = DEFAULT_REGISTRY_JSONL,
) -> None:
    violations = verify_publication_rights(registry_rows, manifest)
    if violations:
        raise RegistryError("publication-rights check failed: " + "; ".join(violations))
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    registry_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(
        json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    jsonl_text = "".join(
        json.dumps(row, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n"
        for row in registry_rows
    )
    registry_path.write_text(jsonl_text, encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build/verify FINGERPRINT permanent CA ID registry")
    parser.add_argument("command", choices=["build", "verify"])
    parser.add_argument("--base-commit", default=LIVE_LEDGER_COMMIT)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST_JSON)
    parser.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY_JSONL)
    args = parser.parse_args(argv)

    manifest, registry_rows = reconcile_pools(ROOT, base_commit=args.base_commit)
    if args.command == "build":
        write_artifacts(manifest, registry_rows, args.manifest, args.registry)
        print(json.dumps(manifest["counts"], indent=2, sort_keys=True))
        return 0

    existing_rows = load_registry_jsonl(args.registry)
    existing_manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    if existing_rows != registry_rows:
        raise RegistryError(f"{args.registry} does not match deterministic reconciliation")
    if existing_manifest != manifest:
        raise RegistryError(f"{args.manifest} does not match deterministic reconciliation")
    violations = verify_publication_rights(existing_rows, existing_manifest)
    if violations:
        raise RegistryError("publication-rights check failed: " + "; ".join(violations))
    print(json.dumps(existing_manifest["counts"], indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
