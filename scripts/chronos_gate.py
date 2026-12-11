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




class RunningGate:
    """Runs the authoritative CHRONOS ``evidence_findings`` on a record; holds no verdict and no state."""

    def __init__(self, chronos_root: Path, register_path: Path, artifact_root: Path):
        self.module = load_gate(chronos_root)
        self.register_path, self.artifact_root = Path(register_path), Path(artifact_root)

    def findings(self, record: dict, market: str) -> list[str]:
        return self.module.evidence_findings(record, verified=True, market=market, register_path=self.register_path,
                                             artifact_root=self.artifact_root)
