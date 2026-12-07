"""Automated tests for scripts/audit_inventory_quality.py.

Validates every quality check against the real consolidated inventory + SQLite
database, and confirms that synthetic injected violations (0 kWh coercion,
duplicate config_id, mislabeled EUR, EXEED isolation breach, SQLite count
mismatch) are flagged cleanly as FAIL.
"""
from __future__ import annotations

import copy
import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import audit_inventory_quality as aiq  # noqa: E402

INV_PATH = ROOT / "data/inventory/consolidated_vehicle_inventory.json"
DB_PATH = ROOT / "data/inventory/carautopsy.db"


class AuditInventoryQualityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.inv = aiq.load_inventory(INV_PATH)
        cls.conn = sqlite3.connect(str(DB_PATH))

    @classmethod
    def tearDownClass(cls) -> None:
        cls.conn.close()

    def _copy_inv(self) -> dict:
        return copy.deepcopy(self.inv)

    def test_real_repo_is_clean(self) -> None:
        result = aiq.run_audit(self._copy_inv(), self.conn)
        self.assertEqual(result["exit_code"], 0)
        self.assertTrue(result["clean"])
        critical = [c for c in result["checks"] if c["severity"] == "critical"]
        self.assertGreater(len(critical), 0)
        for c in critical:
            self.assertEqual(c["status"], "PASS", f"{c['check']}: {c['summary']}")

    # --- Zero null-to-zero coercions ---------------------------------------- #
    def test_null_to_zero_coercion_battery_flagged(self) -> None:
        inv = self._copy_inv()
        inv["configurations"][0]["specs"]["battery_usable_kwh"] = 0.0
        finding = aiq.check_null_to_zero_coercions(inv)
        self.assertEqual(finding["status"], "FAIL")
        self.assertTrue(any("battery_usable_kwh" in d for d in finding["details"]))

    def test_negative_spec_flagged(self) -> None:
        inv = self._copy_inv()
        inv["configurations"][0]["specs"]["wltp_range_km"] = -1.0
        self.assertEqual(aiq.check_null_to_zero_coercions(inv)["status"], "FAIL")

    def test_zero_price_value_flagged(self) -> None:
        inv = self._copy_inv()
        target = next(c for c in inv["configurations"] if c.get("market_observations"))
        target["market_observations"][0]["price_value"] = 0.0
        self.assertEqual(aiq.check_null_to_zero_coercions(inv)["status"], "FAIL")

    # --- Duplicate config_id ------------------------------------------------ #
    def test_duplicate_config_id_flagged(self) -> None:
        inv = self._copy_inv()
        inv["configurations"][1]["config_id"] = inv["configurations"][0]["config_id"]
        self.assertEqual(aiq.check_duplicate_config_ids(inv)["status"], "FAIL")

    def test_no_duplicate_config_ids_on_real_repo(self) -> None:
        self.assertEqual(aiq.check_duplicate_config_ids(self.inv)["status"], "PASS")

    # --- Multi-currency consistency ----------------------------------------- #
    def test_cn_observation_mislabeled_eur_flagged(self) -> None:
        inv = self._copy_inv()
        target = next(
            c for c in inv["configurations"]
            if c.get("make_slug") == "exeed" and c.get("market_observations")
        )
        target["market_observations"][0]["currency"] = "EUR"
        findings = aiq.check_multi_currency(inv)
        crit = next(f for f in findings if f["check"] == "multi_currency_consistency")
        self.assertEqual(crit["status"], "FAIL")
        self.assertTrue(any("EUR" in d for d in crit["details"]))

    def test_currency_distribution_reported(self) -> None:
        findings = aiq.check_multi_currency(self.inv)
        dist = next(f for f in findings if f["check"] == "currency_distribution")
        self.assertEqual(dist["severity"], "report")
        self.assertTrue(dist["details"])

    # --- Generation & powertrain boundaries --------------------------------- #
    def test_boundaries_pass_on_real_repo(self) -> None:
        for f in aiq.check_boundaries(self.inv):
            self.assertEqual(f["status"], "PASS", f"{f['check']}: {f['summary']}")

    def test_exeed_isolation_violation_flagged(self) -> None:
        inv = self._copy_inv()
        target = next(c for c in inv["configurations"] if c.get("make_slug") == "exeed")
        target.setdefault("market_observations", []).append({
            "market": "DE",
            "currency": "EUR",
            "price_value": 49900.0,
            "price_basis": "uvp",
            "source_id": "synthetic",
        })
        self.assertEqual(aiq.check_exeed_isolation(inv)["status"], "FAIL")

    # --- SQLite parity ------------------------------------------------------- #
    def test_sqlite_parity_mismatch_flagged(self) -> None:
        conn = sqlite3.connect(":memory:")
        try:
            conn.execute("CREATE TABLE configurations (config_id TEXT PRIMARY KEY)")
            findings = aiq.check_sqlite_integrity_and_parity(self.inv, conn)
        finally:
            conn.close()
        parity = next(f for f in findings if f["check"] == "sqlite_json_parity")
        self.assertEqual(parity["status"], "FAIL")
        self.assertTrue(any("configurations" in d for d in parity["details"]))

    def test_sqlite_integrity_and_parity_pass_on_real_repo(self) -> None:
        findings = aiq.check_sqlite_integrity_and_parity(self.inv, self.conn)
        for f in findings:
            self.assertEqual(f["status"], "PASS", f"{f['check']}: {f['summary']}")

    # --- Mode-aware identifier_observations parity -------------------------- #
    def test_expected_counts_mode_aware_identifier_observations(self) -> None:
        exp = aiq.expected_table_counts(self.inv)
        ri = self.inv["summary"]["rosetta_identifiers"]
        self.assertEqual(exp["identifier_observations"], ri["sqlite_staged_observations"])
        if self.inv.get("nexus_scope") == "OWNER_INTERNAL_ALL_SCOPES":
            self.assertGreater(exp["identifier_observations"], len(self.inv["identifier_observations"]))
        else:
            self.assertEqual(exp["identifier_observations"], 0)
            self.assertEqual(len(self.inv["identifier_observations"]), 0)

        # PUBLIC_ONLY: SQLite staging equals the exported JSON list (delta == 0).
        inv = self._copy_inv()
        inv["nexus_scope"] = "PUBLIC_ONLY"
        exp_po = aiq.expected_table_counts(inv)
        self.assertEqual(exp_po["identifier_observations"], len(inv["identifier_observations"]))

    # --- CLI support --------------------------------------------------------- #
    def test_cli_runs_and_writes_outputs(self) -> None:
        with tempfile.TemporaryDirectory(prefix="carautopsy_quality_audit_") as tmp:
            json_out = Path(tmp) / "audit.json"
            md_out = Path(tmp) / "audit.md"
            proc = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "scripts/audit_inventory_quality.py"),
                    "--inventory", str(INV_PATH),
                    "--database", str(DB_PATH),
                    "--json-out", str(json_out),
                    "--md-out", str(md_out),
                ],
                cwd=ROOT,
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
            self.assertTrue(json_out.exists())
            self.assertTrue(md_out.exists())
            doc = json.loads(json_out.read_text(encoding="utf-8"))
            self.assertTrue(doc["clean"])
            self.assertEqual(doc["exit_code"], 0)


if __name__ == "__main__":
    unittest.main()
