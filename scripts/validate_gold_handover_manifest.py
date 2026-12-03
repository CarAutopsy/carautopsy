"""Validate self-containment, digests and compliance rules of the A24 GOLD handover manifest.

Digest checks come in two strengths, and the validator never conflates them:

- ``CLAIMED_UNVERIFIED``: the digest is only checked for format (64 lowercase
  hex characters, not a trivial repeated character). No document is hashed.
- ``ARTIFACT_VERIFIED``: ``artifact_path`` names a committed file under
  ``docs/evidence/`` and the validator re-hashes it; a mismatch is an error.

Field-level binding: ``field_locators`` keys must be canonical, bindable field
names; anything else (ranges, multi-field extracts) belongs in the non-binding
``context_locators``. Quarantined statutory and battery inputs are listed as
exact field paths in ``quarantined_fields`` and may not be bound by any source.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MANIFEST = ROOT / "docs" / "evidence" / "autobahn-gold" / "gold-source-hunt-manifest.json"
DEFAULT_DOC = ROOT / "docs" / "evidence" / "autobahn-gold" / "GOLD_SOURCE_HUNT_HANDOVER.md"
EVIDENCE_ROOT = ROOT / "docs" / "evidence"

_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_URL_RE = re.compile(r"^https://[^\s]+$")
_LOCAL_LEAK_RE = re.compile(r"(?:\.gemini|AppData|C:\\Users\\|/home/[^/]+/\.|/brain/)", re.I)
_VERIFIED_CLAIM_RE = re.compile(r"(?<!UN)VERIFIED", re.I)
_ALLOWED_POLICIES = frozenset({
    "METADATA_AND_EXTRACTS_ONLY",
    "CC0_PUBLIC_DOMAIN",
    "ETALAB_LICENCE_OUVERTE_V2",
    "OPEN_LAW_STATUTE",
})
DIGEST_CLAIMED = "CLAIMED_UNVERIFIED"
DIGEST_VERIFIED = "ARTIFACT_VERIFIED"
EXPECTED_VARIANTS = frozenset({
    "kia.ev3.my27.air-long-range-fwd",
    "vw.tiguan.2026.tdi-150",
    "renault.5.etech.52kwh-150",
    "fiat.500e.hatch.42kwh",
    "tesla.model-3.highland.rwd-60",
    "tesla.model-y.juniper.rwd-60",
})
BINDABLE_FIELDS = frozenset({
    "continuous_power_30min_kw", "peak_power_kw", "max_permissible_mass_kg",
    "mass_in_running_order_kg", "at_list_price_eur", "de_list_price_eur",
    "wltp_consumption_wh_km", "wltp_fuel_l_per_100km", "co2_wltp_gpkm",
    "engine_displacement_cm3", "tvv",
})
# Locator key -> quarantined field path it would resolve; never bindable here.
QUARANTINE_LOCATOR_KEYS: dict[str, str] = {
    "own_weight_kg": "dimensions.own_weight_kg",
    "at_own_weight_kg": "dimensions.own_weight_kg",
    "eigengewicht_kg": "dimensions.own_weight_kg",
    "battery_usable_wh": "energy.battery_usable_wh",
    "battery_usable_kwh": "energy.battery_usable_wh",
}
OWN_WEIGHT_FIELD = "dimensions.own_weight_kg"
BATTERY_FIELD = "energy.battery_usable_wh"
REQUIRED_QUARANTINE: dict[str, frozenset[str]] = {
    vid: frozenset({OWN_WEIGHT_FIELD} | ({BATTERY_FIELD} if vid.startswith("tesla.") else set()))
    for vid in EXPECTED_VARIANTS
}


class _DuplicateKey(ValueError):
    pass


def _no_duplicate_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    obj: dict[str, Any] = {}
    for key, val in pairs:
        if key in obj:
            raise _DuplicateKey(key)
        obj[key] = val
    return obj


def _check_digest(entry: dict[str, Any], label: str, errors: list[str], *, evidence_root: Path) -> None:
    digest = str(entry.get("sha256") or "")
    if not _SHA256_RE.match(digest):
        errors.append(f"{label}: sha256 must be 64 lowercase hex chars")
        return
    if len(set(digest)) == 1:
        errors.append(f"{label}: sha256 is a trivial placeholder digest")
    status = entry.get("digest_status")
    if status == DIGEST_CLAIMED:
        if entry.get("artifact_path"):
            errors.append(f"{label}: artifact_path given but digest_status is {DIGEST_CLAIMED}; verify it or drop the path")
        return
    if status != DIGEST_VERIFIED:
        errors.append(f"{label}: digest_status must be {DIGEST_CLAIMED} or {DIGEST_VERIFIED}")
        return
    rel = str(entry.get("artifact_path") or "")
    if not rel:
        errors.append(f"{label}: {DIGEST_VERIFIED} requires artifact_path to a committed file")
        return
    artifact = (evidence_root.parent.parent / rel).resolve()
    base = evidence_root.resolve()
    if base not in artifact.parents or not artifact.is_file():
        errors.append(f"{label}: artifact_path must be an existing file under docs/evidence/")
        return
    actual = hashlib.sha256(artifact.read_bytes()).hexdigest()
    if actual != digest:
        errors.append(f"{label}: artifact re-hash does not match recorded sha256")


def validate_manifest(
    manifest_path: Path = DEFAULT_MANIFEST,
    doc_path: Path = DEFAULT_DOC,
    *,
    evidence_root: Path = EVIDENCE_ROOT,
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
        data = json.loads(raw_text, object_pairs_hook=_no_duplicate_pairs)
    except _DuplicateKey as exc:
        return errors + [f"Duplicate JSON key in manifest: {exc}"]
    except json.JSONDecodeError as exc:
        return errors + [f"Malformed JSON in manifest: {exc}"]
    if not isinstance(data, dict):
        return errors + ["Manifest root must be a JSON object"]

    if data.get("artifact") != "gold-source-hunt-handover-manifest":
        errors.append("Unexpected artifact identifier")

    statutes = data.get("statutory_references")
    if not isinstance(statutes, list) or len(statutes) < 2:
        errors.append("Manifest must include both AT statutory KFG/KDV references")
        statutes = statutes if isinstance(statutes, list) else []
    for i, s in enumerate(statutes):
        if not isinstance(s, dict):
            errors.append(f"statutory_references[{i}] must be an object")
            continue
        sid = str(s.get("id") or f"statute[{i}]")
        if not _URL_RE.match(str(s.get("url") or "")):
            errors.append(f"Statutory ref invalid URL: {sid}")
        _check_digest(s, f"statute {sid}", errors, evidence_root=evidence_root)

    vehicles = data.get("vehicles")
    if not isinstance(vehicles, list):
        return errors + ["'vehicles' must be a list"]

    seen_variants: set[str] = set()
    seen_sources: set[str] = set()
    for vi, v in enumerate(vehicles):
        if not isinstance(v, dict):
            errors.append(f"vehicles[{vi}] must be an object")
            continue
        vid = str(v.get("variant_id") or "")
        if not vid:
            errors.append(f"vehicles[{vi}]: missing variant_id")
        elif vid in seen_variants:
            errors.append(f"{vid}: duplicate variant_id")
        seen_variants.add(vid)

        tier = str(v.get("evidence_tier") or "")
        sources = v.get("sources")
        if not isinstance(sources, list) or not sources:
            errors.append(f"{vid}: must include at least one source")
            sources = []
        all_artifact_verified = bool(sources) and all(
            isinstance(src, dict) and src.get("digest_status") == DIGEST_VERIFIED for src in sources
        )
        if _VERIFIED_CLAIM_RE.search(tier) and not all_artifact_verified:
            errors.append(f"{vid}: evidence_tier claims VERIFIED without artifact-verified sources")

        quarantined_raw = v.get("quarantined_fields")
        quarantined: set[str] = set()
        if not isinstance(quarantined_raw, list):
            errors.append(f"{vid}: quarantined_fields must be a list of {{field, reason}} objects")
            quarantined_raw = []
        for q in quarantined_raw:
            if not isinstance(q, dict) or not isinstance(q.get("field"), str) or not str(q.get("reason") or "").strip():
                errors.append(f"{vid}: each quarantined_fields entry needs an exact 'field' path and a 'reason'")
                continue
            quarantined.add(q["field"])
        missing_q = sorted(REQUIRED_QUARANTINE.get(vid, frozenset()) - quarantined)
        if missing_q:
            errors.append(f"{vid}: must keep {', '.join(missing_q)} quarantined")

        for si, src in enumerate(sources):
            if not isinstance(src, dict):
                errors.append(f"{vid}/sources[{si}] must be an object")
                continue
            sid = str(src.get("source_id") or "")
            if not sid:
                errors.append(f"{vid}/sources[{si}]: missing source_id")
            elif sid in seen_sources:
                errors.append(f"{vid}/{sid}: duplicate source_id")
            seen_sources.add(sid)
            if not _URL_RE.match(str(src.get("url") or "")):
                errors.append(f"{vid}/{sid}: invalid https URL")
            _check_digest(src, f"{vid}/{sid}", errors, evidence_root=evidence_root)
            if src.get("redistribution_policy") not in _ALLOWED_POLICIES:
                errors.append(f"{vid}/{sid}: unsupported redistribution_policy")

            locators = src.get("field_locators", {})
            context = src.get("context_locators", {})
            if not isinstance(locators, dict) or not isinstance(context, dict):
                errors.append(f"{vid}/{sid}: field_locators and context_locators must be objects")
                continue
            if not locators and not context:
                errors.append(f"{vid}/{sid}: missing field_locators")
            for key, value in locators.items():
                if key in QUARANTINE_LOCATOR_KEYS:
                    errors.append(f"{vid}/{sid}: '{key}' binds quarantined field {QUARANTINE_LOCATOR_KEYS[key]}")
                elif key not in BINDABLE_FIELDS:
                    errors.append(f"{vid}/{sid}: field_locators key '{key}' is not a bindable canonical field")
                if not isinstance(value, str) or not value.strip():
                    errors.append(f"{vid}/{sid}: field locator '{key}' must be a non-empty string")
            for key in context:
                if key in QUARANTINE_LOCATOR_KEYS:
                    errors.append(f"{vid}/{sid}: context locator '{key}' names quarantined field {QUARANTINE_LOCATOR_KEYS[key]}")

    missing = sorted(EXPECTED_VARIANTS - seen_variants)
    if missing:
        errors.append(f"Manifest missing expected GOLD variants: {', '.join(missing)}")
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
    print("validate_gold_handover_manifest: OK (digests are format-checked only unless ARTIFACT_VERIFIED)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
