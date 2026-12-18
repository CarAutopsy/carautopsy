"""Integrity checks for the TERMINUS B024 Europe II closure package."""
from __future__ import annotations

import hashlib
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AUDIT = ROOT / "docs/audits/terminus-final"


class TerminusFinalDeliverables(unittest.TestCase):
    def git(self, *args: str) -> bytes:
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, check=True).stdout

    def test_sha256sums_match_committed_head_bytes(self):
        if subprocess.run(["git", "rev-parse", "--is-inside-work-tree"], cwd=ROOT,
                          capture_output=True).returncode != 0:
            self.skipTest("not a git checkout")
        lines = (AUDIT / "SHA256SUMS").read_text(encoding="utf-8").splitlines()
        self.assertTrue(lines)
        for line in lines:
            digest, name = line.split("  ", 1)
            blob = self.git("show", f"HEAD:docs/audits/terminus-final/{name}")
            self.assertEqual(hashlib.sha256(blob).hexdigest(), digest, name)
            self.assertNotIn(b"\r\n", blob, f"{name}: committed bytes must be LF")


if __name__ == "__main__":
    unittest.main()
