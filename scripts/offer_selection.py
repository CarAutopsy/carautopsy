"""Unified Austrian offer selection policy (FIRST TEN B002, policy v1).

One policy for the frontend and the engine adapter: the frontend never selects
offers by array position; it consumes this module's selection through the
vehicles API, and ``first_ten_demo.py`` calculates with the same selection.

Exclusions (documented, deterministic):
- non-AT observations (wrong market), non-EUR currency or non-positive price;
- promotional, financing or leasing prices (basis tokens);
- offers staged by the B024-R2 attribution review (``offer_attribution_review``);
- offers whose quarantine notice explicitly concerns the price field;
- prices older than two years relative to the reference date.

A quarantine notice on another field (mass, power, WLTP, ...) never blocks a
price: the owner's rule is to prefill with a label rather than block the car.

Ranking: exact-variant gross basis first, then newest documented date
(ISO-day effective date > month date > source document date > undated),
then offers carrying a direct source URL, then ledger order.

BDP demonstration fallback AT -> DE -> IT is returned only when no Austrian
candidate exists, explicitly labelled with the original market. When the top
candidates tie on rank and disagree on price, the result is CONFLICT and the
caller must ask the owner for a manual price; no position-based choice is made.
"""
from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
LEDGER_PATH = ROOT / "data/inventory/consolidated_vehicle_inventory.json"
POLICY_VERSION = "offer-selection-v1"
REFERENCE_DATE = dt.date(2026, 12, 18)
MAX_PRICE_AGE_DAYS = 730
PROMO_TOKENS = ("promo", "aktions", "aktion", "dealer", "leasing", "financing", "finanzierung")
EXACT_GROSS_BASES = {"uvp_gross", "oem_list_price_brutto_eur", "canonical_list_price", "observed_gross", "uvp_incl_mwst"}
STARTING_BASES = {"starting_from", "ab", "upe", "upe (unverbindliche preisempfehlung, brutto)", "unverbindliche preisempfehlung, brutto"}
BDP_BASES = {"bdp_gross"}
FALLBACK_MARKETS = ("DE", "IT")


def _positive(value: Any) -> bool:
    return not isinstance(value, bool) and isinstance(value, (int, float)) and value > 0


def _date(value: Any) -> dt.date | None:
    try:
        return dt.date.fromisoformat(str(value))
    except (TypeError, ValueError):
        return None


def _basis_class(basis: Any) -> str:
    low = str(basis or "").lower()
    if any(tok in low for tok in PROMO_TOKENS):
        return "promotional"
    if low in BDP_BASES or "bdp" in low:
        return "bdp"
    if low in EXACT_GROSS_BASES or "brutto" in low or "gross" in low:
        return "exact_gross"
    if low in STARTING_BASES or low.startswith("ab ") or "starting" in low:
        return "starting"
    return "other"


def _date_rank(offer: dict) -> tuple[int, float]:
    """(precision rank, sortable day number) for one offer."""
    effective = _date(offer.get("price_date"))
    is_doc_date = str(offer.get("date_classification") or "").startswith("SOURCE_DOCUMENT_DATE")
    document = _date(offer.get("source_document_date"))
    if effective and not is_doc_date:
        return 3, effective.toordinal()
    if effective:  # month or malformed day: _date only accepts ISO day
        return 3, effective.toordinal()
    if document:
        return 2, document.toordinal()
    if offer.get("price_date"):
        return 1, 0  # month-only or non-ISO: documented but no day
    return 0, 0


def _staged_indexes(cfg: dict) -> set[int]:
    return {r.get("offer_index") for r in cfg.get("offer_attribution_review") or [] if isinstance(r, dict)}


# Free-text quarantine reasons (quarantine_notices carries source_id + reason only).
# A notice counts as being about the price field only when it names that field and
# says it is staged/held/disputed: "mass/WLTP ranges staged" never blocks a price.
PRICE_FIELD_TOKENS = ("price", "preis", "uvp", "listenpreis")
PRICE_DISPUTE_TOKENS = ("stag", "held", "hold", "quarantin", "disput", "review", "uncertain",
                       "unresolved", "conflict", "separat", "pending", "uncorroborated", "exclud")


