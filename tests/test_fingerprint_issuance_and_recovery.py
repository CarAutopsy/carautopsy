"""OPERATION FINGERPRINT (R-IDENTITY-002) acceptance, isolation, concurrency & SIGKILL crash-recovery suite."""
from __future__ import annotations

import csv
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path[:0] = [str(SCRIPTS), str(ROOT / "tests")]

import build_canonical_index as exporter  # noqa: E402
import fingerprint_registry  # noqa: E402
import index_db  # noqa: E402
import rosetta_master_load as loader  # noqa: E402
import shadow_gateway  # noqa: E402
import shadow_pack  # noqa: E402
import test_shadow  # noqa: E402


_SIGKILL_CHILD = r"""
import os, signal, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import index_db

master = Path(sys.argv[2])
config_id = sys.argv[3]
registry = Path(sys.argv[4]) if sys.argv[4] != "NONE" else None
target_stage = sys.argv[5]

def hook(stage):
    if stage == target_stage:
        os.kill(os.getpid(), signal.SIGKILL)

index_db.mint(master, config_id=config_id, authorized_by="crash-test", evidence_ref="test:sigkill",
              registry_path=registry, _crash_hook=hook)
"""

_CONCURRENT_BOUND_CHILD = r"""
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import index_db

index_db.LOCK_TIMEOUT = 60
master = Path(sys.argv[2])
worker_id = int(sys.argv[3])
count = int(sys.argv[4])
out = []
for i in range(count):
    cfg = f"test.concurrent.worker-{worker_id}.trim-{i}.bev"
    ca_id = index_db.mint(master, config_id=cfg, authorized_by=f"worker-{worker_id}",
                          evidence_ref=f"test:concurrent:{worker_id}:{i}")
    out.append(f"{ca_id}={cfg}")
print("\n".join(out))
"""


class FingerprintCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="fingerprint-test-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def make_master(self, name: str = "master.sqlite3", *, seed: bool = True, provision: bool = True) -> Path:
        path = self.tmp / name
        index_db.migrate(path)
        if provision:
            index_db.provision_issuer_authority(path, scope="isolated_test")
        if seed:
            index_db.seed_from_registry(path, loader.DEFAULT_REGISTRY)
        return path


class ManifestAndPublicationTests(FingerprintCase):
    def test_reconciled_pools_counts_overlap_and_publication_rights(self):
        manifest = json.loads(fingerprint_registry.DEFAULT_MANIFEST_JSON.read_text(encoding="utf-8"))
        rows = fingerprint_registry.load_registry_jsonl(fingerprint_registry.DEFAULT_REGISTRY_JSONL)
        counts = manifest["counts"]

        self.assertEqual(counts["active_rosetta_preserved"], 476)
        self.assertEqual(counts["historical_retired_preserved"], 6)
        self.assertEqual(counts["total_confirmed_issued_permanent_ids"], 482)
        self.assertEqual(counts["legacy_merged_from_total_candidates"], 283)
        self.assertEqual(counts["legacy_merged_from_non_overlapping_reserved"], 282)
        self.assertEqual(counts["shadow_leaked_reserved"], 69)
        self.assertEqual(counts["cross_pool_overlaps"], 1)
        self.assertEqual(counts["id_collisions"], 0)
        self.assertEqual(counts["pending_aliases_activated"], 0)
        self.assertEqual(counts["total_registry_entries"], 833)
        self.assertEqual(len(rows), 833)
        self.assertEqual(manifest["overlaps"][0]["ca_id"], "ca.fa921c1d222a")
        self.assertEqual(manifest["overlaps"][0]["resolved_origin"], "retired_historical")
        self.assertEqual(
            set(manifest["overlaps"][0]["pools"]),
            {"historical_retired_rosetta", "legacy_merged_from"},
        )
        self.assertEqual(fingerprint_registry.verify_publication_rights(rows, manifest), [])
        for row in rows:
            self.assertFalse(row["ca_id"].startswith("ca.tmp."))


