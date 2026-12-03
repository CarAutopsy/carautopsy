"""Validate dataset permission manifest and authorization rules offline (A28)."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MANIFEST = ROOT / "docs" / "data-sources" / "source-permission-manifest.json"
DEFAULT_DOC = ROOT / "docs" / "data-sources" / "SOURCE_PERMISSION_MANIFEST.md"

_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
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


def is_action_authorized(
    entry: dict[str, Any],
    action: str,
    *,
    as_of_date: str = "2026-12-03",
) -> tuple[bool, str]:
    """Check runtime permission fail-closed: public availability never grants auth."""
    if action not in {"retrieval", "storage", "processing", "redistribution"}:
        return False, f"unsupported action '{action}'"
    if entry.get("owner_authorized") is not True:
        return False, "owner_authorized is False (public availability alone never grants authorization)"
    rev = entry.get("revocation") or {}
    if rev.get("revoked") is True:
        return False, "dataset permission has been revoked"
    exp = entry.get("expiry") or {}
    expires_on = str(exp.get("expires_on") or "")
    if not _ISO_DATE_RE.match(expires_on) or as_of_date > expires_on:
        return False, f"dataset permission expired or invalid expiry '{expires_on}'"
    dim = entry.get(action) or {}
    if dim.get("allowed") is not True:
        return False, f"action '{action}' explicitly disallowed by dataset terms"
    return True, "authorized"


def validate_permission_manifest(
    manifest_path: Path = DEFAULT_MANIFEST,
    doc_path: Path = DEFAULT_DOC,
) -> list[str]:
    """Validate completeness and safety invariants of the permission manifest."""
    errors: list[str] = []
    if not manifest_path.is_file():
        return [f"Permission manifest missing: {manifest_path}"]
    if not doc_path.is_file():
        errors.append(f"Permission documentation missing: {doc_path}")

    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return [f"Malformed permission manifest JSON: {exc}"]

    principles = data.get("policy_principles") or {}
    if principles.get("public_availability_grants_authorization") is not False:
        errors.append("policy_principles.public_availability_grants_authorization must be false")
    if principles.get("verified_retrieval_available") is not False:
        errors.append("policy_principles.verified_retrieval_available must stay false")

    datasets = data.get("datasets") or []
    seen = {d.get("dataset_id") for d in datasets}
    missing = sorted(EXPECTED_DATASETS - seen)
    if missing:
        errors.append(f"Manifest missing expected datasets: {', '.join(missing)}")

    for entry in datasets:
        ds_id = str(entry.get("dataset_id") or "<unknown>")
        if entry.get("owner_authorized") is not False:
            errors.append(f"{ds_id}: owner_authorized must default to false before owner GO")
        for dim in REQUIRED_DIMENSIONS:
            if not isinstance(entry.get(dim), dict):
                errors.append(f"{ds_id}: missing permission dimension '{dim}'")
        exp = entry.get("expiry") or {}
        if not _ISO_DATE_RE.match(str(exp.get("expires_on") or "")):
            errors.append(f"{ds_id}: invalid expiry.expires_on date")
        if ds_id == "oem-pricelists-at-de":
            red = entry.get("redistribution") or {}
            if red.get("allowed") is not False or red.get("raw_binary_allowed") is not False:
                errors.append(f"{ds_id}: OEM binary redistribution must remain disabled")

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
