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


if __name__ == "__main__":
    unittest.main()
