"""WO-1c AT-1..AT-5, AT-10..AT-12: master, identity, recovery, boundaries."""
import ast
import json
import shutil
import sqlite3
import subprocess
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

from index_fixtures import (AS_OF, ROOT, assertion, complete, config, digest, index_db, insert, inventory,
                            master, offer)
import index_reconcile  # noqa: E402

REFUSED = (sqlite3.IntegrityError, sqlite3.OperationalError)


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def open(self, path):
        conn = index_db.connect(path)
        self.addCleanup(conn.close)
        return conn

    def refused(self, conn, sql, *values):
        with self.assertRaises(REFUSED, msg=sql):
            conn.execute(sql, values)


class Migration(Case):
    def legacy(self):
        path = self.tmp / "legacy.sqlite3"
        conn = sqlite3.connect(path)
        conn.executescript(index_db.BASELINE.read_text(encoding="utf-8"))
        config(conn, "ca.test.legacy.rwd", record_status="research")
        offer(conn, "ca.test.legacy.rwd")
        insert(conn, "field_provenance", ca_id="ca.test.legacy.rwd", field_name="identity.make",
               value_text="test", status="verified", confidence="estimated")
        insert(conn, "vehicle_crosswalk", ca_id="ca.test.legacy.rwd", source_system="OTHER", source_code="007")
        conn.commit()
        conn.close()
        return path

    def counts(self, path):
        conn = sqlite3.connect(path)
        try:
            return {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                    for t in ("vehicle_config", "market_offer", "field_provenance", "vehicle_crosswalk")}
        finally:
            conn.close()

    def test_at1_lossless_idempotent_and_verified(self):
        path = self.legacy()
        before = self.counts(path)
        self.assertEqual(index_db.migrate(path), [1, 2, 3, 4, 5, 6, 7])
        self.assertEqual(index_db.migrate(path), [])
        self.assertEqual(self.counts(path), before)
        conn = self.open(path)
        self.assertEqual(conn.execute("PRAGMA integrity_check").fetchone()[0], "ok")
        self.assertEqual(conn.execute("PRAGMA foreign_key_check").fetchall(), [])
        self.assertEqual(conn.execute("SELECT ca_id, origin FROM ca_issuance").fetchone()[:],
                         ("ca.test.legacy.rwd", "backfill"))
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM source_assertions WHERE rights_status='unknown'"
                                      " AND is_selected=0").fetchone()[0], 1)
        self.assertTrue(list((self.tmp / "backups").glob("*.manifest.json")))

    def test_v20_history_is_read_only_after_migration(self):
        path = self.legacy()
        index_db.migrate(path)
        conn = self.open(path)
        for table in ("field_provenance", "vehicle_crosswalk"):
            self.refused(conn, f"DELETE FROM {table}")
            self.refused(conn, f"UPDATE {table} SET ca_id = ca_id")
            self.refused(conn, f"INSERT INTO {table} SELECT * FROM {table}")

    def test_at1_failure_rolls_back_everything(self):
        path = self.legacy()
        conn = sqlite3.connect(path)
        conn.execute("UPDATE market_offer SET valid_from = '2026-02-31'")
        conn.commit()
        conn.close()
        with self.assertRaisesRegex(index_db.MasterError, "calendar"):
            index_db.migrate(path)
        conn = sqlite3.connect(path)
        self.assertIsNone(conn.execute("SELECT 1 FROM sqlite_master WHERE name='ca_issuance'").fetchone())
        self.assertEqual(conn.execute("SELECT value FROM schema_meta").fetchone()[0], "2.0.0")
        conn.close()

    def test_altered_schema_and_changed_migration_are_refused(self):
        path = self.legacy()
        conn = sqlite3.connect(path)
        conn.execute("DROP TRIGGER trg_vc_touch")
        conn.commit()
        conn.close()
        with self.assertRaisesRegex(index_db.MasterError, "frozen v2.0"):
            index_db.migrate(path)
        path = master(self.tmp)
        conn = sqlite3.connect(path)
        conn.execute("UPDATE schema_migrations SET sha256 = 'x' WHERE version = 2")
        conn.commit()
        conn.close()
        with self.assertRaisesRegex(index_db.MasterError, "does not match"):
            index_db.migrate(path)

    def test_inventory_path_is_never_a_master(self):
        for path in (ROOT / "data/inventory/carautopsy.db", self.tmp / "carautopsy.db"):
            with self.assertRaises(index_db.MasterError):
                index_db.connect(path)


