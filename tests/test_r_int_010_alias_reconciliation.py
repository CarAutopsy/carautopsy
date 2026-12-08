"""Unit tests for Wave 1 deterministic FIRST100 family alias reconciler (R-INT-010)."""
from __future__ import annotations

import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
for p in (str(ROOT), str(SCRIPTS)):
    if p not in sys.path:
        sys.path.insert(0, p)

import first100_alias_reconciler as reconciler  # noqa: E402


EXPECTED_12_FAMILIES: dict[str, tuple[str, list[str]]] = {
    "BYD Seal U / Seal U DM-i": (
        "byd",
        [
            "byd.seal-u-dm-i-boost-comfort-design-awd.standard.phev",
            "byd.seal-u-dm-i.standard.phev",
        ],
    ),
    "BYD Shark": (
        "byd",
        [
            "byd.shark-dmo.standard.phev",
        ],
    ),
    "Ford Puma": (
        "ford",
        [
            "ford.puma-gen-e-bx726.standard.fwd.bev",
        ],
    ),
    "Ford Tourneo Courier / E-Tourneo Courier": (
        "ford",
        [
            "ford.e-tourneo-courier-v769-m1-passenger.standard.fwd.bev",
        ],
    ),
    "JAECOO 8": (
        "jaecoo",
        [
            "jaecoo.8-plug-in-hybrid-shs-awd.standard.phev",
        ],
    ),
    "MG HS": (
        "mg",
        [
            "mg.hs-phev-comfort-luxury.standard.phev",
        ],
    ),
    "MG ZS": (
        "mg",
        [
            "mg.zs-hybrid-select-comfort-luxury.standard.hev",
        ],
    ),
    "MG4 EV": (
        "mg",
        [
            "mg.mg4-ev-urban.comfort-long-range.unknown",
            "mg.mg4-ev-urban.comfort-standard-range.unknown",
            "mg.mg4-ev-urban.luxury-design-edition.bev",
        ],
    ),
    "MGS5 EV": (
        "mg",
        [
            "mg.mgs5-ev.comfort-long-range.bev",
            "mg.mgs5-ev.comfort-standard-range.bev",
            "mg.mgs5-ev.luxury-long-range.bev",
        ],
    ),
    "OMODA 5": (
        "omoda",
        [
            "omoda.5-hybrid-shs-comfort-premium.standard.hev",
            "omoda.5-hybrid-shs.standard.hev",
        ],
    ),
    "OMODA 7": (
        "omoda",
        [
            "omoda.7-plug-in-hybrid-shs.standard.phev",
        ],
    ),
    "OMODA 9": (
        "omoda",
        [
            "omoda.9-plug-in-hybrid-shs-awd.standard.phev",
        ],
    ),
}


