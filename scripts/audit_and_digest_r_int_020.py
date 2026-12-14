#!/usr/bin/env python3
"""Audit and digest ROSETTA R-INT-020 (hybrid/PHEV/petrol research, Chery/Jaecoo/Omoda AT)."""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
INV_PATH = ROOT / "data/inventory/consolidated_vehicle_inventory.json"
INPUT_PATH = Path("C:/Users/Architekt/Documents/GitHub/Projects/_worktrees/carautopsy/derive-inputs/RESEARCH_VETTED_HYBRID_ICE_2026-12-13.json")
OUT_DIGEST_PATH = ROOT / "data/inventory/rosetta_r_int_020_digest.json"

PRIMARY = "primary"
SECONDARY = "secondary"

FIELD_MAP = {
    "combustion_power_kw": "combustion_power_kw",
    "wltp_co2_g_km": "wltp_co2_g_km",
    "wltp_co2_weighted_g_km": "wltp_co2_weighted_g_km",
    "wltp_consumption_l_100km": "wltp_consumption_l_100km",
    "phev_discharged_l_100km": "phev_discharged_l_100km",
    "wltp_consumption_kwh_100km": "wltp_consumption_kwh_100km",
    "wltp_range_km": "wltp_range_km",
    "fuel_type": "fuel_type",
    "model_year": "model_year",
}

STAGED_SIDECAR_FIELDS = {"combustion_power_kw", "wltp_co2_g_km", "wltp_co2_weighted_g_km",
                         "wltp_consumption_l_100km", "phev_discharged_l_100km",
                         "wltp_consumption_kwh_100km", "wltp_range_km"}


def _mo(market, price, url, price_date, note):
    if price is None:
        return None
    return {
        "market": market,
        "currency": "EUR",
        "price_value": round(float(price), 2),
        "price_basis": "uvp_gross",
        "price_date": price_date,
        "vat_status": "brutto_incl_vat",
        "source_url": url,
        "source_id": "R-INT-020",
        "source_ids": ["R-INT-020"],
        "note": note,
    }