class UnknownStart(Case):
    """0003 (M5): controlled rebuild so a production start may be unknown."""

    def before_0003(self):
        files = [item for item in index_db._migration_files() if item[0] <= 2]
        with mock.patch.object(index_db, "_migration_files", lambda: files):
            path = master(self.tmp)
            first, second = complete(path), complete(path, "awd")
        conn = index_db.connect(path)
        generation = insert(conn, "generations", make_slug="test", model_slug="model-a", generation_slug="gen1",
                            name="Gen1")
        version = insert(conn, "commercial_versions", generation_id=generation, family_key="a", name="a")
        insert(conn, "commercial_technical_links", commercial_id=version, ca_id=first, market="AT",
               match_status="accepted", evidence_ref="test")
        insert(conn, "vehicle_identifiers", namespace="OTHER", market="AT", code="007", ca_id=first,
               source_edition="test", mapping_status="accepted")
        index_db.retire(conn, first, superseded_by=second)
        conn.close()
        return path, second

    def dump(self, path):
        conn = sqlite3.connect(path)
        try:
            objects = dict(conn.execute("SELECT name, sql FROM sqlite_master WHERE sql IS NOT NULL"))
            rows = {name: conn.execute(f"SELECT * FROM {name} ORDER BY rowid").fetchall()
                    for name, sql in objects.items() if sql.startswith("CREATE TABLE") and name != "schema_migrations"}
            history = conn.execute("SELECT * FROM schema_migrations ORDER BY version").fetchall()
            return objects, rows, history
        finally:
            conn.close()

    def test_every_row_reference_and_history_entry_survives(self):
        path, active = self.before_0003()
        objects, rows, history = self.dump(path)
        self.assertEqual(index_db.migrate(path), [3, 4, 5, 6, 7])
        after_objects, after_rows, after_history = self.dump(path)
        self.assertLessEqual(set(objects), set(after_objects))
        for table, values in rows.items():  # 0004 only appends defaulted columns
            width = len(values[0]) if values else 0
            self.assertEqual([row[:width] for row in after_rows[table]], values, table)
        self.assertEqual(after_history[:len(history)], history)
        conn = self.open(path)
        self.assertEqual(conn.execute("PRAGMA integrity_check").fetchone()[0], "ok")
        self.assertEqual(conn.execute("PRAGMA foreign_key_check").fetchall(), [])
        self.assertEqual(conn.execute("PRAGMA foreign_keys").fetchone()[0], 1)
        self.refused(conn, "DELETE FROM vehicle_config WHERE ca_id = ?", active)
        self.refused(conn, "UPDATE vehicle_config SET ca_id = 'ca.x' WHERE ca_id = ?", active)
        self.refused(conn, "UPDATE vehicle_config SET prod_from = '2025-13' WHERE ca_id = ?", active)
        self.refused(conn, "UPDATE vehicle_config SET prod_from = NULL, prod_span_status = 'verified'"
                           " WHERE ca_id = ?", active)
        self.refused(conn, "INSERT INTO commercial_technical_links (commercial_id, ca_id, market, match_status,"
                           " evidence_ref) VALUES (1, 'ca.absent', 'AT', 'accepted', 'x')")
        conn.close()
        unknown = index_db.mint(path)
        conn = self.open(path)
        config(conn, unknown, "unknown", prod_from=None, prod_span_status="unknown", record_status="research")
        self.assertIsNone(conn.execute("SELECT prod_from FROM vehicle_config WHERE ca_id = ?", (unknown,)).fetchone()[0])

    def test_failure_rolls_back_to_the_exact_prior_state(self):
        path, _ = self.before_0003()
        state = self.dump(path)
        real = index_db._verify

        def fail_after_rebuild(conn):
            real(conn)
            if conn.in_transaction:
                raise index_db.MasterError("injected after rebuild")

        with mock.patch.object(index_db, "_verify", fail_after_rebuild), \
                self.assertRaisesRegex(index_db.MasterError, "injected"):
            index_db.migrate(path)
        self.assertEqual(self.dump(path), state)

    def test_unverifiable_backup_stops_the_migration(self):
        path, _ = self.before_0003()
        state = self.dump(path)
        with mock.patch.object(index_db, "_row_counts", side_effect=[{"a": 1}, {"a": 2}]), \
                self.assertRaisesRegex(index_db.MasterError, "every row"):
            index_db.migrate(path)
        self.assertEqual(self.dump(path), state)

    def test_rollback_after_commit_restores_the_pre_migration_backup(self):
        path, _ = self.before_0003()
        state = self.dump(path)
        index_db.migrate(path)
        issued = index_db.mint(path)
        manifest = sorted((self.tmp / "backups").glob("*.manifest.json"))[0]
        index_db.restore(manifest, path)
        objects, rows, history = self.dump(path)
        self.assertEqual((objects, history), (state[0], state[2]))
        self.assertEqual(rows["vehicle_config"], state[1]["vehicle_config"])
        self.assertEqual(index_db.migrate(path), [3, 4, 5, 6, 7])
        self.assertNotEqual(index_db.mint(path), issued)