def _mentions_price_field(reason: Any) -> bool:
    low = str(reason or "").lower()
    return any(t in low for t in PRICE_FIELD_TOKENS) and any(t in low for t in PRICE_DISPUTE_TOKENS)


def _offer_source_ids(offer: dict) -> set[str]:
    """Every source identifier an offer carries (ledger lists or gateway JSON)."""
    ids: set[str] = set()
    for key in ("source_id", "source_ids"):
        raw = offer.get(key)
        if isinstance(raw, (list, tuple, set)):
            ids.update(str(x) for x in raw if x)
        elif raw:
            ids.add(str(raw))
    raw = offer.get("source_ids_json")
    if raw:
        try:
            parsed = json.loads(raw) if isinstance(raw, str) else raw
        except ValueError:
            parsed = raw
        if isinstance(parsed, (list, tuple, set)):
            ids.update(str(x) for x in parsed if x)
        else:
            ids.add(str(parsed))
    return ids


def disputed_offer(index: int, cfg: dict, offer: dict | None = None) -> str | None:
    """The policy's evidence-dispute exclusion for one offer, or None.

    Shared with callers that prefill a price from the same register (the shadow
    gateway): an offer staged by the B024-R2 attribution review is never used,
    and neither is an offer whose quarantine notice explicitly concerns its
    price field. A quarantined configuration is not excluded as a whole.
    """
    if index in _staged_indexes(cfg):
        return "B024_R2_ATTRIBUTION_STAGED"
    sources = _offer_source_ids(offer or {})
    for entry in cfg.get("quarantine_notices") or []:
        if not isinstance(entry, dict) or not _mentions_price_field(entry.get("reason")):
            continue
        source = str(entry.get("source_id") or "")
        if not source or not sources or source in sources:
            return "QUARANTINED_PRICE_EVIDENCE"
    return None


def _offer_view(index: int, offer: dict, disposition: str, reason: str | None) -> dict:
    return {
        "index": index,
        "market": offer.get("market"),
        "price_value": offer.get("price_value"),
        "currency": offer.get("currency"),
        "price_basis": offer.get("price_basis"),
        "price_basis_class": _basis_class(offer.get("price_basis")),
        "price_date": offer.get("price_date"),
        "price_effective_date": None if str(offer.get("date_classification") or "").startswith("SOURCE_DOCUMENT_DATE") else offer.get("price_date"),
        "source_document_date": offer.get("source_document_date"),
        "source_id": offer.get("source_id"),
        "source_ids": offer.get("source_ids"),
        "source_kind": offer.get("source_kind"),
        "source_market": offer.get("source_market"),
        "source_url": offer.get("source_url"),
        "disposition": disposition,
        "reason": reason,
    }


