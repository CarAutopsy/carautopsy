import json
import tempfile
import unittest
from pathlib import Path

from scripts.validate_catalog import validate_catalog


VALID_RECORD = {
    "schema_version": "1.0.0",
    "variant_id": "test.make.model",
    "status": "current",
    "identity": {"make": "Test"},
    "provenance": {"confidence": "low"},
}


class CatalogValidationTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        self.catalog = self.root / "catalog"
        self.catalog.mkdir()
        self.schema = self.root / "schema.json"
        self.schema.write_text(
            json.dumps({
                "$schema": "http://json-schema.org/draft-07/schema#",
                "type": "object",
                "required": ["schema_version", "variant_id", "status", "identity", "provenance"],
                "properties": {
                    "schema_version": {"type": "string"},
                    "variant_id": {"type": "string"},
                    "status": {"type": "string"},
                    "identity": {"type": "object", "required": ["make"],
                                 "properties": {"make": {"type": "string"}}},
                    "provenance": {"type": "object", "required": ["confidence"],
                                   "properties": {"confidence": {"enum": ["low", "medium", "high", "official"]}}},
                },
            }),
            encoding="utf-8",
        )

    def tearDown(self):
        self.temp_dir.cleanup()

    def write_record(self, name, record):
        (self.catalog / name).write_text(json.dumps(record), encoding="utf-8")

    def test_accepts_valid_sparse_record(self):
        self.write_record("valid.json", VALID_RECORD)
        self.assertEqual(validate_catalog(self.catalog, self.schema), [])

    def test_reports_missing_required_fields_and_wrong_types(self):
        self.write_record("invalid.json", {"variant_id": 42, "identity": [], "provenance": {}})
        errors = validate_catalog(self.catalog, self.schema)
        self.assertTrue(any("schema_version" in error for error in errors))
        self.assertTrue(any("variant_id" in error for error in errors))
        self.assertTrue(any("identity" in error for error in errors))

    def test_reports_invalid_json_with_filename(self):
        (self.catalog / "broken.json").write_text("{not-json", encoding="utf-8")
        errors = validate_catalog(self.catalog, self.schema)
        self.assertTrue(any("broken.json" in error and "invalid JSON" in error for error in errors))

    def test_reports_duplicate_variant_ids(self):
        self.write_record("one.json", VALID_RECORD)
        self.write_record("two.json", VALID_RECORD)
        errors = validate_catalog(self.catalog, self.schema)
        self.assertTrue(any("duplicate variant_id" in error for error in errors))

    def test_reports_empty_catalog(self):
        errors = validate_catalog(self.catalog, self.schema)
        self.assertTrue(any("No vehicle JSON files found" in error for error in errors))

    def test_reports_invalid_schema(self):
        self.schema.write_text('{"type": "not-a-json-schema-type"}', encoding="utf-8")
        self.write_record("valid.json", VALID_RECORD)
        errors = validate_catalog(self.catalog, self.schema)
        self.assertTrue(any("Schema error" in error for error in errors))

    def test_rejects_duplicate_and_colliding_aliases(self):
        self.write_record(
            "canonical.json",
            {**VALID_RECORD, "variant_id": "kia.ev3.my25.long-range-fwd", "aliases": ["kia.ev3.my25.long-range-rwd"]},
        )
        self.write_record(
            "duplicate_alias.json",
            {**VALID_RECORD, "variant_id": "other.variant", "aliases": ["kia.ev3.my25.long-range-rwd"]},
        )
        errors = validate_catalog(self.catalog, self.schema)
        self.assertTrue(any("duplicate alias" in error for error in errors), errors)

        self.write_record(
            "duplicate_alias.json",
            {**VALID_RECORD, "variant_id": "kia.ev3.my25.long-range-rwd"},
        )
        errors = validate_catalog(self.catalog, self.schema)
        self.assertTrue(any("collides with alias" in error for error in errors), errors)

    def test_committed_catalog_has_canonical_kia_ev3_fwd_without_duplicate(self):
        repo_root = Path(__file__).resolve().parents[1]
        variants_dir = repo_root / "catalog" / "variants"
        self.assertTrue((variants_dir / "kia.ev3.my25.long-range-fwd.json").is_file())
        self.assertFalse((variants_dir / "kia.ev3.my25.long-range-rwd.json").exists())
        self.assertEqual(
            validate_catalog(variants_dir, repo_root / "schemas" / "vehicle-variant.schema.json"),
            [],
        )

    def test_rejects_implausible_battery_capacities(self):
        for bad_wh in (60_000_000, 300_001, 499, 0, -1000):
            record = {**VALID_RECORD, "energy": {"battery_usable_wh": bad_wh}}
            self.write_record("bad_battery.json", record)
            errors = validate_catalog(self.catalog, self.schema)
            self.assertTrue(
                any("energy.battery_usable_wh" in error and "implausible" in error for error in errors),
                (bad_wh, errors),
            )

    def test_rejects_usable_battery_exceeding_gross_battery(self):
        record = {**VALID_RECORD, "energy": {"battery_usable_wh": 65_000, "battery_gross_wh": 60_000}}
        self.write_record("inverted.json", record)
        errors = validate_catalog(self.catalog, self.schema)
        self.assertTrue(any("exceeds energy.battery_gross_wh" in error for error in errors), errors)

    def test_quarantined_tesla_model_3_passes_catalog_validation_without_guessed_battery(self):
        repo_root = Path(__file__).resolve().parents[1]
        self.assertEqual(
            validate_catalog(repo_root / "catalog" / "variants", repo_root / "schemas" / "vehicle-variant.schema.json"),
            [],
        )
        m3 = json.loads((repo_root / "catalog" / "variants" / "tesla.model-3.highland.rwd-60.json").read_text(encoding="utf-8"))
        self.assertIsNone(m3["energy"]["battery_usable_wh"])
        self.assertEqual(m3["offers"], [])
        self.assertEqual(m3["extensions"]["quarantine"]["status"], "quarantined")


if __name__ == "__main__":
    unittest.main()