class Identity(Case):
    def test_at2_no_delete_rename_replace_or_reuse(self):
        path = master(self.tmp)
        first, second = complete(path), complete(path, "awd")
        raw = sqlite3.connect(path, isolation_level=None)  # without the helper's pragmas
        self.addCleanup(raw.close)
        for conn in (self.open(path), raw):
            self.refused(conn, "DELETE FROM vehicle_config WHERE ca_id = ?", first)
            self.refused(conn, "UPDATE vehicle_config SET ca_id = 'ca.other' WHERE ca_id = ?", first)
            self.refused(conn, "UPDATE vehicle_config SET variant_slug = 'x' WHERE ca_id = ?", first)
            self.refused(conn, "INSERT OR REPLACE INTO vehicle_config SELECT * FROM vehicle_config WHERE ca_id = ?", first)
            self.refused(conn, "DELETE FROM ca_issuance")
            self.refused(conn, "UPDATE ca_issuance SET origin = 'minted'")
            self.refused(conn, "INSERT OR REPLACE INTO ca_issuance (seq, ca_id, origin) VALUES (1, 'ca.zzz', 'minted')")
        conn = self.open(path)
        index_db.retire(conn, first, superseded_by=second)
        self.refused(conn, "UPDATE vehicle_config SET lifecycle_status='active', retired_utc=NULL,"
                           " superseded_by=NULL WHERE ca_id = ?", first)
        with self.assertRaises(REFUSED):
            config(conn, first, "again")
        with self.assertRaises(REFUSED):
            config(conn, "ca.never-issued", "new")
        with self.assertRaises(index_db.MasterError):
            index_db.retire(conn, first)
        with self.assertRaises(REFUSED):
            index_db.retire(conn, second, superseded_by=first)  # no chain onto a retired id

    def test_restore_burns_ids_issued_after_the_backup(self):
        path = master(self.tmp)
        before = complete(path)
        manifest = index_db.backup(path, self.tmp / "backups")
        after = index_db.mint(path)
        result = index_db.restore(manifest, path)
        self.assertEqual(result["burned"], 1)
        conn = self.open(path)
        self.assertEqual(conn.execute("SELECT origin FROM ca_issuance WHERE ca_id = ?", (after,)).fetchone()[0],
                         "burned")
        with self.assertRaises(REFUSED):
            config(conn, after, "x")
        self.assertTrue(conn.execute("SELECT 1 FROM vehicle_config WHERE ca_id = ?", (before,)).fetchone())
        conn.close()
        self.assertNotIn(index_db.mint(path), (before, after))

    def test_older_copy_and_crash_between_log_and_commit_never_reissue(self):
        path = master(self.tmp)
        index_db.mint(path)
        conn = index_db.connect(path)
        conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        conn.close()
        old = path.read_bytes()
        later = index_db.mint(path)
        path.write_bytes(old)  # restored by hand, bypassing the tool
        self.assertNotEqual(index_db.mint(path), later)
        real = index_db._log_high_water

        def crash(target, seq):
            real(target, seq)
            raise KeyboardInterrupt

        with mock.patch.object(index_db, "_log_high_water", crash), self.assertRaises(KeyboardInterrupt):
            index_db.mint(path)
        conn = self.open(path)
        top = index_db.high_water(conn)
        conn.close()
        self.assertEqual(index_db.mint(path), f"ca.v2.{top + 2:012d}")

    def test_restore_fails_closed(self):
        path = master(self.tmp)
        complete(path)
        manifest = index_db.backup(path, self.tmp / "backups")
        good = digest(path)
        with mock.patch.object(index_db.os, "replace", side_effect=OSError("power cut")), self.assertRaises(OSError):
            index_db.restore(manifest, path)
        self.assertTrue(path.exists())
        path.with_name(path.name + ".issuance").unlink()
        with self.assertRaisesRegex(index_db.MasterError, "minimum_high_water"):
            index_db.restore(manifest, path)
        index_db.restore(manifest, path, minimum_high_water=50)
        self.assertEqual(index_db.mint(path), "ca.v2.000000000051")
        data = manifest.parent / json.loads(manifest.read_text())["database"]
        data.write_bytes(data.read_bytes() + b"x")
        with self.assertRaisesRegex(index_db.MasterError, "digest"):
            index_db.restore(manifest, path)
        self.assertNotEqual(digest(path), good)

    def test_restore_refuses_a_master_in_use_and_recovers_a_corrupt_one(self):
        path = master(self.tmp)
        complete(path)
        manifest = index_db.backup(path, self.tmp / "backups")
        holder = index_db.connect(path)
        holder.execute("BEGIN")
        holder.execute("SELECT * FROM vehicle_config").fetchall()
        with mock.patch.object(index_db, "LOCK_TIMEOUT", 0.1):
            with self.assertRaisesRegex(index_db.MasterError, "in use"):
                index_db.restore(manifest, path)
        holder.close()
        path.write_bytes(b"not a database" * 100)
        index_db.restore(manifest, path)
        conn = self.open(path)
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM vehicle_config").fetchone()[0], 1)


