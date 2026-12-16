import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from engine.field_provenance import REGISTER, _fingerprint, canonical_fingerprint, evidence_findings
from scripts.eu_coverage_manifest import _record_verified_spec
from scripts.tco_adapter import adapt_record
from scripts.tco_engine import calculate_tco
from scripts.validate_catalog import validate_catalog
from scripts.validate_tco_readiness import validate_catalog_readiness


FIELD = "performance.electric_motor_continuous_power_w"


class FieldProvenanceAcceptanceTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.register_path = self.root / "register.json"
        self.register = json.loads(REGISTER.read_text(encoding="utf-8"))
        for status in ("retracted", "held"):
            for entry in self.register.get(status, []):
                missing = len(entry["source_ids"]) - len(entry["artifact_sha256"])
                if missing > 0:
                    entry["artifact_sha256"] = list(entry["artifact_sha256"]) + [
                        hashlib.sha256(b"test-completion-hash").hexdigest()
                    ] * missing
        raw = b"Synthetic independent homologation row"
        (self.root / "source.txt").write_bytes(raw)
        identity = {"make": "Synthetic", "model": "Test", "variant_slug": "rear", "powertrain": "bev"}
        self.binding = {
            "artifact_ref": "source.txt",
            "artifact_sha256": hashlib.sha256(raw).hexdigest(),
            "edition": "Synthetic 2026 edition",
            "locator": "row 12",
            "variant_id": "test.synthetic.bev",
            "identity_sha256": canonical_fingerprint(identity),
            "market": "AT",
            "measurement_basis": "homologated_30_min_w",
            "acceptance_receipt": "independent-test-receipt",
        }
        self.record = {
            "variant_id": "test.synthetic.bev",
            "identity": identity,
            "performance": {"electric_motor_continuous_power_w": 140000},
            "field_provenance": {FIELD: self.binding},
        }

    def findings(self):
        self.register_path.write_text(json.dumps(self.register), encoding="utf-8")
        return evidence_findings(self.record, verified=True, market="AT", register_path=self.register_path,
                                 artifact_root=self.root)

    def accept(self, dependencies=None):
        self.register["accepted_fields"][self.binding["acceptance_receipt"]] = {
            "claim_sha256": _fingerprint(FIELD, 140000, self.binding),
            "dependency_ids": [] if dependencies is None else dependencies,
        }

    def test_producer_cannot_self_approve(self):
        self.binding["status"] = "PRIMARY_SOURCE_VERIFIED"
        self.assertIn("independent numeric field provenance required", self.findings()[0])

    def test_exact_receipt_and_source_bytes_required(self):
        self.accept()
        self.assertEqual(self.findings(), [])
        (self.root / "source.txt").write_text("substituted", encoding="utf-8")
        self.assertTrue(self.findings())

    def test_revocation_invalidates_prior_acceptance_and_keeps_raw_record(self):
        self.accept(["SYNTHETIC-UPSTREAM"])
        self.assertEqual(self.findings(), [])
        self.register["retracted"].append({"source_ids": ["SYNTHETIC-UPSTREAM"],
                                          "artifact_sha256": [hashlib.sha256(b"held-upstream").hexdigest()]})
        original = copy.deepcopy(self.record)
        self.assertTrue(self.findings())
        self.assertEqual(self.record, original)
        self.binding["acceptance_receipt"] = "fresh-independent-receipt"
        self.accept()
        self.assertEqual(self.findings(), [])

    def test_market_basis_and_value_are_bound(self):
        self.accept()
        self.record["identity"]["variant_slug"] = "dual"
        self.assertTrue(self.findings())
        self.record["identity"]["variant_slug"] = "rear"
        self.record["performance"]["electric_motor_continuous_power_w"] = 145000
        self.assertTrue(self.findings())
        self.record["performance"]["electric_motor_continuous_power_w"] = 140000
        self.binding["market"] = "DE"
        self.accept()
        self.assertTrue(self.findings())
        self.binding["market"] = "AT"
        self.binding["measurement_basis"] = "peak"
        self.accept()
        self.assertTrue(self.findings())

    def test_missing_locator_and_artifact_traversal_fail_closed(self):
        self.binding["artifact_ref"] = str(self.root.parent / "outside.txt")
        self.accept()
        self.assertTrue(self.findings())
        self.binding["artifact_ref"] = "source.txt"
        self.accept()
        del self.binding["locator"]
        self.assertTrue(self.findings())

    def test_retracted_input_cannot_reach_calculation_or_verified_catalog(self):
        self.record["provenance"] = {"source_id": "S024-POLESTAR-COMPLETE.md"}
        self.record["tco_ready"] = True
        (self.root / "variant.json").write_text(json.dumps(self.record), encoding="utf-8")
        self.assertTrue(any("evidence retracted" in error for error in validate_catalog(self.root)))
        self.assertTrue(any("evidence retracted" in error
                            for item in validate_catalog_readiness(self.root, require_verified_fields=True)
                            for error in item["issues"]))
        with self.assertRaisesRegex(ValueError, "evidence retracted"):
            calculate_tco(self.record, {}, {}, {})
        adapted = adapt_record(self.record)
        self.assertIsNone(adapted["tco_input"])
        self.assertIn("evidence retracted", adapted["validation_failures"][0])

    def test_fabricated_assertion_stopped_before_verified_engine(self):
        del self.record["field_provenance"]
        self.assertFalse(_record_verified_spec(self.record, {}, {"tier": "official"}))
        with self.assertRaisesRegex(ValueError, "independent numeric field provenance"):
            calculate_tco(self.record, {}, {}, {}, require_verified_fields=True)

    def test_known_bad_digest_blocks_even_without_a_batch_label(self):
        self.record["provenance"] = {"reference": "sha256:" + self.register["retracted"][0]["artifact_sha256"][0]}
        self.assertIn("evidence retracted", evidence_findings(self.record)[0])
        self.record["provenance"] = {"nexus_issue": 216}
        self.assertIn("evidence held", evidence_findings(self.record)[0])
