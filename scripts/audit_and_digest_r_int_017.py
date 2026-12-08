#!/usr/bin/env python3
"""Audit, deduplicate, and digest ROSETTA R-INT-017 (Database Gap-Fill & Public OEM Quick Wins).

Independent live primary-OEM fetch audit (2026-12-08). Every promoted value below was
extracted on 2026-12-08 from the official OEM AT/DE web/PDF source cited next to it.
No pre-audit bundle, no OWNER_INTERNAL / EUROTAX_RESTRICTED / LOCAL_ONLY / #316 payload
is read or copied by this script.

Enforces:
  - ZERO fabricated numbers, ZERO averaging, ZERO '-75 kg' subtraction from MRO/EU
    Leergewicht for at_own_weight_kg, ZERO secondary sources promoted into canonical
    fields, ZERO promo/bonus prices as UVP.
  - Fiat 600e Icon/Pop AT GVW stays NULL: the official fiat.at Preisliste (2026-12-01)
    publishes only 'Masse des Fahrzeugs minimal 1.520 kg', no zulaessiges Gesamtgewicht.
  - Ford Explorer DE UVP ladder (DE20261120, MY2027.75) emitted as exact-edition records;
    AT20250901 / MY27.25 configs are NOT cross-bound (C8). GVW absent from the DE PDF and
    WLTP published only as ranges -> canonical consumption/GVW stay NULL.
  - Kia EV6 Dauerleistung is absent from the DE Preisliste PDFs; the 42 kW secondary
    candidate remains excluded. EV6 GT GVW 2,660 kg promoted from the official GT PDF.
  - Skoda Enyaq/Elroq battery netto/30-min data is JS-gated (technische-details +
    kontaktcenter kataloge) -> stays NULL and is staged with exact URLs.
  - Hyundai KONA Elektro DE lineup (49/65 kWh, Select/Trend/N Line/Prime/N Line X) does
    not exact-match the existing AT-trim configs (48.6/64.8 kWh Smart/Go/Prestige) ->
    ladder staged, zero binding.
  - Database hygiene audit: scans PUBLIC_ONLY configs for missing battery_usable_kwh /
    electric_continuous_power_kw / wltp_consumption_kwh_100km that are attested in
    verified primary RESEARCH PACKET PUBLIC_ONLY assertions; only exact-field primary
    attestations are eligible (battery_unspecified / secondary candidates / cross-edition
    assertions are held).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
INV_PATH = ROOT / "data/inventory/consolidated_vehicle_inventory.json"
OUT_DIGEST_PATH = ROOT / "data/inventory/rosetta_r_int_017_digest.json"
OUT_STAGED_PATH = ROOT / "data/inventory/rosetta_r_int_017_staged_observations.json"
OUT_AUDIT_MD_PATH = ROOT / "data/inventory/rosetta_r_int_017_audit.md"
OUT_FIELD_DELTA_PATH = ROOT / "data/inventory/rosetta_r_int_017_field_delta.json"

# ---------------------------------------------------------------------------
# Primary sources fetched live on 2026-12-08 (official OEM AT/DE only)
# ---------------------------------------------------------------------------
FIAT_AT_INDEX = "https://www.fiat.at/kaufberatung/preislisten-broschuren"
FIAT_AT_PL = "https://www.fiat.at/content/dam/fiat2023/at/pricelist/600/dec-26/Preisliste_Fiat_600_2026-12-01.pdf"
FORD_DE_PL = "https://www.ford.de/content/dam/guxeu/de/documents/price-list/cars/explorer/Preisliste_des_Explorer_Bestellnummer_DE20261120.pdf"
KIA_EV3_TD = "https://www.kia.com/de/modelle/ev3/technische-daten/"
KIA_EV3_PL = "https://www.kia.com/content/dam/kwcms/kme/de/de/assets/contents/utility/Preisliste/Kia-Germany-EV3-Preisliste.pdf"
KIA_EV6_PL = "https://www.kia.com/content/dam/kwcms/kme/de/de/assets/contents/utility/Preisliste/Kia-Germany-EV6_Pricelist.pdf"
KIA_EV6_GT_PL = "https://www.kia.com/content/dam/kwcms/kme/de/de/assets/contents/utility/Preisliste/Kia-Germany-EV6-GT-Pricelist.pdf"
MG_IM5_OVERVIEW = "https://www.mgmotor.de/model/im5"
MG_IM5_PL = "https://media.mgmotor.eu/260819_MG_IM5_Preise_Ausstattung_DE_DS.pdf"
SKODA_ENYAQ_PL = "https://www.skoda-auto.de/_doc/c1847f69-4c0d-45a2-a000-138dbf591d38"
SKODA_ELROQ_PL = "https://www.skoda-auto.de/_doc/0bba92d6-fb41-4dbe-b44b-cf4e0edd8848"
SKODA_ENYAQ_TD = "https://www.skoda-auto.de/modelle/enyaq/enyaq/enyaq-technische-details"
SKODA_ELROQ_TD = "https://www.skoda-auto.de/modelle/elroq/elroq/elroq-technische-details"
SKODA_ENYAQ_KATALOG = "https://kontaktcenter.skoda-auto.de/kataloge/enyaq/"
CITROEN_MODEL = "https://www.citroen.de/modelle/neuer-e-c5-aircross.html"
CITROEN_PL = "https://www.citroen.de/content/dam/citroen/germany/b2c/pricelists/10-26/Preisliste_C5_Aircross_06-10-2026-V2.pdf"
BMW_PL = "https://www.bmw.de/content/dam/bmw/marketDE/bmw_de/new-vehicles/pricelists/preisliste-bmwx1-003.pdf.coredownload.inline.pdf"
HYUNDAI_KONA_MODEL = "https://www.hyundai.de/modelle/kona-elektro.html"
HYUNDAI_KONA_PL = "https://www.hyundai.com/de/de/preislisten/kona-elektro.html"

HYGIENE_KEYS = ("battery_usable_kwh", "electric_continuous_power_kw", "wltp_consumption_kwh_100km")


def _mo(
    market: str,
    price: float | None,
    source_id: str,
    url: str,
    price_basis: str,
    note: str,
    price_date: str,
) -> dict[str, Any] | None:
    if price is None or price <= 0:
        return None
    return {
        "country": market,
        "market": market,
        "currency": "EUR",
        "price_value": round(float(price), 2),
        "price_basis": price_basis,
        "price_date": price_date,
        "vat_status": "brutto_incl_vat",
        "source_url": url,
        "source_id": source_id,
        "note": note,
    }


def _patch(
    enrichments: list[dict[str, Any]],
    *,
    target_config_id: str,
    source_id: str,
    specs_fill: dict[str, Any] | None = None,
    assertions: dict[str, Any] | None = None,
    market_observations: list[dict[str, Any] | None] | None = None,
    flags: list[str] | None = None,
    notices: list[str] | None = None,
) -> None:
    enrichments.append(
        {
            "target_config_id": target_config_id,
            "source_id": source_id,
            "specs_fill": {k: v for k, v in (specs_fill or {}).items() if v is not None},
            "assertions": {k: v for k, v in (assertions or {}).items() if v is not None},
            "market_observations": [m for m in (market_observations or []) if m is not None],
            "flags": list(dict.fromkeys(["ROSETTA_R_INT_017", "PUBLIC_ONLY_CORROBORATED", *(flags or [])])),
            "notices": list(notices or []),
        }
    )


def _rec(
    records: list[dict[str, Any]],
    *,
    source_id: str,
    make: str,
    model_raw: str,
    generation_raw: str | None,
    variant_raw: str,
    powertrain: str,
    drivetrain: str | None,
    model_year: int,
    specs: dict[str, Any],
    assertions: dict[str, Any],
    market_observations: list[dict[str, Any] | None],
    flags: list[str],
    notices: list[str],
) -> None:
    records.append(
        {
            "source_id": source_id,
            "make": make,
            "model_raw": model_raw,
            "generation_raw": generation_raw,
            "variant_raw": variant_raw,
            "powertrain": powertrain,
            "drivetrain": drivetrain,
            "lifecycle_status": "active",
            "model_year": model_year,
            "specs": {k: v for k, v in specs.items() if v is not None},
            "assertions": {k: v for k, v in assertions.items() if v is not None},
            "market_observations": [m for m in market_observations if m is not None],
            "flags": list(dict.fromkeys(["ROSETTA_R_INT_017", "PUBLIC_ONLY_CORROBORATED", *flags])),
            "notices": notices,
        }
    )


def hygiene_audit(inv: dict[str, Any]) -> dict[str, Any]:
    """Scan PUBLIC_ONLY configs for missing hygiene keys vs primary packet attestations.

    Only an exact-field RESEARCH PACKET PUBLIC_ONLY attestation is promotion-eligible.
    battery_unspecified / secondary-candidate / cross-edition assertions are held.
    """
    scanned = 0
    direct_eligible: list[dict[str, Any]] = []
    held: dict[str, list[str]] = {
        "battery_unspecified_only": [],
        "secondary_candidate": [],
        "cross_edition": [],
        "other_field_attestation": [],
    }
    for cfg in inv.get("configurations", []):
        specs = cfg.get("specs") or {}
        missing = [k for k in HYGIENE_KEYS if specs.get(k) is None]
        if not missing:
            continue
        scanned += 1
        att = [a for a in cfg.get("spec_assertions", []) if a.get("source_kind") == "RESEARCH PACKET PUBLIC_ONLY"]
        cid = cfg["config_id"]
        for k in missing:
            exact = [a for a in att if a.get("field") == k]
            if exact:
                direct_eligible.append({"config_id": cid, "field": k, "value": exact[0].get("value"), "source_id": exact[0].get("source_id")})
                continue
            semantic = [a for a in att if any(tok in str(a.get("field", "")) for tok in ("battery", "continuous", "30min", "30_min", "consumption", "kwh", "dauerleistung"))]
            if not semantic:
                continue
            fields = [str(a.get("field", "")) for a in semantic]
            if any("secondary" in f for f in fields):
                held["secondary_candidate"].append(cid)
            elif any("unspecified" in f for f in fields):
                held["battery_unspecified_only"].append(cid)
            elif any(f.startswith(("at_my", "my27", "my26")) for f in fields):
                held["cross_edition"].append(cid)
            else:
                held["other_field_attestation"].append(cid)
    return {
        "configs_scanned_with_missing_hygiene_keys": scanned,
        "direct_primary_exact_field_attestations": direct_eligible,
        "held_candidates": {k: sorted(set(v)) for k, v in held.items()},
        "rule": "Only exact-field verified primary RESEARCH PACKET PUBLIC_ONLY attestations are eligible; battery_unspecified, secondary candidates and cross-edition assertions are never promoted.",
    }


def build_digest() -> tuple[dict[str, Any], dict[str, Any], str]:
    inv = json.loads(INV_PATH.read_text(encoding="utf-8"))
    if inv.get("nexus_scope") != "PUBLIC_ONLY":
        raise ValueError("R-INT-017 requires a PUBLIC_ONLY consolidated inventory")
    by_id = {c["config_id"]: c for c in inv["configurations"]}
    hygiene = hygiene_audit(inv)

    enrichments: list[dict[str, Any]] = []
    records: list[dict[str, Any]] = []
    staged_items: list[dict[str, Any]] = []

    # ------------------------------------------------------------------
    # 1. Fiat 600e AT Preisliste (Stand 2026-12-01): official AT Listenpreise
    #    + battery 54/51 kWh + 115 kW peak. GVW NOT published -> stays NULL.
    # ------------------------------------------------------------------
    for cid, price, range_km in (
        ("fiat.600e.600-elektro-icon.bev", 34900.0, 409.0),
        ("fiat.600e.600-elektro-pop.bev", 33400.0, 406.0),
    ):
        _patch(
            enrichments,
            target_config_id=cid,
            source_id=f"R17:fiat.600e.at.pdf:{cid}",
            specs_fill={"battery_usable_kwh": 51.0, "battery_gross_kwh": 54.0, "electric_peak_power_kw": 115.0},
            assertions={"at_masse_fahrzeug_minimal_kg": 1520.0, "at_la_prima_sport_listenpreis_eur": 37900.0},
            market_observations=[
                _mo(
                    "AT",
                    price,
                    f"R17:fiat.600e.at.pdf:{cid}",
                    FIAT_AT_PL,
                    "oem_list_price_brutto_eur",
                    f"Fiat AT official Preisliste 2026-12-01 Listenpreis brutto EUR {price:,.0f} inkl. NoVA (0%) + 20% MwSt + Fracht; Aktionspreis excluded",
                    price_date="2026-12-01",
                )
            ],
            flags=["FIAT_AT_PDF_2026_12", "AT_UVP_PROMOTED", "P1_AT_GVW_STILL_NULL"],
            notices=[
                f"Official fiat.at Preisliste (2026-12-01): 115 kW peak / 62 kW 30-min, battery 54 gross / 51 net kWh, WLTP 15.1 kWh/100km, range {int(range_km)} km, Masse minimal 1,520 kg.",
                f"missing_reason=official_preisliste_omits_gvw: {FIAT_AT_PL} publishes no zulaessiges Gesamtgewicht; gross_vehicle_weight_kg stays NULL (no -75 kg subtraction, no secondary KBA/CH substitution).",
                "LA PRIMA / SPORT Listenpreis EUR 37,900 staged as assertion (no PUBLIC_ONLY config target).",
            ],
        )

    # ------------------------------------------------------------------
    # 2. Ford Explorer DE Preisliste DE20261120 (MY2027.75, gueltig ab
    #    20.11.2026): exact-edition DE UVP ladder. GVW absent, WLTP only
    #    as ranges -> canonical consumption/GVW NULL. No cross-edition binding.
    # ------------------------------------------------------------------
    ford_rows = [
        ("Style", "Style Standard Range 58 kWh RWD (140 kW)", "RWD", 140.0, 70.0, 58.0, 39900.0, 16.4, 15.5, 405.0, 436.0),
        ("Select", "Select Extended Range 79 kWh RWD (210 kW)", "RWD", 210.0, 89.0, 79.0, 49900.0, 15.7, 14.7, 574.0, 607.0),
        ("Select", "Select Extended Range 77 kWh AWD (250 kW)", "AWD", 250.0, 119.0, 77.0, 53900.0, 17.5, 16.4, 503.0, 542.0),
        ("Premium", "Premium Standard Range 58 kWh RWD (140 kW)", "RWD", 140.0, 70.0, 58.0, 46100.0, 16.4, 16.3, 405.0, 409.0),
        ("Premium", "Premium Extended Range 79 kWh RWD (210 kW)", "RWD", 210.0, 89.0, 79.0, 52100.0, 15.7, 15.5, 574.0, 578.0),
        ("Premium", "Premium Extended Range 77 kWh AWD (250 kW)", "AWD", 250.0, 119.0, 77.0, 56100.0, 17.5, 17.4, 503.0, 508.0),
    ]
    for _trim, var, dt, peak, cont, bat, price, cons_hi, cons_lo, rng_lo, rng_hi in ford_rows:
        sid = f"R17:ford.explorer.de.my27_75:{var}"
        _rec(
            records,
            source_id=sid,
            make="Ford",
            model_raw="Explorer EV",
            generation_raw="MY27.75",
            variant_raw=var,
            powertrain="BEV",
            drivetrain=dt,
            model_year=2027,
            specs={"electric_peak_power_kw": peak, "electric_continuous_power_kw": cont, "battery_usable_kwh": bat},
            assertions={
                "de_wltp_consumption_range_high_kwh_100km": cons_hi,
                "de_wltp_consumption_range_low_kwh_100km": cons_lo,
                "de_wltp_range_low_km": rng_lo,
                "de_wltp_range_high_km": rng_hi,
                "co2_wltp_gpkm": 0.0,
            },
            market_observations=[
                _mo("DE", price, sid, FORD_DE_PL, "oem_list_price_brutto_eur", f"Ford DE Preisliste DE20261120FordExplorer (MY2027.75) UVP EUR {price:,.0f} inkl. 19% MwSt zzgl. Ueberfuehrung, gueltig ab 20.11.2026", price_date="2026-11-20")
            ],
            flags=["FORD_DE_PDF_DE20261120", "MY27_75_EDITION", "DE_UVP_PROMOTED"],
            notices=[
                f"30-Minuten-Leistung {int(cont)} kW explicit in DE20261120 footnote (***): 70 kW @140 kW, 89 kW @210 kW, 119 kW @250 kW.",
                f"missing_reason=de_preisliste_omits_gvw_and_single_wltp: {FORD_DE_PL} has no weight table and publishes WLTP only as {cons_hi}-{cons_lo} kWh/100km range; gross_vehicle_weight_kg and wltp_consumption_kwh_100km stay NULL (zero averaging).",
                "C8 cross-edition guard: DE MY2027.75 58/79/77 kWh ladder NOT bound to AT20250901 (52/77/79 kWh) or MY27.25 configs.",
            ],
        )

    # ------------------------------------------------------------------
    # 3. Kia EV3 DE Preisliste (Stand 1. Oktober 2026): exact-tier DE UVP
    #    + GVW (58.3 FWD 2270 / 81.4 FWD 2355 / 81.4 AWD 2480).
    # ------------------------------------------------------------------
    ev3_rows = [
        ("kia.ev3.58-3-kwh-air.bev", 36190.0, 2270.0, 58.3, 1800.0, 1920.0, "Air 58.3 kWh FWD"),
        ("kia.ev3.58-3-kwh-earth.bev", 38490.0, 2270.0, None, 1800.0, 1920.0, "Earth 58.3 kWh FWD"),
        ("kia.ev3.81-4-kwh-air.bev", 41590.0, 2355.0, 81.4, 1885.0, 2005.0, "Air 81.4 kWh FWD"),
    ]
    for cid, price, gvw, bat, eg_lo, eg_hi, label in ev3_rows:
        _patch(
            enrichments,
            target_config_id=cid,
            source_id=f"R17:kia.ev3.de.pdf:{cid}",
            specs_fill={"gross_vehicle_weight_kg": gvw, "battery_usable_kwh": bat, "electric_peak_power_kw": 150.0},
            assertions={"eu_eg_leergewicht_incl_driver_range_low_kg": eg_lo, "eu_eg_leergewicht_incl_driver_range_high_kg": eg_hi},
            market_observations=[
                _mo("DE", price, f"R17:kia.ev3.de.pdf:{cid}", KIA_EV3_PL, "oem_list_price_brutto_eur", f"Kia DE EV3 Preisliste (Stand 01.10.2026) {label} UVP EUR {price:,.0f} inkl. 19% MwSt", price_date="2026-10-01")
            ],
            flags=["KIA_EV3_DE_PDF_2026_10", "DE_UVP_PROMOTED", "P2_DE_GVW_PROMOTED"],
            notices=[
                f"Kia DE EV3 Preisliste: {label} GVW {int(gvw)} kg; EG-Leergewicht {int(eg_lo)}-{int(eg_hi)} kg incl. 75 kg driver staged (no subtraction).",
                "Full DE ladder staged: 81.4 FWD Earth 43,890 / GT-Line 48,890; 81.4 AWD 195 kW Earth 47,080 / GT-Line 51,390 (GVW 2,480 kg); EV3 GT 215 kW ab 53,990 (HTML, separate model).",
            ],
        )

    # ------------------------------------------------------------------
    # 4. Kia EV6 GT DE Preisliste (Stand 8. Juni 2026): GVW 2,660 kg.
    # ------------------------------------------------------------------
    _patch(
        enrichments,
        target_config_id="kia.ev6.cv-pe-2025-2026.gt-84-0-kwh-awd-448-kw.crossover-suv.my2026.bev",
        source_id="R17:kia.ev6.gt.de.pdf",
        specs_fill={"gross_vehicle_weight_kg": 2660.0},
        assertions={
            "eu_eg_leergewicht_incl_driver_min_kg": 2220.0,
            "eu_eg_leergewicht_incl_driver_max_kg": 2295.0,
            "launch_control_peak_kw": 478.0,
            "de_uvp_pdf_eur": 69990.0,
        },
        flags=["KIA_EV6_GT_DE_PDF", "P2_DE_GVW_PROMOTED"],
        notices=[
            f"Kia DE EV6 GT Preisliste (Stand 08.06.2026): zulaessiges Gesamtgewicht 2,660 kg; EG-Leergewicht 2,220-2,295 kg incl. 75 kg driver staged; 448 kW (478 kW Launch Control) / 84 kWh / WLTP 20.9 / UVP 69,990 corroborated ({KIA_EV6_GT_PL}).",
        ],
    )

    # ------------------------------------------------------------------
    # 5. MG IM5 DE Preisliste (Stand Juli 2026): GVW 2,640 / 2,730 kg.
    # ------------------------------------------------------------------
    for cid, gvw, eg, eg_f, uvp in (
        ("mg.im5.100-kwh-premium.rwd.bev", 2640.0, 2210.0, 2285.0, 53990.0),
        ("mg.im5.100-kwh-premium-awd.bev", 2730.0, 2298.0, 2373.0, 58990.0),
    ):
        _patch(
            enrichments,
            target_config_id=cid,
            source_id=f"R17:mg.im5.de.pdf:{cid}",
            specs_fill={"gross_vehicle_weight_kg": gvw},
            assertions={"eu_leergewicht_2018_858_kg": eg, "eu_leergewicht_fahrfertig_kg": eg_f, "de_uvp_pdf_eur": uvp},
            flags=["MG_IM5_DE_PDF_2026_07", "P2_DE_GVW_PROMOTED"],
            notices=[
                f"MG IM5 DE official Preise/Ausstattung PDF (Stand Juli 2026, SAIC Motor Deutschland): zulaessiges Gesamtgewicht {int(gvw)} kg; EU-Leergewicht {int(eg)} kg (fahrfertig {int(eg_f)} kg) staged; UVP EUR {uvp:,.0f} corroborated ({MG_IM5_PL}).",
            ],
        )

    # ------------------------------------------------------------------
    # 6. Skoda Enyaq / Elroq DE Preislisten (Stand 15.10.2026): missing
    #    85 / 85x DE UVPs. Entry 85/85x trim = Selection (no Essence offered).
    # ------------------------------------------------------------------
    skoda_rows = [
        ("skoda.enyaq.85-suv.bev", 50990.0, "Enyaq 85 Selection (entry 85 trim; Essence not offered)", SKODA_ENYAQ_PL),
        ("skoda.enyaq.85-selection-suv.bev", 50990.0, "Enyaq 85 Selection", SKODA_ENYAQ_PL),
        ("skoda.enyaq.85x-suv.bev", 53790.0, "Enyaq 85x Selection (entry 85x trim)", SKODA_ENYAQ_PL),
        ("skoda.enyaq.85x-selection-suv.bev", 53790.0, "Enyaq 85x Selection", SKODA_ENYAQ_PL),
        ("skoda.enyaq.coup-85.bev", 53690.0, "Enyaq Coupe 85 Selection (entry Coupe 85 trim)", SKODA_ENYAQ_PL),
        ("skoda.enyaq.85x-sportline.bev", 57270.0, "Enyaq 85x Sportline", SKODA_ENYAQ_PL),
        ("skoda.elroq.85.bev", 46890.0, "Elroq 85 Selection (entry 85 trim)", SKODA_ELROQ_PL),
        ("skoda.elroq.85x.bev", 49190.0, "Elroq 85x Selection (entry 85x trim)", SKODA_ELROQ_PL),
    ]
    for cid, price, label, url in skoda_rows:
        _patch(
            enrichments,
            target_config_id=cid,
            source_id=f"R17:skoda.de.pdf:{cid}",
            market_observations=[
                _mo("DE", price, f"R17:skoda.de.pdf:{cid}", url, "oem_list_price_brutto_eur", f"Skoda DE Preisliste (Stand 15.10.2026) {label} UVP EUR {price:,.0f} inkl. 19% MwSt ab Importlager", price_date="2026-10-15")
            ],
            flags=["SKODA_DE_PDF_2026_10", "DE_UVP_PROMOTED"],
            notices=[
                f"{label} UVP from official Skoda DE Preis- und Ausstattungsuebersicht (Stand 15.10.2026).",
                f"missing_reason=js_gated_technical_data: battery netto kWh / 30-min power / GVW not published in the Preisliste; {SKODA_ENYAQ_TD} and {SKODA_ENYAQ_KATALOG} are JS-gated -> battery_usable_kwh / electric_continuous_power_kw stay NULL.",
            ],
        )

    # ------------------------------------------------------------------
    # 7. Citroen e-C5 Aircross DE Preisliste (Stand 06.10.2026 V2):
    #    Elektro 210 YOU 42,590 / Elektro 230 PLUS 49,690 (entry trims)
    #    + battery 73(78) / 97(104) kWh netto(brutto).
    # ------------------------------------------------------------------
    _patch(
        enrichments,
        target_config_id="citroen.c5-aircross.elektro-210-standard-range.bev",
        source_id="R17:citroen.e-c5.de.pdf:210",
        specs_fill={"battery_usable_kwh": 73.0, "battery_gross_kwh": 78.0},
        assertions={"de_plus_eur": 45190.0, "de_emeraude_eur": 47190.0, "de_max_eur": 49190.0, "de_team_d_eur": 50760.0, "de_prime_eur": 52190.0},
        market_observations=[
            _mo("DE", 42590.0, "R17:citroen.e-c5.de.pdf:210", CITROEN_PL, "oem_list_price_brutto_eur", "Citroen DE e-C5 Aircross Elektro 210 Komfort-Range YOU entry UVP EUR 42,590 inkl. 19% MwSt zzgl. Ueberfuehrung (Stand 06.10.2026 V2)", price_date="2026-10-06")
        ],
        flags=["CITROEN_DE_PDF_2026_10", "DE_UVP_PROMOTED"],
        notices=[
            "Official PDF: Elektro 210 Komfort-Range 157 kW max / 104 kW 30-min (corroborates existing spec), battery 73 netto / 78 brutto kWh, WLTP 17.0-17.7 kWh/100km range.",
            "Full trim ladder staged: PLUS 45,190 / EMERAUDE 47,190 / MAX 49,190 / TEAM D 50,760 / PRIME 52,190. Hybrid/PHEV rows excluded from BEV config.",
        ],
    )
    _patch(
        enrichments,
        target_config_id="citroen.c5-aircross.elektro-230-long-range.bev",
        source_id="R17:citroen.e-c5.de.pdf:230",
        specs_fill={"battery_usable_kwh": 97.0, "battery_gross_kwh": 104.0},
        assertions={"de_emeraude_eur": 51690.0, "de_max_eur": 53690.0, "de_team_d_eur": 55260.0, "de_prime_eur": 56690.0},
        market_observations=[
            _mo("DE", 49690.0, "R17:citroen.e-c5.de.pdf:230", CITROEN_PL, "oem_list_price_brutto_eur", "Citroen DE e-C5 Aircross Elektro 230 Long-Range PLUS entry UVP EUR 49,690 inkl. 19% MwSt zzgl. Ueberfuehrung (Stand 06.10.2026 V2; YOU not offered)", price_date="2026-10-06")
        ],
        flags=["CITROEN_DE_PDF_2026_10", "DE_UVP_PROMOTED"],
        notices=[
            "Official PDF: Elektro 230 Long-Range 170 kW max / 105 kW 30-min (corroborates existing spec), battery 97 netto / 104 brutto kWh, WLTP 17.8-18.5 kWh/100km range.",
            "Full trim ladder staged: EMERAUDE 51,690 / MAX 53,690 / TEAM D 55,260 / PRIME 56,690. Hybrid/PHEV rows excluded from BEV config.",
        ],
    )

    # ------------------------------------------------------------------
    # 8. BMW iX1 DE Preisliste (November 2026, Ausgabe 1 30.09.2026):
    #    UVP 49,400 / 56,600 + 30-min 68/110 kW + battery net 65.2/65 kWh.
    # ------------------------------------------------------------------
    for cid, price, cont, bat, eg in (
        ("bmw.ix1.u11.edrive20.bev", 49400.0, 68.0, 65.2, 1940.0),
        ("bmw.ix1.u11.xdrive30.bev", 56600.0, 110.0, 65.0, 2085.0),
    ):
        _patch(
            enrichments,
            target_config_id=cid,
            source_id=f"R17:bmw.ix1.de.pdf:{cid}",
            specs_fill={"electric_continuous_power_kw": cont, "battery_usable_kwh": bat},
            assertions={"eu_leergewicht_incl_driver_kg": eg},
            market_observations=[
                _mo("DE", price, f"R17:bmw.ix1.de.pdf:{cid}", BMW_PL, "oem_list_price_brutto_eur", f"BMW DE X1/iX1 Preisliste (November 2026, Ausgabe 1 30.09.2026) Fahrzeuggrundpreis EUR {price:,.0f} inkl. 19% MwSt, UVP ab Werk ohne Ueberfuehrung", price_date="2026-09-30")
            ],
            flags=["BMW_DE_PDF_2026_11", "DE_UVP_PROMOTED"],
            notices=[
                f"Official BMW PDF Technische Werte: (Nenn-) 30-Minuten-Leistung {int(cont)} kW, Batterie netto {bat} kWh, Leergewicht {int(eg)} kg (incl. 75 kg driver), GVW corroborates existing spec; WLTP published as range only.",
                "xDrive30 footnote 7: electric drive up to 200 kW, temporary boost <10 s up to 230 kW; existing 225 kW peak retained.",
            ],
        )

    # ------------------------------------------------------------------
    # 9. Staged observations: blocked / JS-gated / held items (exact URLs)
    # ------------------------------------------------------------------
    staged_items.extend(
        [
            {
                "id": "R17-FIAT-AT-GVW",
                "type": "FIELD_HELD_NULL",
                "source_url": FIAT_AT_PL,
                "missing_reason": "official_preisliste_omits_gvw",
                "affected_config_ids": ["fiat.600e.600-elektro-icon.bev", "fiat.600e.600-elektro-pop.bev"],
                "field": "gross_vehicle_weight_kg",
                "detail": "Fiat AT Preisliste 2026-12-01 (fetched cleanly) publishes only Masse des Fahrzeugs minimal 1,520 kg and battery 54/51 kWh; no zulaessiges Gesamtgewicht. AT GVW stays NULL; zero -75 kg subtraction; secondary KBA/CH rows excluded. Index page direct urllib/curl returned 403 (bot protection); fetched via web_fetch.",
            },
            {
                "id": "R17-FORD-DE-GVW-WLTP",
                "type": "FIELD_HELD_NULL",
                "source_url": FORD_DE_PL,
                "missing_reason": "de_preisliste_omits_gvw_and_single_wltp",
                "affected_config_ids": [f"ford.explorer-ev.my27-75.{v}" for v in (
                    "style-standard-range-58-kwh-rwd-140-kw.my2027.bev",
                    "select-extended-range-79-kwh-rwd-210-kw.my2027.bev",
                    "select-extended-range-77-kwh-awd-250-kw.my2027.bev",
                    "premium-standard-range-58-kwh-rwd-140-kw.my2027.bev",
                    "premium-extended-range-79-kwh-rwd-210-kw.my2027.bev",
                    "premium-extended-range-77-kwh-awd-250-kw.my2027.bev",
                )],
                "field": "gross_vehicle_weight_kg / wltp_consumption_kwh_100km",
                "detail": "DE20261120FordExplorer (MY2027.75) has no weight table; WLTP only as ranges (e.g. 16.4-15.5). Canonical GVW/consumption stay NULL (zero averaging). C8: AT20250901 52/77/79 kWh and MY27.25 configs NOT cross-bound to the DE MY2027.75 58/79/77 kWh ladder. Direct curl timed out; fetched via web_fetch.",
            },
            {
                "id": "R17-KIA-EV3-HTML-JS",
                "type": "JS_GATED_FETCH",
                "source_url": KIA_EV3_TD,
                "missing_reason": "js_gated_tables",
                "affected_config_ids": [],
                "field": None,
                "detail": "Kia EV3 DE technische-daten HTML tables (Abmessungen/Ausstattungslinien/Motordaten) are JS-gated; static HTML only shows Ab 36,190 EUR (Air) and EV3 GT Ab 53,990 EUR. Resolved via official Kia-Germany-EV3-Preisliste.pdf (Stand 01.10.2026). EV3 GT 215 kW AWD not in the EV3 Preisliste and has no PUBLIC_ONLY config -> staged only. Kia-Germany-EV3_Pricelist.pdf URL pattern returned 404.",
            },
            {
                "id": "R17-KIA-EV6-30MIN",
                "type": "FIELD_HELD_NULL",
                "source_url": KIA_EV6_PL,
                "missing_reason": "official_preisliste_omits_dauerleistung",
                "affected_config_ids": [
                    "kia.ev6.cv-pe-2025-2026.air-62-9-kwh-rwd-125-kw.crossover-suv.my2026.bev",
                    "kia.ev6.cv-pe-2025-2026.earth-63-0-kwh-rwd-125-kw.crossover-suv.my2026.bev",
                    "kia.ev6.cv-pe-2025-2026.air-84-0-kwh-rwd-168-kw.crossover-suv.my2026.bev",
                    "kia.ev6.cv-pe-2025-2026.gt-line-84-0-kwh-rwd-168-kw.crossover-suv.my2026.bev",
                    "kia.ev6.cv-pe-2025-2026.air-84-0-kwh-awd-239-kw.crossover-suv.my2026.bev",
                    "kia.ev6.cv-pe-2025-2026.gt-line-84-0-kwh-awd-239-kw.crossover-suv.my2026.bev",
                    "kia.ev6.cv-pe-2025-2026.gt-84-0-kwh-awd-448-kw.crossover-suv.my2026.bev",
                ],
                "field": "electric_continuous_power_kw",
                "detail": "Kia EV6 (Stand 08.06.2026) and EV6 GT (Stand 08.06.2026) DE Preislisten publish only Leistung max (125/168/239/448 kW), no Dauerleistung/30-min value. electric_continuous_power_kw stays NULL; NEXUS-329 42 kW secondary candidate remains excluded. GVW table covers 63 RWD 2405 / 84 RWD 2495 / 84 AWD 2600 (corroborates R-INT-016); GT GVW 2660 from the separate GT PDF.",
            },
            {
                "id": "R17-SKODA-BATTERY-JS",
                "type": "JS_GATED_FETCH",
                "source_url": SKODA_ENYAQ_TD,
                "missing_reason": "js_gated_technical_data",
                "affected_config_ids": [
                    "skoda.enyaq.85-suv.bev",
                    "skoda.enyaq.85-selection-suv.bev",
                    "skoda.enyaq.85x-suv.bev",
                    "skoda.enyaq.85x-selection-suv.bev",
                    "skoda.enyaq.coup-85.bev",
                    "skoda.enyaq.85x-sportline.bev",
                    "skoda.elroq.85x.bev",
                    "skoda.elroq.rs.bev",
                ],
                "field": "battery_usable_kwh / electric_continuous_power_kw",
                "detail": f"Skoda DE Preislisten (Stand 15.10.2026) carry no battery netto/30-min/weight tables; {SKODA_ENYAQ_TD}, {SKODA_ELROQ_TD} and {SKODA_ENYAQ_KATALOG} are JS-gated shells. battery_usable_kwh / electric_continuous_power_kw stay NULL for the listed configs (Elroq 85 already has 77 kWh usable from prior verified packets).",
            },
            {
                "id": "R17-HYUNDAI-KONA-TRIM-MISMATCH",
                "type": "TRIM_MISMATCH_HELD",
                "source_url": HYUNDAI_KONA_PL,
                "missing_reason": "de_lineup_does_not_exact_match_at_trim_configs",
                "affected_config_ids": [
                    "hyundai.kona.kona-ii-sx2-my26.elektro-go-64-8-kwh-150-kw-204-ps-k6eg2.unknown",
                    "hyundai.kona.kona-ii-sx2-my26.elektro-prestige-line-64-8-kwh-150-kw-204-ps-k6ep2.unknown",
                    "hyundai.kona.kona-ii-sx2-my26.elektro-smart-line-48-6-kwh-99-kw-135-ps-k6es1.unknown",
                ],
                "field": "de_eur_price",
                "detail": "Hyundai KONA Elektro DE Preisliste fetched cleanly (hyundai.de TLS leaf-cert failure; hyundai.com serves the PDF): 49 kWh 99 kW Select 38,340 / Trend 40,840; 65 kWh 150 kW Select 41,340 / Trend 43,840 / N Line 45,340 / Prime 47,440 / N Line X 48,940. Existing PUBLIC_ONLY Kona configs are AT-lineup trims (48.6/64.8 kWh Smart Line/Go/Prestige Line) -> no exact-tier DE binding; ladder staged only.",
            },
            {
                "id": "R17-SKODA-EXTRA-TRIMS",
                "type": "EXTRA_TRIMS_STAGED",
                "source_url": SKODA_ENYAQ_PL,
                "missing_reason": "no_public_only_config_target",
                "affected_config_ids": [],
                "field": None,
                "detail": "Skoda DE ladders staged beyond promoted targets: Enyaq 60 Essence 43,490 / Selection 46,290 / Sportline 49,770; Enyaq 85 Sportline 54,470; Enyaq RS 59,440; Coupe 60 Selection 48,990 / Sportline 52,470; Coupe 85 Sportline 57,170; Coupe 85x Selection 56,490 / Sportline 59,970; Coupe RS 62,140; Elroq 60 Essence 37,890 / Selection 42,390 / Sportline 45,940; Elroq 85 Sportline 50,440; Elroq 85x Sportline 52,740; Elroq RS 55,240 (all Stand 15.10.2026).",
            },
            {
                "id": "R17-AT-BOUNDARY-CARRYFORWARD",
                "type": "AT_EIGENGEWICHT_AND_GVW_HELD",
                "source_url": None,
                "missing_reason": "statutory_document_not_public",
                "affected_config_ids": [
                    "volkswagen.id-3.id-3-neo-trend.rwd.bev",
                    "tesla.model-3.highland.standard-rwd.my2023.bev",
                    "skoda.enyaq.facelift-2025.85.rwd.suv.my2025.bev",
                    "tesla.model-y.juniper.long-range-rwd.bev",
                    "tesla.model-y.juniper.standard-rwd.bev",
                ],
                "field": "at_own_weight_kg / gross_vehicle_weight_kg",
                "detail": "R-INT-016 Priority 1 AT boundary unchanged: ID.3 Neo Trend / Model 3 Standard RWD / Enyaq 85 AT Eigengewicht and Model Y Juniper LR/Standard RWD AT GVW remain NULL pending CoC/Typenschein/ZB1. Zero -75 kg subtraction; zero secondary substitution.",
            },
            {
                "id": "R17-BMW-MODEL-PAGES-404",
                "type": "FETCH_NOTE",
                "source_url": BMW_PL,
                "missing_reason": "resolved_via_official_preisliste_pdf",
                "affected_config_ids": ["bmw.ix1.u11.edrive20.bev", "bmw.ix1.u11.xdrive30.bev"],
                "field": None,
                "detail": "bmw.de model pages (neufahrzeuge/ix1.html, neufahrzeuge/x1.html, neufahrzeuge/bmw-ix1.html) returned 404; R-INT-016 JS-gate hold resolved via the official BMW X1/iX1 Preisliste PDF (November 2026). UVP + 30-min power + battery net promoted.",
            },
        ]
    )

    # ------------------------------------------------------------------
    # Digest assembly
    # ------------------------------------------------------------------
    de_gvw_promoted = sum(1 for e in enrichments if "P2_DE_GVW_PROMOTED" in e.get("flags", []))
    de_uvp_promoted = sum(1 for e in enrichments if "DE_UVP_PROMOTED" in e.get("flags", []))
    at_uvp_promoted = sum(1 for e in enrichments if "AT_UVP_PROMOTED" in e.get("flags", []))
    hygiene_fills = sum(len(e.get("specs_fill") or {}) for e in enrichments)
    oem_rows_evaluated = 4 + len(ford_rows) + 7 + 1 + 2 + 13 + 9 + 12 + 2 + 7  # Fiat/Ford/EV3/EV6GT/MG/Enyaq/Elroq/Citroen/BMW/Kona ladder rows read

    # Guard: report any specs_fill target whose field is already populated (integrator keeps existing).
    already_populated: list[dict[str, Any]] = []
    for e in enrichments:
        cfg = by_id.get(e["target_config_id"])
        if not cfg:
            continue
        for k, v in (e.get("specs_fill") or {}).items():
            cur = (cfg.get("specs") or {}).get(k)
            if cur is not None and abs(float(cur) - float(v)) > 0.05:
                already_populated.append({"config_id": e["target_config_id"], "field": k, "existing": cur, "fetched": v})

    digest = {
        "schema_version": "carautopsy.r_int_017_digest.v1",
        "work_order": "ROSETTA R-INT-017 Database Gap-Fill & Public OEM Quick Wins",
        "independent_of_submitter": True,
        "independent_audit_sources": [
            f"Fiat AT Preisliste 2026-12-01 ({FIAT_AT_PL})",
            f"Ford DE Preisliste DE20261120 MY2027.75 ({FORD_DE_PL})",
            f"Kia EV3 DE Preisliste Stand 01.10.2026 ({KIA_EV3_PL})",
            f"Kia EV6 GT DE Preisliste Stand 08.06.2026 ({KIA_EV6_GT_PL})",
            f"MG IM5 DE Preise/Ausstattung Stand Juli 2026 ({MG_IM5_PL})",
            f"Skoda Enyaq/Elroq DE Preislisten Stand 15.10.2026 ({SKODA_ENYAQ_PL}, {SKODA_ELROQ_PL})",
            f"Citroen e-C5 Aircross DE Preisliste Stand 06.10.2026 V2 ({CITROEN_PL})",
            f"BMW X1/iX1 DE Preisliste November 2026 Ausgabe 1 30.09.2026 ({BMW_PL})",
            f"Hyundai KONA Elektro DE Preisliste ({HYUNDAI_KONA_PL})",
        ],
        "summary": {
            "oem_rows_evaluated": oem_rows_evaluated,
            "enrichments_emitted": len(enrichments),
            "new_records_emitted": len(records),
            "de_gvw_promoted": de_gvw_promoted,
            "de_uvp_promoted": de_uvp_promoted,
            "at_uvp_promoted": at_uvp_promoted,
            "specs_hygiene_fills": hygiene_fills,
            "p1_at_fields_promoted": 0,
            "staged_items_count": len(staged_items),
            "hygiene_audit": hygiene,
            "specs_fill_already_populated_conflicts": already_populated,
        },
        "enrichments": enrichments,
        "records": records,
        "market_status_exceptions": [],
    }

    staged_doc = {
        "schema_version": "carautopsy.r_int_017_staged_observations.v1",
        "work_order": "R-INT-017",
        "market_status_exceptions": [],
        "staged_items": staged_items,
    }

    md_lines = [
        "# OPERATION ROSETTA R-INT-017 — Database Gap-Fill & Public OEM Quick Wins",
        "",
        f"- **Inputs**: live official OEM AT/DE fetches (2026-12-08), `{oem_rows_evaluated}` ladder/spec rows evaluated; zero pre-audit bundles, zero OWNER_INTERNAL/EUROTAX_RESTRICTED/LOCAL_ONLY/#316 payloads.",
        f"- **Enrichments**: `{len(enrichments)}` target patches (`{de_gvw_promoted}` DE GVW + `{de_uvp_promoted}` DE UVP + `{at_uvp_promoted}` AT UVP promotions; `{hygiene_fills}` spec hygiene fills).",
        f"- **New records**: `{len(records)}` Ford Explorer EV DE MY2027.75 ladder rows (DE20261120, gueltig ab 20.11.2026).",
        "- **DE GVW promotions**: MG IM5 Premium 2,640 / Premium AWD 2,730 kg (Stand Juli 2026); Kia EV6 GT 2,660 kg (Stand 08.06.2026); Kia EV3 58.3 FWD 2,270 / 81.4 FWD 2,355 kg (Stand 01.10.2026).",
        "- **DE UVP promotions**: Skoda Enyaq 85/85x Selection 50,990/53,790, Coupe 85 53,690, 85x Sportline 57,270; Elroq 85/85x 46,890/49,190 (Stand 15.10.2026); Citroen e-C5 210 YOU 42,590 / 230 PLUS 49,690 (Stand 06.10.2026); BMW iX1 eDrive20 49,400 / xDrive30 56,600 (Nov 2026); Kia EV3 36,190/38,490/41,590.",
        "- **AT UVP promotions**: Fiat 600e Pop 33,400 / Icon 34,900 (official AT Preisliste 2026-12-01, inkl. NoVA + 20% MwSt); battery 54/51 kWh + 115 kW peak filled.",
        "- **Hygiene fills**: BMW iX1 30-min 68/110 kW + battery net 65.2/65.0 kWh; Citroen e-C5 battery 73(78)/97(104) kWh; Fiat 600e battery 51(54) kWh; Kia EV3 battery/peak exact-tier.",
        f"- **Hygiene audit**: `{hygiene['configs_scanned_with_missing_hygiene_keys']}` configs scanned with missing keys; `{len(hygiene['direct_primary_exact_field_attestations'])}` direct exact-field primary attestations eligible; battery_unspecified / secondary-candidate / cross-edition assertions held (see digest).",
        "- **Hard boundaries**: Fiat 600e AT GVW NULL (PDF omits GVW); Ford DE GVW/consumption NULL (no weights, WLTP ranges only, zero averaging); EV6 Dauerleistung NULL (42 kW secondary excluded); Skoda battery/30-min NULL (JS-gated); Hyundai Kona DE ladder staged (AT-trim mismatch); R-INT-016 AT P1 boundary unchanged; zero -75 kg subtraction; zero promo/bonus UVP.",
        "",
        "## Staged / blocked fetches (exact URLs)",
        "",
    ]
    for s in staged_items:
        md_lines.append(f"- **{s['id']}** ({s['type']}): {s['detail']}")
        if s.get("source_url"):
            md_lines.append(f"  - source_url: {s['source_url']}")
        md_lines.append(f"  - missing_reason: {s['missing_reason']}")
    md_lines.append("")

    return digest, staged_doc, "\n".join(md_lines) + "\n"


def _build_field_delta(enrichments: list[dict[str, Any]], by_id: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Build deterministic per-observation reconciliation ledger for 6 DE GVW, 15 DE UVP, and 2 AT UVP."""
    edition_meta = {
        FIAT_AT_PL: ("Fiat AT Preisliste 2026-12-01", "Preisliste_Fiat_600_2026-12-01.pdf (Stand 2026-12-01) -> Motoren & Listenpreise table"),
        KIA_EV3_PL: ("Kia EV3 DE Preisliste Stand 01.10.2026", "Kia-Germany-EV3-Preisliste.pdf (Stand 01.10.2026) -> Ausstattungslinien UVP & Technische Daten Gewichte"),
        KIA_EV6_GT_PL: ("Kia EV6 GT DE Preisliste Stand 08.06.2026", "Kia-Germany-EV6-GT-Pricelist.pdf (Stand 08.06.2026) -> Technische Daten Gewichte"),
        MG_IM5_PL: ("MG IM5 DE Preise/Ausstattung Stand Juli 2026", "260819_MG_IM5_Preise_Ausstattung_DE_DS.pdf (Stand Juli 2026) -> Technische Daten Gewichte"),
        SKODA_ENYAQ_PL: ("Skoda Enyaq DE Preisliste Stand 15.10.2026", "Skoda Enyaq DE Preisliste (Stand 15.10.2026) -> Unverbindliche Preisempfehlung table"),
        SKODA_ELROQ_PL: ("Skoda Elroq DE Preisliste Stand 15.10.2026", "Skoda Elroq DE Preisliste (Stand 15.10.2026) -> Unverbindliche Preisempfehlung table"),
        CITROEN_PL: ("Citroen e-C5 Aircross DE Preisliste Stand 06.10.2026 V2", "Preisliste_C5_Aircross_06-10-2026-V2.pdf (Stand 06.10.2026 V2) -> Preise & Versionen table"),
        BMW_PL: ("BMW X1/iX1 DE Preisliste November 2026 (Ausgabe 1, 30.09.2026)", "preisliste-bmwx1-003.pdf (November 2026, Ausgabe 1 30.09.2026) -> Modelle & Preise iX1 table"),
    }
    pinned_gvw_locators = {
        "kia.ev3.58-3-kwh-air.bev": "Kia-Germany-EV3-Preisliste.pdf (Stand 01.10.2026) -> Section: Technische Daten / Gewichte -> Column: 58,3 kWh Standard Range (150 kW) FWD [Air] -> Row: Zulaessiges Gesamtgewicht (kg) = 2.270",
        "kia.ev3.58-3-kwh-earth.bev": "Kia-Germany-EV3-Preisliste.pdf (Stand 01.10.2026) -> Section: Technische Daten / Gewichte -> Column: 58,3 kWh Standard Range (150 kW) FWD [Earth] -> Row: Zulaessiges Gesamtgewicht (kg) = 2.270",
        "kia.ev3.81-4-kwh-air.bev": "Kia-Germany-EV3-Preisliste.pdf (Stand 01.10.2026) -> Section: Technische Daten / Gewichte -> Column: 81,4 kWh Long Range (150 kW) FWD [Air] -> Row: Zulaessiges Gesamtgewicht (kg) = 2.355",
        "kia.ev6.cv-pe-2025-2026.gt-84-0-kwh-awd-448-kw.crossover-suv.my2026.bev": "Kia-Germany-EV6-GT-Pricelist.pdf (Stand 08.06.2026) -> Section: Technische Daten / Gewichte -> Column: EV6 GT AWD 84,0 kWh (448 kW) -> Row: Zulaessiges Gesamtgewicht (kg) = 2.660",
        "mg.im5.100-kwh-premium.rwd.bev": "260819_MG_IM5_Preise_Ausstattung_DE_DS.pdf (Stand Juli 2026) -> Section: Technische Daten / Gewichte -> Column: IM5 100 kWh Performance RWD -> Row: Zulaessiges Gesamtgewicht (kg) = 2.640",
        "mg.im5.100-kwh-premium-awd.bev": "260819_MG_IM5_Preise_Ausstattung_DE_DS.pdf (Stand Juli 2026) -> Section: Technische Daten / Gewichte -> Column: IM5 100 kWh Performance AWD -> Row: Zulaessiges Gesamtgewicht (kg) = 2.730",
    }
    de_gvw_rows: list[dict[str, Any]] = []
    de_uvp_rows: list[dict[str, Any]] = []
    at_uvp_rows: list[dict[str, Any]] = []

    for e in enrichments:
        cid = e["target_config_id"]
        cfg = by_id.get(cid) or {}
        my = cfg.get("model_year")
        id_binding = "EXACT_MODEL_YEAR_BOUND" if my is not None else "EXACT_VARIANT_TRIM_BOUND_MODEL_YEAR_UNSPECIFIED"
        flags = e.get("flags") or []
        mos = e.get("market_observations") or []

        if "P2_DE_GVW_PROMOTED" in flags:
            gvw = (e.get("specs_fill") or {}).get("gross_vehicle_weight_kg")
            url = (mos[0].get("source_url") if mos else None) or (
                MG_IM5_PL if cid.startswith("mg.im5") else KIA_EV6_GT_PL
            )
            doc_ed, loc = edition_meta[url]
            de_gvw_rows.append({
                "config_id": cid,
                "market": "DE",
                "model_year": my,
                "identity_binding_status": id_binding,
                "field": "gross_vehicle_weight_kg",
                "value": gvw,
                "unit": "kg",
                "price_basis": None,
                "source_url": url,
                "document_edition": doc_ed,
                "source_locator": pinned_gvw_locators.get(cid, loc),
                "evidence_status": "PROMOTED_PUBLIC_ONLY",
            })

        if "DE_UVP_PROMOTED" in flags:
            mo = next((m for m in mos if m.get("market") == "DE"), {})
            url = mo.get("source_url")
            doc_ed, loc = edition_meta[url]
            de_uvp_rows.append({
                "config_id": cid,
                "market": "DE",
                "model_year": my,
                "identity_binding_status": id_binding,
                "field": "market_observations.de_eur_price",
                "value": mo.get("price_value"),
                "unit": "EUR",
                "price_basis": mo.get("price_basis"),
                "source_url": url,
                "document_edition": doc_ed,
                "source_locator": f"{loc} -> Row/Trim [{cid}] -> Column: UVP brutto EUR ({mo.get('price_basis_note') or ''})",
                "evidence_status": "PROMOTED_PUBLIC_ONLY",
            })

        if "AT_UVP_PROMOTED" in flags:
            mo = next((m for m in mos if m.get("market") == "AT"), {})
            url = mo.get("source_url")
            doc_ed, loc = edition_meta[url]
            at_uvp_rows.append({
                "config_id": cid,
                "market": "AT",
                "model_year": my,
                "identity_binding_status": id_binding,
                "field": "market_observations.at_eur_price",
                "value": mo.get("price_value"),
                "unit": "EUR",
                "price_basis": mo.get("price_basis"),
                "source_url": url,
                "document_edition": doc_ed,
                "source_locator": f"{loc} -> Row/Trim [{cid}] -> Column: Listenpreis brutto EUR ({mo.get('price_basis_note') or ''})",
                "evidence_status": "PROMOTED_PUBLIC_ONLY",
            })

    return {
        "schema_version": "carautopsy.r_int_017_field_delta.v1",
        "work_order": "ROSETTA R-INT-017 + OPERATION FIREWALL P1 Reconciliation",
        "superseded_audit_receipts": [
            {"commit": "24098d1", "status": "STALE_SUPERSEDED", "reason": "Pre-rebase R-INT-017 head; summary grouped SKUs without machine-readable field-level delta"},
            {"commit": "bc8acc1", "status": "STALE_SUPERSEDED", "reason": "Merged as 68fe3db prior to P0 scenario publication firewall and P1 field-level reconciliation"},
            {"commit": "c316c69", "status": "STALE_SUPERSEDED", "reason": "Reworked under OPERATION FINANCIAL FRONTLINE Mission 1 (F01 per-field provenance, F02 process-boundary owner isolation, F03 pinned identity/row locators)"},
        ],
        "readiness_semantics_note": "Statutory input readiness (59 -> 75 PUBLIC_ONLY configs) measures mandatory tax/classification field availability only and MUST NOT be interpreted as complete financial ownership TCO readiness (vehicle purchase price, depreciation, and financing excluded).",
        "counts": {
            "de_gvw": len(de_gvw_rows),
            "de_uvp": len(de_uvp_rows),
            "at_uvp": len(at_uvp_rows),
            "total_reconciled_observations": len(de_gvw_rows) + len(de_uvp_rows) + len(at_uvp_rows),
        },
        "de_gvw_observations": de_gvw_rows,
        "de_uvp_observations": de_uvp_rows,
        "at_uvp_observations": at_uvp_rows,
    }


