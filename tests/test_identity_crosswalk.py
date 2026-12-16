"""WO-1b AT-6 and AT-7: exact identity only. Synthetic fixtures."""
import ast
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from canonical_config_resolution import resolve  # noqa: E402
from identity_crosswalk import crosswalk_row  # noqa: E402

DIGESTS = {"snapshot_sha256": "a" * 64, "row_sha256": "b" * 64, "config_id": "test.config"}
IDENTITY = {"make": "test", "model": "m", "generation": "g", "trim": "t", "powertrain": "bev", "drivetrain": "rwd"}
INVENTORY = {**IDENTITY, "model_year": 2025}


def variant(variant_id):
    return {"variant_id": variant_id, "identity": {**IDENTITY, "model_year_from": 2025},
            "offers": [{"country": "AT"}]}


class IdentityCrosswalkTests(unittest.TestCase):
    def test_exact_match_needs_a_ca_id(self):
        resolution = resolve(INVENTORY, [variant("one")], "AT")
        row = crosswalk_row(resolution, ca_id="ca-test-1", **DIGESTS)
        self.assertEqual((row["mapping_status"], row["ca_id"]), ("accepted", "ca-test-1"))
        with self.assertRaises(ValueError):
            crosswalk_row(resolution, **DIGESTS)

    def test_ambiguous_and_no_match_never_select(self):
        for variants, status in (([variant("one"), variant("two")], "ambiguous"), ([], "unresolved")):
            resolution = resolve(INVENTORY, variants, "AT")
            row = crosswalk_row(resolution, **DIGESTS)
            self.assertEqual((row["mapping_status"], row["ca_id"]), (status, None))
            with self.assertRaises(ValueError):
                crosswalk_row(resolution, ca_id="ca-test-1", **DIGESTS)

    def test_tesla_identities_stay_unresolved(self):
        rows = json.loads((ROOT / "data/inventory/tesla_identity_mapping_matrix.json").read_text(encoding="utf-8"))["rows"]
        self.assertEqual(len({row["inventory_id"] for row in rows}), 34)
        self.assertEqual({row["resolution_status"] for row in rows}, {"no_match"})

    def test_identity_code_imports_no_fuzzy_matching(self):
        banned = {"difflib", "fuzzywuzzy", "rapidfuzz", "jellyfish", "Levenshtein", "thefuzz"}
        for name in ("canonical_config_resolution.py", "identity_crosswalk.py"):
            for node in ast.walk(ast.parse((ROOT / "scripts" / name).read_text(encoding="utf-8"))):
                modules = ([alias.name for alias in node.names] if isinstance(node, ast.Import)
                           else [node.module or ""] if isinstance(node, ast.ImportFrom) else [])
                self.assertFalse(banned & {module.split(".")[0] for module in modules}, name)


if __name__ == "__main__":
    unittest.main()
