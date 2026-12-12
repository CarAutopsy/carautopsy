"""Provider-independent deduplication of flight offers.

Two offers are duplicates when they share origin, destination, departure
date, return date, carrier, flight number and price (within tolerance).
The canonical offer is chosen deterministically: lowest price_eur, then
earliest expiry, then provider priority order.

No provider-specific logic is embedded; dedup keys are derived solely
from normalized contract fields.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from .flight_offer import FlightOffer, ProviderResult


@dataclass
class DedupCluster:
    """A cluster of duplicate offers with one canonical representative."""
    key: str
    offers: list[FlightOffer] = field(default_factory=list)
    canonical: Optional[FlightOffer] = None
    duplicate_count: int = 0

    def to_dict(self) -> dict:
        return {
            "key": self.key,
            "offer_count": len(self.offers),
            "canonical_offer_id": self.canonical.offer_id if self.canonical else None,
            "duplicate_count": self.duplicate_count,
            "offers": [o.offer_id for o in self.offers],
        }


def _dedup_key(offer: FlightOffer) -> str:
    """Build a provider-independent dedup key from normalized fields."""
    legs_sig = "|".join(
        f"{leg.carrier}:{leg.flight_number}:{leg.origin_airport}:{leg.destination_airport}:{leg.departure_utc[:10]}"
        for leg in sorted(offer.legs, key=lambda l: (l.origin_airport, l.destination_airport, l.departure_utc))
    )
    return (
        f"{offer.origin_airport}|{offer.destination_airport}|"
        f"{offer.departure_date}|{offer.return_date or ''}|"
        f"{legs_sig}|{offer.price_native:.2f}:{offer.price_currency}"
    )


def deduplicate(offers: list[FlightOffer], provider_priority: Optional[list[str]] = None) -> DedupCluster:
    """Deduplicate a list of flight offers.

    Returns a DedupCluster where ``canonical`` is the best offer and
    ``offers`` contains all offers (canonical first).  ``duplicate_count``
    is len(offers) - 1.
    """
    if not offers:
        return DedupCluster(key="empty", offers=[], canonical=None, duplicate_count=0)

    clusters: dict[str, list[FlightOffer]] = {}
    for offer in offers:
        key = _dedup_key(offer)
        clusters.setdefault(key, []).append(offer)

    cluster_reps: list[FlightOffer] = []
    for key, group in clusters.items():
        group_sorted = sorted(
            group,
            key=lambda o: (
                o.price_eur if o.price_eur is not None else float("inf"),
                o.expiry_utc or "",
                _provider_rank(o.provider, provider_priority),
            ),
        )
        cluster_reps.append(group_sorted[0])

    cluster_reps_sorted = sorted(
        cluster_reps,
        key=lambda o: (
            o.price_eur if o.price_eur is not None else float("inf"),
            o.expiry_utc or "",
            _provider_rank(o.provider, provider_priority),
        ),
    )
    canonical = cluster_reps_sorted[0]

    return DedupCluster(
        key="merged",
        offers=cluster_reps_sorted,
        canonical=canonical,
        duplicate_count=len(offers) - len(cluster_reps_sorted),
    )


def _provider_rank(provider: str, priority: Optional[list[str]]) -> int:
    if priority is None:
        return 0
    try:
        return priority.index(provider)
    except ValueError:
        return len(priority)


def dedup_results(results: list[ProviderResult], provider_priority: Optional[list[str]] = None) -> list[FlightOffer]:
    """Flatten and deduplicate offers from multiple ProviderResult objects.

    Returns a deduplicated list of FlightOffer objects, sorted by price_eur
    then provider priority.
    """
    all_offers: list[FlightOffer] = []
    for result in results:
        all_offers.extend(result.offers)

    if not all_offers:
        return []

    cluster = deduplicate(all_offers, provider_priority)
    return cluster.offers
