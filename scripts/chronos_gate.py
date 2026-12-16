"""The one door to the CHRONOS evidence authority: the pinned gate, loaded only from a clean declared pin (WO-1d).

No verification logic lives here or anywhere else in the master; this module only refuses any tree or gate file
that is not the declared one and hands back the CHRONOS module itself.
"""
from __future__ import annotations

import hashlib
import os
import subprocess
import tempfile
import types
from pathlib import Path

# CHRONOS #354 head and the digest of the gate file this module was written against.
CHRONOS_HEAD = "edab39be54e2eb6d3b26ae64fddb82d298b1e362"
GATE_SHA256 = "334f430d56cc2b85e7d11fdcd5d2c85ebf381166878bdf08070e08b17c99dce8"


class EvidenceError(RuntimeError):
    pass


# Repository selectors a caller (e.g. a Git hook) may have exported; a CHRONOS-targeted
# command must never silently read the caller's repository instead of ``-C``'s.
_GIT_SELECTORS = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY",
                  "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_COMMON_DIR", "GIT_NAMESPACE", "GIT_PREFIX")


def git_env(**overrides) -> dict:
    """Sanitized environment for Git commands aimed at a specific checkout.

    Inherited repository selectors are cleared and optional locks are disabled (so a
    read-only check such as ``git status`` cannot rewrite the checkout's index), then
    only the caller's explicit overrides are applied.
    """
    env = {k: v for k, v in os.environ.items() if k not in _GIT_SELECTORS}
    env["GIT_OPTIONAL_LOCKS"] = "0"
    env.update(overrides)
    return env


def verify_pin(chronos_root: Path) -> str:
    """HOLD unless ``chronos_root`` is the declared CHRONOS head with a clean tree. Returns the head."""
    root = Path(chronos_root)

    def git(*args):
        done = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, env=git_env())
        if done.returncode:
            raise EvidenceError(f"HOLD: {root} is not a git checkout of the declared CHRONOS pin")
        return done.stdout.strip()

    head = git("rev-parse", "HEAD")
    if head != CHRONOS_HEAD:
        raise EvidenceError(f"HOLD: CHRONOS tree is at {head[:12]}, declared pin is {CHRONOS_HEAD[:12]}")
    if git("status", "--porcelain", "--untracked-files=all"):
        raise EvidenceError("HOLD: CHRONOS tree has uncommitted or untracked changes")
    load_gate(root)  # the gate file digest too
    return head


def load_gate(chronos_root: Path):
    """The pinned CHRONOS field-provenance module; refuses any other file.

    The source is read exactly once: the digest is verified over that buffer and the
    same buffer is compiled and executed, so a file changed between hashing and
    loading cannot substitute different code for the verified bytes.
    """
    path = Path(chronos_root) / "engine" / "field_provenance.py"
    try:
        source = path.read_bytes()
    except OSError as error:
        raise EvidenceError(f"CHRONOS gate not found at {path}") from error
    digest = hashlib.sha256(source).hexdigest()
    if digest != GATE_SHA256:
        raise EvidenceError(f"CHRONOS gate digest {digest[:12]} is not the pinned {GATE_SHA256[:12]}")
    module = types.ModuleType("chronos_field_provenance")
    module.__file__ = str(path)  # keep path-relative resources resolving as before
    code = compile(source, str(path), "exec")
    exec(code, module.__dict__)
    return module


def _committed_blob(root: Path, rel: str, rev: str | None = None) -> bytes:
    """Bytes of ``rel`` as committed at ``rev`` (default: the declared pin; never the worktree file)."""
    done = subprocess.run(["git", "-C", str(root), "show", f"{rev or CHRONOS_HEAD}:{rel}"],
                          capture_output=True, env=git_env())
    if done.returncode:
        raise EvidenceError(f"HOLD: {rel} is not committed at the declared CHRONOS pin")
    return done.stdout


def register_snapshot(root: Path, register_rel: str, rev: str | None = None) -> tuple[Path, str]:
    """A private snapshot of the register bytes committed at the pin, plus their digest.

    The gate is handed the snapshot path, so neither a later worktree edit nor a swap
    between hashing and the gate's own read can change the bytes it verifies against.
    """
    snapshot = None
    try:
        data = _committed_blob(Path(root), register_rel, rev)
        with tempfile.NamedTemporaryFile("wb", suffix=".json", delete=False, prefix="chronos-register-") as fh:
            fh.write(data)
            snapshot = Path(fh.name)
        return snapshot, hashlib.sha256(data).hexdigest()
    except BaseException:
        if snapshot is not None:
            snapshot.unlink(missing_ok=True)
        raise




class PinnedGate:
    """The real verification path: the declared pin's own gate, its own tracked register and its own artifact root.

    No register or artifact path can be supplied. ``verify_pin`` has already shown the tree is the clean declared
    commit, so the register bytes are exactly the reviewed, committed ones; a substituted register cannot be passed in.
    """

    synthetic = False

    def __init__(self, chronos_root: Path):
        verify_pin(chronos_root)
        self.root = Path(chronos_root).resolve()
        self.module = load_gate(self.root)
        self.register_path = None
        register_path, self.artifact_root = self.module.REGISTER, self.module.ARTIFACT_ROOT
        if not (Path(register_path).resolve().is_relative_to(self.root)
                and Path(self.artifact_root).resolve().is_relative_to(self.root)):
            raise EvidenceError("HOLD: the gate does not use this tree's register and artifacts")
        # Verify against the register committed at the pin, not the worktree file: a
        # tracked-but-edited (or swapped-after-check) worktree copy must not become
        # the gate's input. The gate receives a private snapshot of the blob bytes.
        rel = Path(register_path).resolve().relative_to(self.root).as_posix()
        try:
            self.register_path, self.register_sha256 = register_snapshot(self.root, rel)
            if not Path(self.register_path).is_file():
                raise EvidenceError("HOLD: the temporary register snapshot was not created")
            self.head = CHRONOS_HEAD
        except BaseException:
            self.close()
            raise

    def findings(self, record: dict, market: str) -> list[str]:
        return self.module.evidence_findings(record, verified=True, market=market, register_path=self.register_path,
                                             artifact_root=self.artifact_root)

    def close(self) -> None:
        """Delete only this gate's own temporary register snapshot; safe to call twice."""
        path = getattr(self, "register_path", None)
        if path is None:
            return
        self.register_path = None
        Path(path).unlink(missing_ok=True)

    def __enter__(self) -> "PinnedGate":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()


class SyntheticGate:
    """TEST-ONLY: the pinned gate against a caller-supplied temporary register. Never authority for real data."""

    synthetic = True

    def __init__(self, chronos_root: Path, register_path: Path, artifact_root: Path):
        verify_pin(chronos_root)
        self.module = load_gate(chronos_root)
        self.register_path, self.artifact_root = Path(register_path), Path(artifact_root)
        if self.register_path.resolve() == Path(self.module.REGISTER).resolve():
            raise EvidenceError("the synthetic gate must not be given the real register")

    def findings(self, record: dict, market: str) -> list[str]:
        return self.module.evidence_findings(record, verified=True, market=market, register_path=self.register_path,
                                             artifact_root=self.artifact_root)