class Data(Case):
    def test_at3_temporal_and_calendar_checks(self):
        path = master(self.tmp)
        ca_id = complete(path)
        conn = self.open(path)
        base = dict(ca_id=ca_id, from_state="closed", from_value="2025-01", from_precision="month",
                    to_state="unknown", evidence_ref="test")
        for bad in (dict(from_value=None, from_precision=None), dict(to_value="2026-01", to_precision="month"),
                    dict(from_value="2025-00"), dict(from_value="2025-13"),
                    dict(from_value="2026-02-31", from_precision="day"), dict(to_state="closed"),
                    dict(to_state="open_confirmed"), dict(generation_id=1),
                    dict(to_state="closed", to_value="2024-12", to_precision="month")):
            with self.assertRaises(REFUSED, msg=str(bad)):
                insert(conn, "production_interval", **{**base, **bad})
        insert(conn, "production_interval", **base)
        for bad in (dict(valid_from="2026-02-31"), dict(valid_to="2026-13-01"), dict(currency="euro")):
            with self.assertRaises(REFUSED, msg=str(bad)):
                offer(conn, ca_id, offer_label="bad", **bad)
        for month in ("2025-00", "2025-13"):
            with self.assertRaises(REFUSED):
                config(conn, index_db.mint(path), "m" + month[-2:], prod_from=month)

    def test_at4_every_observation_kept_one_selected(self):
        path = master(self.tmp)
        ca_id = complete(path)
        conn = self.open(path)
        field = "dimensions.own_weight_kg"
        other = assertion(conn, ca_id, field, "1810", is_selected=0)
        with self.assertRaises(REFUSED):
            assertion(conn, ca_id, field, "1820")
        self.refused(conn, "UPDATE source_assertions SET is_selected = 1 WHERE assertion_id = ?", other)
        self.refused(conn, "UPDATE source_assertions SET value_text = '1' WHERE assertion_id = ?", other)
        self.refused(conn, "DELETE FROM source_assertions WHERE assertion_id = ?", other)
        index_db.select_assertion(conn, other)
        rows = conn.execute("SELECT value_text, is_selected FROM source_assertions WHERE field_name = ?"
                            " ORDER BY value_text", (field,)).fetchall()
        self.assertEqual([tuple(r) for r in rows], [("1800", 0), ("1810", 1)])

    def test_at5_identifiers(self):
        path = master(self.tmp)
        first, second = complete(path), complete(path, "awd")
        conn = self.open(path)
        base = dict(namespace="DE_HSN_TSN", market="DE", source_edition="test-1", tsn="007")
        with self.assertRaises(REFUSED):
            insert(conn, "vehicle_identifiers", **base, ca_id=first, mapping_status="accepted")
        insert(conn, "vehicle_identifiers", **base, ca_id=first, mapping_status="ambiguous")
        self.assertEqual(conn.execute("SELECT tsn, typeof(tsn) FROM vehicle_identifiers").fetchone()[:], ("007", "text"))
        self.assertIsNone(index_db.lookup_identifier(conn, "DE_HSN_TSN", "DE", tsn="007", on=AS_OF)["selected"])
        full = {**base, "hsn": "0005", "tsn": "ABC", "mapping_status": "accepted"}
        insert(conn, "vehicle_identifiers", **full, ca_id=first)
        find = lambda: index_db.lookup_identifier(conn, "DE_HSN_TSN", "DE", hsn="0005", tsn="ABC", on=AS_OF)
        self.assertEqual(find()["selected"], first)
        insert(conn, "vehicle_identifiers", **full, ca_id=second)
        self.assertEqual(find(), {"selected": None, "candidates": sorted([first, second])})

    def test_generations_and_commercial_links(self):
        path = master(self.tmp)
        first, second = complete(path), complete(path, "awd")
        conn = self.open(path)
        generation = insert(conn, "generations", make_slug="test", model_slug="model-a", generation_slug="gen1", name="Gen1")
        insert(conn, "production_interval", generation_id=generation, from_state="closed", from_value="2025",
               from_precision="year", to_state="unknown", evidence_ref="test")
        versions = [insert(conn, "commercial_versions", generation_id=generation, family_key=k, name=k) for k in "ab"]
        for version, ca_id in ((versions[0], first), (versions[0], second), (versions[1], first)):
            insert(conn, "commercial_technical_links", commercial_id=version, ca_id=ca_id, market="AT",
                   match_status="accepted", evidence_ref="test")
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM commercial_technical_links").fetchone()[0], 3)
        self.refused(conn, "DELETE FROM generations")

    def test_only_a_stated_current_window_is_orderable(self):
        base = dict(valid_from_basis="stated", availability="orderable", valid_from="2026-01-01", valid_to="2026-12-31")
        self.assertTrue(index_db.confirmed_orderable(base, AS_OF))
        for change in (dict(valid_to=None), dict(valid_from_basis="observation_date"),
                       dict(availability="unknown"), dict(valid_to="2026-01-31")):
            self.assertFalse(index_db.confirmed_orderable({**base, **change}, AS_OF), change)


