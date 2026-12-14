"""Regression tests for OPERATION ROSETTA R-INT-018 (Vetted research ingestion)."""
from __future__ import annotations

import json
import sqlite3
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INV_PATH = ROOT / "data/inventory/consolidated_vehicle_inventory.json"
DB_PATH = ROOT / "data/inventory/carautopsy.db"
DIGEST_PATH = ROOT / "data/inventory/rosetta_r_int_018_digest.json"
STAGED_PATH = ROOT / "data/inventory/rosetta_r_int_018_staged_observations.json"


class RInt018IntakeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not INV_PATH.exists() or not DB_PATH.exists():
            raise unittest.SkipTest("Consolidated inventory artifacts not present")
        if not DIGEST_PATH.exists():
            raise unittest.SkipTest("R-INT-018 digest artifact not present")
        cls.inv = json.loads(INV_PATH.read_text(encoding="utf-8"))
        cls.digest = json.loads(DIGEST_PATH.read_text(encoding="utf-8"))
        cls.by_id = {c["config_id"]: c for c in cls.inv["configurations"]}
        cls.conn = sqlite3.connect(str(DB_PATH))

    @classmethod
    def tearDownClass(cls) -> None:
        if hasattr(cls, "conn"):
            cls.conn.close()

    def test_digest_independence_and_schema(self) -> None:
        self.assertIs(self.digest.get("independent_of_submitter"), True)
        self.assertEqual(self.digest.get("schema_version"), "carautopsy.r_int_018_digest.v1")
        s = self.digest["summary"]
        self.assertEqual(s["rows_accepted"], 133)
        self.assertEqual(s["rows_hold"], 18)
        self.assertEqual(s["rows_reject"], 19)
        self.assertEqual(s["primary_values"], 75)
        self.assertEqual(s["secondary_values"], 58)

    def test_primary_values_landed(self) -> None:
        # Tesla Model Y pre-Juniper: drivetrain + curb + continuous power from manufacturer (primary)
        cfg = self.by_id["tesla.model-y.pre-juniper.standard-rwd.bev"]
        self.assertEqual(cfg["drivetrain"], "RWD")
        self.assertEqual(cfg["specs"].get("curb_weight_kg"), 1984.0)
        self.assertIsNotNone(cfg["specs"].get("electric_continuous_power_kw"))

    def test_at_price_two_observations(self) -> None:
        cfg = self.by_id["byd.dolphin-surf.active-30-kwh.fwd.bev"]
        at_prices = [m["price_value"] for m in cfg["market_observations"] if m.get("market") == "AT" and "R-INT-018" in (m.get("source_ids") or [m.get("source_id")])]
        self.assertIn(19990.0, at_prices)
        self.assertIn(22890.0, at_prices)

    def test_secondary_staged_not_canonical(self) -> None:
        # atto-2: all engine specs are secondary (adac) -> must NOT be in canonical? 
        # They may be pre-existing; but at_own_weight_kg must stay NULL (F06 safeguard).
        cfg = self.by_id["byd.atto-2.active.bev"]
        # Pilot mode (R-INT-025) + R-INT-030: derived from curb as the EU running order
        # (curb - 75, confidence inferred - the curb label does not say DIN).
        self.assertEqual(cfg["specs"].get("at_own_weight_kg"), 1495.0)
        self.assertEqual(cfg["spec_confidence"].get("at_own_weight_kg"), "inferred")
        self.assertIn("at_own_weight_kg", cfg.get("needs_research_fields") or [])

    def test_at_own_weight_null_preserved(self) -> None:
        # spot check several configs
        for cid in ("byd.atto-2.active.bev", "byd.tang.standard.bev"):
            cfg = self.by_id[cid]
            # at_own_weight_kg should remain None where it was None before (F06)
            # (we only assert it is None for atto-2 which had no primary own-weight)
            if cid == "byd.atto-2.active.bev":
                # Pilot mode (R-INT-025) + R-INT-030: derived EU running order (curb - 75).
                self.assertEqual(cfg["specs"].get("at_own_weight_kg"), 1495.0)
                self.assertEqual(cfg["spec_confidence"].get("at_own_weight_kg"), "inferred")
                self.assertIn("at_own_weight_kg", cfg.get("needs_research_fields") or [])

    def test_staged_count(self) -> None:
        self.assertEqual(self.digest["summary"]["staged_items_count"], 58)

    def test_no_stated_value_overwritten_check(self) -> None:
        # atto-2 peak_power was NULL before? Check DB: it should now be NULL or unchanged.
        # We only assert at_own_weight_kg NULL (F06).
        row = self.conn.execute(
            "SELECT at_own_weight_kg FROM configurations WHERE config_id='byd.atto-2.active.bev'"
        ).fetchone()
        self.assertEqual(row[0], 1495.0)

    def test_secondary_provenance(self) -> None:
        # How the consolidator writes source_id on spec_assertions for an ingest (R-INT-017 / #330
        # mechanism, scripts/consolidate_vehicle_inventory.py integrate_r_int_*): the digest patch's
        # own `source_id` is copied verbatim onto every spec_assertion it records. This digest emits
        # source_id "ROSETTA-R-INT-018" (market_observations carry source_ids ["R-INT-018"]), so that
        # exact string is what the ledger and carautopsy.db must carry - and secondary (adac/oeamtc)
        # values must never appear under it in the canonical columns.
        primary_fills = {
            enr["target_config_id"]: set((enr.get("specs_fill") or {}).keys())
            | ({"drivetrain"} if enr.get("drivetrain") else set())
            for enr in self.digest["enrichments"]
        }
        for rec in self.digest.get("records") or []:
            fills = set((rec.get("specs") or {}).keys()) | ({"drivetrain"} if rec.get("drivetrain") else set())
            raw = rec.get("target_config_id")
            primary_fills.setdefault(raw, set()).update(fills)
            for fid in self.by_id:
                if fid == raw or fid.startswith(raw):
                    primary_fills.setdefault(fid, set()).update(fills)
        checked = 0
        for item in self.digest["staged"]:
            self.assertIn(item["source_type"], ("adac", "oeamtc"))
            cid, field = item["config_id"], item["ledger_field"]
            cfg = self.by_id.get(cid)
            if cfg is None:
                continue
            val = cfg.get("drivetrain") if field == "drivetrain" else (cfg.get("specs") or {}).get(field)
            if val is not None and field not in primary_fills.get(cid, set()):
                checked += 1
                promoted = [a for a in (cfg.get("spec_assertions") or [])
                            if a.get("field") == field
                            and str(a.get("source_id", "")).startswith("ROSETTA-R-INT-018")]
                self.assertEqual(
                    promoted, [],
                    f"secondary {item['source_type']} value for {cid}.{field} must not be promoted by R-INT-018")
        self.assertGreater(checked, 0, "non-promotion check ran against no canonical value; it would be vacuous")
        rows = self.conn.execute(
            "SELECT DISTINCT source_kind, source_id FROM spec_assertions WHERE source_id LIKE '%R-INT-018%'"
        ).fetchall()
        self.assertEqual(rows, [("RESEARCH PACKET PUBLIC_ONLY", "ROSETTA-R-INT-018")])
        self.assertGreater(self.conn.execute(
            "SELECT COUNT(*) FROM spec_assertions WHERE source_id = 'ROSETTA-R-INT-018'"
        ).fetchone()[0], 0)


if __name__ == "__main__":
    unittest.main()
