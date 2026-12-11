"""The one door to the CHRONOS evidence authority: the pinned gate, loaded only from a clean declared pin (WO-1d).

No verification logic lives here or anywhere else in the master; this module only refuses any tree or gate file
that is not the declared one and hands back the CHRONOS module itself.
"""
from __future__ import annotations

import hashlib
import importlib.util
import subprocess
from pathlib import Path

# CHRONOS #354 head and the digest of the gate file this module was written against.
CHRONOS_HEAD = "edab39be54e2eb6d3b26ae64fddb82d298b1e362"
GATE_SHA256 = "334f430d56cc2b85e7d11fdcd5d2c85ebf381166878bdf08070e08b17c99dce8"


class EvidenceError(RuntimeError):
    pass


def verify_pin(chronos_root: Path) -> str:
    """HOLD unless ``chronos_root`` is the declared CHRONOS head with a clean tree. Returns the head."""
    root = Path(chronos_root)

    def git(*args):
        done = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)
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
    """The pinned CHRONOS field-provenance module; refuses any other file."""
    path = Path(chronos_root) / "engine" / "field_provenance.py"
    try:
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError as error:
        raise EvidenceError(f"CHRONOS gate not found at {path}") from error
    if digest != GATE_SHA256:
        raise EvidenceError(f"CHRONOS gate digest {digest[:12]} is not the pinned {GATE_SHA256[:12]}")
    spec = importlib.util.spec_from_file_location("chronos_field_provenance", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module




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
        self.register_path, self.artifact_root = self.module.REGISTER, self.module.ARTIFACT_ROOT
        if not (Path(self.register_path).resolve().is_relative_to(self.root)
                and Path(self.artifact_root).resolve().is_relative_to(self.root)):
            raise EvidenceError("HOLD: the gate does not use this tree's register and artifacts")
        tracked = subprocess.run(["git", "-C", str(self.root), "ls-files", "--error-unmatch",
                                  str(Path(self.register_path).resolve().relative_to(self.root))],
                                 capture_output=True).returncode == 0
        if not tracked:
            raise EvidenceError("HOLD: the register is not a tracked file of the pin")
        self.register_sha256 = hashlib.sha256(Path(self.register_path).read_bytes()).hexdigest()
        self.head = CHRONOS_HEAD

    def findings(self, record: dict, market: str) -> list[str]:
        return self.module.evidence_findings(record, verified=True, market=market, register_path=self.register_path,
                                             artifact_root=self.artifact_root)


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
