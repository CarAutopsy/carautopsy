#!/usr/bin/env python3
"""DACH-008 German availability census (research-only, portable).

Deterministic, evidence-first. Reuses local repo evidence only.
Never classifies unverified availability as confirmed.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
from pathlib import Path
from typing import Any
import unicodedata

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "data" / "research" / "price_atlas" / "dach008"
INVENTORY = ROOT / "data" / "inventory" / "consolidated_vehicle_inventory.json"
NEXUS = ROOT / "data" / "inventory" / "nexus_public_observations.json"
CENSUS = ROOT / "data" / "research" / "price_atlas" / "b001_census.json"

ALLOWED_STATUS = {
    "OFFICIAL_NEW",
    "EQUIVALENT_LOCAL",
    "DISCONTINUED",
    "IMPORT_ONLY",
    "AT_EXCLUSIVE",
    "UNCONFIRMED",
}

# Recovered source evidence (bytes recovered 2026-12-16 during DACH-008-R1; not committed as binaries).
RECOVERED_SOURCES: dict[str, dict[str, Any]] = {
    "opel_corsa_my26_de": {
        "source_url": "https://www.opel.de/hub/datasheet/corsa-my26-de.html",
        "source_sha256": "0a8584b288c8166a59e7f4d6770c64f063a0b7119abb6fc94985e9b0d134390d",
        "content_type": "text/html",
        "bytes": 109769,
        "document_locator": "title='Opel Corsa MY26 – Datenblatt (de-DE)'; section='Motoren und Preise' / 'Electric 115 kW (156 PS) Automatik'",
        "applicable_date": None,
        "applicable_date_note": "No explicit Preisstand/gültig-ab date stated in retrieved HTML; page is MY26 datasheet (retrieved 2026-12-16).",
        "exact_variant_evidence": "Electric 115 kW (156 PS) Automatik listed with DE prices (e.g. 31.490 € Edition, 31.990 € Yes, 32.890 € GS, 34.290 € GS, 36.890 € GSe) on official Opel DE datasheet; page also states 'Electric 51 kWh: 1.544' (Leergewicht) for Electric 51 kWh variant family.",
    },
    "bmw_i4_edrive35_de_preisliste_2026_11": {
        "source_url": "https://www.bmw.de/content/dam/bmw/marketDE/bmw_de/preisliste-bmw4er-grancoupe.pdf.coredownload.inline.pdf",
        "source_sha256": "9dbdd16881fa68756bad274bcdf9ef478ef75536af32061ab50dca7c782e3e1f",
        "content_type": "application/pdf",
        "bytes": 3594376,
        "document_locator": "BMW 4er Gran Coupé Preisliste, cover 'NOVEMBER 2026'; page 2 'Ausgabe 1, 30.09.2026'; page 4 'FAHRZEUGPREISE' i4 table (column 1 i4 eDrive35); page 22 'BATTERIE / LADEN' + 'Antriebsart' (column 1)",
        "applicable_date": "2026-11",
        "applicable_date_note": "Cover states NOVEMBER 2026 (month precision). Page 2 also states 'Ausgabe 1, 30.09.2026' (edition date); the cover month is recorded as the effective month, no day is inferred.",
        "exact_variant_evidence": "p4 'i4 eDrive35' | 'Leistung Gesamtfahrzeugantrieb in kW (PS)1 210 (286)' | 'FAHRZEUGGRUNDPREIS 58.200,–'; p22 'Antriebsart Hinterradantrieb' | 'Energieinhalt Batterie in kWh, Netto 67,1'",
    },
    "bmw_i4_edrive40_de_preisliste_2026_11": {
        "source_url": "https://www.bmw.de/content/dam/bmw/marketDE/bmw_de/preisliste-bmw4er-grancoupe.pdf.coredownload.inline.pdf",
        "source_sha256": "9dbdd16881fa68756bad274bcdf9ef478ef75536af32061ab50dca7c782e3e1f",
        "content_type": "application/pdf",
        "bytes": 3594376,
        "document_locator": "BMW 4er Gran Coupé Preisliste, cover 'NOVEMBER 2026'; page 2 'Ausgabe 1, 30.09.2026'; page 4 'FAHRZEUGPREISE' i4 table (column 2 i4 eDrive40); page 22 'BATTERIE / LADEN' + 'Antriebsart' (column 2)",
        "applicable_date": "2026-11",
        "applicable_date_note": "Cover states NOVEMBER 2026 (month precision). Page 2 also states 'Ausgabe 1, 30.09.2026' (edition date); the cover month is recorded as the effective month, no day is inferred.",
        "exact_variant_evidence": "p4 'i4 eDrive40' | 'Leistung Gesamtfahrzeugantrieb in kW (PS)1 250 (340)' | 'FAHRZEUGGRUNDPREIS 61.300,–'; p22 'Antriebsart Hinterradantrieb' | 'Energieinhalt Batterie in kWh, Netto 81,3'",
    },
    "bmw_i4_xdrive40_de_preisliste_2026_11": {
        "source_url": "https://www.bmw.de/content/dam/bmw/marketDE/bmw_de/preisliste-bmw4er-grancoupe.pdf.coredownload.inline.pdf",
        "source_sha256": "9dbdd16881fa68756bad274bcdf9ef478ef75536af32061ab50dca7c782e3e1f",
        "content_type": "application/pdf",
        "bytes": 3594376,
        "document_locator": "BMW 4er Gran Coupé Preisliste, cover 'NOVEMBER 2026'; page 2 'Ausgabe 1, 30.09.2026'; page 4 'FAHRZEUGPREISE' i4 table (column 3 i4 xDrive40); page 22 'BATTERIE / LADEN' + 'Antriebsart' (column 3)",
        "applicable_date": "2026-11",
        "applicable_date_note": "Cover states NOVEMBER 2026 (month precision). Page 2 also states 'Ausgabe 1, 30.09.2026' (edition date); the cover month is recorded as the effective month, no day is inferred.",
        "exact_variant_evidence": "p4 'i4 xDrive40' | 'Leistung Gesamtfahrzeugantrieb in kW (PS)1 295 (401)' | 'FAHRZEUGGRUNDPREIS 64.800–'; p22 'Antriebsart Allradantrieb' | 'Energieinhalt Batterie in kWh, Netto 81,3'",
    },
    "bmw_i4_m60_xdrive_de_preisliste_2026_11": {
        "source_url": "https://www.bmw.de/content/dam/bmw/marketDE/bmw_de/preisliste-bmw4er-grancoupe.pdf.coredownload.inline.pdf",
        "source_sha256": "9dbdd16881fa68756bad274bcdf9ef478ef75536af32061ab50dca7c782e3e1f",
        "content_type": "application/pdf",
        "bytes": 3594376,
        "document_locator": "BMW 4er Gran Coupé Preisliste, cover 'NOVEMBER 2026'; page 2 'Ausgabe 1, 30.09.2026'; page 4 'FAHRZEUGPREISE' i4 table (column 4 i4 M60 xDrive); page 22 'BATTERIE / LADEN' + 'Antriebsart' (column 4)",
        "applicable_date": "2026-11",
        "applicable_date_note": "Cover states NOVEMBER 2026 (month precision). Page 2 also states 'Ausgabe 1, 30.09.2026' (edition date); the cover month is recorded as the effective month, no day is inferred.",
        "exact_variant_evidence": "p4 'i4 M60 xDrive' | 'Leistung Gesamtfahrzeugantrieb in kW (PS)1 442 (601)' | 'FAHRZEUGGRUNDPREIS 73.700,–'; p22 'Antriebsart Allradantrieb' | 'Energieinhalt Batterie in kWh, Netto 81,1'",
    },
    "peugeot_308_308sw_preisliste_2026_12_01": {
        "source_url": "https://www.peugeot.de/content/dam/peugeot/germany/downloads/Preisliste_308_308_SW.pdf",
        "source_sha256": "34beed76847ac8294320f6215d7bd24a2d22597fb58e8d977fd8d54024ac72f7",
        "content_type": "application/pdf",
        "bytes": 6662252,
        "document_locator": "page 1 '308 / 308 SW / Stand: 01. Dezember 2026 - Änderungen vorbehalten'; page 4 'PREISE 308 SW' row 'Elektromotor 156 (115 kW) — 55-kWh-Batterie'",
        "applicable_date": "2026-12-01",
        "applicable_date_note": "Preisstand/Stand stated on page 1: '01. Dezember2026'.",
        "exact_variant_evidence": "308 SW table row: 'Elektromotor 156 (115 kW) — 55-kWh-Batterie' (BEV, 156 PS / 115 kW, 55 kWh battery) listed with DE prices on official Peugeot DE price list.",
    },
}


# Official BMW Germany i4 list prices (BMW 4er Gran Coupé Preisliste, November 2026 edition).
# Gross "FAHRZEUGGRUNDPREIS" in EUR incl. 19% MwSt., unverbindliche Preisempfehlung ab Werk
# ohne Überführungskosten (page 4), technical values from page 22 of the same document.
BMW_DE_PRICE_SOURCE_URL = "https://www.bmw.de/content/dam/bmw/marketDE/bmw_de/preisliste-bmw4er-grancoupe.pdf.coredownload.inline.pdf"
BMW_DE_PRICE_SOURCE_SHA256 = "9dbdd16881fa68756bad274bcdf9ef478ef75536af32061ab50dca7c782e3e1f"
BMW_DE_PRICES: dict[str, dict[str, Any]] = {
    "bmw.i4.edrive35-gran-coup-210-kw-286-ps.rwd.my2026.bev": {
        "model": "BMW i4 eDrive35 Gran Coupé",
        "drivetrain": "RWD",
        "power_kw": 210,
        "power_ps": 286,
        "battery_net_kwh": 67.1,
        "gross_list_price_eur": 58200.0,
        "column_index": 1,
        "price_excerpt": "i4 eDrive35 ... FAHRZEUGGRUNDPREIS 58.200,–",
        "technical_excerpt": "Antriebsart Hinterradantrieb; Energieinhalt Batterie in kWh, Netto 67,1",
    },
    "bmw.i4.edrive40-gran-coup-250-kw-340-ps.rwd.my2026.bev": {
        "model": "BMW i4 eDrive40 Gran Coupé",
        "drivetrain": "RWD",
        "power_kw": 250,
        "power_ps": 340,
        "battery_net_kwh": 81.3,
        "gross_list_price_eur": 61300.0,
        "column_index": 2,
        "price_excerpt": "i4 eDrive40 ... FAHRZEUGGRUNDPREIS 61.300,–",
        "technical_excerpt": "Antriebsart Hinterradantrieb; Energieinhalt Batterie in kWh, Netto 81,3",
    },
    "bmw.i4.xdrive40-gran-coup-295-kw-401-ps-blockzuordnung-aus-leistung-antrieb.awd.my2026.bev": {
        "model": "BMW i4 xDrive40 Gran Coupé",
        "drivetrain": "AWD",
        "power_kw": 295,
        "power_ps": 401,
        "battery_net_kwh": 81.3,
        "gross_list_price_eur": 64800.0,
        "column_index": 3,
        "price_excerpt": "i4 xDrive40 ... FAHRZEUGGRUNDPREIS 64.800–",
        "technical_excerpt": "Antriebsart Allradantrieb; Energieinhalt Batterie in kWh, Netto 81,3",
    },
    "bmw.i4.m60-xdrive-gran-coup-442-kw-601-ps-nachfolger-des-m50.awd.my2026.bev": {
        "model": "BMW i4 M60 xDrive Gran Coupé",
        "drivetrain": "AWD",
        "power_kw": 442,
        "power_ps": 601,
        "battery_net_kwh": 81.1,
        "gross_list_price_eur": 73700.0,
        "column_index": 4,
        "price_excerpt": "i4 M60 xDrive ... FAHRZEUGGRUNDPREIS 73.700,–",
        "technical_excerpt": "Antriebsart Allradantrieb; Energieinhalt Batterie in kWh, Netto 81,1",
    },
}


# ---------------------------------------------------------------------------
# DACH-008-R3: newly verified official German manufacturer documents.
# Source bytes were downloaded on 2026-12-16 and SHA256-verified. The four PDFs
# cited for confirmed configurations are stored under
# data/research/price_atlas/dach008/artifacts/ so the hashes can be re-verified.
# ---------------------------------------------------------------------------
AS_OF = "2026-12-16"
NEW_OFFICIAL_SOURCES: dict[str, dict[str, Any]] = {
    "cupra_born_de_preisliste_2026_12_15": {
        "source_url": "https://www.cupra.com/content/dam/countries/de/cupra-website/services/kataloge-preislisten/Preisliste_Born_doppel_cars-models-pricelist-K11-NA.pdf",
        "source_sha256": "79b5b7ad96eb0f7e5473b4eecdea1833137bddcabef90b846fff0e83906c4973",
        "bytes": 857235,
        "content_type": "application/pdf",
        "artifact_relpath": "data/research/price_atlas/dach008/artifacts/cupra_born_preisliste_2026-12-15.pdf",
        "applicable_date": "2026-12-15",
        "applicable_date_note": "Cover states PREISLISTE Stand: 15. Dezember 2026 (day precision, stated date).",
        "market": "DE",
    },
    "cupra_tavascan_de_preisliste_2026_10_02": {
        "source_url": "https://www.cupra.com/content/dam/countries/de/cupra-website/services/kataloge-preislisten/Preisliste_Tavascan_doppel_cars-models-pricelist-KR1-NA.pdf",
        "source_sha256": "c722cb88551c26bced01030df53e676993e934b1a2710800e8a329fc16d39bc5",
        "bytes": 755304,
        "content_type": "application/pdf",
        "artifact_relpath": "data/research/price_atlas/dach008/artifacts/cupra_tavascan_preisliste_2026-10-02.pdf",
        "applicable_date": "2026-10-02",
        "applicable_date_note": "Cover states PREISLISTE Stand: 02. Oktober 2026 (day precision, stated date).",
        "market": "DE",
    },
    "skoda_elroq_de_preisliste_2026_10_15": {
        "source_url": "https://www.skoda-auto.de/_doc/0bba92d6-fb41-4dbe-b44b-cf4e0edd8848",
        "source_sha256": "ed5df4bc67a2af7d666464b0df78c402e0db587a7225e7051cb2e1f384df8602",
        "bytes": 755582,
        "content_type": "application/pdf",
        "artifact_relpath": "data/research/price_atlas/dach008/artifacts/skoda_elroq_preisliste_2026-10-15.pdf",
        "applicable_date": "2026-10-15",
        "applicable_date_note": "Page 2 states Stand: 15.10.2026 (day precision, stated date).",
        "market": "DE",
    },
    "skoda_enyaq_de_preisliste_2026_10_15": {
        "source_url": "https://www.skoda-auto.de/_doc/c1847f69-4c0d-45a2-a000-138dbf591d38",
        "source_sha256": "207a7eba1e90570e0f2fde381428beb695dcbcf5320590ed5e7789defcfbef19",
        "bytes": 917315,
        "content_type": "application/pdf",
        "artifact_relpath": "data/research/price_atlas/dach008/artifacts/skoda_enyaq_preisliste_2026-10-15.pdf",
        "applicable_date": "2026-10-15",
        "applicable_date_note": "Pages 2 and 3 state Stand: 15.10.2026 (day precision, stated date).",
        "market": "DE",
    },
}


def _official_evidence(
    *,
    config_id: str,
    source_key: str,
    make: str,
    model: str,
    display_model: str,
    variant_designation: str | None = None,
    power_kw: int,
    power_ps: int,
    battery_pair: tuple[int, int] | None = None,
    drivetrain: str,
    locator: str,
    excerpt: str,
    price_eur: float,
    price_trim: str | None,
    price_type: str,
    price_excerpt: str,
    price_locator: str,
) -> dict[str, Any]:
    src = NEW_OFFICIAL_SOURCES[source_key]
    parts = [f"make={make}", f"model={model}"]
    if variant_designation:
        parts.append(f"variant_designation={variant_designation}")
    parts.append(f"power_kw={power_kw}")
    parts.append(f"power_ps={power_ps}")
    if battery_pair:
        parts.append("battery_kwh=" + "/".join(str(x) for x in battery_pair))
    parts.append(f"drivetrain={drivetrain}")
    parts.append("model_year>=2026")
    return {
        "config_id": config_id,
        "source_key": source_key,
        "make": make,
        "model": model,
        "display_model": display_model,
        "variant_designation": variant_designation,
        "power_kw": power_kw,
        "power_ps": power_ps,
        "battery_pair": battery_pair,
        "drivetrain": drivetrain,
        "min_model_year": 2026,
        "excluded_generations": [],
        "source_url": src["source_url"],
        "source_sha256": src["source_sha256"],
        "applicable_date": src["applicable_date"],
        "locator": locator,
        "excerpt": excerpt,
        "match_basis": "exact_identity_match:" + ",".join(parts),
        "price": {
            "gross_list_price_eur": float(price_eur),
            "trim": price_trim,
            "price_type": price_type,
            "supporting_excerpt": price_excerpt,
            "page_or_locator": price_locator,
        },
    }


_NEW_OFFICIAL_EVIDENCE_LIST: list[dict[str, Any]] = [
    # CUPRA Born Preisliste, Stand 15. Dezember 2026 (DE).
    _official_evidence(
        config_id="cupra.born.elektromotor-psm-140-kw-190-ps-58-61-kwh.rwd.bev",
        source_key="cupra_born_de_preisliste_2026_12_15",
        make="Cupra", model="Born", display_model="CUPRA Born",
        power_kw=140, power_ps=190, battery_pair=(58, 61), drivetrain="RWD",
        locator="CUPRA Born Preisliste, Stand 15. Dezember 2026; page 3 'MOTORISIERUNG / PREIS', CUPRA Born row 'Elektromotor (PSM2) 140 / 190 ... 58/61 kWh'; page 25 'TECHNISCHE DATEN' Antriebsart Heckantrieb",
        excerpt="CUPRA Born Elektromotor (PSM2) 140 / 190 kW/PS, 1-Gang-Automatik, Batterie 58/61 kWh, VERKAUFSPREIS IN EURO INKL. MWST. 39.990,-; Antriebsart Heckantrieb; footnote 3: Bruttopreis inkl. 19% MwSt. zzgl. Ueberfuehrungs- und Zulassungskosten.",
        price_eur=39990.0, price_trim=None,
        price_type="unverbindliche Preisempfehlung inkl. 19% MwSt. (Ausstattungslinie laut Preisliste)",
        price_excerpt="CUPRA Born 140 kW (190 PS) 58/61 kWh: VERKAUFSPREIS IN EURO INKL. MWST. 39.990,-3 (Bruttopreis inkl. 19% MwSt. zzgl. Ueberfuehrungs- und Zulassungskosten).",
        price_locator="page 3 'MOTORISIERUNG / PREIS' (140/190 kW/PS, 58/61 kWh, VERKAUFSPREIS 39.990,-3)",
    ),
    _official_evidence(
        config_id="cupra.born.elektromotor-psm-170-kw-231-ps-79-84-kwh.rwd.bev",
        source_key="cupra_born_de_preisliste_2026_12_15",
        make="Cupra", model="Born", display_model="CUPRA Born",
        power_kw=170, power_ps=231, battery_pair=(79, 84), drivetrain="RWD",
        locator="CUPRA Born Preisliste, Stand 15. Dezember 2026; page 4 'MOTORISIERUNG / PREIS', row 'Elektromotor (PSM) 170 / 231 ... 79/84 kWh'; caption 'CUPRA Born Endurance 170 kW (231 PS) 79 kWh'",
        excerpt="CUPRA Born Endurance 170 kW (231 PS) 79/84 kWh, 1-Gang-Automatik, VERKAUFSPREIS IN EURO INKL. MWST. 45.990,-; footnote 3: Bruttopreis inkl. 19% MwSt.",
        price_eur=45990.0, price_trim=None,
        price_type="unverbindliche Preisempfehlung inkl. 19% MwSt. (Ausstattungslinie laut Preisliste)",
        price_excerpt="CUPRA Born Endurance 170 kW (231 PS) 79/84 kWh: VERKAUFSPREIS IN EURO INKL. MWST. 45.990,-3 (Bruttopreis inkl. 19% MwSt.).",
        price_locator="page 4 'MOTORISIERUNG / PREIS' (170/231 kW/PS, 79/84 kWh, VERKAUFSPREIS 45.990,-3)",
    ),
    _official_evidence(
        config_id="cupra.born.elektromotor-psm-240-kw-326-ps-79-84-kwh.rwd.bev",
        source_key="cupra_born_de_preisliste_2026_12_15",
        make="Cupra", model="Born", display_model="CUPRA Born",
        power_kw=240, power_ps=326, battery_pair=(79, 84), drivetrain="RWD",
        locator="CUPRA Born Preisliste, Stand 15. Dezember 2026; page 5 'MOTORISIERUNG / PREIS', row 'Elektromotor (PSM) 240 / 326 ... 79/84 kWh'; caption 'CUPRA Born VZ 240 kW (326 PS) 79 kWh'",
        excerpt="CUPRA Born VZ 240 kW (326 PS) 79/84 kWh, 1-Gang-Automatik, VERKAUFSPREIS IN EURO INKL. MWST. 50.990,-; footnote 3: Bruttopreis inkl. 19% MwSt.",
        price_eur=50990.0, price_trim=None,
        price_type="unverbindliche Preisempfehlung inkl. 19% MwSt. (Ausstattungslinie laut Preisliste)",
        price_excerpt="CUPRA Born VZ 240 kW (326 PS) 79/84 kWh: VERKAUFSPREIS IN EURO INKL. MWST. 50.990,-3 (Bruttopreis inkl. 19% MwSt.).",
        price_locator="page 5 'MOTORISIERUNG / PREIS' (240/326 kW/PS, 79/84 kWh, VERKAUFSPREIS 50.990,-3)",
    ),
    # CUPRA Tavascan Preisliste, Stand 02. Oktober 2026 (DE).
    _official_evidence(
        config_id="cupra.tavascan.elektromotor-heckantrieb-140-kw-190-ps-58-61-kwh.rwd.bev",
        source_key="cupra_tavascan_de_preisliste_2026_10_02",
        make="Cupra", model="Tavascan", display_model="CUPRA Tavascan",
        power_kw=140, power_ps=190, battery_pair=(58, 61), drivetrain="RWD",
        locator="CUPRA Tavascan Preisliste, Stand 02. Oktober 2026; page 3 'MOTORISIERUNG / PREIS', row 'Elektromotor Heckantrieb 140 / 190 ... 58/61 kWh'",
        excerpt="CUPRA Tavascan Elektromotor Heckantrieb 140 kW (190 PS) 58/61 kWh, 1-Gang-Automatik, VERKAUFSPREIS IN EURO INKL. MWST. 49.900,-; footnote 2: Bruttopreis inkl. 19% MwSt.",
        price_eur=49900.0, price_trim=None,
        price_type="unverbindliche Preisempfehlung inkl. 19% MwSt. (Ausstattungslinie laut Preisliste)",
        price_excerpt="CUPRA Tavascan 140 kW (190 PS) 58/61 kWh: VERKAUFSPREIS IN EURO INKL. MWST. 49.900,-2 (Bruttopreis inkl. 19% MwSt.).",
        price_locator="page 3 'MOTORISIERUNG / PREIS' (140/190 kW/PS, 58/61 kWh, VERKAUFSPREIS 49.900,-2)",
    ),
    _official_evidence(
        config_id="cupra.tavascan.elektromotor-heckantrieb-210-kw-286-ps-77-82-kwh.rwd.bev",
        source_key="cupra_tavascan_de_preisliste_2026_10_02",
        make="Cupra", model="Tavascan", display_model="CUPRA Tavascan",
        power_kw=210, power_ps=286, battery_pair=(77, 82), drivetrain="RWD",
        locator="CUPRA Tavascan Preisliste, Stand 02. Oktober 2026; page 4 'MOTORISIERUNG / PREIS', row 'Elektromotor Heckantrieb 210 / 286 ... 77/82 kWh'",
        excerpt="CUPRA Tavascan Elektromotor Heckantrieb 210 kW (286 PS) 77/82 kWh, 1-Gang-Automatik, VERKAUFSPREIS IN EURO INKL. MWST. 54.400,-; footnote 3: Bruttopreis inkl. 19% MwSt.",
        price_eur=54400.0, price_trim=None,
        price_type="unverbindliche Preisempfehlung inkl. 19% MwSt. (Ausstattungslinie laut Preisliste)",
        price_excerpt="CUPRA Tavascan 210 kW (286 PS) 77/82 kWh: VERKAUFSPREIS IN EURO INKL. MWST. 54.400,-3 (Bruttopreis inkl. 19% MwSt.).",
        price_locator="page 4 'MOTORISIERUNG / PREIS' (210/286 kW/PS, 77/82 kWh, VERKAUFSPREIS 54.400,-3)",
    ),
    _official_evidence(
        config_id="cupra.tavascan.elektromotor-4drive-250-kw-340-ps-77-82-kwh.awd.bev",
        source_key="cupra_tavascan_de_preisliste_2026_10_02",
        make="Cupra", model="Tavascan", display_model="CUPRA Tavascan",
        power_kw=250, power_ps=340, battery_pair=(77, 82), drivetrain="AWD",
        locator="CUPRA Tavascan Preisliste, Stand 02. Oktober 2026; page 6 'MOTORISIERUNG / PREIS', row 'Elektromotor 4Drive 250 / 340 ... 77/82 kWh'; caption 'CUPRA Tavascan VZ 4Drive, 250 kW (340 PS) 77 kWh'",
        excerpt="CUPRA Tavascan VZ 4Drive 250 kW (340 PS) 77/82 kWh, 1-Gang-Automatik, VERKAUFSPREIS IN EURO INKL. MWST. 58.950,-; footnote 3: Bruttopreis inkl. 19% MwSt.",
        price_eur=58950.0, price_trim=None,
        price_type="unverbindliche Preisempfehlung inkl. 19% MwSt. (Ausstattungslinie laut Preisliste)",
        price_excerpt="CUPRA Tavascan VZ 4Drive 250 kW (340 PS) 77/82 kWh: VERKAUFSPREIS IN EURO INKL. MWST. 58.950,-3 (Bruttopreis inkl. 19% MwSt.).",
        price_locator="page 6 'MOTORISIERUNG / PREIS' (250/340 kW/PS, 77/82 kWh, VERKAUFSPREIS 58.950,-3)",
    ),
    # SKODA Elroq Preis- und Ausstattungsuebersicht, Stand 15.10.2026 (DE).
    _official_evidence(
        config_id="skoda.elroq-85-77-kwh-net-210-kw-max-89-kw-30-min-my2026.standard.bev",
        source_key="skoda_elroq_de_preisliste_2026_10_15",
        make="Skoda", model="Elroq", display_model="Skoda Elroq", variant_designation="85",
        power_kw=210, power_ps=286, battery_pair=None, drivetrain="RWD",
        locator="Skoda Elroq Preis- und Ausstattungsuebersicht, Stand 15.10.2026; page 2 'Modellvarianten und Preise' row 'Elroq 85 210 kW (286 PS) Heck Automatik', Selection 46.890,-",
        excerpt="Elroq 85 210 kW (286 PS) Heck Automatik: Selection 46.890,- (unverbindliche Preisempfehlung inkl. 19% MwSt., Stand 15.10.2026). Battery kWh is not stated in this price list row; identity is matched on exact model, variant designation 85, power and drivetrain.",
        price_eur=46890.0, price_trim="Selection",
        price_type="unverbindliche Preisempfehlung inkl. 19% MwSt. (niedrigste Ausstattungslinie Selection)",
        price_excerpt="Elroq 85 210 kW (286 PS) Heck Automatik: Selection 46.890,- EUR (inkl. 19% MwSt., Stand 15.10.2026).",
        price_locator="page 2 'Modellvarianten und Preise', Elroq 85 row, column Selection",
    ),
    _official_evidence(
        config_id="skoda.elroq.bev-210-kw-286-ps-heck-85.rwd.bev",
        source_key="skoda_elroq_de_preisliste_2026_10_15",
        make="Skoda", model="Elroq", display_model="Skoda Elroq", variant_designation="85",
        power_kw=210, power_ps=286, battery_pair=None, drivetrain="RWD",
        locator="Skoda Elroq Preis- und Ausstattungsuebersicht, Stand 15.10.2026; page 2 'Modellvarianten und Preise' row 'Elroq 85 210 kW (286 PS) Heck Automatik', Selection 46.890,-",
        excerpt="Elroq 85 210 kW (286 PS) Heck Automatik: Selection 46.890,- (unverbindliche Preisempfehlung inkl. 19% MwSt., Stand 15.10.2026).",
        price_eur=46890.0, price_trim="Selection",
        price_type="unverbindliche Preisempfehlung inkl. 19% MwSt. (niedrigste Ausstattungslinie Selection)",
        price_excerpt="Elroq 85 210 kW (286 PS) Heck Automatik: Selection 46.890,- EUR (inkl. 19% MwSt., Stand 15.10.2026).",
        price_locator="page 2 'Modellvarianten und Preise', Elroq 85 row, column Selection",
    ),
    _official_evidence(
        config_id="skoda.elroq.bev-220-kw-299-ps-allrad-85x.awd.bev",
        source_key="skoda_elroq_de_preisliste_2026_10_15",
        make="Skoda", model="Elroq", display_model="Skoda Elroq", variant_designation="85x",
        power_kw=220, power_ps=299, battery_pair=None, drivetrain="AWD",
        locator="Skoda Elroq Preis- und Ausstattungsuebersicht, Stand 15.10.2026; page 2 'Modellvarianten und Preise' row 'Elroq 85x 220 kW (299 PS) Allrad Automatik', Selection 49.190,-",
        excerpt="Elroq 85x 220 kW (299 PS) Allrad Automatik: Selection 49.190,- (unverbindliche Preisempfehlung inkl. 19% MwSt., Stand 15.10.2026).",
        price_eur=49190.0, price_trim="Selection",
        price_type="unverbindliche Preisempfehlung inkl. 19% MwSt. (niedrigste Ausstattungslinie Selection)",
        price_excerpt="Elroq 85x 220 kW (299 PS) Allrad Automatik: Selection 49.190,- EUR (inkl. 19% MwSt., Stand 15.10.2026).",
        price_locator="page 2 'Modellvarianten und Preise', Elroq 85x row, column Selection",
    ),
    _official_evidence(
        config_id="skoda.elroq.bev-250-kw-340-ps-allrad-rs.awd.bev",
        source_key="skoda_elroq_de_preisliste_2026_10_15",
        make="Skoda", model="Elroq", display_model="Skoda Elroq", variant_designation="RS",
        power_kw=250, power_ps=340, battery_pair=None, drivetrain="AWD",
        locator="Skoda Elroq Preis- und Ausstattungsuebersicht, Stand 15.10.2026; page 2 'Modellvarianten und Preise' row 'Elroq RS 250 kW (340 PS) Allrad Automatik', RS 55.240,-",
        excerpt="Elroq RS 250 kW (340 PS) Allrad Automatik: RS 55.240,- (unverbindliche Preisempfehlung inkl. 19% MwSt., Stand 15.10.2026).",
        price_eur=55240.0, price_trim="RS",
        price_type="unverbindliche Preisempfehlung inkl. 19% MwSt. (Ausstattungslinie RS)",
        price_excerpt="Elroq RS 250 kW (340 PS) Allrad Automatik: RS 55.240,- EUR (inkl. 19% MwSt., Stand 15.10.2026).",
        price_locator="page 2 'Modellvarianten und Preise', Elroq RS row, column RS",
    ),
    # SKODA Enyaq / Enyaq Coupe Preis- und Ausstattungsuebersicht, Stand 15.10.2026 (DE).
    _official_evidence(
        config_id="skoda.enyaq.bev-140-kw-190-ps-1-elektromotor-60.bev",
        source_key="skoda_enyaq_de_preisliste_2026_10_15",
        make="Skoda", model="Enyaq", display_model="Skoda Enyaq", variant_designation="60",
        power_kw=140, power_ps=190, battery_pair=None, drivetrain="RWD",
        locator="Skoda Enyaq und Enyaq Coupe Preisliste, Stand 15.10.2026; page 2 'Enyaq Modellvarianten und Preise' row 'Enyaq 60 (1 Elektromotor) 140 kW (190 PS)', Essence 43.490,-",
        excerpt="Enyaq 60 (1 Elektromotor) 140 kW (190 PS) 1-Gang (EV): Essence 43.490,- (unverbindliche Preisempfehlung inkl. 19% MwSt., Stand 15.10.2026).",
        price_eur=43490.0, price_trim="Essence",
        price_type="unverbindliche Preisempfehlung inkl. 19% MwSt. (niedrigste Ausstattungslinie Essence)",
        price_excerpt="Enyaq 60 (1 Elektromotor) 140 kW (190 PS): Essence 43.490,- EUR (inkl. 19% MwSt., Stand 15.10.2026).",
        price_locator="page 2 'Enyaq' table, Enyaq 60 row, column Essence",
    ),
    _official_evidence(
        config_id="skoda.enyaq.85-rwd.bev",
        source_key="skoda_enyaq_de_preisliste_2026_10_15",
        make="Skoda", model="Enyaq", display_model="Skoda Enyaq", variant_designation="85",
        power_kw=210, power_ps=286, battery_pair=None, drivetrain="RWD",
        locator="Skoda Enyaq und Enyaq Coupe Preisliste, Stand 15.10.2026; page 2 'Enyaq Modellvarianten und Preise' row 'Enyaq 85 (1 Elektromotor) 210 kW (286 PS)', Selection 50.990,-",
        excerpt="Enyaq 85 (1 Elektromotor) 210 kW (286 PS) 1-Gang (EV): Selection 50.990,- (unverbindliche Preisempfehlung inkl. 19% MwSt., Stand 15.10.2026).",
        price_eur=50990.0, price_trim="Selection",
        price_type="unverbindliche Preisempfehlung inkl. 19% MwSt. (niedrigste Ausstattungslinie Selection)",
        price_excerpt="Enyaq 85 (1 Elektromotor) 210 kW (286 PS): Selection 50.990,- EUR (inkl. 19% MwSt., Stand 15.10.2026).",
        price_locator="page 2 'Enyaq' table, Enyaq 85 row, column Selection",
    ),
    _official_evidence(
        config_id="skoda.enyaq.85x-awd.bev",
        source_key="skoda_enyaq_de_preisliste_2026_10_15",
        make="Skoda", model="Enyaq", display_model="Skoda Enyaq", variant_designation="85x",
        power_kw=220, power_ps=299, battery_pair=None, drivetrain="AWD",
        locator="Skoda Enyaq und Enyaq Coupe Preisliste, Stand 15.10.2026; page 2 'Enyaq Modellvarianten und Preise' row 'Enyaq 85x (2 Elektromotoren) 220 kW (299 PS)', Selection 53.790,-",
        excerpt="Enyaq 85x (2 Elektromotoren) 220 kW (299 PS) 2x 1-Gang (EV): Selection 53.790,- (unverbindliche Preisempfehlung inkl. 19% MwSt., Stand 15.10.2026).",
        price_eur=53790.0, price_trim="Selection",
        price_type="unverbindliche Preisempfehlung inkl. 19% MwSt. (niedrigste Ausstattungslinie Selection)",
        price_excerpt="Enyaq 85x (2 Elektromotoren) 220 kW (299 PS): Selection 53.790,- EUR (inkl. 19% MwSt., Stand 15.10.2026).",
        price_locator="page 2 'Enyaq' table, Enyaq 85x row, column Selection",
    ),
    _official_evidence(
        config_id="skoda.enyaq.bev-250-kw-340-ps-2-elektromotoren-rs.bev",
        source_key="skoda_enyaq_de_preisliste_2026_10_15",
        make="Skoda", model="Enyaq", display_model="Skoda Enyaq", variant_designation="RS",
        power_kw=250, power_ps=340, battery_pair=None, drivetrain="AWD",
        locator="Skoda Enyaq und Enyaq Coupe Preisliste, Stand 15.10.2026; page 2 'Enyaq Modellvarianten und Preise' row 'Enyaq RS (2 Elektromotoren) 250 kW (340 PS)', RS 59.440,-",
        excerpt="Enyaq RS (2 Elektromotoren) 250 kW (340 PS) 2x 1-Gang (EV): RS 59.440,- (unverbindliche Preisempfehlung inkl. 19% MwSt., Stand 15.10.2026).",
        price_eur=59440.0, price_trim="RS",
        price_type="unverbindliche Preisempfehlung inkl. 19% MwSt. (Ausstattungslinie RS)",
        price_excerpt="Enyaq RS (2 Elektromotoren) 250 kW (340 PS): RS 59.440,- EUR (inkl. 19% MwSt., Stand 15.10.2026).",
        price_locator="page 2 'Enyaq' table, Enyaq RS row, column RS",
    ),
    _official_evidence(
        config_id="skoda.enyaq.gen2-facelift-2025.85.rwd.suv.my2026.bev",
        source_key="skoda_enyaq_de_preisliste_2026_10_15",
        make="Skoda", model="Enyaq", display_model="Skoda Enyaq", variant_designation="85",
        power_kw=210, power_ps=286, battery_pair=None, drivetrain="RWD",
        locator="Skoda Enyaq und Enyaq Coupe Preisliste, Stand 15.10.2026; page 2 'Enyaq Modellvarianten und Preise' row 'Enyaq 85 (1 Elektromotor) 210 kW (286 PS)', Selection 50.990,-",
        excerpt="Enyaq 85 (1 Elektromotor) 210 kW (286 PS) 1-Gang (EV): Selection 50.990,- (unverbindliche Preisempfehlung inkl. 19% MwSt., Stand 15.10.2026).",
        price_eur=50990.0, price_trim="Selection",
        price_type="unverbindliche Preisempfehlung inkl. 19% MwSt. (niedrigste Ausstattungslinie Selection)",
        price_excerpt="Enyaq 85 (1 Elektromotor) 210 kW (286 PS): Selection 50.990,- EUR (inkl. 19% MwSt., Stand 15.10.2026).",
        price_locator="page 2 'Enyaq' table, Enyaq 85 row, column Selection",
    ),
    _official_evidence(
        config_id="skoda.enyaq.gen2-facelift-2025.rs.awd.suv.my2026.bev",
        source_key="skoda_enyaq_de_preisliste_2026_10_15",
        make="Skoda", model="Enyaq", display_model="Skoda Enyaq", variant_designation="RS",
        power_kw=250, power_ps=340, battery_pair=None, drivetrain="AWD",
        locator="Skoda Enyaq und Enyaq Coupe Preisliste, Stand 15.10.2026; page 2 'Enyaq Modellvarianten und Preise' row 'Enyaq RS (2 Elektromotoren) 250 kW (340 PS)', RS 59.440,-",
        excerpt="Enyaq RS (2 Elektromotoren) 250 kW (340 PS) 2x 1-Gang (EV): RS 59.440,- (unverbindliche Preisempfehlung inkl. 19% MwSt., Stand 15.10.2026).",
        price_eur=59440.0, price_trim="RS",
        price_type="unverbindliche Preisempfehlung inkl. 19% MwSt. (Ausstattungslinie RS)",
        price_excerpt="Enyaq RS (2 Elektromotoren) 250 kW (340 PS): RS 59.440,- EUR (inkl. 19% MwSt., Stand 15.10.2026).",
        price_locator="page 2 'Enyaq' table, Enyaq RS row, column RS",
    ),
    _official_evidence(
        config_id="skoda.enyaq-coupe.bev-140-kw-190-ps-1-elektromotor-60.bev",
        source_key="skoda_enyaq_de_preisliste_2026_10_15",
        make="Skoda", model="Enyaq Coupe", display_model="Skoda Enyaq Coupe", variant_designation="60",
        power_kw=140, power_ps=190, battery_pair=None, drivetrain="RWD",
        locator="Skoda Enyaq und Enyaq Coupe Preisliste, Stand 15.10.2026; page 3 'Enyaq Coupe Modellvarianten und Preise' row 'Enyaq Coupe 60 (1 Elektromotor) 140 kW (190 PS)', Selection 48.990,-",
        excerpt="Enyaq Coupe 60 (1 Elektromotor) 140 kW (190 PS) 1-Gang (EV): Selection 48.990,- (unverbindliche Preisempfehlung inkl. 19% MwSt., Stand 15.10.2026).",
        price_eur=48990.0, price_trim="Selection",
        price_type="unverbindliche Preisempfehlung inkl. 19% MwSt. (niedrigste Ausstattungslinie Selection)",
        price_excerpt="Enyaq Coupe 60 (1 Elektromotor) 140 kW (190 PS): Selection 48.990,- EUR (inkl. 19% MwSt., Stand 15.10.2026).",
        price_locator="page 3 'Enyaq Coupe' table, row Enyaq Coupe 60, column Selection",
    ),
    _official_evidence(
        config_id="skoda.enyaq-coupe.bev-210-kw-286-ps-1-elektromotor-85.bev",
        source_key="skoda_enyaq_de_preisliste_2026_10_15",
        make="Skoda", model="Enyaq Coupe", display_model="Skoda Enyaq Coupe", variant_designation="85",
        power_kw=210, power_ps=286, battery_pair=None, drivetrain="RWD",
        locator="Skoda Enyaq und Enyaq Coupe Preisliste, Stand 15.10.2026; page 3 'Enyaq Coupe Modellvarianten und Preise' row 'Enyaq Coupe 85 (1 Elektromotor) 210 kW (286 PS)', Selection 53.690,-",
        excerpt="Enyaq Coupe 85 (1 Elektromotor) 210 kW (286 PS) 1-Gang (EV): Selection 53.690,- (unverbindliche Preisempfehlung inkl. 19% MwSt., Stand 15.10.2026).",
        price_eur=53690.0, price_trim="Selection",
        price_type="unverbindliche Preisempfehlung inkl. 19% MwSt. (niedrigste Ausstattungslinie Selection)",
        price_excerpt="Enyaq Coupe 85 (1 Elektromotor) 210 kW (286 PS): Selection 53.690,- EUR (inkl. 19% MwSt., Stand 15.10.2026).",
        price_locator="page 3 'Enyaq Coupe' table, row Enyaq Coupe 85, column Selection",
    ),
    _official_evidence(
        config_id="skoda.enyaq-coupe.bev-220-kw-299-ps-2-elektromotoren-85x.bev",
        source_key="skoda_enyaq_de_preisliste_2026_10_15",
        make="Skoda", model="Enyaq Coupe", display_model="Skoda Enyaq Coupe", variant_designation="85x",
        power_kw=220, power_ps=299, battery_pair=None, drivetrain="AWD",
        locator="Skoda Enyaq und Enyaq Coupe Preisliste, Stand 15.10.2026; page 3 'Enyaq Coupe Modellvarianten und Preise' row 'Enyaq Coupe 85x (2 Elektromotoren) 220 kW (299 PS)', Selection 56.490,-",
        excerpt="Enyaq Coupe 85x (2 Elektromotoren) 220 kW (299 PS) 2x 1-Gang (EV): Selection 56.490,- (unverbindliche Preisempfehlung inkl. 19% MwSt., Stand 15.10.2026).",
        price_eur=56490.0, price_trim="Selection",
        price_type="unverbindliche Preisempfehlung inkl. 19% MwSt. (niedrigste Ausstattungslinie Selection)",
        price_excerpt="Enyaq Coupe 85x (2 Elektromotoren) 220 kW (299 PS): Selection 56.490,- EUR (inkl. 19% MwSt., Stand 15.10.2026).",
        price_locator="page 3 'Enyaq Coupe' table, row Enyaq Coupe 85x, column Selection",
    ),
    _official_evidence(
        config_id="skoda.enyaq-coupe.bev-250-kw-340-ps-2-elektromotoren-rs.bev",
        source_key="skoda_enyaq_de_preisliste_2026_10_15",
        make="Skoda", model="Enyaq Coupe", display_model="Skoda Enyaq Coupe", variant_designation="RS",
        power_kw=250, power_ps=340, battery_pair=None, drivetrain="AWD",
        locator="Skoda Enyaq und Enyaq Coupe Preisliste, Stand 15.10.2026; page 3 'Enyaq Coupe Modellvarianten und Preise' row 'Enyaq Coupe RS (2 Elektromotoren) 250 kW (340 PS)', RS 62.140,-",
        excerpt="Enyaq Coupe RS (2 Elektromotoren) 250 kW (340 PS) 2x 1-Gang (EV): RS 62.140,- (unverbindliche Preisempfehlung inkl. 19% MwSt., Stand 15.10.2026).",
        price_eur=62140.0, price_trim="RS",
        price_type="unverbindliche Preisempfehlung inkl. 19% MwSt. (Ausstattungslinie RS)",
        price_excerpt="Enyaq Coupe RS (2 Elektromotoren) 250 kW (340 PS): RS 62.140,- EUR (inkl. 19% MwSt., Stand 15.10.2026).",
        price_locator="page 3 'Enyaq Coupe' table, row Enyaq Coupe RS, column RS",
    ),
    _official_evidence(
        config_id="skoda.enyaq-coupe.gen2-facelift-2025.85.rwd.suv.my2026.bev",
        source_key="skoda_enyaq_de_preisliste_2026_10_15",
        make="Skoda", model="Enyaq Coupe", display_model="Skoda Enyaq Coupe", variant_designation="85",
        power_kw=210, power_ps=286, battery_pair=None, drivetrain="RWD",
        locator="Skoda Enyaq und Enyaq Coupe Preisliste, Stand 15.10.2026; page 3 'Enyaq Coupe Modellvarianten und Preise' row 'Enyaq Coupe 85 (1 Elektromotor) 210 kW (286 PS)', Selection 53.690,-",
        excerpt="Enyaq Coupe 85 (1 Elektromotor) 210 kW (286 PS) 1-Gang (EV): Selection 53.690,- (unverbindliche Preisempfehlung inkl. 19% MwSt., Stand 15.10.2026).",
        price_eur=53690.0, price_trim="Selection",
        price_type="unverbindliche Preisempfehlung inkl. 19% MwSt. (niedrigste Ausstattungslinie Selection)",
        price_excerpt="Enyaq Coupe 85 (1 Elektromotor) 210 kW (286 PS): Selection 53.690,- EUR (inkl. 19% MwSt., Stand 15.10.2026).",
        price_locator="page 3 'Enyaq Coupe' table, row Enyaq Coupe 85, column Selection",
    ),
    _official_evidence(
        config_id="skoda.enyaq-coupe.gen2-facelift-2025.rs.awd.suv.my2026.bev",
        source_key="skoda_enyaq_de_preisliste_2026_10_15",
        make="Skoda", model="Enyaq Coupe", display_model="Skoda Enyaq Coupe", variant_designation="RS",
        power_kw=250, power_ps=340, battery_pair=None, drivetrain="AWD",
        locator="Skoda Enyaq und Enyaq Coupe Preisliste, Stand 15.10.2026; page 3 'Enyaq Coupe Modellvarianten und Preise' row 'Enyaq Coupe RS (2 Elektromotoren) 250 kW (340 PS)', RS 62.140,-",
        excerpt="Enyaq Coupe RS (2 Elektromotoren) 250 kW (340 PS) 2x 1-Gang (EV): RS 62.140,- (unverbindliche Preisempfehlung inkl. 19% MwSt., Stand 15.10.2026).",
        price_eur=62140.0, price_trim="RS",
        price_type="unverbindliche Preisempfehlung inkl. 19% MwSt. (Ausstattungslinie RS)",
        price_excerpt="Enyaq Coupe RS (2 Elektromotoren) 250 kW (340 PS): RS 62.140,- EUR (inkl. 19% MwSt., Stand 15.10.2026).",
        price_locator="page 3 'Enyaq Coupe' table, row Enyaq Coupe RS, column RS",
    ),
]
NEW_DE_OFFICIAL_EVIDENCE_BY_CONFIG: dict[str, dict[str, Any]] = {
    e["config_id"]: e for e in _NEW_OFFICIAL_EVIDENCE_LIST
}
if len(NEW_DE_OFFICIAL_EVIDENCE_BY_CONFIG) != len(_NEW_OFFICIAL_EVIDENCE_LIST):
    raise RuntimeError("duplicate config_id in NEW_DE_OFFICIAL_EVIDENCE")


# Research attempt ledger for every manufacturer represented in the worklist.
# Outcomes were observed on 2026-12-16 (HTTP GET/HEAD against the official
# German domain; PDFs fetched separately where noted).
_ATTEMPT_ROWS: list[tuple[str, str, Any, str, bool, str]] = [
    ("Abarth", "https://www.abarth.de/", 403, "http_403", True, "Official German site returned HTTP 403."),
    ("Alpine", "https://www.alpinecars.de/", 200, "http_200_reachable_no_verified_variant_evidence", False, "Official German site reachable; no exact-variant German price list/technical document verified for the unresolved records."),
    ("Audi", "https://www.audi.de/", 403, "http_403", True, "Official German site returned HTTP 403; repository b013 Audi PDFs are Austrian-market lists and are excluded."),
    ("BMW", "https://www.bmw.de/", None, "network_timeout", True, "Official German site/PDF fetch timed out; existing four BMW i4 German records and evidence retained."),
    ("BYD", "https://www.byd.com/de", 200, "http_200_reachable_no_verified_variant_evidence", False, "Official German site reachable; no exact-variant German price list/technical document verified for the unresolved records."),
    ("Citroen", "https://www.citroen.de/", 403, "http_403", True, "Official German site returned HTTP 403."),
    ("Cupra", "https://www.cupra.de/", 200, "official_german_price_list_verified", False, "Official Cupra Germany price-list page reachable; Born and Tavascan German price lists retrieved and SHA256-verified."),
    ("DS Automobiles", "https://www.dsautomobiles.de/", 403, "http_403", True, "Official German site returned HTTP 403."),
    ("Dongfeng", "https://www.dongfeng-global.com/", 200, "http_200_reachable_no_verified_variant_evidence", False, "Global site reachable; no German official model/price document verified."),
    ("EXEED", "https://www.exeed.de/", None, "tls_error", True, "TLS handshake error contacting official German site."),
    ("Fiat", "https://www.fiat.de/", 403, "http_403", True, "Official German site returned HTTP 403."),
    ("Ford", "https://www.ford.de/", None, "network_timeout", True, "Official German site timed out."),
    ("JAECOO", "https://www.jaecoo.de/", None, "tls_error", True, "TLS handshake failure contacting official German site."),
    ("Jeep", "https://www.jeep.de/", 403, "http_403", True, "Official German site returned HTTP 403."),
    ("KGM", "https://www.kgm-motors.de/", None, "dns_error", True, "DNS lookup failed for official German domain."),
    ("Kia", "https://www.kia.de/", 200, "official_german_price_list_no_exact_identity_match", False, "Kia Germany EV3 price list (Stand 1. Oktober 2026) retrieved and checked; Niro EV PDF URL returned HTTP 404; no exact identity match for the three remaining records."),
    ("Lancia", "https://www.lancia.de/", 403, "http_403", True, "Official German site returned HTTP 403."),
    ("Leapmotor", "https://www.leapmotor.de/", None, "tls_error", True, "TLS handshake failure contacting official German site."),
    ("Lotus", "https://www.lotuscars.com/de-de", 200, "http_200_reachable_no_verified_variant_evidence", False, "Official German site reachable; no exact-variant German price list/technical document verified for the unresolved records."),
    ("MG", "https://www.mgmotor.de/", 200, "http_200_reachable_no_verified_variant_evidence", False, "Official German site reachable; no exact-variant German price list/technical document verified for the unresolved records."),
    ("MINI", "https://www.mini.de/", None, "network_timeout", True, "Official German site timed out."),
    ("Mercedes-Benz", "https://www.mercedes-benz.de/", 403, "http_403", True, "Official German site returned HTTP 403."),
    ("Nissan", "https://www.nissan.de/", 200, "http_200_reachable_no_verified_variant_evidence", False, "Official German site reachable; no exact-variant German price list/technical document verified for the unresolved records."),
    ("Opel", "https://www.opel.de/", 403, "http_403", True, "Official German site returned HTTP 403; existing Opel Corsa German evidence retained."),
    ("Peugeot", "https://www.peugeot.de/", 403, "http_403", True, "Official German site returned HTTP 403; existing Peugeot 308 SW German evidence retained."),
    ("Polestar", "https://www.polestar.com/de/", 200, "http_200_reachable_no_verified_variant_evidence", False, "Official German site reachable; no exact-variant German price list/technical document verified for the unresolved record."),
    ("Porsche", "https://www.porsche.com/germany/", 403, "http_403", True, "Official German site returned HTTP 403."),
    ("Renault", "https://www.renault.de/", 200, "http_200_reachable_no_verified_variant_evidence", False, "Official German site reachable; no exact-variant German price list/technical document verified for the unresolved records."),
    ("Rimac", "https://www.rimac-automobili.com/", 200, "http_200_reachable_no_verified_variant_evidence", False, "Official site reachable; no German official model/price document verified."),
    ("Rolls-Royce", "https://www.rolls-roycemotorcars.com/de-de", None, "network_timeout", True, "Official German site timed out."),
    ("Skoda", "https://www.skoda-auto.de/", 200, "official_german_price_list_verified", False, "Official Skoda Germany price list page reachable; Elroq and Enyaq/Enyaq Coupe German price lists (Stand 15.10.2026) retrieved and SHA256-verified."),
    ("Suzuki", "https://www.suzuki.de/", 200, "http_200_reachable_no_verified_variant_evidence", False, "Official German site reachable; no exact-variant German price list/technical document verified for the unresolved records."),
    ("Tesla", "https://www.tesla.com/de_de", 403, "http_403", True, "Official German site returned HTTP 403."),
    ("Toyota", "https://www.toyota.de/", 200, "http_200_reachable_no_verified_variant_evidence", False, "Official German site reachable; no exact-variant German price list/technical document verified for the unresolved records."),
    ("Volkswagen", "https://www.volkswagen.de/", 200, "http_200_reachable_no_verified_variant_evidence", False, "Official German site reachable; model pages show line-ups/prices but no exact-variant price-list document was verified for the unresolved records."),
    ("XPeng", "https://www.xpeng.com/de", 200, "http_200_reachable_no_verified_variant_evidence", False, "Official German site reachable; no exact-variant German price list/technical document verified for the unresolved records."),
    ("smart", "https://www.smart.com/de/de/", 200, "http_200_reachable_no_verified_variant_evidence", False, "Official German site reachable; no exact-variant German price list/technical document verified for the unresolved records."),
]
ATTEMPT_OUTCOME_LABELS = {
    "http_403": "HTTP 403 blocked",
    "network_timeout": "network timeout",
    "tls_error": "TLS handshake error",
    "dns_error": "DNS error",
    "http_200_reachable_no_verified_variant_evidence": "HTTP 200 reachable, no verified exact-variant primary document retrieved",
    "official_german_price_list_verified": "official German price list retrieved and verified",
    "official_german_price_list_no_exact_identity_match": "official German price list retrieved, no exact identity match",
}
RESEARCH_ATTEMPTS: dict[str, dict[str, Any]] = {}
for _make, _url, _status, _outcome, _blocked, _note in _ATTEMPT_ROWS:
    RESEARCH_ATTEMPTS[_make] = {
        "manufacturer": _make,
        "official_german_url": _url,
        "http_status": _status,
        "outcome": _outcome,
        "outcome_label": ATTEMPT_OUTCOME_LABELS[_outcome],
        "network_blocked": _blocked,
        "note": _note,
        "attempted_at": AS_OF,
        "attempted_urls": [_url],
        "documents_checked": [],
    }
RESEARCH_ATTEMPTS["Cupra"].update({
    "official_german_url": "https://www.cupra.com/de-de/services/kataloge-preislisten",
    "attempted_urls": [
        "https://www.cupra.com/de-de/services/kataloge-preislisten",
        NEW_OFFICIAL_SOURCES["cupra_born_de_preisliste_2026_12_15"]["source_url"],
        NEW_OFFICIAL_SOURCES["cupra_tavascan_de_preisliste_2026_10_02"]["source_url"],
    ],
    "documents_checked": [
        {"source_key": "cupra_born_de_preisliste_2026_12_15", "source_url": NEW_OFFICIAL_SOURCES["cupra_born_de_preisliste_2026_12_15"]["source_url"], "source_sha256": NEW_OFFICIAL_SOURCES["cupra_born_de_preisliste_2026_12_15"]["source_sha256"], "effective_date": "2026-12-15", "result": "used_for_exact_identity_matches"},
        {"source_key": "cupra_tavascan_de_preisliste_2026_10_02", "source_url": NEW_OFFICIAL_SOURCES["cupra_tavascan_de_preisliste_2026_10_02"]["source_url"], "source_sha256": NEW_OFFICIAL_SOURCES["cupra_tavascan_de_preisliste_2026_10_02"]["source_sha256"], "effective_date": "2026-10-02", "result": "used_for_exact_identity_matches"},
    ],
})
RESEARCH_ATTEMPTS["Skoda"].update({
    "official_german_url": "https://www.skoda-auto.de/service/pdf-broschueren",
    "attempted_urls": [
        "https://www.skoda-auto.de/service/pdf-broschueren",
        NEW_OFFICIAL_SOURCES["skoda_elroq_de_preisliste_2026_10_15"]["source_url"],
        NEW_OFFICIAL_SOURCES["skoda_enyaq_de_preisliste_2026_10_15"]["source_url"],
    ],
    "documents_checked": [
        {"source_key": "skoda_elroq_de_preisliste_2026_10_15", "source_url": NEW_OFFICIAL_SOURCES["skoda_elroq_de_preisliste_2026_10_15"]["source_url"], "source_sha256": NEW_OFFICIAL_SOURCES["skoda_elroq_de_preisliste_2026_10_15"]["source_sha256"], "effective_date": "2026-10-15", "result": "used_for_exact_identity_matches"},
        {"source_key": "skoda_enyaq_de_preisliste_2026_10_15", "source_url": NEW_OFFICIAL_SOURCES["skoda_enyaq_de_preisliste_2026_10_15"]["source_url"], "source_sha256": NEW_OFFICIAL_SOURCES["skoda_enyaq_de_preisliste_2026_10_15"]["source_sha256"], "effective_date": "2026-10-15", "result": "used_for_exact_identity_matches"},
    ],
})
RESEARCH_ATTEMPTS["Kia"].update({
    "attempted_urls": [
        "https://www.kia.de/",
        "https://www.kia.com/content/dam/kwcms/kme/de/de/assets/contents/utility/Preisliste/Kia-Germany-EV3-Preisliste.pdf",
        "https://www.kia.com/content/dam/kwcms/kme/de/de/assets/contents/utility/Preisliste/Kia-Germany-Niro-EV-Preisliste.pdf",
    ],
    "documents_checked": [
        {"source_key": "kia_ev3_de_preisliste_2026_10_01", "source_url": "https://www.kia.com/content/dam/kwcms/kme/de/de/assets/contents/utility/Preisliste/Kia-Germany-EV3-Preisliste.pdf", "source_sha256": "e5d504504071c0b9bae5b05e6036d3721c7ba7e37f3341b71d3377b83832ab36", "effective_date": "2026-10-01", "result": "no_exact_identity_match_for_remaining_ev3_records"},
        {"source_key": "kia_niro_ev_de_preisliste", "source_url": "https://www.kia.com/content/dam/kwcms/kme/de/de/assets/contents/utility/Preisliste/Kia-Germany-Niro-EV-Preisliste.pdf", "source_sha256": None, "effective_date": None, "result": "http_404_not_found"},
    ],
})
RESEARCH_ATTEMPTS["Volkswagen"].update({
    "attempted_urls": [
        "https://www.volkswagen.de/",
        "https://www.volkswagen.de/de/modelle.html",
        "https://www.volkswagen.de/de/modelle/id-polo.html",
    ],
})


# Precise unresolved reasons where an official German source was actually checked.
UNRESOLVED_OFFICIAL_NOTES: dict[str, str] = {
    "cupra.born.vz.bev": "Official CUPRA Born price list (Stand 15.12.2026) lists the VZ as 240 kW (326 PS) with 79/84 kWh battery and 50.990,- EUR; the inventory record carries 70 kW continuous power and 59 kWh battery and no matching peak power, so exact identity is not established; kept UNCONFIRMED.",
    "skoda.elroq-50-52-kwh-net-125-kw-max-70-kw-30-min-my2026.standard.bev": "Official Skoda Elroq price list (Stand 15.10.2026) lists Elroq 60/85/85x/RS only; no Elroq 50 (125 kW, 52-55 kWh) row was found. A missing current row is not proof of discontinuation; kept UNCONFIRMED.",
    "skoda.elroq.50.bev": "Official Skoda Elroq price list (Stand 15.10.2026) lists Elroq 60/85/85x/RS only; no Elroq 50 row was found. A missing current row is not proof of discontinuation; kept UNCONFIRMED.",
    "skoda.elroq.elroq-i-model-period-01-2025-04-2026.50-125-kw-170-ps.bev": "Official Skoda Elroq price list (Stand 15.10.2026) lists Elroq 60/85/85x/RS only; no Elroq 50 (125 kW / 170 PS) row was found. A missing current row is not proof of discontinuation; kept UNCONFIRMED.",
    "skoda.elroq.elroq-i-model-period-01-2025-04-2026.60-150-kw-204-ps.bev": "Official Skoda Elroq price list (Stand 15.10.2026) lists Elroq 60 as 140 kW (190 PS), not 150 kW (204 PS); power mismatch prevents exact identity match; kept UNCONFIRMED.",
    "skoda.enyaq-coupe.85.bev": "Official Skoda Enyaq Coupe price list (Stand 15.10.2026) lists Enyaq Coupe 85 as 210 kW (286 PS); the inventory record's 79 kWh usable battery does not match the documented 85 variant battery identity; exact identity not established; kept UNCONFIRMED.",
    "skoda.enyaq-coupe.facelift-2025.60.rwd.suv.my2025.bev": "Official Skoda price list (Stand 15.10.2026) covers current 2026 model variants; this MY2025 facelift-2025 configuration has no matching applicable-model-year document retrieved; kept UNCONFIRMED.",
    "skoda.enyaq-coupe.facelift-2025.85.rwd.suv.my2025.bev": "Official Skoda price list (Stand 15.10.2026) covers current 2026 model variants; this MY2025 facelift-2025 configuration has no matching applicable-model-year document retrieved; kept UNCONFIRMED.",
    "skoda.enyaq-coupe.facelift-2025.85x.awd.suv.my2025.bev": "Official Skoda price list (Stand 15.10.2026) covers current 2026 model variants; this MY2025 facelift-2025 configuration has no matching applicable-model-year document retrieved; kept UNCONFIRMED.",
    "skoda.enyaq-coupe.facelift-2025.rs.awd.suv.my2025.bev": "Official Skoda price list (Stand 15.10.2026) covers current 2026 model variants; this MY2025 facelift-2025 configuration has no matching applicable-model-year document retrieved; kept UNCONFIRMED.",
    "skoda.enyaq-coupe.gen2-facelift-2025.85x.awd.suv.my2026.bev": "Official Skoda Enyaq Coupe price list (Stand 15.10.2026) lists Enyaq Coupe 85x as 220 kW (299 PS); the inventory record carries 210 kW, so power does not match; kept UNCONFIRMED.",
    "skoda.enyaq.bev-220-kw-299-ps-2-elektromotoren-85x.bev": "Official Skoda Enyaq price list (Stand 15.10.2026) row Enyaq 85x is 220 kW (299 PS); the inventory record carries a 58 kWh usable battery, conflicting with the 85x variant identity; exact identity not established; kept UNCONFIRMED.",
    "skoda.enyaq.facelift-2025.60.rwd.suv.my2025.bev": "Official Skoda price list (Stand 15.10.2026) covers current 2026 model variants; this MY2025 facelift-2025 configuration has no matching applicable-model-year document retrieved; kept UNCONFIRMED.",
    "skoda.enyaq.facelift-2025.85.rwd.suv.my2025.bev": "Official Skoda price list (Stand 15.10.2026) covers current 2026 model variants; this MY2025 facelift-2025 configuration has no matching applicable-model-year document retrieved; kept UNCONFIRMED.",
    "skoda.enyaq.facelift-2025.rs.awd.suv.my2025.bev": "Official Skoda price list (Stand 15.10.2026) covers current 2026 model variants; this MY2025 facelift-2025 configuration has no matching applicable-model-year document retrieved; kept UNCONFIRMED.",
    "skoda.enyaq.gen2-facelift-2025.60.rwd.suv.my2026.bev": "Official Skoda Enyaq price list (Stand 15.10.2026) lists Enyaq 60 as 140 kW (190 PS); the inventory record carries 150 kW, so power does not match; kept UNCONFIRMED.",
    "skoda.enyaq.gen2-facelift-2025.85x.awd.suv.my2026.bev": "Official Skoda Enyaq price list (Stand 15.10.2026) lists Enyaq 85x as 220 kW (299 PS); the inventory record carries 210 kW, so power does not match; kept UNCONFIRMED.",
    "kia.ev3.standard.bev": "Official Kia EV3 price list (Stand 1.10.2026) lists Air/Earth/GT-Line trims with 58.3/81.4 kWh batteries; no trim named Standard and no exact match to the inventory record's 50 kW continuous power identity was found; kept UNCONFIRMED.",
    "kia.ev3.sv1.long-range-fwd.my2025.bev": "Official Kia EV3 price list (Stand 1.10.2026) lists MY2027 58.3/81.4 kWh FWD/AWD trims Air/Earth/GT-Line; this MY2025 SV1 Long Range FWD record has no applicable model-year/trim match in the retrieved document; kept UNCONFIRMED.",
    "kia.niro.sg2.ev-150-kw-64-8-kwh.fwd.crossover-suv.my2025.bev": "Official Kia Germany EV3 price list retrieved; the current Kia Germany Niro price list is Niro HEV only and the Niro EV PDF URL returned HTTP 404; no applicable MY2025 Niro EV primary document retrieved; kept UNCONFIRMED.",
}


EXISTING_OFFICIAL_DOCUMENT_MAKES = ("BMW", "Opel", "Peugeot")


def sha256_path(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def norm(s: str | None) -> str:
    s = (s or "").lower()
    s = s.replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss")
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return " ".join(s.split())


def tokens(s: str | None) -> set[str]:
    return {t for t in norm(s).split() if t}


def contains_kw(text: str, kw: int | float) -> bool:
    n = norm(text)
    # match 115 kw / 115kw
    if re.search(rf"(?<!\d){int(kw)}\s*kw(?!\d)", n):
        return True
    return False


def contains_ps(text: str, ps: int) -> bool:
    n = norm(text)
    return re.search(rf"(?<!\d){ps}\s*ps(?!\d)", n) is not None


def contains_kwh(text: str, kwh: float) -> bool:
    # Canonicalize decimal separators (German comma / dot) for numeric comparison.
    t = re.sub(r"(?<=\d)\s*[.,]\s*(?=\d)", ".", text.lower())
    rendered = f"{float(kwh):g}"
    if "." in rendered:
        if re.search(rf"(?<!\d){re.escape(rendered)}\s*-?\s*kwh", t):
            return True
    whole = int(round(kwh))
    return re.search(rf"(?<!\d){whole}\s*-?\s*kwh", t) is not None


def extract_discriminators(target: dict[str, Any], cfg: dict[str, Any]) -> dict[str, Any]:
    specs = cfg.get("specs") or {}
    d: dict[str, Any] = {
        "make": (cfg.get("make") or target.get("make") or "").strip(),
        "model": (cfg.get("model") or "").strip(),
        "trim": (cfg.get("trim") or "").strip(),
        "variant": (target.get("variant") or "").strip(),
        "model_year": cfg.get("model_year"),
        "drivetrain": (cfg.get("drivetrain") or "").strip().upper(),
        "powertrain": (cfg.get("powertrain") or "").strip().upper(),
        "battery_kwh": None,
        "power_kw": None,
        "power_ps": None,
    }
    for key in ("battery_usable_kwh", "battery_gross_kwh", "battery_unspecified_kwh"):
        v = specs.get(key)
        if isinstance(v, (int, float)) and v > 0:
            d["battery_kwh"] = float(v)
            break
    for key in ("system_power_kw", "electric_peak_power_kw", "combustion_power_kw", "electric_continuous_power_kw"):
        v = specs.get(key)
        if isinstance(v, (int, float)) and v > 0:
            d["power_kw"] = float(v)
            break
    # parse ps from variant
    m = re.search(r"(\d{2,3})\s*PS", target.get("variant") or "", re.I)
    if m:
        d["power_ps"] = int(m.group(1))
    m2 = re.search(r"(\d{2,3})\s*kW", target.get("variant") or "", re.I)
    if m2 and d["power_kw"] is None:
        d["power_kw"] = float(m2.group(1))
    return d


def model_family_tokens(cfg: dict[str, Any]) -> set[str]:
    return tokens(cfg.get("model")) | tokens(cfg.get("config_id").split(".")[1] if "." in cfg.get("config_id","") else "")


def evidence_text_blob(obs: dict[str, Any]) -> str:
    parts = [
        obs.get("make"), obs.get("model"), obs.get("variant"), obs.get("trim"),
        obs.get("source_url"), obs.get("url"), obs.get("title"), obs.get("note"),
        json.dumps(obs.get("specs") or {}, ensure_ascii=False),
    ]
    return " ".join(str(p) for p in parts if p)


def strong_identity_match(target: dict[str, Any], cfg: dict[str, Any], obs: dict[str, Any]) -> tuple[bool, str, list[str]]:
    """Return (matched, basis, reasons). Never fuzzy-promote."""
    disc = extract_discriminators(target, cfg)
    blob = evidence_text_blob(obs)
    blob_n = norm(blob)
    reasons: list[str] = []
    # make
    make = norm(disc["make"])
    if not make or make not in norm(str(obs.get("make") or "")):
        if make and make not in blob_n:
            return False, "", []
    reasons.append(f"make={disc['make']}")
    # model family
    fam = model_family_tokens(cfg)
    obs_model = tokens(obs.get("model")) | tokens(obs.get("variant"))
    model_overlap = {t for t in fam & (obs_model | tokens(blob)) if len(t) >= 2 and t not in {"bev","fwd","awd","rwd","my2026","my2025","my2027","electric","elektro","ev"}}
    if not model_overlap:
        return False, "", []
    reasons.append("model_tokens=" + "+".join(sorted(model_overlap)))

    checks = 0
    matched_checks = 0

    # Power: prefer variant-stated PS/kW. Also accept any config power value.
    variant_ps = disc.get("power_ps")
    variant_kw = None
    mkw = re.search(r"(\d{2,3})\s*kW", target.get("variant") or "", re.I)
    if mkw:
        variant_kw = float(mkw.group(1))

    cfg_power_vals: list[float] = []
    specs = cfg.get("specs") or {}
    for key in ("system_power_kw","electric_peak_power_kw","combustion_power_kw","electric_continuous_power_kw"):
        v = specs.get(key)
        if isinstance(v, (int, float)) and v > 0:
            cfg_power_vals.append(float(v))

    if variant_ps is not None:
        checks += 1
        if contains_ps(blob, variant_ps):
            matched_checks += 1
            reasons.append(f"power_ps={variant_ps}")
    if variant_kw is not None:
        checks += 1
        if contains_kw(blob, variant_kw) or any(contains_kw(blob, v) for v in cfg_power_vals):
            matched_checks += 1
            reasons.append(f"power_kw={int(variant_kw)}")
    elif cfg_power_vals:
        # no variant kw; accept if any config power appears
        checks += 1
        if any(contains_kw(blob, v) for v in cfg_power_vals):
            matched_checks += 1
            reasons.append("power_kw_config_match")

    # Battery
    if disc["battery_kwh"] is not None:
        checks += 1
        if contains_kwh(blob, disc["battery_kwh"]):
            matched_checks += 1
            reasons.append(f"battery_kwh~{disc['battery_kwh']}")

    # Drivetrain only when explicit in evidence
    dt = disc["drivetrain"]
    if dt in {"FWD","RWD","AWD"}:
        dt_evidence = (dt.lower() in blob_n) or ("frontantrieb" in blob_n) or ("heckantrieb" in blob_n) or ("hinterradantrieb" in blob_n) or ("allrad" in blob_n) or ("4matic" in blob_n) or ("4x4" in blob_n)
        if dt_evidence:
            checks += 1
            dt_ok = (
                (dt.lower() in blob_n)
                or (dt == "FWD" and "frontantrieb" in blob_n)
                or (dt == "RWD" and ("heckantrieb" in blob_n or "hinterradantrieb" in blob_n))
                or (dt == "AWD" and ("allrad" in blob_n or "4matic" in blob_n or "4x4" in blob_n))
            )
            if dt_ok:
                matched_checks += 1
                reasons.append(f"drivetrain={dt}")

    if checks < 2:
        return False, "", []
    if matched_checks != checks:
        return False, "", []
    basis = "exact_identity_match:" + ",".join(reasons)
    return True, basis, reasons


def load_nexus_de() -> list[dict[str, Any]]:
    n = load_json(NEXUS)
    obs = n.get("observations", [])
    out = []
    for o in obs:
        url = (o.get("source_url") or o.get("url") or "").lower()
        market = (o.get("market") or "").upper()
        if market == "DE" or ".de/" in url or "deutschland" in url:
            out.append(o)
    return out


def build_recovered_evidence_candidates() -> list[dict[str, Any]]:
    # represent recovered sources as evidence candidates with text for matching
    out = []
    for key, src in RECOVERED_SOURCES.items():
        if key == "opel_corsa_my26_de":
            make, model, variant, match_text = "Opel", "Corsa", "Electric 115 kW (156 PS) Automatik 51 kWh BEV FWD", "Opel Corsa Electric 115 kW 156 PS Automatik 51 kWh BEV FWD MY26"
        elif key.startswith("bmw_i4_"):
            if "edrive35" in key:
                make, model, variant, match_text = "BMW", "i4", "i4 eDrive35 Gran Coupé 210 kW (286 PS) Hinterradantrieb 67,1 kWh", "BMW i4 eDrive35 Gran Coupé 210 kW 286 PS Hinterradantrieb RWD 67,1 kWh"
            elif "edrive40" in key:
                make, model, variant, match_text = "BMW", "i4", "i4 eDrive40 Gran Coupé 250 kW (340 PS) Hinterradantrieb 81,3 kWh", "BMW i4 eDrive40 Gran Coupé 250 kW 340 PS Hinterradantrieb RWD 81,3 kWh"
            elif "xdrive40" in key:
                make, model, variant, match_text = "BMW", "i4", "i4 xDrive40 Gran Coupé 295 kW (401 PS) Allradantrieb 81,3 kWh", "BMW i4 xDrive40 Gran Coupé 295 kW 401 PS Allradantrieb AWD 81,3 kWh"
            else:
                make, model, variant, match_text = "BMW", "i4", "i4 M60 xDrive Gran Coupé 442 kW (601 PS) Allradantrieb 81,1 kWh", "BMW i4 M60 xDrive Gran Coupé 442 kW 601 PS Allradantrieb AWD 81,1 kWh"
        else:
            make, model, variant, match_text = "Peugeot", "308 SW", "E-308 SW Elektromotor 156 (115 kW) 55-kWh-Batterie BEV FWD", "Peugeot E-308 SW Elektromotor 156 115 kW 55 kWh Batterie BEV FWD"
        out.append({
            "kind": "recovered_source",
            "key": key,
            "source_url": src["source_url"],
            "source_sha256": src["source_sha256"],
            "document_locator": src["document_locator"],
            "applicable_date": src["applicable_date"],
            "applicable_date_note": src["applicable_date_note"],
            "exact_variant_evidence": src["exact_variant_evidence"],
            "content_type": src["content_type"],
            "bytes": src["bytes"],
            "market": "DE",
            "make": make,
            "model": model,
            "variant": variant,
            "trim": None,
            "title": src["exact_variant_evidence"],
            "note": match_text,
        })
    return out


def date_precision(value: str | None) -> str | None:
    if not value:
        return None
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return "DAY"
    if re.fullmatch(r"\d{4}-\d{2}", value):
        return "MONTH"
    return None


def normalize_evidence_item(*, source_url: str, source_sha256: str | None, document_locator: str,
                           applicable_date: str | None, exact_variant_evidence: str, match_basis: str,
                           evidence_kind: str, market: str = "DE") -> dict[str, Any]:
    # DACH-007 shared contract evidence shape (source_url or archive_id, sha256, locator,
    # excerpt, source_market, effective_date, date_precision) plus DACH-008 match metadata.
    return {
        "source_url": source_url,
        "archive_id": None,
        "sha256": source_sha256,
        "locator": document_locator,
        "excerpt": exact_variant_evidence,
        "source_market": market,
        "effective_date": applicable_date,
        "date_precision": date_precision(applicable_date),
        "match_basis": match_basis,
        "evidence_kind": evidence_kind,
    }


def classify_from_evidence(evidence: list[dict[str, Any]], target: dict[str, Any], cfg: dict[str, Any]) -> tuple[str, str, str]:
    # returns (status, reason, match_basis)
    if not evidence:
        hints = target.get("unverified_de_domains") or []
        if hints:
            return (
                "UNCONFIRMED",
                "No identity-matched DE evidence found in local/recovered sources; domain hints are leads only and were not verified as applicable official local evidence for this exact config.",
                "no_identity_match;unverified_domain_hints_only",
            )
        return (
            "UNCONFIRMED",
            "No identity-matched DE evidence found in local/recovered sources; no official local offer/equivalence/discontinuation/import/exclusivity evidence for this exact config.",
            "no_identity_match",
        )

    # Evaluate by evidence kind. Never promote fuzzy/unsupported.
    # OFFICIAL_NEW: applicable official local new-sale evidence.
    official_new = [e for e in evidence if e["evidence_kind"] in {"official_manufacturer_new_sale"}]
    if official_new:
        mb = official_new[0]["match_basis"]
        return (
            "OFFICIAL_NEW",
            "Exact identity-matched official German manufacturer source confirms local new-sale/listing evidence for this config (model/powertrain/battery discriminators matched).",
            mb,
        )
    # Other classes require explicit evidence kinds; none produced by current pipeline.
    # If evidence exists but is not sufficient for a definitive class, stay UNCONFIRMED.
    kinds = sorted({e["evidence_kind"] for e in evidence})
    mb = evidence[0].get("match_basis") or "identity_matched_non_definitive"
    return (
        "UNCONFIRMED",
        f"Identity-matched DE evidence exists ({', '.join(kinds)}) but is insufficient for a definitive six-class availability claim for this exact config; kept UNCONFIRMED.",
        mb,
    )


def is_de_market_source(obs: dict[str, Any]) -> bool:
    url = (obs.get("source_url") or obs.get("url") or "").lower()
    market = (obs.get("market") or "").upper()
    # Explicit non-DE market is rejected.
    if market and market != "DE":
        return False
    # Must be a DE-relevant source.
    return market == "DE" or ".de/" in url or url.endswith(".de") or "deutschland" in url


def evidence_for_target(target: dict[str, Any], cfg: dict[str, Any], nexus_de: list[dict[str, Any]], nexus_sha: str) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()

    # 1) recovered official sources (generalized matching)
    for rec in build_recovered_evidence_candidates():
        matched, basis, _reasons = strong_identity_match(target, cfg, rec)
        if not matched:
            continue
        kind = "official_manufacturer_new_sale"
        key = (rec["source_url"], kind)
        if key in seen:
            continue
        seen.add(key)
        out.append(normalize_evidence_item(
            source_url=rec["source_url"],
            source_sha256=rec["source_sha256"],
            document_locator=rec["document_locator"],
            applicable_date=rec["applicable_date"],
            exact_variant_evidence=rec["exact_variant_evidence"],
            match_basis=basis,
            evidence_kind=kind,
            market="DE",
        ))

    # 2) local nexus DE observations (generalized matching)
    for obs in nexus_de:
        if not is_de_market_source(obs):
            continue
        matched, basis, _reasons = strong_identity_match(target, cfg, obs)
        if not matched:
            continue
        url = obs.get("source_url") or obs.get("url") or ""
        url_l = url.lower()
        if "opel.de" in url_l or "peugeot.de" in url_l or "volkswagen.de" in url_l or "skoda.de" in url_l or "bmw.de" in url_l or "mercedes-benz.de" in url_l or "audi.de" in url_l or "byd.com/de" in url_l:
            recovered = None
            for rec in RECOVERED_SOURCES.values():
                if rec["source_url"] == url:
                    recovered = rec
                    break
            if recovered:
                kind = "official_manufacturer_new_sale"
                sha = recovered["source_sha256"]
                locator = recovered["document_locator"]
                app_date = recovered["applicable_date"]
                ev = recovered["exact_variant_evidence"]
            else:
                kind = "official_manufacturer_reference_unrecovered"
                sha = None
                locator = "nexus_public_observations.json record (URL reference only; source bytes not recovered in this run)"
                app_date = None
                ev = f"Nexus DE observation identity-matched to exact config ({obs.get('make')} {obs.get('model')} {obs.get('variant') or obs.get('trim') or ''})."
        elif "adac.de" in url_l or "firstev.de" in url_l:
            kind = "third_party_identity_match"
            sha = None
            locator = "nexus_public_observations.json record (third-party source; not official manufacturer new-sale proof)"
            app_date = None
            ev = f"Nexus DE third-party observation identity-matched ({obs.get('make')} {obs.get('model')})."
        else:
            # Only accept if clearly DE market source
            if not (".de/" in url_l or "deutschland" in url_l):
                continue
            kind = "de_source_identity_match_unclassified"
            sha = None
            locator = "nexus_public_observations.json record"
            app_date = None
            ev = f"Nexus DE observation identity-matched ({obs.get('make')} {obs.get('model')})."

        key = (url, kind)
        if key in seen:
            continue
        seen.add(key)
        out.append(normalize_evidence_item(
            source_url=url,
            source_sha256=sha,
            document_locator=locator,
            applicable_date=app_date,
            exact_variant_evidence=ev,
            match_basis=basis,
            evidence_kind=kind,
            market="DE",
        ))
    return out


def fold_text(s: str | None) -> str:
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    s = re.sub(r"[^a-z0-9]+", " ", s.lower())
    return " ".join(s.split())


def verify_new_official_artifacts() -> None:
    for key, src in sorted(NEW_OFFICIAL_SOURCES.items()):
        path = ROOT / src["artifact_relpath"]
        if not path.exists():
            raise SystemExit(f"missing official source artifact for {key}: {src['artifact_relpath']}")
        actual = sha256_path(path)
        if actual != src["source_sha256"]:
            raise SystemExit(f"official source artifact hash mismatch for {key}: {actual} != {src['source_sha256']}")
        if path.stat().st_size != src["bytes"]:
            raise SystemExit(f"official source artifact size mismatch for {key}")


def validate_new_official_record(rec: dict[str, Any], cfg: dict[str, Any]) -> None:
    cid = rec["config_id"]
    if fold_text(rec["make"]) != fold_text(cfg.get("make")):
        raise SystemExit(f"new official evidence make mismatch: {cid}")
    if fold_text(rec["model"]) != fold_text(cfg.get("model")):
        raise SystemExit(f"new official evidence model mismatch: {cid}")
    if rec["drivetrain"] != (cfg.get("drivetrain") or "").upper():
        raise SystemExit(f"new official evidence drivetrain mismatch: {cid}")
    my = cfg.get("model_year")
    if not isinstance(my, int) or my < rec["min_model_year"]:
        raise SystemExit(f"new official evidence model year mismatch: {cid} ({my})")
    if cfg.get("generation") in rec.get("excluded_generations", []):
        raise SystemExit(f"new official evidence excluded generation: {cid}")
    desig = rec.get("variant_designation")
    if desig:
        vf = fold_text(cfg.get("variant"))
        tok = fold_text(desig)
        if not re.search(r"(?<![a-z0-9])" + re.escape(tok) + r"(?![a-z0-9])", vf):
            raise SystemExit(f"new official evidence variant designation {desig!r} not in {cfg.get('variant')!r}: {cid}")
    specs = cfg.get("specs") or {}
    powers: list[int] = []
    for key in ("system_power_kw", "electric_peak_power_kw"):
        v = specs.get(key)
        if isinstance(v, (int, float)) and v > 0:
            powers.append(int(round(v)))
    variant = cfg.get("variant") or ""
    mkw = re.search(r"(\d{2,3})\s*kw(?![a-z])", variant, re.I)
    if mkw:
        powers.append(int(mkw.group(1)))
    if powers and any(p != rec["power_kw"] for p in powers):
        raise SystemExit(f"new official evidence power mismatch for {cid}: {powers} vs {rec['power_kw']}")
    mps = re.search(r"(\d{2,3})\s*ps(?![a-z])", variant, re.I)
    if mps and int(mps.group(1)) != rec["power_ps"]:
        raise SystemExit(f"new official evidence PS mismatch for {cid}")
    pair = rec.get("battery_pair")
    if pair:
        for key in ("battery_usable_kwh", "battery_gross_kwh"):
            v = specs.get(key)
            if isinstance(v, (int, float)) and v > 0 and float(v) not in pair:
                raise SystemExit(f"new official evidence battery mismatch for {cid}: {v} not in {pair}")


def new_evidence_for_target(target: dict[str, Any], cfg: dict[str, Any]) -> list[dict[str, Any]]:
    rec = NEW_DE_OFFICIAL_EVIDENCE_BY_CONFIG.get(target["config_id"])
    if not rec:
        return []
    validate_new_official_record(rec, cfg)
    return [normalize_evidence_item(
        source_url=rec["source_url"],
        source_sha256=rec["source_sha256"],
        document_locator=rec["locator"],
        applicable_date=rec["applicable_date"],
        exact_variant_evidence=rec["excerpt"],
        match_basis=rec["match_basis"],
        evidence_kind="official_manufacturer_new_sale",
        market="DE",
    )]


def enrich_unresolved_reason(make: str, base_reason: str, config_id: str) -> str:
    note = UNRESOLVED_OFFICIAL_NOTES.get(config_id)
    prefix = note if note else base_reason
    attempt = RESEARCH_ATTEMPTS.get(make)
    if not attempt:
        return prefix
    return (
        prefix
        + f" Official DE research attempt ({AS_OF}): {attempt['official_german_url']} -> {attempt['outcome_label']};"
        + " no identity-matched primary evidence found for this exact configuration."
    )


def build_rows(rosetta: dict[str, Any], rosetta_path_used: Path | None = None) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    targets = rosetta["de_availability"]
    if len(targets) != 220:
        raise SystemExit(f"expected 220 targets, got {len(targets)}")
    verify_new_official_artifacts()
    inv = load_json(INVENTORY)
    inv_by_id = {c["config_id"]: c for c in inv["configurations"]}
    census = load_json(CENSUS)
    nexus_de = load_nexus_de()
    nexus_sha = sha256_path(NEXUS)
    census_sha = sha256_path(CENSUS)
    inventory_sha = sha256_path(INVENTORY)
    rosetta_sha = sha256_path(rosetta_path_used) if rosetta_path_used and rosetta_path_used.exists() else None

    targets_by_id = {t["config_id"]: t for t in targets}
    seen: set[str] = set()
    for t in targets:
        cid = t["config_id"]
        if cid in seen:
            raise SystemExit(f"duplicate target config_id: {cid}")
        seen.add(cid)
        if cid not in inv_by_id:
            raise SystemExit(f"target not in inventory: {cid}")
    for cid in sorted(NEW_DE_OFFICIAL_EVIDENCE_BY_CONFIG):
        if cid not in targets_by_id:
            raise SystemExit(f"new official evidence config not in target set: {cid}")
        validate_new_official_record(NEW_DE_OFFICIAL_EVIDENCE_BY_CONFIG[cid], inv_by_id[cid])

    rows: list[dict[str, Any]] = []
    evidence_index_items: list[dict[str, Any]] = []
    worklist_context: dict[str, dict[str, Any]] = {}

    for t in sorted(targets, key=lambda x: x["config_id"]):
        cid = t["config_id"]
        cfg = inv_by_id[cid]
        evidence = evidence_for_target(t, cfg, nexus_de, nexus_sha)
        new_ev = new_evidence_for_target(t, cfg)
        if new_ev:
            evidence = evidence + new_ev
        status, reason, match_basis = classify_from_evidence(evidence, t, cfg)
        if status not in ALLOWED_STATUS:
            raise SystemExit(f"invalid status {status} for {cid}")

        if status == "UNCONFIRMED":
            make = cfg.get("make") or t.get("make") or ""
            reason = enrich_unresolved_reason(make, reason, cid)
        elif cid in NEW_DE_OFFICIAL_EVIDENCE_BY_CONFIG:
            reason = (
                "Exact identity-matched official German manufacturer price list confirms local new-sale "
                "evidence for this configuration (model, variant/power and drivetrain; battery identity "
                "consistent where recorded; see evidence locator and excerpt)."
            )

        hints: list[str] = []
        hints.extend(t.get("unverified_de_domains") or [])
        if t.get("de_price_hint"):
            hints.append(str(t.get("de_price_hint")))
        if t.get("historical_de_hint"):
            hints.append(str(t.get("historical_de_hint")))
        make = cfg.get("make") or t.get("make") or ""
        worklist_context[cid] = {
            "manufacturer": make,
            "model_family": cfg.get("model") or "",
            "generation": cfg.get("generation"),
            "model_year": cfg.get("model_year"),
            "variant": cfg.get("variant"),
            "trim": cfg.get("trim"),
            "body_style": cfg.get("body_style"),
            "drivetrain": cfg.get("drivetrain"),
            "german_market_hints": sorted(set(str(h) for h in hints if h)),
            "technical_complete": not bool(t.get("missing_inputs")),
        }

        # DACH-007 shared contract: CHECKED and evidence are mandatory for definitive
        # outcomes; unresolved rows stay PENDING.
        review_state = "CHECKED" if status != "UNCONFIRMED" else "PENDING"
        row = {
            "ca_id": t["ca_id"],
            "config_id": cid,
            "market": "DE",
            "status": status,
            "evidence": evidence,
            "match_basis": match_basis,
            "reason": reason,
            "technical_missing": list(t.get("missing_inputs") or []),
            "review_state": review_state,
        }
        rows.append(row)

        for e in evidence:
            evidence_index_items.append({
                "config_id": cid,
                "ca_id": t["ca_id"],
                "source_url": e["source_url"],
                "archive_id": e["archive_id"],
                "sha256": e["sha256"],
                "locator": e["locator"],
                "excerpt": e["excerpt"],
                "source_market": e["source_market"],
                "effective_date": e["effective_date"],
                "date_precision": e["date_precision"],
                "match_basis": e["match_basis"],
                "evidence_kind": e["evidence_kind"],
            })

    rows.sort(key=lambda r: r["config_id"])
    evidence_index_items.sort(key=lambda r: (r["config_id"], r["source_url"], str(r["evidence_kind"])))

    ids = [r["config_id"] for r in rows]
    if len(ids) != 220 or len(set(ids)) != 220 or ids != sorted(ids):
        raise SystemExit("row count/uniqueness/sort violation")
    target_set = {t["config_id"] for t in targets}
    if set(ids) != target_set:
        raise SystemExit("output set != target set")

    de_pairs = [p for p in census.get("pairs", []) if p.get("target_market") == "DE"]
    de_pair_ids = {p.get("config_id") for p in de_pairs}
    overlap = sorted(set(ids) & de_pair_ids)
    if overlap:
        raise SystemExit(f"overlap with existing DE pair records: {overlap[:5]}")

    # Build the deterministic unresolved worklist grouped by manufacturer/model/generation.
    unresolved_items: list[dict[str, Any]] = []
    for r in rows:
        if r["status"] != "UNCONFIRMED":
            continue
        cid = r["config_id"]
        ctx = worklist_context[cid]
        make = ctx["manufacturer"]
        if ctx["german_market_hints"]:
            priority, label = 1, "existing_german_market_hints"
        elif not r["technical_missing"]:
            priority, label = 2, "technically_complete"
        elif make in EXISTING_OFFICIAL_DOCUMENT_MAKES:
            priority, label = 3, "manufacturer_with_existing_official_documents"
        else:
            priority, label = 4, "remaining_technically_incomplete"
        attempt = RESEARCH_ATTEMPTS.get(make)
        attempted_sources = []
        if attempt:
            for url in attempt.get("attempted_urls") or [attempt["official_german_url"]]:
                attempted_sources.append({
                    "url": url,
                    "outcome": attempt["outcome"],
                    "outcome_label": attempt["outcome_label"],
                    "network_blocked": bool(attempt["network_blocked"]),
                    "attempted_at": attempt["attempted_at"],
                })
            for doc in attempt.get("documents_checked") or []:
                attempted_sources.append({
                    "url": doc["source_url"],
                    "outcome": doc["result"],
                    "outcome_label": doc["result"],
                    "network_blocked": False,
                    "attempted_at": attempt["attempted_at"],
                    "source_sha256": doc.get("source_sha256"),
                })
        unresolved_items.append({
            "ca_id": r["ca_id"],
            "config_id": cid,
            "status": r["status"],
            "reason": r["reason"],
            "match_basis": r["match_basis"],
            "technical_missing": r["technical_missing"],
            "review_state": r["review_state"],
            "manufacturer": make,
            "model_family": ctx["model_family"],
            "generation": ctx["generation"],
            "model_year": ctx["model_year"],
            "variant": ctx["variant"],
            "trim": ctx["trim"],
            "body_style": ctx["body_style"],
            "drivetrain": ctx["drivetrain"],
            "technical_complete": ctx["technical_complete"],
            "german_market_hints": ctx["german_market_hints"],
            "priority": priority,
            "priority_label": label,
            "attempted_sources": attempted_sources,
        })
    unresolved_items.sort(key=lambda x: (
        x["priority"], x["manufacturer"], x["model_family"], x.get("generation") or "", x["config_id"]
    ))
    groups_by_key: dict[tuple[str, str, str | None], dict[str, Any]] = {}
    for item in unresolved_items:
        key = (item["manufacturer"], item["model_family"], item.get("generation"))
        grp = groups_by_key.setdefault(key, {
            "manufacturer": item["manufacturer"],
            "model_family": item["model_family"],
            "generation": item.get("generation"),
            "config_ids": [],
            "ca_ids": [],
            "count": 0,
            "priorities": [],
        })
        grp["config_ids"].append(item["config_id"])
        grp["ca_ids"].append(item["ca_id"])
        grp["priorities"].append(item["priority"])
    groups = []
    for key in sorted(groups_by_key, key=lambda k: (k[0], k[1], k[2] or "")):
        grp = groups_by_key[key]
        grp["count"] = len(grp["config_ids"])
        grp["config_ids"] = sorted(grp["config_ids"])
        grp["priorities"] = sorted(set(grp["priorities"]))
        groups.append(grp)
    priority_counts = {str(p): sum(1 for x in unresolved_items if x["priority"] == p) for p in range(1, 5)}

    # Contract validation
    required = {"ca_id", "config_id", "market", "status", "evidence", "match_basis", "reason", "technical_missing", "review_state"}
    for r in rows:
        if not required.issubset(r.keys()):
            raise SystemExit(f"missing keys: {required - set(r.keys())}")
        if r["market"] != "DE":
            raise SystemExit("market not DE")
        if r["status"] not in ALLOWED_STATUS:
            raise SystemExit(f"invalid status {r['status']}")
        if r["review_state"] not in {"CHECKED", "ACCESS_BLOCKED", "PENDING"}:
            raise SystemExit(f"invalid review_state {r['review_state']}")
        if r["status"] != "UNCONFIRMED" and r["review_state"] != "CHECKED":
            raise SystemExit("definitive outcome without CHECKED review_state")
        if not isinstance(r["evidence"], list):
            raise SystemExit("evidence not list")
        if not isinstance(r["technical_missing"], list):
            raise SystemExit("technical_missing not list")
        if not r["evidence"] and not r["reason"]:
            raise SystemExit(f"missing evidence/reason for {r['config_id']}")
        if r["status"] == "OFFICIAL_NEW":
            if not any(e.get("evidence_kind") == "official_manufacturer_new_sale" and e.get("sha256") for e in r["evidence"]):
                raise SystemExit(f"OFFICIAL_NEW without hashed official evidence: {r['config_id']}")
        for e in r["evidence"]:
            if not e.get("match_basis") or not e["match_basis"].startswith("exact_identity_match:"):
                raise SystemExit(f"non-exact evidence match_basis: {r['config_id']}")
            if e.get("source_market") != "DE":
                raise SystemExit(f"cross-market evidence: {r['config_id']}")
            for key in ("source_url", "sha256", "locator", "excerpt", "source_market", "effective_date", "date_precision"):
                if key not in e:
                    raise SystemExit(f"evidence missing {key}: {r['config_id']}")
            if not e["source_url"] and not e.get("archive_id"):
                raise SystemExit(f"evidence missing source_url/archive_id: {r['config_id']}")
            if e["effective_date"] is None and e["date_precision"] is not None:
                raise SystemExit(f"date_precision without effective_date: {r['config_id']}")
            if e["effective_date"] is not None and e["date_precision"] is None:
                raise SystemExit(f"effective_date without date_precision: {r['config_id']}")

    # German price observations sidecar (required DACH-008-R3 price fields).
    price_rows: list[dict[str, Any]] = []
    new_price_count = 0
    for r in rows:
        cid = r["config_id"]
        cfg = inv_by_id[cid]
        specs = cfg.get("specs") or {}
        if cid in BMW_DE_PRICES:
            p = BMW_DE_PRICES[cid]
            price_rows.append({
                "ca_id": r["ca_id"],
                "config_id": cid,
                "market": "DE",
                "source_market": "DE",
                "currency": "EUR",
                "gross_list_price_eur": float(p["gross_list_price_eur"]),
                "vat_included": True,
                "vat_rate": 19,
                "price_type": "Fahrzeuggrundpreis inkl. 19% MwSt., unverbindliche Preisempfehlung ab Werk ohne Überführungskosten",
                "effective_date": "2026-11",
                "date_precision": "MONTH",
                "source_url": BMW_DE_PRICE_SOURCE_URL,
                "source_sha256": BMW_DE_PRICE_SOURCE_SHA256,
                "page_or_locator": f"page 4 FAHRZEUGPREISE (column {p['column_index']}); page 22 BATTERIE / LADEN + Antriebsart (column {p['column_index']})",
                "supporting_excerpt": p["price_excerpt"] + "; " + p["technical_excerpt"],
                "manufacturer": "BMW",
                "model": p["model"],
                "trim": None,
                "power_kw": p["power_kw"],
                "battery_gross_kwh": None,
                "battery_usable_kwh": p["battery_net_kwh"],
                "drivetrain": p["drivetrain"],
                "identity_match_basis": r["match_basis"],
                "review_state": r["review_state"],
            })
        elif cid in NEW_DE_OFFICIAL_EVIDENCE_BY_CONFIG:
            rec = NEW_DE_OFFICIAL_EVIDENCE_BY_CONFIG[cid]
            if r["status"] != "OFFICIAL_NEW":
                raise SystemExit(f"new official evidence not classified OFFICIAL_NEW: {cid}")
            pr = rec["price"]
            src = NEW_OFFICIAL_SOURCES[rec["source_key"]]
            price_rows.append({
                "ca_id": r["ca_id"],
                "config_id": cid,
                "market": "DE",
                "source_market": "DE",
                "currency": "EUR",
                "gross_list_price_eur": float(pr["gross_list_price_eur"]),
                "vat_included": True,
                "vat_rate": 19,
                "price_type": pr["price_type"],
                "effective_date": src["applicable_date"],
                "date_precision": "DAY",
                "source_url": rec["source_url"],
                "source_sha256": rec["source_sha256"],
                "page_or_locator": pr["page_or_locator"],
                "supporting_excerpt": pr["supporting_excerpt"],
                "manufacturer": rec["make"],
                "model": rec["display_model"],
                "trim": pr["trim"],
                "power_kw": rec["power_kw"],
                "battery_gross_kwh": specs.get("battery_gross_kwh"),
                "battery_usable_kwh": specs.get("battery_usable_kwh"),
                "drivetrain": rec["drivetrain"],
                "identity_match_basis": rec["match_basis"],
                "review_state": r["review_state"],
            })
            new_price_count += 1
    price_rows.sort(key=lambda x: x["config_id"])
    month_prices = sum(1 for p in price_rows if p["date_precision"] == "MONTH")
    day_prices = sum(1 for p in price_rows if p["date_precision"] == "DAY")

    blocked_manufacturers = [m for m, a in sorted(RESEARCH_ATTEMPTS.items()) if a["network_blocked"]]
    unresolved_manufacturers = sorted({x["manufacturer"] for x in unresolved_items})
    unresolved_blocked_rows = sum(
        1 for x in unresolved_items
        if RESEARCH_ATTEMPTS.get(x["manufacturer"], {}).get("network_blocked")
    )
    distinct_docs = 3 + len(NEW_OFFICIAL_SOURCES)
    meta = {
        "as_of": AS_OF,
        "targets_total": len(targets),
        "rows_total": len(rows),
        "unique_config_ids": len(set(ids)),
        "sorted_by_config_id": ids == sorted(ids),
        "overlap_with_existing_de_pair_records": len(overlap),
        "existing_de_pair_records_count": len(de_pairs),
        "class_counts": {k: sum(1 for r in rows if r["status"] == k) for k in sorted(ALLOWED_STATUS)},
        "evidence_index_items": len(evidence_index_items),
        "rows_with_evidence": sum(1 for r in rows if r["evidence"]),
        "rows_unconfirmed": sum(1 for r in rows if r["status"] == "UNCONFIRMED"),
        "existing_official_document_manufacturers": list(EXISTING_OFFICIAL_DOCUMENT_MAKES),
        "hashes": {
            "rosetta_9_json": rosetta_sha,
            "inventory": inventory_sha,
            "nexus_public_observations": nexus_sha,
            "b001_census": census_sha,
        },
        "recovered_source_hashes": {
            **{k: v["source_sha256"] for k, v in RECOVERED_SOURCES.items()},
            **{k: v["source_sha256"] for k, v in NEW_OFFICIAL_SOURCES.items()},
        },
        "research": {
            "as_of": AS_OF,
            "manufacturers_processed": len(RESEARCH_ATTEMPTS),
            "unresolved_manufacturers": len(unresolved_manufacturers),
            "network_blocked_manufacturers": len(blocked_manufacturers),
            "network_blocked_manufacturer_names": blocked_manufacturers,
            "network_blocked_unresolved_rows": unresolved_blocked_rows,
            "reachable_manufacturers": sum(1 for a in RESEARCH_ATTEMPTS.values() if not a["network_blocked"]),
            "new_official_documents_verified": len(NEW_OFFICIAL_SOURCES),
            "official_documents_supporting_evidence_total": distinct_docs,
            "new_official_findings": len(NEW_DE_OFFICIAL_EVIDENCE_BY_CONFIG),
            "new_official_findings_manufacturers": sorted({e["make"] for e in NEW_DE_OFFICIAL_EVIDENCE_BY_CONFIG.values()}),
        },
        "worklist": {
            "count": len(unresolved_items),
            "manufacturers": len(unresolved_manufacturers),
            "model_family_groups": len(groups),
            "priority_counts": priority_counts,
        },
        "prices": {
            "total_observations": len(price_rows),
            "new_german_prices": new_price_count,
            "month_precision_prices": month_prices,
            "day_precision_prices": day_prices,
        },
    }
    return rows, {
        "meta": meta,
        "evidence_index": evidence_index_items,
        "price_observations": price_rows,
        "worklist": {
            "items": unresolved_items,
            "groups": groups,
            "priority_counts": priority_counts,
        },
    }


def write_text_lf(path: Path, text: str) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def outputs_sha256(out_dir: Path) -> str:
    files = [
        out_dir / "availability.jsonl",
        out_dir / "evidence_index.json",
        out_dir / "coverage.md",
        out_dir / "unresolved_worklist.json",
        out_dir / "unresolved_worklist.csv",
        out_dir / "run_meta.json",
        out_dir / "bmw_i4_de_prices.jsonl",
        out_dir / "de_price_observations.jsonl",
        out_dir / "de_research_attempts.json",
        out_dir / "evidence_recovery.json",
    ]
    h = hashlib.sha256()
    for p in files:
        h.update(p.name.encode("utf-8"))
        h.update(b"\0")
        h.update(p.read_bytes())
        h.update(b"\0")
    return h.hexdigest()


def build_evidence_recovery_manifest() -> dict[str, Any]:
    retained = []
    for key, src in sorted(RECOVERED_SOURCES.items()):
        retained.append({
            "source_key": key,
            "source_url": src["source_url"],
            "source_sha256": src["source_sha256"],
            "bytes": src["bytes"],
            "content_type": src["content_type"],
            "status": "retained_existing_verified_evidence",
        })
    new_artifacts = []
    for key, src in sorted(NEW_OFFICIAL_SOURCES.items()):
        new_artifacts.append({
            "source_key": key,
            "source_url": src["source_url"],
            "artifact_path": src["artifact_relpath"],
            "sha256": src["source_sha256"],
            "bytes": src["bytes"],
            "effective_date": src["applicable_date"],
            "market": "DE",
            "status": "downloaded_hash_verified_used",
        })
    excluded = []
    b013_dir = ROOT / "data" / "research" / "captures" / "b013"
    for p in sorted(b013_dir.glob("*.pdf")) if b013_dir.exists() else []:
        excluded.append({
            "path": str(p.relative_to(ROOT)).replace("\\", "/"),
            "sha256": sha256_path(p),
            "market": "AT",
            "reason": "Austrian-market Audi price list (contains Oesterreichpaket); excluded from German availability and price evidence.",
        })
    extracted_dir = ROOT / "data" / "research" / "price_atlas" / "extracted"
    extracted = []
    for p in sorted(extracted_dir.glob("*.txt")) if extracted_dir.exists() else []:
        extracted.append({
            "path": str(p.relative_to(ROOT)).replace("\\", "/"),
            "sha256": sha256_path(p),
            "market": "AT",
            "reason": "Extracted text of an Austrian-market price list artifact; not used as German availability evidence.",
        })
    return {
        "schema_version": "dach008-evidence-recovery-1",
        "as_of": AS_OF,
        "searched_archives": [
            "data/research/price_atlas (b001_census, dach_readiness, evidence and extracted text)",
            "data/research/motor_atlas_* (technical AT/global atlas records; not German official availability evidence)",
            "ROSETTA-9.json (de_availability targets and hints; hints are leads only)",
            "data/inventory/nexus_public_observations.json (80 DE observations; none newly identity-matched to the 214 targets)",
            "data/research/captures/b013 (Audi PDF price lists; AT market, excluded)",
            "data/research/price_atlas/artifacts (AT PDF artifacts; not committed, all file names are *_at_*)",
        ],
        "retained_existing_official_de": retained,
        "new_official_de_artifacts": new_artifacts,
        "excluded_existing_at_pdfs": excluded,
        "excluded_existing_at_extracted_texts": extracted,
        "recovery_summary": {
            "existing_verified_source_records_retained": len(retained),
            "new_official_documents": len(new_artifacts),
            "new_official_artifact_files": len(new_artifacts),
            "excluded_at_pdfs": len(excluded),
            "excluded_at_extracted_texts": len(extracted),
            "additional_german_documents_recovered_from_repo_archives": 0,
        },
    }


def write_outputs(rows: list[dict[str, Any]], bundle: dict[str, Any], out_dir: Path) -> dict[str, str]:
    out_dir.mkdir(parents=True, exist_ok=True)
    jsonl_path = out_dir / "availability.jsonl"
    with jsonl_path.open("w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")

    evidence_path = out_dir / "evidence_index.json"
    evidence_obj = {
        "schema_version": "dach008-evidence-index-2",
        "description": "Evidence used for DACH-008. source_sha256 is SHA256 of recovered/local source bytes when recovered; document_locator gives page/section; applicable_date is explicit when stated.",
        "items": bundle["evidence_index"],
    }
    write_text_lf(evidence_path, json.dumps(evidence_obj, ensure_ascii=False, indent=2, sort_keys=True) + "\n")

    worklist = bundle["worklist"]
    unresolved = worklist["items"]
    unresolved_path = out_dir / "unresolved_worklist.json"
    write_text_lf(
        unresolved_path,
        json.dumps({
            "schema_version": "dach008-unresolved-worklist-3",
            "as_of": AS_OF,
            "count": len(unresolved),
            "priority_counts": worklist["priority_counts"],
            "group_count": len(worklist["groups"]),
            "groups": worklist["groups"],
            "items": unresolved,
        }, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
    )
    unresolved_csv = out_dir / "unresolved_worklist.csv"
    fieldnames = [
        "priority", "priority_label", "manufacturer", "model_family", "generation", "model_year",
        "variant", "trim", "body_style", "drivetrain", "ca_id", "config_id", "status",
        "technical_complete", "technical_missing", "german_market_hints", "attempted_sources",
        "match_basis", "reason", "review_state",
    ]
    with unresolved_csv.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames, lineterminator="\n")
        w.writeheader()
        for item in unresolved:
            row = {k: item.get(k) for k in fieldnames}
            row["technical_missing"] = ";".join(item.get("technical_missing") or [])
            row["german_market_hints"] = ";".join(item.get("german_market_hints") or [])
            row["attempted_sources"] = ";".join(
                f"{s['url']}|{s['outcome']}" for s in (item.get("attempted_sources") or [])
            )
            w.writerow(row)

    meta = bundle["meta"]
    cov = out_dir / "coverage.md"
    lines: list[str] = []
    lines.append("# DACH-008 German Availability Coverage")
    lines.append("")
    lines.append("Deterministic evidence-first German availability census for 220 new BEV configurations.")
    lines.append("No production DB changes. No identity/price/spec invention. Unverified availability is not confirmed.")
    lines.append("")
    lines.append("## Summary")
    lines.append("")
    for k in ["targets_total","rows_total","unique_config_ids","sorted_by_config_id","existing_de_pair_records_count","overlap_with_existing_de_pair_records","evidence_index_items","rows_with_evidence","rows_unconfirmed"]:
        lines.append(f"- {k}: {meta[k]}")
    lines.append(f"- as_of: {meta['as_of']}")
    lines.append("")
    lines.append("## Class counts")
    lines.append("")
    for k in sorted(ALLOWED_STATUS):
        lines.append(f"- {k}: {meta['class_counts'][k]}")
    lines.append("")
    lines.append("## Research summary")
    lines.append("")
    for k in ["manufacturers_processed","unresolved_manufacturers","network_blocked_manufacturers","network_blocked_unresolved_rows","reachable_manufacturers","new_official_documents_verified","official_documents_supporting_evidence_total","new_official_findings"]:
        lines.append(f"- {k}: {meta['research'][k]}")
    lines.append("")
    lines.append("## Worklist priorities")
    lines.append("")
    for k in sorted(worklist["priority_counts"]):
        lines.append(f"- priority {k}: {worklist['priority_counts'][k]}")
    lines.append(f"- model_family_groups: {len(worklist['groups'])}")
    lines.append("")
    lines.append("## Prices")
    lines.append("")
    for k in ["total_observations","new_german_prices","month_precision_prices","day_precision_prices"]:
        lines.append(f"- {k}: {meta['prices'][k]}")
    lines.append("")
    lines.append("## First 30 outcomes (sorted by config_id)")
    lines.append("")
    lines.append("| # | config_id | ca_id | status | match_basis | evidence |")
    lines.append("|---:|---|---|---|---|---|")
    for i, r in enumerate(rows[:30], 1):
        ev = r["evidence"][0]["source_url"] if r["evidence"] else r["reason"]
        ev = str(ev).replace("|", "\\|")
        lines.append(f"| {i} | {r['config_id']} | {r['ca_id']} | {r['status']} | {r['match_basis']} | {ev} |")
    lines.append("")
    lines.append("## New official German findings (R3)")
    lines.append("")
    lines.append("| config_id | ca_id | manufacturer | model | status | effective_date | gross_list_price_eur | source_url |")
    lines.append("|---|---|---|---|---|---|---:|---|")
    price_by_id = {p["config_id"]: p for p in bundle["price_observations"]}
    row_by_id = {r["config_id"]: r for r in rows}
    for cid in sorted(NEW_DE_OFFICIAL_EVIDENCE_BY_CONFIG):
        rec = NEW_DE_OFFICIAL_EVIDENCE_BY_CONFIG[cid]
        row = row_by_id[cid]
        pr = price_by_id.get(cid) or {}
        lines.append(
            f"| {cid} | {row['ca_id']} | {rec['make']} | {rec['display_model']} | {row['status']} | "
            f"{rec['applicable_date']} | {pr.get('gross_list_price_eur', '')} | {rec['source_url']} |"
        )
    lines.append("")
    lines.append("## Contract")
    lines.append("")
    lines.append("- Required keys per row: ca_id, config_id, market, status, evidence, match_basis, reason, technical_missing, review_state")
    lines.append("- status is one of six approved availability classes (UNASSESSED not used)")
    lines.append("- OFFICIAL_NEW requires recovered official source bytes/hash + exact identity match + applicable date/locator evidence")
    lines.append("- Unresolved records remain UNCONFIRMED/PENDING with precise reasons and attempted primary sources")
    lines.append("")
    write_text_lf(cov, "\n".join(lines) + "\n")

    meta_path = out_dir / "run_meta.json"
    write_text_lf(meta_path, json.dumps(meta, ensure_ascii=False, indent=2, sort_keys=True) + "\n")

    # BMW Germany first-4 price artifact (one row per in-scope configuration).
    by_id = {r["config_id"]: r for r in rows}
    bmw_path = out_dir / "bmw_i4_de_prices.jsonl"
    with bmw_path.open("w", encoding="utf-8", newline="\n") as f:
        for config_id in sorted(BMW_DE_PRICES):
            price = BMW_DE_PRICES[config_id]
            row = by_id.get(config_id)
            if row is None:
                raise SystemExit(f"BMW price config not in census: {config_id}")
            record = {
                "ca_id": row["ca_id"],
                "config_id": config_id,
                "market": "DE",
                "model": price["model"],
                "drivetrain": price["drivetrain"],
                "power_kw": price["power_kw"],
                "power_ps": price["power_ps"],
                "battery_net_kwh": price["battery_net_kwh"],
                "gross_list_price_eur": price["gross_list_price_eur"],
                "price_basis": "Fahrzeuggrundpreis inkl. 19% MwSt., unverbindliche Preisempfehlung ab Werk ohne Überführungskosten",
                "effective_date": "2026-11",
                "date_precision": "MONTH",
                "source_url": BMW_DE_PRICE_SOURCE_URL,
                "source_sha256": BMW_DE_PRICE_SOURCE_SHA256,
                "page_section": f"page 4 FAHRZEUGPREISE (column {price['column_index']}); page 22 BATTERIE / LADEN + Antriebsart (column {price['column_index']})",
                "price_excerpt": price["price_excerpt"],
                "technical_excerpt": price["technical_excerpt"],
                "availability_status": row["status"],
                "match_basis": row["match_basis"],
            }
            f.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")

    # German price observations sidecar (all explicitly available confirmed DE prices).
    prices_path = out_dir / "de_price_observations.jsonl"
    with prices_path.open("w", encoding="utf-8", newline="\n") as f:
        for p in bundle["price_observations"]:
            f.write(json.dumps(p, ensure_ascii=False, sort_keys=True) + "\n")

    # Research attempt ledger for all worklist manufacturers.
    attempts_path = out_dir / "de_research_attempts.json"
    attempts_obj = {
        "schema_version": "dach008-research-attempts-1",
        "as_of": AS_OF,
        "summary": {
            "manufacturers_processed": len(RESEARCH_ATTEMPTS),
            "network_blocked_manufacturers": sum(1 for a in RESEARCH_ATTEMPTS.values() if a["network_blocked"]),
            "reachable_manufacturers": sum(1 for a in RESEARCH_ATTEMPTS.values() if not a["network_blocked"]),
        },
        "attempts": [RESEARCH_ATTEMPTS[m] for m in sorted(RESEARCH_ATTEMPTS)],
    }
    write_text_lf(attempts_path, json.dumps(attempts_obj, ensure_ascii=False, indent=2, sort_keys=True) + "\n")

    recovery_path = out_dir / "evidence_recovery.json"
    write_text_lf(recovery_path, json.dumps(build_evidence_recovery_manifest(), ensure_ascii=False, indent=2, sort_keys=True) + "\n")

    return {
        "availability_jsonl": str(jsonl_path.relative_to(ROOT)).replace("\\", "/"),
        "evidence_index": str(evidence_path.relative_to(ROOT)).replace("\\", "/"),
        "coverage_md": str(cov.relative_to(ROOT)).replace("\\", "/"),
        "unresolved_worklist_json": str(unresolved_path.relative_to(ROOT)).replace("\\", "/"),
        "unresolved_worklist_csv": str(unresolved_csv.relative_to(ROOT)).replace("\\", "/"),
        "run_meta": str(meta_path.relative_to(ROOT)).replace("\\", "/"),
        "bmw_i4_de_prices_jsonl": str(bmw_path.relative_to(ROOT)).replace("\\", "/"),
        "de_price_observations_jsonl": str(prices_path.relative_to(ROOT)).replace("\\", "/"),
        "de_research_attempts": str(attempts_path.relative_to(ROOT)).replace("\\", "/"),
        "evidence_recovery": str(recovery_path.relative_to(ROOT)).replace("\\", "/"),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rosetta", default=os.environ.get("ROSETTA9_JSON", ""))
    ap.add_argument("--out-dir", default=str(OUT_DIR))
    args = ap.parse_args(argv)

    rosetta_arg = args.rosetta
    if not rosetta_arg:
        raise SystemExit("Missing --rosetta path (or ROSETTA9_JSON env). Portable execution requires explicit ROSETTA-9.json path.")
    rosetta_path = Path(rosetta_arg).resolve()
    out_dir = Path(args.out_dir).resolve()
    rosetta = load_json(rosetta_path)
    rows, bundle = build_rows(rosetta, rosetta_path)
    paths = write_outputs(rows, bundle, out_dir)
    print(json.dumps({
        "rows": len(rows),
        "unique_config_ids": len({r["config_id"] for r in rows}),
        "sorted_by_config_id": [r["config_id"] for r in rows] == sorted(r["config_id"] for r in rows),
        "class_counts": bundle["meta"]["class_counts"],
        "overlap_with_existing_de_pair_records": bundle["meta"]["overlap_with_existing_de_pair_records"],
        "worklist": bundle["meta"]["worklist"],
        "prices": bundle["meta"]["prices"],
        "research": bundle["meta"]["research"],
        "outputs": paths,
        "output_sha256": outputs_sha256(out_dir),
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