class IssuanceRenameAndLoaderTests(FingerprintCase):
    def test_repeated_load_idempotent_and_authorized_rename_preserves_ca_id(self):
        raw = loader.INVENTORY.read_bytes()
        inventory = json.loads(raw.decode("utf-8"))
        sha = hashlib.sha256(raw).hexdigest()
        rows = loader.build_rows(inventory, sha)
        master = self.make_master("rosetta.sqlite3", seed=False)
        local_reg = self.tmp / "ca_id_registry.jsonl"
        shutil.copy2(loader.DEFAULT_REGISTRY, local_reg)

        stats1 = loader.load_master(rows, master, registry_path=local_reg)
        self.assertGreater(stats1["loaded"], 400)
        conn = index_db.connect(master, readonly=True)
        try:
            hwm_after_first = index_db.high_water(conn)
        finally:
            conn.close()
        self.assertEqual(hwm_after_first, 833)

        log_before = master.with_name(master.name + ".issuance").read_bytes()
        stats2 = loader.load_master(rows, master, registry_path=local_reg)
        self.assertEqual(stats2["loaded"], 0)
        self.assertEqual(stats2["high_water"], 833)
        self.assertEqual(master.with_name(master.name + ".issuance").read_bytes(), log_before)

        # New car receives ca.v2.<12-dec> via index_db.mint and can then undergo authorized rename without changing ca_id.
        new_inv = {
            "generated_at": "2026-12-15T00:00:00Z",
            "configurations": [{
                "config_id": "test.brand.model-one.trim-a.rwd.bev",
                "make": "TestBrand", "model": "Model One", "generation": "Gen1",
                "trim": "Trim A", "powertrain": "BEV", "drivetrain": "RWD", "confidence": "verified",
            }],
        }
        new_rows = loader.build_rows(new_inv, "ab" * 32, registry_path=local_reg, master=master)
        self.assertEqual(new_rows[0]["ca_id"], "")
        stats3 = loader.load_master(new_rows, master, registry_path=local_reg, export_registry=True)
        self.assertEqual(stats3["loaded"], 1)
        minted_id = new_rows[0]["ca_id"]
        self.assertRegex(minted_id, r"^ca\.v2\.\d{12}$")

        # Authorized naming correction keeps identical ca_id across bindings, DB, JSONL, and future inventory loads.
        renamed = index_db.rename_binding(
            master,
            minted_id,
            "test.brand.model-one.corrected-trim-a.rwd.bev",
            authorized_by="owner-r-identity-002",
            evidence_ref="ticket:rename-1",
            registry_path=local_reg,
        )
        self.assertTrue(renamed["changed"])
        self.assertEqual(renamed["ca_id"], minted_id)

        conn = index_db.connect(master, readonly=True)
        try:
            self.assertEqual(index_db.resolve_identifier(conn, "test.brand.model-one.corrected-trim-a.rwd.bev")["ca_id"], minted_id)
            self.assertIsNone(index_db.resolve_identifier(conn, "test.brand.model-one.trim-a.rwd.bev"))
        finally:
            conn.close()

        renamed_inv = json.loads(json.dumps(new_inv))
        renamed_inv["configurations"][0]["config_id"] = "test.brand.model-one.corrected-trim-a.rwd.bev"
        reloaded_rows = loader.build_rows(renamed_inv, "cd" * 32, registry_path=local_reg, master=master)
        self.assertEqual(reloaded_rows[0]["ca_id"], minted_id)
        stats4 = loader.load_master(reloaded_rows, master, registry_path=local_reg)
        self.assertEqual(stats4["loaded"], 0)
        self.assertEqual(reloaded_rows[0]["ca_id"], minted_id)

    def test_reserved_legacy_burned_retired_and_tampered_ids_fail_closed(self):
        master = self.make_master("guards.sqlite3")
        conn = index_db.connect(master)
        try:
            legacy_row = conn.execute(
                "SELECT ca_id, initial_config_id FROM ca_issuance"
                " WHERE origin = 'reserved_legacy_do_not_reuse' LIMIT 1"
            ).fetchone()
            retired_ca = conn.execute(
                "SELECT ca_id, initial_config_id FROM ca_issuance"
                " WHERE origin = 'retired_historical' LIMIT 1"
            ).fetchone()
            leaked_shadow = conn.execute(
                "SELECT ca_id FROM ca_issuance WHERE origin = 'reserved_shadow_leaked' LIMIT 1"
            ).fetchone()[0]
            active_sample = conn.execute(
                "SELECT ca_id FROM ca_issuance WHERE origin = 'grandfathered_active' LIMIT 1"
            ).fetchone()[0]

            # Burn a sequence by invoking _burn_through inside a test transaction.
            with index_db.transaction(conn):
                index_db._burn_through(conn, index_db.high_water(conn) + 1)
                burned_ca = conn.execute(
                    "SELECT ca_id FROM ca_issuance WHERE origin = 'burned' ORDER BY seq DESC LIMIT 1"
                ).fetchone()[0]
                index_db._log_high_water(master, index_db.high_water(conn))

            for forbidden_ca in (legacy_row["ca_id"], retired_ca["ca_id"], leaked_shadow, burned_ca, "ca.tmp.000000000001"):
                with self.assertRaises(sqlite3.IntegrityError):
                    conn.execute(
                        "INSERT INTO vehicle_config (ca_id, make, make_slug, model, model_slug,"
                        " generation, generation_slug, variant_slug, trim_label, powertrain, drivetrain)"
                        " VALUES (?, 'x', 'x', 'm', 'm', 'g', 'g', ?, 't', 'bev', 'RWD')",
                        (forbidden_ca, f"v-{forbidden_ca}"),
                    )

            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute(
                    "INSERT INTO ca_identity_bindings"
                    " (ca_id, config_id, binding_status, binding_kind, authorized_by, evidence_ref)"
                    " VALUES (?, 'bad.config', 'active', 'initial_issuance', 'u', 'e')",
                    (burned_ca,),
                )
            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute(
                    "INSERT INTO ca_identity_bindings"
                    " (ca_id, config_id, binding_status, binding_kind, authorized_by, evidence_ref)"
                    " VALUES (?, ?, 'active', 'initial_issuance', 'u', 'e')",
                    (active_sample, legacy_row["initial_config_id"]),
                )
        finally:
            conn.close()

        # Cannot mint a new car under a reserved legacy or retired historical config_id.
        with self.assertRaisesRegex(index_db.MasterError, "cannot be minted"):
            index_db.mint(master, config_id=legacy_row["initial_config_id"])
        with self.assertRaisesRegex(index_db.MasterError, "cannot be minted"):
            index_db.mint(master, config_id=retired_ca["initial_config_id"])

        # build_rows / load_master rejects retired/legacy config_id or unauthorized ca_id changes.
        bad_inv = {
            "configurations": [{
                "config_id": legacy_row["initial_config_id"],
                "make": "X", "model": "M", "powertrain": "BEV", "drivetrain": "RWD",
            }]
        }
        with self.assertRaises(index_db.MasterError):
            loader.build_rows(bad_inv, "00" * 32)

        tampered_rows = loader.build_rows({
            "configurations": [{
                "config_id": "test.brand.clean-car.rwd.bev",
                "make": "X", "model": "M", "powertrain": "BEV", "drivetrain": "RWD",
            }]
        }, "00" * 32, registry_path=None)
        tampered_rows[0]["ca_id"] = "ca.tmp.000000000001"
        with self.assertRaisesRegex(index_db.MasterError, "temporary ca.tmp"):
            loader.load_master(tampered_rows, master, registry_path=None)


