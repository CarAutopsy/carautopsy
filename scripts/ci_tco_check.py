#!/usr/bin/env python3
"""CI proof for the authoritative TCO engine (tco-engine.yml).

Positive: a synthetic Austrian BEV with bound field provenance passes the
evidence gate and calculates. Negative: unevidenced catalogue records and a
quarantined source are refused. No catalogue record is changed or promoted.
"""
from __future__ import annotations

import copy
import hashlib
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

import tco_engine  # noqa: E402
from engine.field_provenance import (  # noqa: E402
    CRITICAL, REQUIRED_BINDING, _pairs, canonical_fingerprint, evidence_findings,
)

UNEVIDENCED = ("catalog/variants/tesla.model-3.highland.rwd-60.json",
               "catalog/variants/vw.tiguan.2026.tdi-150.json")
SYNTHETIC = {
    "variant_id": "synthetic.ci-check.bev",
    "identity": {"make": "Synthetic", "model": "CI", "variant_name": "BEV", "powertrain": "bev",
                 "vehicle_class": "M1"},
    "dimensions": {"own_weight_kg": 1800.0, "max_permissible_mass_kg": 2300.0},
    "performance": {"electric_motor_continuous_power_w": 80000.0},
    "emissions": {"co2_wltp_gpkm": 0},
    "energy": {"consumption_wh_km": {"wltp_combined": 160.0}},
    "offers": [{"country": "AT", "currency": "EUR", "list_price_minor": 3600000,
                "purchase_price_excl_vat_eur": 30000.0}],
}


def _bound_evidence(root: Path) -> tuple[dict, Path]:
    """A synthetic record bound to a synthetic artifact and register."""
    artifact = root / "synthetic.txt"
    artifact.write_bytes(b"synthetic CI evidence")
    digest = hashlib.sha256(artifact.read_bytes()).hexdigest()
    record = copy.deepcopy(SYNTHETIC)
    accepted, annotations = {}, {}
    for path, value in _pairs(SYNTHETIC):
        if not CRITICAL.search(path) or type(value) not in (int, float):
            continue
        basis = {"performance.electric_motor_continuous_power_w": "homologated_30_min_w",
                 "dimensions.own_weight_kg": "at_statutory_eigengewicht_kg"}.get(path, "synthetic")
        binding = {"artifact_ref": artifact.name, "artifact_sha256": digest, "edition": "ci",
                   "locator": path, "variant_id": record["variant_id"],
                   "identity_sha256": canonical_fingerprint(record["identity"]), "market": "AT",
                   "measurement_basis": basis, "acceptance_receipt": path}
        annotations[path] = binding
        accepted[path] = {"dependency_ids": [], "claim_sha256": canonical_fingerprint(
            {"field": path, "value": value, **{key: binding[key] for key in REQUIRED_BINDING}})}
    record["field_provenance"] = annotations
    register = root / "register.json"
    register.write_text(json.dumps({"schema_version": 1, "accepted_fields": accepted,
                                    "retracted": [], "held": []}), encoding="utf-8")
    return record, register


def run() -> list[str]:
    """Return failed expectations; an empty list means the check passed."""
    failures: list[str] = []
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        record, register = _bound_evidence(root)
        findings = evidence_findings(record, verified=True, register_path=register, artifact_root=root)
        if findings:
            failures.append(f"synthetic evidenced record was refused: {findings}")
        tampered = copy.deepcopy(record)
        tampered["dimensions"]["own_weight_kg"] += 1
        if not evidence_findings(tampered, verified=True, register_path=register, artifact_root=root):
            failures.append("a value differing from its evidence was accepted")

    result = tco_engine.calculate_tco(
        copy.deepcopy(SYNTHETIC), *tco_engine.load_country_config(ROOT, "AT"), allow_draft=True,
        country="AT", scenario_registration_date="2026-01-15")
    if not result.get("total_5y_eur", 0) > 0:
        failures.append("synthetic calculation produced no total")
    else:
        print(f"synthetic AT BEV: {result['country_pack']} total_5y_eur={result['total_5y_eur']}")

    for name in UNEVIDENCED:
        vehicle = json.loads((ROOT / name).read_text(encoding="utf-8"))
        findings = evidence_findings(vehicle, verified=True)
        if findings:
            print(f"refused as expected: {name}: {findings[0]}")
        else:
            failures.append(f"unevidenced record passed the gate: {name}")

    quarantined = copy.deepcopy(SYNTHETIC)
    register_doc = json.loads((ROOT / "data/research/RETRACTED_EVIDENCE_MANIFEST.json").read_text(encoding="utf-8"))
    held = [*register_doc.get("retracted", []), *register_doc.get("held", [])]
    if held:
        quarantined["provenance"] = {"source_id": held[0]["source_ids"][0]}
        try:
            tco_engine.calculate_tco(quarantined, *tco_engine.load_country_config(ROOT, "AT"), allow_draft=True,
                                     country="AT", scenario_registration_date="2026-01-15")
            failures.append("a quarantined source was calculated")
        except ValueError as error:
            print(f"refused as expected: quarantined source: {str(error)[:90]}")
    else:
        failures.append("the quarantine register is empty; the negative case cannot run")

    try:
        tco_engine.calculate_tco(copy.deepcopy(SYNTHETIC), *tco_engine.load_country_config(ROOT, "AT"),
                                 allow_draft=True, country="AT", scenario_registration_date="2026-01-15",
                                 require_verified_fields=True)
        failures.append("a record without provenance was calculated as verified")
    except ValueError:
        print("refused as expected: verified calculation without field provenance")
    return failures


if __name__ == "__main__":
    problems = run()
    for problem in problems:
        print(f"FAIL: {problem}", file=sys.stderr)
    raise SystemExit(1 if problems else 0)
