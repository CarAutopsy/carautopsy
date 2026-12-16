"""WO-1d: selector -> engine -> report, end to end. Needs CARAUTOPSY_CHRONOS_ROOT (pinned #354 checkout)."""
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_canonical_index as exporter  # noqa: E402
import chronos_gate  # noqa: E402
import index_evidence as evidence  # noqa: E402
import trident_trial as trial  # noqa: E402
from index_fixtures import AS_OF, complete, master  # noqa: E402

ROOT = os.environ.get("CARAUTOPSY_CHRONOS_ROOT")
INVENTORY = Path(__file__).resolve().parents[1] / "data" / "inventory" / "carautopsy.db"


class Candidates(unittest.TestCase):
    @unittest.skipUnless(INVENTORY.is_file(), "inventory not present")
    def test_all_seven_are_read_without_touching_the_inventory(self):
        import hashlib
        before = hashlib.sha256(INVENTORY.read_bytes()).hexdigest()
        report = trial.candidate_report(INVENTORY)
        self.assertEqual(len(report), 7)
        self.assertEqual(hashlib.sha256(INVENTORY.read_bytes()).hexdigest(), before)
        self.assertEqual({c["market"] for c in report if c["config_id"].startswith(("xpeng", "byd"))}, {"DE"})
        self.assertTrue(all(c["verified"].startswith("no:") for c in report))


def _git(repo: Path, *args):
    """Every temporary-repo Git command gets a sanitized environment plus test identity."""
    env = evidence.git_env(GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t",
                           GIT_COMMITTER_EMAIL="t@t")
    done = subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True, env=env)
    return done.stdout


