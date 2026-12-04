"""Tests for A28 explicit source permission manifest and fail-closed authorization guards."""
from __future__ import annotations

import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from validate_source_permissions import (  # noqa: E402
    DEFAULT_DOC,
    DEFAULT_MANIFEST,
    evaluate_policy_admissibility,
    is_action_authorized,
    main,
    validate_permission_manifest,
)


class SourcePermissionsTests(unittest.TestCase):
    def test_manifest_passes_validation_and_keeps_sources_unactivated(self) -> None:
        self.assertEqual(validate_permission_manifest(DEFAULT_MANIFEST, DEFAULT_DOC), [])
        self.assertEqual(main([]), 0)

    def test_caller_owner_authorized_and_forged_receipt_cannot_enable_runtime(self) -> None:
        data = json.loads(DEFAULT_MANIFEST.read_text(encoding="utf-8"))
        rdw = copy.deepcopy(next(d for d in data["datasets"] if d["dataset_id"] == "nl-rdw-open-data"))
        self.assertTrue(rdw["publicly_available"])
        self.assertFalse(rdw["owner_authorized"])

        # Explicit evaluation_date is mandatory (no frozen default clock).
        with self.assertRaises(TypeError):
            is_action_authorized(rdw, "retrieval")  # type: ignore[call-arg]

        # Even caller-mutated owner_authorized=True + forged receipt stays blocked while gate is False.
        rdw["owner_authorized"] = True
        forged_receipt = {"dataset_id": "nl-rdw-open-data", "action": "retrieval", "signed": "self-attested"}
        ok, reason = is_action_authorized(
            rdw,
            "retrieval",
            evaluation_date="2026-12-03",
            authority_receipt=forged_receipt,
            authority_verifier=lambda _d, _a, _r: True,
        )
        self.assertFalse(ok)
        self.assertIn("VERIFIED_RETRIEVAL_AVAILABLE", reason)

    def test_impossible_dates_missing_revocation_expiry_and_advisory_policy(self) -> None:
        data = json.loads(DEFAULT_MANIFEST.read_text(encoding="utf-8"))
        ademe = copy.deepcopy(next(d for d in data["datasets"] if d["dataset_id"] == "fr-ademe-car-labelling"))

        # Advisory policy check passes before expiry, fails on expiry/impossible dates/revocation.
        self.assertTrue(evaluate_policy_admissibility(ademe, "retrieval", evaluation_date="2026-12-03")[0])
        self.assertFalse(evaluate_policy_admissibility(ademe, "retrieval", evaluation_date="2028-01-01")[0])
        self.assertFalse(evaluate_policy_admissibility(ademe, "retrieval", evaluation_date="2026-02-30")[0])

        # Missing or malformed revocation must fail closed.
        missing_rev = copy.deepcopy(ademe)
        del missing_rev["revocation"]
        self.assertFalse(evaluate_policy_admissibility(missing_rev, "retrieval", evaluation_date="2026-12-03")[0])

        str_rev = copy.deepcopy(ademe)
        str_rev["revocation"]["revoked"] = "false"
        self.assertFalse(evaluate_policy_admissibility(str_rev, "retrieval", evaluation_date="2026-12-03")[0])

        revoked = copy.deepcopy(ademe)
        revoked["revocation"]["revoked"] = True
        self.assertFalse(evaluate_policy_admissibility(revoked, "retrieval", evaluation_date="2026-12-03")[0])

        # OEM binary redistribution stays disallowed even in advisory mode.
        oem = copy.deepcopy(next(d for d in data["datasets"] if d["dataset_id"] == "oem-pricelists-at-de"))
        ok, msg = evaluate_policy_admissibility(oem, "redistribution", evaluation_date="2026-12-03")
        self.assertFalse(ok)
        self.assertIn("disallowed", msg)

    def test_rejects_duplicate_json_keys_duplicate_dataset_ids_and_impossible_expiry(self) -> None:
        base = json.loads(DEFAULT_MANIFEST.read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)

            dup_key_manifest = tmp_dir / "dup_key.json"
            dup_key_manifest.write_text('{"schema_version": "1", "schema_version": "2"}', encoding="utf-8")
            errs_key = validate_permission_manifest(dup_key_manifest, DEFAULT_DOC)
            self.assertTrue(any("Duplicate JSON object key" in e for e in errs_key))

            dup_id = copy.deepcopy(base)
            dup_id["datasets"].append(copy.deepcopy(dup_id["datasets"][0]))
            dup_id_path = tmp_dir / "dup_id.json"
            dup_id_path.write_text(json.dumps(dup_id), encoding="utf-8")
            errs_id = validate_permission_manifest(dup_id_path, DEFAULT_DOC)
            self.assertTrue(any("duplicate dataset_id" in e for e in errs_id))

            bad_date = copy.deepcopy(base)
            bad_date["datasets"][0]["expiry"]["expires_on"] = "2026-02-30"
            bad_date_path = tmp_dir / "bad_date.json"
            bad_date_path.write_text(json.dumps(bad_date), encoding="utf-8")
            errs_date = validate_permission_manifest(bad_date_path, DEFAULT_DOC)
            self.assertTrue(any("impossible calendar date" in e for e in errs_date))


if __name__ == "__main__":
    unittest.main()
