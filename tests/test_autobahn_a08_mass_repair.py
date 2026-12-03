"""Regression tests for the owner-approved 114-record EEA mass repair (A08).

The committed proposal is read-only historical evidence; these tests assert the
catalog now carries honest EEA fields with no inferred statutory mass.
"""

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VARIANTS = ROOT / "catalog" / "variants"
PROPOSAL = ROOT / "docs" / "research" / "eea-mass-correction-proposal-20261130.json"


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _value(record: dict, dotted: str):
    value = record
    for part in dotted.split("."):
        value = value.get(part) if isinstance(value, dict) else None
    return value


def test_proposal_remains_immutable_and_fully_applied():
    proposal = _load(PROPOSAL)
    assert proposal["catalog_written"] is False
    assert proposal["status"] == "PROPOSED_AWAITING_OWNER_APPROVAL"
    assert proposal["summary"]["invariant_violations"] == 114
    assert len(proposal["records"]) == 114
    for entry in proposal["records"]:
        record = _load(ROOT / entry["catalog_path"])
        assert record["variant_id"] == entry["variant_id"]
        assert record["source_fields"]["record_id"] == entry["eea_record_id"]
        for dotted, expected in entry["proposed_values"].items():
            assert _value(record, dotted) == expected, (entry["catalog_path"], dotted)
        assert record["gate"]["passed"] is False
        assert record["tco_ready"] is False


def test_no_remaining_inverted_statutory_pair_and_curated_records_unchanged():
    files = sorted(VARIANTS.glob("*.json"))
    assert len(files) == 120
    eea = [path for path in files if path.name.startswith("eea-")]
    current = [path for path in files if not path.name.startswith("eea-")]
    assert len(eea) == 114
    assert len(current) == 6
    for path in eea:
        record = _load(path)
        assert record["dimensions"]["max_permissible_mass_kg"] is None
        assert record["dimensions"]["own_weight_kg"] is None
        assert isinstance(record["dimensions"]["mass_in_running_order_kg"], (int, float))
        assert isinstance(record["dimensions"]["test_mass_kg"], (int, float))
    for path in current:
        record = _load(path)
        assert "mass_in_running_order_kg" not in record.get("dimensions", {})
        assert "test_mass_kg" not in record.get("dimensions", {})


def test_readiness_still_fails_closed_for_all_records():
    sys.path.insert(0, str(ROOT))
    from scripts.validate_tco_readiness import validate_catalog_readiness

    findings = validate_catalog_readiness()
    assert len(findings) == 120
    assert all(item["issues"] for item in findings)
    assert not any(
        "own_weight_kg exceeds max_permissible_mass_kg" in issue
        for item in findings for issue in item["issues"]
    )


def test_committed_proposal_check_is_stale_after_repair():
    result = subprocess.run(
        [sys.executable, "scripts/propose_eea_mass_correction.py", "--check"],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert result.returncode == 1
    assert "stale" in result.stderr
