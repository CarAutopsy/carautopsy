"""Vendor the exact DACH-010-R1 ledger dependencies for DACH-012 (reproducible).

Copies the ledger data files the live ledger service needs from a checkout of
ledger head 443fed8f (PR #432) into ``apps/api/live_ledger/snapshot/``,
mirroring the ledger layout so ``rosetta_engine_bridge.load_population``
works unchanged against the snapshot root. The consolidated inventory is
subset to the configurations referenced by the 612 assessed AT/DE census
pairs (full config objects, original order); every other file is copied
byte-for-byte (LF-normalised). ``snapshot/PROVENANCE.json`` records the
ledger head and the LF SHA-256 of every source and snapshot file.

Usage:
    python scripts/dach012_vendor_ledger.py --ledger-root <LEDGER_443_CHECKOUT>

Re-running against the same ledger head reproduces identical snapshot bytes.
No machine-specific paths are recorded in the manifest.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = ROOT / "apps" / "api" / "live_ledger" / "snapshot"
LEDGER_HEAD = "443fed8fe8f33d35cfe00a02967b704bb8eab41e"

# Ledger-relative files copied verbatim (LF-normalised) into the snapshot.
COPY_FILES = (
    "data/research/price_atlas/b001_census.json",
    "data/research/price_atlas/dach007/configuration_readiness.jsonl",
    "data/research/price_atlas/dach007/pricing_resolution.jsonl",
    "data/research/price_atlas/dach007/unresolved_fields.jsonl",
    "data/research/price_atlas/dach_readiness.json",
    "data/research/price_atlas/dach010_r1/adapter_results.jsonl",
    "data/research/price_atlas/dach010_r1/summary.json",
    "ROSETTA-9.json",
)
# Code modules vendored into scripts/ from the same ledger head (copied by
# `git checkout <LEDGER_HEAD> -- scripts/tco_adapter.py
# scripts/rosetta_engine_bridge.py scripts/dach009_replay.py`); the manifest
# hashes the copies in this tree so drift is detectable.
CODE_FILES = (
    "scripts/tco_adapter.py",
    "scripts/rosetta_engine_bridge.py",
    "scripts/dach009_replay.py",
)


class VendorError(RuntimeError):
    pass


def _lf_sha256(data: bytes) -> str:
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def _git_head(repo: Path) -> str | None:
    proc = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"],
                          capture_output=True, text=True)
    return proc.stdout.strip() if proc.returncode == 0 else None


def vendor(ledger_root: Path, expect_head: str = LEDGER_HEAD) -> dict:
    ledger_root = Path(ledger_root).resolve()
    actual = _git_head(ledger_root)
    if actual is not None and expect_head and actual != expect_head:
        raise VendorError(f"LEDGER_HEAD_DRIFT: {actual} != {expect_head}")
    if actual is None and expect_head:
        raise VendorError(
            "ledger root has no git HEAD; refusing unverified vendoring "
            "(export the exact ledger head tree and pass --expect-ledger-head '')")

    census = json.loads((ledger_root / COPY_FILES[0]).read_text(encoding="utf-8"))
    pairs = [p for p in census.get("pairs") or []
             if p.get("section") == "new" and p.get("target_market") in ("AT", "DE")]
    wanted_configs = {p["config_id"] for p in pairs}
    inventory_path = ledger_root / "data/inventory/consolidated_vehicle_inventory.json"
    inventory_raw = inventory_path.read_bytes()
    inventory = json.loads(inventory_raw.decode("utf-8"))
    all_configs = inventory.get("configurations") or []
    subset = [c for c in all_configs if c.get("config_id") in wanted_configs]
    if {c.get("config_id") for c in subset} != wanted_configs:
        raise VendorError("SNAPSHOT_SUBSET_INCOMPLETE: census config missing from inventory")

    files = []
    for relative in COPY_FILES:
        raw = (ledger_root / relative).read_bytes()
        dest = SNAPSHOT / relative
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(raw.replace(b"\r\n", b"\n"))
        files.append({
            "source_path": relative, "snapshot_path": relative,
            "source_sha256_lf": _lf_sha256(raw),
            "snapshot_sha256_lf": _lf_sha256(dest.read_bytes()),
            "bytes_lf": len(dest.read_bytes()),
        })

    dest_inv = SNAPSHOT / "data/inventory/consolidated_vehicle_inventory.json"
    dest_inv.parent.mkdir(parents=True, exist_ok=True)
    subset_doc = {
        "configurations": subset,
        "family_gaps": [],
        "summary": {
            "note": ("DACH-012 snapshot subset: configurations referenced by the "
                     "612 assessed AT/DE census pairs, copied unchanged from the "
                     "ledger inventory at the ledger head in PROVENANCE.json. "
                     "Not a replacement catalogue and not for publication."),
            "subset_configurations": len(subset),
            "source_unique_configurations": (inventory.get("summary") or {}).get(
                "unique_configurations"),
        },
    }
    dest_inv.write_text(json.dumps(subset_doc, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                        encoding="utf-8", newline="\n")
    files.append({
        "source_path": "data/inventory/consolidated_vehicle_inventory.json",
        "snapshot_path": "data/inventory/consolidated_vehicle_inventory.json",
        "source_sha256_lf": _lf_sha256(inventory_raw),
        "snapshot_sha256_lf": _lf_sha256(dest_inv.read_bytes()),
        "bytes_lf": len(dest_inv.read_bytes()),
        "subset_configurations": len(subset),
        "source_configurations": len(all_configs),
    })

    code_files = []
    for relative in CODE_FILES:
        path = ROOT / relative
        if not path.is_file():
            raise VendorError(f"vendored code file missing in this tree: {relative}")
        code_files.append({
            "path": relative,
            "sha256_lf": _lf_sha256(path.read_bytes()),
            "source_ledger_head": expect_head,
        })

    manifest = {
        "schema_version": "dach012-ledger-snapshot-provenance-v1",
        "ledger_head": expect_head or actual,
        "ledger_repository": "CarAutopsy/carautopsy",
        "ledger_branch": "fix/dach007-owner-policy (PR #432)",
        "generated_by": "scripts/dach012_vendor_ledger.py",
        "assessed_pairs": {"total": len(pairs),
                           "AT": sum(1 for p in pairs if p["target_market"] == "AT"),
                           "DE": sum(1 for p in pairs if p["target_market"] == "DE"),
                           "unique_ca_ids": len({p["ca_id"] for p in pairs}),
                           "unique_config_ids": len(wanted_configs)},
        "files": files,
        "code_files_vendored_from_ledger_head": code_files,
        "notes": [
            "Research-only local snapshot; publishable=false for every record.",
            "Inventory is subset to the 612 assessed pairs; config objects are unchanged.",
            "Snapshot files are server-side only and are never served as static assets.",
        ],
    }
    (SNAPSHOT / "PROVENANCE.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8", newline="\n")
    return manifest


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ledger-root", type=Path, required=True)
    parser.add_argument("--expect-ledger-head", default=LEDGER_HEAD)
    args = parser.parse_args(argv)
    try:
        manifest = vendor(args.ledger_root, args.expect_ledger_head)
    except (VendorError, OSError, json.JSONDecodeError) as exc:
        print(f"DACH012_VENDOR_FAILED: {exc}", file=sys.stderr)
        return 2
    print(json.dumps({
        "ledger_head": manifest["ledger_head"],
        "assessed_pairs": manifest["assessed_pairs"],
        "files": len(manifest["files"]),
        "snapshot": str(SNAPSHOT.relative_to(ROOT)),
    }, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
