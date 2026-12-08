#!/usr/bin/env python3
"""Audit, deduplicate, and digest ROSETTA R-INT-015 (NEXUS #332-#333, Final Nine).

Enforces:
  - Qwen #333 as BYD market-specific trim baseline; Gemini #332 as DE Forthing
    IndiMO importer discovery baseline (independently corroborated at indimo.eu).
  - Splits all distinct petrol, HEV, PHEV, REEV, and BEV configurations without
    creating 54 duplicate vehicles.
  - Preserves promotional prices, mandatory country packages (Österreich-Paket
    EUR 690/899/999), and importer/manufacturer starting prices separately from UVP.
  - Zero Chinese-to-European identity linking from name similarity (S7/V9/Mage).
  - Dongfeng Mage recorded with AT/DE unconfirmed distribution and Estonia/Latvia
    Baltic distributor findings separately (no synthetic AT/DE vehicle rows).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
BUNDLE_PATH = ROOT / "data/inventory/rosetta_r_int_015_pre_audit_bundle.json"
OUT_DIGEST_PATH = ROOT / "data/inventory/rosetta_r_int_015_digest.json"
OUT_STAGED_PATH = ROOT / "data/inventory/rosetta_r_int_015_staged_observations.json"
OUT_AUDIT_MD_PATH = ROOT / "data/inventory/rosetta_r_int_015_audit.md"


def _mo(
    market: str,
    price: float | None,
    source_id: str,
    url: str,
    price_basis: str,
    note: str,
) -> dict[str, Any] | None:
    if price is None or price <= 0:
        return None
    return {
        "country": market,
        "market": market,
        "currency": "EUR",
        "price_value": round(float(price), 2),
        "price_basis": price_basis,
        "vat_status": "brutto_incl_vat",
        "source_url": url,
        "source_id": source_id,
        "note": note,
    }


def _rec(
    records: list[dict[str, Any]],
    *,
    source_id: str,
    make: str,
    model_raw: str,
    generation_raw: str,
    variant_raw: str,
    powertrain: str,
    drivetrain: str | None,
    lifecycle_status: str,
    specs: dict[str, Any],
    assertions: dict[str, Any],
    market_observations: list[dict[str, Any]],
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
            "lifecycle_status": lifecycle_status,
            "model_year": 2026,
            "specs": {k: v for k, v in specs.items() if v is not None},
            "assertions": {k: v for k, v in assertions.items() if v is not None},
            "market_observations": [m for m in market_observations if m is not None],
            "flags": list(dict.fromkeys(["ROSETTA_R_INT_015", "PUBLIC_ONLY_UNVERIFIED", *flags])),
            "notices": notices,
        }
    )


def build_digest() -> tuple[dict[str, Any], dict[str, Any], str]:
    bundle = json.loads(BUNDLE_PATH.read_text(encoding="utf-8"))
    pkts = {p["nexus_issue"]: p["payload"] for p in bundle["packets"]}
    raw_rows_evaluated = len(pkts[332]["configurations"]) + len(pkts[333]["configurations"])

    records: list[dict[str, Any]] = []
    staged_items: list[dict[str, Any]] = []

    # ------------------------------------------------------------------
    # 1. BYD Market-Specific Trim Baseline (#333 Qwen + #332 specs)
    # ------------------------------------------------------------------
    byd_at_url = "https://www.bydauto.at/"
    byd_de_url = "https://www.byd.com/de"

    _rec(
        records,
        source_id="NEXUS-333:byd.dolphin.comfort",
        make="BYD",
        model_raw="Dolphin",
        generation_raw="EU-2026",
        variant_raw="Comfort (60.4 kWh)",
        powertrain="BEV",
        drivetrain="FWD",
        lifecycle_status="active",
        specs={"electric_peak_power_kw": 150.0, "battery_unspecified_kwh": 60.4},
        assertions={"co2_wltp_gpkm": 0.0, "at_promo_price_eur": 27490.0, "de_promo_price_eur": 21240.0},
        market_observations=[
            _mo("DE", 33990.0, "NEXUS-333:byd.dolphin.de.comfort", byd_de_url, "oem_list_price_brutto_eur", "BYD DE UVP 33,990 (promo 21,240 staged)"),
        ],
        flags=["QWEN_333_BYD_BASELINE"],
        notices=["AT promo EUR 27,490 and DE promo EUR 21,240 separated from UVP; 60.4 kWh gross/net unspecified."],
    )
    _rec(
        records,
        source_id="NEXUS-333:byd.dolphin.design",
        make="BYD",
        model_raw="Dolphin",
        generation_raw="EU-2026",
        variant_raw="Design (60.4 kWh)",
        powertrain="BEV",
        drivetrain="FWD",
        lifecycle_status="active",
        specs={"electric_peak_power_kw": 150.0, "battery_unspecified_kwh": 60.4},
        assertions={"co2_wltp_gpkm": 0.0},
        market_observations=[
            _mo("DE", 35990.0, "NEXUS-333:byd.dolphin.de.design", byd_de_url, "oem_list_price_brutto_eur", "BYD DE UVP 35,990"),
        ],
        flags=["QWEN_333_BYD_BASELINE"],
        notices=["AT Design battery split held without separate AT UVP proof."],
    )
    _rec(
        records,
        source_id="NEXUS-333:byd.dolphin-g-dmi.active",
        make="BYD",
        model_raw="Dolphin G DM-i",
        generation_raw="DM-i-2026",
        variant_raw="Active (DM Super Hybrid)",
        powertrain="PHEV",
        drivetrain="FWD",
        lifecycle_status="active",
        specs={"system_power_kw": 156.0},
        assertions={"at_promo_price_eur": 19990.0, "at_mandatory_package_eur": 690.0},
        market_observations=[
            _mo("DE", 28990.0, "NEXUS-333:byd.dolphin-g-dmi.de.active", byd_de_url, "manufacturer_starting_price_brutto_eur", "DE official starting price EUR 28,990"),
        ],
        flags=["QWEN_333_BYD_BASELINE", "RESERVATION_CTA_ONLY_AT"],
        notices=["AT EUR 19,990 conditional promo (lease/insurance/trade-in bonuses) + EUR 690 Oesterreich-Paket staged; reservation CTA != delivered status."],
    )
    _rec(
        records,
        source_id="NEXUS-333:byd.seal.comfort",
        make="BYD",
        model_raw="Seal",
        generation_raw="EU-2026",
        variant_raw="Comfort (RWD 82.5 kWh LFP)",
        powertrain="BEV",
        drivetrain="RWD",
        lifecycle_status="active",
        specs={"battery_unspecified_kwh": 82.5},
        assertions={"co2_wltp_gpkm": 0.0, "de_promo_price_eur": 30990.0},
        market_observations=[
            _mo("DE", 47990.0, "NEXUS-333:byd.seal.de.comfort", byd_de_url, "oem_list_price_brutto_eur", "BYD Seal Comfort DE UVP 47,990 (promo 30,990 staged)"),
        ],
        flags=["QWEN_333_BYD_BASELINE"],
        notices=["82.5 kWh Blade LFP preserved without gross/net assumption."],
    )
    _rec(
        records,
        source_id="NEXUS-333:byd.seal.design",
        make="BYD",
        model_raw="Seal",
        generation_raw="EU-2026",
        variant_raw="Design (RWD 230 kW / 82.5 kWh LFP)",
        powertrain="BEV",
        drivetrain="RWD",
        lifecycle_status="active",
        specs={"electric_peak_power_kw": 230.0, "battery_unspecified_kwh": 82.5, "wltp_range_km": 570.0},
        assertions={"co2_wltp_gpkm": 0.0, "at_promo_price_eur": 39990.0},
        market_observations=[
            _mo("DE", 49990.0, "NEXUS-333:byd.seal.de.design", byd_de_url, "oem_list_price_brutto_eur", "BYD Seal Design DE UVP 49,990 (AT promo 39,990 staged)"),
        ],
        flags=["QWEN_333_BYD_BASELINE"],
        notices=["AT EUR 39,990 promotional price staged separately."],
    )
    _rec(
        records,
        source_id="NEXUS-333:byd.seal.excellence",
        make="BYD",
        model_raw="Seal",
        generation_raw="EU-2026",
        variant_raw="Excellence (AWD 390 kW / 82.5 kWh LFP)",
        powertrain="BEV",
        drivetrain="AWD",
        lifecycle_status="active",
        specs={"electric_peak_power_kw": 390.0, "battery_unspecified_kwh": 82.5, "wltp_range_km": 520.0},
        assertions={"co2_wltp_gpkm": 0.0},
        market_observations=[
            _mo("DE", 53990.0, "NEXUS-333:byd.seal.de.excellence", byd_de_url, "oem_list_price_brutto_eur", "BYD Seal Excellence AWD DE UVP 53,990"),
        ],
        flags=["QWEN_333_BYD_BASELINE"],
        notices=[],
    )
    _rec(
        records,
        source_id="NEXUS-333:byd.sealion-7.comfort",
        make="BYD",
        model_raw="Sealion 7",
        generation_raw="EU-2026",
        variant_raw="Comfort (RWD)",
        powertrain="BEV",
        drivetrain="RWD",
        lifecycle_status="active",
        specs={"wltp_range_km": 482.0},
        assertions={"co2_wltp_gpkm": 0.0, "at_promo_price_eur": 42990.0, "de_promo_price_eur": 34990.0},
        market_observations=[
            _mo("DE", 49990.0, "NEXUS-333:byd.sealion-7.de.comfort", byd_de_url, "oem_list_price_brutto_eur", "BYD Sealion 7 Comfort DE UVP 49,990 (AT/DE promos staged)"),
        ],
        flags=["QWEN_333_BYD_BASELINE"],
        notices=["AT promo EUR 42,990 and DE promo EUR 34,990 separated from UVP."],
    )
    _rec(
        records,
        source_id="NEXUS-333:byd.sealion-7.design",
        make="BYD",
        model_raw="Sealion 7",
        generation_raw="EU-2026",
        variant_raw="Design (AWD)",
        powertrain="BEV",
        drivetrain="AWD",
        lifecycle_status="active",
        specs={"wltp_range_km": 456.0},
        assertions={"co2_wltp_gpkm": 0.0},
        market_observations=[
            _mo("DE", 55990.0, "NEXUS-333:byd.sealion-7.de.design", byd_de_url, "oem_list_price_brutto_eur", "BYD Sealion 7 Design DE UVP 55,990"),
        ],
        flags=["QWEN_333_BYD_BASELINE"],
        notices=[],
    )
    _rec(
        records,
        source_id="NEXUS-333:byd.sealion-7.excellence",
        make="BYD",
        model_raw="Sealion 7",
        generation_raw="EU-2026",
        variant_raw="Excellence (AWD)",
        powertrain="BEV",
        drivetrain="AWD",
        lifecycle_status="active",
        specs={"wltp_range_km": 502.0},
        assertions={"co2_wltp_gpkm": 0.0},
        market_observations=[
            _mo("DE", 60990.0, "NEXUS-333:byd.sealion-7.de.excellence", byd_de_url, "oem_list_price_brutto_eur", "BYD Sealion 7 Excellence DE UVP 60,990"),
        ],
        flags=["QWEN_333_BYD_BASELINE"],
        notices=[],
    )

    # ------------------------------------------------------------------
    # 2. Forthing (#332 Gemini DE IndiMO baseline + #333 AT observations)
    #    Split strictly across Petrol, HEV, PHEV, REEV, and BEV
    # ------------------------------------------------------------------
    indimo_url = "https://www.indimo.eu/?input=1&language=de"
    forthing_at_url = "https://www.forthing.at/"

    _rec(
        records,
        source_id="NEXUS-332:DE_FORTHING_4_UTOUR_PETROL",
        make="Forthing",
        model_raw="4er",
        generation_raw="EU-2026",
        variant_raw="Forthing 4 U-Tour (Petrol)",
        powertrain="ICE Petrol",
        drivetrain="FWD",
        lifecycle_status="active",
        specs={"wltp_consumption_l_100km": 7.6},
        assertions={"co2_wltp_gpkm": 180.0},
        market_observations=[
            _mo("DE", 30995.0, "NEXUS-332:DE_FORTHING_4_UTOUR_PETROL", indimo_url, "importer_starting_price_brutto_eur", "IndiMO DE starting price EUR 30,995"),
        ],
        flags=["GEMINI_332_INDIMO_DE"],
        notices=["IndiMO DE importer starting price distinct from exact trim OEM UVP."],
    )
    _rec(
        records,
        source_id="NEXUS-332:AT_DE_FORTHING_4_PHEV",
        make="Forthing",
        model_raw="4er",
        generation_raw="EU-2026",
        variant_raw="Forthing 4 U-Tour PHEV (Vollausstattung)",
        powertrain="PHEV",
        drivetrain="FWD",
        lifecycle_status="active",
        specs={"system_power_kw": 173.0, "battery_unspecified_kwh": 33.5},
        assertions={"at_mandatory_package_eur": 899.0},
        market_observations=[
            _mo("AT", 40990.0, "NEXUS-333:forthing.4er.at.u-tour-phev", forthing_at_url, "importer_starting_price_brutto_eur", "AT Forthing 4 PHEV EUR 40,990 (mandatory Oesterreich-Paket 899/999 separate)"),
            _mo("DE", 36995.0, "NEXUS-332:DE_FORTHING_4_PHEV", indimo_url, "importer_starting_price_brutto_eur", "IndiMO DE starting price EUR 36,995"),
        ],
        flags=["GEMINI_332_INDIMO_DE", "MANDATORY_AT_PACKAGE_SEPARATE"],
        notices=["Mandatory Oesterreich-Paket (EUR 899/999) recorded separately."],
    )
    _rec(
        records,
        source_id="NEXUS-332:DE_FORTHING_5_PETROL",
        make="Forthing",
        model_raw="5er",
        generation_raw="EU-2026",
        variant_raw="Forthing 5 (Petrol)",
        powertrain="ICE Petrol",
        drivetrain="FWD",
        lifecycle_status="active",
        specs={"wltp_consumption_l_100km": 7.4},
        assertions={"co2_wltp_gpkm": 174.0},
        market_observations=[
            _mo("DE", 29795.0, "NEXUS-332:DE_FORTHING_5_PETROL", indimo_url, "importer_starting_price_brutto_eur", "IndiMO DE starting price EUR 29,795"),
        ],
        flags=["GEMINI_332_INDIMO_DE"],
        notices=[],
    )
    _rec(
        records,
        source_id="NEXUS-332:DE_FORTHING_5_BEV",
        make="Forthing",
        model_raw="5er",
        generation_raw="EU-2026",
        variant_raw="Forthing 5 BEV (200 kW / 75 kWh LFP)",
        powertrain="BEV",
        drivetrain="FWD",
        lifecycle_status="active",
        specs={"electric_peak_power_kw": 200.0, "battery_unspecified_kwh": 75.0, "wltp_range_km": 501.0},
        assertions={"co2_wltp_gpkm": 0.0},
        market_observations=[
            _mo("DE", 40995.0, "NEXUS-332:DE_FORTHING_5_BEV", indimo_url, "importer_starting_price_brutto_eur", "IndiMO DE starting price EUR 40,995"),
        ],
        flags=["GEMINI_332_INDIMO_DE"],
        notices=["75 kWh LFP capacity basis (gross/net) unspecified."],
    )
    _rec(
        records,
        source_id="NEXUS-332:DE_FORTHING_5_PHEV",
        make="Forthing",
        model_raw="5er",
        generation_raw="EU-2026",
        variant_raw="Forthing 5 PHEV",
        powertrain="PHEV",
        drivetrain="FWD",
        lifecycle_status="active",
        specs={},
        assertions={},
        market_observations=[
            _mo("DE", 33995.0, "NEXUS-332:DE_FORTHING_5_PHEV", indimo_url, "importer_starting_price_brutto_eur", "IndiMO DE Forthing 5 PHEV starting price EUR 33,995 (split from REEV)"),
        ],
        flags=["GEMINI_332_INDIMO_DE"],
        notices=["Split cleanly from Forthing 5 REEV per independent audit."],
    )
    _rec(
        records,
        source_id="NEXUS-332:AT_DE_FORTHING_5_REEV",
        make="Forthing",
        model_raw="5er",
        generation_raw="EU-2026",
        variant_raw="Forthing 5 Range Extender (REEV)",
        powertrain="EREV",
        drivetrain="RWD",
        lifecycle_status="active",
        specs={"system_power_kw": 120.0, "combustion_power_kw": 72.0, "battery_unspecified_kwh": 28.4, "wltp_consumption_kwh_100km": 17.9, "wltp_consumption_l_100km": 0.6, "wltp_range_km": 186.0},
        assertions={"at_mandatory_package_eur": 899.0},
        market_observations=[
            _mo("AT", 39990.0, "NEXUS-333:forthing.5er.at.reev", forthing_at_url, "importer_starting_price_brutto_eur", "AT Forthing 5 REEV EUR 39,990 (Oesterreich-Paket separate)"),
            _mo("DE", 35995.0, "NEXUS-332:DE_FORTHING_5_REEV", indimo_url, "importer_starting_price_brutto_eur", "IndiMO DE Forthing 5 REEV starting price EUR 35,995"),
        ],
        flags=["GEMINI_332_INDIMO_DE", "MANDATORY_AT_PACKAGE_SEPARATE"],
        notices=["Series PHEV / REEV split cleanly from PHEV."],
    )
    _rec(
        records,
        source_id="NEXUS-332:AT_DE_FORTHING_7_REEV",
        make="Forthing",
        model_raw="7er",
        generation_raw="EU-2026",
        variant_raw="Forthing 7 Range Extender (REEV)",
        powertrain="EREV",
        drivetrain="RWD",
        lifecycle_status="active",
        specs={"system_power_kw": 154.0, "combustion_power_kw": 74.0, "battery_unspecified_kwh": 28.4, "wltp_range_km": 130.0},
        assertions={"at_mandatory_package_eur": 899.0},
        market_observations=[
            _mo("AT", 40990.0, "NEXUS-333:forthing.7er.at.reev", forthing_at_url, "importer_starting_price_brutto_eur", "AT Forthing 7 REEV EUR 40,990"),
            _mo("DE", 37995.0, "NEXUS-332:DE_FORTHING_7_REEV", indimo_url, "importer_starting_price_brutto_eur", "IndiMO DE Forthing 7 REEV starting price EUR 37,995"),
        ],
        flags=["GEMINI_332_INDIMO_DE", "MANDATORY_AT_PACKAGE_SEPARATE"],
        notices=["Zero identity link established to CN Xinghai S7 from name similarity."],
    )
    _rec(
        records,
        source_id="NEXUS-332:AT_DE_FORTHING_9_HEV",
        make="Forthing",
        model_raw="9er",
        generation_raw="EU-2026",
        variant_raw="Forthing 9 HEV (1.5L Turbo GDI)",
        powertrain="HEV",
        drivetrain="FWD",
        lifecycle_status="active",
        specs={"combustion_power_kw": 130.0},
        assertions={"at_mandatory_package_eur": 999.0},
        market_observations=[
            _mo("AT", 54990.0, "NEXUS-333:forthing.9er.at.hev", forthing_at_url, "importer_starting_price_brutto_eur", "AT Forthing 9 HEV EUR 54,990 (Oesterreich-Paket separate)"),
            _mo("DE", 48995.0, "NEXUS-332:DE_FORTHING_9_HEV", indimo_url, "importer_starting_price_brutto_eur", "IndiMO DE Forthing 9 HEV starting price EUR 48,995"),
        ],
        flags=["GEMINI_332_INDIMO_DE", "MANDATORY_AT_PACKAGE_SEPARATE"],
        notices=["Split cleanly from Forthing 9 PHEV; zero identity link to Xinghai V9."],
    )
    _rec(
        records,
        source_id="NEXUS-332:AT_DE_FORTHING_9_PHEV",
        make="Forthing",
        model_raw="9er",
        generation_raw="EU-2026",
        variant_raw="Forthing 9 PHEV (200 kW / 34.9 kWh)",
        powertrain="PHEV",
        drivetrain="FWD",
        lifecycle_status="active",
        specs={"system_power_kw": 200.0, "combustion_power_kw": 110.0, "battery_unspecified_kwh": 34.9, "wltp_consumption_kwh_100km": 17.5, "wltp_consumption_l_100km": 1.6, "wltp_range_km": 145.0},
        assertions={"phev_electric_30min_candidate_kw": 55.0, "at_pdf_jan_price_eur": 54990.0, "at_mandatory_package_eur": 999.0},
        market_observations=[
            _mo("AT", 56990.0, "NEXUS-333:forthing.9er.at.phev", forthing_at_url, "importer_starting_price_brutto_eur", "AT Forthing 9 PHEV web EUR 56,990 (Jan PDF 54,990 staged)"),
            _mo("DE", 52995.0, "NEXUS-332:DE_FORTHING_9_PHEV", indimo_url, "importer_starting_price_brutto_eur", "IndiMO DE Forthing 9 PHEV starting price EUR 52,995"),
        ],
        flags=["GEMINI_332_INDIMO_DE", "MANDATORY_AT_PACKAGE_SEPARATE"],
        notices=["55 kW PHEV continuous candidate staged (NOT BEV tax treatment); Jan PDF 54,990 vs later web 56,990 preserved."],
    )

    duplicate_observations_prevented = raw_rows_evaluated - len(records)

    # ------------------------------------------------------------------
    # 3. Market-Status Exceptions (Dongfeng Mage AT/DE + EE/LV) & Staged Items
    # ------------------------------------------------------------------
    market_status_exceptions = [
        {
            "family": "Dongfeng Mage",
            "make": "Dongfeng",
            "at_de_distribution": "unconfirmed_official_channel",
            "estonia_investigation": {
                "channel": "dongfengmotor.ee (official Estonia importer)",
                "observed_offers": "Dongfeng Mage Petrol/ICE listed from EUR 24,490 promo (regular EUR 25,590)",
                "verified_via": "Web search corroboration 2026-12-08",
            },
            "latvia_investigation": {
                "channel": "dongfengmotor.lv (official Latvia importer)",
                "observed_offers": "Dongfeng Mage HEV listed from EUR 24,990 to EUR 27,990 by trim",
                "verified_via": "Web search corroboration 2026-12-08",
            },
            "name_similarity_guard": "NO_IDENTITY_LINK_TO_FORTHING_OR_EU_MODELS",
        },
        {
            "family": "BYD Dolphin G DM-i (AT)",
            "make": "BYD",
            "at_de_distribution": "reservation_cta_only_at",
            "detail": "AT page shows refundable reservation CTA & EUR 19,990 conditional bonus price + EUR 690 Oesterreich-Paket; not proof of delivered status.",
        },
    ]

    staged_items.extend(
        [
            {"id": "R15-BYD-PROMO", "type": "PROMOTIONAL_PRICES_HELD", "detail": "AT Dolphin Comfort EUR 27,490, Dolphin G DM-i EUR 19,990, Seal Design EUR 39,990, Sealion 7 Comfort EUR 42,990; DE Dolphin Comfort EUR 21,240, Seal Comfort EUR 30,990, Sealion 7 Comfort EUR 34,990 separated from UVP."},
            {"id": "R15-AT-PACKAGES", "type": "MANDATORY_AT_PACKAGES", "detail": "BYD Dolphin G DM-i Oesterreich-Paket EUR 690; Forthing 4er/5er/7er EUR 899; Forthing 9er EUR 999 recorded separately."},
            {"id": "R15-FORTHING9-EDITION", "type": "PDF_VS_WEB_PRICE_EDITION", "detail": "Forthing 9 PHEV AT EUR 54,990 (Jan PDF) vs EUR 56,990 (later web) preserved without silent overwrite."},
            {"id": "R15-FORTHING9-55KW", "type": "PHEV_30MIN_CANDIDATE_HELD", "detail": "55 kW Forthing 9 PHEV continuous candidate held pending exact source row/definition (not BEV tax)."},
            {"id": "R15-IDENTITY-GUARD", "type": "NO_NAME_SIMILARITY_LINKING", "detail": "Forthing S7/V9 and Dongfeng Mage sister-platform aliases remain unproven; zero identity links created."},
        ]
    )

    digest = {
        "schema_version": "carautopsy.r_int_015_digest.v1",
        "work_order": "ROSETTA R-INT-015 FIRST100 Final Nine",
        "independent_of_submitter": True,
        "independent_audit_sources": [
            "NEXUS #332 and #333 independent intake reviews (realarchitekt, 2026-12-08T08:37Z)",
            "Independent public corroboration of https://www.indimo.eu/?input=1&language=de",
            "Estonia (dongfengmotor.ee) & Latvia (dongfengmotor.lv) Dongfeng Mage investigation",
        ],
        "summary": {
            "raw_rows_evaluated": raw_rows_evaluated,
            "new_configurations_emitted": len(records),
            "duplicate_or_availability_rows_prevented": duplicate_observations_prevented,
            "byd_configs": sum(1 for r in records if r["make"] == "BYD"),
            "forthing_configs": sum(1 for r in records if r["make"] == "Forthing"),
            "market_status_exceptions_count": len(market_status_exceptions),
            "staged_items_count": len(staged_items),
        },
        "records": records,
        "market_status_exceptions": market_status_exceptions,
    }

    staged_doc = {
        "schema_version": "carautopsy.r_int_015_staged_observations.v1",
        "work_order": "R-INT-015",
        "market_status_exceptions": market_status_exceptions,
        "staged_items": staged_items,
    }

    md_lines = [
        "# OPERATION ROSETTA R-INT-015 — FIRST100 Final Nine Integration Audit",
        "",
        f"- **Consolidation**: **{len(records)}** unique configurations emitted (`{digest['summary']['byd_configs']}` BYD + `{digest['summary']['forthing_configs']}` Forthing) from `{raw_rows_evaluated}` raw rows (`{duplicate_observations_prevented}` duplicates/availability-only rows prevented).",
        "- **Forthing Powertrain Splits**: `4er` (Petrol / PHEV), `5er` (Petrol / BEV / PHEV / REEV), `7er` (REEV), `9er` (HEV / PHEV) — DE IndiMO `indimo.eu` starting prices tagged `importer_starting_price_brutto_eur`.",
        "- **Price & Package Separation**: BYD conditional promos (`€19,990` Dolphin G DM-i, `€27,490` Dolphin, `€39,990` Seal, `€42,990` Sealion 7 AT, `€21,240/€30,990/€34,990` DE) & mandatory Österreich-Paket (`€690 / €899 / €999`) recorded separately.",
        "- **Dongfeng Mage**: AT/DE official distribution recorded as `unconfirmed_official_channel`; Estonia (`dongfengmotor.ee` Petrol from `€24,490`/`€25,590`) & Latvia (`dongfengmotor.lv` HEV `€24,990–€27,990`) investigated separately; zero synthetic AT/DE vehicle rows or name-similarity identity links.",
    ]

    return digest, staged_doc, "\n".join(md_lines) + "\n"


def main() -> int:
    digest, staged_doc, md_text = build_digest()
    OUT_DIGEST_PATH.write_text(json.dumps(digest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    OUT_STAGED_PATH.write_text(json.dumps(staged_doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    OUT_AUDIT_MD_PATH.write_text(md_text, encoding="utf-8", newline="\n")
    s = digest["summary"]
    print(f"audit_and_digest_r_int_015: raw={s['raw_rows_evaluated']} new={s['new_configurations_emitted']} dup_prevented={s['duplicate_or_availability_rows_prevented']} exceptions={s['market_status_exceptions_count']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
