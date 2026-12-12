"""Common normalized flight-offer contract for all flight providers.

Every provider adapter returns observations conforming to this contract.
Fields are provider-agnostic so downstream deduplication, round-trip
accounting and the CONVERGENCE engine service can treat offers from
Ignav, SerpApi Google Flights and (when enabled) Duffel uniformly.

Classification: RESEARCH_ONLY until source-specific activation is approved.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass
class BaggageAllowance:
    """Carry-on and checked baggage entitlement for one offer leg."""
    carry_on_included: bool = False
    carry_on_max_kg: float | None = None
    checked_included: bool = False
    checked_max_kg: float | None = None
    checked_fee_native: float | None = None
    checked_fee_currency: str | None = None


@dataclass
class MandatoryCharge:
    """A non-optional charge included in the advertised price."""
    name: str
    amount_native: float
    currency: str
    description: str | None = None


@dataclass
class FlightLeg:
    """One flight segment (origin -> destination at a specific time)."""
    carrier: str
    flight_number: str
    origin_airport: str
    destination_airport: str
    departure_utc: str  # ISO-8601
    arrival_utc: str    # ISO-8601
    duration_minutes: int
    cabin: str = "economy"
    operating_carrier: str | None = None


@dataclass
class FlightOffer:
    """Normalized flight offer returned by any provider adapter.

    All monetary amounts are in the provider's native currency unless
    explicitly suffixed ``_eur``.  ``price_eur`` is the converted total
    price including mandatory charges but excluding optional baggage fees.
    """
    offer_id: str
    provider: str
    source_url: str
    origin_airport: str
    destination_airport: str
    departure_date: str  # YYYY-MM-DD
    return_date: str | None  # YYYY-MM-DD or None for one-way
    price_native: float
    price_currency: str
    price_eur: float | None
    legs: list[FlightLeg] = field(default_factory=list)
    baggage: BaggageAllowance = field(default_factory=BaggageAllowance)
    mandatory_charges: list[MandatoryCharge] = field(default_factory=list)
    expiry_utc: str | None = None  # ISO-8601 offer expiry
    freshness_checked_utc: str | None = None  # ISO-8601 last freshness check
    confidence: str = "low"
    evidence_class: str = "SYNTHETIC_FIXTURE_UNVERIFIED"
    retrieval_date: str | None = None  # YYYY-MM-DD
    raw_payload_ref: str | None = None  # opaque reference, never raw credentials
    network_calls: int = 0
    retry_count: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "offer_id": self.offer_id,
            "provider": self.provider,
            "source_url": self.source_url,
            "origin_airport": self.origin_airport,
            "destination_airport": self.destination_airport,
            "departure_date": self.departure_date,
            "return_date": self.return_date,
            "price_native": self.price_native,
            "price_currency": self.price_currency,
            "price_eur": self.price_eur,
            "legs": [
                {
                    "carrier": leg.carrier,
                    "flight_number": leg.flight_number,
                    "origin_airport": leg.origin_airport,
                    "destination_airport": leg.destination_airport,
                    "departure_utc": leg.departure_utc,
                    "arrival_utc": leg.arrival_utc,
                    "duration_minutes": leg.duration_minutes,
                    "cabin": leg.cabin,
                    "operating_carrier": leg.operating_carrier,
                }
                for leg in self.legs
            ],
            "baggage": {
                "carry_on_included": self.baggage.carry_on_included,
                "carry_on_max_kg": self.baggage.carry_on_max_kg,
                "checked_included": self.baggage.checked_included,
                "checked_max_kg": self.baggage.checked_max_kg,
                "checked_fee_native": self.baggage.checked_fee_native,
                "checked_fee_currency": self.baggage.checked_fee_currency,
            },
            "mandatory_charges": [
                {
                    "name": c.name,
                    "amount_native": c.amount_native,
                    "currency": c.currency,
                    "description": c.description,
                }
                for c in self.mandatory_charges
            ],
            "expiry_utc": self.expiry_utc,
            "freshness_checked_utc": self.freshness_checked_utc,
            "confidence": self.confidence,
            "evidence_class": self.evidence_class,
            "retrieval_date": self.retrieval_date,
            "raw_payload_ref": self.raw_payload_ref,
            "network_calls": self.network_calls,
            "retry_count": self.retry_count,
        }


@dataclass
class ProviderResult:
    """Result from one provider adapter invocation."""
    provider: str
    offers: list[FlightOffer]
    network_calls: int
    retry_count: int
    status: str  # "OK", "AUTH_DENIED", "ENDPOINT_NOT_FOUND", "RETRYABLE_FAILURE", "TRANSPORT_FAILURE", "MISSING_SECRET"
    error_code: str | None = None
    error_message: str | None = None  # never contains a secret value
    retrieved_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict[str, Any]:
        return {
            "provider": self.provider,
            "offers": [o.to_dict() for o in self.offers],
            "network_calls": self.network_calls,
            "retry_count": self.retry_count,
            "status": self.status,
            "error_code": self.error_code,
            "error_message": self.error_message,
            "retrieved_at": self.retrieved_at,
        }


@dataclass
class ConvergedFlightSearch:
    """Provider-independent converged search result for the CONVERGENCE architecture."""
    origin_airport: str
    destination_airport: str
    departure_date: str
    return_date: str | None
    offers: list[FlightOffer]
    total_offers: int
    providers_queried: list[str]
    providers_successful: list[str]
    deduplicated: bool
    network_calls_total: int
    retry_count_total: int
    generated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict[str, Any]:
        return {
            "origin_airport": self.origin_airport,
            "destination_airport": self.destination_airport,
            "departure_date": self.departure_date,
            "return_date": self.return_date,
            "offers": [o.to_dict() for o in self.offers],
            "total_offers": self.total_offers,
            "providers_queried": self.providers_queried,
            "providers_successful": self.providers_successful,
            "deduplicated": self.deduplicated,
            "network_calls_total": self.network_calls_total,
            "retry_count_total": self.retry_count_total,
            "generated_at": self.generated_at,
        }
