"""Offline unit tests for honest EEA mass-column mapping.

Work order CA-QWEN-EEA-MASS-20261130. EEA CO2 microdata column "m (kg)" is the
mass of the vehicle in running order and "Mt" is the WLTP test mass. Neither is
the technically permissible maximum laden mass and neither is the registration
Eigengewicht, so neither may populate those statutory fields.
"""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import propose_eea_mass_correction as proposal_builder  # noqa: E402
from validate_bulk_source import map_record  # noqa: E402
from validate_eea_with_adapters import map_row  # noqa: E402

CATALOG_VARIANTS = ROOT / "catalog" / "variants"
PROPOSAL_PATH = ROOT / "docs" / "research" / "eea-mass-correction-proposal-20261130.json"
SCHEMA_PATH = ROOT / "schemas" / "vehicle-variant.schema.json"

RUNNING_ORDER_KG = 1489.0
TEST_MASS_KG = 1616.0
MISSING_MASS_FINDING = "dimensions.max_permissible_mass_kg must be a finite positive number"

ICE_ROW = {
    "ID": "2680770", "MS": "AT", "Mh": "SKODA", "Mk": "SUPERB",
    "Ve": "NFD7FD7CW0027CPSTN1C7B", "Ct": "M1",
    "m (kg)": "1489", "Mt": "1616",
    "Enedc (g/km)": "", "Ewltp (g/km)": "160",
    "Ft": "PETROL", "Fm": "M", "ep (KW)": "110", "TAN": "E1*2007/46*0220*46",
    "z (Wh/km)": "",
}
BEV_ROW = dict(ICE_ROW, **{
    "ID": "2887803", "Ft": "ELECTRIC", "Fm": "E", "Mh": "NISSAN", "Mk": "NISSAN",
    "Ve": "A02", "Ewltp (g/km)": "", "Enedc (g/km)": "",
    "ep (KW)": "110", "z (Wh/km)": "150", "m (kg)": "1500", "Mt": "1600",
})


class BulkSourceMassMappingTests(unittest.TestCase):
    """scripts/validate_bulk_source.py must not invent statutory masses."""

    def test_m_column_maps_to_mass_in_running_order(self):
        dimensions = map_record(dict(ICE_ROW))["dimensions"]
        self.assertEqual(dimensions["mass_in_running_order_kg"], RUNNING_ORDER_KG)

    def test_mt_column_maps_to_test_mass(self):
        dimensions = map_record(dict(ICE_ROW))["dimensions"]
        self.assertEqual(dimensions["test_mass_kg"], TEST_MASS_KG)

    def test_statutory_mass_fields_are_never_populated(self):
        dimensions = map_record(dict(ICE_ROW))["dimensions"]
        self.assertNotIn("max_permissible_mass_kg", dimensions)
        self.assertNotIn("own_weight_kg", dimensions)

    def test_own_weight_is_not_derived_for_bev(self):
        # The BEV motor-tax tier needs the registration Eigengewicht. Subtracting
        # a driver mass from an EEA column would fabricate it, so it stays absent
        # and the readiness gate reports the gap instead.
        dimensions = map_record(dict(BEV_ROW))["dimensions"]
        self.assertNotIn("own_weight_kg", dimensions)
        self.assertNotIn("max_permissible_mass_kg", dimensions)
        self.assertEqual(dimensions["mass_in_running_order_kg"], 1500.0)
        self.assertEqual(dimensions["test_mass_kg"], 1600.0)

    def test_missing_mt_column_omits_test_mass(self):
        row = dict(ICE_ROW, **{"Mt": ""})
        dimensions = map_record(row)["dimensions"]
        self.assertNotIn("test_mass_kg", dimensions)
        self.assertEqual(dimensions["mass_in_running_order_kg"], RUNNING_ORDER_KG)