class First100AliasReconciliationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.inv = json.loads(
            (ROOT / "data/inventory/consolidated_vehicle_inventory.json").read_text(
                encoding="utf-8"
            )
        )
        cls.assignments = json.loads(
            (ROOT / "data/inventory/first100_missing_41_assignments.json").read_text(
                encoding="utf-8"
            )
        )

    def test_all_12_oc_alias_recon_families_match_assignments_and_reconcile(self) -> None:
        self.assertEqual(sorted(reconciler.ALIAS_FAMILY_RULES.keys()), sorted(EXPECTED_12_FAMILIES.keys()))
        is_public = self.inv.get("nexus_scope") == "PUBLIC_ONLY"

        result = reconciler.reconcile_first100_family_aliases(
            self.inv["configurations"], self.inv["family_gaps"]
        )
        self.assertEqual(result["total_target_families"], 12)
        self.assertEqual(result["resolved_families_count"], 12)
        self.assertEqual(result["unpopulated_families_count"], 0)
        if is_public:
            self.assertGreaterEqual(result["total_reconciled_configs"], 45)
            self.assertEqual(result["remaining_family_gaps_count"], len(self.inv["family_gaps"]))
            self.assertLessEqual(result["remaining_family_gaps_count"], 31)
        else:
            self.assertGreaterEqual(result["total_reconciled_configs"], 46)
            self.assertEqual(result["remaining_family_gaps_count"], len(self.inv["family_gaps"]))
            self.assertLessEqual(result["remaining_family_gaps_count"], 29)
            self.assertIn(result["input_family_gaps_count"], (1, 2, 9, 10, 15, 19, 29, 41))

        for fam_name, (expected_make_slug, expected_cids) in EXPECTED_12_FAMILIES.items():
            entry = result["by_family"][fam_name]
            self.assertEqual(entry["status"], reconciler.STATUS_RESOLVED)
            self.assertEqual(entry["make_slug"], expected_make_slug)
            if not is_public:
                self.assertTrue(set(expected_cids).issubset(set(entry["reconciled_configs"])))
                self.assertGreaterEqual(entry["reconciled_configs_count"], len(expected_cids))
            else:
                self.assertGreaterEqual(entry["reconciled_configs_count"], 1)

    def test_strict_make_and_model_boundaries_prevent_false_positives(self) -> None:
        by_cid = {c["config_id"]: c for c in self.inv["configurations"]}
        result = reconciler.reconcile_first100_family_aliases(
            self.inv["configurations"], self.inv["family_gaps"]
        )

        # Every reconciled config_id must exist in the inventory and strictly match its rule make_slug & alias_model_slugs
        all_reconciled: list[str] = []
        for entry in result["families"]:
            rule = reconciler.ALIAS_FAMILY_RULES[entry["canonical_family"]]
            for cid in entry["reconciled_configs"]:
                all_reconciled.append(cid)
                self.assertIn(cid, by_cid)
                cfg = by_cid[cid]
                self.assertEqual(cfg["make_slug"], rule["make_slug"])
                self.assertIn(cfg["model_slug"], rule["alias_model_slugs"])
                self.assertTrue(cid.startswith(f"{rule['make_slug']}."))

        # Disjoint across all 12 families
        self.assertEqual(len(all_reconciled), len(set(all_reconciled)))

        # Sibling models in the real inventory must NOT match any of the 12 families
        non_matching_siblings = [
            "byd.atto-2.active.bev",
            "byd.atto-3.ev-design.bev",
            "byd.dolphin-surf.active-30-kwh.bev",
            "byd.seal-6-dm-i-touring.standard.phev",
            "byd.tang.standard.bev",
            "ford.e-tourneo-custom-v710-m1-passenger-up-to-9-seats.standard.rwd.bev",
            "ford.explorer-ev.extended-range-77-kwh-select.bev",
            "ford.kuga.standard.hev",
            "jaecoo.5.bev.bev",
            "jaecoo.7.hev.hev",
            "jaecoo.7.phev-4x4.awd.phev",
        ]
        for sibling_cid in non_matching_siblings:
            if sibling_cid in by_cid:
                self.assertIsNone(reconciler.canonical_family_for_config(by_cid[sibling_cid]))
            self.assertIsNone(reconciler.canonical_family_for_config(sibling_cid))

        # Synthetic cross-make or mismatched-slug records must be rejected
        false_positive_probes = [
            {
                "config_id": "ford.hs-phev-comfort-luxury.standard.phev",
                "make": "Ford",
                "make_slug": "ford",
                "model": "HS PHEV",
                "model_slug": "hs-phev-comfort-luxury",
            },
            {
                "config_id": "mg.mg4-ev-urban.luxury-design-edition.bev",
                "make": "MG",
                "make_slug": "mg",
                "model": "HS PHEV",
                "model_slug": "hs-phev-comfort-luxury",
            },
            {
                "config_id": "mg.hs-phev-comfort-luxury.standard.phev",
                "make": "BYD",
                "make_slug": "byd",
                "model": "HS PHEV",
                "model_slug": "hs-phev-comfort-luxury",
            },
            {
                "config_id": "omoda.8-plug-in-hybrid-shs-awd.standard.phev",
                "make": "OMODA",
                "make_slug": "omoda",
                "model": "8 Plug-in Hybrid",
                "model_slug": "8-plug-in-hybrid-shs-awd",
            },
        ]
        for probe in false_positive_probes:
            self.assertIsNone(reconciler.canonical_family_for_config(probe))

    def test_no_artificial_configs_created_when_families_unpopulated(self) -> None:
        # Remove BYD Shark and MG4 EV configurations from a copy of configurations
        filtered_configs = [
            c
            for c in self.inv["configurations"]
            if not c["config_id"].startswith(("byd.shark", "mg.mg4"))
        ]
        orig_len = len(filtered_configs)
        gaps_copy = copy.deepcopy(self.inv["family_gaps"])
        existing_names = {g["canonical_family"] for g in gaps_copy}
        for fam in ("BYD Shark", "MG4 EV", "Ford Puma"):
            if fam not in existing_names:
                gaps_copy.append({"canonical_family": fam, "make": fam.split()[0], "target_rank": None, "ledger_status": "researched"})

        result = reconciler.reconcile_first100_family_aliases(filtered_configs, gaps_copy)

        # Input lists are never mutated and no synthetic configs are fabricated
        self.assertEqual(len(filtered_configs), orig_len)
        self.assertEqual(result["total_target_families"], 12)
        self.assertEqual(result["resolved_families_count"], 10)
        self.assertEqual(result["unpopulated_families_count"], 2)
        self.assertEqual(result["unpopulated_family_names"], ["BYD Shark", "MG4 EV"])

        shark_entry = result["by_family"]["BYD Shark"]
        self.assertEqual(shark_entry["status"], reconciler.STATUS_UNPOPULATED)
        self.assertEqual(shark_entry["reconciled_configs"], [])
        self.assertEqual(shark_entry["reconciled_configs_count"], 0)
        self.assertEqual(shark_entry["reconciled_config_details"], [])

        mg4_entry = result["by_family"]["MG4 EV"]
        self.assertEqual(mg4_entry["status"], reconciler.STATUS_UNPOPULATED)
        self.assertEqual(mg4_entry["reconciled_configs"], [])
        self.assertEqual(mg4_entry["reconciled_configs_count"], 0)

        # Unpopulated families MUST remain in remaining_family_gaps
        remaining_names = {g["canonical_family"] for g in result["remaining_family_gaps"]}
        self.assertIn("BYD Shark", remaining_names)
        self.assertIn("MG4 EV", remaining_names)
        self.assertNotIn("Ford Puma", remaining_names)
        self.assertGreaterEqual(result["remaining_family_gaps_count"], len(self.inv["family_gaps"]) + 2)

    def test_json_and_markdown_reports_are_deterministic(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            j1, m1 = tmp / "r1.json", tmp / "r1.md"
            j2, m2 = tmp / "r2.json", tmp / "r2.md"

            rep1 = reconciler.build_alias_reconciliation_report(
                out_json_path=j1, out_md_path=m1, write_files=True
            )
            rep2 = reconciler.build_alias_reconciliation_report(
                out_json_path=j2, out_md_path=m2, write_files=True
            )

            self.assertEqual(rep1, rep2)
            self.assertTrue(rep1["assignments_manifest_verified"])
            self.assertEqual(
                j1.read_text(encoding="utf-8"),
                j2.read_text(encoding="utf-8"),
            )
            self.assertEqual(
                m1.read_text(encoding="utf-8"),
                m2.read_text(encoding="utf-8"),
            )
            md_text = m1.read_text(encoding="utf-8")
            for fam in EXPECTED_12_FAMILIES:
                self.assertIn(fam, md_text)


if __name__ == "__main__":
    unittest.main()
