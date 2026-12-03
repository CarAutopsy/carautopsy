"""Synthetic regression tests for offline streaming EEA archive ingestion (A10)."""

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


def _archive(path, rows, header=HEADER, member="eea.tsv"):
    text = "\t".join(header) + "\n"
    text += "\n".join("\t".join(row) for row in rows) + "\n"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(member, text.encode("utf-16-le"))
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


if __name__ == "__main__":
    unittest.main()
