"""Regression tests for the owner-approved 114-record EEA mass repair (A08).

The committed proposal is read-only historical evidence; these tests assert the
catalog now carries honest EEA fields with no inferred statutory mass.
"""

import json
import subprocess
import sys
import unittest
from pathlib import Path

from tests.catalogue_baseline import A08_CURATED_IDS, ROADWORTHY_III_IDS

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


class MassRepairTests(unittest.TestCase):
    def test_proposal_remains_immutable_and_fully_applied(self):
        proposal = _load(PROPOSAL)
        self.assertFalse(proposal["catalog_written"])
        self.assertEqual(proposal["status"], "PROPOSED_AWAITING_OWNER_APPROVAL")
        self.assertEqual(proposal["summary"]["invariant_violations"], 114)
        self.assertEqual(len(proposal["records"]), 114)
        for entry in proposal["records"]:
            record = _load(ROOT / entry["catalog_path"])
            self.assertEqual(record["variant_id"], entry["variant_id"])
            self.assertEqual(record["source_fields"]["record_id"], entry["eea_record_id"])
            for dotted, expected in entry["proposed_values"].items():
                self.assertEqual(_value(record, dotted), expected,
                                 (entry["catalog_path"], dotted))
            self.assertFalse(record["gate"]["passed"])
            self.assertFalse(record["tco_ready"])

    def test_no_remaining_inverted_pair_and_curated_records_unchanged(self):
        files = sorted(VARIANTS.glob("*.json"))
        eea = [path for path in files if path.name.startswith("eea-")]
        current = [path for path in files if not path.name.startswith("eea-")]
        self.assertEqual(len(eea), 114)
        self.assertEqual({_load(path)["variant_id"] for path in current},
                         A08_CURATED_IDS | ROADWORTHY_III_IDS)
        self.assertEqual(len(files), 114 + len(A08_CURATED_IDS) + len(ROADWORTHY_III_IDS))
        for path in eea:
            record = _load(path)
            self.assertIsNone(record["dimensions"]["max_permissible_mass_kg"])
            self.assertIsNone(record["dimensions"]["own_weight_kg"])
            self.assertIsInstance(record["dimensions"]["mass_in_running_order_kg"],
                                  (int, float))
            self.assertIsInstance(record["dimensions"]["test_mass_kg"], (int, float))
        for path in current:
            record = _load(path)
            self.assertNotIn("mass_in_running_order_kg", record.get("dimensions", {}))
            self.assertNotIn("test_mass_kg", record.get("dimensions", {}))

    def test_recovery_records_are_not_promoted(self):
        records = {r["variant_id"]: r for r in map(_load, VARIANTS.glob("*.json"))}
        for variant_id in sorted(ROADWORTHY_III_IDS):
            record = records[variant_id]
            self.assertEqual(record["status"], "proposed", variant_id)
            self.assertNotEqual(record.get("tco_ready"), True, variant_id)
            self.assertNotEqual((record.get("gate") or {}).get("passed"), True, variant_id)

    def test_readiness_still_fails_closed_for_all_records(self):
        sys.path.insert(0, str(ROOT))
        from scripts.validate_tco_readiness import validate_catalog_readiness

        findings = validate_catalog_readiness(scenario_registration_date="2026-01-15")
        self.assertEqual(len(findings), 119)
        self.assertTrue(all(item["issues"] for item in findings))
        self.assertFalse(any(
            "own_weight_kg exceeds max_permissible_mass_kg" in issue
            for item in findings for issue in item["issues"]
        ))

    def test_committed_proposal_check_is_stale_after_repair(self):
        result = subprocess.run(
            [sys.executable, "scripts/propose_eea_mass_correction.py", "--check"],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("stale", result.stderr)


if __name__ == "__main__":
    unittest.main()
