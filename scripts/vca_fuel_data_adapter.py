"""Offline UK Vehicle Certification Agency (VCA) Car Fuel Data adapter (OGL v3.0).

Parses locally staged UK VCA CSV/JSON exports strictly offline under Open
Government Licence v3.0. Market isolation invariant: stamps ``market = "GB"``
and ``at_de_price_eligible = False`` so UK trim/GBP data can cross-check
homologation specs without contaminating AT/DE EUR pricing.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from multi_source_crosscheck import (
    OfflineAdapterError,
    guard_safe_path,
    normalize_text,
    parse_delimited_or_json,
    parse_optional_float,
    pick_first,
    read_bounded_utf8,
    slugify,
)

VCA_SOURCE_ID = "uk-vca-carfueldata"
VCA_SOURCE_URL = "https://www.gov.uk/government/collections/car-fuel-data-co2-and-vehicle-tax-tools"
VCA_LICENSE = "Open Government Licence v3.0 (OGL v3.0) — Contains Vehicle Certification Agency fuel consumption data"
SCHEMA_VERSION = "1.0"
MILES_TO_KM = 1.60934

_VCA_POWERTRAIN_MAP: dict[str, str] = {
    "petrol": "ice_petrol",
    "diesel": "ice_diesel",
    "electricity": "bev",
    "electric": "bev",
    "petrol / electric": "hev",
    "diesel / electric": "hev",
    "electricity / petrol": "phev",
    "electricity / diesel": "phev",
    "petrol plug-in hybrid": "phev",
    "diesel plug-in hybrid": "phev",
}


def _map_vca_powertrain(fuel_raw: Any, pow_raw: Any) -> str:
    combined = f"{normalize_text(fuel_raw)} {normalize_text(pow_raw)}".strip().lower()
    if normalize_text(fuel_raw).lower() in _VCA_POWERTRAIN_MAP:
        return _VCA_POWERTRAIN_MAP[normalize_text(fuel_raw).lower()]
    if "plug-in" in combined or "phev" in combined:
        return "phev"
    if "pure electric" in combined or combined == "electric" or combined == "bev":
        return "bev"
    if "diesel" in combined:
        return "ice_diesel"
    if "petrol" in combined:
        return "ice_petrol"
    if "hybrid" in combined:
        return "hev"
    raise OfflineAdapterError(f"Unsupported VCA powertrain/fuel fields: fuel={fuel_raw!r}, type={pow_raw!r}")


def normalize_vca_row(
    row: dict[str, Any],
    *,
    row_index: int,
    payload_sha256: str,
    retrieval_date: str | None = None,
) -> dict[str, Any]:
    make = normalize_text(pick_first(row, ("Manufacturer", "Make")))
    model = normalize_text(pick_first(row, ("Model",)))
    desc = normalize_text(pick_first(row, ("Description", "Version")))
    if not make or not model:
        raise OfflineAdapterError(f"VCA row {row_index} missing Manufacturer or Model")

    powertrain = _map_vca_powertrain(
        pick_first(row, ("Fuel Type", "Fuel", "fuel_type")),
        pick_first(row, ("Powertrain", "Transmission")),
    )
    co2_wltp = parse_optional_float(
        pick_first(row, ("WLTP CO2", "CO2", "WLTP CO2 (g/km)")),
        "co2_wltp_gpkm",
    )
    fuel_l100 = parse_optional_float(
        pick_first(row, ("WLTP Metric Combined", "Metric Combined", "Fuel Combined (l/100km)")),
        "fuel_l_100km",
    )
    elec_wh_km = parse_optional_float(
        pick_first(row, ("Wh/km", "Electric energy consumption (Wh/km)")),
        "electric_wh_km",
    )
    range_km = parse_optional_float(
        pick_first(row, ("Electric range (km)", "WLTP Electric Range (km)")),
        "wltp_electric_range_km",
    )
    range_miles = parse_optional_float(
        pick_first(row, ("Electric range (miles)", "Electric Range Miles")),
        "electric_range_miles",
    )
    range_derived = False
    if range_km is None and range_miles is not None:
        range_km = round(range_miles * MILES_TO_KM, 1)
        range_derived = True

    engine_cc = parse_optional_float(
        pick_first(row, ("Engine Capacity", "Capacity", "engine_capacity_cc")),
        "engine_capacity_cc",
    )
    power_kw = parse_optional_float(
        pick_first(row, ("Power (kW)", "power_kw", "Engine Power (kW)")),
        "power_kw",
        allow_zero=False,
    )
    euro_std = normalize_text(pick_first(row, ("Euro Standard", "euro_standard"))) or None

    comb_w = int(round(power_kw * 1000)) if power_kw is not None and powertrain in ("ice_petrol", "ice_diesel", "hev", "phev") else None
    performance: dict[str, Any] = {
        "power_w": int(round(power_kw * 1000)) if power_kw is not None else None,
        "combustion_engine_power_w": comb_w,
        "electric_motor_continuous_power_w": None,
    }
    if engine_cc is not None:
        performance["displacement_cc"] = int(round(engine_cc))

    source_meta: dict[str, Any] = {
        "source_id": VCA_SOURCE_ID,
        "source_url": VCA_SOURCE_URL,
        "license": VCA_LICENSE,
        "record_id": str(row_index),
        "payload_sha256": payload_sha256,
    }
    if retrieval_date:
        source_meta["retrieval_date"] = retrieval_date

    variant_id = f"vca-{slugify(make)}-{slugify(model)}-{row_index}"
    return {
        "schema_version": SCHEMA_VERSION,
        "variant_id": variant_id,
        "status": "proposed",
        "tco_ready": False,
        "market": "GB",
        "price_tier_ceiling": "gbp_non_at_de_cross_check_only",
        "at_de_price_eligible": False,
        "identity": {
            "make": make,
            "model": model,
            "variant_name": desc or model,
            "powertrain": powertrain,
            "euro_standard": euro_std,
        },
        "dimensions": {
            "own_weight_kg": None,
            "max_permissible_mass_kg": None,
            "mass_in_running_order_kg": None,
        },
        "performance": performance,
        "emissions": {"co2_wltp_gpkm": co2_wltp},
        "energy": {
            "fuel_consumption_l_per_100km": fuel_l100,
            "electric_consumption_wh_per_km": elec_wh_km,
            "wltp_electric_range_km": range_km,
            "wltp_electric_range_derived_from_miles": range_derived,
        },
        "provenance": {
            "confidence": "official",
            "reviewed_by": None,
            "sources": [source_meta],
        },
    }


def parse_vca_file(path: Path, *, retrieval_date: str | None = None) -> dict[str, Any]:
    """Parse a local staged UK VCA CSV/JSON export into normalized candidate records."""
    text, sha256 = read_bounded_utf8(path)
    raw_rows = parse_delimited_or_json(text, path.suffix.lower())
    records = [
        normalize_vca_row(row, row_index=idx, payload_sha256=sha256, retrieval_date=retrieval_date)
        for idx, row in enumerate(raw_rows, start=1)
    ]
    records.sort(key=lambda r: r["variant_id"])
    return {
        "source_id": VCA_SOURCE_ID,
        "license": VCA_LICENSE,
        "input_sha256": sha256,
        "record_count": len(records),
        "records": records,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="Local staged VCA CSV/JSON export")
    parser.add_argument("--out", type=Path, required=True, help="Safe research output JSON path")
    parser.add_argument("--retrieval-date", default=None, help="ISO YYYY-MM-DD capture date")
    args = parser.parse_args(argv)

    out_path = guard_safe_path(args.out, is_output=True)
    payload = parse_vca_file(args.input, retrieval_date=args.retrieval_date)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
