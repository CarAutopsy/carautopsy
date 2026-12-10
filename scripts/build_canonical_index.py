#!/usr/bin/env python3
"""Deterministic exporter for the CarAutopsy canonical vehicle index (v2.0)."""

from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path

TEMPLATE_KEYS = [
    "schema_version",
    "variant_id",
    "status",
    "identity",
    "performance",
    "energy",
    "dimensions",
    "emissions",
    "registration",
    "offers",
    "price_tier",
    "price",
    "warranty",
    "extensions",
    "field_provenance",
    "provenance",
]


def _connect(db_path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    return conn


def _field_provenance(conn: sqlite3.Connection, ca_id: str) -> dict:
    rows = conn.execute(
        "SELECT field_name, status, source_url, source_date, confidence, market, limitation, value_text "
        "FROM field_provenance WHERE ca_id = ? ORDER BY field_name, source_url",
        (ca_id,),
    ).fetchall()
    result = {}
    for row in rows:
        result[row["field_name"]] = {
            "status": row["status"],
            "source_url": row["source_url"],
            "source_date": row["source_date"],
            "confidence": row["confidence"],
            "market": row["market"],
            "limitation": row["limitation"],
        }
    return result


def _offers(conn, ca_id):
    rows = conn.execute(
        "SELECT market, currency, list_price_gross_minor, list_price_net_minor, vat_rate, "
        "vat_basis, price_tier, valid_from, source_url, source_licence, availability, offer_label "
        "FROM market_offer WHERE ca_id = ? AND tco_ready = 1 "
        "ORDER BY market, offer_label, valid_from",
        (ca_id,),
    ).fetchall()
    result = []
    for row in rows:
        if row["price_tier"] == "unknown" or row["list_price_gross_minor"] is None:
            raise ValueError(
                f"{ca_id}: tco_ready offer has unknown price_tier or missing list_price_gross_minor"
            )
        result.append({
            "currency": row["currency"],
            "market": row["market"],
            "country": row["market"],
            "purchase_price_excl_vat_eur": (
                row["list_price_net_minor"] / 100 if row["list_price_net_minor"] is not None else None
            ),
            "list_price_minor": row["list_price_gross_minor"],
            "price_date": row["valid_from"],
            "price_as_of": row["valid_from"],
            "vat_basis": row["vat_basis"],
            "source_url": row["source_url"],
            "license": row["source_licence"],
            "uncertainty": row["price_tier"],
            "availability": row["availability"],
            "vat_rate": row["vat_rate"],
        })
    return result


def _variant(row: sqlite3.Row, offers: list[dict], provenance: dict) -> dict:
    first_offer = offers[0] if offers else None
    return {
        "schema_version": "1.0.0",
        "variant_id": row["ca_id"],
        # TODO: leave status as record_status until publication workflow is approved.
        "status": row["record_status"],
        "identity": {
            "make": row["make"],
            "make_slug": row["make_slug"],
            "model": row["model"],
            "model_slug": row["model_slug"],
            "generation": row["generation"],
            "generation_slug": row["generation_slug"],
            # TODO: leave variant_name as variant_slug until canonical label mapping is approved.
            "variant_name": row["variant_slug"],
            "variant_slug": row["variant_slug"],
            "trim": row["trim_label"],
            "model_year_from": int(row["prod_from"][:4]),
            "model_year_to": int(row["prod_to"][:4]) if row["prod_to"] else None,
            "production_from": row["prod_from"],
            "production_to": row["prod_to"],
            "production_span_status": row["prod_span_status"],
            "body_style": row["body_style"],
            "powertrain": row["powertrain"],
            "vehicle_class": row["vehicle_class"],
        },
        "performance": {
            "electric_motor_continuous_power_w": row["electric_motor_continuous_power_w"],
            "electric_motor_peak_power_w": row["electric_motor_peak_power_w"],
            "drive": row["drivetrain"].lower() if row["drivetrain"] is not None else None,
        },
        "energy": {
            "battery_usable_wh": row["battery_usable_wh"],
            "battery_gross_wh": row["battery_gross_wh"],
            "consumption_wh_km": {
                "wltp_combined": row["wltp_wh_km"],
                "real_world": row["real_world_wh_km"],
            },
        },
        "dimensions": {
            "own_weight_kg": row["own_weight_kg"],
            "max_permissible_mass_kg": row["max_permissible_mass_kg"],
        },
        "emissions": {
            "co2_wltp_gpkm": row["co2_wltp_gpkm"],
        },
        "registration": {
            "first_registration_date": f"{row['prod_from'][:4]}-01-01",
        },
        "offers": offers,
        "price_tier": first_offer["uncertainty"] if first_offer is not None else "unknown",
        "price": {
            "price_tier": first_offer["uncertainty"] if first_offer is not None else "unknown",
            "source_url": first_offer["source_url"] if first_offer is not None else None,
            "source_date": first_offer["price_date"] if first_offer is not None else None,
            "market": first_offer["market"] if first_offer is not None else None,
            "vat_basis": first_offer["vat_basis"] if first_offer is not None else None,
        },
        "warranty": None,
        "extensions": {"roadworthy": None},
        "field_provenance": provenance,
        "provenance": {
            "confidence": None,
            "reviewed_by": None,
            "sources": [],
        },
    }


def build(db_path: Path, out_dir: Path) -> None:
    conn = _connect(db_path)
    try:
        configs = conn.execute(
            "SELECT * FROM vehicle_config "
            "WHERE record_status IN ('engine_accepted','published') "
            "ORDER BY ca_id"
        ).fetchall()

        out_variants = out_dir / "variants"
        out_variants.mkdir(parents=True, exist_ok=True)

        index: dict[str, dict[str, dict[str, list[dict]]]] = {}

        for row in configs:
            ca_id = row["ca_id"]
            offers = _offers(conn, ca_id)
            if not offers:
                continue
            provenance = _field_provenance(conn, ca_id)
            provenance.setdefault("registration.first_registration_date", {
                "status": "approximate",
                "confidence": "estimated",
                "limitation": "model-year Jan-1 convention; engine scenario_registration_date governs",
                "source_url": None,
                "source_date": None,
                "market": None,
            })
            variant = _variant(row, offers, provenance)

            sources = []
            seen = set()
            for fp in provenance.values():
                url = fp.get("source_url")
                if not url or url in seen:
                    continue
                seen.add(url)
                conf = fp.get("confidence")
                if conf in {"official_authority", "official_manufacturer"}:
                    mapped = "official"
                elif conf in {"club_test", "dealer_document"}:
                    mapped = "medium"
                else:
                    mapped = "low"
                sources.append({
                    "name": url,
                    "url": url,
                    "retrieved": fp.get("source_date"),
                    "confidence": mapped,
                    "role": "field_evidence",
                })
            sources.sort(key=lambda item: item["url"])
            variant["provenance"]["sources"] = sources
            if sources:
                variant["provenance"]["confidence"] = confidence_tier(
                    {"provenance": {"sources": sources, "reviewed_by": None}}
                )["tier"]
            else:
                variant["provenance"]["confidence"] = "low"
            variant["warranty"] = {}

            variant_path = out_variants / f"{ca_id}.json"
            variant_path.write_text(
                json.dumps(variant, sort_keys=True, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )

            for offer in offers:
                market = offer["market"]
                make_slug = row["make_slug"]
                model_slug = row["model_slug"]
                index.setdefault(market, {}).setdefault(make_slug, {}).setdefault(model_slug, [])
                entry = {
                    "ca_id": ca_id,
                    "generation": row["generation"],
                    "trim_label": row["trim_label"],
                    "drivetrain": row["drivetrain"],
                    "prod_from": row["prod_from"],
                    "prod_to": row["prod_to"],
                }
                if entry not in index[market][make_slug][model_slug]:
                    index[market][make_slug][model_slug].append(entry)

        for market in index:
            for make_slug in index[market]:
                for model_slug in index[market][make_slug]:
                    index[market][make_slug][model_slug].sort(key=lambda item: item["ca_id"])

        index_path = out_dir / "index.json"
        index_path.write_text(
            json.dumps(index, sort_keys=True, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
    finally:
        conn.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Build canonical vehicle index v2")
    parser.add_argument("--db", required=True, help="Path to SQLite database")
    parser.add_argument("--out-dir", default="catalog", help="Output directory")
    args = parser.parse_args()
    build(Path(args.db), Path(args.out_dir))


if __name__ == "__main__":
    main()