class Boundaries(Case):
    def setUp(self):
        super().setUp()
        self.inventory = inventory(self.tmp)
        self.pin = digest(self.inventory)
        self.addCleanup(lambda: self.assertEqual(digest(self.inventory), self.pin, "AT-10: inventory changed"))

    def manifest(self, path):
        ca_id = complete(path, record_status="research")
        return ca_id, {"snapshot_sha256": self.pin, "label": "test", "reviewed_by": "test-reviewer", "entries": {
            "test.a": {"status": "accepted", "ca_id": ca_id}, "test.b": {"status": "unresolved"},
            "test.c": {"status": "rejected"}}}

    def test_at11_reconciliation_accounts_for_every_row(self):
        path = master(self.tmp)
        ca_id, manifest = self.manifest(path)
        short = {**manifest, "entries": {"test.a": manifest["entries"]["test.a"]}}
        with self.assertRaisesRegex(index_db.MasterError, "cover the snapshot"):
            index_reconcile.record_manifest(path, self.inventory, short)
        with self.assertRaisesRegex(index_db.MasterError, "digest mismatch"):
            index_reconcile.record_manifest(path, self.inventory, {**manifest, "snapshot_sha256": "0" * 64})
        before = index_reconcile.report(path, self.inventory)
        self.assertFalse(before["reconciled"])
        self.assertEqual(before["unrecorded"], ["test.a", "test.b", "test.c"])
        index_reconcile.record_manifest(path, self.inventory, manifest)
        result = index_reconcile.report(path, self.inventory)
        self.assertTrue(result["reconciled"])
        self.assertEqual(sum(result["counts"].values()), result["inventory_configurations"])
        conn = self.open(path)
        with self.assertRaisesRegex(sqlite3.IntegrityError, "wider"):
            assertion(conn, ca_id, "energy.battery_usable_wh", "1", snapshot_sha256=self.pin, config_id="test.a")
        with self.assertRaisesRegex(sqlite3.IntegrityError, "wider"):  # a link's rights prove no field rights
            assertion(conn, ca_id, "energy.battery_usable_wh", "1", snapshot_sha256=self.pin, config_id="test.a",
                      rights_status="research_only")
        assertion(conn, ca_id, "energy.battery_usable_wh", "1", snapshot_sha256=self.pin, config_id="test.a",
                  rights_status="unknown")
        self.refused(conn, "UPDATE snapshot_refs SET row_sha256 = ?", "1" * 64)
        self.refused(conn, "DELETE FROM snapshot_refs")
        self.refused(conn, "UPDATE snapshot_refs SET conflict_open = 0 WHERE config_id = 'test.b'")
        index_db.retire(conn, ca_id)
        self.assertEqual(index_reconcile.report(path, self.inventory)["references_to_inactive_ids"], ["test.a"])
        self.refused(conn, "DELETE FROM research_snapshots")

    def test_changed_snapshot_is_flagged_and_never_remapped(self):
        path = master(self.tmp)
        _, manifest = self.manifest(path)
        index_reconcile.record_manifest(path, self.inventory, manifest)
        newer = inventory(self.tmp, ("test.a", "test.d"), power=101, name="newer.db")
        before = digest(path)
        result = index_reconcile.report(path, newer)
        self.assertEqual((result["snapshot_recorded"], result["changed_rows"], result["orphaned_references"]),
                         (False, ["test.a"], ["test.b", "test.c"]))
        self.assertEqual(digest(path), before)

    def test_evidence_needs_an_accepted_reference_owned_by_the_same_id(self):
        path = master(self.tmp)
        ca_id, manifest = self.manifest(path)
        other = complete(path, "awd", record_status="research")
        index_reconcile.record_manifest(path, self.inventory, manifest)
        conn = self.open(path)
        cite = dict(snapshot_sha256=self.pin, rights_status="unknown", is_selected=0)
        for owner, config_id in ((other, "test.a"), (ca_id, "test.b"), (ca_id, "test.c")):
            with self.assertRaisesRegex(sqlite3.IntegrityError, "not accepted for this ca_id"):
                assertion(conn, owner, "energy.battery_usable_wh", "1", config_id=config_id, **cite)
        kept = assertion(conn, ca_id, "energy.battery_usable_wh", "1", config_id="test.a",
                         **{**cite, "is_selected": 1})
        conn.execute("UPDATE snapshot_refs SET mapping_status = 'superseded' WHERE config_id = 'test.a'")
        self.assertEqual(conn.execute("SELECT is_selected FROM source_assertions WHERE assertion_id = ?",
                                      (kept,)).fetchone()[0], 0)
        with self.assertRaisesRegex(sqlite3.IntegrityError, "no longer accepted"):
            index_db.select_assertion(conn, kept)
        with self.assertRaisesRegex(sqlite3.IntegrityError, "not accepted"):
            assertion(conn, ca_id, "energy.battery_usable_wh", "2", config_id="test.a", **cite)

    def test_selection_is_per_market(self):
        path = master(self.tmp)
        ca_id = complete(path)
        conn = self.open(path)
        field = "energy.battery_usable_wh"
        assertion(conn, ca_id, field, "1", market="AT")
        assertion(conn, ca_id, field, "2", market="DE")
        for market in ("AT", None):
            with self.assertRaises(REFUSED, msg=str(market)):
                assertion(conn, ca_id, field, "3", market=market)
        every = assertion(conn, ca_id, field, "4", is_selected=0)
        index_db.select_assertion(conn, every)
        self.assertEqual([r[0] for r in conn.execute(
            "SELECT value_text FROM source_assertions WHERE field_name = ? AND is_selected = 1", (field,))], ["4"])

    def test_open_conflict_blocks_promotion(self):
        path = master(self.tmp)
        ca_id, manifest = self.manifest(path)
        manifest["entries"]["test.a"] = {"status": "unresolved"}
        manifest["entries"]["test.b"] = {"status": "accepted", "ca_id": ca_id}
        index_reconcile.record_manifest(path, self.inventory, manifest)
        conn = self.open(path)
        self.refused(conn, "UPDATE vehicle_config SET record_status = 'engine_accepted' WHERE ca_id = ?", ca_id)

    def test_at10_new_code_never_opens_a_snapshot_writable(self):
        for name in ("index_db.py", "index_reconcile.py", "build_canonical_index.py"):
            source = (ROOT / "scripts" / name).read_text(encoding="utf-8")
            self.assertNotIn("ATTACH", source.upper().replace("ATTACHED", ""), name)
        calls = [ast.unparse(node) for node in ast.walk(ast.parse(
            (ROOT / "scripts/index_reconcile.py").read_text(encoding="utf-8")))
            if isinstance(node, ast.Call) and ast.unparse(node.func) == "sqlite3.connect"]
        self.assertEqual(len(calls), 1)
        self.assertIn("mode=ro", calls[0])

    def test_at12_synthetic_only_and_databases_untracked(self):
        tracked = subprocess.run(["git", "ls-files", "data/master", "data/index"], cwd=ROOT, capture_output=True,
                                 text=True, check=True).stdout
        # ROSETTA (#398) and FINGERPRINT commit text/JSON projections; no database file may be tracked.
        allowed = {
            "data/master/rosetta_cars.csv",
            "data/master/rosetta_compare.md",
            "data/master/ca_id_registry.jsonl",
            "data/master/fingerprint_identity_manifest.json",
        }
        self.assertEqual([p for p in tracked.split() if p not in allowed], [])
        for path in (
            "data/master/carautopsy_master.sqlite3",
            "data/master/carautopsy_master.sqlite3.issuance",
            "data/master/carautopsy_master.sqlite3.bindings.jsonl",
            "data/master/carautopsy_master.sqlite3.issuer_authority.json",
            "data/index/carautopsy_index.sqlite3",
        ):
            self.assertEqual(subprocess.run(["git", "check-ignore", "-q", path], cwd=ROOT).returncode, 0, path)
        conn = sqlite3.connect(self.inventory)
        self.assertEqual([r[0] for r in conn.execute("SELECT DISTINCT make FROM configurations")], ["test"])
        conn.close()


if __name__ == "__main__":
    unittest.main()
