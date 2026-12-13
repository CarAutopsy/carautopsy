#!/usr/bin/env python3
"""Audit and digest ROSETTA R-INT-022 (BEV round-5 BYD AT values + not-offered flags)."""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
INV_PATH = ROOT / "data/inventory/consolidated_vehicle_inventory.json"
INPUT_PATH = Path("C:/Users/Architekt/Documents/GitHub/Projects/_worktrees/carautopsy/derive-inputs/RESEARCH_VETTED_BEV_ROUND5_2026-12-13.json")
OUT_DIGEST_PATH = ROOT / "data/inventory/rosetta_r_int_022_digest.json"

PRIMARY = "primary"
SECONDARY = "secondary"

FIELD_MAP = {
    "electric_continuous_power_kw": "electric_continuous_power_kw",
    "wltp_consumption_kwh_100km": "wltp_consumption_kwh_100km",
    "at_gross_list_price_eur": "market_observations",
    "at_own_weight_kg": "at_own_weight_kg",
}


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
        "source_id": "R-INT-022",
        "source_ids": ["R-INT-022"],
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

    for r in rows:
        cid = r["config_id"]
        if cid not in by_id:
            raise ValueError(f"R-INT-022: config_id missing from ledger: {cid}")
        if r["field"] not in FIELD_MAP and r["field"] != "at_gross_list_price_eur":
            raise ValueError(f"R-INT-022: disallowed field {r['field']}")

    by_cfg = defaultdict(list)
    for r in rows:
        by_cfg[r["config_id"]].append(r)

    enrichments = []
    records = []
    staged_items = []
    staged_by_config = {}
    at_own_weight_prefill = []
    staged_secondary_c = []

    for cid, recs in by_cfg.items():
        primary = [r for r in recs if r.get("source_class") == PRIMARY]
        secondary = [r for r in recs if r.get("source_class") == SECONDARY]

        # staged items (secondary)
        for r in secondary:
            lf = FIELD_MAP.get(r["field"])
            if r["field"] == "at_gross_list_price_eur":
                lf = "market_observations"
            item = {
                "config_id": cid,
                "field": r["field"],
                "ledger_field": lf,
                "value": r["value"],
                "source_type": "secondary",
                "url": r.get("source_url"),
                "quote": r.get("quote"),
                "label": r.get("label"),
            }
            staged_items.append(item)
            if lf is not None and lf not in ("market_observations",):
                staged_by_config.setdefault(cid, {}).setdefault(lf, {
                    "value": r["value"],
                    "source_type": "secondary",
                    "url": r.get("source_url"),
                    "quote": r.get("quote"),
                    "label": r.get("label"),
                })

            # at_own_weight exception: staged AND applied as calculator prefill
            if r["field"] == "at_own_weight_kg":
                at_own_weight_prefill.append({
                    "config_id": cid,
                    "value": r["value"],
                    "label": r.get("label"),
                    "source_url": r.get("source_url"),
                    "source_id": "ROSETTA-R-INT-022",
                })
            # staged secondary C (continuous power from DE blogs) -> staged only
            if r["field"] == "electric_continuous_power_kw" and r.get("source_class") == SECONDARY:
                staged_secondary_c.append(item)

        # primary specs
        specs_fill = {}
        assertions = {}
        market_obs = []
        for r in primary:
            if r["field"] == "at_gross_list_price_eur":
                pdate = r.get("document_date", "")
                if len(pdate) == 7:
                    pdate = pdate + "-01"
                mo = _mo("AT", r["value"], r.get("source_url"), pdate,
                         f"manufacturer AT price list: {r['value']} EUR (document_date {r.get('document_date')})")
                if mo:
                    market_obs.append(mo)
                continue
            lf = FIELD_MAP.get(r["field"])
            if lf and lf != "market_observations":
                try:
                    specs_fill[lf] = float(r["value"]) if isinstance(r["value"], (int, float)) and not isinstance(r["value"], bool) else r["value"]
                except (TypeError, ValueError):
                    specs_fill[lf] = r["value"]
                assertions[lf] = r["value"]

        exists = cid in by_id
        if primary:
            if exists:
                enrichments.append({
                    "target_config_id": cid,
                    "source_id": "ROSETTA-R-INT-022",
                    "specs_fill": {k: v for k, v in specs_fill.items() if v is not None},
                    "assertions": {k: v for k, v in assertions.items() if v is not None},
                    "market_observations": market_obs,
                    "flags": ["ROSETTA_R_INT_022", "PUBLIC_ONLY_CORROBORATED"],
                    "notices": [],
                })
            else:
                records.append({
                    "target_config_id": cid,
                    "source_id": "ROSETTA-R-INT-022",
                    "specs": {k: v for k, v in specs_fill.items() if v is not None},
                    "assertions": {k: v for k, v in assertions.items() if v is not None},
                    "market_observations": market_obs,
                    "flags": ["ROSETTA_R_INT_022"],
                    "notices": [],
                })

    market_status_exceptions = []
    for cid, reason in not_sold.items():
        market_status_exceptions.append({"config_id": cid, "status": "not_offered_in_AT", "reason": reason})

    digest = {
        "schema_version": "carautopsy.r_int_022_digest.v1",
        "work_order": "R-INT-022",
        "independent_of_submitter": True,
        "summary": {
            "rows_ingested": len(rows),
            "primary_values": sum(1 for r in rows if r.get("source_class") == PRIMARY),
            "secondary_values": sum(1 for r in rows if r.get("source_class") == SECONDARY),
            "configs_touched": len(by_cfg),
            "enrichments": len(enrichments),
            "records": len(records),
            "staged_items": len(staged_items),
            "at_own_weight_prefill_count": len(at_own_weight_prefill),
            "rejected_count": len(rejected),
            "not_sold_count": len(not_sold),
            "duplicate_count": len(duplicates),
            "still_missing_count": len(still_missing),
        },
        "enrichments": enrichments,
        "records": records,
        "staged": staged_items,
        "staged_by_config": staged_by_config,
        "at_own_weight_prefill": at_own_weight_prefill,
        "staged_secondary_c": staged_secondary_c,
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
    print(f"audit_and_digest_r_int_022: rows={s['rows_ingested']} primary={s['primary_values']} secondary={s['secondary_values']} configs={s['configs_touched']} staged={s['staged_items']}")
    return 0


if __name__ == "__main__":
    main()
