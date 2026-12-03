"""Validate self-containment, hashes, and compliance rules of the A24 GOLD handover manifest."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MANIFEST = ROOT / "docs" / "evidence" / "autobahn-gold" / "gold-source-hunt-manifest.json"
DEFAULT_DOC = ROOT / "docs" / "evidence" / "autobahn-gold" / "GOLD_SOURCE_HUNT_HANDOVER.md"

_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_URL_RE = re.compile(r"^https://[^\s]+$")
_LOCAL_LEAK_RE = re.compile(r"(?:\.gemini|AppData|C:\\Users\\|/home/[^/]+/\.|/brain/)", re.I)
_ALLOWED_POLICIES = frozenset({
    "METADATA_AND_EXTRACTS_ONLY",
    "CC0_PUBLIC_DOMAIN",
    "ETALAB_LICENCE_OUVERTE_V2",
    "OPEN_LAW_STATUTE",
})
EXPECTED_VARIANTS = frozenset({
    "kia.ev3.my27.air-long-range-fwd",
    "vw.tiguan.2026.tdi-150",
    "renault.5.etech.52kwh-150",
    "fiat.500e.hatch.42kwh",
    "tesla.model-3.highland.rwd-60",
    "tesla.model-y.juniper.rwd-60",
})


def validate_manifest(
    manifest_path: Path = DEFAULT_MANIFEST,
    doc_path: Path = DEFAULT_DOC,
) -> list[str]:
    """Return actionable validation errors for the GOLD handover manifest and doc."""
    errors: list[str] = []
    if not manifest_path.is_file():
        return [f"Manifest not found: {manifest_path}"]
    if not doc_path.is_file():
        errors.append(f"Handover markdown not found: {doc_path}")

    raw_text = manifest_path.read_text(encoding="utf-8")
    if _LOCAL_LEAK_RE.search(raw_text):
        errors.append("Manifest contains forbidden local user/brain path reference")
    if doc_path.is_file() and _LOCAL_LEAK_RE.search(doc_path.read_text(encoding="utf-8")):
        errors.append("Handover markdown contains forbidden local user/brain path reference")

    try:
        data: dict[str, Any] = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        return [f"Malformed JSON in manifest: {exc}"]

    if data.get("artifact") != "gold-source-hunt-handover-manifest":
        errors.append("Unexpected artifact identifier")

    statutes = data.get("statutory_references") or []
    if len(statutes) < 2:
        errors.append("Manifest must include both AT statutory KFG/KDV references")
    for s in statutes:
        if not _URL_RE.match(str(s.get("url") or "")):
            errors.append(f"Statutory ref invalid URL: {s.get('id')}")
        if not _SHA256_RE.match(str(s.get("sha256") or "")):
            errors.append(f"Statutory ref invalid SHA256: {s.get('id')}")

    vehicles = data.get("vehicles") or []
    seen_ids = {v.get("variant_id") for v in vehicles}
    missing = sorted(EXPECTED_VARIANTS - seen_ids)
    if missing:
        errors.append(f"Manifest missing expected GOLD variants: {', '.join(missing)}")

    for v in vehicles:
        vid = str(v.get("variant_id") or "")
        sources = v.get("sources") or []
        if not sources:
            errors.append(f"{vid}: must include at least one source")
        for src in sources:
            sid = str(src.get("source_id") or "")
            if not _URL_RE.match(str(src.get("url") or "")):
                errors.append(f"{vid}/{sid}: invalid https URL")
            if not _SHA256_RE.match(str(src.get("sha256") or "")):
                errors.append(f"{vid}/{sid}: sha256 must be 64 lowercase hex chars")
            if src.get("redistribution_policy") not in _ALLOWED_POLICIES:
                errors.append(f"{vid}/{sid}: unsupported redistribution_policy")
            if not src.get("field_locators"):
                errors.append(f"{vid}/{sid}: missing field_locators")
        if vid == "tesla.model-3.highland.rwd-60":
            joined = " ".join(v.get("unresolved_fields") or [])
            if "battery_usable_wh" not in joined:
                errors.append(f"{vid}: must preserve #229 battery quarantine in unresolved_fields")
        if vid != "vw.tiguan.2026.tdi-150":
            joined = " ".join(v.get("unresolved_fields") or [])
            if "own_weight_kg" not in joined:
                errors.append(f"{vid}: must list AT own_weight_kg as unresolved")

    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--doc", type=Path, default=DEFAULT_DOC)
    args = parser.parse_args(argv)
    errors = validate_manifest(args.manifest, args.doc)
    if errors:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        return 1
    print("validate_gold_handover_manifest: OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
