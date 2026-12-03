"""Synthetic regression tests for offline streaming EEA archive ingestion (A10)."""

import hashlib
import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from scripts.eea_archive_ingest import (
    AcquisitionLimits,
    ArchiveLimitError,
    ArchiveSchemaError,
    ArchiveUnsafeError,
    COLUMNS,
    run_ingest,
    run_staged_ingest,
    stream_rows,
)

HEADER = tuple(COLUMNS) + ("Status",)


def _row(record_id, status, *, make="Skoda", model="Octavia", variant="A02",
         fuel="PETROL", power="110", mass="1317", test="1499", co2="149"):
    values = {column: "" for column in COLUMNS}
    values.update({
        "ID": str(record_id), "MS": "AT", "Mh": make, "Mk": model, "Ve": variant,
        "Ct": "M1", "Ft": fuel, "m (kg)": mass, "Mt": test,
        "Ewltp (g/km)": co2, "ep (KW)": power, "r": "10",
    })
    return [values[column] for column in COLUMNS] + [status]


def _archive(path, rows, header=HEADER, member="eea.tsv", encoding="utf-16-le"):
    text = "\t".join(header) + "\n"
    text += "\n".join("\t".join(row) for row in rows) + "\n"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(member, text.encode(encoding))
    return path


def _config():
    return {
        "schema_version": 1,
        "snapshot_id": "TEST-EEA-2025-RUN-001",
        "dataset_year": 2025,
        "source_name": "synthetic EEA test archive",
        "license": "synthetic-test-only",
        "activation": "FORBIDDEN",
        "network_calls": 0,
        "acquisition_limits": {"max_rows": 20, "max_entries": 4},
    }


class EeaArchiveIngestTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def _run(self, archive, config=None):
        config = config or _config()
        return run_ingest(
            root=self.tmp, archive=archive, config=config,
            limits=AcquisitionLimits.from_mapping(config["acquisition_limits"]),
            output_dir=self.tmp / "docs" / "data-sources" / "proposals",
            report_path=self.tmp / "docs" / "data-sources" / "proposals" / "report.json",
        )

    def test_streaming_separates_final_and_provisional_with_provenance(self):
        archive = _archive(self.tmp / "eea.zip", [
            _row(1, "F"), _row(2, "F"), _row(3, "P"), _row(4, "P"),
        ])
        report = self._run(archive)
        self.assertEqual(report["counts"], {
            "rows_read": 4, "final": 2, "provisional": 2, "rejected": 0,
            "catalog_variants_written": 0,
        })
        self.assertFalse(report["status_separation"]["mixed"])
        final = [json.loads(line) for line in
                 (self.tmp / report["status_separation"]["final_artifact"]).read_text(
                     encoding="utf-8").splitlines()]
        provisional = [json.loads(line) for line in
                       (self.tmp / report["status_separation"]["provisional_artifact"]).read_text(
                           encoding="utf-8").splitlines()]
        self.assertEqual({row["eea_status"] for row in final}, {"final"})
        self.assertEqual({row["eea_status"] for row in provisional}, {"provisional"})
        first = final[0]
        self.assertEqual(
            first["field_provenance"]["variant.identity.make"]["source_column"], "Mh")
        self.assertEqual(first["archive"]["archive_sha256"], report["archive"]["sha256"])
        self.assertFalse(first["registration_proxy"]["one_row_equals_one_car"])
        self.assertFalse(first["catalog_written"])

    def test_utf8_zip_member_is_detected(self):
        archive = _archive(self.tmp / "utf8.zip", [_row(1, "F")], encoding="utf-8")
        report = self._run(archive)
        self.assertEqual(report["counts"]["final"], 1)

    def test_duplicate_and_cross_status_conflicts_are_rejected(self):
        archive = _archive(self.tmp / "eea.zip", [
            _row(1, "F"), _row(1, "F"), _row(2, "F"), _row(2, "P"),
        ])
        report = self._run(archive)
        reasons = {reason for row in report["rejections"] for reason in row["reasons"]}
        self.assertIn("duplicate_record", reasons)
        self.assertTrue(any(reason.startswith("status_conflict:") for reason in reasons))
        self.assertEqual(report["counts"]["final"], 2)
        self.assertEqual(report["counts"]["provisional"], 0)

    def test_unsafe_member_and_unknown_schema_fail_closed(self):
        traversal = _archive(self.tmp / "bad.zip", [_row(1, "F")], member="../evil.tsv")
        with self.assertRaises(ArchiveUnsafeError):
            list(stream_rows(traversal, AcquisitionLimits(), "0" * 64))
        unknown = _archive(self.tmp / "unknown.zip", [["x"]], header=("A", "B"))
        with self.assertRaises(ArchiveSchemaError):
            list(stream_rows(unknown, AcquisitionLimits(), "0" * 64))

    def test_configured_row_limit_is_enforced(self):
        archive = _archive(self.tmp / "eea.zip", [_row(1, "F"), _row(2, "F")])
        with self.assertRaises(ArchiveLimitError):
            list(stream_rows(archive, AcquisitionLimits(max_rows=1), "0" * 64))

    def _staged(self, encoding="utf-8", *, snapshot="TEST-EEA-2025-RUN-001"):
        archive = self.tmp / "archive.zip"
        archive.write_bytes(b"synthetic archive bytes")
        tsv = self.tmp / "eea.tsv"
        text = "\t".join(HEADER) + "\n" + "\t".join(_row(1, "F")) + "\n"
        tsv.write_bytes(text.encode(encoding))
        archive_sha = hashlib.sha256(archive.read_bytes()).hexdigest()
        tsv_sha = hashlib.sha256(tsv.read_bytes()).hexdigest()
        receipt = self.tmp / "receipt.json"
        receipt.write_text(json.dumps({
            "archive_sha256": archive_sha,
            "extracted_sha256": tsv_sha,
            "snapshot_id": snapshot,
            "tool": "zipfile-deflate64",
            "version": "0.2.0",
        }), encoding="utf-8")
        manifest = {
            "schema_version": 1,
            "snapshot_id": snapshot,
            "archive": {"path": "archive.zip", "sha256": archive_sha,
                        "size_bytes": archive.stat().st_size},
            "extracted": {"path": "eea.tsv", "sha256": tsv_sha,
                          "size_bytes": tsv.stat().st_size},
            "extraction": {"tool": "zipfile-deflate64", "version": "0.2.0",
                           "receipt_path": "receipt.json",
                           "receipt_sha256": hashlib.sha256(receipt.read_bytes()).hexdigest()},
        }
        path = self.tmp / "manifest.json"
        path.write_text(json.dumps(manifest), encoding="utf-8")
        return path

    def test_staged_utf8_tsv_is_accepted(self):
        report = self._run_staged(self._staged("utf-8"))
        self.assertEqual(report["counts"]["final"], 1)
        self.assertEqual(report["archive"]["mode"], "staged_tsv")
        self.assertEqual(report["archive"]["extraction_tool"], "zipfile-deflate64")
        self.assertEqual(report["archive"]["digest_consistency"], "MATCH")
        self.assertFalse(report["archive"]["extraction_provenance_verified"])
        self.assertEqual(report["archive"]["real_format_verification"],
                         "UNRESOLVED_2024_2025")

    def test_staged_utf16le_tsv_is_accepted(self):
        report = self._run_staged(self._staged("utf-16-le"))
        self.assertEqual(report["counts"]["final"], 1)

    def test_staged_digest_mismatch_and_receipt_binding_fail_closed(self):
        manifest_path = self._staged("utf-8")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["extracted"]["sha256"] = "0" * 64
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        with self.assertRaises(Exception):
            self._run_staged(manifest_path)
        manifest_path = self._staged("utf-8")
        receipt = self.tmp / "receipt.json"
        receipt.write_text(json.dumps({
            "archive_sha256": "0" * 64,
            "extracted_sha256": "0" * 64,
            "snapshot_id": "TEST-EEA-2025-RUN-001",
            "tool": "zipfile-deflate64",
            "version": "0.2.0",
        }), encoding="utf-8")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["extraction"]["receipt_sha256"] = hashlib.sha256(
            receipt.read_bytes()).hexdigest()
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        with self.assertRaises(Exception):
            self._run_staged(manifest_path)

    def test_duplicate_manifest_keys_and_oversized_receipt_fail_closed(self):
        manifest_path = self._staged("utf-8")
        raw = manifest_path.read_text(encoding="utf-8")
        manifest_path.write_text(raw[:-1] + ', "snapshot_id": "DUP"}', encoding="utf-8")
        with self.assertRaises(Exception):
            self._run_staged(manifest_path)

        manifest_path = self._staged("utf-8")
        receipt = self.tmp / "receipt.json"
        receipt.write_text("x" * (64 * 1024 + 1), encoding="utf-8")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["extraction"]["receipt_sha256"] = hashlib.sha256(
            receipt.read_bytes()).hexdigest()
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        with self.assertRaises(Exception):
            self._run_staged(manifest_path)

    def _run_staged(self, manifest_path):
        config = _config()
        return run_staged_ingest(
            root=self.tmp, manifest_path=manifest_path, config=config,
            limits=AcquisitionLimits.from_mapping(config["acquisition_limits"]),
            output_dir=self.tmp / "docs" / "data-sources" / "proposals",
            report_path=self.tmp / "docs" / "data-sources" / "proposals" / "report.json",
        )


if __name__ == "__main__":
    unittest.main()


