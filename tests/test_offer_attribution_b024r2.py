"""B024-R2 offer attribution and date classification regressions.

Pins the document-review corrections: unsupported offer attribution is removed
and held, revision dates are kept as source_document_date (never as price
effective dates), and supported evidence is preserved.
"""
from __future__ import annotations

import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from build_r_int_009_artifacts import _observed_eu_offer  # noqa: E402

DATA = ROOT / "data/inventory"


class OfferAttributionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inv = json.loads((DATA / "consolidated_vehicle_inventory.json").read_text(encoding="utf-8"))
        cls.by = {c["config_id"]: c for c in cls.inv["configurations"]}
        cls.corrections = json.loads((DATA / "terminus_builder_corrections.json").read_text(encoding="utf-8"))
        cls.rules = cls.corrections["rules"]

    def offer(self, cid, index):
        return self.by[cid]["market_observations"][index]

    def review(self, cid):
        return self.by[cid].get("offer_attribution_review") or []

    def test_wrong_trim_attribution_removed(self):
        # Dacia Spring: the document prices Expression 17.990 and Journey 19.690.
        journey = "dacia.spring.ii-phase-2-neuer-spring.journey-electric-80.fwd.my2026.bev"
        self.assertIsNone(self.offer(journey, 2).get("source_url"))
        staged = [r for r in self.review(journey) if r["offer_index"] == 2]
        self.assertTrue(staged and staged[0]["status"] == "STAGED_FOR_REVIEW")
        self.assertEqual(self.offer(journey, 0).get("price_value"), 19690.0)

    def test_wrong_power_attribution_removed(self):
        # Skoda Elroq 60: document rows state 140 kW (190 PS), configuration says 150 kW.
        cid = "skoda.elroq.elroq-i-model-period-01-2025-04-2026.60-150-kw-204-ps.bev"
        for index in (0, 1):
            self.assertIsNone(self.offer(cid, index).get("source_url"))
        self.assertEqual({r["offer_index"] for r in self.review(cid)}, {0, 1})
        self.assertEqual(self.by[cid]["specs"]["electric_peak_power_kw"], 150.0)  # identity not remapped

    def test_wrong_model_url_provenance_removed(self):
        cid = "renault.scenic.i-e-tech-elektrisch-seit-2024.techno-e-tech-elektrisch-220-comfort-range.fwd.bev"
        self.assertIsNone(self.offer(cid, 2).get("source_url"))
        self.assertIn(2, {r["offer_index"] for r in self.review(cid)})

    def test_adjacent_table_rows_not_cross_attributed(self):
        # Renault 5 AT list: Iconic Five 150 PS = 34.890; Roland Garros 150 PS = 36.590.
        cid = "renault.r5.i-e-tech-elektrisch-seit-2024.roland-garros-e-tech-elektrisch-150-comfort-range.fwd.bev"
        self.assertIsNone(self.offer(cid, 1).get("source_url"))
        self.assertEqual(self.offer(cid, 0).get("price_value"), 36590.0)
        self.assertIn("renault5-e-tech-electric-preisliste.pdf", self.offer(cid, 0).get("source_url") or "")

    def test_promotional_price_never_used_as_uvp(self):
        cid = "leapmotor.b05.life.rwd.my2026.bev"
        promo = [o for o in self.by[cid]["market_observations"] if o.get("market") == "AT" and o.get("price_basis") == "promo_cash"]
        self.assertTrue(promo)
        selected = _observed_eu_offer(self.by[cid], "AT")
        # The promotional offer is excluded from the calculation offer.
        self.assertIsNotNone(selected)
        self.assertNotEqual(selected.get("price_value"), 26990.0)
        self.assertNotIn("promo", str(selected.get("price_basis") or "").lower())
        # Financing amount from the same page is never stored as a vehicle price.
        self.assertNotIn(149.0, {o.get("price_value") for o in self.by[cid]["market_observations"]})

    def test_starting_price_semantics_preserved(self):
        cid = "volkswagen.id-3.neo-e3.style-79-kwh.hatchback.my2026.bev"
        offer = self.offer(cid, 0)
        self.assertEqual(offer.get("price_value"), 48490.0)
        self.assertIn("volkswagen.at", offer.get("source_url") or "")

    def test_secondary_source_classification_preserved_no_oem_promotion(self):
        cid = "tesla.model-y.juniper.standard-rwd.my2025.bev"
        offer = self.offer(cid, 2)
        self.assertEqual(offer.get("source_kind"), "ADAC")
        self.assertEqual(offer.get("source_market"), "DE")
        self.assertIn("adac.de", offer.get("source_url") or "")

    def test_document_dates_are_not_effective_dates(self):
        checked = 0
        for cfg in self.inv["configurations"]:
            for offer in cfg["market_observations"]:
                doc_date = offer.get("source_document_date")
                if not doc_date:
                    continue
                checked += 1
                self.assertNotEqual(offer.get("price_date"), doc_date,
                                    f"{cfg['config_id']}: revision date leaked into price_date")
                self.assertIn("SOURCE_DOCUMENT_DATE", offer.get("date_classification") or "")
        self.assertEqual(checked, 22)

    def test_staged_assertions_preserved(self):
        stage_rules = [r for r in self.rules if str(r.get("rule_id", "")).startswith("B024-STAGE-")]
        self.assertEqual(len(stage_rules), 37)
        for rule in stage_rules:
            cfg = self.by[rule["config_id"]]
            target = cfg["spec_assertions"][rule["assertion_index"]]
            self.assertIn("terminus_b023_staging", target)
            # Staging writes only the staging marker: no admission metadata
            # (source_url/source_market/value_status/basis) is applied.
            self.assertEqual(set(rule["set"]), {"terminus_b023_staging"}, rule["rule_id"])


if __name__ == "__main__":
    unittest.main()
