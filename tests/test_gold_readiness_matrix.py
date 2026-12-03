"""Tests verifying A29 GOLD per-vehicle, per-market readiness matrix."""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from gold_readiness_matrix import (  # noqa: E402
    DEFAULT_JSON_OUT,
    DEFAULT_MD_OUT,
    VALID_STATUSES,
    build_readiness_matrix,
)


class GoldReadinessMatrixTests(unittest.TestCase):
    def test_committed_artifacts_match_generator_and_preserve_all_axes(self) -> None:
        generated = build_readiness_matrix()
        committed = json.loads(DEFAULT_JSON_OUT.read_text(encoding="utf-8"))
        self.assertEqual(committed, generated)
        self.assertTrue(DEFAULT_MD_OUT.is_file())
        self.assertEqual(len(committed["entries"]), 12)
        self.assertFalse(committed["gates"]["VERIFIED_RETRIEVAL_AVAILABLE"])

        for row in committed["entries"]:
            for axis in ("technical_readiness", "price_readiness", "tax_readiness", "publication_readiness"):
                self.assertIn(row[axis], VALID_STATUSES)
            # No premature publication while verification gate is closed.
            self.assertEqual(row["publication_readiness"], "BLOCKED")

        by_key = {(r["variant_id"], r["market"]): r for r in committed["entries"]}
        self.assertEqual(by_key[("kia.ev3.my27.air-long-range-fwd", "DE")]["tax_readiness"], "READY")
        self.assertEqual(by_key[("kia.ev3.my27.air-long-range-fwd", "AT")]["tax_readiness"], "BLOCKED")
        self.assertEqual(by_key[("tesla.model-3.highland.rwd-60", "DE")]["technical_readiness"], "BLOCKED")


if __name__ == "__main__":
    unittest.main()
