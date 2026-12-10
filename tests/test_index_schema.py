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
                "INSERT INTO market_offer (ca_id, market, tco_ready, valid_from) VALUES (?,?,?,?)",
                ("ca.test.model-a.gen1.rwd", "AT", 1, "2023-01-01"),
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

            def insert(ca_id, prod_from="2023-01", prod_to="2025-06", own_weight=None):
                conn.execute(
                    "INSERT INTO vehicle_config (ca_id, make, make_slug, model, model_slug, generation, "
                    "generation_slug, variant_slug, trim_label, powertrain, drivetrain, prod_from, prod_to, "
                    "record_status, own_weight_kg) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (ca_id, base["make"], base["make_slug"], base["model"], base["model_slug"],
                     base["generation"], base["generation_slug"], base["variant_slug"],
                     base["trim_label"], base["powertrain"], base["drivetrain"],
                     prod_from, prod_to, base["record_status"], own_weight),
                )
                conn.commit()

            import pytest
            with pytest.raises(sqlite3.IntegrityError):
                insert("CA.TEST.MODEL-A.GEN1.RWD")
            with pytest.raises(sqlite3.IntegrityError):
                insert("ca.test.model-a.gen1.rwd", prod_from="2025-06", prod_to="2023-01")
            insert("ca.test.model-a.gen1.rwd")
            with pytest.raises(sqlite3.IntegrityError):
                insert("ca.test.model-a.gen1.rwd.v2")
            with pytest.raises(sqlite3.IntegrityError):
                insert("ca.test.model-a.gen2.rwd", own_weight=-1)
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
                "INSERT INTO market_offer (ca_id, market, tco_ready, valid_from) VALUES (?,?,?,?)",
                ("ca.test.model-a.research.rwd", "AT", 1, "2023-01-01"),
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
                "INSERT INTO market_offer (ca_id, market, tco_ready, valid_from) VALUES (?,?,?,?)",
                ("ca.test.model-a.gen1.rwd", "AT", 1, "2023-01-01"),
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

    def test_f_exported_key_structure_matches_template(self):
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
                "INSERT INTO market_offer (ca_id, market, tco_ready, valid_from) VALUES (?,?,?,?)",
                ("ca.test.model-a.gen1.rwd", "AT", 1, "2023-01-01"),
            )
            conn.commit()
            conn.close()
            build(db, out)
            template = json.loads(TEMPLATE_PATH.read_text(encoding="utf-8"))
            exported = json.loads((out / "variants" / "ca.test.model-a.gen1.rwd.json").read_text(encoding="utf-8"))

            assert set(exported.keys()) == set(template.keys())
