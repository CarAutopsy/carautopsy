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