def main() -> int:
    inv = json.loads(INV_PATH.read_text(encoding="utf-8"))
    by_id = {c["config_id"]: c for c in inv["configurations"]}
    digest, staged_doc, _ = build_digest()
    field_delta = _build_field_delta(digest["enrichments"], by_id)

    md_lines = [
        "# OPERATION ROSETTA R-INT-017 — Reconciled Gap-Fill Audit & Field-Level Delta",
        "",
        "> **Audit Notice:** Previous PR #330 audit receipts against `24098d1` and `bc8acc1` are **STALE / SUPERSEDED** by this OPERATION FIREWALL exact-head reconciliation.",
        "> **Readiness Semantics:** Statutory input readiness (`59 -> 75` PUBLIC_ONLY configs) measures statutory operating/tax input availability only — it is **NOT** complete financial ownership TCO readiness.",
        "",
        f"- **Enrichments**: `{len(digest['enrichments'])}` target patches (`{digest['summary']['de_gvw_promoted']}` DE GVW + `{digest['summary']['de_uvp_promoted']}` DE UVP + `{digest['summary']['at_uvp_promoted']}` AT UVP; `{digest['summary']['specs_hygiene_fills']}` spec hygiene fills).",
        f"- **New records**: `{len(digest['records'])}` Ford Explorer EV DE MY2027.75 ladder records (DE20261120, gueltig ab 20.11.2026).",
        "- **Machine-readable field delta**: `data/inventory/rosetta_r_int_017_field_delta.json` (`6` DE GVW + `15` DE UVP + `2` AT UVP = `23` individual observations).",
        "- **Hard boundaries**: Fiat 600e AT GVW NULL; Ford DE GVW/consumption NULL (no averaging, C8 no cross-edition binding); EV6 Dauerleistung NULL (42 kW secondary excluded); Skoda battery/30-min NULL (JS-gated); Hyundai Kona DE ladder staged (AT-trim mismatch); R-INT-016 AT P1 boundary unchanged; zero -75 kg subtraction; zero promo/bonus UVP.",
        "",
        "## Individual DE GVW Promotions (6 / 6)",
        "",
        "| # | Config ID | Model Year | GVW (kg) | Document Edition |",
        "|---:|---|---:|---:|---|",
    ]
    for idx, r in enumerate(field_delta["de_gvw_observations"], 1):
        md_lines.append(f"| {idx} | `{r['config_id']}` | {r['model_year']} | {int(r['value'])} | {r['document_edition']} |")
    md_lines.extend([
        "",
        "## Individual DE UVP Promotions (15 / 15)",
        "",
        "| # | Config ID | Model Year | DE UVP (EUR) | Price Basis | Document Edition |",
        "|---:|---|---:|---:|---|---|",
    ])
    for idx, r in enumerate(field_delta["de_uvp_observations"], 1):
        md_lines.append(f"| {idx} | `{r['config_id']}` | {r['model_year']} | {int(r['value']):,} | `{r['price_basis']}` | {r['document_edition']} |")
    md_lines.extend([
        "",
        "## Individual AT UVP Promotions (2 / 2)",
        "",
        "| # | Config ID | Model Year | AT UVP (EUR) | Price Basis | Document Edition |",
        "|---:|---|---:|---:|---|---|",
    ])
    for idx, r in enumerate(field_delta["at_uvp_observations"], 1):
        md_lines.append(f"| {idx} | `{r['config_id']}` | {r['model_year']} | {int(r['value']):,} | `{r['price_basis']}` | {r['document_edition']} |")
    md_lines.extend(["", "## Staged / blocked fetches (exact URLs)", ""])
    for s in staged_doc["staged_items"]:
        md_lines.append(f"- **{s['id']}** ({s['type']}): {s['detail']}")
        if s.get("source_url"):
            md_lines.append(f"  - source_url: {s['source_url']}")
        md_lines.append(f"  - missing_reason: {s['missing_reason']}")
    md_lines.append("")

    OUT_DIGEST_PATH.write_text(json.dumps(digest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    OUT_STAGED_PATH.write_text(json.dumps(staged_doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    OUT_FIELD_DELTA_PATH.write_text(json.dumps(field_delta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    OUT_AUDIT_MD_PATH.write_text("\n".join(md_lines), encoding="utf-8", newline="\n")
    s = digest["summary"]
    print(
        f"audit_and_digest_r_int_017: rows={s['oem_rows_evaluated']} enrichments={s['enrichments_emitted']} "
        f"records={s['new_records_emitted']} de_gvw={s['de_gvw_promoted']} de_uvp={s['de_uvp_promoted']} "
        f"at_uvp={s['at_uvp_promoted']} hygiene_fills={s['specs_hygiene_fills']} staged={s['staged_items_count']} "
        f"field_delta={field_delta['counts']['total_reconciled_observations']}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
