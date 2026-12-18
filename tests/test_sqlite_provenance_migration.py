"""Round-trip tests for the B021 SQLite provenance migration (temporary copies only)."""
from __future__ import annotations

import json
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import sqlite_provenance_migration as spm  # noqa: E402

DB = ROOT / "data/inventory/carautopsy.db"
INV = ROOT / "data/inventory/consolidated_vehicle_inventory.json"


class SqliteProvenanceMigrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix="carautopsy_b021_")
        cls.db = Path(cls.tmp.name) / "carautopsy.db"
        shutil.copyfile(DB, cls.db)
        cls.inventory = json.loads(INV.read_text(encoding="utf-8"))
        cls.conn = sqlite3.connect(cls.db)
        cls.added_first = spm.migrate(cls.conn)

    @classmethod
    def tearDownClass(cls):
        cls.conn.close()
        cls.tmp.cleanup()

    def test_migration_is_additive_and_idempotent(self):
        self.assertIn("spec_assertions", self.added_first)
        second = spm.migrate(self.conn)
        self.assertEqual(second, {})
        for table, cols in spm.COLUMNS.items():
            names = {r[1] for r in self.conn.execute(f'PRAGMA table_info("{table}")')}
            self.assertTrue({c for c, _ in cols} <= names)

    def test_existing_rows_and_counts_unchanged(self):
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM configurations").fetchone()[0], 1353)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM spec_assertions").fetchone()[0], 4842)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM market_observations").fetchone()[0], 1303)
        self.assertEqual(self.conn.execute("PRAGMA integrity_check").fetchone()[0], "ok")
        self.assertEqual(self.conn.execute("PRAGMA foreign_key_check").fetchall(), [])

    def test_projection_and_round_trip(self):
        stats = spm.project_evidence(self.conn, self.inventory)
        self.assertGreater(stats["assertions_projected"], 0)
        report = spm.round_trip_report(self.conn, self.inventory)
        self.assertGreater(report["metadata_values_checked"], 0)
        self.assertTrue(report["parity"], report["details"][:5])
        self.assertEqual(report["row_count_mismatches"], [])

    def test_absent_metadata_stays_null(self):
        spm.project_evidence(self.conn, self.inventory)
        row = self.conn.execute(
            "SELECT value_status FROM market_observations WHERE value_status IS NOT NULL LIMIT 1").fetchone()
        self.assertIsNone(row)  # legacy offers declare no value_status: never invented


class SqliteProvenanceKeyTests(unittest.TestCase):
    """(config_id, field, value) is not unique: the projection key must be."""

    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        self.conn.execute(
            "CREATE TABLE spec_assertions (id INTEGER PRIMARY KEY, config_id TEXT NOT NULL, "
            "field_name TEXT NOT NULL, value_num REAL NOT NULL, source_kind TEXT NOT NULL, source_id TEXT NOT NULL)")
        self.conn.execute(
            "CREATE TABLE market_observations (id INTEGER PRIMARY KEY, config_id TEXT NOT NULL, market TEXT NOT NULL, "
            "price_value REAL NOT NULL, currency TEXT NOT NULL, price_basis TEXT, price_date TEXT, vat_status TEXT, "
            "source_ids_json TEXT NOT NULL)")
        self.conn.executemany(
            "INSERT INTO spec_assertions (config_id, field_name, value_num, source_kind, source_id) VALUES (?, ?, ?, ?, ?)",
            [("example.bev", "electric_peak_power_kw", 150.0, "MOTOR ATLAS", "src-a"),
             ("example.bev", "electric_peak_power_kw", 150.0, "MOTOR ATLAS", "src-b")])
        self.inventory = {"configurations": [{
            "config_id": "example.bev",
            "spec_assertions": [
                {"field": "electric_peak_power_kw", "value": 150.0, "source_id": "src-a",
                 "source_url": "https://a.test/doc.pdf"},
                {"field": "electric_peak_power_kw", "value": 150.0, "source_id": "src-b",
                 "source_url": "https://b.test/doc.pdf"},
            ],
        }]}

    def tearDown(self):
        self.conn.close()

    def test_duplicate_assertion_key_does_not_last_write_win(self):
        spm.migrate(self.conn)
        spm.project_evidence(self.conn, self.inventory)
        rows = dict(self.conn.execute("SELECT source_id, source_url FROM spec_assertions"))
        self.assertEqual(rows, {"src-a": "https://a.test/doc.pdf", "src-b": "https://b.test/doc.pdf"})

    def test_assertion_without_source_id_fails_closed(self):
        spm.migrate(self.conn)
        broken = {"configurations": [{"config_id": "example.bev", "spec_assertions": [
            {"field": "electric_peak_power_kw", "value": 150.0, "source_url": "https://x.test/doc.pdf"}]}]}
        with self.assertRaises(ValueError):
            spm.project_evidence(self.conn, broken)


if __name__ == "__main__":
    unittest.main()