class GatePinningSkills(unittest.TestCase):
    """Regression tests for the four review majors: verified bytes are the executed bytes."""

    def test_load_gate_executes_the_verified_buffer(self):
        good = b'MARKER = "good"\n'
        evil = b'MARKER = "evil"\n'
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "engine").mkdir()
            (root / "engine" / "field_provenance.py").write_bytes(evil)
            real_read = Path.read_bytes
            calls = []
            def fake_read(self):
                if self.name == "field_provenance.py":
                    calls.append(1)
                    return good if len(calls) == 1 else evil
                return real_read(self)
            with mock.patch.object(chronos_gate, "GATE_SHA256", hashlib.sha256(good).hexdigest()), \
                    mock.patch.object(Path, "read_bytes", fake_read):
                module = chronos_gate.load_gate(root)
            self.assertEqual(module.MARKER, "good")
            self.assertEqual(len(calls), 1)  # read once: digest and execution share the buffer

    def test_register_snapshot_comes_from_the_committed_blob(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            _git(repo, "init", "-q")
            register = repo / "register.json"
            register.write_text('{"v": 1}', encoding="utf-8")
            _git(repo, "add", "register.json")
            _git(repo, "commit", "-qm", "pin")
            register.write_text('{"v": 2}', encoding="utf-8")  # dirty worktree edit after the pin
            snapshot, digest = chronos_gate.register_snapshot(repo, "register.json", rev="HEAD")
            self.addCleanup(lambda: snapshot.unlink(missing_ok=True))
            self.assertEqual(snapshot.read_text(encoding="utf-8"), '{"v": 1}')
            self.assertEqual(digest, hashlib.sha256(b'{"v": 1}').hexdigest())

    def test_materialize_pin_uses_committed_bytes_not_worktree(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo, tree = Path(tmp) / "repo", Path(tmp) / "tree"
            repo.mkdir()
            _git(repo, "init", "-q")
            (repo / "engine").mkdir()
            (repo / "engine" / "x.py").write_text("V = 1\n", encoding="utf-8")
            _git(repo, "add", "-A")
            _git(repo, "commit", "-qm", "pin")
            (repo / "engine" / "x.py").write_text("V = 2\n", encoding="utf-8")  # dirty worktree edit
            trial._materialize_pin(repo, "HEAD", tree)
            self.assertEqual((tree / "engine" / "x.py").read_text(encoding="utf-8"), "V = 1\n")

    def test_out_aliasing_the_inventory_is_refused_before_running(self):
        with tempfile.TemporaryDirectory() as tmp:
            inventory = Path(tmp) / "inventory.db"
            inventory.write_bytes(b"inventory")
            alias = Path(tmp) / "sub" / ".." / "inventory.db"
            with self.assertRaisesRegex(SystemExit, "must not overwrite"):
                trial.main(["--chronos-root", tmp, "--inventory", str(inventory), "--out", str(alias)])
            self.assertEqual(inventory.read_bytes(), b"inventory")  # untouched

    def test_same_file_catches_hardlink_alias(self):
        with tempfile.TemporaryDirectory() as tmp:
            a = Path(tmp) / "a.json"; b = Path(tmp) / "b.json"
            a.write_text("x"); os.link(a, b)
            self.assertTrue(trial._same_file(a, b))
            self.assertFalse(trial._same_file(a, Path(tmp) / "c.json"))


class GitEnvironmentIsolation(unittest.TestCase):
    """Regression: inherited Git selectors cannot redirect temporary repository setup."""

    def _init(self, path: Path) -> Path:
        path.mkdir()
        _git(path, "init", "-q")
        return path

    def _index_sha256(self, repo: Path) -> str:
        git_dir = Path(_git(repo, "rev-parse", "--absolute-git-dir").strip())
        return hashlib.sha256((git_dir / "index").read_bytes()).hexdigest()

    def _state(self, repo: Path) -> dict:
        files = {path.relative_to(repo).as_posix(): path.read_bytes()
                 for path in sorted(repo.rglob("*"))
                 if path.is_file() and ".git" not in path.relative_to(repo).parts}
        return {"head": _git(repo, "rev-parse", "HEAD").strip(),
                "index": self._index_sha256(repo), "files": files,
                "status": _git(repo, "status", "--porcelain", "--untracked-files=all")}

    def test_inherited_repository_selectors_cannot_redirect_a_disposable_repository(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sentinel = self._init(root / "sentinel")
            (sentinel / "tracked.txt").write_text("sentinel\n", encoding="utf-8")
            _git(sentinel, "add", "-A")
            _git(sentinel, "commit", "-qm", "sentinel")
            before = self._state(sentinel)

            fixture = self._init(root / "fixture")
            git_dir = Path(_git(sentinel, "rev-parse", "--absolute-git-dir").strip())
            inherited = {"GIT_DIR": str(git_dir), "GIT_WORK_TREE": str(sentinel),
                         "GIT_INDEX_FILE": str(git_dir / "index")}
            with mock.patch.dict(os.environ, inherited, clear=False):
                (fixture / "fixture.txt").write_text("fixture\n", encoding="utf-8")
                _git(fixture, "config", "user.name", "ignored")
                _git(fixture, "add", "-A")
                _git(fixture, "commit", "-qm", "fixture")
                fixture_head = _git(fixture, "rev-parse", "HEAD").strip()
                identity = _git(fixture, "log", "-1", "--format=%an|%ae|%cn|%ce").strip()
                fixture_status = _git(fixture, "status", "--porcelain", "--untracked-files=all")
            after = self._state(sentinel)
            self.assertNotEqual(fixture_head, before["head"])
            self.assertEqual(identity, "t|t@t|t|t@t")
            self.assertEqual(fixture_status, "")
            self.assertEqual(after, before)


class SnapshotCleanup(unittest.TestCase):
    """Regression: each PinnedGate owns and releases its temporary register snapshot."""

    def setUp(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        self.root = tmp / "chronos"
        (self.root / "artifacts").mkdir(parents=True)
        self.register = self.root / "data" / "register.json"
        self.register.parent.mkdir(parents=True)
        self.register.write_bytes(b'{"accepted_fields": {}}\n')
        self.leaks = tmp / "leaks"
        self.leaks.mkdir()
        module = types.SimpleNamespace(REGISTER=str(self.register), ARTIFACT_ROOT=str(self.root / "artifacts"),
                                       evidence_findings=lambda record, **kwargs: [])
        patches = [mock.patch.object(chronos_gate, "verify_pin", return_value=chronos_gate.CHRONOS_HEAD),
                   mock.patch.object(chronos_gate, "load_gate", return_value=module),
                   mock.patch.object(chronos_gate, "_committed_blob", return_value=self.register.read_bytes()),
                   mock.patch.object(tempfile, "tempdir", str(self.leaks))]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)
        self.before_bytes = self.register.read_bytes()

    def snapshots(self):
        return sorted(self.leaks.glob("chronos-register-*.json"))

    def test_close_removes_only_the_owned_snapshot_and_is_idempotent(self):
        first = chronos_gate.PinnedGate(self.root)
        second = chronos_gate.PinnedGate(self.root)
        first_path, second_path = Path(first.register_path), Path(second.register_path)
        self.assertNotEqual(first_path, second_path)
        self.assertTrue(first_path.is_file() and second_path.is_file())
        first.close()
        self.assertFalse(first_path.exists())
        self.assertTrue(second_path.is_file())
        first.close()
        self.assertTrue(second_path.is_file())
        second.close()
        self.assertFalse(second_path.exists())
        self.assertEqual(self.register.read_bytes(), self.before_bytes)
        self.assertEqual(self.snapshots(), [])

    def test_constructor_failure_after_snapshot_creation_leaves_no_snapshot(self):
        real_is_file = Path.is_file

        def fail_on_snapshot(path):
            if "chronos-register-" in path.name:
                raise OSError("simulated post-creation failure")
            return real_is_file(path)

        with mock.patch.object(Path, "is_file", fail_on_snapshot):
            with self.assertRaises(OSError):
                chronos_gate.PinnedGate(self.root)
        self.assertEqual(self.snapshots(), [])

    def test_successful_selector_build_removes_snapshot(self):
        master_path = master(self.leaks.parent / "master-ok")
        complete(master_path)
        selector = self.leaks.parent / "selector-ok.sqlite3"
        rows = exporter.build_selector_index(master_path, selector, as_of=AS_OF, chronos_root=self.root)
        self.assertGreater(rows, 0)
        self.assertEqual(self.snapshots(), [])

    def test_failed_selector_build_removes_snapshot(self):
        master_path = master(self.leaks.parent / "master-fail")
        complete(master_path)
        selector = self.leaks.parent / "not-a-selector.sqlite3"
        selector.write_bytes(b"keep me")
        with self.assertRaisesRegex(ValueError, "not a selector"):
            exporter.build_selector_index(master_path, selector, as_of=AS_OF, chronos_root=self.root)
        self.assertEqual(selector.read_bytes(), b"keep me")
        self.assertEqual(self.snapshots(), [])

    def test_no_chronos_gate_configured_is_supported(self):
        master_path = master(self.leaks.parent / "master-none")
        complete(master_path)
        selector = self.leaks.parent / "selector-none.sqlite3"
        self.assertGreater(exporter.build_selector_index(master_path, selector, as_of=AS_OF), 0)
        self.assertEqual(self.snapshots(), [])

    def test_repeated_current_selector_row_lookups_do_not_leak(self):
        master_path = master(self.leaks.parent / "master-row")
        ca_id = complete(master_path)
        selector = self.leaks.parent / "selector-row.sqlite3"
        exporter.build_selector_index(master_path, selector, as_of=AS_OF, chronos_root=self.root)
        self.assertEqual(self.snapshots(), [])
        for _ in range(3):
            row = exporter.current_selector_row(master_path, selector, ca_id, "AT", as_of=AS_OF,
                                                chronos_root=self.root)
            self.assertEqual(row["ca_id"], ca_id)
        self.assertEqual(self.snapshots(), [])


class ControlAcceptance(unittest.TestCase):
    def test_http_failure_is_recorded_not_raised(self):
        result = {"engine": {name: {"http": 500, "body": {"error": "unavailable"}}
                             for name in ("scenario", "finance", "report", "km_20000", "tariff_0_40")},
                  "handoff": {"selector_ca_id": "ca.x", "record_sha256_matches_verdict": True,
                              "record_price_minor": 100, "selector_price_minor": 100,
                              "engine_record_matches_published_except_status": True}}
        checks = trial.validate_control(result)
        self.assertEqual(set(checks), set(trial.MANDATORY_CHECKS))
        self.assertTrue(all(v is False for v in checks.values()))

    def test_incomplete_checks_fail_acceptance(self):
        report = {"synthetic_control": {"gate_findings": [], "checks": {"all_http_200": True}}}
        self.assertIn("control: incomplete engine checks", trial.control_failures(report))
        report["synthetic_control"]["checks"] = {}
        self.assertIn("control: incomplete engine checks", trial.control_failures(report))


class PriceRule(unittest.TestCase):
    def candidate(self, *obs):
        return {"market": "DE", "observations_all_markets": [
            {"market": m, "price_value": v, "currency": "EUR", "price_basis": b} for m, v, b in obs]}

    def test_a_single_agreeing_list_price_only(self):
        self.assertEqual(trial.single_list_price(self.candidate(("DE", 40000.0, "uvp_gross")))[0], 40000.0)
        self.assertEqual(trial.single_list_price(self.candidate(("DE", 40000.0, "uvp_gross"),
                                                                ("DE", 40000.0, "canonical_list_price")))[0], 40000.0)
        for obs in ((("AT", 1.0, "uvp_gross"),), (("DE", 1.0, "uvp_gross"), ("DE", 2.0, "uvp_gross")),
                    (("DE", 1.0, "lease_rate"),), ()):
            self.assertIsNone(trial.single_list_price(self.candidate(*obs))[0])

    def test_missing_basis_and_invalid_values_refuse_instead_of_raising(self):
        # A NULL basis in the diagnostic set must not raise TypeError while sorting.
        price, note = trial.single_list_price(self.candidate(("DE", 40000.0, "uvp_gross"), ("DE", 40000.0, None)))
        self.assertIsNone(price)
        self.assertIn("<missing>", note)
        for bad in (0, -1.0, float("inf"), float("nan"), "unknown", None):
            price, note = trial.single_list_price(self.candidate(("DE", bad, "uvp_gross")))
            self.assertIsNone(price, bad)
            self.assertIn("invalid price value", note)


class PinHold(unittest.TestCase):
    def test_acceptance_run_requires_the_pin(self):
        """TRIDENT_ACCEPTANCE=1 turns a missing pin into a failure instead of a silent skip."""
        if os.environ.get("TRIDENT_ACCEPTANCE") == "1":
            self.assertTrue(ROOT, "HOLD: CARAUTOPSY_CHRONOS_ROOT is not set")
            evidence.verify_pin(Path(ROOT))

    def test_a_tree_that_is_not_the_declared_pin_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(evidence.EvidenceError, "HOLD"):
                evidence.verify_pin(Path(tmp))
        with self.assertRaisesRegex(evidence.EvidenceError, "HOLD"):
            evidence.verify_pin(Path(__file__).resolve().parents[1])  # this repository is not the CHRONOS pin


@unittest.skipUnless(ROOT and (Path(ROOT) / "apps" / "api" / "engine_service.py").is_file(),
                     "HOLD: pinned CHRONOS tree not provided; TRIDENT acceptance needs these tests (set TRIDENT_ACCEPTANCE=1)")
class EndToEnd(unittest.TestCase):
    def test_synthetic_control_runs_selector_engine_and_report(self):
        import hashlib
        import subprocess
        git_dir = subprocess.run(["git", "-C", ROOT, "rev-parse", "--absolute-git-dir"], capture_output=True,
                                 text=True, check=True, env=evidence.git_env()).stdout.strip()
        index = Path(git_dir) / "index"
        before = hashlib.sha256(index.read_bytes()).hexdigest()
        with tempfile.TemporaryDirectory() as tmp:
            result = trial.synthetic_control(Path(ROOT), Path(tmp))
        self.assertEqual(hashlib.sha256(index.read_bytes()).hexdigest(), before)  # the pin's git index is untouched
        self.assertEqual(evidence.verify_pin(Path(ROOT)), evidence.CHRONOS_HEAD)  # and its tree is still clean
        self.assertEqual(result["gate_findings"], [])
        self.assertEqual((result["selector_row"]["verified_eligible"], result["synthetic_gate_passed"],
                          result["projection"], result["selector_row"]["commercial"]),
                         (0, 1, "SYNTHETIC_TEST_ONLY", "confirmed_orderable"))  # never a real verified flag
        self.assertEqual(set(result["checks"]), set(trial.MANDATORY_CHECKS))
        self.assertTrue(all(result["checks"].values()))
        self.assertTrue(result["handoff"]["record_sha256_matches_verdict"])
        self.assertTrue(result["handoff"]["engine_record_matches_published_except_status"])

    @unittest.skipUnless(INVENTORY.is_file(), "inventory not present")
    def test_model_y_user_assumption_is_labelled_and_never_verified(self):
        candidate = trial.candidate_report(INVENTORY)[0]
        with tempfile.TemporaryDirectory() as tmp:
            result = trial.estimate_journey(Path(ROOT), Path(tmp), candidate, country="AT", price_eur=39990.0)
        self.assertEqual((result["label"], result["http"]), ("USER_ASSUMPTION", 200))
        # The engine's own contract, not just the wrapper label: a synthetic
        # estimate whose inputs are explicitly user assumptions, never verified.
        self.assertIs(result["body"]["estimate"], True)
        self.assertEqual(result["body"]["tco"]["data_confidence"], "USER_ASSUMPTION")
        self.assertIsNone(result["body"]["tco"]["variant_id"])


if __name__ == "__main__":
    unittest.main()
