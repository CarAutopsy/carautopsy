"""Tests for the A24 GOLD source hunt handover manifest and validator."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from validate_gold_handover_manifest import (  # noqa: E402
    DEFAULT_DOC,
    DEFAULT_MANIFEST,
    main,
    validate_manifest,
)


class GoldHandoverManifestTests(unittest.TestCase):
    def test_committed_manifest_passes_all_checks(self) -> None:
        errors = validate_manifest(DEFAULT_MANIFEST, DEFAULT_DOC)
        self.assertEqual(errors, [])
        self.assertEqual(main([]), 0)

    def test_rejects_local_brain_path_leak_and_bad_hash(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            data = json.loads(DEFAULT_MANIFEST.read_text(encoding="utf-8"))
            data["vehicles"][0]["sources"][0]["sha256"] = "short"
            data["notes"] = r"C:\Users\example\.gemini\brain"
            bad_manifest = Path(tmp) / "bad.json"
            bad_manifest.write_text(json.dumps(data), encoding="utf-8")
            errors = validate_manifest(bad_manifest, DEFAULT_DOC)
            self.assertTrue(any("local user/brain path" in e for e in errors))
            self.assertTrue(any("sha256" in e for e in errors))


class GoldAuditRegressionTests(unittest.TestCase):
    """Regressions for the independent A24 audit findings on #243."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.data = json.loads(DEFAULT_MANIFEST.read_text(encoding="utf-8"))

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _errors(self, payload, **kwargs) -> list[str]:
        path = self.tmp / "manifest.json"
        path.write_text(payload if isinstance(payload, str) else json.dumps(payload), encoding="utf-8")
        return validate_manifest(path, DEFAULT_DOC, **kwargs)

    def _vehicle(self, data, variant_id):
        return next(v for v in data["vehicles"] if v["variant_id"] == variant_id)

    def _mutated(self):
        return json.loads(json.dumps(self.data))

    def test_digest_format_is_not_artifact_verification(self) -> None:
        for src in (v for veh in self.data["vehicles"] for v in veh["sources"]):
            self.assertEqual(src["digest_status"], "CLAIMED_UNVERIFIED")
        data = self._mutated()
        data["vehicles"][0]["sources"][0]["sha256"] = "0" * 64
        self.assertTrue(any("trivial placeholder" in e for e in self._errors(data)))
        data = self._mutated()
        data["vehicles"][0]["sources"][0]["digest_status"] = "ARTIFACT_VERIFIED"
        self.assertTrue(any("requires artifact_path" in e for e in self._errors(data)))
        data = self._mutated()
        data["vehicles"][0]["evidence_tier"] = "VERIFIED_OFFICIAL_SOURCE"
        self.assertTrue(any("claims VERIFIED" in e for e in self._errors(data)))

    def test_artifact_verified_digest_is_rehashed(self) -> None:
        import hashlib
        evidence_root = self.tmp / "docs" / "evidence"
        (evidence_root / "a").mkdir(parents=True)
        artifact = evidence_root / "a" / "doc.pdf"
        artifact.write_bytes(b"synthetic artifact")
        good = hashlib.sha256(b"synthetic artifact").hexdigest()
        data = self._mutated()
        src = data["vehicles"][0]["sources"][0]
        src.update(digest_status="ARTIFACT_VERIFIED", artifact_path="docs/evidence/a/doc.pdf", sha256=good)
        self.assertEqual(self._errors(data, evidence_root=evidence_root), [])
        src["sha256"] = ("0" if good[0] != "0" else "1") + good[1:]
        self.assertTrue(any("re-hash does not match" in e for e in self._errors(data, evidence_root=evidence_root)))
        src.update(sha256=good, artifact_path="../outside.pdf")
        self.assertTrue(any("under docs/evidence" in e for e in self._errors(data, evidence_root=evidence_root)))

    def test_duplicates_and_malformed_manifests_reported_not_crashing(self) -> None:
        data = self._mutated()
        data["vehicles"].append(json.loads(json.dumps(data["vehicles"][0])))
        errors = self._errors(data)
        self.assertTrue(any("duplicate variant_id" in e for e in errors))
        self.assertTrue(any("duplicate source_id" in e for e in errors))
        raw = DEFAULT_MANIFEST.read_text(encoding="utf-8").replace(
            '"artifact": "gold-source-hunt-handover-manifest",',
            '"artifact": "x", "artifact": "gold-source-hunt-handover-manifest",', 1)
        self.assertTrue(any("Duplicate JSON key" in e for e in self._errors(raw)))
        for bad_vehicles in ({"a": 1}, ["junk"], [{"variant_id": "x", "sources": "nope"}]):
            data = self._mutated()
            data["vehicles"] = bad_vehicles
            self.assertTrue(self._errors(data))
        data = self._mutated()
        data["statutory_references"] = ["junk", "junk"]
        self.assertTrue(any("must be an object" in e for e in self._errors(data)))

    def test_field_level_binding_is_exact(self) -> None:
        data = self._mutated()
        data["vehicles"][0]["sources"][0]["field_locators"]["nonexistent_field_xyz"] = "x"
        self.assertTrue(any("not a bindable canonical field" in e for e in self._errors(data)))
        data = self._mutated()
        data["vehicles"][0]["sources"][0]["field_locators"]["own_weight_kg"] = "brochure 1,810 kg"
        self.assertTrue(any("binds quarantined field" in e for e in self._errors(data)))
        data = self._mutated()
        tesla = self._vehicle(data, "tesla.model-3.highland.rwd-60")
        tesla["sources"][0]["field_locators"]["battery_usable_wh"] = "57.5 kWh"
        self.assertTrue(any("binds quarantined field energy.battery_usable_wh" in e for e in self._errors(data)))

    def test_statutory_and_battery_quarantine_preserved_exactly(self) -> None:
        for vid in ("tesla.model-3.highland.rwd-60", "tesla.model-y.juniper.rwd-60"):
            data = self._mutated()
            veh = self._vehicle(data, vid)
            veh["quarantined_fields"] = [q for q in veh["quarantined_fields"] if q["field"] != "energy.battery_usable_wh"]
            veh["unresolved_fields"] = ["battery_usable_wh RESOLVED 57.5 kWh"]
            with self.subTest(vid=vid):
                self.assertTrue(any("energy.battery_usable_wh quarantined" in e for e in self._errors(data)))
        for veh_index in range(len(self.data["vehicles"])):
            data = self._mutated()
            veh = data["vehicles"][veh_index]
            veh["quarantined_fields"] = [q for q in veh["quarantined_fields"] if q["field"] != "dimensions.own_weight_kg"]
            with self.subTest(vid=veh["variant_id"]):
                self.assertTrue(any("dimensions.own_weight_kg quarantined" in e for e in self._errors(data)))


if __name__ == "__main__":
    unittest.main()
