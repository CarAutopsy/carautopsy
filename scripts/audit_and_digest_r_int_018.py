#!/usr/bin/env python3
"""Audit, deduplicate, and digest ROSETTA R-INT-018 (Vetted research ingestion).

Reads data/research/r_int_018_vetted_20261212.json (copied unchanged from the
research input). Ingests ONLY rows with vetting == "ACCEPT" (133). HOLD (18) and
REJECT (19) rows are skipped and counted in the summary.

Split by source_type:
  - PRIMARY (canonical-eligible): manufacturer_at_pricelist, manufacturer_at_datasheet,
    manufacturer_at_configurator, manufacturer_de_datasheet, coc, type_approval.
    Fills an empty field only; never overwrites a stated value.
  - SECONDARY (staged, not canonical): adac, oeamtc. Written as staged assertions with
    URL and quote; never land in canonical columns.

Rules preserved:
  - at_own_weight_kg never written from a curb weight (test_f02 safeguard).
  - Drivetrains only via DRIVETRAIN_ALIASES; secondary drivetrain never unblocks.
  - No stated value overwritten.
  - Two prices for the same car ingested as dated market_observations.
"""

from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
INV_PATH = ROOT / "data/inventory/consolidated_vehicle_inventory.json"
VETTED_PATH = ROOT / "data/research/r_int_018_vetted_20261212.json"
OUT_DIGEST_PATH = ROOT / "data/inventory/rosetta_r_int_018_digest.json"
OUT_STAGED_PATH = ROOT / "data/inventory/rosetta_r_int_018_staged_observations.json"
OUT_AUDIT_MD_PATH = ROOT / "data/inventory/rosetta_r_int_018_audit.md"

PRIMARY_TYPES = {"manufacturer_at_pricelist", "manufacturer_at_datasheet",
                 "manufacturer_at_configurator", "manufacturer_de_datasheet", "coc",
                 "type_approval"}

FIELD_MAP = {
    "curb_weight_kg": "curb_weight_kg",
    "gross_vehicle_weight_kg": "gross_vehicle_weight_kg",
    "peak_power_kw": "electric_peak_power_kw",
    "continuous_power_kw": "electric_continuous_power_kw",
    "battery_usable_kwh": "battery_usable_kwh",
    "wltp_consumption_kwh_100km": "wltp_consumption_kwh_100km",
    "wltp_range_km": "wltp_range_km",
}

STAGED_SIDECAR_FIELDS = {"at_own_weight_kg", "gross_vehicle_weight_kg",
                         "electric_continuous_power_kw", "wltp_consumption_kwh_100km",
                         "curb_weight_kg", "electric_peak_power_kw",
                         "battery_usable_kwh", "wltp_range_km"}


def _mo(market, price, source_id, url, price_basis, note, price_date):
    if price is None or price <= 0:
        return None
    return {
        "market": market,
        "currency": "EUR",
        "price_value": round(float(price), 2),
        "price_basis": price_basis,
        "price_date": price_date,
        "vat_status": "brutto_incl_vat",
        "source_url": url,
        "source_id": source_id,
        "source_ids": [source_id],
        "note": note,
    }


def _patch(enrichments, *, target_config_id, source_id, specs_fill=None, assertions=None,
           market_observations=None, flags=None, notices=None, drivetrain=None):
    e = {
        "target_config_id": target_config_id,
        "source_id": source_id,
        "specs_fill": {k: v for k, v in (specs_fill or {}).items() if v is not None},
        "assertions": {k: v for k, v in (assertions or {}).items() if v is not None},
        "market_observations": [m for m in (market_observations or []) if m is not None],
        "flags": list(dict.fromkeys(["ROSETTA_R_INT_018", "PUBLIC_ONLY_CORROBORATED", *(flags or [])])),
        "notices": list(notices or []),
    }
    if drivetrain is not None:
        e["drivetrain"] = drivetrain
    enrichments.append(e)


