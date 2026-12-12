"""Round-trip price accounting for flight offers.

Combines outbound and return legs into round-trip offers, computes total
price including mandatory charges, and validates that return dates are
after departure dates.  All amounts are in the provider's native currency
unless explicitly suffixed ``_eur``.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from .flight_offer import FlightOffer, FlightLeg, MandatoryCharge, BaggageAllowance


@dataclass
class RoundTripQuote:
    """A complete round-trip quote with price accounting."""
    outbound_offer: FlightOffer
    return_offer: FlightOffer
    total_price_native: float
    total_price_currency: str
    total_price_eur: Optional[float]
    total_mandatory_charges_native: float
    total_mandatory_charges_currency: str
    outbound_price_native: float
    return_price_native: float
    expiry_utc: Optional[str]  # earliest expiry of the two legs
    is_valid: bool
    validation_errors: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "outbound_offer_id": self.outbound_offer.offer_id,
            "return_offer_id": self.return_offer.offer_id,
            "total_price_native": self.total_price_native,
            "total_price_currency": self.total_price_currency,
            "total_price_eur": self.total_price_eur,
            "total_mandatory_charges_native": self.total_mandatory_charges_native,
            "total_mandatory_charges_currency": self.total_mandatory_charges_currency,
            "outbound_price_native": self.outbound_price_native,
            "return_price_native": self.return_price_native,
            "expiry_utc": self.expiry_utc,
            "is_valid": self.is_valid,
            "validation_errors": self.validation_errors,
        }


def build_round_trip(outbound: FlightOffer, return_leg: FlightOffer,
                     rates=None) -> RoundTripQuote:
    """Build a round-trip quote from outbound and return offers.

    Validates that the return date is on or after the departure date and
    that origin/destination are correctly paired.  Total price includes
    mandatory charges from both legs.
    """
    errors: list[str] = []

    # Validate return date >= departure date
    if return_leg.departure_date < outbound.departure_date:
        errors.append(
            f"return date {return_leg.departure_date} is before "
            f"departure date {outbound.departure_date}"
        )

    # Validate origin/destination pairing
    if outbound.origin_airport != return_leg.destination_airport:
        errors.append(
            f"outbound origin {outbound.origin_airport} != return destination "
            f"{return_leg.destination_airport}"
        )
    if outbound.destination_airport != return_leg.origin_airport:
        errors.append(
            f"outbound destination {outbound.destination_airport} != return origin "
            f"{return_leg.origin_airport}"
        )

    # Currency must match for direct addition
    if outbound.price_currency != return_leg.price_currency:
        errors.append(
            f"currency mismatch: outbound {outbound.price_currency} vs "
            f"return {return_leg.price_currency}"
        )

    total_mandatory = sum(c.amount_native for c in outbound.mandatory_charges) + \
                      sum(c.amount_native for c in return_leg.mandatory_charges)

    outbound_total = outbound.price_native + sum(c.amount_native for c in outbound.mandatory_charges)
    return_total = return_leg.price_native + sum(c.amount_native for c in return_leg.mandatory_charges)
    total_native = outbound_total + return_total

    currency = outbound.price_currency if outbound.price_currency == return_leg.price_currency else "MIXED"

    total_eur = None
    if currency != "MIXED":
        from .currency import to_eur
        total_eur = to_eur(total_native, currency, rates)

    # Earliest expiry of the two legs
    expiries = [e for e in (outbound.expiry_utc, return_leg.expiry_utc) if e]
    earliest_expiry = min(expiries) if expiries else None

    return RoundTripQuote(
        outbound_offer=outbound,
        return_offer=return_leg,
        total_price_native=total_native,
        total_price_currency=currency,
        total_price_eur=total_eur,
        total_mandatory_charges_native=total_mandatory,
        total_mandatory_charges_currency=currency,
        outbound_price_native=outbound_total,
        return_price_native=return_total,
        expiry_utc=earliest_expiry,
        is_valid=len(errors) == 0,
        validation_errors=errors,
    )


def combine_mandatory_charges(*offers: FlightOffer) -> list:
    """Combine mandatory charges from multiple offers, deduplicating by name."""
    seen: set[str] = set()
    combined: list = []
    for offer in offers:
        for charge in offer.mandatory_charges:
            key = (charge.name, charge.currency, round(charge.amount_native, 2))
            if key not in seen:
                seen.add(key)
                combined.append(charge)
    return combined
