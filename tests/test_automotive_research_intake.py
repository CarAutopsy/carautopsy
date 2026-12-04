"""Synthetic acceptance tests for deterministic automotive research intake (A11)."""

import csv
import json
import tempfile
import unittest
from pathlib import Path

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


class ResearchIntakeTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def test_valid_json_record_is_accepted_with_field_provenance(self):
        report, quarantine = build_reports(json_path=_write_json(self.tmp, [_record()]))
        self.assertEqual(report["accepted_count"], 1)
        self.assertEqual(quarantine["quarantine_count"], 0)
        self.assertEqual(report["UNVERIFIED_COUNTED_AS_ACCEPTED"], 0)
        accepted = report["accepted_records"][0]
        self.assertEqual(accepted["identity"]["make"], "Tesla")
        self.assertEqual(accepted["specifications"]["peak_power_kw"], 220.0)
        self.assertEqual(
            accepted["provenance_by_field"]["identity.make"]["source_id"],
            "synthetic-research")
        self.assertEqual(report["network_calls"], 0)
        self.assertEqual(report["catalog_writes"], 0)

    def test_unit_conflict_missing_provenance_and_price_mismatch_are_quarantined(self):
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
            self.tmp, [_record(), bad_unit, missing, price]))
        self.assertEqual(report["accepted_count"], 1)
        self.assertEqual(quarantine["quarantine_count"], 3)
        reasons = " ".join(reason for row in quarantine["records"]
                           for reason in row["reasons"])
        self.assertIn("UNSUPPORTED_UNIT", reasons)
        self.assertIn("missing field-level provenance", reasons)
        self.assertIn("market", reasons)

    def test_duplicate_canonical_identity_is_quarantined(self):
        first = _record("dup-one")
        second = _record("dup-two")
        report, quarantine = build_reports(
            json_path=_write_json(self.tmp, [first, second]))
        self.assertEqual(report["duplicate_group_count"], 1)
        self.assertEqual(quarantine["quarantine_count"], 2)
        self.assertTrue(all(
            any("DUPLICATE_IDENTITY" in reason for reason in row["reasons"])
            for row in quarantine["records"]))

    def test_valid_csv_record_is_accepted(self):
        path = self.tmp / "research.csv"
        row = {column: "" for column in CSV_COLUMNS}
        row.update({
            "record_id": "csv-1", "market": "AT", "make": "Tesla",
            "model": "Model 3", "generation": "Highland", "model_year": "2026",
            "peak_power": "220", "peak_power_unit": "kW", "curb_mass": "1800",
            "curb_mass_unit": "kg", "price_minor": "3999000",
            "price_minor_unit": "EUR-cent", "price_tier": "approximate",
            "currency": "EUR", "vat_basis": "incl_vat",
            "review_required": "true", "source_market": "AT", "confidence": "low",
            "source_id": "synthetic-research",
            "source_url": "https://example.invalid/car",
            "captured_at": "2026-12-01", "licence": "synthetic",
            "review_status": "owner_reviewed",
        })
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=CSV_COLUMNS)
            writer.writeheader()
            writer.writerow(row)
        report, quarantine = build_reports(csv_path=path)
        self.assertEqual(report["accepted_count"], 1)
        self.assertEqual(quarantine["quarantine_count"], 0)

    def test_unverified_evidence_is_never_counted_as_accepted(self):
        record = _record("unverified")
        record["identity"]["make"]["provenance"] = _prov(review_status="unverified")
        report, quarantine = build_reports(
            json_path=_write_json(self.tmp, [record]))
        self.assertEqual(report["accepted_count"], 0)
        self.assertEqual(report["UNVERIFIED_COUNTED_AS_ACCEPTED"], 0)
        self.assertEqual(quarantine["quarantine_count"], 1)


if __name__ == "__main__":
    unittest.main()
