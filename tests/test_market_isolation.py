"""A market is priced only by its own eligible EUR offer."""
import copy
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "apps" / "api"))

import engine_service as es  # noqa: E402
from tco_adapter import adapt_record  # noqa: E402

BASE = "renault.5.etech.52kwh-150"
NO_OFFER = "no offer|calculation-ready"
DATED = {"scenario_registration_date": "2026-01-15"}


def offer(market, gross=3000000, currency="EUR"):
    return {"country": market, "currency": currency, "list_price_minor": gross,
            "purchase_price_excl_vat_eur": gross / 120 if gross else None}


class MarketIsolationTests(unittest.TestCase):
    def setUp(self):
        self.template = copy.deepcopy(es._variant_by_id(BASE))
        self.records = {}
        patcher = mock.patch.object(es, "_variant_by_id", lambda vid: copy.deepcopy(self.records.get(vid)))
        patcher.start()
        self.addCleanup(patcher.stop)

    def add(self, variant_id, *offers):
        record = copy.deepcopy(self.template)
        record.update(variant_id=variant_id, offers=list(offers))
        self.records[variant_id] = record
        return record

    def assert_all_endpoints_reject(self, variant_id, country):
        base = {"variant_id": variant_id, "country": country, **DATED}
        for name, call in (("scenario", lambda: es._calculate_scenario(base)),
                           ("report", lambda: es._report(base)),
                           ("finance", lambda: es._finance({**base, "type": "cash", "resale_cents": 1}))):
            with self.subTest(endpoint=name), self.assertRaisesRegex(ValueError, NO_OFFER):
                call()
        adapted = adapt_record(self.records[variant_id], country)
        self.assertFalse(adapted["accepted"])
        self.assertIsNone(adapted["tco_input"])

    def test_at_only_vehicle_in_de(self):
        self.add("synthetic.at", offer("AT"))
        self.assert_all_endpoints_reject("synthetic.at", "DE")

    def test_de_only_vehicle_in_at(self):
        self.add("synthetic.de", offer("DE"))
        self.assert_all_endpoints_reject("synthetic.de", "AT")
        self.assertEqual(es._calculate_scenario({"variant_id": "synthetic.de", "country": "DE", **DATED})
                         ["tco"]["list_price_eur"], 30000.0)

    def test_each_market_uses_its_own_offer(self):
        self.add("synthetic.both", offer("AT", 3100000), offer("DE", 2900000))
        for country, price in (("AT", 31000.0), ("DE", 29000.0)):
            payload = {"variant_id": "synthetic.both", "country": country, **DATED}
            self.assertEqual(es._calculate_scenario(payload)["tco"]["list_price_eur"], price)
            finance = es._finance({**payload, "type": "cash", "resale_cents": 1})
            self.assertIn(str(int(price * 100)), json.dumps(finance))

    def test_incorrect_currency(self):
        self.add("synthetic.chf", offer("DE", currency="CHF"))
        self.assert_all_endpoints_reject("synthetic.chf", "DE")

    def test_missing_price_and_conflicting_market_tags(self):
        self.add("synthetic.unpriced", offer("DE", None))
        self.assert_all_endpoints_reject("synthetic.unpriced", "DE")
        self.add("synthetic.conflict", dict(offer("DE"), market="AT"))
        self.assert_all_endpoints_reject("synthetic.conflict", "DE")

    def test_multi_vehicle_report_with_one_ineligible_vehicle(self):
        self.add("synthetic.de", offer("DE"))
        self.add("synthetic.at", offer("AT"))
        for order in (["synthetic.de", "synthetic.at"], ["synthetic.at", "synthetic.de"]):
            with self.subTest(order=order), self.assertRaisesRegex(ValueError, NO_OFFER):
                es._report({"variant_ids": order, "country": "DE", **DATED})

    def test_user_supplied_price_estimate_still_works_and_is_labelled(self):
        result = es._estimate_bev({
            "country": "DE", "gross_price_eur": 33333, "own_weight_kg": 1500, "maximum_mass_kg": 1900,
            "continuous_power_kw": 70, "consumption_kwh_100km": 16, "registration_date": "2026-03-01",
            "years": 5, "annual_km": 15000, "identity": {"make": "Synthetic", "model": "S"},
            "finance": {"type": "cash", "resale_cents": 1000000},
        })
        self.assertTrue(result["estimate"])
        self.assertEqual(result["assumptions"]["gross_price_eur"], 33333)
        self.assertEqual(result["tco"]["list_price_eur"], 33333.0)

    def test_responses_drop_internal_references(self):
        payload = {"a": "atlas:x#y", "b": ["catalog:z.json", "https://example.com/p"],
                   "c": [{"source_url": "atlas://b014/q"}], "d": "Atlas Peak"}
        self.assertEqual(es._public_refs(payload), {
            "a": None, "b": ["https://example.com/p"], "c": [{"source_url": None}], "d": "Atlas Peak"})


if __name__ == "__main__":
    unittest.main()
