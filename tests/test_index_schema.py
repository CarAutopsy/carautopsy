import json
import sqlite3
import tempfile
from pathlib import Path

import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build_canonical_index import build

TEMPLATE_PATH = ROOT / "catalog" / "variants" / "tesla.model-y.hinterradantrieb.rwd.json"
SCHEMA_PATH = ROOT / "db" / "carautopsy_index_v2.sql"


def load_schema(conn):
    conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))


def make_db(path):
    conn = sqlite3.connect(str(path))
    load_schema(conn)
    conn.commit()
    return conn


class TestIndexSchema:
    def test_a_schema_creates_on_empty_db(self):
        with tempfile.TemporaryDirectory() as td:
            db = Path(td) / "empty.db"
            conn = sqlite3.connect(str(db))
            load_schema(conn)
            conn.commit()
            tables = {r[0] for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()}
            assert {"vehicle_config", "vehicle_crosswalk", "market_offer", "field_provenance", "schema_meta"}.issubset(tables)
            conn.close()

    def test_b_year_query_returns_expected_configs(self):
        with tempfile.TemporaryDirectory() as td:
            db = Path(td) / "t.db"
            conn = make_db(db)
            conn.execute(
                "INSERT INTO vehicle_config (ca_id, make, make_slug, model, model_slug, generation, "
                "generation_slug, variant_slug, trim_label, powertrain, drivetrain, prod_from, prod_to, record_status) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("ca.test.model-a.gen1.rwd", "test", "test", "Model A", "model-a", "Gen1", "gen1",
                 "rwd", "Gen1 RWD", "bev", "RWD", "2023-01", "2025-06", "engine_accepted"),
            )
            conn.execute(
                "INSERT INTO vehicle_config (ca_id, make, make_slug, model, model_slug, generation, "
                "generation_slug, variant_slug, trim_label, powertrain, drivetrain, prod_from, prod_to, record_status) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("ca.test.model-a.gen2.rwd", "test", "test", "Model A", "model-a", "Gen2", "gen2",
                 "rwd", "Gen2 RWD", "bev", "RWD", "2025-07", None, "engine_accepted"),
            )
            conn.execute(
                "INSERT INTO market_offer (ca_id, market, tco_ready, valid_from, price_tier, list_price_gross_minor) VALUES (?,?,?,?,?,?)",
                ("ca.test.model-a.gen1.rwd", "AT", 1, "2023-01-01", "approximate", 12345),
            )
            conn.execute(
                "INSERT INTO market_offer (ca_id, market, tco_ready, valid_from) VALUES (?,?,?,?)",
                ("ca.test.model-a.gen2.rwd", "AT", 1, "2025-07-01"),
            )
            conn.commit()

            def query(year):
                return [r[0] for r in conn.execute(
                    "SELECT ca_id FROM vehicle_config "
                    "WHERE prod_from <= ? AND (prod_to IS NULL OR prod_to >= ?) "
                    "ORDER BY ca_id",
                    (f"{year}-12", f"{year}-01"),
                ).fetchall()]

            assert query(2025) == ["ca.test.model-a.gen1.rwd", "ca.test.model-a.gen2.rwd"]
            assert query(2024) == ["ca.test.model-a.gen1.rwd"]
            assert query(2026) == ["ca.test.model-a.gen2.rwd"]
            selector = [r[0] for r in conn.execute(
                "SELECT ca_id FROM v_selector WHERE market = 'AT' "
                "AND prod_from <= '2025-12' AND (prod_to IS NULL OR prod_to >= '2025-01') "
                "ORDER BY ca_id"
            ).fetchall()]
            assert selector == ["ca.test.model-a.gen1.rwd", "ca.test.model-a.gen2.rwd"]
            conn.close()

    def test_c_constraints(self):
        with tempfile.TemporaryDirectory() as td:
            db = Path(td) / "t.db"
            conn = make_db(db)
            base = dict(
                make="test", make_slug="test", model="Model A", model_slug="model-a",
                generation="Gen1", generation_slug="gen1", variant_slug="rwd",
                trim_label="RWD", powertrain="bev", drivetrain="RWD",
                prod_from="2023-01", record_status="research",
            )

            def insert(**overrides):
                values = dict(
                    ca_id="ca.test.model-a.gen1.rwd",
                    make=base["make"],
                    make_slug=base["make_slug"],
                    model=base["model"],
                    model_slug=base["model_slug"],
                    generation=base["generation"],
                    generation_slug=base["generation_slug"],
                    variant_slug=base["variant_slug"],
                    trim_label=base["trim_label"],
                    powertrain=base["powertrain"],
                    drivetrain=base["drivetrain"],
                    prod_from="2023-01",
                    prod_to="2025-06",
                    record_status=base["record_status"],
                    own_weight_kg=None,
                    battery_usable_wh=None,
                )
                values.update(overrides)
                conn.execute(
                    "INSERT INTO vehicle_config (ca_id, make, make_slug, model, model_slug, generation, "
                    "generation_slug, variant_slug, trim_label, powertrain, drivetrain, prod_from, prod_to, "
                    "record_status, own_weight_kg, battery_usable_wh) "
                    "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (values["ca_id"], values["make"], values["make_slug"], values["model"],
                     values["model_slug"], values["generation"], values["generation_slug"],
                     values["variant_slug"], values["trim_label"], values["powertrain"],
                     values["drivetrain"], values["prod_from"], values["prod_to"],
                     values["record_status"], values["own_weight_kg"],
                     values["battery_usable_wh"]),
                )
                conn.commit()

            import pytest
            with pytest.raises(sqlite3.IntegrityError):
                insert(ca_id="CA.TEST.MODEL-A.GEN1.RWD")
            with pytest.raises(sqlite3.IntegrityError):
                insert(prod_from="2025-06", prod_to="2023-01")
            insert()
            with pytest.raises(sqlite3.IntegrityError):
                insert(ca_id="ca.test.model-a.gen1.rwd.dup")
            with pytest.raises(sqlite3.IntegrityError):
                insert(ca_id="ca.test.model-a.gen1.rwd2", variant_slug="rwd2", own_weight_kg=-1)
            with pytest.raises(sqlite3.IntegrityError):
                insert(ca_id="ca.test.model-a.gen1.rwd3", variant_slug="rwd3", powertrain="invalid")
            with pytest.raises(sqlite3.IntegrityError):
                insert(ca_id="ca.test.model-a.gen1.rwd4", variant_slug="rwd4", drivetrain="XXX")
            with pytest.raises(sqlite3.IntegrityError):
                insert(ca_id="ca.test.model-a.gen1.rwd5", variant_slug="rwd5", prod_from="2023-1")
            with pytest.raises(sqlite3.IntegrityError):
                insert(ca_id="ca.test.model-a.gen1.rwd6", variant_slug="rwd6", battery_usable_wh=0)
            conn.close()

    def test_d_research_row_not_exported(self):
        with tempfile.TemporaryDirectory() as td:
            db = Path(td) / "t.db"
            out = Path(td) / "out"
            conn = make_db(db)
            conn.execute(
                "INSERT INTO vehicle_config (ca_id, make, make_slug, model, model_slug, generation, "
                "generation_slug, variant_slug, trim_label, powertrain, drivetrain, prod_from, record_status) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("ca.test.model-a.research.rwd", "test", "test", "Model A", "model-a", "Gen1", "gen1",
                 "rwd", "Research RWD", "bev", "RWD", "2023-01", "research"),
            )
            conn.execute(
                "INSERT INTO market_offer (ca_id, market, tco_ready, valid_from, price_tier, list_price_gross_minor) VALUES (?,?,?,?,?,?)",
                ("ca.test.model-a.research.rwd", "AT", 1, "2023-01-01", "approximate", 12345),
            )
            conn.commit()
            rows = conn.execute("SELECT ca_id FROM v_selector").fetchall()
            assert rows == []
            conn.close()
            build(db, out)
            assert not (out / "variants" / "ca.test.model-a.research.rwd.json").exists()
            index = json.loads((out / "index.json").read_text(encoding="utf-8"))
            assert index == {}

    def test_e_exporter_deterministic(self):
        with tempfile.TemporaryDirectory() as td:
            db = Path(td) / "t.db"
            out1 = Path(td) / "out1"
            out2 = Path(td) / "out2"
            conn = make_db(db)
            conn.execute(
                "INSERT INTO vehicle_config (ca_id, make, make_slug, model, model_slug, generation, "
                "generation_slug, variant_slug, trim_label, powertrain, drivetrain, prod_from, record_status) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("ca.test.model-a.gen1.rwd", "test", "test", "Model A", "model-a", "Gen1", "gen1",
                 "rwd", "Gen1 RWD", "bev", "RWD", "2023-01", "engine_accepted"),
            )
            conn.execute(
                "INSERT INTO market_offer (ca_id, market, tco_ready, valid_from, price_tier, list_price_gross_minor) VALUES (?,?,?,?,?,?)",
                ("ca.test.model-a.gen1.rwd", "AT", 1, "2023-01-01", "approximate", 12345),
            )
            conn.commit()
            conn.close()
            build(db, out1)
            build(db, out2)
            files1 = sorted(str(p.relative_to(out1)) for p in out1.rglob("*") if p.is_file())
            files2 = sorted(str(p.relative_to(out2)) for p in out2.rglob("*") if p.is_file())
            assert files1 == files2
            for rel in files1:
                assert (out1 / rel).read_bytes() == (out2 / rel).read_bytes()

    def test_g_model_year_from_to(self):
        with tempfile.TemporaryDirectory() as td:
            db = Path(td) / "t.db"
            out = Path(td) / "out"
            conn = make_db(db)
            conn.execute(
                "INSERT INTO vehicle_config (ca_id, make, make_slug, model, model_slug, generation, "
                "generation_slug, variant_slug, trim_label, powertrain, drivetrain, prod_from, prod_to, "
                "record_status) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("ca.test.model-a.gen1.rwd", "test", "test", "Model A", "model-a", "Gen1", "gen1",
                 "rwd", "Gen1 RWD", "bev", "RWD", "2023-01", "2025-06", "engine_accepted"),
            )
            conn.execute(
                "INSERT INTO vehicle_config (ca_id, make, make_slug, model, model_slug, generation, "
                "generation_slug, variant_slug, trim_label, powertrain, drivetrain, prod_from, prod_to, "
                "record_status) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("ca.test.model-a.gen2.rwd", "test", "test", "Model A", "model-a", "Gen2", "gen2",
                 "rwd", "Gen2 RWD", "bev", "RWD", "2025-01", None, "engine_accepted"),
            )
            conn.execute(
                "INSERT INTO market_offer (ca_id, market, tco_ready, valid_from, price_tier, list_price_gross_minor) VALUES (?,?,?,?,?,?)",
                ("ca.test.model-a.gen1.rwd", "AT", 1, "2023-01-01", "approximate", 12345),
            )
            conn.execute(
                "INSERT INTO market_offer (ca_id, market, tco_ready, valid_from, price_tier, list_price_gross_minor) VALUES (?,?,?,?,?,?)",
                ("ca.test.model-a.gen2.rwd", "AT", 1, "2025-01-01", "approximate", 12345),
            )
            conn.commit()
            conn.close()
            build(db, out)
            first = json.loads((out / "variants" / "ca.test.model-a.gen1.rwd.json").read_text(encoding="utf-8"))
            second = json.loads((out / "variants" / "ca.test.model-a.gen2.rwd.json").read_text(encoding="utf-8"))
            assert first["identity"]["model_year_from"] == 2023
            assert first["identity"]["model_year_to"] == 2025
            assert second["identity"]["model_year_from"] == 2025
            assert second["identity"]["model_year_to"] is None
            assert first["registration"]["first_registration_date"] == "2023-01-01"
            assert first["field_provenance"]["registration.first_registration_date"]["status"] == "approximate"

    def test_h_model_year_derivation(self):
        with tempfile.TemporaryDirectory() as td:
            db = Path(td) / "t.db"
            out = Path(td) / "out"
            conn = make_db(db)
            conn.execute(
                "INSERT INTO vehicle_config (ca_id, make, make_slug, model, model_slug, generation, "
                "generation_slug, variant_slug, trim_label, powertrain, drivetrain, prod_from, prod_to, "
                "record_status) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("ca.test.model-a.gen1.rwd", "test", "test", "Model A", "model-a", "Gen1", "gen1",
                 "rwd", "Gen1 RWD", "bev", "RWD", "2025-01", None, "engine_accepted"),
            )
            conn.execute(
                "INSERT INTO vehicle_config (ca_id, make, make_slug, model, model_slug, generation, "
                "generation_slug, variant_slug, trim_label, powertrain, drivetrain, prod_from, prod_to, "
                "record_status) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("ca.test.model-a.gen2.rwd", "test", "test", "Model A", "model-a", "Gen2", "gen2",
                 "rwd", "Gen2 RWD", "bev", "RWD", "2023-01", "2025-06", "engine_accepted"),
            )
            conn.execute(
                "INSERT INTO market_offer (ca_id, market, tco_ready, valid_from, price_tier, list_price_gross_minor) VALUES (?,?,?,?,?,?)",
                ("ca.test.model-a.gen1.rwd", "AT", 1, "2025-01-01", "approximate", 12345),
            )
            conn.execute(
                "INSERT INTO market_offer (ca_id, market, tco_ready, valid_from, price_tier, list_price_gross_minor) VALUES (?,?,?,?,?,?)",
                ("ca.test.model-a.gen2.rwd", "AT", 1, "2023-01-01", "approximate", 12345),
            )
            conn.commit()
            conn.close()
            build(db, out)
            first = json.loads((out / "variants" / "ca.test.model-a.gen1.rwd.json").read_text(encoding="utf-8"))
            second = json.loads((out / "variants" / "ca.test.model-a.gen2.rwd.json").read_text(encoding="utf-8"))
            assert first["identity"]["model_year_from"] == 2025
            assert first["identity"]["model_year_to"] is None
            assert second["identity"]["model_year_from"] == 2023
            assert second["identity"]["model_year_to"] == 2025

    def test_h_guard_raises_valueerror(self):
        import pytest
        with tempfile.TemporaryDirectory() as td:
            db = Path(td) / "t.db"
            out = Path(td) / "out"
            conn = make_db(db)
            conn.execute(
                "INSERT INTO vehicle_config (ca_id, make, make_slug, model, model_slug, generation, "
                "generation_slug, variant_slug, trim_label, powertrain, drivetrain, prod_from, record_status) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("ca.test.model-a.gen1.rwd", "test", "test", "Model A", "model-a", "Gen1", "gen1",
                 "rwd", "Gen1 RWD", "bev", "RWD", "2023-01", "engine_accepted"),
            )
            conn.execute(
                "INSERT INTO market_offer (ca_id, market, tco_ready, valid_from, price_tier, list_price_gross_minor) "
                "VALUES (?,?,?,?,?,?)",
                ("ca.test.model-a.gen1.rwd", "AT", 1, "2023-01-01", "unknown", None),
            )
            conn.commit()
            conn.close()
            with pytest.raises(ValueError):
                build(db, out)

    def test_i_provenance_sources_and_confidence(self):
        with tempfile.TemporaryDirectory() as td:
            db = Path(td) / "t.db"
            out = Path(td) / "out"
            conn = make_db(db)
            conn.execute(
                "INSERT INTO vehicle_config (ca_id, make, make_slug, model, model_slug, generation, "
                "generation_slug, variant_slug, trim_label, powertrain, drivetrain, prod_from, record_status) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("ca.test.model-a.gen1.rwd", "test", "test", "Model A", "model-a", "Gen1", "gen1",
                 "rwd", "Gen1 RWD", "bev", "RWD", "2023-01", "engine_accepted"),
            )
            conn.execute(
                "INSERT INTO market_offer (ca_id, market, tco_ready, valid_from, price_tier, list_price_gross_minor) "
                "VALUES (?,?,?,?,?,?)",
                ("ca.test.model-a.gen1.rwd", "AT", 1, "2023-01-01", "approximate", 12345),
            )
            conn.execute(
                "INSERT INTO field_provenance (ca_id, field_name, status, confidence, source_url, source_date, market) "
                "VALUES (?,?,?,?,?,?,?)",
                ("ca.test.model-a.gen1.rwd", "identity.make", "verified", "official_authority",
                 "https://example.test/b", "2026-02-02", "AT"),
            )
            conn.execute(
                "INSERT INTO field_provenance (ca_id, field_name, status, confidence, source_url, source_date, market) "
                "VALUES (?,?,?,?,?,?,?)",
                ("ca.test.model-a.gen1.rwd", "identity.model", "verified", "club_test",
                 "https://example.test/a", "2026-01-01", "AT"),
            )
            conn.commit()
            conn.close()
            build(db, out)
            exported = json.loads((out / "variants" / "ca.test.model-a.gen1.rwd.json").read_text(encoding="utf-8"))
            sources = exported["provenance"]["sources"]
            assert len(sources) == 2
            assert [s["url"] for s in sources] == sorted(["https://example.test/a", "https://example.test/b"])
            assert sources[0]["confidence"] == "medium"
            assert sources[1]["confidence"] == "official"
            assert exported["provenance"]["confidence"] in {"low", "medium", "high", "official"}
            assert exported["provenance"]["confidence"] is not None
            # determinism
            out2 = Path(td) / "out2"
            build(db, out2)
            assert (out / "variants" / "ca.test.model-a.gen1.rwd.json").read_bytes() == (out2 / "variants" / "ca.test.model-a.gen1.rwd.json").read_bytes()

    def test_f_exported_key_structure_matches_template(self):
        with tempfile.TemporaryDirectory() as td:
            db = Path(td) / "t.db"
            out = Path(td) / "out"
            conn = make_db(db)
            conn.execute(
                "INSERT INTO vehicle_config (ca_id, make, make_slug, model, model_slug, generation, "
                "generation_slug, variant_slug, trim_label, powertrain, drivetrain, prod_from, record_status, "
                "electric_motor_continuous_power_w, own_weight_kg, battery_usable_wh) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("ca.test.model-a.gen1.rwd", "test", "test", "Model A", "model-a", "Gen1", "gen1",
                 "rwd", "Gen1 RWD", "bev", "RWD", "2023-01", "engine_accepted", 100000, 1500, 50000),
            )
            conn.execute(
                "INSERT INTO market_offer (ca_id, market, tco_ready, valid_from, price_tier, list_price_gross_minor) "
                "VALUES (?,?,?,?,?,?)",
                ("ca.test.model-a.gen1.rwd", "AT", 1, "2023-01-01", "approximate", 12345),
            )
            conn.execute(
                "INSERT INTO field_provenance (ca_id, field_name, status, confidence, source_url, source_date, market) "
                "VALUES (?,?,?,?,?,?,?)",
                ("ca.test.model-a.gen1.rwd", "identity.make", "verified", "official_authority",
                 "https://example.test/source", "2026-01-01", "AT"),
            )
            conn.commit()
            conn.close()
            build(db, out)
            template = json.loads(TEMPLATE_PATH.read_text(encoding="utf-8"))
            exported = json.loads((out / "variants" / "ca.test.model-a.gen1.rwd.json").read_text(encoding="utf-8"))

            assert set(exported.keys()) == set(template.keys())
            for section in ("identity", "performance", "energy", "dimensions"):
                assert set(template[section].keys()).issubset(set(exported[section].keys()))
            assert set(template["offers"][0].keys()).issubset(set(exported["offers"][0].keys()))
            assert set(template["price"].keys()).issubset(set(exported["price"].keys()))

            def check_types(obj):
                if isinstance(obj, dict):
                    for key, value in obj.items():
                        if value is not None and (key.endswith("_w") or key.endswith("_wh") or key.endswith("_minor")):
                            assert isinstance(value, int), (key, value)
                        check_types(value)
                elif isinstance(obj, list):
                    for item in obj:
                        check_types(item)

            check_types(exported)