def select_offer(cfg: dict, reference_date: dt.date = REFERENCE_DATE) -> dict:
    """Select the supported Austrian gross price for one configuration."""
    offers = cfg.get("market_observations") or []
    quarantined = bool(cfg.get("quarantine_notices"))
    candidates: list[dict] = []
    for index, offer in enumerate(offers):
        if not isinstance(offer, dict):
            continue
        market = str(offer.get("market") or offer.get("country") or "").upper()
        if market != "AT":
            candidates.append({**_offer_view(index, offer, "EXCLUDED", "WRONG_MARKET"), "rank": None})
            continue
        if not _positive(offer.get("price_value")) or str(offer.get("currency") or "").upper() != "EUR":
            candidates.append({**_offer_view(index, offer, "EXCLUDED", "NO_POSITIVE_EUR_PRICE"), "rank": None})
            continue
        basis = _basis_class(offer.get("price_basis"))
        if basis == "promotional":
            candidates.append({**_offer_view(index, offer, "EXCLUDED", "PROMOTIONAL_OR_FINANCING_PRICE"), "rank": None})
            continue
        dispute = disputed_offer(index, cfg, offer)
        if dispute:
            candidates.append({**_offer_view(index, offer, "EXCLUDED", dispute), "rank": None})
            continue
        known = _date(offer.get("price_date")) or _date(offer.get("source_document_date"))
        if known and (reference_date - known).days > MAX_PRICE_AGE_DAYS:
            candidates.append({**_offer_view(index, offer, "EXCLUDED", f"PRICE_OLDER_THAN_{MAX_PRICE_AGE_DAYS}_DAYS"), "rank": None})
            continue
        precision, daynum = _date_rank(offer)
        rank = (1 if basis == "exact_gross" else 0, precision, daynum, 1 if offer.get("source_url") else 0, -index)
        candidates.append({**_offer_view(index, offer, "CANDIDATE", None), "rank": rank})

    usable = [c for c in candidates if c["disposition"] == "CANDIDATE"]
    result = {
        "policy_version": POLICY_VERSION,
        "reference_date": reference_date.isoformat(),
        "config_id": cfg.get("config_id"),
        "status": "NONE",
        "selected": None,
        "conflict_candidates": [],
        "candidates": candidates,
        "fallback": None,
        "source_document_date": None,
        "price_effective_date": None,
        "quarantined": quarantined,
    }
    if usable:
        usable.sort(key=lambda c: c["rank"], reverse=True)
        top = usable[0]
        tied = [c for c in usable if c["rank"][:4] == top["rank"][:4]]  # same class/precision/day/url tier
        prices = {c["price_value"] for c in tied}
        if len(tied) > 1 and len(prices) > 1:
            result["status"] = "CONFLICT"
            result["conflict_candidates"] = [{k: c[k] for k in ("index", "price_value", "source_id", "price_date", "source_url")} for c in tied]
            return result
        result["status"] = "SELECTED"
        result["selected"] = {k: top[k] for k in ("index", "market", "price_value", "currency", "price_basis", "price_basis_class",
                                                  "price_date", "price_effective_date", "source_document_date", "source_id", "source_ids",
                                                  "source_kind", "source_market", "source_url")}
        result["source_document_date"] = top["source_document_date"]
        result["price_effective_date"] = top["price_effective_date"]
        return result

    # BDP demonstration fallback: only when no Austrian candidate exists.
    for market in FALLBACK_MARKETS:
        for index, offer in enumerate(offers):
            if not isinstance(offer, dict) or str(offer.get("market") or "").upper() != market:
                continue
            if _basis_class(offer.get("price_basis")) != "bdp" or not _positive(offer.get("price_value")):
                continue
            result["status"] = "BDP_FALLBACK_ESTIMATE"
            result["fallback"] = {**_offer_view(index, offer, "FALLBACK", "BDP_DEMONSTRATION_ESTIMATE"),
                                  "original_market": market, "is_demo_estimate": True,
                                  "label": f"DEMONSTRATION ESTIMATE - BDP price from {market}, not an Austrian gross list price"}
            return result
    return result


def main(argv: list[str] | None = None) -> int:
    args = list(argv if argv is not None else sys.argv[1:])
    inventory = json.loads(LEDGER_PATH.read_text(encoding="utf-8"))
    if args[:1] == ["--config"] and len(args) == 2:
        cfg = next((c for c in inventory.get("configurations") or [] if c.get("config_id") == args[1]), None)
        if cfg is None:
            print(json.dumps({"error": f"unknown config_id: {args[1]}"}))
            return 2
        print(json.dumps(select_offer(cfg), ensure_ascii=False, sort_keys=True))
        return 0
    if args[:1] == ["--all"]:
        register = {c["config_id"]: select_offer(c) for c in inventory.get("configurations") or []}
        print(json.dumps({"policy_version": POLICY_VERSION, "reference_date": REFERENCE_DATE.isoformat(), "selections": register},
                         ensure_ascii=False, sort_keys=True))
        return 0
    print(json.dumps({"error": "usage: offer_selection.py --all | --config <canonical_id>"}))
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
