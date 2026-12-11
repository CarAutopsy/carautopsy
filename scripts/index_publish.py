#!/usr/bin/env python3
"""Export generations with one atomic switch (#357, M4).

``<out>/generations/<digest>/`` holds a complete export and ``<out>/CURRENT``
names the active one. The pointer is renamed into place only after the new
generation is on disk, so an interrupted run leaves the previous one active.
Older generations are removed after the switch (withdrawn files must not stay).
Readers use ``load`` and get either a verified generation or an error.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import index_db  # noqa: E402

POINTER = "CURRENT"
MANIFEST = "manifest.json"


def _encode(value) -> bytes:
    return (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def publish(out_dir: Path, files: dict[str, bytes], manifest: dict) -> Path:
    out_dir = Path(out_dir).resolve()
    if out_dir.exists() and any(out_dir.iterdir()) and not (
            (out_dir / POINTER).is_file() or (out_dir / "generations").is_dir()):
        raise ValueError("refusing to publish into a directory that is not an export")
    manifest = {**manifest, "files": {name: hashlib.sha256(data).hexdigest() for name, data in sorted(files.items())}}
    body = _encode(manifest)
    name = hashlib.sha256(body).hexdigest()[:32]
    generations = out_dir / "generations"
    generations.mkdir(parents=True, exist_ok=True)
    lock = index_db._lock(out_dir, "publish", exclusive=True)
    try:
        target = generations / name
        if not _intact(target):
            staging = Path(tempfile.mkdtemp(prefix=".new-", dir=generations))
            for relative, data in {**files, MANIFEST: body}.items():
                path = staging / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
                index_db._fsync(path)
            if target.exists():
                shutil.rmtree(target)  # damaged copy of this same generation
            index_db._replace(staging, target)
        index_db._write_text(out_dir / POINTER, name + "\n")
        for old in generations.iterdir():
            if old.name != name:
                shutil.rmtree(old, ignore_errors=True)
        return target
    finally:
        lock.close()


def _intact(directory: Path) -> bool:
    try:
        manifest = json.loads((directory / MANIFEST).read_bytes())
        present = {p.relative_to(directory).as_posix() for p in directory.rglob("*") if p.is_file()}
        return present == {*manifest["files"], MANIFEST} and all(
            hashlib.sha256((directory / name).read_bytes()).hexdigest() == digest
            for name, digest in manifest["files"].items())
    except (OSError, ValueError, KeyError, TypeError):
        return False


def load(out_dir: Path) -> Path:
    """Directory of the active generation, verified; raises if there is none."""
    out_dir = Path(out_dir)
    try:
        name = (out_dir / POINTER).read_text(encoding="utf-8").strip()
    except OSError as error:
        raise ValueError("no active export generation") from error
    directory = out_dir / "generations" / name
    if len(name) != 32 or set(name) - set("0123456789abcdef") or not _intact(directory):
        raise ValueError("active export generation is damaged")
    return directory
