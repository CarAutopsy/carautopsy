"""Regression tests for flight provider adapters (Ignav, SerpApi, Duffel).

All tests use offline fixtures and injected transports — no network calls,
no real credentials.  The Duffel adapter is verified as always disabled.
"""
from __future__ import annotations

import json
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
DATA_CONNECTORS = ROOT / "data-connectors"
for _p in (str(ROOT), str(SCRIPTS), str(DATA_CONNECTORS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from data_connectors.flight_providers import (  # noqa: E402
    FlightOffer, FlightLeg, BaggageAllowance, MandatoryCharge,
    ProviderResult, ConvergedFlightSearch,
    read_ignav_key, read_serpapi_key, ignav_key_present, serpapi_key_present,
    redact, safe_error,
    load_rates, to_eur, DEFAULT_RATES,
    deduplicate, DedupCluster, dedup_results,
    build_round_trip, RoundTripQuote, combine_mandatory_charges,
    search_ignav, search_serpapi, search_duffel,
    IGNAV_PROVIDER_ID, SERPAPI_PROVIDER_ID, DUFFEL_PROVIDER_ID, DUFFEL_DISABLED,
)

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "flight_providers"


class FakeResponse:
    def __init__(self, status_code, payload=None, raise_json=False):
        self.status_code = status_code
        self._payload = payload
        self._raise_json = raise_json

    def json(self):
        if self._raise_json:
            raise ValueError("malformed json body")
        return self._payload


# ---------------------------------------------------------------------------
# Credentials
# ---------------------------------------------------------------------------

class CredentialsTests(unittest.TestCase):
    def test_read_ignav_key_from_environ(self):
        self.assertIsNone(read_ignav_key({"IGNAV_API_KEY": ""}))
        self.assertIsNone(read_ignav_key({}))
        self.assertEqual(read_ignav_key({"IGNAV_API_KEY": "ignav-key-123"}), "ignav-key-123")

    def test_read_serpapi_key_from_environ(self):
        self.assertIsNone(read_serpapi_key({"SERPAPI_API_KEY": ""}))
        self.assertIsNone(read_serpapi_key({}))
        self.assertEqual(read_serpapi_key({"SERPAPI_API_KEY": "serp-key-456"}), "serp-key-456")

    def test_key_present_checks(self):
        self.assertTrue(ignav_key_present({"IGNAV_API_KEY": "x"}))
        self.assertFalse(ignav_key_present({}))
        self.assertTrue(serpapi_key_present({"SERPAPI_API_KEY": "x"}))
        self.assertFalse(serpapi_key_present({}))

    def test_redact_never_emits_secret(self):
        secret = "super-secret-key"
        text = f"Authorization: Bearer {secret} api_key={secret}"
        redacted = redact(text, secret)
        self.assertNotIn(secret, redacted)
        self.assertIn("[REDACTED]", redacted)

    def test_safe_error_no_secret(self):
        secret = "secret-value"
        exc = ValueError(f"failed with {secret}")
        msg = safe_error(exc, secret)
        self.assertNotIn(secret, msg)

# ---------------------------------------------------------------------------
# Currency
# ---------------------------------------------------------------------------

class CurrencyTests(unittest.TestCase):
    def test_to_eur_known_currency(self):
        rates = {"USD": 0.92, "TWD": 0.029, "EUR": 1.0}
        self.assertAlmostEqual(to_eur(100, "USD", rates), 92.0)
        self.assertAlmostEqual(to_eur(1000, "TWD", rates), 29.0)
        self.assertAlmostEqual(to_eur(50, "EUR", rates), 50.0)

    def test_to_eur_unknown_currency_returns_none(self):
        rates = {"USD": 0.92}
        self.assertIsNone(to_eur(100, "XYZ", rates))

    def test_to_eur_none_amount_returns_none(self):
        self.assertIsNone(to_eur(None, "USD", {"USD": 0.92}))

    def test_default_rates_include_major_currencies(self):
        self.assertIn("EUR", DEFAULT_RATES)
        self.assertIn("USD", DEFAULT_RATES)
        self.assertIn("TWD", DEFAULT_RATES)
        self.assertEqual(DEFAULT_RATES["EUR"], 1.0)

    def test_load_rates_from_fixture(self):
        fx_path = str(FIXTURES / "fx_rates.json")
        rates = load_rates(fx_path)
        self.assertEqual(rates["TWD"], 0.029)
        self.assertEqual(rates["USD"], 0.92)

# ---------------------------------------------------------------------------
# Dedup
# ---------------------------------------------------------------------------

class DedupTests(unittest.TestCase):
    def _make_offer(self, offer_id, origin="TPE", dest="MNL", date="2027-01-15",
                    price=100.0, currency="EUR", provider="ignav", flight_no="IG100"):
        return FlightOffer(
            offer_id=offer_id,
            provider=provider,
            source_url="https://example.com/search",
            origin_airport=origin,
            destination_airport=dest,
            departure_date=date,
            return_date="2027-01-17",
            price_native=price,
            price_currency=currency,
            price_eur=price,
            legs=[
                FlightLeg(
                    carrier="CI", flight_number=flight_no,
                    origin_airport=origin, destination_airport=dest,
                    departure_utc="2027-01-15T06:00:00Z",
                    arrival_utc="2027-01-15T09:00:00Z",
                    duration_minutes=180,
                )
            ],
        )

    def test_deduplicate_identical_offers(self):
        o1 = self._make_offer("A", price=100.0)
        o2 = self._make_offer("B", price=100.0, flight_no="IG100")
        cluster = deduplicate([o1, o2], provider_priority=["ignav", "serpapi"])
        self.assertEqual(len(cluster.offers), 1)  # deduped to one canonical
        self.assertEqual(cluster.duplicate_count, 1)
        self.assertIsNotNone(cluster.canonical)

    def test_deduplicate_different_prices_kept_separate(self):
        o1 = self._make_offer("A", price=100.0, flight_no="IG100")
        o2 = self._make_offer("B", price=200.0, flight_no="IG100")
        cluster = deduplicate([o1, o2])
        self.assertEqual(len(cluster.offers), 2)  # different prices = separate
        self.assertEqual(cluster.duplicate_count, 0)

    def test_deduplicate_empty_list(self):
        cluster = deduplicate([])
        self.assertEqual(cluster.offers, [])
        self.assertIsNone(cluster.canonical)
        self.assertEqual(cluster.duplicate_count, 0)

    def test_dedup_results_flattens_and_dedups(self):
        r1 = ProviderResult(
            provider="ignav", offers=[self._make_offer("A", price=100.0)],
            network_calls=1, retry_count=0, status="OK",
        )
        r2 = ProviderResult(
            provider="serpapi", offers=[self._make_offer("B", price=100.0, flight_no="IG100")],
            network_calls=1, retry_count=0, status="OK",
        )
        merged = dedup_results([r1, r2], provider_priority=["ignav", "serpapi"])
        self.assertEqual(len(merged), 1)  # deduped to one canonical
        self.assertEqual(merged[0].provider, "ignav")

# ---------------------------------------------------------------------------
# Round-trip
# ---------------------------------------------------------------------------

class RoundTripTests(unittest.TestCase):
    def _outbound(self):
        return FlightOffer(
            offer_id="OUT-1", provider="ignav",
            source_url="https://example.com/search",
            origin_airport="TPE", destination_airport="MNL",
            departure_date="2027-01-15", return_date=None,
            price_native=100.0, price_currency="EUR", price_eur=100.0,
            legs=[FlightLeg(
                carrier="CI", flight_number="CI801",
                origin_airport="TPE", destination_airport="MNL",
                departure_utc="2027-01-15T06:00:00Z",
                arrival_utc="2027-01-15T09:00:00Z", duration_minutes=180,
            )],
            mandatory_charges=[MandatoryCharge("tax", 10.0, "EUR")],
            expiry_utc="2027-01-10T23:59:59Z",
        )

    def _return(self):
        return FlightOffer(
            offer_id="RET-1", provider="ignav",
            source_url="https://example.com/search",
            origin_airport="MNL", destination_airport="TPE",
            departure_date="2027-01-17", return_date=None,
            price_native=100.0, price_currency="EUR", price_eur=100.0,
            legs=[FlightLeg(
                carrier="CI", flight_number="CI802",
                origin_airport="MNL", destination_airport="TPE",
                departure_utc="2027-01-17T14:00:00Z",
                arrival_utc="2027-01-17T17:00:00Z", duration_minutes=180,
            )],
            mandatory_charges=[MandatoryCharge("tax", 10.0, "EUR")],
            expiry_utc="2027-01-10T23:59:59Z",
        )

    def test_build_round_trip_valid(self):
        quote = build_round_trip(self._outbound(), self._return())
        self.assertTrue(quote.is_valid)
        self.assertEqual(quote.total_price_native, 220.0)
        self.assertEqual(quote.total_price_eur, 220.0)
        self.assertEqual(quote.validation_errors, [])

    def test_build_round_trip_return_before_departure(self):
        ret = self._return()
        ret.departure_date = "2027-01-10"  # before outbound
        quote = build_round_trip(self._outbound(), ret)
        self.assertFalse(quote.is_valid)
        self.assertIn("before", quote.validation_errors[0])

    def test_build_round_trip_mismatched_airports(self):
        out = self._outbound()
        ret = self._return()
        ret.origin_airport = "HKG"  # wrong origin
        quote = build_round_trip(out, ret)
        self.assertFalse(quote.is_valid)

    def test_combine_mandatory_charges_dedupes(self):
        o1 = self._outbound()
        o2 = self._return()
        charges = combine_mandatory_charges(o1, o2)
        # Both have "tax" 10.0 EUR, should be deduplicated
        self.assertEqual(len(charges), 1)

# ---------------------------------------------------------------------------
# Ignav adapter
# ---------------------------------------------------------------------------

class IgnavAdapterTests(unittest.TestCase):
    def _success_transport(self, method, url, headers, timeout, body=None):
        fixture = json.loads((FIXTURES / "ignav_response.json").read_text(encoding="utf-8"))
        return FakeResponse(200, fixture)

    def _auth_denied_transport(self, method, url, headers, timeout, body=None):
        return FakeResponse(401, {"error": "unauthorized"})

    def _transient_then_success_transport(self, method, url, headers, timeout, body=None):
        calls = []
        def transport(m, u, h, t, b=None):
            calls.append(1)
            if len(calls) == 1:
                return FakeResponse(503, None)
            return FakeResponse(200, json.loads((FIXTURES / "ignav_response.json").read_text(encoding="utf-8")))
        return transport

    def test_missing_secret(self):
        result = search_ignav(
            origin="TPE", destination="MNL", departure_date="2027-01-15",
            secret=None, environ={},
        )
        self.assertEqual(result.status, "MISSING_SECRET")
        self.assertEqual(result.network_calls, 0)
        self.assertEqual(result.error_code, "MISSING_SECRET")

    def test_successful_search(self):
        result = search_ignav(
            origin="TPE", destination="MNL", departure_date="2027-01-15",
            secret="ignav-key", transport=self._success_transport,
        )
        self.assertEqual(result.status, "OK")
        self.assertEqual(len(result.offers), 2)
        self.assertEqual(result.offers[0].offer_id, "IGN-001")
        self.assertEqual(result.offers[0].provider, "ignav")
        self.assertEqual(result.offers[0].price_native, 8500.0)
        self.assertEqual(result.offers[0].price_currency, "TWD")
        self.assertIsNotNone(result.offers[0].price_eur)
        self.assertEqual(result.network_calls, 1)

    def test_auth_denied(self):
        result = search_ignav(
            origin="TPE", destination="MNL", departure_date="2027-01-15",
            secret="ignav-key", transport=self._auth_denied_transport,
        )
        self.assertEqual(result.status, "AUTH_DENIED")
        self.assertEqual(result.network_calls, 1)

    def test_retry_on_transient(self):
        transport = self._transient_then_success_transport("GET", "http://example.com", {}, (10.0, 30.0))
        result = search_ignav(
            origin="TPE", destination="MNL", departure_date="2027-01-15",
            secret="ignav-key", transport=transport,
        )
        self.assertEqual(result.status, "OK")
        self.assertGreaterEqual(result.retry_count, 1)

    def test_normalized_offer_has_required_fields(self):
        result = search_ignav(
            origin="TPE", destination="MNL", departure_date="2027-01-15",
            secret="ignav-key", transport=self._success_transport,
        )
        offer = result.offers[0]
        self.assertIsNotNone(offer.offer_id)
        self.assertIsNotNone(offer.origin_airport)
        self.assertIsNotNone(offer.destination_airport)
        self.assertIsNotNone(offer.departure_date)
        self.assertIsNotNone(offer.price_native)
        self.assertIsNotNone(offer.price_currency)
        self.assertIsNotNone(offer.expiry_utc)
        self.assertEqual(offer.evidence_class, "SYNTHETIC_FIXTURE_UNVERIFIED")

    def test_offer_to_dict(self):
        result = search_ignav(
            origin="TPE", destination="MNL", departure_date="2027-01-15",
            secret="ignav-key", transport=self._success_transport,
        )
        d = result.offers[0].to_dict()
        self.assertIn("offer_id", d)
        self.assertIn("provider", d)
        self.assertIn("price_native", d)
        self.assertIn("price_eur", d)
        self.assertIn("legs", d)
        self.assertIn("baggage", d)
        self.assertIn("mandatory_charges", d)
        self.assertIn("expiry_utc", d)

# ---------------------------------------------------------------------------
# SerpApi adapter
# ---------------------------------------------------------------------------

class SerpApiAdapterTests(unittest.TestCase):
    def _success_transport(self, method, url, headers, timeout, body=None):
        fixture = json.loads((FIXTURES / "serpapi_response.json").read_text(encoding="utf-8"))
        return FakeResponse(200, fixture)

    def _auth_denied_transport(self, method, url, headers, timeout, body=None):
        return FakeResponse(401, {"error": "unauthorized"})

    def test_missing_secret(self):
        result = search_serpapi(
            origin="TPE", destination="MNL", departure_date="2027-01-15",
            secret=None, environ={},
        )
        self.assertEqual(result.status, "MISSING_SECRET")
        self.assertEqual(result.network_calls, 0)

    def test_successful_search(self):
        result = search_serpapi(
            origin="TPE", destination="MNL", departure_date="2027-01-15",
            secret="serp-key", transport=self._success_transport,
        )
        self.assertEqual(result.status, "OK")
        self.assertEqual(len(result.offers), 1)
        self.assertEqual(result.offers[0].offer_id, "SP-001")
        self.assertEqual(result.offers[0].provider, "serpapi")
        self.assertEqual(result.offers[0].price_native, 295.0)
        self.assertEqual(result.offers[0].price_currency, "USD")
        self.assertIsNotNone(result.offers[0].price_eur)

    def test_auth_denied(self):
        result = search_serpapi(
            origin="TPE", destination="MNL", departure_date="2027-01-15",
            secret="serp-key", transport=self._auth_denied_transport,
        )
        self.assertEqual(result.status, "AUTH_DENIED")

# ---------------------------------------------------------------------------
# Duffel adapter — always disabled
# ---------------------------------------------------------------------------

class DuffelAdapterTests(unittest.TestCase):
    def test_duffel_always_disabled(self):
        result = search_duffel(
            origin="TPE", destination="MNL", departure_date="2027-01-15",
            secret="duffel-key", transport=lambda *a, **k: (_ for _ in ()).throw(RuntimeError("must not be called")),
        )
        self.assertEqual(result.status, "DISABLED")
        self.assertEqual(result.error_code, "DUFFEL_DISABLED")
        self.assertEqual(result.network_calls, 0)
        self.assertEqual(len(result.offers), 0)

    def test_duffel_disabled_flag(self):
        self.assertTrue(DUFFEL_DISABLED)

# ---------------------------------------------------------------------------
# ConvergedFlightSearch
# ---------------------------------------------------------------------------

class ConvergedFlightSearchTests(unittest.TestCase):
    def test_converged_search_to_dict(self):
        offer = FlightOffer(
            offer_id="TEST-1", provider="ignav",
            source_url="https://example.com",
            origin_airport="TPE", destination_airport="MNL",
            departure_date="2027-01-15", return_date="2027-01-17",
            price_native=100.0, price_currency="EUR", price_eur=100.0,
        )
        search = ConvergedFlightSearch(
            origin_airport="TPE",
            destination_airport="MNL",
            departure_date="2027-01-15",
            return_date="2027-01-17",
            offers=[offer],
            total_offers=1,
            providers_queried=["ignav", "serpapi"],
            providers_successful=["ignav"],
            deduplicated=True,
            network_calls_total=1,
            retry_count_total=0,
        )
        d = search.to_dict()
        self.assertEqual(d["origin_airport"], "TPE")
        self.assertEqual(d["destination_airport"], "MNL")
        self.assertEqual(d["total_offers"], 1)
        self.assertEqual(d["providers_queried"], ["ignav", "serpapi"])
        self.assertTrue(d["deduplicated"])
        self.assertEqual(len(d["offers"]), 1)

# ---------------------------------------------------------------------------
# Provider IDs
# ---------------------------------------------------------------------------

class ProviderIdTests(unittest.TestCase):
    def test_provider_ids(self):
        self.assertEqual(IGNAV_PROVIDER_ID, "ignav")
        self.assertEqual(SERPAPI_PROVIDER_ID, "serpapi")
        self.assertEqual(DUFFEL_PROVIDER_ID, "duffel")


if __name__ == "__main__":
    unittest.main()
