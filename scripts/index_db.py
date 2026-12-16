#!/usr/bin/env python3
"""Persistent canonical master: connections, migrations, permanent identity, isolation & recovery (#357, R-IDENTITY-002).

This module and the migrations it applies are the only writers of the canonical
master. The research inventory is never opened here.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from datetime import date, datetime, timezone
import getpass
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import socket
import sqlite3
import stat
import subprocess
import sys
import time
from typing import Callable

ROOT = Path(__file__).resolve().parents[1]
PRODUCTION_DIR = (ROOT / "data" / "master").resolve()
INVENTORY_DIR = (ROOT / "data" / "inventory").resolve()
MASTER = PRODUCTION_DIR / "carautopsy_master.sqlite3"
BASELINE = ROOT / "db" / "carautopsy_index_v2.sql"
MIGRATIONS = ROOT / "db" / "migrations"

DESIGNATED_PRODUCTION_ISSUER = "architekt-vm-01"
ACTIVE_ISSUANCE_ORIGINS = ("minted", "backfill", "grandfathered_active")
RESERVED_OR_RETIRED_CONFIG_ORIGINS = ("retired_historical", "reserved_legacy_do_not_reuse")
ALLOWED_ORIGINS = {
    "minted": "confirmed_issued",
    "backfill": "confirmed_issued",
    "grandfathered_active": "confirmed_issued",
    "retired_historical": "confirmed_issued",
    "reserved_legacy_do_not_reuse": "calculated_unissued_legacy_hash",
    "reserved_shadow_leaked": "leaked_shadow_ephemeral",
    "burned": "burned_gap",
}


class MasterError(RuntimeError):
    """The operation was refused; the master is unchanged."""


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _guard(path: Path) -> Path:
    path = Path(path).resolve()
    if path.name == "carautopsy.db" or INVENTORY_DIR in path.parents or path == INVENTORY_DIR:
        raise MasterError(f"refusing to treat a research inventory path as the master: {path}")
    return path


def _is_in_production_dir(path: Path) -> bool:
    resolved = Path(path).resolve()
    return resolved == PRODUCTION_DIR or PRODUCTION_DIR in resolved.parents


def _guard_shadow(path: Path) -> Path:
    path = _guard(path)
    if _is_in_production_dir(path) or path.name == "carautopsy_master.sqlite3":
        raise MasterError(f"refusing shadow operation on production master path: {path}")
    if _authority_file(path).exists() or _hwm_log(path).exists() or _bindings_log(path).exists():
        raise MasterError(f"refusing shadow operation on path with production sidecars: {path}")
    return path


# ------------------------------------------------------------------ locking
# SQLite's own file locks, on two empty sidecar databases, work on Linux and
# Windows alike. "ops" serialises migrate, mint, rename, backup and restore.
# "use" is held shared by every open master connection and exclusively by migrate,
# restore, and shadow setup. Code that opens the file without this module is not covered.
LOCK_TIMEOUT = 5.0


def _lock(path: Path, name: str, *, exclusive: bool, timeout: float | None = None) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    effective_timeout = LOCK_TIMEOUT if timeout is None else timeout
    handle = sqlite3.connect(f"{path}.{name}.lock", isolation_level=None, timeout=effective_timeout)
    try:
        handle.execute("BEGIN EXCLUSIVE" if exclusive else "BEGIN")
        handle.execute("SELECT COUNT(*) FROM sqlite_master").fetchone()
    except sqlite3.OperationalError as error:
        handle.close()
        raise MasterError(f"the master is in use ({name} lock): {error}") from error
    return handle


@contextmanager
def _locked(path: Path, *, replacing: bool):
    ops = _lock(path, "ops", exclusive=True)
    try:
        use = _lock(path, "use", exclusive=replacing)
        try:
            yield
        finally:
            use.close()
    finally:
        ops.close()


class _Connection(sqlite3.Connection):
    use_lock: sqlite3.Connection | None = None

    def close(self) -> None:
        super().close()
        if self.use_lock is not None:
            self.use_lock.close()
            self.use_lock = None


def connect(path: Path = MASTER, *, readonly: bool = False) -> sqlite3.Connection:
    """The one way to open a master: foreign keys on.

    recursive_triggers stays off: the frozen v2.0 touch trigger would recurse.
    REPLACE is blocked by BEFORE INSERT guards in the v2.1 migration instead.
    """
    path = _guard(path)
    use = _lock(path, "use", exclusive=False)
    try:
        conn = _open(path, readonly=readonly)
    except BaseException:
        use.close()
        raise
    conn.use_lock = use
    return conn


def _open(path: Path, *, readonly: bool = False) -> _Connection:
    """Open without taking the use lock; callers hold it already."""
    if readonly:
        conn = sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True, isolation_level=None, factory=_Connection)
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(path), isolation_level=None, timeout=30, factory=_Connection)
    try:
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        if not readonly:
            conn.execute("PRAGMA synchronous = FULL")
    except BaseException:
        conn.close()  # an open handle would block replacing the file on Windows
        raise
    return conn


@contextmanager
def transaction(conn: sqlite3.Connection):
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield conn
        conn.execute("COMMIT")
    except BaseException:
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        raise


# ------------------------------------------------------------------ authority
def _authority_file(path: Path) -> Path:
    return Path(path).resolve().with_name(Path(path).resolve().name + ".issuer_authority.json")


def os_machine_id_sha256() -> str:
    """Return SHA-256 hex digest of the OS machine identity (raw secret never stored or logged)."""
    for candidate in (Path("/etc/machine-id"), Path("/var/lib/dbus/machine-id")):
        if candidate.is_file():
            try:
                raw = candidate.read_text(encoding="utf-8").strip()
            except OSError:
                raw = ""
            if raw:
                return hashlib.sha256(raw.encode("utf-8")).hexdigest()
    system = platform.system()
    if system == "Darwin":
        try:
            out = subprocess.check_output(
                ["ioreg", "-rd1", "-c", "IOPlatformExpertDevice"],
                text=True,
                stderr=subprocess.DEVNULL,
            )
            for line in out.splitlines():
                if "IOPlatformUUID" in line and "=" in line:
                    raw = line.split("=", 1)[1].strip().strip('"')
                    if raw:
                        return hashlib.sha256(raw.encode("utf-8")).hexdigest()
        except Exception:
            pass
    elif system == "Windows":
        try:
            import winreg  # type: ignore

            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Cryptography") as key:
                raw, _ = winreg.QueryValueEx(key, "MachineGuid")
                if str(raw).strip():
                    return hashlib.sha256(str(raw).strip().encode("utf-8")).hexdigest()
        except Exception:
            pass
    raise MasterError("OS machine identity is unavailable; fail-closed issuer check")


def _write_restricted_json(path: Path, payload: dict) -> None:
    if path.is_symlink():
        raise MasterError(f"refusing symlinked authority file: {path}")
    temporary = path.with_name(path.name + ".tmp")
    if temporary.is_symlink():
        temporary.unlink()
    temporary.unlink(missing_ok=True)
    data = (json.dumps(payload, sort_keys=True, indent=2) + "\n").encode("utf-8")
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    fd = os.open(str(temporary), flags, 0o600)
    try:
        if os.name == "posix":
            os.fchmod(fd, 0o600)
        os.write(fd, data)
        os.fsync(fd)
    finally:
        os.close(fd)
    _replace(temporary, path)
    if os.name == "posix":
        os.chmod(path, 0o600)
    _fsync(path.parent)


def provision_issuer_authority(
    path: Path = MASTER,
    *,
    scope: str = "isolated_test",
    designated_host: str | None = None,
) -> Path:
    """Create the restricted ``0600`` host/machine/UID/path issuer authority file.

    ``scope='production'`` succeeds only on ``architekt-vm-01`` outside pull-request
    contexts. Paths under ``data/master/`` refuse ``scope='isolated_test'``.
    """
    path = _guard(path)
    if scope not in ("production", "isolated_test"):
        raise MasterError(f"invalid issuer authority scope: {scope!r}")
    if _is_in_production_dir(path) and scope != "production":
        raise MasterError("production master directory requires scope='production' authority")
    if path.exists():
        conn = _open(path, readonly=True)
        try:
            if master_mode(conn) == "shadow":
                raise MasterError("refusing issuer authority on a shadow database")
        finally:
            conn.close()

    live_host = socket.gethostname()
    if scope == "production":
        target_host = designated_host or DESIGNATED_PRODUCTION_ISSUER
        if target_host != DESIGNATED_PRODUCTION_ISSUER:
            raise MasterError(
                f"production authority requires designated_host={DESIGNATED_PRODUCTION_ISSUER!r}, got {target_host!r}"
            )
        if live_host != DESIGNATED_PRODUCTION_ISSUER:
            raise MasterError(
                f"refusing to provision production issuer authority on non-designated host {live_host!r}"
            )
        if os.environ.get("GITHUB_EVENT_NAME") == "pull_request":
            raise MasterError("refusing production issuer authority inside pull request execution")
    else:
        target_host = designated_host or live_host
        if target_host != live_host:
            raise MasterError(
                f"refusing to provision isolated_test authority for foreign host {target_host!r} on {live_host!r}"
            )

    auth_path = _authority_file(path)
    payload = {
        "schema_version": 1,
        "issuer_role": "primary",
        "policy_scope": scope,
        "designated_host": target_host,
        "machine_id_sha256": os_machine_id_sha256(),
        "authorized_uid": os.getuid() if hasattr(os, "getuid") else None,
        "authorized_user": getpass.getuser(),
        "master_path_realpath": str(path),
        "created_utc": _utc_now(),
    }
    _write_restricted_json(auth_path, payload)
    return auth_path


def verify_issuer_authority(path: Path = MASTER) -> dict:
    """Fail-closed verification of issuer host, OS machine ID, permissions, UID, user & path."""
    path = _guard(path)
    auth_path = _authority_file(path)
    try:
        st = os.lstat(auth_path)
    except FileNotFoundError as error:
        raise MasterError(f"issuer authority file is missing; issuance refused: {auth_path.name}") from error
    if stat.S_ISLNK(st.st_mode) or not stat.S_ISREG(st.st_mode):
        raise MasterError("issuer authority must be a regular non-symlink file")
    if os.name == "posix":
        if st.st_mode & 0o077 != 0:
            raise MasterError(
                f"issuer authority permissions {oct(stat.S_IMODE(st.st_mode))} are too permissive; require 0600"
            )
        if st.st_uid != os.getuid():
            raise MasterError("issuer authority file is not owned by the current OS user")

    try:
        data = json.loads(auth_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise MasterError(f"issuer authority file is unreadable or corrupt: {error}") from error
    if not isinstance(data, dict):
        raise MasterError("issuer authority payload must be a JSON object")
    if data.get("schema_version") != 1 or data.get("issuer_role") != "primary":
        raise MasterError("invalid issuer authority schema or role")
    scope = data.get("policy_scope")
    if scope not in ("production", "isolated_test"):
        raise MasterError(f"invalid issuer authority policy_scope: {scope!r}")
    if data.get("master_path_realpath") != str(path):
        raise MasterError("issuer authority master_path_realpath mismatch; copied authority refused")

    live_host = socket.gethostname()
    if data.get("designated_host") != live_host:
        raise MasterError(
            f"unauthorized host {live_host!r}; designated issuer is {data.get('designated_host')!r}"
        )
    if data.get("machine_id_sha256") != os_machine_id_sha256():
        raise MasterError("OS machine identity mismatch; unauthorized host clone refused")
    expected_uid = os.getuid() if hasattr(os, "getuid") else None
    if data.get("authorized_uid") != expected_uid:
        raise MasterError("OS user UID does not match issuer authority")
    if data.get("authorized_user") != getpass.getuser():
        raise MasterError("OS username does not match issuer authority")

    if _is_in_production_dir(path) or scope == "production":
        if scope != "production":
            raise MasterError("production master directory requires policy_scope='production'")
        if data.get("designated_host") != DESIGNATED_PRODUCTION_ISSUER or live_host != DESIGNATED_PRODUCTION_ISSUER:
            raise MasterError(
                f"production issuance restricted to {DESIGNATED_PRODUCTION_ISSUER!r}; got {live_host!r}"
            )
        if os.environ.get("GITHUB_EVENT_NAME") == "pull_request":
            raise MasterError("production issuance prohibited in pull request CI environment")
    return data


# ------------------------------------------------------------------ schema helpers
def _migration_files() -> list[tuple[int, Path]]:
    return [(1, BASELINE)] + sorted((int(p.name.split("_")[0]), p) for p in MIGRATIONS.glob("[0-9]*_*.sql"))


def checksum(path: Path) -> str:
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def _statements(script: str):
    buffer = ""
    for line in script.splitlines(keepends=True):
        if not buffer and (not line.strip() or line.lstrip().startswith("--")):
            continue
        buffer += line
        if sqlite3.complete_statement(buffer):
            # The frozen v2.0 file sets connection PRAGMAs; connect() owns those.
            if not buffer.lstrip().upper().startswith("PRAGMA"):
                yield buffer
            buffer = ""
    if buffer.strip():
        raise MasterError("migration ends inside a statement")


def _verify(conn: sqlite3.Connection) -> None:
    if [row[0] for row in conn.execute("PRAGMA integrity_check")] != ["ok"]:
        raise MasterError("integrity_check failed")
    if conn.execute("PRAGMA foreign_key_check").fetchall():
        raise MasterError("foreign_key_check failed")


def _objects(conn) -> dict:
    return {(row[0], row[1]): " ".join(row[2].split()) for row in conn.execute(
        "SELECT type, name, sql FROM sqlite_master WHERE sql IS NOT NULL AND name NOT LIKE 'sqlite_%'")}


def _require_frozen_v2(conn: sqlite3.Connection) -> None:
    """A pre-existing database must hold exactly the frozen v2.0 objects."""
    reference = sqlite3.connect(":memory:")
    try:
        for statement in _statements(BASELINE.read_text(encoding="utf-8")):
            reference.execute(statement)
        expected = _objects(reference)
    finally:
        reference.close()
    if _objects(conn) != expected:
        raise MasterError("existing database does not match the frozen v2.0 schema")


def _invalid_legacy_dates(conn: sqlite3.Connection) -> int:
    return conn.execute(
        "SELECT (SELECT COUNT(*) FROM vehicle_config WHERE date(prod_from || '-01') IS NULL"
        "          OR (prod_to IS NOT NULL AND date(prod_to || '-01') IS NULL))"
        "     + (SELECT COUNT(*) FROM market_offer WHERE date(valid_from) IS NOT valid_from"
        "          OR (valid_to IS NOT NULL AND date(valid_to) IS NOT valid_to))").fetchone()[0]


def _row_counts(conn: sqlite3.Connection) -> dict:
    names = [row[0] for row in conn.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'")]
    return {name: conn.execute(f'SELECT COUNT(*) FROM "{name}"').fetchone()[0] for name in names}


def _verify_backup(manifest: Path, live: sqlite3.Connection) -> None:
    """Before a migration: the backup must be the file it claims and hold every row."""
    info = json.loads(manifest.read_text(encoding="utf-8"))
    source = manifest.parent / info["database"]
    if _sha256(source) != info["sha256"]:
        raise MasterError("pre-migration backup digest mismatch")
    copy = _open(source.resolve(), readonly=True)
    try:
        _verify(copy)
        if _row_counts(copy) != _row_counts(live):
            raise MasterError("pre-migration backup does not hold every row")
    finally:
        copy.close()


def _applied(conn: sqlite3.Connection) -> dict[int, str]:
    if not conn.execute("SELECT 1 FROM sqlite_master WHERE name = 'schema_migrations'").fetchone():
        return {}
    return dict(conn.execute("SELECT version, sha256 FROM schema_migrations").fetchall())


def _check_applied(applied: dict[int, str]) -> None:
    files = dict(_migration_files())
    for version, digest in applied.items():
        if version not in files or checksum(files[version]) != digest:
            raise MasterError(f"applied migration {version} does not match its file")


def _table_columns(conn: sqlite3.Connection, table: str) -> set[str]:
    return {row[1] for row in conn.execute(f'PRAGMA table_info("{table}")').fetchall()}


def _has_fingerprint_schema(conn: sqlite3.Connection) -> bool:
    return ("issuance_class" in _table_columns(conn, "ca_issuance")
            and bool(conn.execute("SELECT 1 FROM sqlite_master WHERE name = 'ca_identity_bindings'").fetchone()))


def master_mode(conn: sqlite3.Connection) -> str:
    if not conn.execute("SELECT 1 FROM sqlite_master WHERE name = 'fingerprint_meta'").fetchone():
        return "production"
    row = conn.execute("SELECT value FROM fingerprint_meta WHERE key = 'master_mode'").fetchone()
    return row[0] if row else "production"


def _assert_production_master(conn: sqlite3.Connection) -> None:
    if master_mode(conn) == "shadow":
        raise MasterError("shadow database cannot be used for permanent production operations")


def _issuance_halt_reason(conn: sqlite3.Connection) -> str | None:
    if not conn.execute("SELECT 1 FROM sqlite_master WHERE name = 'fingerprint_meta'").fetchone():
        return None
    row = conn.execute("SELECT value FROM fingerprint_meta WHERE key = 'issuance_halted'").fetchone()
    return row[0] if row and row[0] else None


def migrate(path: Path = MASTER) -> list[int]:
    """Apply pending migrations, one verified IMMEDIATE transaction each.

    A database that already holds data is backed up first. Rollback after a
    committed migration is restoring that backup; there are no down-migrations.
    """
    path = _guard(path)
    with _locked(path, replacing=True):
        return _migrate(path)


def _migrate(path: Path) -> list[int]:
    existed = path.exists() and path.stat().st_size > 0
    conn = _open(path)
    done: list[int] = []
    try:
        _assert_production_master(conn)
        applied = _applied(conn)
        _check_applied(applied)
        legacy = bool(conn.execute("SELECT 1 FROM sqlite_master WHERE name = 'vehicle_config'").fetchone())
        if existed and not legacy:
            if conn.execute("SELECT 1 FROM sqlite_master").fetchone():
                raise MasterError("existing database is not a CarAutopsy index")
        pending = [item for item in _migration_files() if item[0] not in applied]
        if legacy and not applied:
            _require_frozen_v2(conn)
        issuing = conn.execute("SELECT 1 FROM sqlite_master WHERE name = 'ca_issuance'").fetchone()
        if issuing and not _hwm_log(path).exists():
            raise MasterError("issuance log is missing; restore it or use restore with minimum_high_water")
        if pending and legacy:
            _verify_backup(_backup(path, path.parent / "backups"), conn)
        conn.execute("PRAGMA journal_mode = WAL")
        for version, file in pending:
            script = file.read_text(encoding="utf-8")
            # A table rebuild needs foreign keys off, which only works outside a
            # transaction; _verify checks them before the commit.
            if script.startswith("-- carautopsy:rebuild"):
                conn.execute("PRAGMA foreign_keys = OFF")
            with transaction(conn):
                if version in _applied(conn):
                    continue
                conn.execute("CREATE TABLE IF NOT EXISTS schema_migrations (version INTEGER PRIMARY KEY,"
                             " name TEXT NOT NULL, sha256 TEXT NOT NULL,"
                             " applied_utc TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')))")
                if not (version == 1 and legacy):
                    for statement in _statements(script):
                        conn.execute(statement)
                if version == 2 and _invalid_legacy_dates(conn):
                    raise MasterError("existing rows hold invalid calendar dates; fix them before migrating")
                _verify(conn)
                conn.execute("INSERT INTO schema_migrations (version, name, sha256) VALUES (?, ?, ?)",
                             (version, file.name, checksum(file)))
            conn.execute("PRAGMA foreign_keys = ON")
            done.append(version)
        if 2 in done:  # issuance starts with this migration
            _log_high_water(path, max(high_water(conn), _logged_high_water(path)))
    finally:
        conn.close()
    return done


# ------------------------------------------------------------------ shadow isolation
def init_shadow(path: Path) -> Path:
    """Create a strictly isolated shadow database whose IDs may only be ``ca.tmp.<12-dec>``.

    Shadow builds never create or access production ``.issuance``, ``.bindings.jsonl``,
    or ``.issuer_authority.json`` files, and database CHECK constraints prevent permanent
    identifiers from ever entering a shadow master.
    """
    path = _guard_shadow(path)
    with _locked(path, replacing=True):
        if path.exists() and path.stat().st_size > 0:
            raise MasterError(f"refusing init_shadow over non-empty file: {path}")
        conn = _open(path)
        try:
            conn.execute("PRAGMA journal_mode = WAL")
            for version, file in _migration_files():
                script = file.read_text(encoding="utf-8")
                if script.startswith("-- carautopsy:rebuild"):
                    conn.execute("PRAGMA foreign_keys = OFF")
                with transaction(conn):
                    conn.execute("CREATE TABLE IF NOT EXISTS schema_migrations (version INTEGER PRIMARY KEY,"
                                 " name TEXT NOT NULL, sha256 TEXT NOT NULL,"
                                 " applied_utc TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')))")
                    for statement in _statements(script):
                        conn.execute(statement)
                    _verify(conn)
                    conn.execute("INSERT INTO schema_migrations (version, name, sha256) VALUES (?, ?, ?)",
                                 (version, file.name, checksum(file)))
                conn.execute("PRAGMA foreign_keys = ON")

            conn.execute("PRAGMA foreign_keys = OFF")
            with transaction(conn):
                conn.execute("INSERT OR REPLACE INTO fingerprint_meta (key, value) VALUES ('master_mode', 'shadow')")
                conn.execute("DROP TRIGGER IF EXISTS trg_vc_issued")
                conn.execute("DROP TRIGGER IF EXISTS trg_vc_no_tmp_u")
                conn.execute("DROP TABLE ca_identity_bindings")
                conn.execute("DROP TABLE ca_issuance")
                conn.execute(
                    "CREATE TABLE ca_issuance ("
                    "  seq INTEGER PRIMARY KEY CHECK (seq > 0),"
                    "  ca_id TEXT NOT NULL UNIQUE"
                    "    CHECK (ca_id GLOB 'ca.tmp.[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]'"
                    "           AND ca_id = lower(ca_id)),"
                    "  origin TEXT NOT NULL CHECK (origin IN ('ephemeral','burned')),"
                    "  issued_utc TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))"
                    ")"
                )
                conn.execute(
                    "CREATE TRIGGER trg_iss_replace BEFORE INSERT ON ca_issuance"
                    " WHEN EXISTS (SELECT 1 FROM ca_issuance WHERE seq = NEW.seq OR ca_id = NEW.ca_id)"
                    " BEGIN SELECT RAISE(ABORT, 'ca_issuance is append-only'); END;"
                )
                conn.execute(
                    "CREATE TRIGGER trg_iss_update BEFORE UPDATE ON ca_issuance"
                    " BEGIN SELECT RAISE(ABORT, 'ca_issuance is append-only'); END;"
                )
                conn.execute(
                    "CREATE TRIGGER trg_iss_delete BEFORE DELETE ON ca_issuance"
                    " BEGIN SELECT RAISE(ABORT, 'ca_issuance is append-only'); END;"
                )
                conn.execute(
                    "CREATE TRIGGER trg_vc_issued BEFORE INSERT ON vehicle_config"
                    " WHEN NEW.ca_id NOT GLOB 'ca.tmp.[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]'"
                    "   OR NOT EXISTS (SELECT 1 FROM ca_issuance WHERE ca_id = NEW.ca_id AND origin = 'ephemeral')"
                    " BEGIN SELECT RAISE(ABORT, 'shadow database accepts only minted ca.tmp.* ephemeral ids'); END;"
                )
                conn.execute(
                    "CREATE TRIGGER trg_vc_shadow_only_u BEFORE UPDATE OF ca_id ON vehicle_config"
                    " WHEN NEW.ca_id NOT GLOB 'ca.tmp.[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]'"
                    " BEGIN SELECT RAISE(ABORT, 'shadow database allows only ca.tmp.* ephemeral ids'); END;"
                )
                _verify(conn)
            conn.execute("PRAGMA foreign_keys = ON")
        finally:
            conn.close()
    return path


def mint_ephemeral(path: Path) -> str:
    """Issue one temporary ``ca.tmp.<12-dec>`` identifier inside a shadow database."""
    path = _guard_shadow(path)
    with _locked(path, replacing=False):
        conn = _open(path)
        try:
            if master_mode(conn) != "shadow":
                raise MasterError("mint_ephemeral requires a master_mode='shadow' database")
            with transaction(conn):
                seq = high_water(conn) + 1
                ca_id = f"ca.tmp.{seq:012d}"
                conn.execute("INSERT INTO ca_issuance (seq, ca_id, origin) VALUES (?, ?, 'ephemeral')",
                             (seq, ca_id))
            return ca_id
        finally:
            conn.close()


# ------------------------------------------------------------------ sidecar logs & identity
def _hwm_log(path: Path) -> Path:
    return path.with_name(path.name + ".issuance")


def _bindings_log(path: Path) -> Path:
    return path.with_name(path.name + ".bindings.jsonl")


def _logged_high_water(path: Path, *, tolerate_corrupt: bool = False) -> int:
    """Highest sequence ever reserved, from the append-only sidecar log."""
    log = _hwm_log(path)
    if not log.exists():
        return 0
    # An unterminated last line is a torn write whose row never committed.
    lines = log.read_bytes().split(b"\n")[:-1]
    if not tolerate_corrupt and not all(line.isdigit() for line in lines):
        raise MasterError("issuance log is corrupt; restore with minimum_high_water")
    return max((int(line) for line in lines if line.isdigit()), default=0)


def _log_high_water(path: Path, seq: int) -> None:
    with open(_hwm_log(path), "a+b") as handle:
        handle.seek(0, os.SEEK_END)
        if handle.tell():
            handle.seek(-1, os.SEEK_END)
            if handle.read(1) != b"\n":
                handle.write(b"\n")  # a torn earlier write
        handle.write(f"{seq}\n".encode("ascii"))
        handle.flush()
        os.fsync(handle.fileno())


def _append_binding_event(path: Path, event: dict) -> None:
    log = _bindings_log(path)
    encoded = (json.dumps(event, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n").encode("utf-8")
    with open(log, "a+b") as handle:
        handle.seek(0, os.SEEK_END)
        if handle.tell():
            handle.seek(-1, os.SEEK_END)
            if handle.read(1) != b"\n":
                handle.write(b"\n")
        handle.write(encoded)
        handle.flush()
        os.fsync(handle.fileno())


def _read_binding_journal(log_path: Path, *, tolerate_corrupt: bool = False) -> list[dict]:
    if not log_path.exists():
        return []
    raw = log_path.read_bytes()
    # Unterminated last line indicates a torn write prior to fsync completion.
    if b"\n" not in raw:
        if raw.strip() and not tolerate_corrupt:
            raise MasterError(f"bindings journal is corrupt: {log_path}")
        return []
    chunks = raw.split(b"\n")
    complete_lines = chunks[:-1]
    if chunks[-1].strip() and not tolerate_corrupt:
        # Check whether the trailing partial line was caused by garbage vs torn crash.
        try:
            json.loads(chunks[-1].decode("utf-8"))
        except Exception as error:
            raise MasterError(f"bindings journal is corrupt: {log_path}") from error
    events: list[dict] = []
    for raw_line in complete_lines:
        if not raw_line.strip():
            continue
        try:
            obj = json.loads(raw_line.decode("utf-8"))
        except Exception as error:
            if tolerate_corrupt:
                continue
            raise MasterError(f"bindings journal is corrupt: {log_path}") from error
        if not isinstance(obj, dict) or "event" not in obj or "ca_id" not in obj:
            if tolerate_corrupt:
                continue
            raise MasterError(f"bindings journal contains invalid entry: {log_path}")
        events.append(obj)
    return events


def high_water(conn: sqlite3.Connection) -> int:
    return conn.execute("SELECT COALESCE(MAX(seq), 0) FROM ca_issuance").fetchone()[0]


def _free_id(conn: sqlite3.Connection, seq: int) -> str:
    """Opaque permanent id for ``seq``; never derived from names, and never reused."""
    prefix = "ca.v2" if _has_fingerprint_schema(conn) else "ca"
    candidate, extra = f"{prefix}.{seq:012d}", 0
    while conn.execute("SELECT 1 FROM ca_issuance WHERE ca_id = ?", (candidate,)).fetchone():
        extra += 1
        candidate = f"{prefix}.{seq:012d}.{extra}"
    return candidate


def _burn_through(conn: sqlite3.Connection, mark: int) -> int:
    start = high_water(conn)
    fp = _has_fingerprint_schema(conn)
    for seq in range(start + 1, mark + 1):
        ca_id = _free_id(conn, seq)
        if fp:
            conn.execute(
                "INSERT INTO ca_issuance (seq, ca_id, origin, issuance_class) VALUES (?, ?, 'burned', 'burned_gap')",
                (seq, ca_id),
            )
        else:
            conn.execute("INSERT INTO ca_issuance (seq, ca_id, origin) VALUES (?, ?, 'burned')", (seq, ca_id))
    return max(mark - start, 0)


def mint(
    path: Path = MASTER,
    *,
    config_id: str | None = None,
    authorized_by: str | None = None,
    evidence_ref: str | None = None,
    registry_path: Path | None = None,
    _crash_hook: Callable[[str], None] | None = None,
) -> str:
    """Issue one permanent ``ca.v2.<12-dec>`` identifier through the authorized issuer.

    Enforces OS/host/permission authority under ``ops`` lock, rejects halted or
    shadow databases, fsyncs the monotonic reservation fence before SQLite commit,
    durably records ``ca_identity_bindings`` when ``config_id`` is provided, and
    optionally refreshes the derived JSONL snapshot atomically.
    """
    path = _guard(path)
    with _locked(path, replacing=False):
        auth = verify_issuer_authority(path)
        return _mint(
            path,
            config_id=config_id,
            authorized_by=authorized_by or auth["authorized_user"],
            evidence_ref=evidence_ref or "mint",
            registry_path=registry_path,
            _crash_hook=_crash_hook,
        )


def _validate_new_config_binding(conn: sqlite3.Connection, config_id: str) -> str:
    cleaned = config_id.strip()
    if not cleaned or cleaned != config_id:
        raise MasterError(f"invalid config_id for issuance: {config_id!r}")
    if _has_fingerprint_schema(conn):
        existing = conn.execute(
            "SELECT ca_id FROM ca_identity_bindings WHERE config_id = ? AND binding_status = 'active'",
            (cleaned,),
        ).fetchone()
        if existing is not None:
            raise MasterError(f"configuration already holds active ca_id {existing[0]}: {cleaned}")
        reserved = conn.execute(
            "SELECT ca_id, origin FROM ca_issuance WHERE initial_config_id = ? AND origin IN (?, ?)",
            (cleaned, *RESERVED_OR_RETIRED_CONFIG_ORIGINS),
        ).fetchone()
        if reserved is not None:
            raise MasterError(
                f"configuration matches {reserved['origin']} record {reserved['ca_id']} and cannot be minted: {cleaned}"
            )
    return cleaned


def _mint(
    path: Path,
    *,
    config_id: str | None = None,
    authorized_by: str = "system",
    evidence_ref: str = "mint",
    registry_path: Path | None = None,
    _crash_hook: Callable[[str], None] | None = None,
) -> str:
    conn = _open(path)
    try:
        _assert_production_master(conn)
        halted = _issuance_halt_reason(conn)
        if halted:
            raise MasterError(f"issuance halted pending manual recovery: {halted}")
        if not _hwm_log(path).exists():
            raise MasterError("issuance log is missing; restore it or use restore with minimum_high_water")
        fp = _has_fingerprint_schema(conn)
        cleaned_config = _validate_new_config_binding(conn, config_id) if config_id is not None else None
        if config_id is not None and not fp:
            raise MasterError("migration 0007 is required before recording ca_identity_bindings")

        if _crash_hook:
            _crash_hook("before_reservation")

        with transaction(conn):
            _burn_through(conn, _logged_high_water(path))
            seq = high_water(conn) + 1
            ca_id = _free_id(conn, seq)
            if ca_id.startswith("ca.tmp."):
                raise MasterError("refusing temporary identifier in permanent issuer")
            _log_high_water(path, seq)
            if _crash_hook:
                _crash_hook("after_reservation_fsync")
            if fp:
                conn.execute(
                    "INSERT INTO ca_issuance (seq, ca_id, origin, issuance_class, initial_config_id, evidence_ref)"
                    " VALUES (?, ?, 'minted', 'confirmed_issued', ?, ?)",
                    (seq, ca_id, cleaned_config, evidence_ref),
                )
                if cleaned_config is not None:
                    conn.execute(
                        "INSERT INTO ca_identity_bindings"
                        " (ca_id, config_id, binding_status, binding_kind, authorized_by, evidence_ref)"
                        " VALUES (?, ?, 'active', 'initial_issuance', ?, ?)",
                        (ca_id, cleaned_config, authorized_by, evidence_ref),
                    )
            else:
                conn.execute("INSERT INTO ca_issuance (seq, ca_id, origin) VALUES (?, ?, 'minted')", (seq, ca_id))
            if _crash_hook:
                _crash_hook("before_sqlite_commit")

        if _crash_hook:
            _crash_hook("after_sqlite_commit")

        if cleaned_config is not None:
            _append_binding_event(
                path,
                {
                    "event": "mint",
                    "seq": seq,
                    "ca_id": ca_id,
                    "config_id": cleaned_config,
                    "origin": "minted",
                    "issuance_class": "confirmed_issued",
                    "binding_kind": "initial_issuance",
                    "authorized_by": authorized_by,
                    "evidence_ref": evidence_ref,
                    "source_commit": None,
                    "recorded_utc": _utc_now(),
                },
            )

        if registry_path is not None:
            if _crash_hook:
                _crash_hook("before_jsonl_replace")
            export_registry_jsonl(conn, Path(registry_path), _crash_hook=_crash_hook)
        return ca_id
    finally:
        conn.close()


def resolve_identifier(conn: sqlite3.Connection, key: str) -> dict | None:
    """Resolve an exact ``ca_id`` or active ``config_id`` read-only; fail closed on ambiguity."""
    _assert_production_master(conn)
    if key.startswith("ca."):
        iss_rows = conn.execute("SELECT * FROM ca_issuance WHERE ca_id = ?", (key,)).fetchall()
        if len(iss_rows) > 1:
            raise MasterError(f"ambiguous ca_id {key}")
        if not iss_rows:
            return None
        iss = dict(iss_rows[0])
        active_bindings = []
        if _has_fingerprint_schema(conn):
            active_bindings = conn.execute(
                "SELECT * FROM ca_identity_bindings WHERE ca_id = ? AND binding_status = 'active'",
                (key,),
            ).fetchall()
        if len(active_bindings) > 1:
            raise MasterError(f"ambiguous active bindings for {key}")
        vc = conn.execute("SELECT lifecycle_status FROM vehicle_config WHERE ca_id = ?", (key,)).fetchone()
        active_cfg = active_bindings[0]["config_id"] if active_bindings else None
        status = vc["lifecycle_status"] if vc else (
            "active" if iss["origin"] in ACTIVE_ISSUANCE_ORIGINS
            else ("retired" if iss["origin"] == "retired_historical"
                  else ("burned" if iss["origin"] == "burned" else "reserved"))
        )
        return {
            "ca_id": iss["ca_id"],
            "seq": iss["seq"],
            "origin": iss["origin"],
            "issuance_class": iss.get("issuance_class", "confirmed_issued"),
            "active_config_id": active_cfg,
            "initial_config_id": iss.get("initial_config_id"),
            "status": status,
        }

    if not _has_fingerprint_schema(conn):
        return None
    rows = conn.execute(
        "SELECT b.*, i.seq, i.origin, i.issuance_class, i.initial_config_id"
        " FROM ca_identity_bindings b JOIN ca_issuance i USING (ca_id)"
        " WHERE b.config_id = ? AND b.binding_status = 'active'",
        (key,),
    ).fetchall()
    if len(rows) > 1:
        raise MasterError(f"ambiguous active identity binding for {key}")
    if not rows:
        return None
    row = dict(rows[0])
    vc = conn.execute("SELECT lifecycle_status FROM vehicle_config WHERE ca_id = ?", (row["ca_id"],)).fetchone()
    status = vc["lifecycle_status"] if vc else "active"
    return {
        "ca_id": row["ca_id"],
        "seq": row["seq"],
        "origin": row["origin"],
        "issuance_class": row["issuance_class"],
        "active_config_id": row["config_id"],
        "initial_config_id": row["initial_config_id"],
        "status": status,
    }


def rename_binding(
    path: Path,
    ca_id: str,
    new_config_id: str,
    *,
    authorized_by: str,
    evidence_ref: str,
    registry_path: Path | None = None,
) -> dict:
    """Record an authorized commercial naming correction without changing ``ca_id``."""
    path = _guard(path)
    if not authorized_by or not authorized_by.strip():
        raise MasterError("rename_binding requires authorized_by")
    if not evidence_ref or not evidence_ref.strip():
        raise MasterError("rename_binding requires evidence_ref")
    cleaned_new = new_config_id.strip()
    if not cleaned_new or cleaned_new != new_config_id:
        raise MasterError(f"invalid new_config_id: {new_config_id!r}")

    with _locked(path, replacing=False):
        verify_issuer_authority(path)
        conn = _open(path)
        try:
            _assert_production_master(conn)
            if not _has_fingerprint_schema(conn):
                raise MasterError("migration 0007 is required before rename_binding")
            halted = _issuance_halt_reason(conn)
            if halted:
                raise MasterError(f"issuance halted pending manual recovery: {halted}")
            iss = conn.execute("SELECT * FROM ca_issuance WHERE ca_id = ?", (ca_id,)).fetchone()
            if iss is None or iss["origin"] not in ACTIVE_ISSUANCE_ORIGINS:
                raise MasterError(f"ca_id {ca_id} is not an active permanent identity")
            vc = conn.execute("SELECT lifecycle_status FROM vehicle_config WHERE ca_id = ?", (ca_id,)).fetchone()
            if vc is not None and vc["lifecycle_status"] != "active":
                raise MasterError(f"cannot rename inactive configuration {ca_id} ({vc['lifecycle_status']})")
            current_rows = conn.execute(
                "SELECT * FROM ca_identity_bindings WHERE ca_id = ? AND binding_status = 'active'",
                (ca_id,),
            ).fetchall()
            if len(current_rows) != 1:
                raise MasterError(f"ca_id {ca_id} has {len(current_rows)} active bindings; expected 1")
            old_config_id = current_rows[0]["config_id"]
            if old_config_id == cleaned_new:
                return {"ca_id": ca_id, "old_config_id": old_config_id, "new_config_id": cleaned_new, "changed": False}
            _validate_new_config_binding(conn, cleaned_new)

            with transaction(conn):
                conn.execute(
                    "UPDATE ca_identity_bindings SET binding_status = 'superseded_rename'"
                    " WHERE ca_id = ? AND binding_status = 'active'",
                    (ca_id,),
                )
                conn.execute(
                    "INSERT INTO ca_identity_bindings"
                    " (ca_id, config_id, binding_status, binding_kind, authorized_by, evidence_ref)"
                    " VALUES (?, ?, 'active', 'authorized_rename', ?, ?)",
                    (ca_id, cleaned_new, authorized_by.strip(), evidence_ref.strip()),
                )

            _append_binding_event(
                path,
                {
                    "event": "rename",
                    "seq": iss["seq"],
                    "ca_id": ca_id,
                    "old_config_id": old_config_id,
                    "config_id": cleaned_new,
                    "origin": iss["origin"],
                    "issuance_class": iss["issuance_class"],
                    "binding_kind": "authorized_rename",
                    "authorized_by": authorized_by.strip(),
                    "evidence_ref": evidence_ref.strip(),
                    "recorded_utc": _utc_now(),
                },
            )
            if registry_path is not None:
                export_registry_jsonl(conn, Path(registry_path))
            return {"ca_id": ca_id, "old_config_id": old_config_id, "new_config_id": cleaned_new, "changed": True}
        finally:
            conn.close()


def _parse_registry_jsonl_rows(registry_path: Path) -> list[dict]:
    lines = Path(registry_path).read_text(encoding="utf-8").splitlines()
    entries: list[dict] = []
    seen_seqs: set[int] = set()
    seen_ids: set[str] = set()
    seen_active_cfgs: set[str] = set()
    for idx, line in enumerate(lines, start=1):
        if not line.strip():
            raise MasterError(f"blank line in registry JSONL {registry_path} line {idx}")
        row = json.loads(line)
        seq = row.get("seq")
        ca_id = row.get("ca_id")
        origin = row.get("origin")
        iss_class = row.get("issuance_class")
        if not isinstance(seq, int) or seq <= 0 or seq in seen_seqs:
            raise MasterError(f"invalid or duplicate seq in registry JSONL line {idx}: {seq!r}")
        if not isinstance(ca_id, str) or not ca_id.startswith("ca.") or ca_id != ca_id.lower() or ca_id.startswith("ca.tmp."):
            raise MasterError(f"invalid or prohibited ca_id in registry JSONL line {idx}: {ca_id!r}")
        if ca_id in seen_ids:
            raise MasterError(f"duplicate ca_id in registry JSONL: {ca_id}")
        if origin not in ALLOWED_ORIGINS or iss_class != ALLOWED_ORIGINS[origin]:
            raise MasterError(f"invalid origin/issuance_class in registry JSONL for {ca_id}: {origin}/{iss_class}")
        cur_cfg = row.get("current_config_id")
        if cur_cfg is not None:
            if origin not in ACTIVE_ISSUANCE_ORIGINS:
                raise MasterError(f"non-active origin {origin} cannot hold active config_id ({ca_id})")
            if cur_cfg in seen_active_cfgs:
                raise MasterError(f"duplicate current_config_id in registry JSONL: {cur_cfg}")
            seen_active_cfgs.add(cur_cfg)
        seen_seqs.add(seq)
        seen_ids.add(ca_id)
        entries.append(row)
    return entries


def _derived_registry_rows(conn: sqlite3.Connection) -> list[dict]:
    """Build canonical deterministic registry snapshot rows from authoritative SQLite state."""
    if not _has_fingerprint_schema(conn):
        raise MasterError("migration 0007 is required before exporting registry JSONL")
    active_by_ca = {
        row["ca_id"]: row["config_id"]
        for row in conn.execute(
            "SELECT ca_id, config_id FROM ca_identity_bindings WHERE binding_status = 'active'"
        ).fetchall()
    }
    vc_status = {
        row["ca_id"]: row["lifecycle_status"]
        for row in conn.execute("SELECT ca_id, lifecycle_status FROM vehicle_config").fetchall()
    }
    rows: list[dict] = []
    for iss in conn.execute("SELECT * FROM ca_issuance ORDER BY seq").fetchall():
        ca_id = iss["ca_id"]
        origin = iss["origin"]
        cur_cfg = active_by_ca.get(ca_id)
        vc_life = vc_status.get(ca_id)
        if vc_life in ("retired", "superseded"):
            status = "retired"
            cur_cfg = None
        elif origin in ACTIVE_ISSUANCE_ORIGINS:
            status = "active"
        elif origin == "retired_historical":
            status = "retired"
        elif origin == "burned":
            status = "burned"
        else:
            status = "reserved"
        rows.append({
            "seq": iss["seq"],
            "ca_id": ca_id,
            "origin": origin,
            "issuance_class": iss["issuance_class"],
            "status": status,
            "initial_config_id": iss["initial_config_id"],
            "current_config_id": cur_cfg,
            "source_commit": iss["source_commit"],
            "evidence_ref": iss["evidence_ref"],
            "issued_utc": iss["issued_utc"],
        })
    return rows


def export_registry_jsonl(
    conn: sqlite3.Connection,
    registry_path: Path,
    *,
    _crash_hook: Callable[[str], None] | None = None,
) -> Path:
    """Write the derived JSONL registry snapshot atomically from authoritative SQLite state."""
    _assert_production_master(conn)
    registry_path = Path(registry_path)
    registry_path.parent.mkdir(parents=True, exist_ok=True)
    rows = _derived_registry_rows(conn)
    text = "".join(
        json.dumps(row, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n"
        for row in rows
    )
    temporary = registry_path.with_name(registry_path.name + ".tmp")
    temporary.unlink(missing_ok=True)
    temporary.write_bytes(text.encode("utf-8"))
    _fsync(temporary)
    if _crash_hook:
        _crash_hook("during_jsonl_replace")
    _replace(temporary, registry_path)
    _fsync(registry_path.parent)
    if _crash_hook:
        _crash_hook("after_jsonl_replace")
    return registry_path


def _compare_sqlite_and_registry(conn: sqlite3.Connection, registry_path: Path) -> dict:
    db_rows = _derived_registry_rows(conn)
    jsonl_rows = _parse_registry_jsonl_rows(registry_path)
    db_by_seq = {row["seq"]: row for row in db_rows}
    jsonl_by_seq = {row["seq"]: row for row in jsonl_rows}

    divergences: list[str] = []
    behind_items: list[str] = []

    for seq, jrow in jsonl_by_seq.items():
        drow = db_by_seq.get(seq)
        if drow is None:
            divergences.append(f"seq {seq} ({jrow['ca_id']}) present in JSONL but absent in SQLite")
            continue
        for col in ("ca_id", "origin", "issuance_class", "initial_config_id"):
            if drow[col] != jrow[col]:
                divergences.append(f"seq {seq} {col} divergence: sqlite={drow[col]!r} vs jsonl={jrow[col]!r}")
        if drow["current_config_id"] != jrow["current_config_id"]:
            has_rename_or_recovery = bool(conn.execute(
                "SELECT 1 FROM ca_identity_bindings WHERE ca_id = ? AND binding_status = 'active'"
                " AND binding_kind IN ('authorized_rename', 'recovery_restore')",
                (drow["ca_id"],),
            ).fetchone())
            if has_rename_or_recovery:
                behind_items.append(f"seq {seq} ({drow['ca_id']}) has newer SQLite binding")
            else:
                divergences.append(
                    f"seq {seq} current_config_id divergence: sqlite={drow['current_config_id']!r}"
                    f" vs jsonl={jrow['current_config_id']!r}"
                )

    for seq, drow in db_by_seq.items():
        if seq not in jsonl_by_seq:
            behind_items.append(f"seq {seq} ({drow['ca_id']}) committed in SQLite but missing from JSONL")

    if divergences:
        status = "divergent"
    elif behind_items:
        status = "snapshot_behind"
    else:
        status = "in_sync"
    return {
        "status": status,
        "sqlite_count": len(db_rows),
        "jsonl_count": len(jsonl_rows),
        "behind_items": behind_items,
        "divergences": divergences,
    }


def reconcile_registry(path: Path, registry_path: Path, *, repair_snapshot: bool = False) -> dict:
    """Verify authoritative SQLite vs derived JSONL parity; repair snapshot only when strictly behind."""
    path = _guard(path)
    registry_path = Path(registry_path)
    with _locked(path, replacing=False):
        if repair_snapshot:
            verify_issuer_authority(path)
        conn = _open(path, readonly=not repair_snapshot)
        try:
            _assert_production_master(conn)
            diff = _compare_sqlite_and_registry(conn, registry_path)
            if diff["status"] == "divergent":
                raise MasterError("registry divergence detected: " + "; ".join(diff["divergences"][:5]))
            if diff["status"] == "snapshot_behind":
                if not repair_snapshot:
                    raise MasterError(
                        "registry snapshot is behind authoritative SQLite: " + "; ".join(diff["behind_items"][:5])
                    )
                if _has_fingerprint_schema(conn):
                    existing_seqs = {
                        (ev.get("seq"), ev.get("config_id"), ev.get("event"))
                        for ev in _read_binding_journal(_bindings_log(path), tolerate_corrupt=False)
                    }
                    iss_by_ca = {
                        r["ca_id"]: dict(r)
                        for r in conn.execute("SELECT * FROM ca_issuance").fetchall()
                    }
                    for b in conn.execute("SELECT * FROM ca_identity_bindings ORDER BY binding_id").fetchall():
                        iss = iss_by_ca.get(b["ca_id"])
                        if iss is None:
                            continue
                        etype = (
                            "rename" if b["binding_kind"] == "authorized_rename"
                            else ("seed" if b["binding_kind"] == "grandfathered_import" else "mint")
                        )
                        if (iss["seq"], b["config_id"], etype) not in existing_seqs:
                            _append_binding_event(
                                path,
                                {
                                    "event": etype,
                                    "seq": iss["seq"],
                                    "ca_id": b["ca_id"],
                                    "config_id": b["config_id"],
                                    "origin": iss["origin"],
                                    "issuance_class": iss["issuance_class"],
                                    "binding_kind": b["binding_kind"],
                                    "authorized_by": b["authorized_by"],
                                    "evidence_ref": b["evidence_ref"],
                                    "source_commit": iss["source_commit"],
                                    "recorded_utc": b["recorded_utc"],
                                },
                            )
                export_registry_jsonl(conn, registry_path)
                diff["repaired"] = True
            else:
                diff["repaired"] = False
            return diff
        finally:
            conn.close()


def seed_from_registry(path: Path, registry_path: Path) -> dict:
    """Seed an empty migrated master from a validated ``ca_id_registry.jsonl`` snapshot.

    If ``ca_issuance`` already contains rows, verifies strict parity instead of overwriting.
    """
    path = _guard(path)
    registry_path = Path(registry_path)
    entries = _parse_registry_jsonl_rows(registry_path)
    if not entries:
        raise MasterError(f"registry JSONL is empty: {registry_path}")

    with _locked(path, replacing=False):
        verify_issuer_authority(path)
        conn = _open(path)
        try:
            _assert_production_master(conn)
            if not _has_fingerprint_schema(conn):
                raise MasterError("migration 0007 is required before seed_from_registry")
            halted = _issuance_halt_reason(conn)
            if halted:
                raise MasterError(f"issuance halted pending manual recovery: {halted}")
            if high_water(conn) > 0:
                diff = _compare_sqlite_and_registry(conn, registry_path)
                if diff["status"] != "in_sync":
                    raise MasterError(
                        f"non-empty master does not match registry ({diff['status']}): "
                        + "; ".join((diff["divergences"] + diff["behind_items"])[:5])
                    )
                return {"seeded": 0, "bindings": 0, "high_water": high_water(conn), "status": "already_synced"}

            if not _hwm_log(path).exists():
                raise MasterError("issuance log is missing; restore or initialize before seeding")
            if _logged_high_water(path) > 0:
                raise MasterError("cannot cold-seed empty SQLite when issuance log already holds reservations")

            max_seq = max(item["seq"] for item in entries)
            events_to_log: list[dict] = []
            bindings_count = 0
            with transaction(conn):
                _log_high_water(path, max_seq)
                for item in sorted(entries, key=lambda r: r["seq"]):
                    conn.execute(
                        "INSERT INTO ca_issuance"
                        " (seq, ca_id, origin, issuance_class, initial_config_id, source_commit, evidence_ref, issued_utc)"
                        " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                        (
                            item["seq"],
                            item["ca_id"],
                            item["origin"],
                            item["issuance_class"],
                            item.get("initial_config_id"),
                            item.get("source_commit"),
                            item.get("evidence_ref"),
                            item.get("issued_utc") or _utc_now(),
                        ),
                    )
                    cur_cfg = item.get("current_config_id")
                    if cur_cfg is not None:
                        ev_ref = item.get("evidence_ref") or f"registry:{registry_path.name}"
                        issued_utc = item.get("issued_utc") or _utc_now()
                        conn.execute(
                            "INSERT INTO ca_identity_bindings"
                            " (ca_id, config_id, binding_status, binding_kind, authorized_by, evidence_ref, recorded_utc)"
                            " VALUES (?, ?, 'active', 'grandfathered_import', 'fingerprint_registry_seed', ?, ?)",
                            (item["ca_id"], cur_cfg, ev_ref, issued_utc),
                        )
                        bindings_count += 1
                        events_to_log.append({
                            "event": "seed",
                            "seq": item["seq"],
                            "ca_id": item["ca_id"],
                            "config_id": cur_cfg,
                            "origin": item["origin"],
                            "issuance_class": item["issuance_class"],
                            "binding_kind": "grandfathered_import",
                            "authorized_by": "fingerprint_registry_seed",
                            "evidence_ref": ev_ref,
                            "source_commit": item.get("source_commit"),
                            "recorded_utc": issued_utc,
                        })
            for ev in events_to_log:
                _append_binding_event(path, ev)
            return {"seeded": len(entries), "bindings": bindings_count, "high_water": max_seq, "status": "seeded"}
        finally:
            conn.close()


def retire(conn: sqlite3.Connection, ca_id: str, *, superseded_by: str | None = None) -> None:
    changed = conn.execute(
        "UPDATE vehicle_config SET lifecycle_status = ?, superseded_by = ?,"
        " retired_utc = strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE ca_id = ? AND lifecycle_status = 'active'",
        ("superseded" if superseded_by else "retired", superseded_by, ca_id)).rowcount
    if changed != 1:
        raise MasterError(f"no active configuration {ca_id}")


def select_assertion(conn: sqlite3.Connection, assertion_id: int) -> None:
    """Make one observation the selected value of its field; others are kept."""
    with transaction(conn):
        row = conn.execute("SELECT ca_id, field_name, market FROM source_assertions WHERE assertion_id = ?",
                           (assertion_id,)).fetchone()
        if row is None:
            raise MasterError("unknown assertion")
        conn.execute("UPDATE source_assertions SET is_selected = 0 WHERE ca_id = ?1 AND field_name = ?2"
                     " AND (market IS ?3 OR market IS NULL OR ?3 IS NULL)", tuple(row))
        conn.execute("UPDATE source_assertions SET is_selected = 1 WHERE assertion_id = ?", (assertion_id,))


# ------------------------------------------------------------------ lookups
def lookup_identifier(conn, namespace: str, market: str, *, code=None, hsn=None, tsn=None, on: date) -> dict:
    """``selected`` only for one accepted configuration and no ambiguity."""
    if namespace == "DE_HSN_TSN":
        where, values = "hsn IS ? AND tsn = ?", [hsn, tsn]
        if hsn is None:
            where, values = "tsn = ?", [tsn]
    else:
        where, values = "code = ?", [code]
    rows = conn.execute(
        f"SELECT ca_id, mapping_status FROM vehicle_identifiers WHERE namespace = ? AND market = ? AND {where}"
        " AND mapping_status IN ('accepted','ambiguous')"
        " AND (effective_from IS NULL OR effective_from <= ?) AND (effective_to IS NULL OR effective_to >= ?)",
        [namespace, market, *values, on.isoformat(), on.isoformat()]).fetchall()
    candidates = sorted({row["ca_id"] for row in rows if row["ca_id"]})
    exact = (len(candidates) == 1 and all(row["mapping_status"] == "accepted" for row in rows)
             and not (namespace == "DE_HSN_TSN" and hsn is None))
    return {"selected": candidates[0] if exact else None, "candidates": candidates}


def _valid_calendar_date(value) -> bool:
    """True only for a real ``YYYY-MM-DD`` calendar date."""
    if not isinstance(value, str) or len(value) != 10 or value[4] != "-" or value[7] != "-":
        return False
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True


def confirmed_orderable(offer, on: date) -> bool:
    """Full commercial prerequisites for a confirmed orderable offer on ``on``.

    Requires a EUR ``list_cash`` offer with a stated current validity window,
    orderable availability and, when present, a real observation date not later
    than ``on``. Evidence and publication rights are checked by the caller.
    """
    observed_at = offer["observed_at"]
    return (
        offer["offer_kind"] == "list_cash"
        and offer["currency"] == "EUR"
        and offer["valid_from_basis"] == "stated"
        and offer["availability"] == "orderable"
        and offer["valid_to"] is not None
        and _valid_calendar_date(offer["valid_from"])
        and _valid_calendar_date(offer["valid_to"])
        and offer["valid_from"] <= on.isoformat() <= offer["valid_to"]
        and (observed_at is None
             or (_valid_calendar_date(observed_at) and observed_at <= on.isoformat()))
    )


# ------------------------------------------------------------------ backup & binding-preserving restore
def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _fsync(path: Path) -> None:
    flags = os.O_RDONLY if path.is_dir() else os.O_RDWR
    try:
        handle = os.open(path, flags)
    except OSError:
        if path.is_dir():
            return  # directories cannot be opened on Windows
        raise
    try:
        os.fsync(handle)
    finally:
        os.close(handle)


def _write_text(path: Path, text: str) -> None:
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_bytes(text.encode("utf-8"))
    _fsync(temporary)
    _replace(temporary, path)


def _write_json(path: Path, value: dict) -> None:
    _write_text(path, json.dumps(value, sort_keys=True, indent=2) + "\n")


def backup(path: Path, directory: Path) -> Path:
    """Consistent copy plus manifest (digest, high-water mark, bindings journal)."""
    path = _guard(path)
    with _locked(path, replacing=False):
        return _backup(path, Path(directory))


def _backup(path: Path, directory: Path) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    number = 1
    while (directory / f"{path.stem}.{number:04d}.sqlite3").exists():
        number += 1
    target = directory / f"{path.stem}.{number:04d}.sqlite3"
    temporary = target.with_name(target.name + ".tmp")
    temporary.unlink(missing_ok=True)
    conn = _open(path)
    try:
        _assert_production_master(conn)
        conn.execute("VACUUM INTO ?", (str(temporary),))
    finally:
        conn.close()
    copy = _open(temporary, readonly=True)
    try:
        _verify(copy)
        issued = bool(copy.execute("SELECT 1 FROM sqlite_master WHERE name = 'ca_issuance'").fetchone())
        mark = high_water(copy) if issued else 0
    finally:
        copy.close()
    _fsync(temporary)
    os.replace(temporary, target)
    manifest_data: dict = {
        "database": target.name,
        "sha256": _sha256(target),
        "high_water": max(mark, _logged_high_water(path)),
    }
    bindings = _bindings_log(path)
    if bindings.exists():
        bindings_backup = target.with_suffix(".bindings.jsonl")
        shutil.copy2(bindings, bindings_backup)
        _fsync(bindings_backup)
        manifest_data["bindings_journal"] = bindings_backup.name
        manifest_data["bindings_sha256"] = _sha256(bindings_backup)
    manifest = target.with_suffix(".manifest.json")
    _write_json(manifest, manifest_data)
    _fsync(directory)
    return manifest


def restore(
    manifest: Path,
    path: Path = MASTER,
    *,
    minimum_high_water: int | None = None,
    bindings_journal: Path | None = None,
) -> dict:
    """Restore a backup, preserving committed identity bindings and burning uncommitted gaps.

    If a master using ``ca_identity_bindings`` had sequences issued after the backup
    whose committed bindings cannot be verified (both pre-restore DB and bindings journal
    unavailable/corrupt), burns those unknown sequences AND halts further issuance until
    explicit manual recovery runs via ``recover_bindings``.
    """
    path = _guard(path)
    with _locked(path, replacing=True):
        return _restore(Path(manifest), path, minimum_high_water, bindings_journal=bindings_journal)


def _replace(source: Path, target: Path) -> None:
    """Atomic rename; Windows scanners can hold a file briefly, so retry."""
    for attempt in range(20):
        try:
            return os.replace(source, target)
        except PermissionError as error:
            if attempt == 19:
                raise MasterError(f"{target.name} is held open by another program") from error
            time.sleep(0.1)


def _extract_db_binding_state(conn: sqlite3.Connection) -> tuple[dict[int, dict], dict[int, list[dict]]]:
    issuance_by_seq: dict[int, dict] = {}
    bindings_by_seq: dict[int, list[dict]] = {}
    has_bindings = _has_fingerprint_schema(conn)
    for row in conn.execute("SELECT * FROM ca_issuance ORDER BY seq").fetchall():
        issuance_by_seq[row["seq"]] = dict(row)
    if has_bindings:
        seq_for_ca = {row["ca_id"]: seq for seq, row in issuance_by_seq.items()}
        for row in conn.execute("SELECT * FROM ca_identity_bindings ORDER BY binding_id").fetchall():
            seq = seq_for_ca.get(row["ca_id"])
            if seq is not None:
                bindings_by_seq.setdefault(seq, []).append(dict(row))
    return issuance_by_seq, bindings_by_seq


def _apply_journal_events(
    events: list[dict],
    issuance_by_seq: dict[int, dict],
    bindings_by_seq: dict[int, list[dict]],
    rename_events: list[dict],
) -> None:
    for ev in events:
        etype = ev.get("event")
        seq = ev.get("seq")
        if etype in ("mint", "seed"):
            if not isinstance(seq, int) or seq <= 0:
                continue
            existing_iss = issuance_by_seq.get(seq)
            if existing_iss is None or existing_iss.get("origin") == "burned":
                issuance_by_seq[seq] = {
                    "seq": seq,
                    "ca_id": ev["ca_id"],
                    "origin": ev.get("origin", "minted"),
                    "issuance_class": ev.get("issuance_class", "confirmed_issued"),
                    "initial_config_id": ev.get("config_id"),
                    "source_commit": ev.get("source_commit"),
                    "evidence_ref": ev.get("evidence_ref"),
                    "issued_utc": ev.get("recorded_utc") or _utc_now(),
                }
            if ev.get("config_id") and not bindings_by_seq.get(seq):
                bindings_by_seq[seq] = [{
                    "ca_id": ev["ca_id"],
                    "config_id": ev["config_id"],
                    "binding_status": "active",
                    "binding_kind": "recovery_restore",
                    "authorized_by": ev.get("authorized_by") or "recovery",
                    "evidence_ref": ev.get("evidence_ref") or "bindings_journal",
                    "recorded_utc": ev.get("recorded_utc") or _utc_now(),
                }]
        elif etype == "rename":
            rename_events.append(ev)


def _restore(
    manifest: Path,
    path: Path,
    minimum_high_water: int | None,
    *,
    bindings_journal: Path | None = None,
) -> dict:
    info = json.loads(manifest.read_text(encoding="utf-8"))
    source = manifest.parent / info["database"]
    if _sha256(source) != info["sha256"]:
        raise MasterError("backup digest mismatch")
    if not _hwm_log(path).exists() and minimum_high_water is None:
        raise MasterError("issuance log is missing; state minimum_high_water so no ca_id can be reissued")
    logged = _logged_high_water(path, tolerate_corrupt=minimum_high_water is not None)
    live_bindings = _bindings_log(path)
    live_bindings_corrupt = False
    live_events: list[dict] = []
    if live_bindings.exists():
        try:
            live_events = _read_binding_journal(live_bindings, tolerate_corrupt=False)
        except MasterError:
            if minimum_high_water is None:
                raise
            live_bindings_corrupt = True
            live_events = _read_binding_journal(live_bindings, tolerate_corrupt=True)

    explicit_events: list[dict] = []
    if bindings_journal is not None:
        explicit_events = _read_binding_journal(Path(bindings_journal), tolerate_corrupt=False)

    manifest_journal_events: list[dict] = []
    for item in manifest.parent.glob("*.manifest.json"):
        minfo = json.loads(item.read_text(encoding="utf-8"))
        bname = minfo.get("bindings_journal")
        if bname:
            bpath = manifest.parent / bname
            if not bpath.exists():
                raise MasterError(f"backup bindings journal missing: {bpath}")
            if minfo.get("bindings_sha256") and _sha256(bpath) != minfo["bindings_sha256"]:
                raise MasterError(f"backup bindings journal digest mismatch: {bpath}")
            manifest_journal_events.extend(_read_binding_journal(bpath, tolerate_corrupt=False))

    marks = [info["high_water"], logged, minimum_high_water or 0]
    marks += [json.loads(item.read_text(encoding="utf-8"))["high_water"]
              for item in manifest.parent.glob("*.manifest.json")]
    live_issuance: dict[int, dict] = {}
    live_binding_rows: dict[int, list[dict]] = {}
    pre_restore_db_readable = False
    if path.exists():
        try:
            old = _open(path)
            try:
                _assert_production_master(old)
                marks.append(high_water(old))
                live_issuance, live_binding_rows = _extract_db_binding_state(old)
                pre_restore_db_readable = True
                # Fold any WAL into the old file so none can be replayed onto the new one.
                if old.execute("PRAGMA journal_mode = DELETE").fetchone()[0] != "delete":
                    raise MasterError("the master is in use; close every connection before restoring")
            finally:
                old.close()
        except sqlite3.OperationalError as error:
            raise MasterError(f"the master is in use or unavailable: {error}") from error
        except sqlite3.DatabaseError:
            pass  # unreadable master: the log and manifests still carry the mark
        shutil.copy2(path, path.with_name(path.name + ".pre-restore"))

    issuance_by_seq: dict[int, dict] = dict(live_issuance)
    bindings_by_seq: dict[int, list[dict]] = {k: list(v) for k, v in live_binding_rows.items()}
    rename_events: list[dict] = []
    # Authoritative live DB rows take precedence; journal sources backfill missing or burned sequences.
    _apply_journal_events(explicit_events, issuance_by_seq, bindings_by_seq, rename_events)
    _apply_journal_events(live_events, issuance_by_seq, bindings_by_seq, rename_events)
    _apply_journal_events(manifest_journal_events, issuance_by_seq, bindings_by_seq, rename_events)

    marks.extend(issuance_by_seq.keys())
    target_hwm = max(marks)

    temporary = path.with_name(path.name + ".restore.tmp")
    shutil.copy2(source, temporary)
    conn = sqlite3.connect(str(temporary), isolation_level=None)
    burned = 0
    recovered_bindings = 0
    unrecovered_seqs: list[int] = []
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        _check_applied(_applied(conn))
        _assert_production_master(conn)
        has_iss = bool(conn.execute("SELECT 1 FROM sqlite_master WHERE name = 'ca_issuance'").fetchone())
        if has_iss:
            backup_hwm = high_water(conn)
            fp = _has_fingerprint_schema(conn)
            if not fp:
                with transaction(conn):
                    burned = _burn_through(conn, target_hwm)
            else:
                has_any_bindings = bool(conn.execute("SELECT 1 FROM ca_identity_bindings LIMIT 1").fetchone())
                journal_available_and_clean = bool(explicit_events) or (
                    live_bindings.exists() and not live_bindings_corrupt
                )
                uses_bindings = (
                    has_any_bindings
                    or bool(bindings_by_seq)
                    or live_bindings.exists()
                    or live_bindings_corrupt
                    or (bindings_journal is not None)
                )
                with transaction(conn):
                    for seq in range(backup_hwm + 1, target_hwm + 1):
                        iss_rec = issuance_by_seq.get(seq)
                        is_recoverable_identity = (
                            iss_rec is not None
                            and iss_rec.get("origin") != "burned"
                            and (
                                bool(bindings_by_seq.get(seq))
                                or iss_rec.get("initial_config_id") is not None
                                or iss_rec.get("origin") in (
                                    "grandfathered_active",
                                    "retired_historical",
                                    "reserved_legacy_do_not_reuse",
                                    "reserved_shadow_leaked",
                                )
                            )
                        )
                        if is_recoverable_identity:
                            conn.execute(
                                "INSERT INTO ca_issuance"
                                " (seq, ca_id, origin, issuance_class, initial_config_id,"
                                "  source_commit, evidence_ref, issued_utc)"
                                " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                                (
                                    seq,
                                    iss_rec["ca_id"],
                                    iss_rec["origin"],
                                    iss_rec.get("issuance_class", ALLOWED_ORIGINS[iss_rec["origin"]]),
                                    iss_rec.get("initial_config_id"),
                                    iss_rec.get("source_commit"),
                                    iss_rec.get("evidence_ref"),
                                    iss_rec.get("issued_utc") or _utc_now(),
                                ),
                            )
                            b_rows = bindings_by_seq.get(seq, [])
                            for idx, b in enumerate(b_rows):
                                b_status = b.get("binding_status", "active")
                                b_kind = b.get("binding_kind", "recovery_restore")
                                if b_status == "active":
                                    b_kind = "recovery_restore"
                                    recovered_bindings += 1
                                conn.execute(
                                    "INSERT INTO ca_identity_bindings"
                                    " (ca_id, config_id, binding_status, binding_kind,"
                                    "  authorized_by, evidence_ref, recorded_utc)"
                                    " VALUES (?, ?, ?, ?, ?, ?, ?)",
                                    (
                                        iss_rec["ca_id"],
                                        b["config_id"],
                                        b_status,
                                        b_kind,
                                        b.get("authorized_by") or "recovery",
                                        b.get("evidence_ref") or "recovery_restore",
                                        b.get("recorded_utc") or _utc_now(),
                                    ),
                                )
                        else:
                            ca_id = _free_id(conn, seq)
                            conn.execute(
                                "INSERT INTO ca_issuance (seq, ca_id, origin, issuance_class)"
                                " VALUES (?, ?, 'burned', 'burned_gap')",
                                (seq, ca_id),
                            )
                            burned += 1
                            if uses_bindings and not (pre_restore_db_readable or journal_available_and_clean):
                                unrecovered_seqs.append(seq)

                    # Replay any post-backup authorized renames not already present in backup.
                    for rev in rename_events:
                        rca = rev["ca_id"]
                        rcfg = rev["config_id"]
                        exists_iss = conn.execute("SELECT 1 FROM ca_issuance WHERE ca_id = ?", (rca,)).fetchone()
                        if exists_iss is None:
                            continue
                        cur = conn.execute(
                            "SELECT config_id FROM ca_identity_bindings WHERE ca_id = ? AND binding_status = 'active'",
                            (rca,),
                        ).fetchone()
                        if cur is not None and cur[0] != rcfg:
                            conn.execute(
                                "UPDATE ca_identity_bindings SET binding_status = 'superseded_rename'"
                                " WHERE ca_id = ? AND binding_status = 'active'",
                                (rca,),
                            )
                            conn.execute(
                                "INSERT INTO ca_identity_bindings"
                                " (ca_id, config_id, binding_status, binding_kind,"
                                "  authorized_by, evidence_ref, recorded_utc)"
                                " VALUES (?, ?, 'active', 'authorized_rename', ?, ?, ?)",
                                (
                                    rca,
                                    rcfg,
                                    rev.get("authorized_by") or "recovery",
                                    rev.get("evidence_ref") or "recovery_rename",
                                    rev.get("recorded_utc") or _utc_now(),
                                ),
                            )
                            recovered_bindings += 1

                    if unrecovered_seqs:
                        halt_val = (
                            f"manual_recovery_required:unrecovered_seq_{min(unrecovered_seqs)}"
                            f"..{max(unrecovered_seqs)}"
                        )
                        conn.execute(
                            "INSERT OR REPLACE INTO fingerprint_meta (key, value) VALUES ('issuance_halted', ?)",
                            (halt_val,),
                        )
        _verify(conn)
        conn.execute("PRAGMA journal_mode = DELETE")
    finally:
        conn.close()
    _fsync(temporary)
    if minimum_high_water is not None and _hwm_log(path).exists():
        # keep the unreadable log as evidence and start a clean one
        shutil.copy2(_hwm_log(path), _hwm_log(path).with_name(_hwm_log(path).name + ".previous"))
        _write_text(_hwm_log(path), f"{target_hwm}\n")
    else:
        _log_high_water(path, target_hwm)

    if live_bindings_corrupt and live_bindings.exists():
        shutil.copy2(live_bindings, live_bindings.with_name(live_bindings.name + ".previous"))
        live_bindings.unlink()
    if bindings_journal is not None and explicit_events:
        # Preserve explicit journal contents locally alongside restored master.
        seen_raw = set()
        merged_lines: list[str] = []
        for ev in (live_events + explicit_events):
            line = json.dumps(ev, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
            if line not in seen_raw:
                seen_raw.add(line)
                merged_lines.append(line + "\n")
        _write_text(live_bindings, "".join(merged_lines))

    for suffix in ("-wal", "-shm", "-journal"):
        path.with_name(path.name + suffix).unlink(missing_ok=True)
    _replace(temporary, path)
    _fsync(path.parent)
    return {
        "high_water": target_hwm,
        "burned": burned,
        "recovered_bindings": recovered_bindings,
        "issuance_halted": bool(unrecovered_seqs),
        "unrecovered_seqs": unrecovered_seqs,
    }


def recover_bindings(
    path: Path = MASTER,
    *,
    bindings_journal: Path | None = None,
    manifest: Path | None = None,
    minimum_high_water: int | None = None,
    acknowledge_burned_gaps: bool = False,
) -> dict:
    """Explicit operator recovery after ``issuance_halted`` from unverified restore gaps."""
    path = _guard(path)
    if manifest is not None and bindings_journal is not None:
        with _locked(path, replacing=True):
            verify_issuer_authority(path)
            conn = _open(path, readonly=True)
            try:
                cur_hwm = high_water(conn)
            finally:
                conn.close()
            eff_min = max(cur_hwm, _logged_high_water(path, tolerate_corrupt=True), minimum_high_water or 0)
            result = _restore(
                Path(manifest),
                path,
                eff_min,
                bindings_journal=Path(bindings_journal),
            )
            if result["issuance_halted"]:
                raise MasterError("recovery failed: bindings still incomplete after re-restore")
            conn = _open(path)
            try:
                with transaction(conn):
                    conn.execute("DELETE FROM fingerprint_meta WHERE key = 'issuance_halted'")
            finally:
                conn.close()
            return result

    if not acknowledge_burned_gaps:
        raise MasterError(
            "manual recovery requires --manifest plus --bindings-journal to replay lost bindings, "
            "or --acknowledge-burned-gaps if unrecovered sequences were genuine uncommitted gaps"
        )
    with _locked(path, replacing=False):
        verify_issuer_authority(path)
        conn = _open(path)
        try:
            _assert_production_master(conn)
            with transaction(conn):
                conn.execute("DELETE FROM fingerprint_meta WHERE key = 'issuance_halted'")
            return {"high_water": high_water(conn), "issuance_halted": False, "acknowledged_gaps": True}
        finally:
            conn.close()


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description="CarAutopsy canonical master tools")
    parser.add_argument(
        "command",
        choices=[
            "migrate",
            "backup",
            "restore",
            "provision-authority",
            "seed-registry",
            "reconcile-registry",
            "recover-bindings",
        ],
    )
    parser.add_argument("--db", type=Path, required=True)
    parser.add_argument("--backup-dir", type=Path)
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--minimum-high-water", type=int)
    parser.add_argument("--bindings-journal", type=Path)
    parser.add_argument("--registry", type=Path)
    parser.add_argument("--scope", choices=["production", "isolated_test"], default="isolated_test")
    parser.add_argument("--designated-host")
    parser.add_argument("--repair-snapshot", action="store_true")
    parser.add_argument("--acknowledge-burned-gaps", action="store_true")
    args = parser.parse_args(argv)
    if args.command == "migrate":
        print("applied:", migrate(args.db))
    elif args.command == "backup":
        print(backup(args.db, args.backup_dir or args.db.parent / "backups"))
    elif args.command == "restore":
        if not args.manifest:
            parser.error("restore needs --manifest")
        print(
            restore(
                args.manifest,
                args.db,
                minimum_high_water=args.minimum_high_water,
                bindings_journal=args.bindings_journal,
            )
        )
    elif args.command == "provision-authority":
        print(provision_issuer_authority(args.db, scope=args.scope, designated_host=args.designated_host))
    elif args.command == "seed-registry":
        if not args.registry:
            parser.error("seed-registry needs --registry")
        print(seed_from_registry(args.db, args.registry))
    elif args.command == "reconcile-registry":
        if not args.registry:
            parser.error("reconcile-registry needs --registry")
        print(reconcile_registry(args.db, args.registry, repair_snapshot=args.repair_snapshot))
    else:
        print(
            recover_bindings(
                args.db,
                bindings_journal=args.bindings_journal,
                manifest=args.manifest,
                minimum_high_water=args.minimum_high_water,
                acknowledge_burned_gaps=args.acknowledge_burned_gaps,
            )
        )


if __name__ == "__main__":
    main()
