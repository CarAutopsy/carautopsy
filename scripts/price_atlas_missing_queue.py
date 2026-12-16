#!/usr/bin/env python3
"""Build a deterministic research queue for Austrian PRICE_MISSING configurations.

The queue is derived only from the current PRICE ATLAS census. It groups duplicate
market-pair rows by config_id, records every missing field, and orders work by
calculation-readiness impact: current pricing-only blockers first, then BDP-eligible
configurations, then other current gaps, then historical gaps.
"""
from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CENSUS = ROOT / "data" / "research" / "price_atlas" / "b001_census.json"
OUT_JSON = ROOT / "data" / "research" / "price_atlas" / "b009_missing_price_queue.json"
OUT_MD = ROOT / "data" / "research" / "price_atlas" / "b009_missing_price_queue.md"

# B002-C research outcomes for configurations that remain PRICE_MISSING.
B002C_OUTCOMES = {
    "opel.astra.electric-gs.bev": {
        "status": "REJECTED_AMBIGUOUS_BODY_STYLE",
        "reason": "Official 2026-12-01 Astra list has GS at 42.090 (5-door) and 43.590 (Sports Tourer); config body_style is null.",
    },
    "leapmotor.b05.life.rwd.my2026.bev": {
        "status": "REJECTED_TRIM_MISMATCH",
        "reason": "Official B05 row is Look Pro 56,2 kWh; target is Life with no battery identity.",
    },
    "leapmotor.b10.design-long-range-67-1-kwh.bev": {
        "status": "REJECTED_TRIM_OR_BATTERY_MISMATCH",
        "reason": "Official B10 rows are Look Pro 56,2 kWh and Design Pro Max 67,1 kWh; target label is Design / Long Range 67.1 kWh.",
    },
    "leapmotor.b10-bev-eu-zaragoza.promax-eu-design.rwd.my2026.bev": {
        "status": "REJECTED_TRIM_OR_BATTERY_MISMATCH",
        "reason": "Target ProMax EU-DESIGN has no exact official B10 row; 68,7 kWh identity is not confirmed by the AT list.",
    },
    "leapmotor.b10-bev-eu-zaragoza.promax-eu-look.rwd.my2026.bev": {
        "status": "REJECTED_TRIM_OR_BATTERY_MISMATCH",
        "reason": "Target ProMax EU-LOOK has no exact official B10 row; 68,7 kWh identity is not confirmed by the AT list.",
    },
    "leapmotor.c10.life-pro-69-9-kwh.bev": {
        "status": "REJECTED_TRIM_MISMATCH",
        "reason": "Official C10 row is Look Pro 69,9 kWh; target is Life Pro.",
    },
    "mg.mg4-ev-urban.luxury-design-edition.bev": {
        "status": "REJECTED_COMBINED_TRIM_ACTION_PRICE",
        "reason": "Official Luxury list is 29.640; Design Edition is a limited 25.990 action model. The target combines both trims.",
    },
    "hyundai.ioniq-5.63-kwh-125-kw-170-ps-rwd-reduktionsgetriebe.bev": {
        "status": "REJECTED_TRIM_MISMATCH_EXISTING_PRICE",
        "reason": "Official July 2026 Smart Line row is 45.990; target has no trim and already carries a verified 45.750 observation.",
    },
    "skoda.enyaq.85-suv.bev": {
        "status": "REJECTED_AMBIGUOUS_TRIM",
        "reason": "Enyaq 85 Selection and Sportline share motor/battery; target has no trim identity.",
    },
    "skoda.enyaq.85x-suv.bev": {
        "status": "REJECTED_AMBIGUOUS_TRIM",
        "reason": "Enyaq 85x Selection and Sportline share motor/battery; target has no trim identity.",
    },
    "smart.1.brabus.bev": {
        "status": "REJECTED_CONFLICTING_OFFICIAL_SOURCES",
        "reason": "smart.at store, dealer list and DE MY2027 PDF disagree on list and action prices.",
    },
    "smart.1.pro-plus.bev": {
        "status": "REJECTED_CONFLICTING_OFFICIAL_SOURCES",
        "reason": "smart.at store, dealer list and DE MY2027 PDF disagree on list and action prices.",
    },
    "smart.1.pure.bev": {
        "status": "REJECTED_CONFLICTING_OFFICIAL_SOURCES",
        "reason": "smart.at store, dealer list and DE MY2027 PDF disagree on list and action prices.",
    },
    "opel.corsa.electric-136-ps.bev": {
        "status": "REJECTED_HISTORICAL_CONFIG",
        "reason": "Corsa 136 PS rows exist, but the target is classified historical/used and the evidence pipeline rejects historical configs.",
    },
    "opel.corsa.f-seit-2019.start-electric-e-136.fwd.bev": {
        "status": "REJECTED_HISTORICAL_CONFIG",
        "reason": "Historical/used config; current official list cannot be applied as a current price.",
    },
    "opel.corsa.f-seit-2019.ultimate-electric-e-136.fwd.bev": {
        "status": "REJECTED_HISTORICAL_CONFIG",
        "reason": "Historical/used config; current official list cannot be applied as a current price.",
    },
}


