"""Price-evidence eligibility flags must be explicit; absence is never eligibility.

``apply_research_evidence_to_proposals.apply`` and
``ingest_bulk_catalog.build_staging_record`` used to default a missing
``tco_ready`` / ``catalog_eligible`` to True and a missing ``price_precision``
to ``variant_level``. A model-level price (documented ``tco_ready = false``)
that lost its flags would have been promoted to a variant-level, TCO-ready
price. ``audit_harvest_quality`` already treats the same keys strictly
(``is True``). These tests pin the writers to that rule.
"""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import apply_research_evidence_to_proposals as apply_module  # noqa: E402
import ingest_bulk_catalog as ingest_module  # noqa: E402

PROPOSAL = ROOT / "docs" / "data-sources" / "proposals" / "nissan.nissan.a02.2018.2887803.json"
FLAGS = ("tco_ready", "catalog_eligible", "price_precision")


def identity_row():
    return {
        "consumer_make": "Nissan", "consumer_model": "Leaf 40KWH", "trim": "", "generation": "",
        "source_url": "https://example.invalid/identity", "license": "CC BY 4.0",
        "retrieved_at": "2026-11-21", "reviewed_by": "owner", "confidence": "high",
        "cross_checks": [{"matched": True}],
    }


def price_row(**flags):
    row = {
        "purchase_price_excl_vat_eur": 19151.67, "purchase_price_incl_vat_eur": 22982.0,
        "price_date": "2017-05-01", "currency": "EUR", "market": "AT",
        "source_url": "https://example.invalid/price", "license": "OEM",
        "retrieved_at": "2026-11-21", "confidence": "low",
        "price": {"match": {"uncertainty": "model_level_from_price"}},
    }
    row.update(flags)
    return row


def outputs(updated):
    return {
        "tco_ready": (updated["tco_ready"], updated["price_verification"]["tco_ready"]),
        "catalog_eligible": (updated["catalog_eligible"],
                             updated["price_verification"]["catalog_eligible"]),
        "price_precision": updated["price_verification"]["price_precision"],
    }


class PriceFlagsFailClosedTests(unittest.TestCase):
    def setUp(self):
        self.proposal = json.loads(PROPOSAL.read_text(encoding="utf-8"))

    def apply(self, row):
        return outputs(apply_module.apply(self.proposal, identity_row(), row))

    def stage(self, row):
        config = {"id": "test-source", "source_name": "Test source",
                  "source_url": "https://example.invalid/source", "license": "CC BY 4.0",
                  "extraction_date": "2026-11-30"}
        return outputs(ingest_module.build_staging_record(self.proposal, config, identity_row(), row))

    def test_missing_flags_are_not_eligible_and_precision_is_not_invented(self):
        for build in (self.apply, self.stage):
            with self.subTest(writer=build.__name__):
                result = build(price_row())
                self.assertEqual(result["tco_ready"], (False, False))
                self.assertEqual(result["catalog_eligible"], (False, False))
                self.assertIsNone(result["price_precision"])

    def test_only_literal_true_grants_eligibility(self):
        for truthy in (1, "true", "yes", [True], {"x": 1}):
            for build in (self.apply, self.stage):
                with self.subTest(writer=build.__name__, value=truthy):
                    result = build(price_row(tco_ready=truthy, catalog_eligible=truthy))
                    self.assertEqual(result["tco_ready"], (False, False))
                    self.assertEqual(result["catalog_eligible"], (False, False))

    def test_explicit_flags_are_preserved_exactly(self):
        for build in (self.apply, self.stage):
            with self.subTest(writer=build.__name__):
                result = build(price_row(tco_ready=False, catalog_eligible=True,
                                         price_precision="model_level"))
                self.assertEqual(result["tco_ready"], (False, False))
                self.assertEqual(result["catalog_eligible"], (True, True))
                self.assertEqual(result["price_precision"], "model_level")
                result = build(price_row(tco_ready=True, catalog_eligible=True,
                                         price_precision="variant_level"))
                self.assertEqual(result["tco_ready"], (True, True))
                self.assertEqual(result["price_precision"], "variant_level")

    def test_all_committed_price_evidence_sets_every_flag_explicitly(self):
        # The strict rule changes nothing for committed evidence; this keeps it so.
        data = json.loads((ROOT / "docs/data-sources/price-evidence/v1.json").read_text(encoding="utf-8"))
        self.assertTrue(data["entries"])
        for entry in data["entries"]:
            for flag in FLAGS:
                self.assertIn(flag, entry)


if __name__ == "__main__":
    unittest.main()
