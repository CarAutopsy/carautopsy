"""End-to-end offline DATA BRIDGE pipeline rehearsal over synthetic fixtures (A30).

Demonstrates the five offline stages cleanly without network calls, source
activations, automatic promotions, or writes inside ``catalog/`` or ``staging/``:
1. ``research_input`` (bounded read + SHA-256 verification)
2. ``normalization`` (Qwen/Mistral mapping into common observation contract)
3. ``identity_reconciliation`` (Tier-1 TVV / Tier-2 canonical_key via catalog_quality)
4. ``evidence_review`` (7-state deterministic acceptance queue triage)
5. ``staging_proposal`` (staging-ready candidate bundle + before/after catalog SHA-256)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import stat
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
for _path in (str(SCRIPTS), str(ROOT)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import catalog_quality  # noqa: E402

SCHEMA_VERSION = "1.0"
MAX_FILE_BYTES = 10 * 1024 * 1024
MAX_RECORDS = 1_000


class OfflineRehearsalError(ValueError):
    """Fail-closed error for the end-to-end offline rehearsal."""


def _norm(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "").strip())


def _no_duplicate_json_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    obj: dict[str, Any] = {}
    for key, val in pairs:
        if key in obj:
            raise OfflineRehearsalError(f"Duplicate JSON object key detected: {key}")
        obj[key] = val
    return obj


def guard_safe_path(
    path: Path,
    *,
    is_output: bool = False,
    allow_existing_output: bool = False,
    root: Path = ROOT,
) -> Path:
    if path.exists():
        st = path.lstat()
        if stat.S_ISLNK(st.st_mode):
            raise OfflineRehearsalError("Refusing symlink path")
        if is_output and not allow_existing_output:
            raise OfflineRehearsalError("Refusing to overwrite existing output path")
    resolved = path.resolve()
    if is_output:
        for protected in ("catalog", "staging"):
            base = (root / protected).resolve()
            if resolved == base or base in resolved.parents:
                raise OfflineRehearsalError(f"Refusing write inside protected directory '{protected}/'")
    return resolved


def read_bounded_json(path: Path, *, max_bytes: int = MAX_FILE_BYTES, root: Path = ROOT) -> tuple[Any, str]:
    guard_safe_path(path, is_output=False, root=root)
    if not path.exists():
        raise OfflineRehearsalError(f"Input file does not exist: {path}")
    st_link = path.lstat()
    if stat.S_ISLNK(st_link.st_mode) or not stat.S_ISREG(st_link.st_mode):
        raise OfflineRehearsalError("Input path must be a regular non-symlink file")
    with path.open("rb") as fh:
        if not stat.S_ISREG(os.fstat(fh.fileno()).st_mode):
            raise OfflineRehearsalError("Input descriptor is not a regular file")
        raw = fh.read(max_bytes + 1)
    if len(raw) > max_bytes:
        raise OfflineRehearsalError("Input exceeds MAX_FILE_BYTES")
    if not raw.strip():
        raise OfflineRehearsalError("Input file is empty")
    try:
        parsed = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_no_duplicate_json_pairs)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise OfflineRehearsalError("Malformed UTF-8/JSON input") from exc
    return parsed, hashlib.sha256(raw).hexdigest()


def run_offline_rehearsal(
    input_path: Path,
    *,
    catalog_dir: Path = ROOT / "catalog" / "variants",
    root: Path = ROOT,
) -> dict[str, Any]:
    """Execute all five offline stages and verify catalog/variants/ immutability."""
    before_records = catalog_quality.load_catalog(catalog_dir)
    before_sha256 = catalog_quality.catalog_sha256(before_records)

    # Stage 1: Research Input
    payload, input_sha = read_bounded_json(input_path, root=root)
    raw_items = payload.get("research_inputs") if isinstance(payload, dict) else None
    if not isinstance(raw_items, list) or not raw_items or len(raw_items) > MAX_RECORDS:
        raise OfflineRehearsalError("Fixture must define 1..MAX_RECORDS items in 'research_inputs'")

    # Stage 2: Normalization (synthetic Qwen/Mistral inputs -> common observation)
    normalized: list[dict[str, Any]] = []
    for idx, item in enumerate(raw_items):
        if not isinstance(item, dict):
            raise OfflineRehearsalError(f"Item {idx} must be a dict")
        ident = item.get("identity") if isinstance(item.get("identity"), dict) else {}
        canon = catalog_quality.normalize_identity({"identity": ident}, variant_id=str(item.get("record_id") or idx))
        specs = item.get("specs") if isinstance(item.get("specs"), dict) else {}
        tvv = item.get("tvv") if isinstance(item.get("tvv"), dict) else {}
        normalized.append({
            "observation_id": _norm(item.get("record_id")) or f"syn-{idx}",
            "upstream_format": _norm(item.get("upstream_format")) or "unknown",
            "market": _norm(item.get("market")).upper(),
            "tvv": tvv,
            "canonical_identity": canon,
            "specs": {**specs, "own_weight_kg": None},
            "price": item.get("price") if isinstance(item.get("price"), dict) else {},
            "sources": item.get("sources") if isinstance(item.get("sources"), list) else [],
            "rights": item.get("rights") if isinstance(item.get("rights"), dict) else {},
            "conflicts": item.get("conflicts") if isinstance(item.get("conflicts"), list) else [],
            "raw_sha256": hashlib.sha256(json.dumps(item, sort_keys=True).encode("utf-8")).hexdigest(),
        })

    # Stage 3: Identity Reconciliation (Tier-1 TVV else Tier-2 canonical key)
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for obs in normalized:
        tvv = obs["tvv"]
        ta, var, ver = _norm(tvv.get("type_approval_number")), _norm(tvv.get("variant_code")), _norm(tvv.get("version_code"))
        pt = obs["canonical_identity"].get("powertrain") or "unknown"
        if ta and var and ver:
            key = f"tvv:{ta}|{var}|{ver}:{pt}"
        else:
            key = f"commercial:{obs['canonical_identity']['canonical_key']}:{pt}"
        groups[key].append(obs)

    reconciled_groups = [
        {
            "group_key": k,
            "markets": sorted({o["market"] for o in grp if o["market"]}),
            "observation_ids": [o["observation_id"] for o in grp],
            "at_eigengewicht_kg": None,
        }
        for k, grp in sorted(groups.items())
    ]

    # Stage 4: Evidence Review Triage
    reviews: list[dict[str, Any]] = []
    accepted_for_staging: list[dict[str, Any]] = []
    for obs in normalized:
        canon = obs["canonical_identity"]
        rights = obs["rights"]
        if not obs["market"] or not canon.get("make_slug") or not canon.get("model_slug"):
            state = "SCHEMA_INVALID"
        elif not catalog_quality.has_sufficient_identity(canon):
            state = "AMBIGUOUS_IDENTITY"
        elif not obs["sources"]:
            state = "MISSING_EVIDENCE"
        elif obs["conflicts"]:
            state = "CONFLICTING_OBSERVATIONS"
        elif rights.get("owner_reviewed") is not True or not rights.get("rights_cleared"):
            state = "RIGHTS_PENDING"
        else:
            state = "ACCEPTED_EVIDENCE"
            accepted_for_staging.append(obs)
        reviews.append({
            "observation_id": obs["observation_id"],
            "review_state": state,
            "auto_promote": False,
        })

    # Stage 5: Staging Proposal (non-mutating candidate list only)
    staging_proposals = [
        {
            "proposal_id": f"staging-prop-{obs['observation_id']}",
            "canonical_key": obs["canonical_identity"]["canonical_key"],
            "market": obs["market"],
            "at_eigengewicht_kg": None,
            "evidence_class": "STAGED_CANDIDATE_NOT_CATALOG_PROMOTED",
            "requires_owner_go": True,
        }
        for obs in accepted_for_staging
    ]

    after_records = catalog_quality.load_catalog(catalog_dir)
    after_sha256 = catalog_quality.catalog_sha256(after_records)
    if before_sha256 != after_sha256:
        raise OfflineRehearsalError("Production catalog mutated unexpectedly during offline rehearsal!")

    return {
        "schema_version": SCHEMA_VERSION,
        "rehearsal": "data-bridge-end-to-end-offline",
        "network_calls": 0,
        "catalog_writes": 0,
        "auto_promoted": False,
        "verified_retrieval_available": bool(catalog_quality.GATES.get("VERIFIED_RETRIEVAL_AVAILABLE", False)),
        "stages_executed": [
            "research_input",
            "normalization",
            "identity_reconciliation",
            "evidence_review",
            "staging_proposal",
        ],
        "catalog_integrity": {
            "record_count": len(before_records),
            "before_sha256": before_sha256,
            "after_sha256": after_sha256,
            "catalog_unchanged": before_sha256 == after_sha256,
        },
        "stage_outputs": {
            "research_input": {"input_sha256": input_sha, "raw_count": len(raw_items)},
            "normalization": {"normalized_count": len(normalized)},
            "identity_reconciliation": {"group_count": len(reconciled_groups), "groups": reconciled_groups},
            "evidence_review": {"reviews": reviews},
            "staging_proposal": {"proposal_count": len(staging_proposals), "proposals": staging_proposals},
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)

    out_path = guard_safe_path(args.out, is_output=True, allow_existing_output=False)
    report = run_offline_rehearsal(args.input)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"data_bridge_offline_rehearsal: proposals={report['stage_outputs']['staging_proposal']['proposal_count']} catalog_unchanged={report['catalog_integrity']['catalog_unchanged']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
