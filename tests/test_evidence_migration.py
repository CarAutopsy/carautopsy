"""Round-trip and fail-closed tests for scripts/evidence_migration.py (B021)."""
from __future__ import annotations

import copy
import sys
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import evidence_migration as em  # noqa: E402


def offer(**over):
    o = {"market": "AT", "price_value": 42000.0, "currency": "EUR", "price_basis": "oem_list_price_brutto_eur",
         "price_date": "2026-12-17", "source_id": "S1"}
    o.update(over)
    return o


def record(**over):
    r = {"config_id": "example.one.bev", "market_observations": [offer()],
         "spec_assertions": [{"field": "electric_continuous_power_kw", "value": 70.0, "source_kind": "OEM", "source_id": "A1", "basis": "30_MIN"}]}
    r.update(over)
    return r


class EvidenceMigrationTests(unittest.TestCase):
    def test_migration_is_idempotent(self):
        once = em.migrate_record(record())
        twice = em.migrate_record(once)
        self.assertEqual(once, twice)

    def test_input_record_is_never_mutated(self):
        rec = record()
        original = copy.deepcopy(rec)
        em.migrate_record(rec)
        self.assertEqual(rec, original)

    def test_original_labels_and_values_preserved(self):
        out = em.migrate_record(record())
        ev = out["offers"][0]["evidence"]
        self.assertEqual(ev["source_price_basis_label"], "oem_list_price_brutto_eur")
        self.assertEqual(ev["measurement_basis"], "oem_list_price_brutto_eur")
        self.assertEqual(ev["original_value"], 42000.0)
        self.assertEqual(ev["normalized_value"], 42000.0)

    def test_missing_status_becomes_unreviewed_never_verified(self):
        out = em.migrate_record(record())
        self.assertEqual(out["offers"][0]["evidence"]["value_status"], "UNREVIEWED")
        self.assertEqual(out["assertions"][0]["evidence"]["value_status"], "UNREVIEWED")

    def test_verified_without_digest_is_downgraded(self):
        rec = record(market_observations=[offer(value_status="VERIFIED")])
        out = em.migrate_record(rec)
        self.assertEqual(out["offers"][0]["evidence"]["value_status"], "OWNER_DECISION_REQUIRED")
        self.assertEqual(em.validate_evidence(out), [])

    def test_date_precision_never_invents_effective_date(self):
        day = em.migrate_record(record())
        self.assertEqual(day["offers"][0]["evidence"]["date_precision"], "DAY")
        self.assertEqual(day["offers"][0]["evidence"]["effective_date"], "2026-12-17")
        month = em.migrate_record(record(market_observations=[offer(price_date="2026-12")]))
        self.assertEqual(month["offers"][0]["evidence"]["date_precision"], "MONTH")
        self.assertIsNone(month["offers"][0]["evidence"]["effective_date"])
        none = em.migrate_record(record(market_observations=[offer(price_date=None)]))
        self.assertEqual(none["offers"][0]["evidence"]["date_precision"], "UNKNOWN")
        self.assertIsNone(none["offers"][0]["evidence"]["effective_date"])

    def test_source_market_never_inferred_from_offer_market(self):
        out = em.migrate_record(record())
        self.assertIsNone(out["offers"][0]["evidence"]["source_market"])

    def test_validation_rejects_75kg_derivation(self):
        rec = em.migrate_record(record())
        rec["assertions"][0]["field"] = "at_own_weight_kg"
        rec["assertions"][0]["evidence"]["measurement_basis"] = "EU_MASS_MINUS_75"
        self.assertTrue(any("75 kg" in v for v in em.validate_evidence(rec)))

    def test_validation_rejects_peak_as_continuous(self):
        rec = em.migrate_record(record())
        rec["assertions"][0]["evidence"]["measurement_basis"] = "PEAK"
        self.assertTrue(any("30-min" in v for v in em.validate_evidence(rec)))

    def test_validation_rejects_promotional_to_uvp_transform(self):
        rec = em.migrate_record(record(market_observations=[offer(price_basis="promo_cash")]))
        rec["offers"][0]["evidence"]["measurement_basis"] = "uvp_gross"  # simulated transform
        self.assertTrue(any("promotional" in v for v in em.validate_evidence(rec)))

    def test_migration_fingerprint_is_stable(self):
        self.assertEqual(em.migration_fingerprint(), em.migration_fingerprint())
        self.assertEqual(len(em.migration_fingerprint()), 64)


if __name__ == "__main__":
    unittest.main()
