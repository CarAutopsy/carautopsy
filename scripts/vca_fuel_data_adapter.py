"""Offline UK Vehicle Certification Agency (VCA) Car Fuel Data adapter (OGL v3.0).

Parses locally staged UK VCA CSV/JSON exports strictly offline.
Market & provenance invariants:
- Stamps ``market = "GB"``, ``at_de_price_eligible = False``, and
  ``price_tier_ceiling = "gbp_non_at_de_cross_check_only"``.
- Arbitrary local files default to ``SYNTHETIC_FIXTURE_UNVERIFIED`` with
  ``confidence = "low"`` and ``license_verified = False``.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from multi_source_crosscheck import (
    NULL_TOKENS,
    OfflineAdapterError,
    guard_safe_path,
    normalize_text,
    parse_delimited_or_json,
    parse_optional_float,
    pick_unique,
    read_bounded_utf8,
    reject_unverified_binding_promotion,
    slugify,
)

VCA_SOURCE_ID = "uk-vca-carfueldata"
VCA_SOURCE_URL = "https://www.gov.uk/government/collections/car-fuel-data-co2-and-vehicle-tax-tools"
UNVERIFIED_VCA_LICENSE = "UNVERIFIED_LOCAL_INPUT (OGL v3.0 Crown Copyright attribution required upon verification)"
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
    fuel_token = normalize_text(fuel_raw).lower()
    fuel_token = " / ".join(part.strip() for part in fuel_token.split("/"))
    combined = f"{fuel_token} {normalize_text(pow_raw).lower()}".strip()
    if "plug-in" in combined or "phev" in combined:
        return "phev"
    if fuel_token in _VCA_POWERTRAIN_MAP and _VCA_POWERTRAIN_MAP[fuel_token] == "phev":
        return "phev"
    # The separate powertrain/fuel columns can each carry the hybrid signal.
    # Check it before a pure fuel token so "Petrol" + "Plug-in Hybrid" is not ICE.
    if "hybrid" in combined:
        return "hev"
    has_electric = "electric" in combined or "electricity" in combined or "bev" in combined
    has_combustion = "petrol" in combined or "diesel" in combined
    # Mixed fuel labels without an explicit plug-in classification are hybrids.
    if has_electric and has_combustion:
        return "hev"
    if fuel_token in _VCA_POWERTRAIN_MAP:
        return _VCA_POWERTRAIN_MAP[fuel_token]
    if has_electric:
        return "bev"
    if "diesel" in combined:
        return "ice_diesel"
    if "petrol" in combined:
        return "ice_petrol"
    raise OfflineAdapterError("Unsupported VCA fuel/powertrain classification")


def normalize_vca_row(
    row: dict[str, Any],
    *,
    row_index: int,
    payload_sha256: str,
    retrieval_date: str | None = None,
    verified_binding: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if not isinstance(row, dict):
        raise OfflineAdapterError(f"VCA row {row_index} must be a dict")
    make = normalize_text(pick_unique(row, ("Manufacturer", "Make"), "make"))
    model = normalize_text(pick_unique(row, ("Model",), "model"))
    generation = normalize_text(pick_unique(row, ("Generation",), "generation")) or None
    desc = normalize_text(pick_unique(row, ("Description", "Version"), "variant_name"))
    if not make or not model:
        raise OfflineAdapterError(f"VCA row {row_index} missing Manufacturer or Model")

    model_year_raw = pick_unique(row, ("Model Year", "model_year", "Year", "model_year_from"), "model_year_from")
    model_year: int | None = None
    if model_year_raw is not None and normalize_text(model_year_raw).lower() not in NULL_TOKENS:
        try:
            model_year = int(str(model_year_raw).strip())
        except ValueError as exc:
            raise OfflineAdapterError("Invalid VCA model year integer") from exc
        if not 1900 <= model_year <= 2100:
            raise OfflineAdapterError("VCA model year must be between 1900 and 2100")

    fuel_raw = pick_unique(row, ("Fuel Type", "Fuel", "fuel_type"), "fuel_type")
    pow_raw = pick_unique(row, ("Powertrain",), "powertrain")
    trans_raw = pick_unique(row, ("Transmission",), "transmission")
    powertrain = _map_vca_powertrain(fuel_raw, " ".join(part for part in (pow_raw, trans_raw) if part))
    explicit_co2 = parse_optional_float(
        pick_unique(row, ("WLTP CO2", "WLTP CO2 (g/km)"), "co2_wltp_gpkm"),
        "co2_wltp_gpkm",
    )
    generic_co2 = parse_optional_float(pick_unique(row, ("CO2",), "co2_gpkm"), "co2_gpkm")
    co2_wltp = explicit_co2
    fuel_l100 = parse_optional_float(pick_unique(row, ("WLTP Metric Combined", "Metric Combined", "Fuel Combined (l/100km)"), "fuel_l_100km"), "fuel_l_100km")
    elec_wh_km = parse_optional_float(pick_unique(row, ("Wh/km", "Electric energy consumption (Wh/km)"), "electric_wh_km"), "electric_wh_km")
    range_km = parse_optional_float(pick_unique(row, ("Electric range (km)", "WLTP Electric Range (km)"), "wltp_electric_range_km"), "wltp_electric_range_km")
    range_miles = parse_optional_float(pick_unique(row, ("Electric range (miles)", "Electric Range Miles"), "electric_range_miles"), "electric_range_miles")
    range_derived = False
    if range_km is None and range_miles is not None:
        range_km = round(range_miles * MILES_TO_KM, 1)
        range_derived = True

    engine_cc = parse_optional_float(pick_unique(row, ("Engine Capacity", "Capacity", "engine_capacity_cc"), "engine_capacity_cc"), "engine_capacity_cc", allow_zero=False)
    power_kw = parse_optional_float(pick_unique(row, ("Power (kW)", "power_kw", "Engine Power (kW)"), "power_kw"), "power_kw", allow_zero=False)
    euro_std = normalize_text(pick_unique(row, ("Euro Standard", "euro_standard"), "euro_standard")) or None

    comb_w = int(round(power_kw * 1000)) if power_kw is not None and powertrain in ("ice_petrol", "ice_diesel") else None
    performance: dict[str, Any] = {
        "power_w": int(round(power_kw * 1000)) if power_kw is not None else None,
        "combustion_engine_power_w": comb_w,
        "electric_motor_continuous_power_w": None,
    }
    if engine_cc is not None:
        performance["displacement_cc"] = int(round(engine_cc))

    reject_unverified_binding_promotion(verified_binding)
    measurement_cycle = "WLTP" if explicit_co2 is not None else None

    is_verified = False
    evidence_class = "SYNTHETIC_FIXTURE_UNVERIFIED"
    confidence = "low"
    license_text = UNVERIFIED_VCA_LICENSE

    source_meta: dict[str, Any] = {
        "source_id": VCA_SOURCE_ID,
        "url": VCA_SOURCE_URL,
        "license": license_text,
        "license_verified": is_verified,
        "evidence_class": evidence_class,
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
        "gate": {"passed": False, "findings": ["PROPOSED_CANDIDATE_UNREVIEWED"]},
        "tco_ready": False,
        "market": "GB",
        "measurement_cycle": measurement_cycle,
        "price_tier_ceiling": "gbp_non_at_de_cross_check_only",
        "at_de_price_eligible": False,
        "identity": {
            "make": make,
            "model": model,
            "generation": generation,
            "variant_name": desc or None,
            "model_year_from": model_year,
            "powertrain": powertrain,
            "euro_standard": euro_std,
        },
        "dimensions": {
            "own_weight_kg": None,
            "max_permissible_mass_kg": None,
            "mass_in_running_order_kg": None,
        },
        "performance": performance,
        "emissions": {"co2_wltp_gpkm": co2_wltp, "co2_gpkm": generic_co2},
        "energy": {
            "fuel_consumption_l_per_100km": fuel_l100,
            "electric_consumption_wh_per_km": elec_wh_km,
            "wltp_electric_range_km": range_km,
            "wltp_electric_range_derived_from_miles": range_derived,
        },
        "provenance": {
            "confidence": confidence,
            "evidence_class": evidence_class,
            "reviewed_by": None,
            "sources": [source_meta],
        },
    }


def parse_vca_file(
    path: Path,
    *,
    retrieval_date: str | None = None,
    verified_binding: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Parse a local staged UK VCA CSV/JSON export into normalized candidate records."""
    text, sha256 = read_bounded_utf8(path)
    raw_rows = parse_delimited_or_json(text, path.suffix.lower())
    records: list[dict[str, Any]] = []
    for idx, row in enumerate(raw_rows, start=1):
        records.append(
            normalize_vca_row(
                row,
                row_index=idx,
                payload_sha256=sha256,
                retrieval_date=retrieval_date,
                verified_binding=verified_binding,
            )
        )
    records.sort(key=lambda r: r["variant_id"])
    first_src = records[0]["provenance"]["sources"][0]
    return {
        "source_id": VCA_SOURCE_ID,
        "evidence_class": first_src["evidence_class"],
        "license_verified": first_src["license_verified"],
        "input_sha256": sha256,
        "record_count": len(records),
        "records": records,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="Local staged VCA CSV/JSON export")
    parser.add_argument("--out", type=Path, required=True, help="New non-existing safe research JSON output path")
    parser.add_argument("--retrieval-date", default=None, help="ISO YYYY-MM-DD capture date")
    args = parser.parse_args(argv)

    out_path = guard_safe_path(args.out, is_output=True)
    payload = parse_vca_file(args.input, retrieval_date=args.retrieval_date)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
