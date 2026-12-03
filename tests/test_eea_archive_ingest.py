"""Synthetic regression tests for offline streaming EEA archive ingestion (A10)."""

import json
import zipfile

import pytest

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


def test_streaming_separates_final_and_provisional_with_provenance(tmp_path):
    archive = _archive(tmp_path / "eea.zip", [
        _row(1, "F"), _row(2, "F"), _row(3, "P"), _row(4, "P"),
    ])
    config = _config()
    report = run_ingest(
        root=tmp_path, archive=archive, config=config,
        limits=AcquisitionLimits.from_mapping(config["acquisition_limits"]),
        output_dir=tmp_path / "docs" / "data-sources" / "proposals",
        report_path=tmp_path / "docs" / "data-sources" / "proposals" / "report.json",
    )
    assert report["counts"] == {
        "rows_read": 4, "final": 2, "provisional": 2, "rejected": 0,
        "catalog_variants_written": 0,
    }
    assert report["status_separation"]["mixed"] is False
    final = [json.loads(line) for line in
             (tmp_path / report["status_separation"]["final_artifact"]).read_text(
                 encoding="utf-8").splitlines()]
    provisional = [json.loads(line) for line in
                   (tmp_path / report["status_separation"]["provisional_artifact"]).read_text(
                       encoding="utf-8").splitlines()]
    assert {row["eea_status"] for row in final} == {"final"}
    assert {row["eea_status"] for row in provisional} == {"provisional"}
    first = final[0]
    assert first["field_provenance"]["variant.identity.make"]["source_column"] == "Mh"
    assert first["archive"]["archive_sha256"] == report["archive"]["sha256"]
    assert first["registration_proxy"]["one_row_equals_one_car"] is False
    assert first["catalog_written"] is False


def test_duplicate_and_cross_status_conflicts_are_rejected(tmp_path):
    archive = _archive(tmp_path / "eea.zip", [
        _row(1, "F"), _row(1, "F"), _row(2, "F"), _row(2, "P"),
    ])
    config = _config()
    report = run_ingest(
        root=tmp_path, archive=archive, config=config,
        limits=AcquisitionLimits.from_mapping(config["acquisition_limits"]),
        output_dir=tmp_path / "docs" / "data-sources" / "proposals",
        report_path=tmp_path / "docs" / "data-sources" / "proposals" / "report.json",
    )
    reasons = {reason for row in report["rejections"] for reason in row["reasons"]}
    assert "duplicate_record" in reasons
    assert any(reason.startswith("status_conflict:") for reason in reasons)
    assert report["counts"]["final"] == 2
    assert report["counts"]["provisional"] == 0


def test_unsafe_member_and_unknown_schema_fail_closed(tmp_path):
    traversal = _archive(tmp_path / "bad.zip", [_row(1, "F")], member="../evil.tsv")
    with pytest.raises(ArchiveUnsafeError):
        list(stream_rows(traversal, AcquisitionLimits(), "0" * 64))
    unknown = _archive(tmp_path / "unknown.zip", [["x"]], header=("A", "B"))
    with pytest.raises(ArchiveSchemaError):
        list(stream_rows(unknown, AcquisitionLimits(), "0" * 64))


def test_configured_row_limit_is_enforced(tmp_path):
    archive = _archive(tmp_path / "eea.zip", [_row(1, "F"), _row(2, "F")])
    with pytest.raises(ArchiveLimitError):
        list(stream_rows(archive, AcquisitionLimits(max_rows=1), "0" * 64))
