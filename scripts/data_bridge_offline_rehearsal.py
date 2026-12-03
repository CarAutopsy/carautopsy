"""End-to-end offline DATA BRIDGE combined integration rehearsal (A30).

Actually imports and invokes the real downstream/upstream pipeline modules
with zero duplicated mock logic and zero catalog/staging writes:
- Stage 1 (``research_input``): bounded read + **A28** ``validate_source_permissions``
- Stage 2 (``normalization``): **A26** ``motor_atlas_normalizer``
- Stage 3 (``identity_reconciliation``): **A23** ``cross_source_reconciliation``
- Stage 4 (``evidence_review``): **A27** ``research_acceptance_queue``
- Stage 5 (``staging_proposal``): fail-closed staging gate + before/after catalog SHA-256

Requires merge/stack dependencies: PRs #244 (A23), #245 (A26), #246 (A28), #247 (A27).
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import re
import stat
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
for _path in (str(SCRIPTS), str(ROOT)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import catalog_quality  # noqa: E402
import cross_source_reconciliation  # noqa: E402
import motor_atlas_normalizer  # noqa: E402
import research_acceptance_queue  # noqa: E402
import validate_source_permissions  # noqa: E402

SCHEMA_VERSION = "2.0"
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


def _adapt_a26_to_a23_record(obs: dict[str, Any]) -> dict[str, Any] | None:
    """Adapt an A26 normalized observation into A23's exact input contract when eligible.

    Only records with unique IDs, A23-supported markets/currencies, non-empty
    field provenance, and owner-reviewed candidate annotations enter A23
    reconciliation as ``MOTOR_ATLAS``; unreviewed/incomplete records remain
    quarantined in ``excluded_from_reconciliation``.
    """
    market = _norm(obs.get("market")).upper()
    if market not in cross_source_reconciliation.MARKET_CURRENCY:
        return None
    fprov = obs.get("field_provenance") if isinstance(obs.get("field_provenance"), dict) else {}
    rights = obs.get("rights") if isinstance(obs.get("rights"), dict) else {}
    raw = obs.get("raw_payload") if isinstance(obs.get("raw_payload"), dict) else {}
    raw_rights = raw.get("rights") if isinstance(raw.get("rights"), dict) else {}
    if not fprov or raw_rights.get("owner_reviewed") is not True:
        return None

    o = obs.get("observations") or {}
    ident = obs.get("identity") or {}
    specs: dict[str, Any] = {}
    power = o.get("power") if isinstance(o.get("power"), dict) else {}
    masses = o.get("masses") if isinstance(o.get("masses"), dict) else {}

    mapping = (
        ("continuous_power_30min_kw", power.get("continuous_power_30min_kw")),
        ("peak_power_kw", power.get("peak_power_kw")),
        ("engine_displacement_cm3", o.get("displacement_cm3")),
        ("mass_in_running_order_kg", masses.get("mass_in_running_order_kg")),
        ("max_permissible_mass_kg", masses.get("max_permissible_mass_kg")),
        ("wltp_electric_wh_km", o.get("wltp_consumption_wh_km")),
        ("wltp_fuel_l_per_100km", o.get("wltp_consumption_l_100km")),
        ("co2_wltp_gpkm", o.get("co2_wltp_gpkm")),
    )
    for k, val in mapping:
        if val is not None:
            specs[k] = val

    prov_by_field = {
        field_key: {"review_status": "owner_reviewed", "binding": field_val}
        for field_key, field_val in fprov.items()
    }

    price_payload = None
    expected_cur = cross_source_reconciliation.MARKET_CURRENCY[market]
    pblock = o.get("price") if isinstance(o.get("price"), dict) else {}
    if o.get("list_price_minor") is not None and pblock.get("currency") == expected_cur:
        price_payload = {
            "market": market,
            "currency": expected_cur,
            "list_price_minor": o["list_price_minor"],
            "price_as_of": pblock.get("price_date"),
            "price_tier": pblock.get("price_class"),
        }

    rec: dict[str, Any] = {
        "record_id": obs["observation_id"],
        "source_system": "MOTOR_ATLAS",
        "market": market,
        "measurement_cycle": "WLTP",
        "evidence_status": "accepted",
        "provenance_by_field": prov_by_field,
        "provenance": {"evidence_class": "UNVERIFIED_RESEARCH_OBSERVATION"},
        "identity": {
            "make": ident.get("make"),
            "model": ident.get("model"),
            "generation": ident.get("generation"),
            "variant_name": ident.get("trim"),
            "model_year_from": ident.get("model_year"),
            "powertrain": ident.get("powertrain"),
        },
        "specifications": specs,
    }
    if isinstance(raw.get("tvv"), dict):
        rec["tvv"] = raw["tvv"]
    mass_defs: dict[str, str] = {}
    if masses.get("mass_in_running_order_kg") is not None and masses.get("curb_mass_basis"):
        mass_defs["mass_in_running_order_kg"] = str(masses["curb_mass_basis"])
    if masses.get("max_permissible_mass_kg") is not None:
        mass_defs["max_permissible_mass_kg"] = "gross_vehicle_weight_synthetic"
    if mass_defs:
        rec["mass_definitions"] = mass_defs
    if price_payload is not None:
        rec["price"] = price_payload
    if rights.get("rights_status"):
        rec["notes"] = f"rights_status={rights['rights_status']}"
    return rec


def run_offline_rehearsal(
    input_path: Path,
    *,
    evaluation_date: str | datetime.date,
    manifest_path: Path | None = None,
    catalog_dir: Path | None = None,
    root: Path = ROOT,
) -> dict[str, Any]:
    """Execute all five real offline DATA BRIDGE stages without catalog mutations."""
    cat_dir = catalog_dir if catalog_dir is not None else (root / "catalog" / "variants")
    man_path = manifest_path if manifest_path is not None else (root / "docs" / "data-sources" / "source-permission-manifest.json")
    doc_path = root / "docs" / "data-sources" / "SOURCE_PERMISSION_MANIFEST.md"

    before_records = catalog_quality.load_catalog(cat_dir)
    before_sha256 = catalog_quality.catalog_sha256(before_records)

    # Stage 1: Bounded research input + A28 Source Permission Manifest Enforcement
    manifest_errors = validate_source_permissions.validate_permission_manifest(man_path, doc_path)
    if manifest_errors:
        raise OfflineRehearsalError(f"Permission manifest validation failed: {'; '.join(manifest_errors)}")
    manifest_data = json.loads(man_path.read_text(encoding="utf-8"))
    datasets_by_id = {d["dataset_id"]: d for d in manifest_data["datasets"]}

    permission_checks: dict[str, Any] = {}
    for ds_id in ("motor-atlas-research", "nl-rdw-open-data", "eea-co2-mrv", "oem-pricelists-at-de"):
        entry = datasets_by_id[ds_id]
        auth_ok, auth_reason = validate_source_permissions.is_action_authorized(
            entry, "retrieval", evaluation_date=evaluation_date
        )
        policy_ok, policy_reason = validate_source_permissions.evaluate_policy_admissibility(
            entry, "processing", evaluation_date=evaluation_date
        )
        if auth_ok:
            raise OfflineRehearsalError(f"Unexpected runtime authorization for '{ds_id}' offline!")
        permission_checks[ds_id] = {
            "runtime_retrieval_authorized": auth_ok,
            "runtime_reason": auth_reason,
            "advisory_processing_admissible": policy_ok,
            "advisory_reason": policy_reason,
        }

    payload, input_sha = read_bounded_json(input_path, root=root)
    if not isinstance(payload, dict):
        raise OfflineRehearsalError("Fixture root must be a JSON object")
    raw_items = payload.get("research_inputs")
    if not isinstance(raw_items, list) or not raw_items or len(raw_items) > MAX_RECORDS:
        raise OfflineRehearsalError("Fixture must define 1..MAX_RECORDS items in 'research_inputs'")
    existing_ids = set(payload.get("existing_ids") or ())
    regulatory_records = payload.get("regulatory_corroboration") if isinstance(payload.get("regulatory_corroboration"), list) else []

    # Stage 2: A26 MOTOR ATLAS Normalization (real module call)
    a26_result = motor_atlas_normalizer.normalize_motor_atlas_payload(raw_items, artifact_sha256=input_sha)
    normalized = a26_result["observations"]

    # Stage 4 (triage all items via A27 first so duplicate/missing/rights state is visible)
    a27_inputs: list[dict[str, Any]] = []
    for obs, raw_rec in zip(normalized, raw_items):
        obs_copy = json.loads(json.dumps(obs))
        raw_rights = raw_rec.get("rights") if isinstance(raw_rec.get("rights"), dict) else {}
        if raw_rights:
            obs_copy["rights"] = {**obs_copy["rights"], **raw_rights}
        a27_inputs.append(obs_copy)

    a27_report = research_acceptance_queue.evaluate_queue(a27_inputs, existing_ids=existing_ids)
    a27_by_idx = {i: item for i, item in enumerate(a27_report["items"])}

    # Stage 3: A23 Cross-Source Reconciliation (real module call on unique, provenance-bound records + RDW/EEA)
    a23_records: list[dict[str, Any]] = list(regulatory_records)
    excluded_from_a23: list[dict[str, str]] = []
    seen_a23_ids: set[str] = {str(r.get("record_id") or "") for r in regulatory_records}
    for idx, obs in enumerate(normalized):
        obs_id = obs["observation_id"]
        q_state = a27_by_idx[idx]["state"]
        if obs_id in seen_a23_ids or q_state == "DUPLICATE_ID":
            excluded_from_a23.append({"observation_id": obs_id, "reason": f"queue_state={q_state}"})
            continue
        adapted = _adapt_a26_to_a23_record({**obs, "raw_payload": {**raw_items[idx]}})
        if adapted is None:
            excluded_from_a23.append({"observation_id": obs_id, "reason": f"ineligible_for_a23 (queue_state={q_state})"})
            continue
        seen_a23_ids.add(obs_id)
        a23_records.append(adapted)

    a23_report = cross_source_reconciliation.reconcile_sources(a23_records)

    # Stage 5: Fail-closed Staging Proposal Gate
    accepted_staging_proposals: list[dict[str, Any]] = []
    review_candidates: list[dict[str, Any]] = []
    motor_atlas_auth, _ = validate_source_permissions.is_action_authorized(
        datasets_by_id["motor-atlas-research"], "processing", evaluation_date=evaluation_date
    )

    for idx, obs in enumerate(normalized):
        q_item = a27_by_idx[idx]
        if q_item["state"] == "ACCEPTED_EVIDENCE" and motor_atlas_auth:
            accepted_staging_proposals.append({
                "proposal_id": f"staging-prop-{obs['observation_id']}",
                "canonical_key": obs["canonical_identity"]["canonical_key"],
                "market": obs["market"],
                "at_eigengewicht_kg": None,
                "canonical_record_sha256": obs["canonical_record_sha256"],
            })
        elif q_item["state"] == "REVIEW_CANDIDATE":
            review_candidates.append({
                "observation_id": obs["observation_id"],
                "canonical_key": obs["canonical_identity"]["canonical_key"],
                "market": obs["market"],
                "state": "REVIEW_CANDIDATE",
                "at_eigengewicht_kg": None,
                "requires_authenticated_authority": True,
            })

    after_records = catalog_quality.load_catalog(cat_dir)
    after_sha256 = catalog_quality.catalog_sha256(after_records)
    if before_sha256 != after_sha256:
        raise OfflineRehearsalError("Production catalog mutated unexpectedly during offline rehearsal!")

    return {
        "schema_version": SCHEMA_VERSION,
        "rehearsal": "data-bridge-end-to-end-offline-integrated",
        "evaluation_date": str(evaluation_date),
        "network_calls": 0,
        "catalog_writes": 0,
        "auto_promoted": False,
        "verified_retrieval_available": bool(catalog_quality.GATES.get("VERIFIED_RETRIEVAL_AVAILABLE", False)),
        "invoked_modules": {
            "A28": "validate_source_permissions.validate_permission_manifest + is_action_authorized",
            "A26": "motor_atlas_normalizer.normalize_motor_atlas_payload",
            "A23": "cross_source_reconciliation.reconcile_sources",
            "A27": "research_acceptance_queue.evaluate_queue",
        },
        "catalog_integrity": {
            "record_count": len(before_records),
            "before_sha256": before_sha256,
            "after_sha256": after_sha256,
            "catalog_unchanged": before_sha256 == after_sha256,
        },
        "stage_outputs": {
            "research_input": {
                "input_sha256": input_sha,
                "raw_count": len(raw_items),
                "a28_permission_checks": permission_checks,
            },
            "normalization": {
                "contract": a26_result["contract"],
                "normalized_count": a26_result["record_count"],
                "artifact_raw_sha256_preserved": all(o["artifact_raw_sha256"] == input_sha for o in normalized),
            },
            "identity_reconciliation": {
                "entity_count": a23_report["entity_count"],
                "ambiguous_review_count": a23_report["ambiguous_review_count"],
                "conflict_preserved_count": a23_report["conflict_preserved_count"],
                "excluded_from_a23": excluded_from_a23,
                "entities": a23_report["entities"],
            },
            "evidence_review": {
                "state_counts": a27_report["state_counts"],
                "items": a27_report["items"],
            },
            "staging_proposal": {
                "accepted_staging_count": len(accepted_staging_proposals),
                "accepted_staging_proposals": accepted_staging_proposals,
                "review_candidate_count": len(review_candidates),
                "review_candidates": review_candidates,
            },
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--evaluation-date", required=True, help="Explicit YYYY-MM-DD evaluation date")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)

    out_path = guard_safe_path(args.out, is_output=True, allow_existing_output=False)
    report = run_offline_rehearsal(args.input, evaluation_date=args.evaluation_date)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    sp = report["stage_outputs"]["staging_proposal"]
    print(
        f"data_bridge_offline_rehearsal: accepted={sp['accepted_staging_count']} "
        f"review_candidates={sp['review_candidate_count']} catalog_unchanged={report['catalog_integrity']['catalog_unchanged']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
