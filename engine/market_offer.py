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


def market_orderability(record: Any, today: date | None = None) -> dict[str, str]:
    """Best validity per market; only ``current`` means confirmed orderable."""
    rank = ("current", "unconfirmed", "not_yet_valid", "expired", "invalid")
    found: dict[str, str] = {}
    for offer in (record.get("offers") or []) if isinstance(record, dict) else []:
        if not isinstance(offer, dict):
            continue
        market = str(offer.get("country") or offer.get("market") or "").upper()
        if market:
            status = offer_validity(offer, today)
            found[market] = min((status, found.get(market, status)), key=rank.index)
    return found


def eligible_offer_index(record: Any, country: str, today: date | None = None) -> int | None:
    """Index of the first priced EUR offer for ``country``; ``None`` if there is none.

    Conflicting ``country``/``market`` tags make an offer ineligible. A foreign,
    untagged or non-EUR offer is never a substitute.
    """
    code = str(country or "").strip().upper()
    offers = record.get("offers") if isinstance(record, dict) else None
    for index, offer in enumerate(offers if isinstance(offers, list) else []):
        if not isinstance(offer, dict) or offer.get("currency") != "EUR":
            continue
        if offer_validity(offer, today) not in ("current", "unconfirmed"):
            continue
        tags = {str(offer[key]).upper() for key in ("country", "market") if offer.get(key)}
        if tags == {code} and (_positive(offer.get("list_price_minor"))
                               or _positive(offer.get("purchase_price_excl_vat_eur"))):
            return index
    return None
