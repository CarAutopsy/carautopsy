"""Validate dataset permission manifest and fail-closed authorization rules (A28)."""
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
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
for _path in (str(SCRIPTS), str(ROOT)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import catalog_quality  # noqa: E402

DEFAULT_MANIFEST = ROOT / "docs" / "data-sources" / "source-permission-manifest.json"
DEFAULT_DOC = ROOT / "docs" / "data-sources" / "SOURCE_PERMISSION_MANIFEST.md"
MAX_MANIFEST_BYTES = 5 * 1024 * 1024

_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SUPPORTED_ACTIONS = frozenset({"retrieval", "storage", "processing", "redistribution"})
REQUIRED_DIMENSIONS = (
    "retrieval",
    "storage",
    "processing",
    "redistribution",
    "attribution",
    "expiry",
    "revocation",
)
EXPECTED_DATASETS = frozenset({
    "eea-co2-mrv",
    "nl-rdw-open-data",
    "fr-ademe-car-labelling",
    "ch-astra-ivz",
    "uk-vca-fuel",
    "at-ris-statutes",
    "oem-pricelists-at-de",
    "motor-atlas-research",
})


class SourcePermissionError(ValueError):
    """Fail-closed validation error for source permissions."""


def _no_duplicate_json_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    obj: dict[str, Any] = {}
    for key, val in pairs:
        if key in obj:
            raise SourcePermissionError(f"Duplicate JSON object key detected: {key}")
        obj[key] = val
    return obj


def _parse_iso_date(value: Any, label: str) -> datetime.date:
    """Parse strict real YYYY-MM-DD date; reject frozen defaults or impossible calendar dates."""
    if isinstance(value, datetime.datetime):
        raise SourcePermissionError(f"{label}: expected explicit YYYY-MM-DD date, got datetime")
    if isinstance(value, datetime.date):
        return value
    if not isinstance(value, str):
        raise SourcePermissionError(f"{label}: missing or non-string YYYY-MM-DD date")
    text = value.strip()
    if not _ISO_DATE_RE.match(text):
        raise SourcePermissionError(f"{label}: invalid YYYY-MM-DD format '{value}'")
    try:
        return datetime.date.fromisoformat(text)
    except ValueError as exc:
        raise SourcePermissionError(f"{label}: impossible calendar date '{text}'") from exc


def _read_bounded_manifest_json(path: Path) -> tuple[dict[str, Any], str]:
    if not path.exists():
        raise SourcePermissionError(f"Permission manifest missing: {path}")
    st = path.lstat()
    if stat.S_ISLNK(st.st_mode) or not stat.S_ISREG(st.st_mode):
        raise SourcePermissionError("Permission manifest must be a regular non-symlink file")
    with path.open("rb") as fh:
        if not stat.S_ISREG(os.fstat(fh.fileno()).st_mode):
            raise SourcePermissionError("Permission manifest descriptor is not a regular file")
        raw = fh.read(MAX_MANIFEST_BYTES + 1)
    if len(raw) > MAX_MANIFEST_BYTES:
        raise SourcePermissionError("Permission manifest exceeds MAX_MANIFEST_BYTES")
    if not raw.strip():
        raise SourcePermissionError("Permission manifest is empty")
    try:
        parsed = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_no_duplicate_json_pairs)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise SourcePermissionError(f"Malformed permission manifest JSON: {exc}") from exc
    if not isinstance(parsed, dict):
        raise SourcePermissionError("Permission manifest root must be a JSON object")
    return parsed, hashlib.sha256(raw).hexdigest()


def evaluate_policy_admissibility(
    entry: dict[str, Any],
    action: str,
    *,
    evaluation_date: str | datetime.date,
) -> tuple[bool, str]:
    """Advisory offline policy check ONLY (does NOT grant runtime authorization)."""
    if not isinstance(entry, dict):
        return False, "dataset entry must be an object"
    if action not in SUPPORTED_ACTIONS:
        return False, f"unsupported action '{action}'"
    try:
        eval_dt = _parse_iso_date(evaluation_date, "evaluation_date")
    except SourcePermissionError as exc:
        return False, str(exc)

    rev = entry.get("revocation")
    if not isinstance(rev, dict) or not isinstance(rev.get("revoked"), bool):
        return False, "missing or invalid revocation.revoked boolean state (fail-closed)"
    if rev["revoked"] is True:
        return False, "dataset permission has been revoked"
    if rev.get("revoked_at") is not None:
        return False, "inconsistent revocation state: revoked_at is set while revoked=False"

    exp = entry.get("expiry")
    if not isinstance(exp, dict):
        return False, "missing expiry object"
    try:
        exp_dt = _parse_iso_date(exp.get("expires_on"), "expiry.expires_on")
    except SourcePermissionError as exc:
        return False, str(exc)
    if eval_dt > exp_dt:
        return False, f"dataset permission expired on {exp_dt.isoformat()} (evaluated {eval_dt.isoformat()})"

    dim = entry.get(action)
    if not isinstance(dim, dict) or dim.get("allowed") is not True:
        return False, f"action '{action}' explicitly disallowed by dataset terms"

    return True, "advisory_policy_admissible"


