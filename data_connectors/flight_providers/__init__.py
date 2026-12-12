"""Flight provider adapters — Ignav (primary), SerpApi Google Flights (secondary),
Duffel (disabled).  All output is RESEARCH_ONLY until source-specific
activation is approved by the owner.

Public API:
    flight_offer      - Common normalized FlightOffer / ProviderResult contract
    credentials       - Server-side IGNAV_API_KEY / SERPAPI_API_KEY loading
    retry             - Bounded retries for provider HTTP calls
    usage             - Per-provider usage accounting
    currency          - Native currency and EUR conversion
    dedup             - Provider-independent deduplication
    roundtrip         - Round-trip price accounting
    ignav_adapter     - Ignav primary provider adapter
    serpapi_adapter   - SerpApi Google Flights secondary provider adapter
    duffel_adapter    - Duffel adapter (disabled, no network calls)
"""
from __future__ import annotations

from .flight_offer import FlightOffer, FlightLeg, BaggageAllowance, MandatoryCharge, ProviderResult, ConvergedFlightSearch
from .credentials import read_ignav_key, read_serpapi_key, ignav_key_present, serpapi_key_present, redact, safe_error
from .retry import request_with_retry, FlightRetryError, TRANSIENT_HTTP_STATUSES
from .usage import ProviderUsage, UsageAccount
from .currency import load_rates, to_eur, DEFAULT_RATES
from .dedup import deduplicate, DedupCluster, dedup_results
from .roundtrip import build_round_trip, RoundTripQuote, combine_mandatory_charges
from .ignav_adapter import search_ignav, PROVIDER_ID as IGNAV_PROVIDER_ID
from .serpapi_adapter import search_serpapi, PROVIDER_ID as SERPAPI_PROVIDER_ID
from .duffel_adapter import search_duffel, PROVIDER_ID as DUFFEL_PROVIDER_ID, DUFFEL_DISABLED

__all__ = [
    "FlightOffer", "FlightLeg", "BaggageAllowance", "MandatoryCharge",
    "ProviderResult", "ConvergedFlightSearch",
    "read_ignav_key", "read_serpapi_key", "ignav_key_present", "serpapi_key_present",
    "redact", "safe_error",
    "request_with_retry", "FlightRetryError", "TRANSIENT_HTTP_STATUSES",
    "ProviderUsage", "UsageAccount",
    "load_rates", "to_eur", "DEFAULT_RATES",
    "deduplicate", "DedupCluster", "dedup_results",
    "build_round_trip", "RoundTripQuote", "combine_mandatory_charges",
    "search_ignav", "search_serpapi", "search_duffel",
    "IGNAV_PROVIDER_ID", "SERPAPI_PROVIDER_ID", "DUFFEL_PROVIDER_ID", "DUFFEL_DISABLED",
]
