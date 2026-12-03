"""Offline French ADEME Car Labelling adapter (Licence Ouverte / Etalab v2.0).

Parses locally staged ADEME Car Labelling CSV/JSON exports without making live
network requests or touching ``catalog/`` or ``staging/``.

Mass invariant:
- ADEME ``masse_ordma_min`` / ``masse_ordma_max`` represent mass in running
  order and map strictly to ``dimensions.mass_in_running_order_kg`` (never to
  ``own_weight_kg`` or ``max_permissible_mass_kg``).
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

ADEME_SOURCE_ID = "ademe-car-labelling"
ADEME_SOURCE_URL = "https://data.ademe.fr/"
ADEME_LICENSE = "Licence Ouverte / Open Licence v2.0 (Etalab) — Attribution: ADEME - Car Labelling / data.gouv.fr"
SCHEMA_VERSION = "1.0"

_FUEL_MAP: dict[str, str] = {
    "es": "ice_petrol",
    "essence": "ice_petrol",
    "petrol": "ice_petrol",
    "go": "ice_diesel",
    "gazole": "ice_diesel",
    "diesel": "ice_diesel",
    "el": "bev",
    "electrique": "bev",
    "électrique": "bev",
    "electric": "bev",
    "eh": "hev",
    "ee": "phev",
    "phev": "phev",
    "hybride rechargeable": "phev",
    "hybride": "hev",
}


def _map_ademe_powertrain(raw: Any) -> str:
    token = normalize_text(raw).lower()
    if token in _FUEL_MAP:
        return _FUEL_MAP[token]
    if "rechargeable" in token or "phev" in token:
        return "phev"
    if "electr" in token or "électr" in token:
        return "bev"
    if "gazole" in token or "diesel" in token:
        return "ice_diesel"
    if "essence" in token or "petrol" in token:
        return "ice_petrol"
    if "hybride" in token:
        return "hev"
    raise OfflineAdapterError(f"Unsupported ADEME energy/powertrain token: {raw!r}")


def normalize_ademe_row(
    row: dict[str, Any],
    *,
    row_index: int,
    payload_sha256: str,
    retrieval_date: str | None = None,
) -> dict[str, Any]:
    make = normalize_text(pick_first(row, ("marque", "make", "brand")))
    model = normalize_text(pick_first(row, ("modele", "modèle", "model")))
    version = normalize_text(pick_first(row, ("designation_commerciale", "version", "variant_name")))
    if not make or not model:
        raise OfflineAdapterError(f"ADEME row {row_index} missing required marque/modele")

    powertrain = _map_ademe_powertrain(pick_first(row, ("energie", "carburant", "fuel_type", "powertrain")))
    power_kw = parse_optional_float(
        pick_first(row, ("puissance_maximale_kw", "puissance_kw", "power_kw")),
        "power_kw",
        allow_zero=False,
    )
    co2_wltp = parse_optional_float(
        pick_first(row, ("co2_wltp_g_km", "conso_mixte_co2_wltp", "co2_g_km", "co2")),
        "co2_wltp_gpkm",
    )
    fuel_l100 = parse_optional_float(
        pick_first(row, ("conso_mixte_l_100km", "conso_wltp_l_100km", "fuel_l_100km")),
        "fuel_l_100km",
    )
    elec_wh_km = parse_optional_float(
        pick_first(row, ("conso_elec_wh_km", "electric_wh_km")),
        "electric_wh_km",
    )
    elec_range_km = parse_optional_float(
        pick_first(row, ("autonomie_elec_km", "wltp_electric_range_km")),
        "wltp_electric_range_km",
    )
    mro_min = parse_optional_float(
        pick_first(row, ("masse_ordma_min", "mass_in_running_order_kg", "masse_en_ordre_marche_kg")),
        "mass_in_running_order_kg",
        allow_zero=False,
    )
    mro_max = parse_optional_float(
        pick_first(row, ("masse_ordma_max",)),
        "mass_in_running_order_max_kg",
        allow_zero=False,
    )
    euro_norm = normalize_text(pick_first(row, ("norme_euro", "euro_standard"))) or None
    record_ref = normalize_text(pick_first(row, ("code_cnit", "tvv", "id"))) or str(row_index)

    comb_w = int(round(power_kw * 1000)) if power_kw is not None and powertrain in ("ice_petrol", "ice_diesel", "hev", "phev") else None
    performance = {
        "power_w": int(round(power_kw * 1000)) if power_kw is not None else None,
        "combustion_engine_power_w": comb_w,
        "electric_motor_continuous_power_w": None,  # Never inferred from ADEME max power
    }

    dimensions: dict[str, Any] = {
        "own_weight_kg": None,
        "max_permissible_mass_kg": None,
        "mass_in_running_order_kg": mro_min,
    }
    if mro_max is not None:
        dimensions["mass_in_running_order_max_kg"] = mro_max

    source_meta: dict[str, Any] = {
        "source_id": ADEME_SOURCE_ID,
        "source_url": ADEME_SOURCE_URL,
        "license": ADEME_LICENSE,
        "record_id": record_ref,
        "payload_sha256": payload_sha256,
    }
    if retrieval_date:
        source_meta["retrieval_date"] = retrieval_date

    variant_id = f"ademe-{slugify(make)}-{slugify(model)}-{slugify(record_ref)}"
    return {
        "schema_version": SCHEMA_VERSION,
        "variant_id": variant_id,
        "status": "proposed",
        "tco_ready": False,
        "identity": {
            "make": make,
            "model": model,
            "variant_name": version or model,
            "powertrain": powertrain,
            "euro_standard": euro_norm,
        },
        "dimensions": dimensions,
        "performance": performance,
        "emissions": {"co2_wltp_gpkm": co2_wltp},
        "energy": {
            "fuel_consumption_l_per_100km": fuel_l100,
            "electric_consumption_wh_per_km": elec_wh_km,
            "wltp_electric_range_km": elec_range_km,
        },
        "provenance": {
            "confidence": "official",
            "reviewed_by": None,
            "sources": [source_meta],
        },
    }


def parse_ademe_file(path: Path, *, retrieval_date: str | None = None) -> dict[str, Any]:
    """Parse a local staged ADEME Car Labelling export into normalized candidate records."""
    text, sha256 = read_bounded_utf8(path)
    raw_rows = parse_delimited_or_json(text, path.suffix.lower())
    records = [
        normalize_ademe_row(row, row_index=idx, payload_sha256=sha256, retrieval_date=retrieval_date)
        for idx, row in enumerate(raw_rows, start=1)
    ]
    records.sort(key=lambda r: r["variant_id"])
    return {
        "source_id": ADEME_SOURCE_ID,
        "license": ADEME_LICENSE,
        "input_sha256": sha256,
        "record_count": len(records),
        "records": records,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="Local staged ADEME CSV/JSON export")
    parser.add_argument("--out", type=Path, required=True, help="Safe research output JSON path")
    parser.add_argument("--retrieval-date", default=None, help="ISO YYYY-MM-DD capture date")
    args = parser.parse_args(argv)

    out_path = guard_safe_path(args.out, is_output=True)
    payload = parse_ademe_file(args.input, retrieval_date=args.retrieval_date)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