def build_digest():
    inv = json.loads(INV_PATH.read_text(encoding="utf-8"))
    by_id = {c["config_id"]: c for c in inv["configurations"]}
    data = json.loads(INPUT_PATH.read_text(encoding="utf-8"))

    rows = [r for r in data.get("rows", []) if r.get("vetting") == "ACCEPT"]
    rejected = data.get("rejected", [])
    not_sold = data.get("not_sold_in_AT", {})
    duplicates = data.get("duplicates", {})
    still_missing = data.get("still_missing", {})

    # scope guard
    for r in rows:
        cid = r["config_id"]
        if not (cid.startswith("chery.") or cid.startswith("jaecoo.") or cid.startswith("omoda.")):
            raise ValueError(f"R-INT-020 scope violation: {cid}")
        if cid not in by_id:
            raise ValueError(f"R-INT-020: config_id missing from ledger: {cid}")
        if r["field"] not in FIELD_MAP and r["field"] != "at_gross_list_price_eur":
            raise ValueError(f"R-INT-020: disallowed field {r['field']}")

    by_cfg = defaultdict(list)
    for r in rows:
        by_cfg[r["config_id"]].append(r)

    enrichments = []
    records = []
    staged_items = []
    staged_by_config = {}

    for cid, recs in by_cfg.items():
        primary = [r for r in recs if r.get("source_class") == PRIMARY]
        secondary = [r for r in recs if r.get("source_class") == SECONDARY]

        # staged items (secondary)
        for r in secondary:
            lf = FIELD_MAP.get(r["field"])
            if r["field"] == "at_gross_list_price_eur":
                lf = "market_observations"
            staged_items.append({
                "config_id": cid,
                "field": r["field"],
                "ledger_field": lf,
                "value": r["value"],
                "source_type": "secondary",
                "url": r.get("source_url"),
                "quote": r.get("quote"),
            })
            if lf in STAGED_SIDECAR_FIELDS and lf is not None:
                staged_by_config.setdefault(cid, {}).setdefault(lf, {
                    "value": r["value"],
                    "source_type": "secondary",
                    "url": r.get("source_url"),
                    "quote": r.get("quote"),
                })

        # primary specs
        specs_fill = {}
        assertions = {}
        market_obs = []
        model_year = None
        for r in primary:
            if r["field"] == "at_gross_list_price_eur":
                pdate = r.get("document_date", "")
                if len(pdate) == 7:  # "2026-07"
                    pdate = pdate + "-01"
                mo = _mo("AT", r["value"], r.get("source_url"), pdate,
                         f"manufacturer AT price list: {r['value']} EUR (document_date {r.get('document_date')})")
                if mo:
                    market_obs.append(mo)
                continue
            if r["field"] == "model_year":
                model_year = r["value"]
                continue
            lf = FIELD_MAP.get(r["field"])
            if lf:
                if lf == "fuel_type":
                    specs_fill[lf] = r["value"]
                    assertions[lf] = r["value"]
                else:
                    try:
                        specs_fill[lf] = float(r["value"]) if isinstance(r["value"], (int, float)) else r["value"]
                    except (TypeError, ValueError):
                        specs_fill[lf] = r["value"]
                    assertions[lf] = r["value"]
            else:
                assertions[r["field"]] = r["value"]

        if model_year is not None:
            specs_fill["model_year"] = model_year

        exists = cid in by_id
        if exists:
            enrichments.append({
                "target_config_id": cid,
                "source_id": "ROSETTA-R-INT-020",
                "specs_fill": {k: v for k, v in specs_fill.items() if v is not None},
                "assertions": {k: v for k, v in assertions.items() if v is not None},
                "market_observations": market_obs,
                "flags": ["ROSETTA_R_INT_020", "PUBLIC_ONLY_CORROBORATED"],
                "notices": [],
            })
        else:
            records.append({
                "target_config_id": cid,
                "source_id": "ROSETTA-R-INT-020",
                "specs": {k: v for k, v in specs_fill.items() if v is not None},
                "assertions": {k: v for k, v in assertions.items() if v is not None},
                "market_observations": market_obs,
                "flags": ["ROSETTA_R_INT_020"],
                "notices": [],
            })

    # not_sold_in_AT market status
    market_status_exceptions = []
    for cid, reason in not_sold.items():
        market_status_exceptions.append({"config_id": cid, "status": "not_offered_in_AT", "reason": reason})

    digest = {
        "schema_version": "carautopsy.r_int_020_digest.v1",
        "work_order": "R-INT-020",
        "independent_of_submitter": True,
        "summary": {
            "rows_ingested": len(rows),
            "primary_values": sum(1 for r in rows if r.get("source_class") == PRIMARY),
            "secondary_values": sum(1 for r in rows if r.get("source_class") == SECONDARY),
            "configs_touched": len(by_cfg),
            "enrichments": len(enrichments),
            "records": len(records),
            "staged_items": len(staged_items),
            "rejected_count": len(rejected),
            "not_sold_count": len(not_sold),
            "duplicate_count": len(duplicates),
            "still_missing_count": len(still_missing),
        },
        "enrichments": enrichments,
        "records": records,
        "staged": staged_items,
        "staged_by_config": staged_by_config,
        "market_status_exceptions": market_status_exceptions,
        "rejected": rejected,
        "not_sold_in_AT": not_sold,
        "duplicates": duplicates,
        "still_missing": still_missing,
    }
    return digest


def main() -> int:
    digest = build_digest()
    OUT_DIGEST_PATH.write_text(json.dumps(digest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    s = digest["summary"]
    print(f"audit_and_digest_r_int_020: rows={s['rows_ingested']} primary={s['primary_values']} secondary={s['secondary_values']} configs={s['configs_touched']} staged={s['staged_items']}")
    return 0


if __name__ == "__main__":
    main()