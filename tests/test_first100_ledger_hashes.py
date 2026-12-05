"""Recompute the self-declared LF SHA-256 values and family-derived counts of the
FIRST100 research ledgers (data/research/first100), so a stale pin fails CI."""
from __future__ import annotations

import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIRST100 = ROOT / "data" / "research" / "first100"
V1 = FIRST100 / "first100_family_ledger_20261205.json"
V2 = FIRST100 / "first100_family_ledger_20261205_v2.json"
V2_MD = FIRST100 / "first100_family_ledger_20261205_v2.md"
TRIAL = FIRST100 / "trial_input_candidates_20261205.json"

V1_SHA = "de6d9d4a1a260cedd66f5420684cf0d788a2c606aee7a74e775784969842a8c4"
V2_SHA = "7728b8dbf855ecdac86f5b806a065625bcc582894c0eb06fa508701302a18e59"
TRIAL_SHA = "c66102f11a038e3ea3967043ea2371ac95cebdc8e5bc52f94c145a6af828ab4c"


def lf_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


class First100LedgerHashTests(unittest.TestCase):
    def test_v1_hash_matches_v2_supersedes_block(self) -> None:
        v2 = json.loads(V2.read_text(encoding="utf-8"))
        self.assertEqual(v2["supersedes"]["json_sha256_lf"], V1_SHA)
        self.assertEqual(lf_sha256(V1), V1_SHA)

    def test_v2_hash_matches_md_declaration(self) -> None:
        self.assertEqual(lf_sha256(V2), V2_SHA)
        self.assertIn(V2_SHA, V2_MD.read_text(encoding="utf-8"))

    def test_trial_candidates_hash_matches_md_declaration(self) -> None:
        self.assertEqual(lf_sha256(TRIAL), TRIAL_SHA)
        self.assertIn(TRIAL_SHA, V2_MD.read_text(encoding="utf-8"))

    def test_trial_candidates_have_no_null_classification(self) -> None:
        trial = json.loads(TRIAL.read_text(encoding="utf-8"))
        for car in trial["cars"].values():
            for cand in car["candidates"]:
                self.assertIsInstance(cand["classification"], str)
                for key in ("audit_caveat", "source_url"):
                    self.assertIsNot(cand.get(key, ""), None)

    def test_family_derived_counts_in_md(self) -> None:
        v2 = json.loads(V2.read_text(encoding="utf-8"))
        sources = [s for fam in v2["families"] for s in fam.get("sources", [])]
        intake = [s for s in sources if "payload_sha256" in s]
        staged = [s for s in sources if "nexus_pr" in s]
        pairs = {(s["nexus_issue"], s["payload_sha256"]) for s in intake}
        self.assertEqual(
            (len(sources), len(intake), len(staged), len(pairs)), (351, 297, 35, 50)
        )


if __name__ == "__main__":
    unittest.main()
