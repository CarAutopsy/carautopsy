#!/usr/bin/env python3
"""Evidence artifacts and receipt proposals for the master (WO-1d, A3).

There is exactly one trust authority: the repository evidence register
(``accepted_fields``) read by ``engine/field_provenance.py`` of the pinned
CHRONOS tree. This module neither accepts nor verifies anything. It

* registers artifact bytes and their SHA-256 in the master,
* computes the claim fingerprint with the CHRONOS function, and
* writes **proposed** register entries for a reviewer other than the author.

The artifact folder is local and never committed; the register carries hashes.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import sqlite3
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_canonical_index as exporter  # noqa: E402
import index_db  # noqa: E402

# CHRONOS #354 head and the digest of the gate file this module was written against.
CHRONOS_HEAD = "edab39be54e2eb6d3b26ae64fddb82d298b1e362"
GATE_SHA256 = "334f430d56cc2b85e7d11fdcd5d2c85ebf381166878bdf08070e08b17c99dce8"
PROPOSAL_NOTICE = "PROPOSED receipts. Not accepted until a reviewer other than the author adds them to the register."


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


def _inside(root: Path, ref: str) -> Path:
    root = Path(root).resolve()
    path = (root / ref).resolve()
    if root not in path.parents or not path.is_file():
        raise EvidenceError(f"artifact {ref!r} is not a file inside the artifact root")
    return path


def register_artifact(conn, artifact_root: Path, artifact_ref: str, *, edition: str, captured_utc: str,
                      source_url: str | None = None, rights_status: str = "unknown", local_only: bool = True,
                      note: str | None = None) -> str:
    """Record an artifact's hash. Rights default to ``unknown`` and ``local_only``; nothing here makes data public."""
    digest = hashlib.sha256(_inside(artifact_root, artifact_ref).read_bytes()).hexdigest()
    conn.execute("INSERT INTO evidence_artifacts (artifact_ref, sha256, edition, source_url, rights_status,"
                 " local_only, captured_utc, note) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                 (artifact_ref, digest, edition, source_url, rights_status, int(local_only), captured_utc, note))
    return digest


def bind_field(conn, gate, *, ca_id: str, market: str, field_path: str, value, identity: dict, artifact_ref: str,
               locator: str, measurement_basis: str, receipt_id: str, status: str = "approximate",
               confidence: str = "estimated", source_url: str | None = None, source_date: str | None = None,
               source_licence: str | None = None, limitation: str | None = None):
    """Store one selected, bound assertion; return its proposed register entry.

    Rights and ``local_only`` are inherited from the artifact; the caller cannot widen them.

    ``value`` must be the number the exported record will carry (int or float as
    exported), because the claim fingerprint is type-sensitive.
    """
    artifact = conn.execute("SELECT sha256, edition, rights_status, local_only FROM evidence_artifacts"
                            " WHERE artifact_ref = ?",
                            (artifact_ref,)).fetchone()
    if artifact is None:
        raise EvidenceError(f"artifact {artifact_ref!r} is not registered")
    binding = {"artifact_ref": artifact_ref, "artifact_sha256": artifact["sha256"], "edition": artifact["edition"],
               "locator": locator, "variant_id": ca_id, "identity_sha256": gate.canonical_fingerprint(identity),
               "market": market, "measurement_basis": measurement_basis, "acceptance_receipt": receipt_id}
    conn.execute(
        "INSERT INTO source_assertions (ca_id, field_name, value_text, market, status, confidence, source_url,"
        " source_date, limitation, rights_status, source_licence, local_only, artifact_ref, artifact_sha256, edition,"
        " locator, identity_sha256, measurement_basis, acceptance_receipt, is_selected)"
        " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,1)",
        (ca_id, field_path, json.dumps(value), market, status, confidence, source_url, source_date, limitation,
         artifact["rights_status"], source_licence, artifact["local_only"], artifact_ref, artifact["sha256"], artifact["edition"], locator,
         binding["identity_sha256"], measurement_basis, receipt_id))
    return {receipt_id: {"claim_sha256": gate._fingerprint(field_path, value, binding), "dependency_ids": []}}


def identity_of(master: Path, ca_id: str, *, mode: str = "internal", local: bool = True) -> dict:
    """The exact ``identity`` object a record will carry (what ``identity_sha256`` fingerprints)."""
    conn = index_db.connect(master, readonly=True)
    try:
        row = conn.execute("SELECT * FROM vehicle_config WHERE ca_id = ?", (ca_id,)).fetchone()
        return exporter._identity_block(conn, row, mode, local)
    finally:
        conn.close()


def write_proposal(path: Path, entries: dict) -> Path:
    path = Path(path)
    path.write_text(json.dumps({"notice": PROPOSAL_NOTICE, "accepted_fields": entries}, indent=2, sort_keys=True)
                    + "\n", encoding="utf-8")
    return path


def register_with(base_register: Path, entries: dict, target: Path, *, synthetic_pad: bool = False) -> Path:
    """Copy the repository register to ``target`` plus the given entries (for a throwaway tree only).

    At the pinned head the repository register is itself incomplete (a retraction lists more source ids than
    artifact hashes), so the CHRONOS gate refuses every verified claim. ``synthetic_pad`` pads those hash lists
    with SYNTHETIC digests in the copy, for a labelled synthetic control only. It is never applied to real
    evidence and never written back to the repository.
    """
    base_register, target = Path(base_register).resolve(), Path(target).resolve()
    if target == base_register or target.is_relative_to(base_register.parents[2]):
        raise EvidenceError("refusing to write a register inside the repository tree")
    if synthetic_pad and not all(str(key).startswith(("synthetic-", "test-")) for key in entries):
        raise EvidenceError("padding is for synthetic receipts only")
    register = json.loads(base_register.read_text(encoding="utf-8"))
    if synthetic_pad:
        for status in ("retracted", "held"):
            for entry in register[status]:
                while len(entry["artifact_sha256"]) < len(entry["source_ids"]):
                    n = len(entry["artifact_sha256"])
                    entry["artifact_sha256"].append(hashlib.sha256(f"synthetic-pad:{status}:{n}".encode()).hexdigest())
    clash = set(register["accepted_fields"]) & set(entries)
    if clash:
        raise EvidenceError(f"receipt ids already in the register: {sorted(clash)}")
    register["accepted_fields"] = {**register["accepted_fields"], **entries}
    Path(target).write_text(json.dumps(register, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return Path(target)


def issue_verdict(gate, master: Path, ca_id: str, market: str, *, chronos_root: Path, register_path: Path,
                  artifact_root: Path, as_of, mode: str = "public", local: bool = False) -> dict:
    """Run the CHRONOS gate on the record the exporter builds now and report what it said.

    The verdict records the gate's findings and the fingerprints it applies to. It carries no authority:
    ``build_canonical_index.verdict_applies`` recomputes every binding, so a stale or foreign verdict is ignored.
    """
    conn = index_db.connect(master, readonly=True)
    try:
        row = conn.execute("SELECT * FROM vehicle_config WHERE ca_id = ?", (ca_id,)).fetchone()
        record, reason = exporter._engine_record(conn, row, market, mode, local, as_of)
        snapshots = sorted(r[0] for r in conn.execute(
            "SELECT DISTINCT snapshot_sha256 FROM snapshot_refs WHERE ca_id = ? AND mapping_status = 'accepted'",
            (ca_id,)))
    finally:
        conn.close()
    if record is None:
        raise EvidenceError(f"no record to verify: {reason}")
    findings = gate_findings(gate, record, market, register_path, artifact_root)
    return {"kind": "chronos_gate_verdict", "ca_id": ca_id, "market": market, "mode": mode,
            "record_sha256": exporter.record_digest(record), "findings": findings,
            "register_sha256": exporter._file_sha256(register_path),
            "gate_sha256": exporter._file_sha256(Path(chronos_root) / "engine" / "field_provenance.py"),
            "chronos_head": CHRONOS_HEAD, "artifact_sha256": exporter.record_artifacts(record),
            "snapshot_sha256": snapshots}


def gate_findings(gate, record: dict, market: str, register_path: Path, artifact_root: Path) -> list[str]:
    """The CHRONOS verdict for a record claiming verified use. ``[]`` means accepted."""
    return gate.evidence_findings(record, verified=True, market=market, register_path=Path(register_path),
                                  artifact_root=Path(artifact_root))