def main() -> int:
    census_bytes = CENSUS.read_bytes()
    census = json.loads(census_bytes.decode("utf-8"))
    pairs = [
        p for p in census["pairs"]
        if p["target_market"] == "AT" and p["classification"] == "PRICE_MISSING"
    ]
    grouped: dict[str, list[dict]] = defaultdict(list)
    for pair in pairs:
        grouped[pair["config_id"]].append(pair)

    entries = []
    for config_id, rows in sorted(grouped.items()):
        first = rows[0]
        missing_fields = sorted({field for row in rows for field in row["missing_fields"]})
        bdp_eligible = any(row["bdp_eligibility"] == "BDP_ELIGIBLE" for row in rows)
        current = first["section"] == "new"
        pricing_only = current and missing_fields == ["current_local_list_price"]
        if pricing_only:
            priority = "P0"
            priority_reason = "current price is the only remaining calculation-readiness blocker"
        elif bdp_eligible:
            priority = "P1"
            priority_reason = "current price missing and an authorized BDP reference may be available"
        elif current:
            priority = "P2"
            priority_reason = "current price missing with additional readiness blockers"
        else:
            priority = "P3"
            priority_reason = "historical price missing; not a current new-car price"
        outcome = B002C_OUTCOMES.get(config_id, {})
        entries.append({
            "config_id": config_id,
            "ca_id": first["ca_id"],
            "manufacturer": first["manufacturer"],
            "model": first["model"],
            "generation": first["generation"],
            "commercial_version": first["commercial_version"],
            "model_year": first["model_year"],
            "target_market": "AT",
            "section": first["section"],
            "market_status": first["market_status"],
            "missing_fields": missing_fields,
            "bdp_eligibility": "BDP_ELIGIBLE" if bdp_eligible else "BDP_INELIGIBLE",
            "bdp_ineligibility_reason": first.get("bdp_ineligibility_reason"),
            "priority": priority,
            "priority_reason": priority_reason,
            "research_status": outcome.get("status", "NOT_YET_RESEARCHED"),
            "research_reason": outcome.get("reason"),
        })

    entries.sort(key=lambda e: (e["priority"], e["manufacturer"].lower(), e["model"].lower(), e["config_id"]))
    by_manufacturer: dict[str, dict] = {}
    for entry in entries:
        bucket = by_manufacturer.setdefault(entry["manufacturer"], {
            "total": 0, "P0": 0, "P1": 0, "P2": 0, "P3": 0, "BDP_ELIGIBLE": 0,
        })
        bucket["total"] += 1
        bucket[entry["priority"]] += 1
        if entry["bdp_eligibility"] == "BDP_ELIGIBLE":
            bucket["BDP_ELIGIBLE"] += 1

    result = {
        "schema_version": "price-atlas-missing-queue-1",
        "operation": "OPERATION PRICE ATLAS",
        "batch": "B002-C",
        "generated_at": "2026-12-16",
        "source_census": "data/research/price_atlas/b001_census.json",
        "source_census_sha256": hashlib.sha256(census_bytes).hexdigest(),
        "target_market": "AT",
        "total_missing_configurations": len(entries),
        "priority_counts": dict(Counter(e["priority"] for e in entries)),
        "bdp_eligible_count": sum(1 for e in entries if e["bdp_eligibility"] == "BDP_ELIGIBLE"),
        "by_manufacturer": dict(sorted(by_manufacturer.items(), key=lambda kv: (-kv[1]["total"], kv[0].lower()))),
        "entries": entries,
        "b002c_recovered": [
            {"config_id": "audi.a6.avant-e-tron-performance.bev", "price_value": "78064", "price_date": "2026-11-17"},
            {"config_id": "fiat.600e.laprima.bev", "price_value": "37900", "price_date": "2026-12-01"},
            {"config_id": "leapmotor.c10.design-pro-69-9-kwh.bev", "price_value": "42490", "price_date": "2026-12"},
            {"config_id": "opel.grandland.electric-long-range-97-kwh-gs.bev", "price_value": "55260", "price_date": "2026-12-01"},
        ],
        "b002c_incomplete_resolved": [
            {"config_id": "opel.corsa.f-seit-2019.gse-gse-281.fwd.bev", "price_value": "42270", "price_date": "2026-12-01"},
        ],
        "b002c_bdp_references": [
            {"config_id": "ford.explorer-ev.my27-75.style-standard-range-58-kwh-rwd-140-kw.my2027.bev", "price_value": "39900", "price_date": "2026-11-20", "source_market": "DE"},
        ],
    }
    OUT_JSON.write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))

    lines = [
        "# PRICE ATLAS B002-C — Austrian PRICE_MISSING research queue",
        "",
        f"Generated: 2026-12-16  ",
        f"Source census SHA-256: `{result['source_census_sha256']}`  ",
        f"Missing AT configurations: **{len(entries)}**  ",
        f"Priority counts: P0={result['priority_counts'].get('P0', 0)}, P1={result['priority_counts'].get('P1', 0)}, P2={result['priority_counts'].get('P2', 0)}, P3={result['priority_counts'].get('P3', 0)}  ",
        f"BDP-eligible: **{result['bdp_eligible_count']}**",
        "",
        "## Manufacturer backlog",
        "",
        "| Manufacturer | Missing | P0 pricing-only | P1 BDP-eligible | P2 current | P3 historical |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for make, bucket in result["by_manufacturer"].items():
        lines.append(f"| {make} | {bucket['total']} | {bucket['P0']} | {bucket['P1']} | {bucket['P2']} | {bucket['P3']} |")
    lines += [
        "",
        "## B002-C recovered",
        "",
        "| Config | Gross list price | Date |",
        "|---|---:|---|",
    ]
    for item in result["b002c_recovered"]:
        lines.append(f"| `{item['config_id']}` | {item['price_value']} | {item['price_date']} |")
    lines += [
        "",
        "## B002-C incomplete resolved",
        "",
        "| Config | Gross list price | Date |",
        "|---|---:|---|",
    ]
    for item in result["b002c_incomplete_resolved"]:
        lines.append(f"| `{item['config_id']}` | {item['price_value']} | {item['price_date']} |")
    lines += [
        "",
        "## B002-C authorized BDP reference",
        "",
        "| Config | Foreign gross price | Date | Source market |",
        "|---|---:|---|---|",
    ]
    for item in result["b002c_bdp_references"]:
        lines.append(f"| `{item['config_id']}` | {item['price_value']} | {item['price_date']} | {item['source_market']} |")
    lines += [
        "",
        "## Queue",
        "",
        "| Priority | Manufacturer | Model | Commercial version | Missing fields | Research status |",
        "|---|---|---|---|---|---|",
    ]
    for entry in entries:
        lines.append(
            f"| {entry['priority']} | {entry['manufacturer']} | {entry['model']} | "
            f"{entry['commercial_version']} | {', '.join(entry['missing_fields'])} | {entry['research_status']} |"
        )
    lines += [
        "",
        "P0 = current list price is the only remaining calculation-readiness blocker. P1 = current price missing and BDP-eligible. P2 = current price missing with other blockers. P3 = historical price missing.",
        "",
        "No price is inferred, normalized or copied from an action/bonus price. Rejected B002-C matches remain in the queue with their rejection reason.",
    ]
    OUT_MD.write_bytes(("\n".join(lines) + "\n").encode("utf-8"))
    print(json.dumps({
        "total_missing": len(entries),
        "priority_counts": result["priority_counts"],
        "bdp_eligible": result["bdp_eligible_count"],
        "by_manufacturer": result["by_manufacturer"],
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
