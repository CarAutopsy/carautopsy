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
V2_SHA = "9b4357f78b745038eb6ad9067b8e0043475541acae2bca5d26c168e11b53af10"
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
        main = [s for s in sources if "payload_sha256" not in s and "nexus_pr" not in s]
        counts = (len(sources), len(intake), len(staged), len(main), len(pairs))
        self.assertEqual(counts, (351, 297, 35, 19, 50))
        provenance = v2["evidence_policy"]["intake_payload_provenance"]
        missing = sorted({i for i, _ in pairs} - set(provenance["issue_enumeration_exact"]))
        self.assertEqual(missing, [176, 177, 179, 182, 189, 190, 191, 193])
        recount = provenance["family_source_recount"]
        self.assertEqual(recount["distinct_nexus_issue_payload_sha256_pairs_in_families"], 50)
        self.assertEqual(recount["issues_in_family_sources_missing_from_issue_enumeration_exact"], missing)
        classes = v2["evidence_policy"]["source_provenance_classes"]["family_source_recount"]
        self.assertEqual(
            (classes["total"], classes["intake_payload_entries"], classes["staged_pr_entries"],
             classes["carautopsy_main_entries"]),
            (351, 297, 35, 19),
        )
        md = V2_MD.read_text(encoding="utf-8")
        for figure in ("351 family source entries", "297 with nexus locator", "35 staged",
                       "19 CarAutopsy-main", "50 distinct", "#176, #177, #179, #182, #189, #190, #191 and #193"):
            self.assertIn(figure, md)


if __name__ == "__main__":
    unittest.main()
