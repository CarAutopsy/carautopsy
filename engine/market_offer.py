"""One rule for which offer may price a market, shared by adapter and endpoints."""
from __future__ import annotations

import math
from typing import Any


def _positive(value: Any) -> bool:
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(value) and value > 0)


def eligible_offer_index(record: Any, country: str) -> int | None:
    """Index of the first priced EUR offer for ``country``; ``None`` if there is none.

    Conflicting ``country``/``market`` tags make an offer ineligible. A foreign,
    untagged or non-EUR offer is never a substitute.
    """
    code = str(country or "").strip().upper()
    offers = record.get("offers") if isinstance(record, dict) else None
    for index, offer in enumerate(offers if isinstance(offers, list) else []):
        if not isinstance(offer, dict) or offer.get("currency") != "EUR":
            continue
        tags = {str(offer[key]).upper() for key in ("country", "market") if offer.get(key)}
        if tags == {code} and (_positive(offer.get("list_price_minor"))
                               or _positive(offer.get("purchase_price_excl_vat_eur"))):
            return index
    return None
