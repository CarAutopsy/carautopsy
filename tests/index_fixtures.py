"""Synthetic fixtures for the v2.1 master tests. Make is always ``test``."""
import hashlib
import sqlite3
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import index_db  # noqa: E402

AS_OF = date(2026, 12, 11)
SOURCE = "https://example.test/source"
VALUES = (("dimensions.own_weight_kg", "1800", "at_statutory_eigengewicht_kg"),
          ("dimensions.max_permissible_mass_kg", "2300", None),
          ("performance.electric_motor_continuous_power_w", "100000", "homologated_30_min_w"),
          ("energy.consumption_wh_km.real_world", "170", None),
          ("emissions.co2_wltp_gpkm", "0", None))
IDENTITY = (("make", "make"), ("make_slug", "make_slug"), ("model", "model"), ("model_slug", "model_slug"),
            ("generation", "generation"), ("generation_slug", "generation_slug"), ("variant_slug", "variant_slug"),
            ("variant_name", "variant_slug"), ("trim", "trim_label"), ("body_style", "body_style"),
            ("powertrain", "powertrain"), ("vehicle_class", "vehicle_class"), ("drivetrain", "drivetrain"))
ORDERABLE = dict(valid_from_basis="stated", availability="orderable", valid_to="2026-12-31")


def insert(conn, table, **values):
    columns = ", ".join(values)
    marks = ", ".join("?" * len(values))
    return conn.execute(f"INSERT INTO {table} ({columns}) VALUES ({marks})", tuple(values.values())).lastrowid


def master(directory) -> Path:
    path = Path(directory) / "master.sqlite3"
    index_db.migrate(path)
    index_db.provision_issuer_authority(path, scope="isolated_test")
    return path


def config(conn, ca_id, variant="rwd", **overrides):
    values = dict(ca_id=ca_id, make="test", make_slug="test", model="Model A", model_slug="model-a",
                  generation="Gen1", generation_slug="gen1", variant_slug=variant, trim_label=variant,
                  powertrain="bev", drivetrain="RWD", prod_from="2025-01", record_status="engine_accepted")
    values.update(overrides)
    insert(conn, "vehicle_config", **values)


def assertion(conn, ca_id, field, value, **overrides):
    values = dict(ca_id=ca_id, field_name=field, value_text=value, status="approximate",
                  confidence="official_manufacturer", source_url=SOURCE, source_date="2026-01-01",
                  rights_status="open", source_licence="CC0 1.0", is_selected=1)
    values.update(overrides)
    return insert(conn, "source_assertions", **values)


def offer(conn, ca_id, **overrides):
    values = dict(ca_id=ca_id, market="AT", currency="EUR", list_price_gross_minor=4000000,
                  price_tier="approximate", valid_from="2026-01-01", source_url=SOURCE,
                  source_licence="CC0 1.0", rights_status="open", tco_ready=1)
    values.update(overrides)
    return insert(conn, "market_offer", **values)


def complete(path, variant="rwd", *, rights=None, offers=({},), **config_overrides) -> str:
    """One exportable synthetic configuration."""
    ca_id = index_db.mint(path)
    conn = index_db.connect(path)
    try:
        config(conn, ca_id, variant, **config_overrides)
        for field, value, basis in VALUES:
            assertion(conn, ca_id, field, value, measurement_basis=basis, **(rights or {}))
        row = dict(conn.execute("SELECT * FROM vehicle_config WHERE ca_id = ?", (ca_id,)).fetchone())
        for name, column in IDENTITY:
            if row[column] is not None:
                assertion(conn, ca_id, f"identity.{name}", row[column], **(rights or {}))
        for item in offers:
            offer(conn, ca_id, **{**ORDERABLE, **(rights or {}), **item})
    finally:
        conn.close()
    return ca_id


def inventory(directory, rows=("test.a", "test.b", "test.c"), *, power=100, name="inventory.db") -> Path:
    path = Path(directory) / name
    conn = sqlite3.connect(str(path))
    conn.executescript(
        "CREATE TABLE configurations (config_id TEXT PRIMARY KEY, make TEXT, power INTEGER);"
        "CREATE TABLE conflicts (config_id TEXT, field_name TEXT);"
        "CREATE TABLE configuration_identifier_links (config_id TEXT, rights_status TEXT);")
    conn.executemany("INSERT INTO configurations VALUES (?, 'test', ?)", [(row, power) for row in rows])
    if "test.b" in rows:
        conn.execute("INSERT INTO conflicts VALUES ('test.b', 'power')")
    conn.execute("INSERT INTO configuration_identifier_links VALUES ('test.a', 'research_only')")
    conn.commit()
    conn.close()
    return path


def digest(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()
