"""OPERATION GULF intake acceptance tests (PR #427, head c1ca8974).

All fixture values are synthetic test-only shapes. These tests verify that the
intake never turns them into accepted evidence, that European records and the
production database are untouched, and that money/identity/quarantine/idempotency
rules are deterministic.
"""
from __future__ import annotations

import copy
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import gulf_intake as gulf
from jsonschema import Draft7Validator

FIXTURES = ROOT / "research/gulf/fixtures"
SCHEMA = ROOT / "research/gulf/schema/gcc-submission.schema.json"
INVENTORY = ROOT / "data/inventory/consolidated_vehicle_inventory.json"
DB = ROOT / "data/inventory/carautopsy.db"


def sha256_file(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def one(raw: dict) -> dict:
    return gulf.process_records([raw], GulfTests.markets, GulfTests.index)[0]


class GulfTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.markets = gulf.load_markets()
        cls.index = gulf.CanonicalIndex(gulf.load_canonical_index())
        cls.schema = Draft7Validator(json.loads(SCHEMA.read_text(encoding="utf-8")))
        cls.falcon, cls.falcon_errors, _ = gulf.parse_input_file(FIXTURES / "falcon_b002_synthetic.md")
        cls.oasis, cls.oasis_errors, _ = gulf.parse_input_file(FIXTURES / "oasis_b003_synthetic.jsonl")
        cls.duplicates, cls.dup_errors, _ = gulf.parse_input_file(FIXTURES / "duplicate_conflict_synthetic.jsonl")

    def by_id(self, rows, submission_id):
        # Fixtures intentionally include a second row reusing a submission_id;
        # select the first occurrence (the later one is expected to be rejected).
        return next(r for r in rows if r.get("submission_id") == submission_id)

    # ---------------------------------------------------------------- schema

    def test_all_fixture_records_are_schema_valid_and_explicitly_test_only(self):
        for record in self.falcon + self.oasis + self.duplicates:
            self.assertEqual(self.schema.iter_errors(record).__next__() if not self.schema.is_valid(record) else None, None)
            self.assertIs(record.get("test_only"), True)
        self.assertEqual(self.falcon_errors, [])
        self.assertEqual(self.oasis_errors, [])
        self.assertEqual(self.dup_errors, [])
        self.assertEqual(len(self.falcon), 7)
        self.assertEqual(len(self.oasis), 5)
        self.assertEqual(len(self.duplicates), 2)

    def test_markdown_and_jsonl_results_are_deterministic(self):
        first = gulf.process_records(self.falcon + self.oasis, self.markets, self.index)
        second = gulf.process_records(copy.deepcopy(self.falcon + self.oasis), self.markets, self.index)
        self.assertEqual(gulf.canonical_json(first), gulf.canonical_json(second))
        ids = [r["observation_id"] for r in first if r.get("observation_id")]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue(all(oid.startswith("gulf-") and len(oid) == 29 for oid in ids))

    # -------------------------------------------------------------- currency

    def test_currency_precision_for_all_six_markets(self):
        expected = {"AE": ("AED", 2, 12345678), "SA": ("SAR", 2, None), "QA": ("QAR", 2, 1234567),
                    "KW": ("KWD", 3, 12345), "BH": ("BHD", 3, 12345), "OM": ("OMR", 3, 12345678)}
        self.assertEqual({m: (r["currency"], r["minor_exponent"]) for m, r in self.markets.items()},
                         {m: (v[0], v[1]) for m, v in expected.items()})
        row = self.by_id(gulf.process_records(self.falcon, self.markets, self.index), "SYN-FALCON-AE-001")
        obs = row["market_observation"]
        self.assertEqual((obs["currency"], obs["minor_exponent"], obs["price_minor"]), ("AED", 2, 12345678))
        kw = self.by_id(gulf.process_records(self.oasis, self.markets, self.index), "SYN-OASIS-KW-002")
        self.assertEqual((kw["cost_items"][0]["amount_minor"], kw["cost_items"][0]["minor_exponent"]), (12345, 3))

    def test_excess_precision_and_currency_mismatch_are_rejected_never_rounded(self):
        rows = gulf.process_records(self.falcon + self.oasis, self.markets, self.index)
        precision = [r for r in rows if gulf.R_PRICE_PRECISION in r["errors"]]
        self.assertEqual({r["submission_id"] for r in precision},
                         {"SYN-FALCON-AE-006", "SYN-OASIS-BH-003"})
        for row in precision:
            if row["record_type"] == gulf.RECORD_VEHICLE:
                self.assertIsNone(row["market_observation"]["price_minor"])
            else:
                self.assertTrue(all(item["amount_minor"] is None for item in row["cost_items"]))
        mismatch = self.by_id(rows, "SYN-OASIS-AE-005")
        self.assertEqual(mismatch["errors"], [gulf.R_CURRENCY_MARKET_MISMATCH])

        raw = copy.deepcopy(self.falcon[0])
        raw["market_observation"]["price_minor"] = 12345679  # disagrees with 123456.78
        raw["submission_id"] = "SYN-FALCON-AE-MINOR-MISMATCH"
        result = one(raw)
        self.assertEqual(result["diagnostic_disposition"], gulf.REJECTED)
        self.assertIn(gulf.R_PRICE_MINOR_MISMATCH, result["errors"])

    # ---------------------------------------------------------------- identity

    def test_identity_quarantine_rules(self):
        rows = gulf.process_records(self.falcon, self.markets, self.index)
        ae = self.by_id(rows, "SYN-FALCON-AE-001")
        self.assertEqual(ae["identity"]["match_status"], "PROVEN_CANONICAL")
        self.assertEqual(ae["identity"]["canonical_config_id"], "tesla.model-y.juniper.long-range-awd.my2025.bev")
        self.assertEqual(ae["diagnostic_disposition"], gulf.ACCEPTED)
        self.assertEqual(self.by_id(rows, "SYN-FALCON-QA-002")["quarantine_reasons"], [gulf.Q_AMBIGUOUS_IDENTITY])
        self.assertEqual(self.by_id(rows, "SYN-FALCON-KW-003")["quarantine_reasons"], [gulf.Q_CONFLICTING_SPECIFICATION])
        self.assertEqual(self.by_id(rows, "SYN-FALCON-BH-004")["quarantine_reasons"], [gulf.Q_REGIONAL_VARIANT])
        self.assertIn(gulf.Q_INCOMPLETE_PROVENANCE, self.by_id(rows, "SYN-FALCON-OM-005")["quarantine_reasons"])
        self.assertIn(gulf.Q_AMBIGUOUS_IDENTITY, self.by_id(rows, "SYN-FALCON-OM-005")["quarantine_reasons"])

        raw = copy.deepcopy(self.falcon[0])
        raw["submission_id"] = "SYN-FALCON-AE-TMP-CA"
        raw["vehicle"]["ca_id"] = "ca.tmp.abc123"
        self.assertIn(gulf.Q_TEMPORARY_CA_ID, one(raw)["quarantine_reasons"])

    def test_canonical_specs_are_separate_from_market_observations(self):
        ae = self.by_id(gulf.process_records(self.falcon, self.markets, self.index), "SYN-FALCON-AE-001")
        fields = {a["field"] for a in ae["canonical_spec_assertions"]}
        self.assertEqual(fields, {"battery_usable_kwh", "battery_gross_kwh", "wltp_consumption_kwh_100km",
                                  "curb_weight_kg", "gross_vehicle_weight_kg"})
        obs = ae["market_observation"]
        self.assertIsNone(obs["local_trim"])
        for key in ("price_minor", "currency", "price_basis", "vat_inclusion", "warranty"):
            self.assertIn(key, obs)

        raw = copy.deepcopy(self.falcon[0])
        raw["submission_id"] = "SYN-FALCON-AE-NON-WLTP"
        raw["vehicle"]["specs"]["consumption_standard"] = "CLTC"
        row = one(raw)
        fields = {a["field"] for a in row["canonical_spec_assertions"]}
        self.assertIn("consumption_cltc_kwh_100km", fields)
        self.assertNotIn("wltp_consumption_kwh_100km", fields)

    def test_provenance_registry_verification_when_supplied(self):
        with tempfile.TemporaryDirectory(dir="C:/Temp/TEMP/opencode") as tmp:
            registry = Path(tmp) / "ca_id_registry.jsonl"
            registry.write_text(json.dumps({
                "ca_id": "ca.abcdef123456",
                "current_config_id": "tesla.model-y.juniper.long-range-awd.my2025.bev",
            }) + "\n", encoding="utf-8")
            ca_registry = gulf.load_ca_registry(registry)
            raw = copy.deepcopy(self.falcon[0])
            raw["submission_id"] = "SYN-FALCON-AE-CA-OK"
            raw["vehicle"]["ca_id"] = "ca.abcdef123456"
            ok = gulf.process_records([raw], self.markets, self.index, ca_registry)[0]
            self.assertEqual(ok["identity"]["ca_id_status"], "REGISTRY_VERIFIED")
            raw["submission_id"] = "SYN-FALCON-AE-CA-BAD"
            raw["vehicle"]["ca_id"] = "ca.000000000000"
            bad = gulf.process_records([raw], self.markets, self.index, ca_registry)[0]
            self.assertEqual(bad["identity"]["ca_id_status"], "REGISTRY_MISMATCH")
            self.assertIn(gulf.Q_CA_ID_MISMATCH, bad["quarantine_reasons"])

    # --------------------------------------------------------------- staging

    def test_synthetic_fixtures_never_become_accepted_evidence(self):
        rows = gulf.process_records(self.falcon + self.oasis + self.duplicates, self.markets, self.index)
        self.assertTrue(all(r["test_only"] for r in rows))
        self.assertFalse(any(r["disposition"] == gulf.ACCEPTED for r in rows))
        self.assertTrue(all(r["disposition"] == gulf.TEST_ONLY for r in rows if not r["errors"]))
        with tempfile.TemporaryDirectory(dir="C:/Temp/TEMP/opencode") as tmp:
            out = Path(tmp) / "stage"
            gulf.stage_results(rows, out)
            self.assertEqual((out / "accepted.jsonl").read_text(encoding="utf-8"), "")
            self.assertGreater((out / "test_only.jsonl").stat().st_size, 0)
            self.assertGreater((out / "rejected.jsonl").stat().st_size, 0)

    def test_idempotent_merge_and_duplicate_rejection(self):
        base = copy.deepcopy(self.oasis[0])
        base["test_only"] = False  # synthetic in-memory record, used only to exercise merge logic
        first = one(base)
        second = one(base)
        self.assertEqual(first["observation_id"], second["observation_id"])
        with tempfile.TemporaryDirectory(dir="C:/Temp/TEMP/opencode") as tmp:
            target = Path(tmp) / "accepted.jsonl"
            m1 = gulf.merge_into_staging([first], target)
            snapshot = target.read_bytes()
            m2 = gulf.merge_into_staging([second], target)
            self.assertEqual((m1["added"], m1["duplicate_unchanged"], m1["duplicate_rejected"]), (1, 0, 0))
            self.assertEqual((m2["added"], m2["duplicate_unchanged"], m2["duplicate_rejected"]), (0, 1, 0))
            self.assertEqual(target.read_bytes(), snapshot)

            conflict = copy.deepcopy(base)
            conflict["provenance"] = copy.deepcopy(base["provenance"])
            conflict["provenance"]["source_id"] = "SYN-OTHER-STUB"
            conflicted = one(conflict)
            self.assertNotEqual(conflicted["observation_id"], first["observation_id"])
            m3 = gulf.merge_into_staging([conflicted], target)
            self.assertEqual(m3["duplicate_rejected"], 1)
            self.assertEqual(target.read_bytes(), snapshot)

    def test_in_file_duplicate_submission_ids_are_rejected(self):
        rows = gulf.process_records(self.duplicates, self.markets, self.index)
        self.assertEqual(rows[0]["diagnostic_disposition"], gulf.ACCEPTED)
        self.assertEqual(rows[1]["errors"], [gulf.R_DUPLICATE_SUBMISSION_ID])

    def test_staging_refuses_production_paths(self):
        for forbidden in (ROOT / "data/inventory/stage", ROOT / "db/stage"):
            with self.assertRaises(ValueError):
                gulf.stage_results([], forbidden)

    # -------------------------------------------------------------- coverage

    def test_coverage_and_missing_field_worklist_are_exact(self):
        rows = gulf.process_records(self.falcon + self.oasis, self.markets, self.index)
        meta = [{"path": "fixtures", "sha256": "synthetic", "records": len(rows)}]
        coverage = gulf.build_coverage(rows, self.markets, self.index, meta)
        self.assertEqual(coverage["totals"]["test_only"], 8)
        self.assertEqual(coverage["totals"]["accepted"], 0)
        self.assertEqual(coverage["totals"]["rejected"], 4)
        self.assertEqual(set(coverage["markets"]), {"AE", "SA", "QA", "KW", "BH", "OM"})
        worklist = {(e["market"], e["manufacturer"], e["missing_field"]) for e in coverage["missing_field_worklist"]}
        self.assertIn(("QA", "Toyota", "vehicle.generation"), worklist)
        self.assertIn(("OM", None, "cost_pack.items[0].unit"), worklist)
        self.assertIn(("OM", None, "cost_pack.items[0].authority"), worklist)
        self.assertIn(("OM", None, "cost_pack.items[0].effective_from"), worklist)
        report = gulf.coverage_markdown(coverage)
        self.assertIn("No record below is accepted evidence", report)
        self.assertIn("Missing-field worklist", report)

    # ------------------------------------------------------ European isolation

    def test_european_records_and_database_are_byte_identical(self):
        before = (sha256_file(INVENTORY), sha256_file(DB))
        inventory = json.loads(INVENTORY.read_text(encoding="utf-8"))
        configs_before = [c["config_id"] for c in inventory["configurations"]]
        markets_before = sorted({o.get("market") for c in inventory["configurations"]
                                 for o in (c.get("market_observations") or [])})
        rows = gulf.process_records(self.falcon + self.oasis + self.duplicates, self.markets, self.index)
        with tempfile.TemporaryDirectory(dir="C:/Temp/TEMP/opencode") as tmp:
            gulf.stage_results(rows, Path(tmp) / "stage")
        after = (sha256_file(INVENTORY), sha256_file(DB))
        self.assertEqual(before, after)
        self.assertEqual(configs_before, [c["config_id"] for c in json.loads(INVENTORY.read_text(encoding="utf-8"))["configurations"]])
        self.assertEqual(markets_before, sorted({o.get("market") for c in json.loads(INVENTORY.read_text(encoding="utf-8"))["configurations"]
                                                for o in (c.get("market_observations") or [])}))
        self.assertEqual(self.index.gcc_observations, 0)
        self.assertNotIn("AE", markets_before)
        self.assertNotIn("SA", markets_before)


if __name__ == "__main__":
    unittest.main()
