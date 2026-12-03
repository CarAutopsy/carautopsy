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


if __name__ == "__main__":
    unittest.main()
