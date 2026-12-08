import json
from pathlib import Path
import unittest

from scripts.build_first100_public_dispatch import (
    ASSIGNMENTS_PATH,
    CHINESE_MANUFACTURERS,
    OUT_JSON_PATH,
    OUT_MD_PATH,
    assert_public_only_clean,
    build_dispatch,
)


class First100PublicDispatchTests(unittest.TestCase):
    def test_dispatch_covers_exact_41_families_and_all_7_required_fields(self) -> None:
        payload, md_text = build_dispatch()
        assign_doc = json.loads(ASSIGNMENTS_PATH.read_text(encoding="utf-8"))
        expected_families = [r["canonical_family"] for r in assign_doc["assignments"]]
        actual_families = [r["canonical_family"] for r in payload["families"]]

        self.assertEqual(payload["privacy_scope"], "PUBLIC_ONLY")
        self.assertEqual(payload["total_families"], 41)
        self.assertEqual(len(actual_families), 41)
        self.assertEqual(len(set(actual_families)), 41)
        self.assertEqual(set(actual_families), set(expected_families))
        self.assertEqual(
            payload["counts_by_agent"],
            {"Cline": 20, "DeepSeek": 10, "Gemini": 9, "OpenCode": 2},
        )
        self.assertEqual(payload["counts_by_inventory_state"], {"ALIAS_RECONCILED_PARTIAL": 12, "UNPOPULATED_GAP": 29})

        required_fields = (
            "sales_priority_rank",
            "manufacturer",
            "model",
            "missing_configurations",
            "existing_research_submissions",
            "missing_tco_critical_fields",
            "suggested_authoritative_sources",
            "assigned_research_agent",
        )
        for row in payload["families"]:
            for key in required_fields:
                self.assertIn(key, row)
                self.assertTrue(row[key], f"{row['canonical_family']} empty {key}")
            if row["manufacturer"] in CHINESE_MANUFACTURERS:
                self.assertEqual(row["assigned_research_agent"], "Cline")

        # Fail-closed PUBLIC_ONLY sanitization check on both outputs and exclusion of LOCAL_ONLY #168
        json_text = json.dumps(payload, indent=2, ensure_ascii=False)
        assert_public_only_clean(json_text, "test dispatch JSON")
        assert_public_only_clean(md_text, "test dispatch MD")
        leaf = next(r for r in payload["families"] if r["canonical_family"] == "Nissan Leaf")
        self.assertEqual(leaf["existing_research_submissions"], ["FareGraph/nexus#170"])
        self.assertLess(len(md_text.encode("utf-8")), 60000)

    def test_written_artifacts_match_clean_public_only_contract(self) -> None:
        if not OUT_JSON_PATH.exists() or not OUT_MD_PATH.exists():
            self.skipTest("Dispatch outputs not yet generated")
        doc = json.loads(OUT_JSON_PATH.read_text(encoding="utf-8"))
        md = OUT_MD_PATH.read_text(encoding="utf-8")
        self.assertEqual(doc["total_families"], 41)
        self.assertEqual(doc["chinese_oem_assignee"], "Cline")
        assert_public_only_clean(OUT_JSON_PATH.read_text(encoding="utf-8"), "disk JSON")
        assert_public_only_clean(md, "disk MD")


if __name__ == "__main__":
    unittest.main()
