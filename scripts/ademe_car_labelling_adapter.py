"""Offline French ADEME Car Labelling adapter (Licence Ouverte / Etalab v2.0).

Parses locally staged ADEME Car Labelling CSV/JSON exports without live
network requests, output overwrite, or writes inside ``catalog/`` or ``staging/``.

Mass & provenance invariants:
- ``masse_ordma_min`` / ``masse_ordma_max`` map strictly to
  ``dimensions.mass_in_running_order_kg`` (never to statutory ``own_weight_kg``
  or ``max_permissible_mass_kg``).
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

ADEME_SOURCE_ID = "ademe-car-labelling"
ADEME_SOURCE_URL = "https://data.ademe.fr/"
UNVERIFIED_ADEME_LICENSE = "UNVERIFIED_LOCAL_INPUT (Licence Ouverte Etalab v2.0 attribution required upon verification)"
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
    if "non rechargeable" in token or "non-rechargeable" in token:
        return "hev"
    if "rechargeable" in token or "phev" in token or "plug-in" in token:
        return "phev"
    # A hybrid marker wins over a pure fuel/electric token: "Essence hybride"
    # is not an ICE car and "Hybride Electrique" is not a BEV.
    if "hybride" in token or "hybrid" in token:
        return "hev"
    has_electric = "electr" in token or "électr" in token
    has_combustion = any(k in token for k in ("gazole", "diesel", "essence", "petrol"))
    # "Gazole/Electrique" and "Essence/Electrique" are hybrids, not pure BEVs.
    if has_electric and has_combustion:
        return "hev"
    if has_electric:
        return "bev"
    if "gazole" in token or "diesel" in token:
        return "ice_diesel"
    if "essence" in token or "petrol" in token:
        return "ice_petrol"
    raise OfflineAdapterError("Unsupported ADEME energy/powertrain classification")


def normalize_ademe_row(
    row: dict[str, Any],
    *,
    row_index: int,
    payload_sha256: str,
    retrieval_date: str | None = None,
    verified_binding: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if not isinstance(row, dict):
        raise OfflineAdapterError(f"ADEME row {row_index} must be a dict")
    make = normalize_text(pick_unique(row, ("marque", "make", "brand"), "make"))
    model = normalize_text(pick_unique(row, ("modele", "modèle", "model"), "model"))
    generation = normalize_text(pick_unique(row, ("generation",), "generation")) or None
    version = normalize_text(pick_unique(row, ("designation_commerciale", "version", "variant_name"), "variant_name"))
    if not make or not model:
        raise OfflineAdapterError(f"ADEME row {row_index} missing required make/model")

    model_year_raw = pick_unique(row, ("model_year", "annee", "model_year_from"), "model_year_from")
    model_year: int | None = None
    if model_year_raw is not None and normalize_text(model_year_raw).lower() not in NULL_TOKENS:
        try:
            model_year = int(str(model_year_raw).strip())
        except ValueError as exc:
            raise OfflineAdapterError("Invalid model_year integer value") from exc
        if not 1900 <= model_year <= 2100:
            raise OfflineAdapterError("ADEME model_year must be between 1900 and 2100")

    powertrain = _map_ademe_powertrain(pick_unique(row, ("energie", "carburant", "fuel_type", "powertrain"), "powertrain"))
    power_kw = parse_optional_float(pick_unique(row, ("puissance_maximale_kw", "puissance_kw", "power_kw"), "power_kw"), "power_kw", allow_zero=False)
    explicit_co2 = parse_optional_float(
        pick_unique(row, ("co2_wltp_g_km", "conso_mixte_co2_wltp"), "co2_wltp_gpkm"),
        "co2_wltp_gpkm",
    )
    generic_co2 = parse_optional_float(
        pick_unique(row, ("co2_g_km", "co2"), "co2_gpkm"),
        "co2_gpkm",
    )
    # A generic CO2 column is not relabelled as WLTP merely because the row has
    # an unrelated WLTP column (e.g. WLTP fuel consumption).
    co2_wltp = explicit_co2
    fuel_l100 = parse_optional_float(pick_unique(row, ("conso_mixte_l_100km", "conso_wltp_l_100km", "fuel_l_100km"), "fuel_l_100km"), "fuel_l_100km")
    elec_wh_km = parse_optional_float(pick_unique(row, ("conso_elec_wh_km", "electric_wh_km"), "electric_wh_km"), "electric_wh_km")
    elec_range_km = parse_optional_float(pick_unique(row, ("autonomie_elec_km", "wltp_electric_range_km"), "wltp_electric_range_km"), "wltp_electric_range_km")
    mro_min = parse_optional_float(pick_unique(row, ("masse_ordma_min", "mass_in_running_order_kg", "masse_en_ordre_marche_kg"), "mass_in_running_order_kg"), "mass_in_running_order_kg", allow_zero=False)
    mro_max = parse_optional_float(pick_unique(row, ("masse_ordma_max",), "mass_in_running_order_max_kg"), "mass_in_running_order_max_kg", allow_zero=False)
    if mro_min is not None and mro_max is not None and mro_min > mro_max:
        raise OfflineAdapterError("ADEME minimum running-order mass exceeds maximum")
    euro_norm = normalize_text(pick_unique(row, ("norme_euro", "euro_standard"), "euro_standard")) or None
    record_ref = normalize_text(pick_unique(row, ("code_cnit", "tvv", "id"), "record_id")) or str(row_index)

    comb_w = int(round(power_kw * 1000)) if power_kw is not None and powertrain in ("ice_petrol", "ice_diesel") else None
    performance = {
        "power_w": int(round(power_kw * 1000)) if power_kw is not None else None,
        "combustion_engine_power_w": comb_w,
        "electric_motor_continuous_power_w": None,
    }
    dimensions: dict[str, Any] = {
        "own_weight_kg": None,
        "max_permissible_mass_kg": None,
        "mass_in_running_order_kg": mro_min,
    }
    if mro_max is not None:
        dimensions["mass_in_running_order_max_kg"] = mro_max

    reject_unverified_binding_promotion(verified_binding)
    measurement_cycle = "WLTP" if explicit_co2 is not None else None

    is_verified = False
    evidence_class = "SYNTHETIC_FIXTURE_UNVERIFIED"
    confidence = "low"
    license_text = UNVERIFIED_ADEME_LICENSE

    source_meta: dict[str, Any] = {
        "source_id": ADEME_SOURCE_ID,
        "url": ADEME_SOURCE_URL,
        "license": license_text,
        "license_verified": is_verified,
        "evidence_class": evidence_class,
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
        "gate": {"passed": False, "findings": ["PROPOSED_CANDIDATE_UNREVIEWED"]},
        "tco_ready": False,
        "market": "FR",
        "measurement_cycle": measurement_cycle,
        "identity": {
            "make": make,
            "model": model,
            "generation": generation,
            "variant_name": version or None,
            "model_year_from": model_year,
            "powertrain": powertrain,
            "euro_standard": euro_norm,
        },
        "dimensions": dimensions,
        "performance": performance,
        "emissions": {"co2_wltp_gpkm": co2_wltp, "co2_gpkm": generic_co2},
        "energy": {
            "fuel_consumption_l_per_100km": fuel_l100,
            "electric_consumption_wh_per_km": elec_wh_km,
            "wltp_electric_range_km": elec_range_km,
        },
        "provenance": {
            "confidence": confidence,
            "evidence_class": evidence_class,
            "reviewed_by": None,
            "sources": [source_meta],
        },
    }


def parse_ademe_file(
    path: Path,
    *,
    retrieval_date: str | None = None,
    verified_binding: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Parse a local staged ADEME Car Labelling export into normalized candidate records."""
    text, sha256 = read_bounded_utf8(path)
    raw_rows = parse_delimited_or_json(text, path.suffix.lower())
    records: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for idx, row in enumerate(raw_rows, start=1):
        rec = normalize_ademe_row(
            row,
            row_index=idx,
            payload_sha256=sha256,
            retrieval_date=retrieval_date,
            verified_binding=verified_binding,
        )
        if rec["variant_id"] in seen_ids:
            raise OfflineAdapterError("Duplicate variant_id detected in ADEME input")
        seen_ids.add(rec["variant_id"])
        records.append(rec)
    records.sort(key=lambda r: r["variant_id"])
    first_src = records[0]["provenance"]["sources"][0]
    return {
        "source_id": ADEME_SOURCE_ID,
        "evidence_class": first_src["evidence_class"],
        "license_verified": first_src["license_verified"],
        "input_sha256": sha256,
        "record_count": len(records),
        "records": records,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="Local staged ADEME CSV/JSON export")
    parser.add_argument("--out", type=Path, required=True, help="New non-existing safe research JSON output path")
    parser.add_argument("--retrieval-date", default=None, help="ISO YYYY-MM-DD capture date")
    args = parser.parse_args(argv)

    out_path = guard_safe_path(args.out, is_output=True)
    payload = parse_ademe_file(args.input, retrieval_date=args.retrieval_date)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