class EeaAdapterMassMappingTests(unittest.TestCase):
    """scripts/validate_eea_with_adapters.py produced the affected catalog rows."""

    def test_mass_columns_map_to_honest_fields(self):
        dimensions = map_row(dict(ICE_ROW), 2018, None)["dimensions"]
        self.assertEqual(dimensions["mass_in_running_order_kg"], RUNNING_ORDER_KG)
        self.assertEqual(dimensions["test_mass_kg"], TEST_MASS_KG)

    def test_statutory_mass_fields_are_never_populated(self):
        dimensions = map_row(dict(ICE_ROW), 2018, None)["dimensions"]
        self.assertNotIn("max_permissible_mass_kg", dimensions)
        self.assertNotIn("own_weight_kg", dimensions)

    def test_raw_source_echo_is_preserved(self):
        # source_fields.mass_kg is the raw column echo existing catalog records
        # already carry; renaming it would drift from committed artifacts.
        record = map_row(dict(ICE_ROW), 2018, None)
        self.assertEqual(record["source_fields"]["mass_kg"], RUNNING_ORDER_KG)
        self.assertEqual(record["source_fields"]["record_id"], "2680770")


class SchemaFieldTests(unittest.TestCase):
    def test_schema_declares_both_honest_mass_fields(self):
        schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        properties = schema["properties"]["dimensions"]["properties"]
        for field in ("mass_in_running_order_kg", "test_mass_kg"):
            self.assertIn(field, properties)
            self.assertEqual(properties[field]["minimum"], 0)
            self.assertIn("null", properties[field]["type"])
            self.assertIn("description", properties[field])

    def test_schema_keeps_statutory_fields_distinct(self):
        schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        properties = schema["properties"]["dimensions"]["properties"]
        self.assertIn("max_permissible_mass_kg", properties)
        self.assertIn("own_weight_kg", properties)
        self.assertIn("running order", properties["mass_in_running_order_kg"]["description"])
        self.assertIn("test mass", properties["test_mass_kg"]["description"])


