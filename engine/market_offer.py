"""One rule for which offer may price a market, shared by adapter and endpoints."""
from __future__ import annotations

import math
from datetime import date
from typing import Any


def _positive(value: Any) -> bool:
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(value) and value > 0)


def offer_validity(offer: dict[str, Any], today: date | None = None) -> str:
    """``current``, ``expired``, ``not_yet_valid``, ``unconfirmed`` or ``invalid``.

    Only a stated window containing ``today`` is ``current``; a price date alone
    does not confirm that a car can still be ordered.
    """
    today = today or date.today()
    bounds = []
    for key in ("valid_from", "valid_to"):
        raw = offer.get(key)
        try:
            bounds.append(None if raw is None else date.fromisoformat(raw))
        except (TypeError, ValueError):
            return "invalid"
    start, end = bounds
    if start and end and start > end:
        return "invalid"
    if end and end < today:
        return "expired"
    if start and start > today:
        return "not_yet_valid"
    return "current" if start and end else "unconfirmed"


_RESTRICTED = ("research_only", "no redistribution", "restricted")


def _priced_for(offer: Any, code: str) -> bool:
    """Structural eligibility: EUR, a positive price and unambiguous market tags."""
    if not isinstance(offer, dict) or offer.get("currency") != "EUR":
        return False
    tags = {str(offer[key]).upper() for key in ("country", "market") if offer.get(key)}
    return tags == {code} and (_positive(offer.get("list_price_minor"))
                               or _positive(offer.get("purchase_price_excl_vat_eur")))


def _price(offer: dict[str, Any]):
    return repr((offer.get("list_price_minor"), offer.get("purchase_price_excl_vat_eur")))


def select_offer(record: Any, country: str, today: date | None = None) -> dict[str, Any]:
    """``{index, status, orderable}`` for one market.

    A single supported current offer is preferred over unconfirmed ones.
    Competing prices at the same level are ``ambiguous`` and price nothing.
    ``orderable`` needs a current window, a stated availability and no
    research-only or restricted terms; a window alone is not availability.
    """
    code = str(country or "").strip().upper()
    offers = record.get("offers") if isinstance(record, dict) else None
    found = {"current": [], "unconfirmed": []}
    for index, offer in enumerate(offers if isinstance(offers, list) else []):
        if not _priced_for(offer, code) or offer.get("availability") in ("withdrawn", "unavailable", "discontinued"):
            continue
        validity = offer_validity(offer, today)
        if validity in found:
            found[validity].append((index, offer))
    for status in ("current", "unconfirmed"):
        if found[status]:
            if len({_price(offer) for _, offer in found[status]}) > 1:
                return {"index": None, "status": "ambiguous", "orderable": False}
            index, offer = found[status][0]
            terms = str(offer.get("license") or "").lower()
            orderable = (status == "current" and offer.get("availability") in ("available", "available_to_order")
                         and bool(terms) and not any(word in terms for word in _RESTRICTED))
            return {"index": index, "status": status, "orderable": orderable}
    return {"index": None, "status": "none", "orderable": False}


def market_orderability(record: Any, today: date | None = None) -> dict[str, dict[str, Any]]:
    offers = (record.get("offers") or []) if isinstance(record, dict) else []
    markets = {str(o.get("country") or o.get("market") or "").upper() for o in offers if isinstance(o, dict)}
    return {market: {key: value for key, value in select_offer(record, market, today).items() if key != "index"}
            for market in sorted(markets - {""})}


def eligible_offer_index(record: Any, country: str, today: date | None = None) -> int | None:
    """Index of the offer that may price ``country``; ``None`` if none may."""
    return select_offer(record, country, today)["index"]


def offer_evidence(record: Any, country: str, today: date | None = None) -> dict[str, Any]:
    """What a calculation receipt must say about the price it used."""
    chosen = select_offer(record, country, today)
    offer = record["offers"][chosen["index"]] if chosen["index"] is not None else {}
    confirmed = chosen["status"] == "current" and chosen["orderable"]
    return {
        "validity": chosen["status"], "orderable": chosen["orderable"], "indicative": not confirmed,
        "price_observed_on": offer.get("price_date") or offer.get("price_as_of"),
        "limitation": None if confirmed else
        "Indicative scenario: the price is not confirmed as current or orderable.",
    }
