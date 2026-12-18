#!/usr/bin/env python3
"""Persistent canonical master: connections, migrations, identity, backup (#357).

This module and the migration it applies are the only writers of the master.
The research inventory is never opened here.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sqlite3
import time
from contextlib import contextmanager
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MASTER = ROOT / "data" / "master" / "carautopsy_master.sqlite3"
BASELINE = ROOT / "db" / "carautopsy_index_v2.sql"
MIGRATIONS = ROOT / "db" / "migrations"


class MasterError(RuntimeError):
    """The operation was refused; the master is unchanged."""


def _guard(path: Path) -> Path:
    path = Path(path).resolve()
    if path.name == "carautopsy.db" or (ROOT / "data" / "inventory") in path.parents:
        raise MasterError(f"refusing to treat a research inventory path as the master: {path}")
    return path


# ------------------------------------------------------------------ locking
# SQLite's own file locks, on two empty sidecar databases, work on Linux and
# Windows alike. "ops" serialises migrate, mint, backup and restore. "use" is
# held shared by every open master connection and exclusively by migrate and
# restore. Code that opens the file without this module is not covered.
LOCK_TIMEOUT = 5.0


def _lock(path: Path, name: str, *, exclusive: bool, timeout: float | None = None) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = sqlite3.connect(f"{path}.{name}.lock", isolation_level=None,
                             timeout=LOCK_TIMEOUT if timeout is None else timeout)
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


# ------------------------------------------------------------------ migrations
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


# ------------------------------------------------------------------ identity
def _hwm_log(path: Path) -> Path:
    return path.with_name(path.name + ".issuance")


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


def high_water(conn: sqlite3.Connection) -> int:
    return conn.execute("SELECT COALESCE(MAX(seq), 0) FROM ca_issuance").fetchone()[0]


def _free_id(conn: sqlite3.Connection, seq: int) -> str:
    """Opaque id for ``seq``; never derived from names, and never a taken string."""
    candidate, extra = f"ca.{seq:012d}", 0
    while conn.execute("SELECT 1 FROM ca_issuance WHERE ca_id = ?", (candidate,)).fetchone():
        extra += 1
        candidate = f"ca.{seq:012d}.{extra}"
    return candidate


def _burn_through(conn: sqlite3.Connection, mark: int) -> int:
    start = high_water(conn)
    for seq in range(start + 1, mark + 1):
        conn.execute("INSERT INTO ca_issuance (seq, ca_id, origin) VALUES (?, ?, 'burned')",
                     (seq, _free_id(conn, seq)))
    return max(mark - start, 0)


def mint(path: Path = MASTER) -> str:
    """Issue one permanent ca_id.

    The sequence is made durable in the sidecar log before the row commits, so a
    crash or an older database copy burns numbers and never reissues one.
    """
    path = _guard(path)
    with _locked(path, replacing=False):
        return _mint(path)


def _mint(path: Path) -> str:
    conn = _open(path)
    try:
        if not _hwm_log(path).exists():
            raise MasterError("issuance log is missing; restore it or use restore with minimum_high_water")
        with transaction(conn):
            _burn_through(conn, _logged_high_water(path))
            seq = high_water(conn) + 1
            ca_id = _free_id(conn, seq)
            _log_high_water(path, seq)
            conn.execute("INSERT INTO ca_issuance (seq, ca_id, origin) VALUES (?, ?, 'minted')", (seq, ca_id))
        return ca_id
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


# ------------------------------------------------------------------ backup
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
    """Consistent copy plus manifest (digest, high-water mark). Returns the manifest."""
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
    manifest = target.with_suffix(".manifest.json")
    _write_json(manifest, {"database": target.name, "sha256": _sha256(target),
                           "high_water": max(mark, _logged_high_water(path))})
    _fsync(directory)
    return manifest


def restore(manifest: Path, path: Path = MASTER, *, minimum_high_water: int | None = None) -> dict:
    """Restore a backup, burning every number issued after it.

    Refused while any connection made by this module is open. The replacement is prepared and
    verified aside, then renamed over the master, so a crash leaves either the
    old or the restored database.
    """
    path = _guard(path)
    with _locked(path, replacing=True):
        return _restore(Path(manifest), path, minimum_high_water)


def _replace(source: Path, target: Path) -> None:
    """Atomic rename; Windows scanners can hold a file briefly, so retry."""
    for attempt in range(20):
        try:
            return os.replace(source, target)
        except PermissionError as error:
            if attempt == 19:
                raise MasterError(f"{target.name} is held open by another program") from error
            time.sleep(0.1)


def _restore(manifest: Path, path: Path, minimum_high_water: int | None) -> dict:
    info = json.loads(manifest.read_text(encoding="utf-8"))
    source = manifest.parent / info["database"]
    if _sha256(source) != info["sha256"]:
        raise MasterError("backup digest mismatch")
    if not _hwm_log(path).exists() and minimum_high_water is None:
        raise MasterError("issuance log is missing; state minimum_high_water so no ca_id can be reissued")
    logged = _logged_high_water(path, tolerate_corrupt=minimum_high_water is not None)
    marks = [info["high_water"], logged, minimum_high_water or 0]
    marks += [json.loads(item.read_text(encoding="utf-8"))["high_water"]
              for item in manifest.parent.glob("*.manifest.json")]
    if path.exists():
        try:
            old = _open(path)
            try:
                marks.append(high_water(old))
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
    temporary = path.with_name(path.name + ".restore.tmp")
    shutil.copy2(source, temporary)
    conn = sqlite3.connect(str(temporary), isolation_level=None)
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        _check_applied(_applied(conn))
        burned = 0
        if conn.execute("SELECT 1 FROM sqlite_master WHERE name = 'ca_issuance'").fetchone():
            with transaction(conn):
                burned = _burn_through(conn, max(marks))
        _verify(conn)
        conn.execute("PRAGMA journal_mode = DELETE")
    finally:
        conn.close()
    _fsync(temporary)
    if minimum_high_water is not None and _hwm_log(path).exists():
        # keep the unreadable log as evidence and start a clean one
        shutil.copy2(_hwm_log(path), _hwm_log(path).with_name(_hwm_log(path).name + ".previous"))
        _write_text(_hwm_log(path), f"{max(marks)}\n")
    else:
        _log_high_water(path, max(marks))
    for suffix in ("-wal", "-shm", "-journal"):
        path.with_name(path.name + suffix).unlink(missing_ok=True)
    _replace(temporary, path)
    _fsync(path.parent)
    return {"high_water": max(marks), "burned": burned}


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description="CarAutopsy canonical master tools")
    parser.add_argument("command", choices=["migrate", "backup", "restore"])
    parser.add_argument("--db", type=Path, required=True)
    parser.add_argument("--backup-dir", type=Path)
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--minimum-high-water", type=int)
    args = parser.parse_args(argv)
    if args.command == "migrate":
        print("applied:", migrate(args.db))
    elif args.command == "backup":
        print(backup(args.db, args.backup_dir or args.db.parent / "backups"))
    else:
        if not args.manifest:
            parser.error("restore needs --manifest")
        print(restore(args.manifest, args.db, minimum_high_water=args.minimum_high_water))


if __name__ == "__main__":
    main()