class AuthorityAndShadowIsolationTests(FingerprintCase):
    def test_issuer_authority_enforces_host_machine_permissions_path_and_uid(self):
        master = self.make_master("auth.sqlite3", seed=False, provision=False)
        auth_file = index_db._authority_file(master)

        # Missing authority fails closed.
        with self.assertRaisesRegex(index_db.MasterError, "missing"):
            index_db.mint(master)

        # Production scope outside architekt-vm-01 fails closed.
        with mock.patch.object(index_db.socket, "gethostname", return_value="unauthorized-host"):
            with self.assertRaisesRegex(index_db.MasterError, "non-designated"):
                index_db.provision_issuer_authority(master, scope="production")

        # Cannot provision isolated_test inside data/master/.
        with self.assertRaisesRegex(index_db.MasterError, "production master directory"):
            index_db.provision_issuer_authority(index_db.PRODUCTION_DIR / "tmp_test.sqlite3", scope="isolated_test")

        # Valid isolated_test provisioning works under 0600 permissions.
        index_db.provision_issuer_authority(master, scope="isolated_test")
        self.assertEqual(os.stat(auth_file).st_mode & 0o777, 0o600)

        # Permissive mode (0644) fails closed.
        os.chmod(auth_file, 0o644)
        with self.assertRaisesRegex(index_db.MasterError, "permissive"):
            index_db.mint(master)
        os.chmod(auth_file, 0o600)

        # Symlink authority fails closed.
        target = self.tmp / "real_auth.json"
        shutil.move(auth_file, target)
        os.symlink(target, auth_file)
        with self.assertRaisesRegex(index_db.MasterError, "symlink"):
            index_db.mint(master)
        auth_file.unlink()
        shutil.move(target, auth_file)

        # Copied authority from another DB path fails closed.
        other = self.tmp / "other.sqlite3"
        shutil.copy2(master, other)
        shutil.copy2(master.with_name(master.name + ".issuance"), other.with_name(other.name + ".issuance"))
        shutil.copy2(auth_file, index_db._authority_file(other))
        os.chmod(index_db._authority_file(other), 0o600)
        with self.assertRaisesRegex(index_db.MasterError, "master_path_realpath"):
            index_db.mint(other)

        # Wrong host, machine ID, UID, or PR production guard fail closed.
        with mock.patch.object(index_db.socket, "gethostname", return_value="second-machine"):
            with self.assertRaisesRegex(index_db.MasterError, "unauthorized host"):
                index_db.mint(master)
        with mock.patch.object(index_db, "os_machine_id_sha256", return_value="0" * 64):
            with self.assertRaisesRegex(index_db.MasterError, "machine identity"):
                index_db.mint(master)
        with mock.patch.object(index_db.os, "getuid", return_value=999999):
            with self.assertRaisesRegex(index_db.MasterError, "owned by the current OS user"):
                index_db.verify_issuer_authority(master)

    def test_shadow_namespace_isolation_two_way(self):
        shadow_db = self.tmp / "shadow.sqlite3"
        index_db.init_shadow(shadow_db)
        tmp_id = index_db.mint_ephemeral(shadow_db)
        self.assertRegex(tmp_id, r"^ca\.tmp\.\d{12}$")
        self.assertFalse(index_db._hwm_log(shadow_db).exists())
        self.assertFalse(index_db._authority_file(shadow_db).exists())

        # Shadow DB cannot accept permanent IDs, cannot be used with production mint/migrate/backup,
        # and cannot produce mode="public" canonical/selector exports.
        with self.assertRaisesRegex(index_db.MasterError, "missing"):
            index_db.mint(shadow_db)
        with self.assertRaisesRegex(index_db.MasterError, "shadow database"):
            index_db.migrate(shadow_db)
        conn = index_db.connect(shadow_db)
        try:
            conn.execute(
                "INSERT INTO vehicle_config (ca_id, make, make_slug, model, model_slug,"
                " generation, generation_slug, variant_slug, trim_label, powertrain, drivetrain)"
                " VALUES (?, 'T', 't', 'M', 'm', 'G', 'g', 'v', 't', 'bev', 'RWD')",
                (tmp_id,),
            )
            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute(
                    "INSERT INTO vehicle_config (ca_id, make, make_slug, model, model_slug,"
                    " generation, generation_slug, variant_slug, trim_label, powertrain, drivetrain)"
                    " VALUES ('ca.v2.000000000001', 'T', 't', 'M', 'm', 'G', 'g', 'v2', 't', 'bev', 'RWD')"
                )
        finally:
            conn.close()

        with self.assertRaisesRegex(ValueError, "shadow master"):
            exporter.build_v21(shadow_db, self.tmp / "pub-out", mode="public", as_of=exporter.date(2026, 12, 15))
        with self.assertRaisesRegex(ValueError, "shadow master"):
            exporter.build_selector_index(shadow_db, self.tmp / "sel.sqlite3", as_of=exporter.date(2026, 12, 15), mode="public")

        # Even if a test bypasses mode via internal build, ca.tmp.* in a normal master is still rejected on public export.
        prod_db = self.make_master("prod.sqlite3", seed=False)
        with self.assertRaisesRegex(index_db.MasterError, "production master"):
            index_db.init_shadow(ROOT / "data" / "master" / "evil_shadow.sqlite3")
        with self.assertRaisesRegex(index_db.MasterError, "production sidecars"):
            index_db.mint_ephemeral(prod_db)
        bare_prod = self.tmp / "bare_prod.sqlite3"
        shutil.copy2(prod_db, bare_prod)
        with self.assertRaisesRegex(index_db.MasterError, "master_mode='shadow'"):
            index_db.mint_ephemeral(bare_prod)


