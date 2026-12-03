"""Tests for A28 explicit source permission manifest and authorization guards."""
from __future__ import annotations

import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from validate_source_permissions import (  # noqa: E402
    DEFAULT_DOC,
    DEFAULT_MANIFEST,
    is_action_authorized,
    main,
    validate_permission_manifest,
)


class SourcePermissionsTests(unittest.TestCase):
    def test_manifest_passes_validation_and_keeps_sources_unactivated(self) -> None:
        self.assertEqual(validate_permission_manifest(DEFAULT_MANIFEST, DEFAULT_DOC), [])
        self.assertEqual(main([]), 0)

    def test_public_availability_alone_never_grants_authorization(self) -> None:
        data = json.loads(DEFAULT_MANIFEST.read_text(encoding="utf-8"))
        rdw = next(d for d in data["datasets"] if d["dataset_id"] == "nl-rdw-open-data")
        self.assertTrue(rdw["publicly_available"])
        self.assertFalse(rdw["owner_authorized"])
        ok, reason = is_action_authorized(rdw, "retrieval")
        self.assertFalse(ok)
        self.assertIn("public availability alone", reason)

    def test_expiry_revocation_and_oem_redistribution_fail_closed(self) -> None:
        data = json.loads(DEFAULT_MANIFEST.read_text(encoding="utf-8"))
        ademe = copy.deepcopy(next(d for d in data["datasets"] if d["dataset_id"] == "fr-ademe-car-labelling"))
        ademe["owner_authorized"] = True

        self.assertTrue(is_action_authorized(ademe, "retrieval", as_of_date="2026-12-03")[0])
        self.assertFalse(is_action_authorized(ademe, "retrieval", as_of_date="2028-01-01")[0])

        revoked = copy.deepcopy(ademe)
        revoked["revocation"]["revoked"] = True
        self.assertFalse(is_action_authorized(revoked, "retrieval")[0])

        oem = copy.deepcopy(next(d for d in data["datasets"] if d["dataset_id"] == "oem-pricelists-at-de"))
        oem["owner_authorized"] = True
        ok, msg = is_action_authorized(oem, "redistribution")
        self.assertFalse(ok)
        self.assertIn("disallowed", msg)


if __name__ == "__main__":
    unittest.main()
