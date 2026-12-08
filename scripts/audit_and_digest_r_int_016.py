#!/usr/bin/env python3
"""Audit, deduplicate, and digest ROSETTA R-INT-016 (NEXUS #334 Gemini + #335 Qwen).

Enforces:
  - Priority 1 AT hard boundary: Zero '-75 kg' subtraction from EU Leergewicht/MRO and zero
    secondary KBA/Mobile.de/CH substitution; AT Eigengewicht (ID.3 Neo Trend, Model 3 Standard RWD,
    Enyaq 85) and AT GVW (Model Y Juniper LR RWD/Standard RWD, Fiat 600e Icon/Pop) stay NULL.
  - Priority 2: 14 exact DE gross_vehicle_weight_kg promotions (4 double-corroborated MB CLA + R5,
    6 Kia EV6 CV PE MY2027 PDF, 4 Nissan Leaf Gen 3 ZE2A 03/2026 PDF). MG IM5 DE launch confirmed
    with UVP 53,990 EUR staged and GVW NULL.
  - Priority 3: 16 exact DE oem_list_price_brutto_eur promotions (3 double-corroborated VW ID.3 Trend,
    R5 Evolution 120, Megane Techno + 13 primary OEM trim-matched prices); conflicting/unconfirmed
    rows (R5 29,490 trim conflict, Scenic 37,850, GLC/CLA un-bound, Enyaq AT MY2027 mismatch) held.
  - Priority 4: Public FIRST100 gap closures for MG3 Hybrid+, Ford Explorer EV, and VW ID. Buzz;
    Dongfeng Mage Baltic distributor (WESS Auto Grupa EE/LV) staged without synthetic AT/DE rows.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
BUNDLE_PATH = ROOT / "data/inventory/rosetta_r_int_016_pre_audit_bundle.json"
OUT_DIGEST_PATH = ROOT / "data/inventory/rosetta_r_int_016_digest.json"
OUT_STAGED_PATH = ROOT / "data/inventory/rosetta_r_int_016_staged_observations.json"
OUT_AUDIT_MD_PATH = ROOT / "data/inventory/rosetta_r_int_016_audit.md"


def _mo(
    market: str,
    price: float | None,
    source_id: str,
    url: str,
    price_basis: str,
    note: str,
    price_date: str = "2026-12-08",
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
            "flags": list(dict.fromkeys(["ROSETTA_R_INT_016", "PUBLIC_ONLY_CORROBORATED", *(flags or [])])),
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
    lifecycle_status: str = "active",
    model_year: int = 2026,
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
            "lifecycle_status": lifecycle_status,
            "model_year": model_year,
            "specs": {k: v for k, v in specs.items() if v is not None},
            "assertions": {k: v for k, v in assertions.items() if v is not None},
            "market_observations": [m for m in market_observations if m is not None],
            "flags": list(dict.fromkeys(["ROSETTA_R_INT_016", "PUBLIC_ONLY_CORROBORATED", *flags])),
            "notices": notices,
        }
    )


def build_digest() -> tuple[dict[str, Any], dict[str, Any], str]:
    bundle = json.loads(BUNDLE_PATH.read_text(encoding="utf-8"))
    raw_rows_evaluated = sum(int(p.get("table_row_count") or 0) for p in bundle.get("packets") or [])

    enrichments: list[dict[str, Any]] = []
    records: list[dict[str, Any]] = []
    staged_items: list[dict[str, Any]] = []

    # ------------------------------------------------------------------
    # 1. Priority 1 (7 AT 1-field-away targets): Hold AT statutory NULL;
    #    record evidence-only assertions / bonus disclosures safely.
    # ------------------------------------------------------------------
    vw_at_url = "https://www.volkswagen.at/id3-neo/id3-neo/technische-daten/trend"
    tesla_at_url = "https://www.tesla.com/de_at/support/maximum-30-minute-power-values"
    skoda_at_url = "https://www.skoda.at/dam/files/a428ae804e0b54832ff4f70704f691daaf67e000/3f8a938c2ab8f79e92be89da12a04606/f7dd06a2-0b65-4b58-bc35-7bbc8c3abf07/Enyaq_Preisliste.pdf"
    fiat_at_url = "https://www.fiat.at/modelle/600-elektro/technische-details"

    _patch(
        enrichments,
        target_config_id="volkswagen.id-3.id-3-neo-trend.rwd.bev",
        source_id="NEXUS-334+335:vw.id3.trend",
        specs_fill={"gross_vehicle_weight_kg": 2280.0},
        assertions={
            "at_tatsaechliche_masse_kg": 1890.0,
            "de_leergewicht_min_kg": 1885.0,
            "at_gvw_2026_12_kg": 2310.0,
            "de_id_kaufpraemie_eur": 3000.0,
        },
        market_observations=[
            _mo(
                "DE",
                33995.0,
                "NEXUS-334+335:vw.id3.de.trend",
                "https://www.volkswagen.de/de/modelle/der-neue-id3-neo.html",
                "oem_list_price_brutto_eur",
                "Double-corroborated VW DE Preis ab EUR 33,995 inkl. MwSt (excl. EUR 3,000 ID. Kaufpraemie staged)",
            )
        ],
        flags=["DOUBLE_CORROBORATED_334_335", "P1_AT_EIGENGEWICHT_NOT_PUBLIC", "DE_UVP_PROMOTED"],
        notices=[
            "missing_reason=statutory_document_not_public: AT Tatsaechliche Masse 1,890 kg vs DE Leergewicht 1,885 kg (delta 5 kg != 75 kg); at_own_weight_kg remains NULL.",
            "ID.3 Neo Trend 125 kW edition noted (2,310 kg GVW) alongside existing 150 kW/2,280 kg record; EUR 3,000 Kaufpraemie separated from UVP.",
        ],
    )
    _patch(
        enrichments,
        target_config_id="tesla.model-3.highland.standard-rwd.my2023.bev",
        source_id="NEXUS-334+335:tesla.m3.std.at",
        assertions={"eu_mro_incl_driver_kg": 1847.0, "electric_30min_power_kw_at_table": 88.0},
        flags=["P1_AT_EIGENGEWICHT_NOT_PUBLIC"],
        notices=["missing_reason=statutory_document_not_public: Tesla AT support routes Feld G Eigengewicht to ZB1/CoC; MRO 1,847 kg held."],
    )
    _patch(
        enrichments,
        target_config_id="skoda.enyaq.facelift-2025.85.rwd.suv.my2025.bev",
        source_id="NEXUS-334+335:skoda.enyaq.85.at",
        assertions={"eu_mro_range_low_kg": 2141.0, "eu_mro_range_high_kg": 2304.0, "at_my27_gvw_kg": 2650.0, "at_my27_30min_kw": 89.0},
        flags=["P1_AT_EIGENGEWICHT_NOT_PUBLIC", "EDITION_MISMATCH_HELD"],
        notices=["missing_reason=statutory_document_not_public: Enyaq AT Preisliste publishes MRO incl. 75 kg driver only; MY2027 AT prices held (C4)."],
    )
    _patch(
        enrichments,
        target_config_id="tesla.model-y.juniper.long-range-rwd.bev",
        source_id="NEXUS-334+335:tesla.my.lr.at",
        assertions={"eu_mro_incl_driver_kg": 1953.0, "electric_30min_power_kw_at_table": 114.0},
        flags=["P1_AT_GVW_NOT_PUBLIC"],
        notices=["missing_reason=statutory_document_not_public: Tesla AT omits GVW publicly; ZB1 F.1/F.2 required."],
    )
    _patch(
        enrichments,
        target_config_id="tesla.model-y.juniper.standard-rwd.bev",
        source_id="NEXUS-334+335:tesla.my.std.at",
        assertions={"eu_mro_incl_driver_kg": 1981.0, "electric_30min_power_kw_at_table": 110.0},
        flags=["P1_AT_GVW_NOT_PUBLIC"],
        notices=["missing_reason=statutory_document_not_public: Tesla AT omits GVW publicly; ZB1 F.1/F.2 required."],
    )
    _patch(
        enrichments,
        target_config_id="fiat.600e.600-elektro-icon.bev",
        source_id="NEXUS-334+335:fiat.600e.icon.at",
        assertions={"at_official_listenpreis_eur": 32900.0, "at_aktionspreis_eur": 25900.0},
        flags=["P1_AT_GVW_PDF_PENDING"],
        notices=["missing_reason=statutory_document_not_public: fiat.at HTML omits GVW; secondary KBA/CH rows excluded."],
    )
    _patch(
        enrichments,
        target_config_id="fiat.600e.600-elektro-pop.bev",
        source_id="NEXUS-334+335:fiat.600e.pop.at",
        assertions={"at_official_listenpreis_eur": 32900.0, "at_aktionspreis_eur": 25900.0},
        flags=["P1_AT_GVW_PDF_PENDING"],
        notices=["missing_reason=statutory_document_not_public: fiat.at HTML omits GVW; CH Pop/Cult edition excluded."],
    )

    # ------------------------------------------------------------------
    # 2. Priority 2: 14 Exact DE gross_vehicle_weight_kg Promotions
    # ------------------------------------------------------------------
    mb_cla_url = "https://www.mercedes-benz.de/passengercars/models/saloon/cla-electric/overview.html"
    for cid, gvw_val, mro_val in (
        ("mercedes-benz.cla-200-elektrisch-mma-800v.standard.rwd.bev", 2500.0, 2045.0),
        ("mercedes-benz.cla-250-elektrisch-mma-800v.standard.rwd.bev", 2510.0, 2055.0),
        ("mercedes-benz.cla-350-4matic-elektrisch-mma-800v.standard.awd.bev", 2575.0, 2135.0),
    ):
        _patch(
            enrichments,
            target_config_id=cid,
            source_id=f"NEXUS-334+335:{cid}",
            specs_fill={"gross_vehicle_weight_kg": gvw_val},
            assertions={"eu_leergewicht_incl_driver_kg": mro_val},
            flags=["DOUBLE_CORROBORATED_334_335", "P2_DE_GVW_PROMOTED"],
            notices=[f"Double-corroborated Mercedes-Benz DE Gesamtgewicht (EU) = {int(gvw_val)} kg."],
        )

    _patch(
        enrichments,
        target_config_id="renault.r5.i-e-tech-elektrisch-seit-2024.evolution-e-tech-elektrisch-120-urban-range.my2026.bev",
        source_id="NEXUS-334+335:renault.r5.evo120.my26.gvw",
        specs_fill={
            "gross_vehicle_weight_kg": 1865.0,
            "electric_peak_power_kw": 90.0,
            "wltp_consumption_kwh_100km": 14.4,
            "wltp_range_km": 317.0,
        },
        assertions={"eu_leergewicht_incl_driver_kg": 1447.0},
        flags=["DOUBLE_CORROBORATED_334_335", "P2_DE_GVW_PROMOTED"],
        notices=["Double-corroborated Renault DE MY26 zulaessiges Gesamtgewicht = 1,865 kg (EU Leergewicht 1,447 kg incl. 75 kg staged)."],
    )

    kia_ev6_pdf = "https://www.kia.com/content/dam/kwcms/kme/de/de/assets/contents/utility/Preisliste/Kia-Germany-EV6_Pricelist.pdf"
    for cid, gvw_val, kw_note in (
        ("kia.ev6.cv-pe-2025-2026.air-62-9-kwh-rwd-125-kw.crossover-suv.my2026.bev", 2405.0, None),
        ("kia.ev6.cv-pe-2025-2026.earth-63-0-kwh-rwd-125-kw.crossover-suv.my2026.bev", 2405.0, None),
        ("kia.ev6.cv-pe-2025-2026.air-84-0-kwh-rwd-168-kw.crossover-suv.my2026.bev", 2495.0, None),
        ("kia.ev6.cv-pe-2025-2026.gt-line-84-0-kwh-rwd-168-kw.crossover-suv.my2026.bev", 2495.0, None),
        ("kia.ev6.cv-pe-2025-2026.air-84-0-kwh-awd-239-kw.crossover-suv.my2026.bev", 2600.0, "C2: Kia DE block shows 236 vs 239 kW; Preisliste 239 kW retained."),
        ("kia.ev6.cv-pe-2025-2026.gt-line-84-0-kwh-awd-239-kw.crossover-suv.my2026.bev", 2600.0, "C2: Kia DE block shows 236 vs 239 kW; Preisliste 239 kW retained."),
    ):
        notes = [f"Kia DE MY2027 EV6 Preisliste (Stand 2026-06-08) zulaessiges Gesamtgewicht = {int(gvw_val)} kg ({kia_ev6_pdf})."]
        if kw_note:
            notes.append(kw_note)
        _patch(
            enrichments,
            target_config_id=cid,
            source_id=f"NEXUS-335:{cid}",
            specs_fill={"gross_vehicle_weight_kg": gvw_val},
            flags=["QWEN_335_KIA_DE_PDF", "P2_DE_GVW_PROMOTED"],
            notices=notes,
        )

    leaf_pdf = "https://www.nissan.de/content/dam/Nissan/de/Pricelists_and_Brochures/Leaf/leaf-preisliste.pdf"
    for cid, gvw_val in (
        ("nissan.leaf-gen-3-ze2a-ab-03-2026-current-vs-gen-2-ze1-discontinued.leaf-gen-3-ze2a-engage-52-kwh-at-2026.bev", 2305.0),
        ("nissan.leaf.gen3-2026.engage-75-kwh.fwd.my2026.bev", 2400.0),
        ("nissan.leaf.gen3-2026.advance-75-kwh.fwd.my2026.bev", 2400.0),
        ("nissan.leaf.gen3-2026.evolve-75-kwh.fwd.my2026.bev", 2400.0),
    ):
        _patch(
            enrichments,
            target_config_id=cid,
            source_id=f"NEXUS-334:{cid}",
            specs_fill={"gross_vehicle_weight_kg": gvw_val},
            flags=["GEMINI_334_NISSAN_DE_PDF", "P2_DE_GVW_PROMOTED"],
            notices=[f"Nissan DE Leaf Preisliste (03/2026) zulaessiges Gesamtgewicht = {int(gvw_val)} kg ({leaf_pdf})."],
        )

    # MG IM5: Confirmed launched in DE (July 2026), DE UVP 53,990 EUR staged; GVW stays NULL
    _patch(
        enrichments,
        target_config_id="mg.im5.100-kwh-premium.rwd.bev",
        source_id="NEXUS-334+335:mg.im5.rwd",
        assertions={"de_uvp_entry_eur": 53990.0, "de_hot_deals_promo_eur": 6000.0},
        flags=["DOUBLE_CORROBORATED_334_335", "DE_LAUNCH_CONFIRMED_GVW_PENDING"],
        notices=["MG IM5 confirmed launched in DE (July 2026); GVW omitted on mgmotor.de overview (keep NULL); Hot Deals 6,000 EUR promo excluded from UVP."],
    )
    _patch(
        enrichments,
        target_config_id="mg.im5.100-kwh-premium-awd.bev",
        source_id="NEXUS-334+335:mg.im5.awd",
        assertions={"de_hot_deals_promo_eur": 6000.0},
        flags=["DOUBLE_CORROBORATED_334_335", "DE_LAUNCH_CONFIRMED_GVW_PENDING"],
        notices=["MG IM5 AWD confirmed launched in DE (July 2026); GVW omitted on mgmotor.de overview (keep NULL)."],
    )

    # ------------------------------------------------------------------
    # 3. Priority 3: Exact DE oem_list_price_brutto_eur Promotions
    #    (1 ID.3 Trend already added above + 15 below = 16 total)
    # ------------------------------------------------------------------
    _patch(
        enrichments,
        target_config_id="renault.r5.i-e-tech-elektrisch-seit-2024.evolution-e-tech-elektrisch-120-urban-range.fwd.bev",
        source_id="NEXUS-334+335:renault.r5.de.evo120",
        assertions={"de_historical_press_price_eur": 26290.0, "de_elektropraemie_max_eur": 6000.0},
        market_observations=[
            _mo(
                "DE",
                26490.0,
                "NEXUS-334+335:renault.r5.de.evo120",
                "https://www.renault.de/elektromodelle/r5-e-tech-elektrisch-my26/preise-versionen.html",
                "oem_list_price_brutto_eur",
                "Double-corroborated Renault DE UPE EUR 26,490 zzgl. Ueberfuehrung (C1: Aug 2026 press release 26,290 retained separately)",
            )
        ],
        flags=["DOUBLE_CORROBORATED_334_335", "DE_UVP_PROMOTED"],
        notices=["Live Renault DE UPE EUR 26,490 adopted; historical press EUR 26,290 and up to EUR 6,000 Elektropraemie kept separate."],
    )
    _patch(
        enrichments,
        target_config_id="renault.megane.i-e-tech-elektrisch-seit-2022.techno-e-tech-elektrisch-220.fwd.bev",
        source_id="NEXUS-334+335:renault.megane.de.techno220",
        assertions={"de_financing_promo_price_eur": 33488.0},
        market_observations=[
            _mo(
                "DE",
                35250.0,
                "NEXUS-334+335:renault.megane.de.techno220",
                "https://www.renault.de/elektromodelle/neuer-megane/preise-versionen.html",
                "oem_list_price_brutto_eur",
                "Double-corroborated Renault DE Megane Techno 220 UPE EUR 35,250 zzgl. Ueberfuehrung (33,488 promo held)",
            )
        ],
        flags=["DOUBLE_CORROBORATED_334_335", "DE_UVP_PROMOTED"],
        notices=["Financing promo EUR 33,488 excluded from UVP."],
    )

    tesla_m3_url = "https://www.tesla.com/de_DE/model3/design"
    for cid, price in (
        ("tesla.model-3.highland.long-range-rwd.my2024.bev", 44990.0),
        ("tesla.model-3.highland.long-range-awd.my2023.bev", 49990.0),
        ("tesla.model-3.highland.performance.awd.my2024.bev", 58490.0),
    ):
        _patch(
            enrichments,
            target_config_id=cid,
            source_id=f"NEXUS-334:{cid}:de_uvp",
            assertions={"de_destination_fee_eur": 980.0},
            market_observations=[
                _mo(
                    "DE",
                    price,
                    f"NEXUS-334:{cid}:de_uvp",
                    tesla_m3_url,
                    "oem_list_price_brutto_eur",
                    f"Tesla DE Fahrzeugpreis EUR {price:,.0f} incl. 19% VAT (EUR 980 Ziel-/Behoerdengebuehr separate)",
                )
            ],
            flags=["GEMINI_334_DE_UVP", "DE_UVP_PROMOTED"],
            notices=["Tesla DE Fahrzeugpreis excl. EUR 980 destination/doc fee."],
        )

    skoda_enyaq_de_url = "https://www.skoda-auto.de/modelle/enyaq/enyaq"
    skoda_coupe_de_pdf = "https://www.skoda-auto.de/_doc/c1847f69-4c0d-45a2-a000-138dbf591d38"
    skoda_elroq_de_url = "https://www.skoda-auto.de/modelle/elroq/elroq"
    citroen_c3_pdf = "https://www.citroen.de/content/dam/citroen/germany/b2c/pricelists/03-26/Preisliste_C3-Aircross_09.03.2026.pdf"

    single_de_uvp_specs = [
        ("skoda.enyaq.60-suv.bev", 43490.0, skoda_enyaq_de_url, "2026-12", "Skoda DE Enyaq 60 UVP zzgl. Ueberfuehrung", {}),
        ("skoda.enyaq.rs-suv.bev", 59440.0, skoda_enyaq_de_url, "2026-12", "Skoda DE Enyaq RS UVP zzgl. Ueberfuehrung", {}),
        ("skoda.enyaq.coup-85-selection.bev", 53690.0, skoda_coupe_de_pdf, "2026-10-15", "Skoda DE Enyaq Coupe 85 Selection PDF UVP (Stand 15.10.2026)", {}),
        ("skoda.elroq.60.bev", 42390.0, skoda_elroq_de_url, "2026-12", "Skoda DE Elroq 60 Selection UVP zzgl. Ueberfuehrung", {}),
        ("skoda.elroq.rs.bev", 55240.0, skoda_elroq_de_url, "2026-12", "Skoda DE Elroq RS UVP zzgl. Ueberfuehrung", {}),
        ("renault.r4.i-e-tech-elektrisch-seit-2025.evolution-e-tech-elektrisch-120-urban-range.fwd.bev", 27690.0, "https://www.renault.de/elektromodelle/r4-e-tech-elektrisch-my26/versionen-und-preise.html", "2026-12", "Renault DE R4 Evolution 120 UPE zzgl. Ueberfuehrung", {}),
        ("kia.ev3.sv.air-standard-range.suv.my2027.bev", 36190.0, "https://www.kia.com/de/modelle/ev3/technische-daten/", "2026-12", "Kia DE EV3 Air 58.3 kWh FWD UVP", {}),
        ("peugeot.2008.elektro-156-51-kwh.bev", 40700.0, "https://www.peugeot.de/modelle/neuer-2008/elektro.html", "2026-12", "Peugeot DE E-2008 Style 156 UVP incl. 19% VAT (EUR 8,500 Elektrobonus excluded)", {"de_elektrobonus_promo_eur": 8500.0, "de_net_price_eur": 34205.0}),
        ("citroen.c3-aircross.elektro-113ps-standard-range.bev", 26640.0, citroen_c3_pdf, "2026-03-09", "Citroen DE e-C3 Aircross Standard-Range You entry PDF UVP (Stand 09.03.2026; Plus 28,840 / Max 31,040 noted)", {}),
        ("citroen.c3-aircross.elektro-113ps-extended-range.bev", 30840.0, citroen_c3_pdf, "2026-03-09", "Citroen DE e-C3 Aircross Extended-Range Plus entry PDF UVP (Stand 09.03.2026; Max 33,040 / Team D 33,840 noted)", {}),
    ]
    for cid, price, url, pdate, note, extra_asserts in single_de_uvp_specs:
        _patch(
            enrichments,
            target_config_id=cid,
            source_id=f"NEXUS-334:{cid}:de_uvp",
            assertions=extra_asserts,
            market_observations=[
                _mo("DE", price, f"NEXUS-334:{cid}:de_uvp", url, "oem_list_price_brutto_eur", note, price_date=pdate)
            ],
            flags=["GEMINI_334_DE_UVP", "DE_UVP_PROMOTED"],
            notices=[note],
        )

    # ------------------------------------------------------------------
    # 4. Priority 4: Public FIRST100 Gap Closure (MG3 Hybrid+, Explorer EV, ID. Buzz)
    # ------------------------------------------------------------------
    mg3_pdf = "https://cdn.mgmotor.eu/images/model/brochure/MG3_Katalog_Online-Version_DE_compressed.pdf"
    _patch(
        enrichments,
        target_config_id="mg.mg3-hybrid.zp22-2024-2026.hybrid-143-kw-74-kw-ice.fwd.hatchback.my2026.hev",
        source_id="NEXUS-334+335:mg3.hybrid.plus",
        specs_fill={"gross_vehicle_weight_kg": 1733.0, "battery_unspecified_kwh": 1.83},
        assertions={
            "de_comfort_gvw_kg": 1746.0,
            "de_luxury_gvw_kg": 1766.0,
            "de_comfort_uvp_eur": 22890.0,
            "de_luxury_uvp_eur": 25590.0,
            "at_mandatory_package_eur": 290.0,
        },
        flags=["DOUBLE_CORROBORATED_334_335", "MG3_OEM_PDF_GVW"],
        notices=[
            "MG3 DE official brochure: Standard GVW 1,733 kg (Comfort 1,746 / Luxury 1,766 kg staged), battery 1.83 kWh (gross/net unspecified).",
            "autohled.cz AT Eigengewicht 1,285 kg, ADAC secondary weights, weller-automobile dealer PDF, and AT Aktionspreis held outside official UVP/AT weight.",
        ],
    )

    explorer_at_pdf = "https://www.ford.at/content/dam/guxeu/at/de_at/documents/price-list/cars/PL-explorer-new.pdf"
    explorer_de_td = "https://www.ford.de/content/dam/guxeu/de/documents/price-list/cars/explorer/Technische_Daten_Ford_Explorer_MY26.75_zur_Preisliste_vom_21.01.2026_s.pdf"
    _rec(
        records,
        source_id="NEXUS-334:ford.explorer.at.52rwd",
        make="Ford",
        model_raw="Explorer EV",
        generation_raw="AT20250901",
        variant_raw="Style Standard Range 52 kWh RWD (125 kW)",
        powertrain="BEV",
        drivetrain="RWD",
        specs={"electric_peak_power_kw": 125.0, "battery_usable_kwh": 52.0},
        assertions={"co2_wltp_gpkm": 0.0},
        market_observations=[
            _mo("AT", 41200.0, "NEXUS-334:ford.explorer.at.52rwd", explorer_at_pdf, "oem_list_price_brutto_eur", "AT20250901FordExplorer Stand 01.09.2025 (NoVA 0%)", price_date="2025-09-01")
        ],
        flags=["GEMINI_334_FORD_AT_PDF"],
        notices=["AT20250901 official Ford AT PDF dated 2025-09-01."],
    )
    _rec(
        records,
        source_id="NEXUS-335:ford.explorer.my27_25.58rwd",
        make="Ford",
        model_raw="Explorer EV",
        generation_raw="MY27.25",
        variant_raw="Style Standard Range 58 kWh RWD (140 kW)",
        powertrain="BEV",
        drivetrain="RWD",
        model_year=2027,
        specs={"electric_peak_power_kw": 140.0, "electric_continuous_power_kw": 70.0, "battery_usable_kwh": 58.0, "gross_vehicle_weight_kg": 2550.0},
        assertions={"eu_leergewicht_incl_driver_kg": 1996.0},
        market_observations=[],
        flags=["QWEN_335_FORD_MY27_TD"],
        notices=["Ford Explorer MY27.25 TD (18.06.2026): 140 kW peak / 70 kW 30-min, 58 kWh usable, GVW 2,550 kg; DE UVP (DE20261120 PDF) pending extraction."],
    )
    _rec(
        records,
        source_id="NEXUS-334:ford.explorer.at.77rwd",
        make="Ford",
        model_raw="Explorer EV",
        generation_raw="AT20250901",
        variant_raw="Extended Range 77 kWh RWD (210 kW)",
        powertrain="BEV",
        drivetrain="RWD",
        specs={"electric_peak_power_kw": 210.0, "battery_usable_kwh": 77.0, "wltp_consumption_kwh_100km": 15.6, "wltp_range_km": 602.0},
        assertions={"my27_25_79kwh_rwd_gvw_kg": 2675.0, "my27_25_79kwh_rwd_30min_kw": 89.0},
        market_observations=[
            _mo("AT", 48100.0, "NEXUS-334:ford.explorer.at.77rwd", explorer_at_pdf, "oem_list_price_brutto_eur", "AT20250901FordExplorer Stand 01.09.2025 (NoVA 0%)", price_date="2025-09-01")
        ],
        flags=["GEMINI_334_FORD_AT_PDF"],
        notices=[f"C8 note: MY27.25 Extended Range RWD shifted 77->79 kWh (GVW 2,675 kg / 89 kW 30-min staged from {explorer_de_td})."],
    )
    _rec(
        records,
        source_id="NEXUS-334:ford.explorer.at.79awd",
        make="Ford",
        model_raw="Explorer EV",
        generation_raw="AT20250901",
        variant_raw="Extended Range 79 kWh AWD (250 kW)",
        powertrain="BEV",
        drivetrain="AWD",
        specs={"electric_peak_power_kw": 250.0, "battery_usable_kwh": 79.0, "wltp_consumption_kwh_100km": 17.4},
        assertions={"my27_25_77kwh_awd_gvw_kg": 2740.0, "my27_25_77kwh_awd_30min_kw": 119.0},
        market_observations=[
            _mo("AT", 51800.0, "NEXUS-334:ford.explorer.at.79awd", explorer_at_pdf, "oem_list_price_brutto_eur", "AT20250901FordExplorer Stand 01.09.2025 (NoVA 0%)", price_date="2025-09-01")
        ],
        flags=["GEMINI_334_FORD_AT_PDF"],
        notices=[f"C8 note: MY27.25 Extended Range AWD shifted 79->77 kWh (GVW 2,740 kg / 119 kW 30-min staged from {explorer_de_td})."],
    )

    buzz_at_url = "https://www.vw-nutzfahrzeuge.at/id-buzz/id-buzz/infomaterial"
    buzz_de_url = "https://www.volkswagen-nutzfahrzeuge.de/de/konfigurator.html/__app/id-buzz.app"
    for sid_suf, var, dt, kw, bat, at_p, de_p, note in (
        ("pure58", "Pure 58 kWh KR (140 kW)", "RWD", 140.0, 58.0, 54591.0, 52270.75, "Pure 58 kWh KR AT 54,591 (net 45,492.50) / DE 52,270.75 (net 43,925.00); 30-min range 70-90 kW held."),
        ("pro79", "Pro 79 kWh KR (210 kW)", "RWD", 210.0, 79.0, 62671.0, 56060.90, "Pro 79 kWh KR AT 62,671 (net 52,225.83) / DE 56,060.90; AT Pro Family 58,258 & Business Plus 64,084 staged."),
        ("prolr86", "Pro LR 86 kWh (210 kW)", "RWD", 210.0, 86.0, 65600.0, 57887.55, "Pro LR 86 kWh AT 65,600 (net 54,666.67) / DE 57,887.55; AT Pro Family LR 59,928 & Business Plus LR 66,855 staged."),
        ("gtxkr", "GTX 4MOTION KR (250 kW)", "AWD", 250.0, 79.0, 75902.0, 68222.70, "GTX 4MOTION KR 250 kW AT 75,902 / DE 68,222.70."),
        ("gtxlr", "GTX 4MOTION LR (250 kW)", "AWD", 250.0, 86.0, 78378.0, 70049.35, "GTX 4MOTION LR 250 kW AT 78,378 / DE 70,049.35."),
    ):
        _rec(
            records,
            source_id=f"NEXUS-334+335:vw.id-buzz.{sid_suf}",
            make="Volkswagen",
            model_raw="ID.Buzz",
            generation_raw="EU-2026",
            variant_raw=var,
            powertrain="BEV",
            drivetrain=dt,
            specs={"electric_peak_power_kw": kw, "battery_usable_kwh": bat},
            assertions={"co2_wltp_gpkm": 0.0},
            market_observations=[
                _mo("AT", at_p, f"NEXUS-334+335:vw.id-buzz.{sid_suf}.at", buzz_at_url, "oem_list_price_brutto_eur", note),
                _mo("DE", de_p, f"NEXUS-334+335:vw.id-buzz.{sid_suf}.de", buzz_de_url, "oem_list_price_brutto_eur", note),
            ],
            flags=["DOUBLE_CORROBORATED_334_335"],
            notices=[note],
        )

    # ------------------------------------------------------------------
    # 5. Explicitly Held Items & Market-Status Exceptions (Staged ONLY)
    # ------------------------------------------------------------------
    market_status_exceptions = [
        {
            "family": "Dongfeng Mage",
            "make": "Dongfeng",
            "at_de_distribution": "unconfirmed_official_channel",
            "estonia_investigation": {
                "channel": "WESS Auto Grupa (dongfengmotor.ee)",
                "observed_offers": "Dongfeng Mage Hybrid/Petrol from EUR 25,590 regular / EUR 24,490 promo",
            },
            "latvia_investigation": {
                "channel": "WESS Auto Grupa (dongfengmotor.lv)",
                "observed_offers": "Dongfeng Mage Hybrid/Petrol from EUR 24,990 regular / EUR 23,490 promo",
            },
            "name_similarity_guard": "NO_AT_DE_DISTRIBUTION_INFERRED_ZERO_SYNTHETIC_ROWS",
        },
        {
            "family": "AT Statutory Documents Boundary (P1)",
            "at_de_distribution": "public_oem_omits_feld_g_and_gvw",
            "detail": "3 AT Eigengewicht targets (ID.3 Neo Trend, Model 3 Standard RWD, Enyaq 85) and 4 AT GVW targets (Model Y Juniper LR/Standard RWD, Fiat 600e Icon/Pop) remain NULL pending CoC/Typenschein/ZB1 or Fiat AT PDF.",
        },
    ]

    staged_items.extend(
        [
            {"id": "R16-P1-AT-BOUNDARY", "type": "AT_EIGENGEWICHT_AND_GVW_HELD", "detail": "All 7 AT Priority 1 fields kept NULL (missing_reason=statutory_document_not_public). Zero -75 kg subtraction from EU MRO/Tatsaechliche Masse and zero secondary KBA/Mobile.de/CH substitution."},
            {"id": "R16-P2-HELD", "type": "DE_GVW_HELD", "detail": "Renault 5 Techno 150 GVW, Nissan Leaf ZE1 historical GVW, MG IM5 GVW, and Renault Scenic 2,335 kg (snippet-only) held pending primary OEM PDF/subpage extraction."},
            {"id": "R16-P3-R5-CONFLICT", "type": "TRIM_CONFLICT_HELD", "detail": "Renault 5 DE EUR 29,490 held: #334 reports Techno 150 Comfort Range vs #335 Evolution 150 Comfort Range."},
            {"id": "R16-P3-MB-SCENIC-SKODA-CITROEN", "type": "UNBOUND_OR_EDITION_MISMATCH_HELD", "detail": "Renault Scenic DE EUR 37,850 (170 vs 220 unspecified); MB GLC EUR 61,499.20 and CLA Line 1/2/3 prices (no engine binding + C6 Fahrzeugpreis vs Listenpreis); Skoda Enyaq AT MY2027 PDF (C4 edition mismatch vs Facelift-2025; C5 Coupe statt UVP vs -2,700 EUR Praemie preserved); Citroen C5 Aircross Hybrid/PHEV excluded from BEV rows; ID.3 Neo Style 79 / BMW iX1 / Model Y LR RWD & Perf DE JS-gated."},
            {"id": "R16-P4-MG3-SECONDARY", "type": "SECONDARY_AND_AT_PROMO_HELD", "detail": "MG3 Hybrid+ autohled.cz 1,285 kg, ADAC kerb weight, weller-automobile dealer PDF, and AT Aktionspreise + EUR 290 Oesterreich-Paket staged outside verified fields."},
            {"id": "R16-P4-BUZZ-EXTRAS", "type": "EXTRA_TRIMS_STAGED", "detail": "VW ID. Buzz AT Pro Family (58,258 / 59,928 EUR) & Business Plus (64,084 / 66,855 EUR) and DE Explorer MY27.25/AT GVW cross-editions (C8) staged."},
            {"id": "R16-DONGFENG-BALTIC", "type": "BALTIC_DISTRIBUTOR_STAGED", "detail": "WESS Auto Grupa official Baltic distributor confirmed in EE (25,590 / 24,490 EUR) & LV (24,990 / 23,490 EUR); AT/DE remains unconfirmed_official_channel."},
        ]
    )

    de_gvw_promoted = sum(1 for e in enrichments if "P2_DE_GVW_PROMOTED" in e.get("flags", []))
    de_uvp_promoted = sum(1 for e in enrichments if "DE_UVP_PROMOTED" in e.get("flags", []))

    digest = {
        "schema_version": "carautopsy.r_int_016_digest.v1",
        "work_order": "ROSETTA R-INT-016 1-Field-Away Statutory TCO Promotion + Final Public Gaps",
        "independent_of_submitter": True,
        "independent_audit_sources": [
            "NEXUS #334 (Gemini, pinned blob afd7deb) and NEXUS #335 (Qwen, pinned blob e969a5e)",
            "Cross-agent corroboration + primary OEM PDFs (Kia EV6 Stand 2026-06-08, Nissan Leaf 03/2026, Skoda Coupe 2026-10-15, Citroen C3 Aircross 2026-03-09, Ford AT20250901 / MY27.25, MG3 DE PDF)",
        ],
        "summary": {
            "raw_rows_evaluated": raw_rows_evaluated,
            "enrichments_emitted": len(enrichments),
            "new_records_emitted": len(records),
            "de_gvw_promoted": de_gvw_promoted,
            "de_uvp_promoted": de_uvp_promoted,
            "p1_at_fields_promoted": 0,
            "market_status_exceptions_count": len(market_status_exceptions),
            "staged_items_count": len(staged_items),
        },
        "enrichments": enrichments,
        "records": records,
        "market_status_exceptions": market_status_exceptions,
    }

    staged_doc = {
        "schema_version": "carautopsy.r_int_016_staged_observations.v1",
        "work_order": "R-INT-016",
        "market_status_exceptions": market_status_exceptions,
        "staged_items": staged_items,
    }

    md_lines = [
        "# OPERATION ROSETTA R-INT-016 — 1-Field-Away TCO Promotion & Public Gap Audit",
        "",
        f"- **Inputs**: NEXUS `#334` (`gemini`) + `#335` (`qwen`), `{raw_rows_evaluated}` parsed Markdown rows.",
        f"- **Enrichments**: `{len(enrichments)}` existing target patches (`{de_gvw_promoted}` DE GVW promotions + `{de_uvp_promoted}` DE UVP promotions + 7 AT P1 boundary notices + MG IM5/MG3 notices).",
        f"- **Public Gap Records**: `{len(records)}` emitted (`4` Ford Explorer EV + `5` VW ID. Buzz BEV); `MG3 Hybrid+` enriched with official DE GVW `1,733 kg` & `1.83 kWh`.",
        "- **Hard AT Boundary**: `0 / 7` Priority 1 AT Eigengewicht / Tesla-Fiat AT GVW promoted; zero `-75 kg` subtraction; secondary sources (`autohled.cz`, ADAC, KBA, CH, dealer PDFs) held in staged observations.",
        "- **Dongfeng Mage**: Baltic official distributor WESS Auto Grupa (`dongfengmotor.ee` / `dongfengmotor.lv`) staged; zero synthetic AT/DE Mage rows.",
    ]

    return digest, staged_doc, "\n".join(md_lines) + "\n"


def main() -> int:
    digest, staged_doc, md_text = build_digest()
    OUT_DIGEST_PATH.write_text(json.dumps(digest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    OUT_STAGED_PATH.write_text(json.dumps(staged_doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    OUT_AUDIT_MD_PATH.write_text(md_text, encoding="utf-8", newline="\n")
    s = digest["summary"]
    print(
        f"audit_and_digest_r_int_016: rows={s['raw_rows_evaluated']} enrichments={s['enrichments_emitted']} "
        f"records={s['new_records_emitted']} de_gvw={s['de_gvw_promoted']} de_uvp={s['de_uvp_promoted']}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