class ConcurrencyAndSigkillRecoveryTests(FingerprintCase):
    def test_concurrent_os_subprocesses_issue_unique_bound_ca_v2_ids(self):
        master = self.make_master("concurrent.sqlite3")
        local_reg = self.tmp / "concurrent_registry.jsonl"
        shutil.copy2(loader.DEFAULT_REGISTRY, local_reg)

        workers = [
            subprocess.Popen(
                [sys.executable, "-c", _CONCURRENT_BOUND_CHILD, str(SCRIPTS), str(master), str(w), "10"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            for w in range(4)
        ]
        results = [p.communicate(timeout=120) for p in workers]
        self.assertEqual([p.returncode for p in workers], [0, 0, 0, 0], results)

        lines = [line for stdout, _ in results for line in stdout.strip().splitlines() if line]
        self.assertEqual(len(lines), 40)
        ca_ids = [item.split("=", 1)[0] for item in lines]
        self.assertEqual(len(set(ca_ids)), 40)
        for cid in ca_ids:
            self.assertRegex(cid, r"^ca\.v2\.0000000008(?:3[4-9]|[4-6][0-9]|7[0-3])$")

        diff = index_db.reconcile_registry(master, local_reg, repair_snapshot=True)
        self.assertTrue(diff["repaired"])
        self.assertEqual(diff["sqlite_count"], 833 + 40)
        verify = index_db.reconcile_registry(master, local_reg, repair_snapshot=False)
        self.assertEqual(verify["status"], "in_sync")

        conn = index_db.connect(master, readonly=True)
        try:
            self.assertEqual(conn.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            self.assertEqual(conn.execute("PRAGMA foreign_key_check").fetchall(), [])
        finally:
            conn.close()

    def test_real_sigkill_at_all_durability_boundaries(self):
        # 1) before_reservation: no burn, next mint gets seq 834
        master = self.make_master("kill_before_res.sqlite3")
        reg = self.tmp / "reg1.jsonl"
        shutil.copy2(loader.DEFAULT_REGISTRY, reg)
        p = subprocess.run([sys.executable, "-c", _SIGKILL_CHILD, str(SCRIPTS), str(master),
                            "test.kill.before_res.bev", str(reg), "before_reservation"])
        self.assertEqual(p.returncode, -signal.SIGKILL)
        self.assertEqual(index_db.mint(master, config_id="test.kill.after.bev", registry_path=reg), "ca.v2.000000000834")

        # 2) after_reservation_fsync & 3) before_sqlite_commit: seq burned, never reused or falsely bound
        for idx, stage in enumerate(("after_reservation_fsync", "before_sqlite_commit"), start=2):
            m = self.make_master(f"kill_{stage}.sqlite3")
            r = self.tmp / f"reg{idx}.jsonl"
            shutil.copy2(loader.DEFAULT_REGISTRY, r)
            killed_cfg = f"test.kill.{stage}.bev"
            proc = subprocess.run([sys.executable, "-c", _SIGKILL_CHILD, str(SCRIPTS), str(m), killed_cfg, str(r), stage])
            self.assertEqual(proc.returncode, -signal.SIGKILL)
            # Killed config must not have a binding; next mint burns seq 834 and issues 835.
            conn = index_db.connect(m, readonly=True)
            try:
                self.assertIsNone(index_db.resolve_identifier(conn, killed_cfg))
            finally:
                conn.close()
            survivor = index_db.mint(m, config_id=f"test.survivor.{stage}.bev", registry_path=r)
            self.assertEqual(survivor, "ca.v2.000000000835")
            conn = index_db.connect(m, readonly=True)
            try:
                origin_834 = conn.execute("SELECT origin, issuance_class FROM ca_issuance WHERE seq = 834").fetchone()
                self.assertEqual(tuple(origin_834), ("burned", "burned_gap"))
            finally:
                conn.close()

        # 4..6) after_sqlite_commit / before_jsonl_replace / during_jsonl_replace: binding intact in SQLite, JSONL recovers via reconcile
        for idx, stage in enumerate(("after_sqlite_commit", "before_jsonl_replace", "during_jsonl_replace"), start=4):
            m = self.make_master(f"kill_{stage}.sqlite3")
            r = self.tmp / f"reg{idx}.jsonl"
            shutil.copy2(loader.DEFAULT_REGISTRY, r)
            cfg = f"test.kill.{stage}.bev"
            proc = subprocess.run([sys.executable, "-c", _SIGKILL_CHILD, str(SCRIPTS), str(m), cfg, str(r), stage])
            self.assertEqual(proc.returncode, -signal.SIGKILL)
            conn = index_db.connect(m, readonly=True)
            try:
                res = index_db.resolve_identifier(conn, cfg)
                self.assertIsNotNone(res)
                self.assertEqual(res["ca_id"], "ca.v2.000000000834")
            finally:
                conn.close()
            # Snapshot is behind SQLite until repaired; repairing restores full parity without issuing another ID.
            with self.assertRaisesRegex(index_db.MasterError, "behind"):
                index_db.reconcile_registry(m, r, repair_snapshot=False)
            repaired = index_db.reconcile_registry(m, r, repair_snapshot=True)
            self.assertTrue(repaired["repaired"])
            self.assertEqual(index_db.reconcile_registry(m, r)["status"], "in_sync")

        # 7) after_jsonl_replace: all 3 persistent stores already in sync; divergent JSONL tampering fails closed
        m = self.make_master("kill_after_jsonl.sqlite3")
        r = self.tmp / "reg7.jsonl"
        shutil.copy2(loader.DEFAULT_REGISTRY, r)
        proc = subprocess.run([sys.executable, "-c", _SIGKILL_CHILD, str(SCRIPTS), str(m),
                               "test.kill.after_jsonl.bev", str(r), "after_jsonl_replace"])
        self.assertEqual(proc.returncode, -signal.SIGKILL)
        self.assertEqual(index_db.reconcile_registry(m, r)["status"], "in_sync")
        # Tampering with JSONL ca_id at seq 1 fails closed on reconcile even with repair_snapshot=True.
        rows = r.read_text(encoding="utf-8").splitlines()
        first_obj = json.loads(rows[0])
        first_obj["ca_id"] = "ca.ffffffffffff"
        rows[0] = json.dumps(first_obj, sort_keys=True)
        r.write_text("\n".join(rows) + "\n", encoding="utf-8")
        with self.assertRaisesRegex(index_db.MasterError, "divergence"):
            index_db.reconcile_registry(m, r, repair_snapshot=True)

    def test_backup_restore_preserves_bindings_and_halts_on_unrecoverable_history(self):
        master = self.make_master("backup_restore.sqlite3")
        manifest = index_db.backup(master, self.tmp / "backups")

        c1 = index_db.mint(master, config_id="test.post.car1.bev")
        c2 = index_db.mint(master, config_id="test.post.car2.bev")
        c3 = index_db.mint(master, config_id="test.post.car3.bev")
        rename_res = index_db.rename_binding(
            master, c2, "test.post.car2-renamed.bev",
            authorized_by="owner", evidence_ref="ticket:ren-2",
        )
        self.assertEqual(rename_res["ca_id"], c2)
        offhost_journal = self.tmp / "offhost.bindings.jsonl"
        shutil.copy2(index_db._bindings_log(master), offhost_journal)

        # Restore older backup while live DB + bindings journal are damaged/deleted, supplying off-host journal.
        master.unlink()
        index_db._bindings_log(master).unlink()
        restored = index_db.restore(manifest, master, minimum_high_water=836, bindings_journal=offhost_journal)
        self.assertFalse(restored["issuance_halted"])
        self.assertEqual(restored["burned"], 0)
        self.assertGreaterEqual(restored["recovered_bindings"], 3)

        conn = index_db.connect(master, readonly=True)
        try:
            self.assertEqual(index_db.resolve_identifier(conn, "test.post.car1.bev")["ca_id"], c1)
            self.assertEqual(index_db.resolve_identifier(conn, "test.post.car2-renamed.bev")["ca_id"], c2)
            self.assertEqual(index_db.resolve_identifier(conn, "test.post.car3.bev")["ca_id"], c3)
        finally:
            conn.close()
        self.assertEqual(index_db.mint(master, config_id="test.post.car4.bev"), "ca.v2.000000000837")

        # Now simulate catastrophic loss of live DB AND local bindings journal WITHOUT off-host journal:
        # sequences 834..837 are burned AND issuance halts fail-closed so cars cannot be silently re-minted.
        master.unlink()
        index_db._bindings_log(master).unlink()
        halted = index_db.restore(manifest, master, minimum_high_water=837)
        self.assertTrue(halted["issuance_halted"])
        self.assertEqual(halted["burned"], 4)
        with self.assertRaisesRegex(index_db.MasterError, "halted"):
            index_db.mint(master, config_id="test.post.car1.bev")

        # Recovering with the off-host journal + manifest restores exact lost bindings and lifts the halt cleanly.
        # (Copy current offhost_journal containing 837 too if present; test recovery up through 836 + gap 837.)
        recovered = index_db.recover_bindings(
            master,
            bindings_journal=offhost_journal,
            manifest=manifest,
            minimum_high_water=837,
        )
        self.assertFalse(recovered["issuance_halted"])
        conn = index_db.connect(master, readonly=True)
        try:
            self.assertEqual(index_db.resolve_identifier(conn, "test.post.car1.bev")["ca_id"], c1)
            self.assertEqual(index_db.resolve_identifier(conn, "test.post.car2-renamed.bev")["ca_id"], c2)
            self.assertEqual(index_db.resolve_identifier(conn, "test.post.car3.bev")["ca_id"], c3)
        finally:
            conn.close()
        self.assertEqual(index_db.mint(master, config_id="test.post.car5.bev"), "ca.v2.000000000838")


class RebuildGatewayAndProductionSafetyTests(FingerprintCase):
    def test_clean_rebuild_byte_identical_csv_and_gateway_compatibility(self):
        raw = loader.INVENTORY.read_bytes()
        sha = hashlib.sha256(raw).hexdigest()
        inv = json.loads(raw.decode("utf-8"))
        rows = loader.build_rows(inv, sha)

        # Clean CSV projection must match committed data/master/rosetta_cars.csv byte-for-byte.
        rebuilt_csv = loader.csv_text(rows)
        self.assertEqual(rebuilt_csv, loader.CSV_PATH.read_text(encoding="utf-8"))

        # Two clean rebuilds produce identical active IDs and full registry rows.
        ids = []
        masters = []
        for idx in (1, 2):
            m = self.tmp / f"rebuild_{idx}.sqlite3"
            index_db.provision_issuer_authority(m, scope="isolated_test")
            loader.load_master(rows, m)
            conn = index_db.connect(m, readonly=True)
            try:
                ids.append([tuple(r) for r in conn.execute("SELECT ca_id, config_id FROM ca_identity_bindings WHERE binding_status='active' ORDER BY ca_id")])
                self.assertEqual(conn.execute("PRAGMA integrity_check").fetchone()[0], "ok")
                self.assertEqual(conn.execute("PRAGMA foreign_key_check").fetchall(), [])
            finally:
                conn.close()
            masters.append(m)
        self.assertEqual(ids[0], ids[1])
        self.assertEqual(len(ids[0]), 476)

        # Selector and calculator gateways consume rebuilt master + isolated shadow pack seamlessly.
        test_shadow.STUB["mode"] = "ok"
        csv_copy = self.tmp / "rosetta_cars.csv"
        csv_copy.write_text(rebuilt_csv, encoding="utf-8")
        rosetta_gw = shadow_gateway.RosettaGateway(
            "http://127.0.0.1:1",
            csv_path=csv_copy,
            master=masters[0],
            selector=self.tmp / "rosetta_selector.sqlite3",
            expected_commit="stub",
        )
        rosetta_list = rosetta_gw.listing()
        rosetta_active = [cfg for cfg in rosetta_list if cfg.get("ca_id")]
        self.assertGreater(len(rosetta_active), 400)
        for cfg in rosetta_active:
            self.assertTrue(cfg["ca_id"].startswith("ca."))
            self.assertFalse(cfg["ca_id"].startswith("ca.tmp."))

        shadow_ws = self.tmp / "shadow-ws"
        shadow_pack.build(shadow_ws)
        shadow_gw = shadow_gateway.Gateway(shadow_ws, "http://127.0.0.1:1", expected_commit="stub")
        shadow_list = shadow_gw.listing()
        shadow_active = [cfg for cfg in shadow_list if cfg.get("ca_id")]
        self.assertGreater(len(shadow_active), 10)
        for cfg in shadow_active:
            self.assertRegex(cfg["ca_id"], r"^ca\.tmp\.\d{12}$")

    def test_production_database_and_csv_remain_untouched(self):
        # Production data files must not be altered by rebuild experiments, and
        # no live master DB may be committed or left behind in data/master/.
        # This PR legitimately edits apps/api/engine_service.py; any other apps/
        # or production-data change is a safety violation.
        diff = subprocess.check_output(
            ["git", "diff", "c6f1927a468e245368443130b8cc7062b5b359c0", "--",
             "data/inventory/", "data/master/rosetta_cars.csv", "apps/"],
            cwd=str(ROOT), text=True,
        )
        changed = [line for line in diff.splitlines()
                   if line.startswith("diff --git")]
        unexpected = [line for line in changed
                      if "apps/api/engine_service.py" not in line]
        self.assertEqual(unexpected, [], "unexpected production/apps changes: " + repr(unexpected))
        self.assertFalse((ROOT / "data" / "master" / "carautopsy_master.sqlite3").exists())


if __name__ == "__main__":
    unittest.main()
