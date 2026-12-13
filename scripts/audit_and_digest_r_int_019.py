#!/usr/bin/env python3
"""Audit and digest ROSETTA R-INT-019 (XPeng AT prices locked + used-market flag).

Part A: 7 locked XPeng AT prices (primary, UVP gross, price_date 2026-11-06).
Part B: used-market-only flag for configs whose newest AT list price is before 2025-01-01,
        plus historical price observations for two Tesla configs.
"""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
INV_PATH = ROOT / "data/inventory/consolidated_vehicle_inventory.json"
LOCKED_PATH = Path("C:/Users/Architekt/Documents/GitHub/Projects/_worktrees/carautopsy/derive-inputs/RESEARCH_LOCKED_XPENG_AT_2026-12-13.json")
OUT_DIGEST_PATH = ROOT / "data/inventory/rosetta_r_int_019_digest.json"

HISTORICAL_CONFIGS = {
    "tesla.model-3.pre-highland.standard-range-plus.rwd.bev": (44990.0, "2023-01-13"),
    "tesla.model-y.pre-juniper.long-range-awd.bev": (49990.0, "2024-01-22"),
}


def _mo(market, price, url, price_date):
    return {
        "market": market,
        "currency": "EUR",
        "price_value": round(float(price), 2),
        "price_basis": "uvp_gross",
        "price_date": price_date,
        "vat_status": "brutto_incl_vat",
        "source_url": url,
        "source_id": "R-INT-019",
        "source_ids": ["R-INT-019"],
        "note": f"XPeng locked AT price list: {price} EUR (document_date {price_date})",
    }


def build_digest():
    inv = json.loads(INV_PATH.read_text(encoding="utf-8"))
    by_id = {c["config_id"]: c for c in inv["configurations"]}
    locked = json.loads(LOCKED_PATH.read_text(encoding="utf-8"))

    enrichments = []
    for row in locked.get("rows", []):
        cid = row["config_id"]
        if cid not in by_id:
            raise ValueError(f"R-INT-019: config_id missing from ledger: {cid}")
        if row.get("vetting") != "ACCEPT":
            continue
        enrichments.append({
            "target_config_id": cid,
            "source_id": "R-INT-019",
            "specs_fill": {},
            "assertions": {},
            "market_observations": [_mo(row["market"], row["value"], row["source_url"], row["price_date"])],
            "flags": ["ROSETTA_R_INT_019", "PRICE_LOCKED"],
            "notices": [],
            "price_lock": locked.get("lock", {}),
        })

    # Part B: historical prices + used-market-only flag
    records = []
    for cid, (price, pdate) in HISTORICAL_CONFIGS.items():
        if cid not in by_id:
            raise ValueError(f"R-INT-019: historical config missing: {cid}")
        records.append({
            "target_config_id": cid,
            "source_id": "R-INT-019",
            "market_status": "used_market_only",
            "historical_price": {"value": price, "price_date": pdate, "kind": "historical"},
            "reason": "model discontinued; no current new price",
        })

    # Generic check: any config whose newest AT list price is before 2025-01-01
    STILL_SOLD_NEW = {"fiat.tipo.1-6-turbodiesel-130.fwd.ice-diesel",
                      "fiat.tipo.city-1-6-turbodiesel-130.fwd.ice-diesel"}
    used_market_configs = []
    price_outdated_configs = []
    cutoff = date(2025, 1, 1)
    for c in inv["configurations"]:
        at_prices = [m for m in (c.get("market_observations") or []) if m.get("market") == "AT"]
        if not at_prices:
            continue
        # newest by price_date
        def _parse(d):
            try:
                return date.fromisoformat(str(d)[:10])
            except Exception:
                return date.min
        newest = max((_parse(m.get("price_date")) for m in at_prices), default=date.min)
        if newest < cutoff and newest != date.min:
            if c["config_id"] in STILL_SOLD_NEW:
                price_outdated_configs.append(c["config_id"])
            else:
                used_market_configs.append(c["config_id"])

    # ensure the two explicit ones are included
    for cid in HISTORICAL_CONFIGS:
        if cid not in used_market_configs:
            used_market_configs.append(cid)

    digest = {
        "schema_version": "carautopsy.r_int_019_digest.v1",
        "work_order": "R-INT-019",
        "independent_of_submitter": True,
        "summary": {
            "xpeng_prices_ingested": len(enrichments),
            "used_market_only_configs": len(used_market_configs),
            "price_outdated_configs": len(price_outdated_configs),
            "historical_prices": len(records),
        },
        "enrichments": enrichments,
        "records": records,
        "used_market_configs": used_market_configs,
        "price_outdated_configs": price_outdated_configs,
        "price_lock": {
            "until": locked.get("lock", {}).get("until", "first 2027 XPeng AT price list"),
            "min_newer_than": "2026-11-06",
        },
    }
    return digest


def main() -> int:
    digest = build_digest()
    OUT_DIGEST_PATH.write_text(json.dumps(digest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    s = digest["summary"]
    print(f"audit_and_digest_r_int_019: xpeng_prices={s['xpeng_prices_ingested']} used_market_only={s['used_market_only_configs']} historical={s['historical_prices']}")
    return 0


def price_write_allowed(lock: dict, new_date: str) -> bool:
    """Return True if a new price dated `new_date` may replace a locked price."""
    min_newer = lock.get("min_newer_than")
    if not min_newer:
        return True
    try:
        from datetime import date
        return date.fromisoformat(new_date[:10]) > date.fromisoformat(min_newer[:10])
    except Exception:
        return False


if __name__ == "__main__":
    main()