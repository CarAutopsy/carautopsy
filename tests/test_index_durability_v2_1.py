"""M4: lifecycle locking, interrupted operations, export generation switch."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from index_fixtures import ROOT, complete, index_db, master
import index_publish  # noqa: E402

HOLD = """
import sys, time
sys.path.insert(0, sys.argv[1]); import index_db
conn = index_db.connect(sys.argv[2]); print('open', flush=True); sys.stdin.readline()
"""
MINT = """
import sys
sys.path.insert(0, sys.argv[1]); import index_db
index_db.LOCK_TIMEOUT = 60
print('\\n'.join(index_db.mint(sys.argv[2]) for _ in range(15)))
"""
DIE = """
import os, sys
sys.path.insert(0, sys.argv[1]); import index_db
real = index_db._log_high_water
def die(path, seq): real(path, seq); os._exit(9)
index_db._log_high_water = die
index_db.mint(sys.argv[2])
"""


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        patcher = mock.patch.object(index_db, "LOCK_TIMEOUT", 0.2)
        patcher.start()
        self.addCleanup(patcher.stop)

    def child(self, code, path, **options):
        return subprocess.Popen([sys.executable, "-c", code, str(ROOT / "scripts"), str(path)],
                                stdout=subprocess.PIPE, text=True, **options)


class Locking(Case):
    def test_another_process_with_the_master_open_blocks_replacement(self):
        path = master(self.tmp)
        complete(path)
        manifest = index_db.backup(path, self.tmp / "backups")
        holder = self.child(HOLD, path, stdin=subprocess.PIPE)
        try:
            self.assertEqual(holder.stdout.readline().strip(), "open")
            before = path.read_bytes()
            for operation in (lambda: index_db.restore(manifest, path), lambda: index_db.migrate(path)):
                with self.assertRaisesRegex(index_db.MasterError, "in use"):
                    operation()
            self.assertEqual(path.read_bytes(), before)
            index_db.mint(path)  # an open reader does not block issuing
        finally:
            holder.communicate("\n", timeout=30)
        index_db.restore(manifest, path)

    def test_operations_exclude_each_other_and_new_connections(self):
        path = master(self.tmp)
        with index_db._locked(path, replacing=True):
            for operation in (lambda: index_db.mint(path), lambda: index_db.connect(path),
                              lambda: index_db.backup(path, self.tmp / "b")):
                with self.assertRaisesRegex(index_db.MasterError, "in use"):
                    operation()

    def test_concurrent_minting_never_repeats(self):
        path = master(self.tmp)
        children = [self.child(MINT, path) for _ in range(4)]
        issued = [line for child in children for line in child.communicate(timeout=300)[0].split()]
        self.assertEqual([child.returncode for child in children], [0] * 4)
        self.assertEqual((len(issued), len(set(issued))), (60, 60))


class Interrupted(Case):
    def test_killed_mint_burns_its_number(self):
        path = master(self.tmp)
        index_db.mint(path)
        self.assertEqual(self.child(DIE, path).wait(timeout=60), 9)
        self.assertEqual(index_db.mint(path), "ca.v2.000000000003")

    def test_missing_or_corrupt_log_fails_closed(self):
        path = master(self.tmp)
        index_db.mint(path)
        manifest = index_db.backup(path, self.tmp / "backups")
        log = path.with_name(path.name + ".issuance")
        with open(log, "ab") as handle:
            handle.write(b"\0\0\0\n")
        for operation in (lambda: index_db.mint(path), lambda: index_db.restore(manifest, path)):
            with self.assertRaisesRegex(index_db.MasterError, "corrupt"):
                operation()
        index_db.restore(manifest, path, minimum_high_water=7)
        self.assertEqual(index_db.mint(path), "ca.v2.000000000008")
        log.unlink()
        for operation in (lambda: index_db.mint(path), lambda: index_db.migrate(path)):
            with self.assertRaisesRegex(index_db.MasterError, "missing"):
                operation()

    def test_restore_interrupted_before_or_after_the_rename(self):
        path = master(self.tmp)
        index_db.mint(path)
        manifest = index_db.backup(path, self.tmp / "backups")
        later = index_db.mint(path)
        real = index_db._replace

        def stop(after):
            def replace(source, target):
                if Path(target) != path.resolve():
                    return real(source, target)
                if after:
                    real(source, target)
                raise KeyboardInterrupt
            return replace

        for after in (False, True):
            with mock.patch.object(index_db, "_replace", stop(after)), self.assertRaises(KeyboardInterrupt):
                index_db.restore(manifest, path)
            self.assertNotEqual(index_db.mint(path), later)

    def test_held_file_is_reported_not_leaked(self):
        with mock.patch.object(index_db.os, "replace", side_effect=PermissionError), \
                mock.patch.object(index_db.time, "sleep"):
            with self.assertRaisesRegex(index_db.MasterError, "held open"):
                index_db._replace(self.tmp / "a", self.tmp / "b")


class Generations(Case):
    def read(self, out):
        active = index_publish.load(out)
        return {p.name: p.read_bytes() for p in (active / "variants").iterdir()}

    def test_failure_at_every_step_leaves_a_complete_generation(self):
        out = self.tmp / "out"
        old = {"variants/a.json": b"1", "variants/b.json": b"2"}
        index_publish.publish(out, old, {})
        for name in ("_fsync", "_replace", "_write_text"):
            with mock.patch.object(index_db, name, side_effect=KeyboardInterrupt), \
                    self.assertRaises(KeyboardInterrupt):
                index_publish.publish(out, {"variants/a.json": b"3"}, {})
            self.assertEqual(self.read(out), {"a.json": b"1", "b.json": b"2"}, name)
        index_publish.publish(out, {"variants/a.json": b"3"}, {})
        self.assertEqual(self.read(out), {"a.json": b"3"})
        self.assertEqual(len(os.listdir(out / "generations")), 1)  # withdrawn data is gone

    def test_readers_fail_closed_and_foreign_directories_are_refused(self):
        out = self.tmp / "out"
        with self.assertRaisesRegex(ValueError, "no active"):
            index_publish.load(out)
        active = index_publish.publish(out, {"variants/a.json": b"1"}, {})
        (active / "variants" / "a.json").write_bytes(b"tampered")
        with self.assertRaisesRegex(ValueError, "damaged"):
            index_publish.load(out)
        index_publish.publish(out, {"variants/a.json": b"1"}, {})
        self.assertEqual(self.read(out), {"a.json": b"1"})
        (self.tmp / "other").mkdir()
        (self.tmp / "other" / "x").write_text("x")
        with self.assertRaisesRegex(ValueError, "not an export"):
            index_publish.publish(self.tmp / "other", {}, {})


if __name__ == "__main__":
    unittest.main()
