"""Fail-closed gate for numerical claims crossing into verified use."""
from __future__ import annotations

import hashlib
import json
import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGISTER = ROOT / "data/research/RETRACTED_EVIDENCE_MANIFEST.json"
ARTIFACT_ROOT = ROOT / "data/sources"
SHA = re.compile(r"[0-9a-f]{64}")
SOURCE_ID = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*", re.IGNORECASE)
CRITICAL = re.compile(
    r"^(?:dimensions\.(?:.*mass.*|.*weight.*)|performance\..*(?:power|_w$)"
    r"|emissions\..*(?:co2|wltp)|energy\..*(?:battery|consumption|wltp)"
    r"|offers\.\d+\..*(?:price|amount)|extensions\..*(?:consumption|maintenance|depreciation)"
    r"|(?:ownership|tco|costs)\..*(?:maintenance|depreciation))"
)
BASIS = {
    "performance.electric_motor_continuous_power_w": {"homologated_30_min_w"},
    "dimensions.own_weight_kg": {"at_statutory_eigengewicht_kg"},
}
REQUIRED_BINDING = (
    "artifact_ref", "artifact_sha256", "edition", "locator", "variant_id", "identity_sha256",
    "market", "measurement_basis", "acceptance_receipt",
)


def market_of(record):
    if isinstance(record.get("market"), str) and record["market"].strip():
        return record["market"].strip().upper()
    offers = record.get("offers")
    if isinstance(offers, list):
        for offer in offers:
            if isinstance(offer, dict):
                for key in ("market", "country"):
                    value = offer.get(key)
                    if isinstance(value, str) and value.strip():
                        return value.strip().upper()
    for key in ("country", "sale_market", "registration_market"):
        value = record.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip().upper()
    return None


def requires_field_provenance(record):
    return claims_verified(record) or "field_provenance" in record


def _register_complete(register):
    for status in ("retracted", "held"):
        for entry in register.get(status, []):
            source_ids = entry.get("source_ids", [])
            hashes = entry.get("artifact_sha256", [])
            if not isinstance(source_ids, list) or not isinstance(hashes, list):
                return False
            if not source_ids or not hashes or len(hashes) < len(source_ids):
                return False
            if not all(SHA.fullmatch(item) for item in hashes):
                return False
    return True


def _pairs(value, prefix=""):
    if isinstance(value, dict):
        for key, child in value.items():
            path = f"{prefix}.{key}" if prefix else key
            yield from _pairs(child, path)
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from _pairs(child, f"{prefix}.{index}")
    else:
        yield prefix, value


def _blocked(register, values, issue_refs=()):
    values = [value for value in values if isinstance(value, str)]
    tokens = {token.casefold() for value in values
              for token in re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)*", value, re.IGNORECASE)}
    digests = {token.casefold() for value in values
               for token in re.findall(r"(?<![a-f0-9])[a-f0-9]{64}(?![a-f0-9])", value, re.IGNORECASE)}
    issues = set(issue_refs)
    for value in values:
        issues.update(int(issue) for issue in re.findall(
            r"(?:\bnexus[ #/-]+|\bFareGraph/nexus/issues/)([0-9]+)\b", value, re.IGNORECASE,
        ))
    for status in ("retracted", "held"):
        for entry in register[status]:
            if digests.intersection(entry["artifact_sha256"]) or issues.intersection(entry.get("nexus_issues", [])):
                return status
            for source_id in entry["source_ids"]:
                source_id = source_id.casefold()
                if any(token == source_id or token.startswith(source_id + "-") for token in tokens):
                    return status
    return None


def canonical_fingerprint(value):
    data = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def _fingerprint(path, value, binding):
    return canonical_fingerprint({"field": path, "value": value, **{key: binding[key] for key in REQUIRED_BINDING}})


def _accepted(path, value, binding, record, market, register, artifact_root):
    if not _register_complete(register):
        return False
    if not isinstance(binding, dict) or any(
        not isinstance(binding.get(key), str) or not binding[key].strip() for key in REQUIRED_BINDING
    ):
        return False
    if (binding["variant_id"] != record.get("variant_id") or binding["market"] != market
            or not SHA.fullmatch(binding["artifact_sha256"])
            or not isinstance(record.get("identity"), dict)):
        return False
    try:
        identity_sha256 = canonical_fingerprint(record["identity"])
    except (TypeError, ValueError):
        return False
    if binding["identity_sha256"] != identity_sha256:
        return False
    if path in BASIS and binding["measurement_basis"] not in BASIS[path]:
        return False
    receipt = register["accepted_fields"].get(binding["acceptance_receipt"])
    if not isinstance(receipt, dict) or receipt.get("claim_sha256") != _fingerprint(path, value, binding):
        return False
    # The reviewed dependency list comes from the repository register. Record
    # annotations cannot remove upstream dependencies or approve themselves.
    dependencies = receipt.get("dependency_ids")
    if (not isinstance(dependencies, list) or not all(isinstance(item, str) for item in dependencies)
            or _blocked(register, [binding["artifact_ref"], binding["artifact_sha256"], *dependencies])):
        return False
    try:
        root = artifact_root.resolve()
        artifact = (root / binding["artifact_ref"]).resolve(strict=True)
        if not artifact.is_relative_to(root) or not artifact.is_file():
            return False
        return hashlib.sha256(artifact.read_bytes()).hexdigest() == binding["artifact_sha256"]
    except (OSError, ValueError):
        return False


def evidence_findings(record, *, verified=False, market=None, register_path=REGISTER, artifact_root=ARTIFACT_ROOT):
    """Keep raw observations intact while excluding tainted or unsupported uses."""
    market = market or market_of(record)
    try:
        register = json.loads(register_path.read_text(encoding="utf-8"))
        if register["schema_version"] != 1 or not isinstance(register["accepted_fields"], dict):
            raise ValueError("invalid evidence register")
        for status in ("retracted", "held"):
            for entry in register[status]:
                if (not all(SOURCE_ID.fullmatch(item) for item in entry["source_ids"])
                        or not all(SHA.fullmatch(item) for item in entry["artifact_sha256"])
                        or not all(type(item) is int and item > 0 for item in entry.get("nexus_issues", []))):
                    raise ValueError("invalid evidence selector")
    except (OSError, ValueError, KeyError, TypeError):
        return ["Field provenance register unavailable or invalid"]

    fields = list(_pairs(record))
    issue_refs = {value for path, value in fields
                  if path.split(".")[-1] == "nexus_issue" and type(value) is int}
    active_fields = [(path, value) for path, value in fields
                     if "reference_only" not in path and "quarantine" not in path]
    if status := _blocked(register, (item for pair in active_fields for item in pair), issue_refs):
        return [f"Field evidence {status}: quarantine before verified export or TCO calculation"]
    if not verified:
        return []
    annotations = record.get("field_provenance")
    annotations = annotations if isinstance(annotations, dict) else {}
    findings = []
    for path, value in active_fields:
        if not CRITICAL.search(path) or value is None:
            continue
        # Price metadata, battery chemistry, and labels are separate claims.
        if isinstance(value, str) and not re.fullmatch(r"[+-]?[0-9]+(?:[.,][0-9]+)?", value.strip()):
            continue
        if (type(value) not in (int, float) or not math.isfinite(value)
                or not _accepted(path, value, annotations.get(path), record, market, register, artifact_root)):
            findings.append(f"{path}: independent numeric field provenance required")
    return sorted(findings)


def claims_verified(record):
    verification = record.get("price_verification")
    return (record.get("verification_status") == "verified" or record.get("tco_ready") is True
            or isinstance(verification, dict) and verification.get("tco_ready") is True)