class CatalogMassInvariantTests(unittest.TestCase):
    """max_permissible_mass_kg >= own_weight_kg wherever both are present."""

    @staticmethod
    def records():
        return [
            json.loads(path.read_text(encoding="utf-8"))
            for path in sorted(CATALOG_VARIANTS.glob("*.json"))
        ]

    @staticmethod
    def violations(records):
        found = []
        for record in records:
            dimensions = record.get("dimensions")
            if not isinstance(dimensions, dict):
                continue
            maximum = dimensions.get("max_permissible_mass_kg")
            own = dimensions.get("own_weight_kg")
            if maximum is None or own is None:
                continue
            if float(maximum) < float(own):
                found.append(record["variant_id"])
        return found

    def test_every_violation_is_covered_by_the_correction_proposal(self):
        violating = set(self.violations(self.records()))
        if not violating:
            # The owner applied the correction batch: nothing left to cover.
            return
        self.assertTrue(
            PROPOSAL_PATH.exists(),
            f"{len(violating)} catalog records invert the mass invariant and no "
            "correction proposal exists",
        )
        proposal = json.loads(PROPOSAL_PATH.read_text(encoding="utf-8"))
        covered = {entry["variant_id"] for entry in proposal["records"]}
        self.assertEqual(
            sorted(violating - covered), [],
            "catalog records violate the mass invariant without a proposal entry",
        )
        self.assertEqual(
            len(covered), len(violating),
            "proposal entry count drifted from the actual violation count",
        )

    @staticmethod
    def remaining_legacy_entries():
        return proposal_builder.collect_records(CATALOG_VARIANTS)

    def _skip_if_retired(self):
        if (
            not PROPOSAL_PATH.exists()
            and not self.violations(self.records())
            and not self.remaining_legacy_entries()
        ):
            self.skipTest("proposal artifact retired after all catalog violations were resolved")

    def test_proposal_entries_are_complete_and_honest(self):
        self._skip_if_retired()
        proposal = json.loads(PROPOSAL_PATH.read_text(encoding="utf-8"))
        self.assertEqual(proposal["status"], "PROPOSED_AWAITING_OWNER_APPROVAL")
        self.assertFalse(proposal["catalog_written"])
        self.assertTrue(proposal["requires_owner_approval"])
        self.assertEqual(proposal["network_calls"], 0)
        self.assertEqual(len(proposal["records"]),
                         proposal["summary"]["records_in_proposal"])
        for entry in proposal["records"]:
            self.assertTrue(entry["eea_record_id"], entry["variant_id"])
            self.assertTrue(entry["catalog_path"].startswith("catalog/variants/"))
            self.assertEqual(entry["source_columns"]["dimensions.mass_in_running_order_kg"],
                             "m (kg)")
            self.assertEqual(entry["source_columns"]["dimensions.test_mass_kg"], "Mt")
            self.assertIsNone(entry["source_columns"]["dimensions.max_permissible_mass_kg"])
            self.assertIsNone(entry["source_columns"]["dimensions.own_weight_kg"])
            # The statutory fields must be cleared, never carried over.
            self.assertIsNone(entry["proposed_values"]["dimensions.max_permissible_mass_kg"])
            self.assertIsNone(entry["proposed_values"]["dimensions.own_weight_kg"])
            self.assertEqual(
                entry["proposed_values"]["dimensions.mass_in_running_order_kg"],
                entry["old_values"]["dimensions.max_permissible_mass_kg"],
            )
            self.assertEqual(
                entry["proposed_values"]["dimensions.test_mass_kg"],
                entry["old_values"]["dimensions.own_weight_kg"],
            )
            self.assertTrue(entry["invariant_violated"])
            self.assertGreater(entry["inversion_kg"], 0)
            # The committed records also carry a gate result computed from the
            # fabricated masses, so the proposal must tell the owner to recompute
            # the derived fields rather than only replacing dimensions.
            self.assertEqual(entry["action"], "replace_dimensions_and_recompute_derived")
            self.assertEqual(sorted(entry["stale_derived_fields"]), ["gate", "tco_ready"])
            self.assertIsInstance(entry["stale_gate_passed"], bool)
        self.assertEqual(
            proposal["summary"]["records_with_stale_gate_passed"],
            sum(1 for entry in proposal["records"] if entry["stale_gate_passed"]),
        )
        self.assertTrue(proposal["post_correction_actions"])
        self.assertTrue(
            any("gate.passed" in action for action in proposal["post_correction_actions"]),
            "proposal must instruct the owner to recompute the stale gate result",
        )
        self.assertTrue(
            any(
                "validate_catalog.py without arguments" in action
                and "catalog_quality.py with a fixed --now" in action
                for action in proposal["post_correction_actions"]
            ),
            "proposal must not instruct passing --now to validate_catalog.py",
        )

    def test_committed_proposal_is_reproducible_offline(self):
        self._skip_if_retired()
        regenerated = proposal_builder.build_proposal(CATALOG_VARIANTS)
        if not self.violations(self.records()) and not self.remaining_legacy_entries():
            # A08 applied the approved batch. The committed proposal is kept as
            # immutable historical evidence and is now expected to be stale.
            self.assertEqual(regenerated["records"], [])
            self.assertEqual(regenerated["summary"]["invariant_violations"], 0)
            committed = json.loads(PROPOSAL_PATH.read_text(encoding="utf-8"))
            self.assertEqual(committed["summary"]["invariant_violations"], 114)
            return
        payload = json.dumps(regenerated, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
        self.assertEqual(PROPOSAL_PATH.read_text(encoding="utf-8"), payload)


class ProposalBuilderSafetyTests(unittest.TestCase):
    """Regression tests for proposal builder safety, provenance, and retirement."""

    @staticmethod
    def _legacy_record(**overrides):
        record = {
            "variant_id": "eea-2680770-skoda-skoda",
            "dimensions": {
                "max_permissible_mass_kg": 1489.0,
                "own_weight_kg": 1616.0,
            },
            "source_fields": {
                "record_id": "2680770",
                "mass_kg": 1489.0,
            },
            "provenance": {
                "sources": [{"source_id": "eea-co2-mrv", "record_id": "2680770"}],
            },
            "gate": {"passed": True, "findings": []},
            "tco_ready": False,
        }
        record.update(overrides)
        return record

    def test_rejects_catalog_internal_output_and_symlinks(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            direct_target = CATALOG_VARIANTS / "should-not-write.json"
            self.assertEqual(
                proposal_builder.main(["--out", str(direct_target)]),
                2,
            )
            self.assertFalse(direct_target.exists())

            # External --variants-dir input must also be protected (direct and via symlink).
            ext_dir = tmp_path / "external-variants"
            ext_dir.mkdir()
            record_file = ext_dir / "eea-2680770-skoda-skoda.json"
            original_text = json.dumps(self._legacy_record())
            record_file.write_text(original_text, encoding="utf-8")

            self.assertEqual(
                proposal_builder.main([
                    "--variants-dir", str(ext_dir),
                    "--out", str(record_file),
                ]),
                2,
            )
            self.assertEqual(record_file.read_text(encoding="utf-8"), original_text)

            # Symlink cases last: creating links needs a privilege Windows hosts
            # often lack, and the direct checks above must still run there.
            symlink_dir = tmp_path / "catalog-link"
            ext_alias = tmp_path / "external-variants-alias"
            try:
                symlink_dir.symlink_to(CATALOG_VARIANTS, target_is_directory=True)
                ext_alias.symlink_to(ext_dir, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("symlinks are unavailable on this host")

            symlink_target = symlink_dir / "should-not-write-via-link.json"
            self.assertEqual(
                proposal_builder.main(["--out", str(symlink_target)]),
                2,
            )
            self.assertFalse((CATALOG_VARIANTS / "should-not-write-via-link.json").exists())

            self.assertEqual(
                proposal_builder.main([
                    "--variants-dir", str(ext_dir),
                    "--out", str(ext_alias / "eea-2680770-skoda-skoda.json"),
                ]),
                2,
            )
            self.assertEqual(record_file.read_text(encoding="utf-8"), original_text)

    def test_rejects_missing_variants_dir_but_allows_existing_empty_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            missing = tmp_path / "does-not-exist"
            with self.assertRaises(FileNotFoundError):
                proposal_builder.build_proposal(missing)
            self.assertEqual(
                proposal_builder.main([
                    "--variants-dir", str(missing),
                    "--out", str(tmp_path / "out.json"),
                ]),
                2,
            )

            empty = tmp_path / "empty-variants"
            empty.mkdir()
            proposal = proposal_builder.build_proposal(empty)
            self.assertEqual(proposal["summary"]["catalog_variants_scanned"], 0)
            self.assertEqual(proposal["summary"]["records_in_proposal"], 0)

    def test_normalizes_relative_variants_dir_and_external_copies(self):
        prev_cwd = Path.cwd()
        try:
            os.chdir(ROOT)
            from_relative = proposal_builder.build_proposal(Path("catalog/variants"))
            from_default = proposal_builder.build_proposal(CATALOG_VARIANTS)
            self.assertEqual(from_relative, from_default)
        finally:
            os.chdir(prev_cwd)

        with tempfile.TemporaryDirectory() as tmp:
            ext_dir = Path(tmp) / "ext-variants"
            ext_dir.mkdir()
            (ext_dir / "eea-2680770-skoda-skoda.json").write_text(
                json.dumps(self._legacy_record()), encoding="utf-8"
            )
            ext_proposal = proposal_builder.build_proposal(ext_dir)
            self.assertEqual(ext_proposal["summary"]["records_in_proposal"], 1)
            self.assertEqual(
                ext_proposal["records"][0]["catalog_path"],
                "eea-2680770-skoda-skoda.json",
            )

    def test_protects_registration_grade_statutory_masses_via_provenance(self):
        with tempfile.TemporaryDirectory() as tmp:
            variants_dir = Path(tmp)
            # Record with explicit non-EEA registration-grade provenance must be skipped.
            reg_record = self._legacy_record(
                variant_id="eea-2680771-skoda-skoda",
                dimensions={
                    "mass_in_running_order_kg": 1489.0,
                    "test_mass_kg": 1616.0,
                    "max_permissible_mass_kg": 2100.0,
                    "own_weight_kg": 1414.0,
                },
                provenance={
                    "sources": [
                        {"source_id": "eea-co2-mrv", "record_id": "2680771"},
                        {"source_id": "at-zulassungsschein-coc", "record_id": "coc-1"},
                    ]
                },
            )
            (variants_dir / "eea-2680771-skoda-skoda.json").write_text(
                json.dumps(reg_record), encoding="utf-8"
            )
            proposal = proposal_builder.build_proposal(variants_dir)
            self.assertEqual(proposal["records"], [])

            # Record with EEA-only provenance but mismatched statutory mass must fail closed.
            ambiguous = self._legacy_record(
                variant_id="eea-2680772-skoda-skoda",
                dimensions={
                    "max_permissible_mass_kg": 2100.0,
                    "own_weight_kg": 1414.0,
                },
            )
            (variants_dir / "eea-2680772-skoda-skoda.json").write_text(
                json.dumps(ambiguous), encoding="utf-8"
            )
            with self.assertRaises(ValueError):
                proposal_builder.build_proposal(variants_dir)

        # Partial and non-inverted EEA-only statutory mass cases must fail closed.
        for label, dims in (
            ("own_only", {"max_permissible_mass_kg": None, "own_weight_kg": 1414.0}),
            ("max_only", {"max_permissible_mass_kg": 1489.0, "own_weight_kg": None}),
            ("non_inverted", {"max_permissible_mass_kg": 1489.0, "own_weight_kg": 1414.0}),
        ):
            with self.subTest(case=label), tempfile.TemporaryDirectory() as tmp:
                vdir = Path(tmp)
                rec = self._legacy_record(
                    variant_id="eea-2680773-skoda-skoda",
                    dimensions=dims,
                )
                (vdir / "eea-2680773-skoda-skoda.json").write_text(
                    json.dumps(rec), encoding="utf-8"
                )
                with self.assertRaises(ValueError):
                    proposal_builder.build_proposal(vdir)

    def test_safe_proposal_retirement_only_when_no_violations_remain(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing_proposal = Path(tmp) / "retired-proposal.json"
            clean_record = {
                "variant_id": "eea-2680770-skoda-skoda",
                "dimensions": {
                    "mass_in_running_order_kg": 1489.0,
                    "test_mass_kg": 1616.0,
                    "max_permissible_mass_kg": None,
                    "own_weight_kg": None,
                },
            }
            case = CatalogMassInvariantTests("test_proposal_entries_are_complete_and_honest")
            with patch.object(sys.modules[__name__], "PROPOSAL_PATH", missing_proposal), \
                    patch.object(CatalogMassInvariantTests, "records", return_value=[clean_record]), \
                    patch.object(CatalogMassInvariantTests, "remaining_legacy_entries", return_value=[]):
                with self.assertRaises(unittest.SkipTest):
                    case.test_proposal_entries_are_complete_and_honest()
                with self.assertRaises(unittest.SkipTest):
                    case.test_committed_proposal_is_reproducible_offline()

            violating_record = self._legacy_record()
            with patch.object(sys.modules[__name__], "PROPOSAL_PATH", missing_proposal), \
                    patch.object(CatalogMassInvariantTests, "records", return_value=[violating_record]), \
                    patch.object(CatalogMassInvariantTests, "remaining_legacy_entries", return_value=[]):
                with self.assertRaises(FileNotFoundError):
                    case.test_proposal_entries_are_complete_and_honest()
                with self.assertRaises(FileNotFoundError):
                    case.test_committed_proposal_is_reproducible_offline()

            # Even without inverted pairs, remaining eligible legacy entries must block retirement.
            with patch.object(sys.modules[__name__], "PROPOSAL_PATH", missing_proposal), \
                    patch.object(CatalogMassInvariantTests, "records", return_value=[clean_record]), \
                    patch.object(
                        CatalogMassInvariantTests,
                        "remaining_legacy_entries",
                        return_value=[{"variant_id": "eea-2680770-skoda-skoda"}],
                    ):
                with self.assertRaises(FileNotFoundError):
                    case.test_proposal_entries_are_complete_and_honest()
                with self.assertRaises(FileNotFoundError):
                    case.test_committed_proposal_is_reproducible_offline()


class ReadinessGateTests(unittest.TestCase):
    """The honest mapping must fail closed, not pass on invented values."""

    def test_mapped_ice_row_is_rejected_for_missing_maximum_mass(self):
        from validate_tco_readiness import validate_variant_readiness

        record = map_record(dict(ICE_ROW))
        findings = validate_variant_readiness(record, None)
        self.assertIn(MISSING_MASS_FINDING, findings)

    def test_mapped_bev_row_also_reports_missing_own_weight(self):
        from validate_tco_readiness import validate_variant_readiness

        record = map_record(dict(BEV_ROW))
        findings = validate_variant_readiness(record, None)
        self.assertIn(MISSING_MASS_FINDING, findings)
        self.assertIn("dimensions.own_weight_kg", findings)


if __name__ == "__main__":
    unittest.main()
