"""Synthetic acceptance tests for deterministic automotive research intake (A11)."""

import csv
import json

from scripts.automotive_research_intake import CSV_COLUMNS, build_reports


def _prov(**overrides):
    value = {
        "source_id": "synthetic-research",
        "source_url": "https://example.invalid/car",
        "captured_at": "2026-12-01",
        "licence": "synthetic",
        "review_status": "owner_reviewed",
    }
    value.update(overrides)
    return value


def _field(value, unit=None, provenance=None):
    data = {"value": value, "provenance": provenance or _prov()}
    if unit is not None:
        data["unit"] = unit
    return data


def _record(record_id="r1", **overrides):
    record = {
        "record_id": record_id,
        "market": "AT",
        "identity": {
            "make": _field("Tesla"),
            "model": _field("Model 3"),
            "generation": _field("Highland"),
            "model_year": _field(2026),
        },
        "specifications": {
            "peak_power": _field(220, "kW"),
            "curb_mass": _field(1800, "kg"),
            "price_minor": _field(3999000, "EUR-cent"),
        },
        "price": {
            "price_tier": "approximate", "currency": "EUR",
            "vat_basis": "incl_vat", "review_required": True,
            "provenance": _prov(), "source_market": "AT", "confidence": "low",
        },
    }
    record.update(overrides)
    return record


def _write_json(tmp_path, records):
    path = tmp_path / "research.json"
    path.write_text(json.dumps(records), encoding="utf-8")
    return path


def test_valid_json_record_is_accepted_with_field_provenance(tmp_path):
    report, quarantine = build_reports(json_path=_write_json(tmp_path, [_record()]))
    assert report["accepted_count"] == 1
    assert quarantine["quarantine_count"] == 0
    assert report["UNVERIFIED_COUNTED_AS_ACCEPTED"] == 0
    accepted = report["accepted_records"][0]
    assert accepted["identity"]["make"] == "Tesla"
    assert accepted["specifications"]["peak_power_kw"] == 220.0
    assert accepted["provenance_by_field"]["identity.make"]["source_id"] == "synthetic-research"
    assert report["network_calls"] == 0
    assert report["catalog_writes"] == 0


def test_unit_conflict_missing_provenance_and_price_mismatch_are_quarantined(tmp_path):
    bad_unit = _record("bad-unit", specifications={
        "peak_power": _field(220, "hp"),
        "curb_mass": _field(1800, "kg"),
        "price_minor": _field(3999000, "EUR-cent"),
    })
    bad_unit["identity"]["model"] = _field("Model Y")
    missing = _record("missing-prov")
    missing["identity"]["model"] = _field("Model S")
    del missing["identity"]["make"]["provenance"]
    price = _record("bad-price")
    price["identity"]["model"] = _field("Model X")
    price["price"]["market"] = "DE"
    report, quarantine = build_reports(json_path=_write_json(
        tmp_path, [_record(), bad_unit, missing, price]))
    assert report["accepted_count"] == 1
    assert quarantine["quarantine_count"] == 3
    reasons = " ".join(reason for row in quarantine["records"] for reason in row["reasons"])
    assert "UNSUPPORTED_UNIT" in reasons
    assert "missing field-level provenance" in reasons
    assert "market" in reasons


def test_duplicate_canonical_identity_is_quarantined(tmp_path):
    first = _record("dup-one")
    second = _record("dup-two")
    report, quarantine = build_reports(json_path=_write_json(tmp_path, [first, second]))
    assert report["duplicate_group_count"] == 1
    assert quarantine["quarantine_count"] == 2
    assert all("DUPLICATE_IDENTITY" in row["reasons"][0] or
               any("DUPLICATE_IDENTITY" in reason for reason in row["reasons"])
               for row in quarantine["records"])


def test_valid_csv_record_is_accepted(tmp_path):
    path = tmp_path / "research.csv"
    row = {column: "" for column in CSV_COLUMNS}
    row.update({
        "record_id": "csv-1", "market": "AT", "make": "Tesla", "model": "Model 3",
        "generation": "Highland", "model_year": "2026", "peak_power": "220",
        "peak_power_unit": "kW", "curb_mass": "1800", "curb_mass_unit": "kg",
        "price_minor": "3999000", "price_minor_unit": "EUR-cent",
        "price_tier": "approximate", "currency": "EUR", "vat_basis": "incl_vat",
        "review_required": "true", "source_market": "AT", "confidence": "low",
        "source_id": "synthetic-research", "source_url": "https://example.invalid/car",
        "captured_at": "2026-12-01", "licence": "synthetic",
        "review_status": "owner_reviewed",
    })
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        writer.writerow(row)
    report, quarantine = build_reports(csv_path=path)
    assert report["accepted_count"] == 1
    assert quarantine["quarantine_count"] == 0


def test_unverified_evidence_is_never_counted_as_accepted(tmp_path):
    record = _record("unverified")
    record["identity"]["make"]["provenance"] = _prov(review_status="unverified")
    report, quarantine = build_reports(json_path=_write_json(tmp_path, [record]))
    assert report["accepted_count"] == 0
    assert report["UNVERIFIED_COUNTED_AS_ACCEPTED"] == 0
    assert quarantine["quarantine_count"] == 1
