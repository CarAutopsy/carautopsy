"""Server-owned year groups and offer validity (#358 directive). Synthetic data."""
import copy
import sys
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "apps" / "api"))

import engine_service as es  # noqa: E402
from engine.market_offer import eligible_offer_index, market_orderability, offer_evidence  # noqa: E402

TODAY = date(2026, 12, 11)


def record(variant_id, **identity):
    return {"variant_id": variant_id, "identity": {"make": "test", **identity}, "offers": []}


def offer(**window):
    return {"country": "AT", "currency": "EUR", "list_price_minor": 100, **window}


class YearGroupTests(unittest.TestCase):
    def page(self, year, records, limit=50):
        with mock.patch.object(es, "VARIANTS", records):
            return es._vehicle_page(es._search_variants("", "", "", year, ""), limit, 0)

    def test_groups_are_separate_and_counted(self):
        records = [record("closed", model_year_from=2024, model_year_to=2026),
                   record("open-end", model_year_from=2025),
                   record("no-start"), record("end-only", model_year_to=2025),
                   record("old", model_year_from=2020, model_year_to=2021)]
        page = self.page("2025", records)
        self.assertEqual([(i["variant_id"], i["year_group"]) for i in page["items"]],
                         [("closed", "model_year"), ("open-end", "model_year")])
        self.assertEqual((page["total"], page["match_total"], page["possible_total"]), (2, 0, 0))
        self.assertEqual({i["variant_id"] for i in page["year_unknown"]["items"]}, {"no-start", "end-only"})
        self.assertEqual([i["variant_id"] for i in self.page("2026", records)["items"]], ["closed"])

    def test_catalogue_records_stay_discoverable(self):
        page = self.page("2026", es.VARIANTS, limit=100)
        self.assertEqual(page["year_unknown"]["total"],
                         sum(1 for r in es.VARIANTS if not r["identity"].get("model_year_from")))

    def test_without_a_year_nothing_is_grouped(self):
        page = self.page("", [record("no-start")])
        self.assertEqual((page["total"], page["year_unknown"]["total"]), (1, 0))


class OfferValidityTests(unittest.TestCase):
    def test_expired_future_and_malformed_offers_never_price(self):
        for window in ({"valid_to": "2026-12-10"}, {"valid_from": "2027-01-01"}, {"valid_to": "soon"}):
            with self.subTest(window=window):
                self.assertIsNone(eligible_offer_index({"offers": [offer(**window)]}, "AT", TODAY))

    def test_only_a_stated_current_window_is_orderable(self):
        cases = (({"valid_from": "2026-01-01", "valid_to": "2026-12-31"}, "current"),
                 ({"price_date": "2026-12-01"}, "unconfirmed"), ({"valid_to": "2026-01-01"}, "expired"))
        for window, expected in cases:
            status = market_orderability({"offers": [offer(**window)]}, TODAY)["AT"]
            self.assertEqual(status["status"], "none" if expected == "expired" else expected)
            self.assertFalse(status["orderable"])  # a window alone is not availability

    def test_nothing_is_orderable_without_master_proof(self):
        window = {"valid_from": "2026-01-01", "valid_to": "2026-12-31", "license": "any text"}
        record_ = {"offers": [offer(availability="available_to_order", **window)]}
        self.assertEqual(market_orderability(record_, TODAY)["AT"], {"status": "current", "orderable": False})

    def test_bad_offers_never_price(self):
        window = {"valid_from": "2026-01-01", "valid_to": "2026-12-31"}
        for bad in ({"availability": "withdrawn"}, {"currency": "CHF"}, {"list_price_minor": 0}, {"market": "DE"}):
            with self.subTest(bad=bad):
                self.assertIsNone(eligible_offer_index({"offers": [offer(**{**window, **bad})]}, "AT", TODAY))

    def test_current_offer_wins_and_competing_prices_are_ambiguous(self):
        window = {"valid_from": "2026-01-01", "valid_to": "2026-12-31"}
        old = offer(price_date="2026-12-01")
        old["list_price_minor"] = 1
        self.assertEqual(eligible_offer_index({"offers": [old, offer(**window)]}, "AT", TODAY), 1)
        twin = [offer(**window), offer(**window)]
        self.assertEqual(eligible_offer_index({"offers": twin}, "AT", TODAY), 0)
        twin[1]["price_date"] = "2026-11-01"  # same price, different evidence
        self.assertIsNone(eligible_offer_index({"offers": twin}, "AT", TODAY))
        other = offer(**window)
        other["list_price_minor"] += 100
        record_ = {"offers": [offer(**window), other]}
        self.assertEqual(market_orderability(record_, TODAY)["AT"]["status"], "ambiguous")
        self.assertIsNone(eligible_offer_index(record_, "AT", TODAY))

    def test_unconfirmed_price_is_labelled_indicative(self):
        evidence = offer_evidence({"offers": [offer(price_date="2026-12-01")]}, "AT", TODAY)
        self.assertTrue(evidence["indicative"])
        self.assertEqual(evidence["price_observed_on"], "2026-12-01")
        self.assertIn("not confirmed", evidence["limitation"])


if __name__ == "__main__":
    unittest.main()
