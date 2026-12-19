"""Regression tests for the unified Austrian offer selection policy (B002)."""
from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from offer_selection import select_offer  # noqa: E402

REF = dt.date(2026, 12, 18)


def offer(**over):
    o = {"market": "AT", "country": "AT", "currency": "EUR", "price_value": 40000.0,
         "price_basis": "uvp_gross", "price_date": "2026-10-01", "source_id": "S1",
         "source_ids": ["S1"], "source_url": "https://example.org/s1.pdf"}
    o.update(over)
    return o


def cfg(offers, **over):
    c = {"config_id": "example.one.bev", "market_observations": offers}
    c.update(over)
    return c


class OfferSelectionTests(unittest.TestCase):
    def test_austria_only_and_newest_preferred(self):
        sel = select_offer(cfg([
            offer(price_value=39000.0, price_date="2026-01-01", source_id="OLD"),
            offer(price_value=41000.0, price_date="2026-11-01", source_id="NEW"),
            offer(market="DE", country="DE", price_value=36000.0, price_date="2026-12-01", source_id="DE"),
        ]), REF)
        self.assertEqual(sel["status"], "SELECTED")
        self.assertEqual(sel["selected"]["source_id"], "NEW")
        self.assertEqual(sel["selected"]["price_value"], 41000.0)

    def test_promotional_and_financing_prices_excluded(self):
        sel = select_offer(cfg([
            offer(price_value=26000.0, price_basis="promo_cash", source_id="PROMO"),
            offer(price_value=28000.0, price_basis="financing_rate", source_id="FIN"),
            offer(price_value=30000.0, source_id="UVP"),
        ]), REF)
        self.assertEqual(sel["selected"]["source_id"], "UVP")

    def test_staged_attribution_excluded(self):
        c = cfg([offer(source_id="STAGED")], offer_attribution_review=[{"offer_index": 0, "status": "STAGED_FOR_REVIEW"}])
        self.assertEqual(select_offer(c, REF)["status"], "NONE")

    def test_non_price_quarantine_still_selects_the_price(self):
        # A quarantine about another field (mass/WLTP) must not block the car's price.
        c = cfg([offer(source_id="OK")], quarantine_notices=[{"source_id": "S1", "reason": "mass/WLTP ranges staged"}])
        sel = select_offer(c, REF)
        self.assertEqual(sel["status"], "SELECTED")
        self.assertEqual(sel["selected"]["source_id"], "OK")

    def test_price_quarantine_excludes_only_that_offer(self):
        c = cfg([offer(source_id="Q", source_ids=["Q"], price_value=40000.0),
                 offer(source_id="OK", source_ids=["OK"], price_value=41000.0, price_date="2026-11-01")],
                quarantine_notices=[{"source_id": "Q", "reason": "AT list price staged for review"}])
        sel = select_offer(c, REF)
        self.assertEqual(sel["status"], "SELECTED")
        self.assertEqual(sel["selected"]["source_id"], "OK")

    def test_old_price_excluded(self):
        sel = select_offer(cfg([offer(price_date="2024-01-01", source_id="OLD")]), REF)
        self.assertEqual(sel["status"], "NONE")

    def test_conflict_is_reported_not_position_selected(self):
        sel = select_offer(cfg([
            offer(price_value=40000.0, source_id="A", price_date=None),
            offer(price_value=41000.0, source_id="B", price_date=None),
        ]), REF)
        self.assertEqual(sel["status"], "CONFLICT")
        self.assertIsNone(sel["selected"])
        self.assertEqual({c["source_id"] for c in sel["conflict_candidates"]}, {"A", "B"})

    def test_bdp_fallback_is_labelled_estimate_with_original_market(self):
        sel = select_offer(cfg([offer(market="IT", country="IT", price_basis="bdp_gross", source_id="BDP-IT")]), REF)
        self.assertEqual(sel["status"], "BDP_FALLBACK_ESTIMATE")
        self.assertTrue(sel["fallback"]["is_demo_estimate"])
        self.assertEqual(sel["fallback"]["original_market"], "IT")

    def test_no_at_offer_no_fallback_without_bdp(self):
        sel = select_offer(cfg([offer(market="DE", country="DE", source_id="DE")]), REF)
        self.assertEqual(sel["status"], "NONE")

    def test_document_date_is_not_an_effective_date(self):
        sel = select_offer(cfg([offer(price_date=None, source_document_date="2026-11-04",
                                      date_classification="SOURCE_DOCUMENT_DATE (Stand/Datenstand) - not a price effective date")]), REF)
        self.assertIsNone(sel["price_effective_date"])
        self.assertEqual(sel["source_document_date"], "2026-11-04")


if __name__ == "__main__":
    unittest.main()