class FieldProvenanceContractTests(unittest.TestCase):
    """Field-level provenance for the shared EEA mapping contract (#227, #228)."""

    def _source(self, **cells):
        from scripts.eea_archive_ingest import SourceRow
        row = {column: "" for column in COLUMNS}
        row.update({"ID": "7", "Ft": "PETROL/ELECTRIC", "Fm": "P", "ec (cm3)": "1395",
                    "Ewltp (g/km)": "32", "Enedc (g/km)": ""}, **cells)
        return SourceRow(member="eea.tsv", member_sha256="m" * 64, archive_sha256="a" * 64,
                         schema="v2", encoding="utf-16-le", line_no=2, row=row)

    def _artifact(self, **variant):
        base = {
            "identity": {"powertrain": "phev"},
            "emissions": {"co2_wltp_weighted_combined_gpkm": 32.0},
            "extensions": {"eea_fuel_classification": "supported", "eea_dataset_year": 2020,
                           "engine_displacement_cm3": 1395, "ignition_type": "spark",
                           "ignition_type_derivation": {"derived": True}},
            "registration": {"dataset_year_proxy": {"dataset_year": 2020, "is_first_registration_date": False}},
            "source_fields": {"powertrain": "phev", "fuel_mode": "P", "fuel_classification": "supported",
                              "engine_capacity_raw": "1395", "co2_weighted_combined": True,
                              "co2_g_per_km": 32.0, "co2_basis": "wltp"},
        }
        base.update(variant)
        return {"variant": base}

    def _provenance(self, artifact=None, source=None):
        from scripts.eea_archive_ingest import build_field_provenance
        return build_field_provenance(artifact or self._artifact(), source or self._source(), "SNAP", 2020)

    def test_composite_ft_fm_hashes_both_cells_in_order(self):
        provenance = self._provenance()
        for path in ("variant.identity.powertrain", "variant.source_fields.powertrain",
                     "variant.extensions.eea_fuel_classification", "variant.source_fields.fuel_classification"):
            entry = provenance[path]
            self.assertEqual(entry["source_column"], "Ft|Fm", path)
            self.assertEqual(entry["source_columns"], ["Ft", "Fm"], path)
            self.assertEqual(entry["raw_sha256"], hashlib.sha256(b"PETROL/ELECTRIC\tP").hexdigest(), path)
            self.assertIn("classify_fuel(Ft, Fm, dataset_year)", entry["derivation"], path)

    def test_changing_only_the_fuel_mode_changes_the_hash(self):
        first = self._provenance()["variant.identity.powertrain"]["raw_sha256"]
        second = self._provenance(source=self._source(Fm="H"))["variant.identity.powertrain"]["raw_sha256"]
        self.assertNotEqual(first, second)

    def test_new_contract_fields_have_columns_and_derivations(self):
        provenance = self._provenance()
        expected = {
            "variant.emissions.co2_wltp_weighted_combined_gpkm": ("Ewltp (g/km)", None),
            "variant.extensions.engine_displacement_cm3": ("ec (cm3)", "engine_capacity_cm3"),
            "variant.extensions.ignition_type": ("Ft", "IGNITION_BY_FUEL"),
            "variant.extensions.ignition_type_derivation": ("Ft", "IGNITION_BY_FUEL"),
            "variant.source_fields.fuel_mode": ("Fm", None),
            "variant.source_fields.engine_capacity_raw": ("ec (cm3)", None),
            "variant.source_fields.co2_weighted_combined": ("Fm", "fuel mode P"),
            "variant.source_fields.co2_g_per_km": ("Ewltp (g/km)", None),
        }
        for path, (column, derivation) in expected.items():
            entry = provenance[path]
            self.assertEqual(entry["source_column"], column, path)
            raw = self._source().row[column]
            self.assertEqual(entry["raw_sha256"], hashlib.sha256(raw.encode()).hexdigest(), path)
            if derivation:
                self.assertIn(derivation, entry["derivation"], path)
            else:
                self.assertNotIn("derivation", entry, path)

    def test_dataset_year_proxy_is_config_derived_and_never_a_registration_date(self):
        provenance = self._provenance()
        entry = provenance["variant.registration.dataset_year_proxy"]
        self.assertIsNone(entry["source_column"])
        self.assertEqual(entry["raw_sha256"], hashlib.sha256(b"2020").hexdigest())
        self.assertIn("not a first-registration date", entry["derivation"])
        self.assertNotIn("registration.first_registration_date", provenance)

    def test_legacy_mapper_date_is_labelled_as_proxy(self):
        artifact = self._artifact(registration={"first_registration_date": "2020-01-01"})
        entry = self._provenance(artifact)["registration.first_registration_date"]
        self.assertIs(entry["is_first_registration_date"], False)
        self.assertIn("reporting-year proxy", entry["derivation"])

    def test_co2_column_follows_basis_and_is_empty_when_unknown(self):
        nedc = self._artifact()
        nedc["variant"]["source_fields"]["co2_basis"] = "nedc"
        self.assertEqual(self._provenance(nedc)["variant.source_fields.co2_g_per_km"]["source_column"],
                         "Enedc (g/km)")
        unknown = self._artifact()
        unknown["variant"]["source_fields"]["co2_basis"] = None
        entry = self._provenance(unknown)["variant.source_fields.co2_g_per_km"]
        self.assertIsNone(entry["source_column"])
        self.assertEqual(entry["derivation"], "computed")

    def test_ingester_has_no_local_fuel_mapping(self):
        source = (Path(__file__).resolve().parents[1] / "scripts" / "eea_archive_ingest.py").read_text(
            encoding="utf-8")
        for forbidden in ("FUEL_MAP", "PERMITTED_FUEL_MODES", "SUPPORTED_POWERTRAINS", '"ice_petrol"'):
            self.assertNotIn(forbidden, source, forbidden)
