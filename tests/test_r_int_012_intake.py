"""Regression tests for OPERATION ROSETTA R-INT-012 (NEXUS #304-#313 intake)."""
from __future__ import annotations

import json
import sqlite3
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from build_r_int_009_artifacts import classify_inventory_segment  # noqa: E402

INV_PATH = ROOT / "data/inventory/consolidated_vehicle_inventory.json"
DB_PATH = ROOT / "data/inventory/carautopsy.db"
DIGEST_PATH = ROOT / "data/inventory/rosetta_r_int_012_digest.json"
AUDIT_PATH = ROOT / "data/inventory/rosetta_r_int_012_independent_audit.json"

EXPECTED_ISSUES = list(range(304, 314))
REPEATED_HSN_TSN = (
    "7100/AFE",
    "7100/AFG",
    "7118/AFA",
    "7118/AFB",
    "7118/AFC",
    "7118/AFD",
)


class RInt012IntakeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not INV_PATH.exists() or not DB_PATH.exists():
            raise unittest.SkipTest("Owner-internal consolidated inventory DB not present")
        if not DIGEST_PATH.exists() or not AUDIT_PATH.exists():
            raise unittest.SkipTest("R-INT-012 digest/audit artifacts not present")
        cls.inv = json.loads(INV_PATH.read_text(encoding="utf-8"))
        if cls.inv.get("nexus_scope") == "PUBLIC_ONLY":
            raise unittest.SkipTest("Owner-internal R-INT-012 validation runs on internal scope only")
        cls.digest = json.loads(DIGEST_PATH.read_text(encoding="utf-8"))
        cls.audit = json.loads(AUDIT_PATH.read_text(encoding="utf-8"))
        cls.conn = sqlite3.connect(str(DB_PATH))

    @classmethod
    def tearDownClass(cls) -> None:
        if hasattr(cls, "conn"):
            cls.conn.close()

    def test_independent_deepseek_audit_binds_all_ten_packets(self) -> None:
        self.assertTrue(self.audit.get("independent_of_submitter"))
        reviewer = str(self.audit.get("reviewer_agent", ""))
        self.assertIn("deepseek", reviewer.lower())
        self.assertNotIn("gemini", reviewer.lower())
        self.assertEqual(self.digest.get("independent_reviewer"), reviewer)
        self.assertTrue(self.digest.get("independent_of_submitter"))

        packets = self.audit.get("packet_dispositions") or []
        self.assertEqual([p["nexus_issue"] for p in packets], EXPECTED_ISSUES)
        for pkt in packets:
            self.assertIn(pkt.get("disposition"), {"PASS", "PARTIAL", "HOLD"})

    def test_all_ten_packet_receipts_and_emitted_records(self) -> None:
        receipts = self.digest.get("packet_receipts") or []
        self.assertEqual([r["nexus_issue"] for r in receipts], EXPECTED_ISSUES)
        for rec in receipts:
            self.assertEqual(len(rec.get("pinned_commit", "")), 40)
            self.assertEqual(len(rec.get("raw_file_sha256", "")), 64)
            self.assertEqual(len(rec.get("extracted_json_sha256", "")), 64)
            self.assertIn(rec.get("disposition"), {"PASS", "PARTIAL", "HOLD"})

        records = self.digest.get("records") or []
        self.assertEqual(len(records), 69)
        self.assertEqual(sum(1 for r in records if str(r["lifecycle_status"]).lower() == "active"), 19)
        self.assertEqual(sum(1 for r in records if str(r["lifecycle_status"]).lower() != "active"), 50)
        research_ids = [r["research_id"] for r in records]
        self.assertEqual(len(research_ids), len(set(research_ids)))

    def test_repeated_german_hsn_tsn_codes_held_provisional_with_zero_links(self) -> None:
        for code in REPEATED_HSN_TSN:
            r12_statuses = [
                row[0]
                for row in self.conn.execute(
                    "SELECT status FROM identifier_observations WHERE raw_code = ? AND source_issue IN (304,305,306,307,308,309,310,311,312,313)",
                    (code,),
                ).fetchall()
            ]
            self.assertTrue(r12_statuses, f"Missing R-INT-012 staged identifier rows for {code}")
            self.assertEqual(set(r12_statuses), {"PROVISIONAL"})

            linked = self.conn.execute(
                """
                SELECT COUNT(*)
                FROM configuration_identifier_links l
                JOIN identifier_observations o ON l.observation_id = o.observation_id
                WHERE o.raw_code = ?
                """,
                (code,),
            ).fetchone()[0]
            self.assertEqual(linked, 0, f"Ambiguous repeated code {code} must have 0 configuration links")

        r12_links = self.conn.execute(
            """
            SELECT COUNT(*)
            FROM configuration_identifier_links l
            JOIN identifier_observations o ON l.observation_id = o.observation_id
            WHERE o.source_issue IN (304,305,306,307,308,309,310,311,312,313)
            """
        ).fetchone()[0]
        self.assertEqual(r12_links, 0)

    def test_historical_and_active_separation_and_no_zero_coercions(self) -> None:
        r12_prefixes = tuple(f"NEXUS-{n}:" for n in EXPECTED_ISSUES)
        r12_configs = [
            c
            for c in self.inv["configurations"]
            if any(str(p).startswith(r12_prefixes) for p in (c.get("provenance") or []))
        ]
        self.assertEqual(len(r12_configs), 69)

        hist_count = 0
        act_count = 0
        for cfg in r12_configs:
            seg = classify_inventory_segment(cfg)
            if cfg["model"] in ("A4", "Focus"):
                self.assertEqual(seg, "Historical research", cfg["config_id"])
            if seg == "Historical research":
                hist_count += 1
            elif seg == "European commercial":
                act_count += 1
            sp = cfg.get("specs") or {}
            for zero_forbidden in (
                "power_kw",
                "curb_weight_kg",
                "at_own_weight_kg",
                "wltp_consumption_l_100km",
                "wltp_consumption_kwh_100km",
                "wltp_co2_g_km",
            ):
                val = sp.get(zero_forbidden)
                if val is not None:
                    self.assertNotEqual(val, 0, f"{cfg['config_id']} has forbidden 0 in {zero_forbidden}")
                    self.assertIsInstance(val, (int, float), f"{cfg['config_id']} non-scalar {zero_forbidden}: {val!r}")

        self.assertEqual(act_count, 19)
        self.assertEqual(hist_count, 50)

    def test_sqlite_integrity_and_foreign_keys(self) -> None:
        self.assertEqual(self.conn.execute("PRAGMA integrity_check").fetchall(), [("ok",)])
        self.assertEqual(self.conn.execute("PRAGMA foreign_key_check").fetchall(), [])


if __name__ == "__main__":
    unittest.main()
