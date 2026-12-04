"""Offline, bounded streaming ingestion of EEA type-approval ZIP archives.

CarAutopsy work order A10: read a *local* archive only, stream its UTF-16LE TSV
member line by line (never a whole-file read), and emit proposal-only artifacts
into an explicit staging/report directory. Nothing here fetches a URL, writes
``catalog/variants/``, activates a source or changes any production artifact.

Reused, unchanged modules:

* ``validate_bulk_source`` -- the documented 32-column TSV map and its mapper.
* ``validate_eea_with_adapters`` -- proposal-only mapping and provenance shape.
* ``ingest_bulk_catalog`` -- staging-only limits, exit codes and path guards.
* ``catalog_quality.normalize_identity`` -- commercial identity normalization.
* ``acquisition_gate`` -- fail-closed offline plan check and URL shape check.

Two source schemas are recognised from the header, and an unknown header is
rejected: ``eea-tsv-v1-32`` (the 32 columns of ``validate_bulk_source.COLUMNS``)
and ``eea-tsv-v2-33-status`` (those 32 columns plus ``Status``). A v1 member has
no Status column, so its rows are conservatively labelled provisional; a v2
member supplies ``P`` (provisional) or ``F`` (final). Final and provisional rows
are always written to separate artifacts and are never mixed.

The ``r`` column is a *registration-count proxy* supplied by the source. It is
summed for aggregate reporting only. A source row describes a type/version,
never one car: the proxy is never expanded into per-vehicle rows.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import stat
import sys
import zipfile
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Iterator, Mapping

ROOT = Path(__file__).resolve().parents[1]
for _candidate in (str(ROOT / "scripts"), str(ROOT)):
    if _candidate not in sys.path:
        sys.path.insert(0, _candidate)

from acquisition_gate import AcquisitionGateError, source_host  # noqa: E402
from catalog_quality import normalize_identity  # noqa: E402
from ingest_bulk_catalog import (  # noqa: E402
    EXIT_GATE,
    EXIT_OK,
    EXIT_READ,
    EXIT_UNSAFE_PATH,
    EXIT_USAGE,
    IngestError,
    MAX_DRY_RUN_RECORDS,
    safe_report_path,
)
from validate_bulk_source import COLUMNS, map_record  # noqa: E402
from validate_eea_with_adapters import (  # noqa: E402
    build_proposal,
    map_row,
)

REPORT_SCHEMA_VERSION = 1
SCHEMA_V1 = "eea-tsv-v1-32"
SCHEMA_V2 = "eea-tsv-v2-33-status"
HEADERS: dict[str, tuple[str, ...]] = {
    SCHEMA_V1: tuple(COLUMNS),
    SCHEMA_V2: tuple(COLUMNS) + ("Status",),
}
STATUS_CODES = {"P": "provisional", "F": "final"}
REGISTRATION_PROXY_COLUMN = "r"
REGISTRATION_PROXY_DOC = (
    "The EEA microdata column 'r' is a registration-count proxy for a "
    "type/version record. One source row describes a type/version, not one car. "
    "The proxy is summed for aggregate reporting only and is never expanded "
    "into per-vehicle rows or treated as a per-car count."
)
MAX_STAGED_MANIFEST_BYTES = 1024 * 1024
MAX_RECEIPT_BYTES = 64 * 1024
PROPOSALS_RELATIVE = Path("docs") / "data-sources" / "proposals"
FIXTURE_OUTPUT_RELATIVE = Path("tests") / "fixtures" / "eea_archive" / "output"
CONFIG_FIELDS = ("snapshot_id", "dataset_year", "source_name", "license")

# Dotted artifact field -> raw source column. This is the field-level
# provenance map: each emitted field is paired with the exact cell it came from.
FIELD_COLUMNS = {
    "variant.identity.make": "Mh",
    "variant.identity.model": "Mk",
    "variant.identity.variant_name": "Ve",
    "variant.identity.powertrain": "Ft|Fm",
    "variant.identity.type_approval_number": "TAN",
    "variant.dimensions.mass_in_running_order_kg": "m (kg)",
    "variant.dimensions.test_mass_kg": "Mt",
    "variant.performance.combustion_engine_power_w": "ep (KW)",
    "variant.performance.electric_motor_continuous_power_w": "ep (KW)",
    "variant.emissions.co2_wltp_gpkm": "Ewltp (g/km)",
    "variant.emissions.co2_nedc_gpkm": "Enedc (g/km)",
    "variant.emissions.co2_wltp_weighted_combined_gpkm": "Ewltp (g/km)",
    "variant.emissions.co2_nedc_weighted_combined_gpkm": "Enedc (g/km)",
    "variant.extensions.eea_fuel_classification": "Ft|Fm",
    "variant.extensions.eea_dataset_year": "",
    "variant.extensions.engine_displacement_cm3": "ec (cm3)",
    "variant.extensions.ignition_type": "Ft",
    "variant.extensions.ignition_type_derivation": "Ft",
    "variant.registration.dataset_year_proxy": "",
    "variant.energy.consumption_wh_km.wltp_combined": "z (Wh/km)",
    "variant.source_fields.record_id": "ID",
    "variant.source_fields.make": "Mh",
    "variant.source_fields.model": "Mk",
    "variant.source_fields.variant": "Ve",
    "variant.source_fields.powertrain": "Ft|Fm",
    "variant.source_fields.vehicle_class": "Ct",
    "variant.source_fields.fuel_code": "Ft",
    "variant.source_fields.fuel_mode": "Fm",
    "variant.source_fields.fuel_classification": "Ft|Fm",
    "variant.source_fields.engine_capacity_raw": "ec (cm3)",
    "variant.source_fields.co2_weighted_combined": "Fm",
    "variant.source_fields.mass_kg": "m (kg)",
    "variant.source_fields.power_kw": "ep (KW)",
    "variant.source_fields.co2_g_per_km": "",
    "registration_proxy.count": REGISTRATION_PROXY_COLUMN,
    "normalized_identity.make": "Mh",
    "normalized_identity.model": "Mk",
    "normalized_identity.variant": "Ve",
    "normalized_identity.canonical_key": "Mh|Mk|Ve",
    "eea_status": "",
}
# How a field that is not a verbatim copy of its source cell(s) was derived.
# The shared mapping contract lives in validate_bulk_source.py (#227); this
# ingester never maps Ft/Fm itself.
FIELD_DERIVATIONS = {
    "variant.identity.powertrain": "validate_bulk_source.classify_fuel(Ft, Fm, dataset_year)",
    "variant.source_fields.powertrain": "validate_bulk_source.classify_fuel(Ft, Fm, dataset_year)",
    "variant.extensions.eea_fuel_classification": "validate_bulk_source.classify_fuel(Ft, Fm, dataset_year)",
    "variant.source_fields.fuel_classification": "validate_bulk_source.classify_fuel(Ft, Fm, dataset_year)",
    "variant.extensions.ignition_type": "validate_bulk_source.IGNITION_BY_FUEL[Ft]",
    "variant.extensions.ignition_type_derivation": "validate_bulk_source.IGNITION_BY_FUEL[Ft]",
    "variant.extensions.engine_displacement_cm3": "validate_bulk_source.engine_capacity_cm3(ec)",
    "variant.source_fields.co2_weighted_combined": "fuel mode P reports weighted combined CO2",
    "variant.extensions.eea_dataset_year": "config.dataset_year",
    "variant.registration.dataset_year_proxy": "config.dataset_year (reporting-year proxy, not a first-registration date)",
}


class ArchiveLimitError(IngestError):
    """A configured acquisition bound was exceeded."""


class ArchiveUnsafeError(IngestError):
    """An archive member is unsafe to read (traversal, symlink, encryption)."""


class ArchiveSchemaError(IngestError):
    """The header or a row does not match a known EEA schema."""


@dataclass(frozen=True)
class AcquisitionLimits:
    """All bounds are explicit; no unbounded default is allowed."""

    max_entries: int = 64
    max_archive_bytes: int = 16 * 1024 * 1024
    max_total_uncompressed_bytes: int = 8 * 1024 * 1024
    max_member_uncompressed_bytes: int = 4 * 1024 * 1024
    max_line_bytes: int = 8 * 1024
    max_rows: int = MAX_DRY_RUN_RECORDS
    allowed_member_suffixes: tuple[str, ...] = (".tsv",)

    # Hard ceilings: a config may lower a bound but never raise it above these.
    HARD_CAPS = {
        "max_entries": 512,
        "max_archive_bytes": 64 * 1024 * 1024,
        "max_total_uncompressed_bytes": 32 * 1024 * 1024,
        "max_member_uncompressed_bytes": 16 * 1024 * 1024,
        "max_line_bytes": 64 * 1024,
        "max_rows": 5000,
    }

    @classmethod
    def from_mapping(cls, data: Mapping[str, Any] | None) -> "AcquisitionLimits":
        source = dict(data or {})
        if not isinstance(source, dict):
            raise IngestError("acquisition_limits must be a JSON object", EXIT_USAGE)
        values: dict[str, Any] = {}
        defaults = cls()
        for field, cap in cls.HARD_CAPS.items():
            raw = source.get(field, getattr(defaults, field))
            if isinstance(raw, bool) or not isinstance(raw, int) or raw < 1:
                raise IngestError(f"acquisition_limits.{field} must be a positive integer", EXIT_USAGE)
            if raw > cap:
                raise IngestError(f"acquisition_limits.{field} exceeds hard cap {cap}", EXIT_USAGE)
            values[field] = raw
        suffixes = source.get("allowed_member_suffixes", defaults.allowed_member_suffixes)
        if (
            not isinstance(suffixes, (list, tuple))
            or not suffixes
            or any(not isinstance(item, str) or not item.startswith(".") for item in suffixes)
        ):
            raise IngestError(
                "acquisition_limits.allowed_member_suffixes must be a non-empty list of extensions",
                EXIT_USAGE,
            )
        values["allowed_member_suffixes"] = tuple(str(item).lower() for item in suffixes)
        return cls(**values)


@dataclass(frozen=True)
class SourceRow:
    """One parsed, bounded TSV row with its immutable provenance context."""

    member: str
    member_sha256: str
    archive_sha256: str
    schema: str
    encoding: str
    line_no: int
    row: dict[str, str]


def sha256_text(value: str) -> str:
    """Hash a raw source cell without normalizing or trimming it."""
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def sha256_file(path: Path, *, chunk_size: int = 65536) -> str:
    """Hash a local file in bounded chunks; never reads the whole file at once."""
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


class _BoundedStream(io.RawIOBase):
    """RawIOBase wrapper that refuses to read more than ``limit`` bytes."""

    def __init__(self, stream: Any, limit: int, label: str) -> None:
        super().__init__()
        self._stream = stream
        self._limit = limit
        self._label = label
        self.count = 0

    def readable(self) -> bool:
        return True

    def read(self, size: int = -1) -> bytes:
        if size is None or size < 0:
            size = max(1, self._limit - self.count + 1)
        chunk = self._stream.read(size)
        if chunk:
            self.count += len(chunk)
            if self.count > self._limit:
                raise ArchiveLimitError(
                    f"{self._label} exceeds {self._limit} uncompressed bytes"
                )
        return chunk

    def readinto(self, buffer: Any) -> int:
        data = self.read(len(buffer))
        if not data:
            return 0
        buffer[: len(data)] = data
        return len(data)

    def close(self) -> None:
        try:
            self._stream.close()
        finally:
            super().close()


class _PrefixedRaw(io.RawIOBase):
    """Replay a sniffed prefix before the rest of a bounded raw stream."""

    def __init__(self, prefix: bytes, stream: Any) -> None:
        super().__init__()
        self._prefix = prefix
        self._stream = stream

    def readable(self) -> bool:
        return True

    def readinto(self, buffer: Any) -> int:
        if self._prefix:
            size = min(len(buffer), len(self._prefix))
            buffer[:size] = self._prefix[:size]
            self._prefix = self._prefix[size:]
            return size
        return self._stream.readinto(buffer)

    def close(self) -> None:
        try:
            self._stream.close()
        finally:
            super().close()


def detect_encoding(prefix: bytes) -> str:
    """Strictly detect UTF-8, UTF-16LE/BE from a short prefix; reject ambiguity."""
    if prefix.startswith(b"\xef\xbb\xbf"):
        return "utf-8-sig"
    if prefix.startswith(b"\xff\xfe") or prefix.startswith(b"\xfe\xff"):
        return "utf-16"
    if len(prefix) >= 2 and prefix[0] == 0x49 and prefix[1] == 0x00:
        return "utf-16-le"
    if len(prefix) >= 2 and prefix[0] == 0x00 and prefix[1] == 0x49:
        return "utf-16-be"
    try:
        prefix.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ArchiveSchemaError("ambiguous or unsupported TSV encoding") from exc
    return "utf-8"


def _text_stream(raw: Any, limit: int, label: str) -> tuple[Any, str]:
    prefix = raw.read(4)
    if not prefix:
        raise ArchiveSchemaError(f"empty TSV stream: {label}")
    encoding = detect_encoding(prefix)
    text = io.TextIOWrapper(
        _BoundedStream(_PrefixedRaw(prefix, raw), limit, label),
        encoding=encoding, errors="strict", newline="",
    )
    return text, encoding


def assert_offline_plan(plan: Mapping[str, Any]) -> dict[str, Any]:
    """Fail closed unless the acquisition plan is explicitly disarmed."""
    if plan.get("activation") != "FORBIDDEN" or plan.get("network_calls") != 0:
        raise AcquisitionGateError("plan is not fail-closed")
    url = plan.get("source_url")
    host = source_host(url) if url else None
    if url and host is None:
        raise AcquisitionGateError("unsafe source URL")
    return {
        "activation": "FORBIDDEN",
        "network_calls": 0,
        "source_activation": False,
        "source_host": host,
    }


def load_config(path: Path, root: Path) -> tuple[dict[str, Any], AcquisitionLimits]:
    """Load a local, versioned, explicitly disarmed ingestion config."""
    candidate = path if path.is_absolute() else root / path
    resolved = candidate.resolve()
    if not resolved.is_relative_to(root.resolve()):
        raise IngestError("ingest config must live inside the repository", EXIT_USAGE)
    if not resolved.is_file():
        raise IngestError(f"ingest config not found: {path}", EXIT_USAGE)
    data = json.loads(resolved.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("schema_version") != REPORT_SCHEMA_VERSION:
        raise IngestError("ingest config must be a version 1 JSON object", EXIT_USAGE)
    for field in CONFIG_FIELDS:
        if not str(data.get(field) or "").strip():
            raise IngestError(f"ingest config missing required field: {field}", EXIT_USAGE)
    year = data.get("dataset_year")
    if isinstance(year, bool) or not isinstance(year, int) or not 2017 <= year <= 2026:
        raise IngestError("dataset_year must be an integer in 2017..2026", EXIT_USAGE)
    snapshot = str(data["snapshot_id"]).strip()
    if any(char in snapshot for char in ("\\", "/", "..", "\x00")):
        raise IngestError("snapshot_id must be a plain file-safe token", EXIT_USAGE)
    data["snapshot_id"] = snapshot
    data.setdefault("activation", "FORBIDDEN")
    data.setdefault("network_calls", 0)
    assert_offline_plan(data)
    if data.get("source_url") and source_host(data["source_url"]) is None:
        raise AcquisitionGateError("unsafe source URL")
    limits = AcquisitionLimits.from_mapping(data.get("acquisition_limits"))
    return data, limits


def safe_output_dir(path: Path, root: Path) -> Path:
    """Allow only explicit staging/report dirs, never catalog/variants."""
    resolved = path.resolve()
    catalog = (root / "catalog" / "variants").resolve()
    if resolved == catalog or resolved.is_relative_to(catalog):
        raise IngestError("output directory must not be catalog/variants", EXIT_UNSAFE_PATH)
    allowed = (
        (root / PROPOSALS_RELATIVE).resolve(),
        (root / FIXTURE_OUTPUT_RELATIVE).resolve(),
    )
    if not any(resolved == base or resolved.is_relative_to(base) for base in allowed):
        raise IngestError(
            "output must be under docs/data-sources/proposals or "
            "tests/fixtures/eea_archive/output",
            EXIT_UNSAFE_PATH,
        )
    return resolved


def safe_report_path_checked(path: Path, root: Path) -> Path:
    """Reuse the bulk-ingest catalog guard, then apply the staging policy."""
    return safe_output_dir(safe_report_path(path, root), root)


def detect_schema(header_line: str) -> str:
    """Detect a known EEA schema from the header; reject anything else."""
    columns = tuple(header_line.lstrip("\ufeff").rstrip("\r\n").split("\t"))
    for name, expected in HEADERS.items():
        if columns == expected:
            return name
    raise ArchiveSchemaError(
        f"unknown EEA archive schema: {len(columns)} columns, header={columns[:4]}..."
    )


def validate_member(info: zipfile.ZipInfo, limits: AcquisitionLimits) -> None:
    """Reject traversal names, symlinks, encryption and unsafe compression."""
    name = info.filename
    if not name or "\x00" in name or "\\" in name:
        raise ArchiveUnsafeError(f"unsafe archive member name: {name!r}")
    normalized = name.replace("\\", "/")
    parts = normalized.split("/")
    if (
        normalized.startswith("/")
        or any(part == ".." for part in parts)
        or any(part == "" for part in parts[:-1])
        or (parts and len(parts[0]) >= 2 and parts[0][1] == ":")
    ):
        raise ArchiveUnsafeError(f"unsafe archive member name: {name!r}")
    mode = info.external_attr >> 16
    if stat.S_ISLNK(mode):
        raise ArchiveUnsafeError(f"symlink archive member rejected: {name!r}")
    if info.flag_bits & 0x1:
        raise ArchiveUnsafeError(f"encrypted archive member rejected: {name!r}")
    if info.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
        raise ArchiveUnsafeError(f"unsupported compression for member: {name!r}")


def _member_sha256(zf: zipfile.ZipFile, info: zipfile.ZipInfo, limit: int) -> str:
    """Hash one member in chunks; bounded and never a whole-member read."""
    digest = hashlib.sha256()
    count = 0
    with zf.open(info) as handle:
        while True:
            chunk = handle.read(65536)
            if not chunk:
                break
            count += len(chunk)
            if count > limit:
                raise ArchiveLimitError(f"{info.filename} exceeds {limit} uncompressed bytes")
            digest.update(chunk)
    return digest.hexdigest()


def _parse_row(columns: tuple[str, ...], line: str, member: str, line_no: int) -> dict[str, str]:
    parts = line.rstrip("\r\n").split("\t")
    if len(parts) > len(columns):
        raise ArchiveSchemaError(
            f"{member}:{line_no} has {len(parts)} cells; header declares {len(columns)}"
        )
    parts.extend([""] * (len(columns) - len(parts)))
    return dict(zip(columns, parts))


def stream_rows(
    archive: Path,
    limits: AcquisitionLimits,
    archive_sha256: str,
) -> Iterator[SourceRow]:
    """Stream bounded, decoded TSV rows from a local ZIP archive.

    The member is decoded with ``utf-16-le`` through ``TextIOWrapper`` and read
    one line at a time. ``ZipFile.read`` (a whole-member read) is never called.
    """
    with zipfile.ZipFile(archive) as zf:
        infos = zf.infolist()
        if len(infos) > limits.max_entries:
            raise ArchiveLimitError(f"archive has {len(infos)} entries; limit is {limits.max_entries}")
        total_uncompressed = 0
        total_rows = 0
        detected: set[str] = set()
        for info in infos:
            validate_member(info, limits)
            total_uncompressed += info.file_size
            if total_uncompressed > limits.max_total_uncompressed_bytes:
                raise ArchiveLimitError(
                    f"archive exceeds {limits.max_total_uncompressed_bytes} uncompressed bytes"
                )
            if info.is_dir() or not info.filename.lower().endswith(limits.allowed_member_suffixes):
                continue
            member_sha256 = _member_sha256(zf, info, limits.max_member_uncompressed_bytes)
            with zf.open(info) as raw:
                text, encoding = _text_stream(raw, info.file_size, info.filename)
                with text:
                    header_line = text.readline()
                    if not header_line:
                        raise ArchiveSchemaError(f"empty TSV member: {info.filename}")
                    schema = detect_schema(header_line)
                    detected.add(schema)
                    if len(detected) != 1:
                        raise ArchiveSchemaError("archive mixes incompatible EEA schemas")
                    columns = HEADERS[schema]
                    for line_no, line in enumerate(text, start=2):
                        if len(line.encode("utf-8")) > limits.max_line_bytes:
                            raise ArchiveLimitError(
                                f"{info.filename}:{line_no} exceeds {limits.max_line_bytes} bytes"
                            )
                        if not line.strip("\r\n\t "):
                            continue
                        total_rows += 1
                        if total_rows > limits.max_rows:
                            raise ArchiveLimitError(
                                f"archive exceeds {limits.max_rows} rows; stop before ingestion"
                            )
                        yield SourceRow(
                            member=info.filename,
                            member_sha256=member_sha256,
                            archive_sha256=archive_sha256,
                            schema=schema,
                            encoding=encoding,
                            line_no=line_no,
                            row=_parse_row(columns, line, info.filename, line_no),
                        )


def stream_staged_rows(
    extracted: Path,
    limits: AcquisitionLimits,
    archive_sha256: str,
    member_sha256: str,
) -> Iterator[SourceRow]:
    """Stream an already-extracted TSV with the same bounds and schema checks."""
    if not extracted.is_file():
        raise ArchiveLimitError("staged TSV is missing")
    size = extracted.stat().st_size
    if size > limits.max_member_uncompressed_bytes:
        raise ArchiveLimitError("staged TSV exceeds the member byte limit")
    total_rows = 0
    with extracted.open("rb") as raw:
        text, encoding = _text_stream(raw, size, extracted.name)
        with text:
            header_line = text.readline()
            if not header_line:
                raise ArchiveSchemaError(f"empty staged TSV: {extracted.name}")
            schema = detect_schema(header_line)
            columns = HEADERS[schema]
            for line_no, line in enumerate(text, start=2):
                if len(line.encode("utf-8")) > limits.max_line_bytes:
                    raise ArchiveLimitError(
                        f"{extracted.name}:{line_no} exceeds {limits.max_line_bytes} bytes"
                    )
                if not line.strip("\r\n\t "):
                    continue
                total_rows += 1
                if total_rows > limits.max_rows:
                    raise ArchiveLimitError(
                        f"staged TSV exceeds {limits.max_rows} rows; stop before ingestion"
                    )
                yield SourceRow(
                    member=extracted.name,
                    member_sha256=member_sha256,
                    archive_sha256=archive_sha256,
                    schema=schema,
                    encoding=encoding,
                    line_no=line_no,
                    row=_parse_row(columns, line, extracted.name, line_no),
                )


def resolve_status(source: SourceRow) -> tuple[str, str, list[str]]:
    """Return (status code, status basis, rejection reasons)."""
    if source.schema == SCHEMA_V1:
        # No Status column exists in the 32-column schema. Fail conservative:
        # such rows are provisional-by-absence and never called final.
        return "P", "absent_conservative_provisional", []
    code = source.row.get("Status", "").strip().upper()
    if code not in STATUS_CODES:
        return "", "", [f"unknown Status code: {code!r}"]
    return code, "source_status_column", []


def parse_registration_proxy(source: SourceRow) -> tuple[int, bool, list[str]]:
    """Read the documented proxy column; never infer one row = one car."""
    raw = (source.row.get(REGISTRATION_PROXY_COLUMN) or "").strip()
    if not raw:
        return 0, True, []
    if not raw.isdigit():
        return 0, False, [f"invalid {REGISTRATION_PROXY_COLUMN} proxy: {raw!r}"]
    return int(raw), False, []


def _get_path(obj: Any, path: str) -> Any:
    value = obj
    for part in path.split("."):
        if not isinstance(value, dict) or part not in value:
            return None
        value = value[part]
    return value


def build_field_provenance(
    artifact: dict[str, Any],
    source: SourceRow,
    snapshot_id: str,
    dataset_year: int,
) -> dict[str, dict[str, Any]]:
    """Attach raw SHA-256, snapshot id and record id to every mapped field."""
    provenance: dict[str, dict[str, Any]] = {}
    for path, column in FIELD_COLUMNS.items():
        if path == "variant.source_fields.co2_g_per_km":
            basis = _get_path(artifact, "variant.source_fields.co2_basis")
            column = {"wltp": "Ewltp (g/km)", "nedc": "Enedc (g/km)"}.get(basis, "")
        if path in ("eea_status", "normalized_identity.canonical_key") and source.schema == SCHEMA_V1:
            column = "" if path == "eea_status" else column
        value = _get_path(artifact, path)
        if value is None and path not in ("registration_proxy.count", "eea_status"):
            continue
        columns = column.split("|") if column else []
        # A composite field hashes every source cell it depends on, in order.
        raw = "\t".join(source.row.get(item, "") for item in columns)
        entry = {
            "source_column": column or None,
            "raw_sha256": sha256_text(raw),
            "snapshot_id": snapshot_id,
            "record_id": source.row.get("ID", ""),
            "archive_sha256": source.archive_sha256,
            "member_sha256": source.member_sha256,
        }
        if len(columns) > 1:
            entry["source_columns"] = columns
        if path in FIELD_DERIVATIONS:
            entry["derivation"] = FIELD_DERIVATIONS[path]
        elif not column:
            entry["derivation"] = "computed"
        if path in ("variant.extensions.eea_dataset_year", "variant.registration.dataset_year_proxy"):
            entry["raw_sha256"] = sha256_text(str(dataset_year))
        provenance[path] = entry
    if _get_path(artifact, "variant.registration.first_registration_date") is not None:
        # Mapper versions before #227 wrote the reporting year here. It is a
        # dataset-year proxy, never an actual first-registration date (#228).
        provenance["registration.first_registration_date"] = {
            "source_column": None,
            "raw_sha256": sha256_text(str(dataset_year)),
            "snapshot_id": snapshot_id,
            "record_id": source.row.get("ID", ""),
            "archive_sha256": source.archive_sha256,
            "member_sha256": source.member_sha256,
            "derivation": "config.dataset_year (reporting-year proxy, not a first-registration date)",
            "is_first_registration_date": False,
        }
    return provenance


def build_artifact(
    source: SourceRow,
    config: dict[str, Any],
    status_code: str,
    status_basis: str,
    proxy_count: int,
    proxy_missing: bool,
) -> dict[str, Any]:
    """Map one row to a proposal-only artifact with normalized identity."""
    year = int(config["dataset_year"])
    adapter = map_row(source.row, year, None)
    legacy = map_record(source.row)
    if legacy["variant_id"] != adapter["variant_id"]:
        raise ArchiveSchemaError("32-column and adapter mappers disagree on variant_id")

    proposal = build_proposal(adapter, year=year, findings=[], dataset_year=year)
    variant = proposal["variant"]
    normalized = normalize_identity(
        {
            "identity": {
                "make": variant["identity"].get("make"),
                "model": variant["identity"].get("model"),
                "variant_name": variant["identity"].get("variant_name"),
                "variant_slug": adapter["source_fields"].get("variant"),
                "powertrain": variant["identity"].get("powertrain"),
                "model_year_from": year,
            }
        },
        str(variant["variant_id"]),
    )
    proposal["normalized_identity"] = {
        "make": normalized["make_slug"],
        "model": normalized["model_slug"],
        "variant": normalized["variant_slug"],
        "canonical_key": normalized["canonical_key"],
        "generation": normalized["generation_slug"],
        "powertrain": normalized["powertrain"],
        "function": "catalog_quality.normalize_identity",
    }
    proposal["eea_status"] = STATUS_CODES[status_code]
    proposal["eea_status_code"] = status_code
    proposal["eea_status_basis"] = status_basis
    proposal["registration_proxy"] = {
        "column": REGISTRATION_PROXY_COLUMN,
        "count": proxy_count,
        "missing": proxy_missing,
        "documentation": REGISTRATION_PROXY_DOC,
        "one_row_equals_one_car": False,
    }
    proposal["archive"] = {
        "member": source.member,
        "member_sha256": source.member_sha256,
        "archive_sha256": source.archive_sha256,
        "line_no": source.line_no,
        "schema": source.schema,
        "encoding": source.encoding,
    }
    provenance = proposal.setdefault("provenance", {})
    provenance.update({
        "snapshot_id": config["snapshot_id"],
        "archive_sha256": source.archive_sha256,
        "member_sha256": source.member_sha256,
        "archive_schema": source.schema,
        "status_code": status_code,
        "status_basis": status_basis,
        "network_calls": 0,
    })
    proposal["field_provenance"] = build_field_provenance(
        proposal, source, str(config["snapshot_id"]), year
    )
    proposal["catalog_written"] = False
    proposal["ingestion_mode"] = "STAGING_ONLY"
    return proposal


def _build_report(
    rows: Iterator[SourceRow],
    *,
    config: dict[str, Any],
    limits: AcquisitionLimits,
    destination: Path,
    report_location: Path,
    archive_info: dict[str, Any],
    offline: dict[str, Any],
) -> dict[str, Any]:
    """Run the bounded status/dedup pipeline over an iterable of source rows."""
    artifacts: dict[str, list[dict[str, Any]]] = {"final": [], "provisional": []}
    rejections: list[dict[str, Any]] = []
    registration_by_status: dict[str, int] = defaultdict(int)
    registration_by_identity: dict[str, int] = defaultdict(int)
    seen_by_status: dict[str, str] = {}
    detected_schemas: set[str] = set()
    rows_read = 0

    for source in rows:
        rows_read += 1
        detected_schemas.add(source.schema)
        reasons: list[str] = []
        code, basis, status_reasons = resolve_status(source)
        reasons.extend(status_reasons)
        proxy_count, proxy_missing, proxy_reasons = parse_registration_proxy(source)
        reasons.extend(proxy_reasons)
        if reasons:
            rejections.append({
                "member": source.member,
                "line_no": source.line_no,
                "record_id": source.row.get("ID", ""),
                "reasons": reasons,
            })
            continue
        artifact = build_artifact(
            source, config, code, basis, proxy_count, proxy_missing
        )
        label = STATUS_CODES[code]
        identity_key = str(artifact["normalized_identity"]["canonical_key"])
        record_id = str(source.row.get("ID", ""))
        dedup_key = f"{record_id}|{identity_key}"
        previous_status = seen_by_status.get(dedup_key)
        if previous_status is not None:
            reasons.append(
                "duplicate_record" if previous_status == label
                else f"status_conflict:{previous_status}"
            )
        if reasons:
            rejections.append({
                "member": source.member,
                "line_no": source.line_no,
                "record_id": record_id,
                "reasons": reasons,
            })
            continue
        seen_by_status[dedup_key] = label
        artifacts[label].append(artifact)
        registration_by_status[label] += proxy_count
        registration_by_identity[identity_key] += proxy_count

    if len(detected_schemas) > 1:
        raise ArchiveSchemaError("archive mixes incompatible EEA schemas")
    schema_name = next(iter(detected_schemas), "unknown")
    destination.mkdir(parents=True, exist_ok=True)
    artifact_paths: dict[str, str] = {}
    for label, records in artifacts.items():
        path = destination / (
            f"{config['snapshot_id']}.{schema_name}.{label}.jsonl"
        )
        with path.open("w", encoding="utf-8", newline="\n") as handle:
            for record in records:
                handle.write(json.dumps(record, sort_keys=True, ensure_ascii=False) + "\n")
        artifact_paths[label] = str(path)

    report = {
        "schema_version": REPORT_SCHEMA_VERSION,
        "tool": "eea_archive_ingest",
        "source": {
            "source_name": config["source_name"],
            "source_url": config.get("source_url"),
            "license": config.get("license"),
            "dataset_year": config["dataset_year"],
            "snapshot_id": config["snapshot_id"],
        },
        "archive": archive_info,
        "acquisition": {
            "offline_plan": offline,
            "limits": asdict(limits),
        },
        "counts": {
            "rows_read": rows_read,
            "final": len(artifacts["final"]),
            "provisional": len(artifacts["provisional"]),
            "rejected": len(rejections),
            "catalog_variants_written": 0,
        },
        "status_separation": {
            "codes": STATUS_CODES,
            "mixed": False,
            "final_artifact": artifact_paths["final"],
            "provisional_artifact": artifact_paths["provisional"],
        },
        "registration_proxy": {
            "column": REGISTRATION_PROXY_COLUMN,
            "documentation": REGISTRATION_PROXY_DOC,
            "one_row_equals_one_car": False,
            "vehicle_rows_expanded": 0,
            "sum_by_status": dict(sorted(registration_by_status.items())),
            "sum_by_canonical_identity": dict(sorted(registration_by_identity.items())),
        },
        "normalized_identity": {
            "function": "catalog_quality.normalize_identity",
            "distinct_canonical_keys": len(registration_by_identity),
        },
        "rejections": rejections,
        "output_dir": str(destination),
        "report_path": str(report_location),
        "gates": {
            "network_access": False,
            "source_activation": False,
            "catalog_write": False,
            "archive_header_validated": True,
        },
    }
    report_location.parent.mkdir(parents=True, exist_ok=True)
    report_location.write_text(
        json.dumps(report, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return report


def run_ingest(
    *,
    root: Path,
    archive: Path,
    config: dict[str, Any],
    limits: AcquisitionLimits,
    output_dir: Path,
    report_path: Path,
) -> dict[str, Any]:
    """Execute one offline ZIP ingestion pass and return a report."""
    offline = assert_offline_plan(config)
    archive_path = archive if archive.is_absolute() else root / archive
    if not archive_path.is_file():
        raise IngestError(f"archive not found: {archive}", EXIT_READ)
    archive_size = archive_path.stat().st_size
    if archive_size > limits.max_archive_bytes:
        raise ArchiveLimitError(
            f"archive exceeds {limits.max_archive_bytes} bytes; refusal is fail-closed"
        )
    destination = safe_output_dir(output_dir, root)
    report_location = safe_report_path_checked(report_path, root)
    archive_sha256 = sha256_file(archive_path)
    archive_info = {
        "mode": "archive",
        "path": str(archive_path),
        "size_bytes": archive_size,
        "sha256": archive_sha256,
    }
    return _build_report(
        stream_rows(archive_path, limits, archive_sha256),
        config=config, limits=limits, destination=destination,
        report_location=report_location, archive_info=archive_info, offline=offline,
    )


def _no_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def _sha256_bounded(path: Path, limit: int) -> tuple[str, int]:
    """Hash at most limit+1 bytes and reject oversize input before full processing."""
    if not path.is_file():
        raise IngestError(f"staged file is missing: {path.name}", EXIT_READ)
    digest = hashlib.sha256()
    count = 0
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(65536)
            if not chunk:
                break
            count += len(chunk)
            if count > limit:
                raise IngestError("staged file exceeds its configured byte limit", EXIT_READ)
            digest.update(chunk)
    return digest.hexdigest(), count


def _bounded_token(value: Any, field: str, *, max_length: int = 256) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > max_length:
        raise IngestError(f"staged manifest {field} is missing or invalid", EXIT_USAGE)
    return value.strip()


def _inside_root(path: Path, root: Path) -> Path:
    resolved = path.resolve()
    if not resolved.is_relative_to(root.resolve()):
        raise IngestError("staged manifest path escapes the repository", EXIT_UNSAFE_PATH)
    return resolved


def load_staged_manifest(path: Path, root: Path,
                         limits: AcquisitionLimits) -> dict[str, Any]:
    """Validate bounded manifest/archive/extracted/receipt evidence before use."""
    resolved = _inside_root(path if path.is_absolute() else root / path, root)
    if not resolved.is_file():
        raise IngestError("staged manifest is missing", EXIT_USAGE)
    with resolved.open("rb") as handle:
        raw = handle.read(MAX_STAGED_MANIFEST_BYTES + 1)
    if not 0 < len(raw) <= MAX_STAGED_MANIFEST_BYTES:
        raise IngestError("staged manifest is missing or oversized", EXIT_USAGE)
    try:
        manifest = json.loads(raw.decode("utf-8"), object_pairs_hook=_no_duplicate_keys)
    except (UnicodeError, ValueError) as exc:
        raise IngestError("staged manifest is not readable JSON", EXIT_USAGE) from exc
    if not isinstance(manifest, dict) or manifest.get("schema_version") != 1:
        raise IngestError("staged manifest must be a version 1 JSON object", EXIT_USAGE)
    snapshot_id = _bounded_token(manifest.get("snapshot_id"), "snapshot_id")
    archive = manifest.get("archive")
    extracted = manifest.get("extracted")
    extraction = manifest.get("extraction")
    if not all(isinstance(item, dict) for item in (archive, extracted, extraction)):
        raise IngestError("staged manifest archive/extracted/extraction blocks are required", EXIT_USAGE)
    archive_path = _inside_root(root / _bounded_token(archive.get("path"), "archive.path"), root)
    extracted_path = _inside_root(root / _bounded_token(extracted.get("path"), "extracted.path"), root)
    receipt_path = _inside_root(root / _bounded_token(extraction.get("receipt_path"), "extraction.receipt_path"), root)
    archive_sha = _bounded_token(archive.get("sha256"), "archive.sha256", max_length=64)
    extracted_sha = _bounded_token(extracted.get("sha256"), "extracted.sha256", max_length=64)
    receipt_sha = _bounded_token(extraction.get("receipt_sha256"), "extraction.receipt_sha256", max_length=64)
    for label, digest in (("archive", archive_sha), ("extracted", extracted_sha),
                          ("receipt", receipt_sha)):
        if len(digest) != 64 or any(char not in "0123456789abcdef" for char in digest):
            raise IngestError(f"staged {label} digest is malformed", EXIT_USAGE)
    archive_size = archive.get("size_bytes")
    extracted_size = extracted.get("size_bytes")
    if not isinstance(archive_size, int) or archive_size < 1:
        raise IngestError("staged archive size is invalid", EXIT_USAGE)
    if not isinstance(extracted_size, int) or extracted_size < 1:
        raise IngestError("staged extracted size is invalid", EXIT_USAGE)
    if archive_size > limits.max_archive_bytes:
        raise IngestError("staged archive exceeds the archive byte limit", EXIT_READ)
    if extracted_size > limits.max_member_uncompressed_bytes:
        raise IngestError("staged extracted file exceeds the member byte limit", EXIT_READ)
    actual_archive_sha, actual_archive_size = _sha256_bounded(archive_path, limits.max_archive_bytes)
    actual_extracted_sha, actual_extracted_size = _sha256_bounded(
        extracted_path, limits.max_member_uncompressed_bytes)
    actual_receipt_sha, receipt_size = _sha256_bounded(receipt_path, MAX_RECEIPT_BYTES)
    if actual_archive_sha != archive_sha or actual_archive_size != archive_size:
        raise IngestError("staged archive digest or size does not match the manifest", EXIT_READ)
    if actual_extracted_sha != extracted_sha or actual_extracted_size != extracted_size:
        raise IngestError("staged extracted digest or size does not match the manifest", EXIT_READ)
    if actual_receipt_sha != receipt_sha:
        raise IngestError("staged extraction receipt digest does not match the manifest", EXIT_READ)
    with receipt_path.open("rb") as handle:
        receipt_raw = handle.read(MAX_RECEIPT_BYTES + 1)
    if not 0 < len(receipt_raw) <= MAX_RECEIPT_BYTES:
        raise IngestError("staged extraction receipt is missing or oversized", EXIT_READ)
    try:
        receipt = json.loads(receipt_raw.decode("utf-8"),
                             object_pairs_hook=_no_duplicate_keys)
    except (UnicodeError, ValueError) as exc:
        raise IngestError("staged extraction receipt is not structured JSON", EXIT_READ) from exc
    required = {"archive_sha256", "extracted_sha256", "snapshot_id", "tool", "version"}
    if not isinstance(receipt, dict) or set(receipt) != required:
        raise IngestError("staged extraction receipt fields are invalid", EXIT_READ)
    if (receipt.get("archive_sha256") != archive_sha
            or receipt.get("extracted_sha256") != extracted_sha
            or receipt.get("snapshot_id") != snapshot_id):
        raise IngestError("staged extraction receipt does not bind archive, extracted file and snapshot", EXIT_READ)
    tool = _bounded_token(extraction.get("tool"), "extraction.tool", max_length=128)
    version = _bounded_token(extraction.get("version"), "extraction.version", max_length=64)
    if receipt.get("tool") != tool or receipt.get("version") != version:
        raise IngestError("staged extraction receipt tool/version does not match the manifest", EXIT_READ)
    return {
        "snapshot_id": snapshot_id,
        "archive_path": archive_path,
        "archive_sha256": archive_sha,
        "archive_size": archive_size,
        "extracted_path": extracted_path,
        "extracted_sha256": extracted_sha,
        "extracted_size": extracted_size,
        "receipt_path": receipt_path,
        "receipt_sha256": receipt_sha,
        "receipt_size": receipt_size,
        "tool": tool,
        "version": version,
        "digest_consistency": "MATCH",
        "extraction_provenance_verified": False,
    }


def run_staged_ingest(
    *,
    root: Path,
    manifest_path: Path,
    config: dict[str, Any],
    limits: AcquisitionLimits,
    output_dir: Path,
    report_path: Path,
) -> dict[str, Any]:
    """Ingest an already-extracted TSV with bound archive/receipt evidence."""
    offline = assert_offline_plan(config)
    evidence = load_staged_manifest(manifest_path, root, limits)
    if evidence["snapshot_id"] != config["snapshot_id"]:
        raise IngestError("staged manifest snapshot does not match the ingest config", EXIT_USAGE)
    destination = safe_output_dir(output_dir, root)
    report_location = safe_report_path_checked(report_path, root)
    archive_info = {
        "mode": "staged_tsv",
        "path": str(evidence["archive_path"]),
        "size_bytes": evidence["archive_size"],
        "sha256": evidence["archive_sha256"],
        "extracted_member": str(evidence["extracted_path"]),
        "extracted_size_bytes": evidence["extracted_size"],
        "extracted_sha256": evidence["extracted_sha256"],
        "extraction_receipt": str(evidence["receipt_path"]),
        "extraction_receipt_sha256": evidence["receipt_sha256"],
        "extraction_tool": evidence["tool"],
        "extraction_version": evidence["version"],
        "extraction_receipt_size_bytes": evidence["receipt_size"],
        "digest_consistency": evidence["digest_consistency"],
        "extraction_provenance_verified": evidence["extraction_provenance_verified"],
        "real_format_verification": "UNRESOLVED_2024_2025",
        "untracked_extraction": False,
    }
    return _build_report(
        stream_staged_rows(evidence["extracted_path"], limits,
                           evidence["archive_sha256"], evidence["extracted_sha256"]),
        config=config, limits=limits, destination=destination,
        report_location=report_location, archive_info=archive_info, offline=offline,
    )


def source_schema_name(records: list[dict[str, Any]]) -> str:
    """Return the single detected schema name for a status partition."""
    values = {str(record["archive"]["schema"]) for record in records}
    if len(values) != 1:
        raise ArchiveSchemaError("a status partition mixes EEA schema versions")
    return next(iter(values))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", help="local EEA ZIP archive (or use --staged-manifest)")
    parser.add_argument("--staged-manifest", help="dependency-free extraction manifest JSON")
    parser.add_argument("--config", required=True, help="local version 1 ingest config JSON")
    parser.add_argument("--output-dir", required=True, help="explicit staging/report directory")
    parser.add_argument("--report", default=None, help="report JSON path (default: inside output dir)")
    args = parser.parse_args(argv)
    if bool(args.archive) == bool(args.staged_manifest):
        print("error: provide exactly one of --archive or --staged-manifest", file=sys.stderr)
        return EXIT_USAGE

    try:
        config, limits = load_config(Path(args.config), ROOT)
        archive = Path(args.archive) if args.archive else None
        output_dir = Path(args.output_dir)
        if not output_dir.is_absolute():
            output_dir = ROOT / output_dir
        report_path = Path(args.report) if args.report else output_dir / f"{config['snapshot_id']}.report.json"
        if not report_path.is_absolute():
            report_path = ROOT / report_path
        if args.staged_manifest:
            report = run_staged_ingest(
                root=ROOT,
                manifest_path=Path(args.staged_manifest),
                config=config,
                limits=limits,
                output_dir=output_dir,
                report_path=report_path,
            )
        else:
            report = run_ingest(
                root=ROOT,
                archive=archive,
                config=config,
                limits=limits,
                output_dir=output_dir,
                report_path=report_path,
            )
    except AcquisitionGateError as exc:
        print(f"error: acquisition gate: {exc}", file=sys.stderr)
        return EXIT_GATE
    except IngestError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return exc.code
    except (OSError, ValueError, UnicodeError, zipfile.BadZipFile) as exc:
        print(f"error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return EXIT_READ

    counts = report["counts"]
    print(
        f"schema={report['archive']['sha256'][:12]} rows={counts['rows_read']} "
        f"final={counts['final']} provisional={counts['provisional']} "
        f"rejected={counts['rejected']} catalog_variants_written=0 "
        f"report={report['report_path']}"
    )
    return EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())
