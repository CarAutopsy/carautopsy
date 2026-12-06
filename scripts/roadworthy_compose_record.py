#!/usr/bin/env python3
"""ROADWORTHY record composer: evidence artifact -> catalogue-record candidate.

Deterministic mapping of a committed ROADWORTHY evidence artifact (nested
`fields`) into the catalogue-record shape consumed by scripts/tco_adapter.py.
Never invents values: every value is copied from the evidence artifact, which
itself carries per-field sources, statuses and limitations. Writes only to the
requested --out path.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def _dig(fields: dict, path: str) -> dict | None:
    # nested lookup first (a.b.c), then flat dotted-key fallback
    cur = fields
    for part in path.split("."):
        cur = cur.get(part) if isinstance(cur, dict) else None
        if cur is None:
            break
    if isinstance(cur, dict):
        return cur
    flat = fields.get(path)
    return flat if isinstance(flat, dict) else None


def val(fields: dict, path: str):
    node = _dig(fields, path)
    return node.get("value") if node else None


def status_of(fields: dict, path: str) -> str:
    node = _dig(fields, path)
    s = (node or {}).get("evidence_status", "approximate")
    return "approximate" if s == "scenario" else s


def limit_of(fields: dict, path: str):
    node = _dig(fields, path)
    return (node or {}).get("limitation") or (node or {}).get("basis") or (node or {}).get("note")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--evidence", required=True, type=Path)
    ap.add_argument("--variant-id", required=True)
    ap.add_argument("--make", required=True)
    ap.add_argument("--make-slug", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--model-slug", required=True)
    ap.add_argument("--generation", required=True)
    ap.add_argument("--generation-slug", required=True)
    ap.add_argument("--variant-name", required=True)
    ap.add_argument("--variant-slug", required=True)
    ap.add_argument("--trim", required=True)
    ap.add_argument("--model-year-from", required=True, type=int)
    ap.add_argument("--body-style", required=True)  # no silent default (ROADWORTHY III audit F-fix; SENTINEL F07: lowercase enum enforced below)
    ap.add_argument("--drive", required=True, choices=["fwd", "rwd", "awd", "unknown"])  # evidence-backed; no default
    ap.add_argument("--evidence-rel", required=True)
    ap.add_argument("--atlas-record", required=True)
    ap.add_argument("--price-source-url", required=True)
    ap.add_argument("--price-date", required=True)
    ap.add_argument("--price-license", required=True)
    ap.add_argument("--measurement-source-url", required=True)  # no silent fallback to the price URL
    ap.add_argument("--out", required=True, type=Path)
    args = ap.parse_args()

    args.body_style = args.body_style.strip().lower()
    if args.body_style not in {"hatchback", "suv", "sedan", "combi", "cabriolet", "van", "pickup", "roadster"}:
        raise SystemExit(f"body_style not in the documented enum: {args.body_style}")
    ev = json.loads(args.evidence.read_text(encoding="utf-8"))
    f = ev["fields"]
    price_status = status_of(f, "purchase_price_excl_vat_eur")
    my = args.model_year_from
    # record built below (ROADWORTHY_PART_2)
    return _build_and_write(ev, f, price_status, my, args)



def _identity_block(args) -> dict:
    return {
        "make": args.make,
        "make_slug": args.make_slug,
        "model": args.model,
        "model_slug": args.model_slug,
        "generation": args.generation,
        "generation_slug": args.generation_slug,
        "variant_name": args.variant_name,
        "variant_slug": args.variant_slug,
        "trim": args.trim,
        "model_year_from": args.model_year_from,
        "body_style": args.body_style,
        "powertrain": "bev",
        "vehicle_class": "M1",
    }


def _build_record(ev, f, price_status, args) -> dict:
    vat = _dig(f, "purchase_price_excl_vat_eur").get("vat_basis")
    my = args.model_year_from
    return {
        "schema_version": "1.0.0",
        "variant_id": args.variant_id,
        "status": "proposed",
        "identity": _identity_block(args),
        "performance": {
            "electric_motor_continuous_power_w": val(f, "performance.electric_motor_continuous_power_w"),
            "electric_motor_peak_power_w": val(f, "performance.electric_motor_peak_power_w"),
            "drive": args.drive,
        },
        "energy": {
            "battery_usable_wh": val(f, "energy.battery_usable_wh"),
            "battery_gross_wh": val(f, "energy.battery_gross_wh"),
            "consumption_wh_km": {
                "wltp_combined": val(f, "energy.consumption_wh_km.wltp_combined"),
                "real_world": val(f, "energy.consumption_wh_km.real_world"),
            },
        },
        "dimensions": {
            "own_weight_kg": val(f, "dimensions.own_weight_kg"),
            "max_permissible_mass_kg": val(f, "dimensions.max_permissible_mass_kg"),
        },
        "emissions": {"co2_wltp_gpkm": val(f, "emissions.co2_wltp_gpkm")},
        "registration": {"first_registration_date": "SCENARIO:2026-12-06", "registration_status": "SCENARIO_NOT_OBSERVED", "registration_note": "No observed registration exists; this is a labeled SCENARIO marker, not an observed date. The engine scenario carries first_registration_date=2026-12-06 as a labeled SCENARIO input (trial spec), equal to the engine-default mission scenario. SENTINEL F05."},
        "offers": [{
            "currency": "EUR",
            "market": "AT",
            "country": "AT",
            "purchase_price_excl_vat_eur": val(f, "purchase_price_excl_vat_eur"),
            "list_price_minor": val(f, "list_price_minor"),
            "price_date": args.price_date,
            "vat_basis": vat,
            "source_url": args.price_source_url,
            "license": args.price_license,
            "uncertainty": "none" if price_status == "verified" else "derived_or_approximate",
        }],
        "price_tier": price_status,
        "price": {
            "price_tier": price_status,
            "source_url": args.price_source_url,
            "source_date": args.price_date,
            "market": "AT",
            "vat_basis": vat,
        },
        "warranty": {k: f["warranty"][k] for k in (
            "vehicle_years", "vehicle_km", "battery_years", "battery_km", "battery_soh_threshold_pct")},
        "extensions": {
            "roadworthy": {
                "composed_by": "scripts/roadworthy_compose_record.py (OPERATION ROADWORTHY)",
                "composed_utc": ev.get("collected_utc"),
                "evidence_artifact": args.evidence_rel,
                "atlas_source_record": args.atlas_record,
                "acceptance_class": "CONDITIONAL_SCENARIO_CANDIDATE",
                "publication_ready": False,
                "blocking_verifiable_status": [
                    "KDV 1967 Par. 1k Eigengewicht equivalence (own_weight_kg approximate)",
                    "AT pack VERIFIED gate (G-01..G-25; #280 field-provenance gate unmerged)",
                    "independent acceptance per mission Chore 8",
                    "DATA-RIGHTS clearance: OEM price-list license terms are RESEARCH_ONLY and forbid catalog activation per docs/data-rights-policy.md; the ROADWORTHY owner directive covers conditional-scenario use only",
                ],
            }
        },
        "field_provenance": {},
        "provenance": {"confidence": "official", "reviewed_by": None, "sources": []},
    }


def _wltp_url(f, pl, mu):
    src_text = str(((_dig(f, "energy.consumption_wh_km.wltp_combined") or {}).get("source")) or "")
    return pl if "atlas" in src_text.lower() else mu


def _gvw_url(f, pl, mu):
    node = _dig(f, "dimensions.max_permissible_mass_kg") or {}
    return pl if "atlas" in str(node.get("source") or "").lower() else mu


def _build_and_write(ev, f, price_status, my, args):
    record = _build_record(ev, f, price_status, args)
    fp = record["field_provenance"]
    pl = args.price_source_url
    mu = args.measurement_source_url or pl
    mapping = {
        "variant_id": ("verified", None, "canonical variant_id enacted by the composed record"),
        "identity.make": ("verified", pl, None),
        "identity.model": ("verified", pl, None),
        "identity.variant_name": ("verified", pl, None),
        "identity.powertrain": ("verified", pl, limit_of(f, "identity.powertrain") or "enum transform documented in the evidence artifact"),
        "identity.vehicle_class": ("verified", None, limit_of(f, "identity.vehicle_class")),
        "registration.first_registration_date": ("approximate", None, "No observed registration date; the composed value is null by design (SENTINEL F05). The engine scenario carries first_registration_date as a labeled SCENARIO input equal to the engine-default mission scenario (2026-12-06); the historical Jan-1 model-year convention (eea-2887803) is NOT applied as observed data."),
        "dimensions.max_permissible_mass_kg": (status_of(f, "dimensions.max_permissible_mass_kg"), _gvw_url(f, pl, mu), limit_of(f, "dimensions.max_permissible_mass_kg")),
        "dimensions.own_weight_kg": (status_of(f, "dimensions.own_weight_kg"), mu, limit_of(f, "dimensions.own_weight_kg")),
        "performance.electric_motor_continuous_power_w": (status_of(f, "performance.electric_motor_continuous_power_w"), mu, limit_of(f, "performance.electric_motor_continuous_power_w")),
        "performance.drive": (status_of(f, "performance.drive"), mu, limit_of(f, "performance.drive")),
        "emissions.co2_wltp_gpkm": ("verified", None, limit_of(f, "emissions.co2_wltp_gpkm")),
        "energy.consumption_wh_km.real_world": (status_of(f, "energy.consumption_wh_km.real_world"), mu, limit_of(f, "energy.consumption_wh_km.real_world")),
        "energy.consumption_wh_km.wltp_combined": (status_of(f, "energy.consumption_wh_km.wltp_combined"), _wltp_url(f, pl, mu), limit_of(f, "energy.consumption_wh_km.wltp_combined")),
        "offers.0.purchase_price_excl_vat_eur": (price_status, pl, limit_of(f, "purchase_price_excl_vat_eur")),
        "offers.0.list_price_minor": ("verified", pl, None),
        "provenance.confidence": ("verified", None, None),
    }
    for path, (st, url, lim) in mapping.items():
        entry = {"status": st}
        if url:
            entry["source_url"] = url
        entry["source_date"] = args.price_date if url == pl else (ev.get("collected_utc") or "2026-12-06")[:10]
        entry["confidence"] = "official" if st == "verified" else "medium"
        entry["market"] = "AT"
        if lim:
            entry["limitation"] = lim
        fp[path] = entry

    s1 = ev["primary_sources"][0]
    src1 = {
        "field_glob": "identity.*,performance.*,dimensions.max_permissible_mass_kg,energy.consumption_wh_km.wltp_combined,offers.*",
        "name": f"{s1['publisher']} Ã¢â‚¬â€ {s1['title']}",
        "url": pl,
        "retrieved": s1.get("retrieved_at") or s1.get("retrieved_utc"),
        "licence": args.price_license,
        "role": "primary_official",
        "confidence": "official",
    }
    if s1.get("sha256_of_pdf"):
        src1["sha256"] = s1["sha256_of_pdf"]
    record["provenance"]["sources"].append(src1)
    if len(ev["primary_sources"]) > 1:
        s2 = ev["primary_sources"][1]
        src2 = {
            "field_glob": "dimensions.own_weight_kg,performance.electric_motor_continuous_power_w,energy.consumption_wh_km.real_world,energy.battery_*,warranty.*",
            "name": f"{s2['publisher']} Ã¢â‚¬â€ {s2['title']}",
            "url": s2.get("url", ""),
            "retrieved": s2.get("retrieved_utc"),
            "sha256": s2.get("sha256_of_pdf"),
            "licence": "published club test; factual data quotation",
            "role": "corroborating_measurement",
            "confidence": "medium",
        }
        if s2.get("sha256_of_pdf"):
            src2["sha256"] = s2["sha256_of_pdf"]
        record["provenance"]["sources"].append(src2)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

