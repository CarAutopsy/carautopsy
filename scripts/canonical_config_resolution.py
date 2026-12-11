"""Deterministic canonical resolution between inventory configuration IDs and
engine catalogue variant IDs.

No fuzzy matching. A mapping is produced only when manufacturer, model,
generation, model year, trim, drivetrain and powertrain all match exactly and
the match is unique. Market binding is explicit. Quarantined configurations are
preserved (never silently dropped).
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def _norm(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, str):
        v = value.strip()
        return v.casefold() if v else None
    return str(value).strip().casefold() or None


def _identity_of_inventory(cfg: dict[str, Any]) -> dict[str, Any]:
    return {
        "make": _norm(cfg.get("make")),
        "model": _norm(cfg.get("model")),
        "generation": _norm(cfg.get("generation")),
        "trim": _norm(cfg.get("trim")),
        "model_year": cfg.get("model_year"),
        "powertrain": _norm(cfg.get("powertrain")),
        "drivetrain": _norm(cfg.get("drivetrain")),
        "body_style": _norm(cfg.get("body_style")),
    }


def _catalog_identity(variant: dict[str, Any]) -> dict[str, Any]:
    ident = variant.get("identity") or {}
    year_from = ident.get("model_year_from")
    year_to = ident.get("model_year_to")
    return {
        "make": _norm(ident.get("make")),
        "model": _norm(ident.get("model")),
        "generation": _norm(ident.get("generation")),
        "trim": _norm(ident.get("trim")),
        "year_from": year_from,
        "year_to": year_to if year_to is not None else year_from,
        "powertrain": _norm(ident.get("powertrain")),
        "drivetrain": _norm(ident.get("drivetrain")),
        "body_style": _norm(ident.get("body_style")),
    }


def _year_matches(inv_year: Any, cat: dict[str, Any]) -> bool:
    if inv_year is None:
        return False
    if not isinstance(inv_year, int):
        try:
            inv_year = int(inv_year)
        except (TypeError, ValueError):
            return False
    lo = cat["year_from"]
    hi = cat["year_to"]
    if lo is None:
        return False
    if hi is None:
        hi = lo
    return lo <= inv_year <= hi


def resolve(
    inventory_config: dict[str, Any],
    catalog_variants: list[dict[str, Any]],
    market: str | None = None,
) -> dict[str, Any]:
    """Resolve one inventory configuration to a catalogue variant.

    Returns a dict with keys: status, variant_id, market, matched_count,
    candidates (list of variant_ids), reason, provenance.
    """
    if not isinstance(inventory_config, dict):
        return {"status": "invalid_input", "variant_id": None, "market": market,
                "matched_count": 0, "candidates": [], "reason": "inventory_config must be dict",
                "provenance": {}}
    if not isinstance(catalog_variants, list):
        return {"status": "invalid_input", "variant_id": None, "market": market,
                "matched_count": 0, "candidates": [], "reason": "catalog_variants must be list",
                "provenance": {}}
    if not market or not isinstance(market, str) or not market.strip():
        return {"status": "missing_market", "variant_id": None, "market": None,
                "matched_count": 0, "candidates": [], "reason": "explicit market binding required",
                "provenance": {}}
    market_code = market.strip().upper()

    inv = _identity_of_inventory(inventory_config)
    if any(inv[k] is None for k in ("make", "model", "powertrain")):
        return {"status": "incomplete_identity", "variant_id": None, "market": market_code,
                "matched_count": 0, "candidates": [],
                "reason": "make/model/powertrain required",
                "provenance": {"inventory": inv}}

    matches = []
    for variant in catalog_variants:
        if not isinstance(variant, dict):
            continue
        cat = _catalog_identity(variant)
        if cat["make"] != inv["make"]:
            continue
        if cat["model"] != inv["model"]:
            continue
        if cat["generation"] != inv["generation"]:
            continue
        if cat["trim"] != inv["trim"]:
            continue
        if not _year_matches(inv["model_year"], cat):
            continue
        if cat["powertrain"] != inv["powertrain"]:
            continue
        if cat["drivetrain"] != inv["drivetrain"]:
            continue
        if cat["body_style"] is not None and inv["body_style"] is not None and cat["body_style"] != inv["body_style"]:
            continue
        # market binding: variant must offer the market
        offers = variant.get("offers")
        market_ok = False
        if isinstance(offers, list):
            for o in offers:
                if isinstance(o, dict) and str(o.get("country") or o.get("market") or "").upper() == market_code:
                    market_ok = True
                    break
        # If no offers, market binding cannot be verified -> reject
        if not market_ok:
            continue
        matches.append(variant)

    candidate_ids = [v.get("variant_id") for v in matches]
    if len(matches) == 0:
        return {"status": "no_match", "variant_id": None, "market": market_code,
                "matched_count": 0, "candidates": [], "reason": "no exact identity match",
                "provenance": {"inventory": inv}}
    if len(matches) > 1:
        return {"status": "ambiguous", "variant_id": None, "market": market_code,
                "matched_count": len(matches), "candidates": candidate_ids,
                "reason": "multiple exact matches; rejected",
                "provenance": {"inventory": inv}}

    variant = matches[0]
    vid = variant.get("variant_id")
    # quarantine check
    quarantined = bool(variant.get("extensions", {}).get("quarantine")) or variant.get("restricted") is True
    status = "quarantined" if quarantined else "resolved"
    return {"status": status, "variant_id": vid, "market": market_code,
            "matched_count": 1, "candidates": candidate_ids,
            "reason": "unique exact match" if not quarantined else "matched but quarantined",
            "provenance": {"inventory": inv, "catalog_variant_id": vid, "market": market_code}}


def load_catalog_variants(root: str | Path) -> list[dict[str, Any]]:
    root = Path(root)
    out = []
    for path in sorted((root / "catalog" / "variants").glob("*.json")):
        try:
            out.append(json.loads(path.read_text(encoding="utf-8")))
        except (OSError, json.JSONDecodeError):
            continue
    return out


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--inventory", required=True)
    ap.add_argument("--config-id", required=True)
    ap.add_argument("--market", required=True)
    args = ap.parse_args()
    inv = json.loads(Path(args.inventory).read_text(encoding="utf-8"))
    cfg = next(c for c in inv["configurations"] if c["config_id"] == args.config_id)
    variants = load_catalog_variants(".")
    print(json.dumps(resolve(cfg, variants, args.market), indent=2, ensure_ascii=False))