def is_action_authorized(
    entry: dict[str, Any],
    action: str,
    *,
    evaluation_date: str | datetime.date,
    authority_receipt: dict[str, Any] | None = None,
    authority_verifier: Callable[[str, str, dict[str, Any]], bool] | None = None,
) -> tuple[bool, str]:
    """Enforce fail-closed runtime authorization.

    Public availability and caller-mutated ``owner_authorized=True`` NEVER grant
    runtime authority. Authorization requires:
    1. Explicit validated ``evaluation_date`` (no frozen clock defaults).
    2. Passing offline advisory policy checks (revocation, expiry, action rules).
    3. ``catalog_quality.GATES['VERIFIED_RETRIEVAL_AVAILABLE'] is True``.
    4. Verified, dataset- and action-bound ``authority_receipt`` confirmed by a
       trusted ``authority_verifier`` callback (never self-attested flags).
    """
    admissible, reason = evaluate_policy_admissibility(entry, action, evaluation_date=evaluation_date)
    if not admissible:
        return False, reason

    if not bool(catalog_quality.GATES.get("VERIFIED_RETRIEVAL_AVAILABLE", False)):
        return False, "runtime retrieval disabled (VERIFIED_RETRIEVAL_AVAILABLE is False; owner_authorized ignored)"

    ds_id = str(entry.get("dataset_id") or "").strip()
    if not ds_id:
        return False, "missing dataset_id for authority binding"
    if not isinstance(authority_receipt, dict) or authority_verifier is None:
        return False, "missing authenticated dataset/action authority receipt or verifier"
    if str(authority_receipt.get("dataset_id") or "").strip() != ds_id:
        return False, "authority_receipt.dataset_id mismatch"
    if str(authority_receipt.get("action") or "").strip() != action:
        return False, "authority_receipt.action mismatch"
    if not authority_verifier(ds_id, action, authority_receipt):
        return False, "authority_receipt rejected by trusted authority_verifier"

    return True, "authorized"


def validate_permission_manifest(
    manifest_path: Path = DEFAULT_MANIFEST,
    doc_path: Path = DEFAULT_DOC,
) -> list[str]:
    """Validate completeness, date validity, duplicate keys/IDs, and safety invariants."""
    errors: list[str] = []
    if not doc_path.is_file():
        errors.append(f"Permission documentation missing: {doc_path}")

    try:
        data, _ = _read_bounded_manifest_json(manifest_path)
    except SourcePermissionError as exc:
        return errors + [str(exc)]

    principles = data.get("policy_principles")
    if not isinstance(principles, dict):
        errors.append("missing policy_principles object")
    else:
        if principles.get("public_availability_grants_authorization") is not False:
            errors.append("policy_principles.public_availability_grants_authorization must be false")
        if principles.get("verified_retrieval_available") is not False:
            errors.append("policy_principles.verified_retrieval_available must stay false")

    datasets = data.get("datasets")
    if not isinstance(datasets, list):
        return errors + ["datasets must be a list"]

    seen_ids: set[str] = set()
    for idx, entry in enumerate(datasets):
        if not isinstance(entry, dict):
            errors.append(f"datasets[{idx}] must be an object")
            continue
        ds_id = str(entry.get("dataset_id") or "").strip()
        if not ds_id:
            errors.append(f"datasets[{idx}]: missing dataset_id")
            continue
        if ds_id in seen_ids:
            errors.append(f"duplicate dataset_id detected: {ds_id}")
        seen_ids.add(ds_id)

        if entry.get("owner_authorized") is not False:
            errors.append(f"{ds_id}: owner_authorized must default to false before owner GO")
        for dim in REQUIRED_DIMENSIONS:
            if not isinstance(entry.get(dim), dict):
                errors.append(f"{ds_id}: missing permission dimension '{dim}'")

        exp = entry.get("expiry") or {}
        if isinstance(exp, dict):
            try:
                _parse_iso_date(exp.get("expires_on"), f"{ds_id}.expiry.expires_on")
            except SourcePermissionError as exc:
                errors.append(str(exc))

        rev = entry.get("revocation") or {}
        if isinstance(rev, dict):
            if not isinstance(rev.get("revoked"), bool):
                errors.append(f"{ds_id}: revocation.revoked must be boolean")
            elif rev["revoked"] is False and rev.get("revoked_at") is not None:
                errors.append(f"{ds_id}: revocation.revoked_at must be null when revoked=false")

        if ds_id == "oem-pricelists-at-de":
            red = entry.get("redistribution") or {}
            if not isinstance(red, dict) or red.get("allowed") is not False or red.get("raw_binary_allowed") is not False:
                errors.append(f"{ds_id}: OEM binary redistribution must remain disabled")

    missing = sorted(EXPECTED_DATASETS - seen_ids)
    if missing:
        errors.append(f"Manifest missing expected datasets: {', '.join(missing)}")

    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--doc", type=Path, default=DEFAULT_DOC)
    args = parser.parse_args(argv)
    errors = validate_permission_manifest(args.manifest, args.doc)
    if errors:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        return 1
    print("validate_source_permissions: OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