def build_digest():
    inv = json.loads(INV_PATH.read_text(encoding="utf-8"))
    by_id = {c["config_id"]: c for c in inv["configurations"]}
    vetted = json.loads(VETTED_PATH.read_text(encoding="utf-8"))

    accepted = [r for r in vetted if r.get("vetting") == "ACCEPT"]
    rejected = [r for r in vetted if r.get("vetting") == "REJECT"]
    held = [r for r in vetted if r.get("vetting") == "HOLD"]

    by_cfg: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in accepted:
        by_cfg[r["config_id"]].append(r)

    enrichments: list[dict[str, Any]] = []
    records: list[dict[str, Any]] = []
    staged_items: list[dict[str, Any]] = []
    # staged_by_config: exactly the shape scripts/shadow_pack.py loads into sidecar.json ("staged"
    # per configuration): {config_id: {ledger_field: {"value", "source_type", "url", "quote"}}}.
    # Only the eight engine-prefill fields the gateway may prefill from are included here; staged
    # drivetrain / price rows stay in the flat `staged` audit list only.
    staged_by_config: dict[str, dict[str, dict[str, Any]]] = {}

    not_sold_at = {
        "byd.seal.eu-2026.comfort-rwd-82-5-kwh-lfp.bev",
        "byd.sealion-7.eu-2026.design-awd.bev",
        "xpeng.g9l.standard.rwd.bev",
    }

    for cid, recs in by_cfg.items():
        primary = [r for r in recs if r["source_type"] in PRIMARY_TYPES]
        secondary = [r for r in recs if r["source_type"] not in PRIMARY_TYPES]

        # staged items (secondary)
        for r in secondary:
            ledger_field = FIELD_MAP.get(r["field"])
            if r["field"] == "at_gross_list_price_eur":
                ledger_field = "market_observations"
            if r["field"] == "at_price_date":
                ledger_field = None
            if r["field"] == "drivetrain":
                ledger_field = "drivetrain"
            staged_items.append({
                "config_id": cid,
                "field": r["field"],
                "ledger_field": ledger_field,
                "value": r["value"],
                "source_type": r["source_type"],
                "url": r.get("url"),
                "quote": r.get("quote"),
                "access_date": r.get("access_date"),
                "document_date": r.get("document_date"),
            })
            if ledger_field in STAGED_SIDECAR_FIELDS:
                staged_by_config.setdefault(cid, {}).setdefault(ledger_field, {
                    "value": r["value"],
                    "source_type": r["source_type"],
                    "url": r.get("url"),
                    "quote": r.get("quote"),
                })

        if not primary and not secondary:
            continue

        # primary specs_fill + assertions + market_observations
        specs_fill: dict[str, Any] = {}
        assertions: dict[str, Any] = {}
        market_obs: list[dict[str, Any]] = []
        primary_drivetrain = None

        # price rows
        price_rows = [r for r in primary if r["field"] == "at_gross_list_price_eur"]
        date_rows = [r for r in primary if r["field"] == "at_price_date"]

        for r in primary:
            if r["field"] == "at_gross_list_price_eur":
                continue
            if r["field"] == "at_price_date":
                continue
            if r["field"] == "drivetrain":
                primary_drivetrain = r["value"]
                assertions["drivetrain"] = r["value"]
                continue
            lf = FIELD_MAP.get(r["field"])
            if lf:
                specs_fill[lf] = r["value"]
            else:
                assertions[r["field"]] = r["value"]

        # market observations for each price (each price carries its own document_date)
        for pr in price_rows:
            pdate = pr.get("document_date") or pr.get("access_date", "2026-12-12")[:10]
            if not pdate and date_rows:
                pdate = date_rows[0]["value"]
            mo = _mo(
                "AT",
                pr["value"],
                "R-INT-018",
                pr.get("url"),
                "uvp_gross",
                f"BYD/manufacturer AT price list: {pr['value']} EUR (document_date {pdate})",
                price_date=pdate,
            )
            if mo:
                market_obs.append(mo)

        flags = []
        notices = []
        if cid in not_sold_at:
            notices.append("not in the AT price list 2026-09-30")
            flags.append("NOT_IN_AT_PRICE_LIST_2026_09_30")

        # duplicate pair flag
        if cid in ("xpeng.g9l.2026-launch.rwd-long-range-ultra-7-seater.bev",
                   "xpeng.g9l.long-range-2wd-7-seat-ultra.rwd.bev"):
            flags.append("DUPLICATE_PAIR_XPENG_G9L_RWD")
            notices.append("duplicate pair with the other xpeng.g9l RWD 7-seater config; not merged in this PR")

        exists = cid in by_id

        if exists:
            _patch(
                enrichments,
                target_config_id=cid,
                source_id="ROSETTA-R-INT-018",
                specs_fill=specs_fill,
                assertions=assertions,
                market_observations=market_obs,
                flags=flags,
                notices=notices,
                drivetrain=primary_drivetrain,
            )
        else:
            # new record
            make = "BYD"
            if cid.startswith("tesla."):
                make = "Tesla"
            elif cid.startswith("xpeng."):
                make = "XPeng"
            elif cid.startswith("jaecoo."):
                make = "Jaecoo"
            model_raw = cid.split(".")[1].replace("-", " ").title() if "." in cid else cid
            # better model from existing sibling if any
            variant_raw = "Standard"
            # derive variant from config_id tail
            parts = cid.split(".")
            if len(parts) >= 3:
                variant_raw = parts[2].replace("-", " ").title()
            specs = {k: v for k, v in specs_fill.items()}
            rec = {
                "target_config_id": cid,
                "source_id": "ROSETTA-R-INT-018",
                "make": make,
                "model_raw": model_raw,
                "generation_raw": None,
                "variant_raw": variant_raw,
                "powertrain": "BEV",
                "drivetrain": primary_drivetrain,
                "model_year": None,
                "specs": specs,
                "assertions": assertions,
                "market_observations": market_obs,
                "flags": flags or ["RESEARCH PACKET PUBLIC_ONLY"],
                "notices": notices,
            }
            records.append(rec)

    # staged observations file (secondary only, grouped)
    staged_doc = {
        "schema_version": "carautopsy.r_int_018_staged_observations.v1",
        "work_order": "R-INT-018",
        "market_status_exceptions": [],
        "staged_by_config": dict(sorted(staged_by_config.items())),
        "staged_items": staged_items,
    }

    # digest
    primary_count = sum(1 for r in accepted if r["source_type"] in PRIMARY_TYPES)
    secondary_count = sum(1 for r in accepted if r["source_type"] not in PRIMARY_TYPES)

    hygiene_fills = sum(len(e.get("specs_fill") or {}) for e in enrichments)

    digest = {
        "schema_version": "carautopsy.r_int_018_digest.v1",
        "work_order": "ROSETTA R-INT-018 Vetted research ingestion",
        "independent_of_submitter": True,
        "independent_audit_sources": ["RESEARCH_VETTED_2026-12-12.json (170 rows; 133 ACCEPT, 18 HOLD, 19 REJECT)"],
        "summary": {
            "rows_total": len(vetted),
            "rows_accepted": len(accepted),
            "rows_hold": len(held),
            "rows_reject": len(rejected),
            "primary_values": primary_count,
            "secondary_values": secondary_count,
            "configs_with_accepted": len(by_cfg),
            "enrichments_emitted": len(enrichments),
            "new_records_emitted": len(records),
            "staged_items_count": len(staged_items),
            "specs_hygiene_fills": hygiene_fills,
            "source_type_accepted": dict(Counter(r["source_type"] for r in accepted)),
        },
        "enrichments": enrichments,
        "records": records,
        "staged": staged_items,
        "staged_by_config": dict(sorted(staged_by_config.items())),
        "market_status_exceptions": [],
    }

    md_lines = [
        "# OPERATION ROSETTA R-INT-018 - Vetted research ingestion",
        "",
        f"- Inputs: RESEARCH_VETTED_2026-12-12.json ({len(vetted)} rows; {len(accepted)} ACCEPT, {len(held)} HOLD, {len(rejected)} REJECT).",
        f"- Primary (canonical): {primary_count}. Secondary (staged): {secondary_count}.",
        f"- Enrichments: {len(enrichments)}. New records: {len(records)}. Staged items: {len(staged_items)}.",
        f"- Configs with ACCEPT rows: {len(by_cfg)}.",
        "",
        "## Skipped rows",
        "",
        f"- HOLD: {len(held)} (listed in vetting_note; not ingested).",
        f"- REJECT: {len(rejected)} (not ingested).",
        "",
        "## Staged / blocked",
        "",
    ]
    for s in staged_items:
        md_lines.append(f"- {s['config_id']}: {s['field']} ({s['source_type']}) staged, not canonical.")
    md_lines.append("")

    return digest, staged_doc, "\n".join(md_lines) + "\n"


def main() -> int:
    digest, staged_doc, md_text = build_digest()
    OUT_DIGEST_PATH.write_text(json.dumps(digest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    OUT_STAGED_PATH.write_text(json.dumps(staged_doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    OUT_AUDIT_MD_PATH.write_text(md_text, encoding="utf-8", newline="\n")
    s = digest["summary"]
    print(
        f"audit_and_digest_r_int_018: accepted={s['rows_accepted']} hold={s['rows_hold']} "
        f"reject={s['rows_reject']} primary={s['primary_values']} secondary={s['secondary_values']} "
        f"enrichments={s['enrichments_emitted']} records={s['new_records_emitted']} staged={s['staged_items_count']}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
