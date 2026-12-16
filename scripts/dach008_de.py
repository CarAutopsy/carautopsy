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
        "exact_variant_evidence": "Electric 115 kW (156 PS) Automatik: Start 31.490 €, Edition 31.990 €, Yes 32.890 €, GS 34.290 €, Ultimate 36.890 €; 51 kWh netto; WLTP 14,5 kWh/100 km; Leergewicht 1.544 kg; zulässiges Gesamtgewicht 1.920 kg (official Opel DE Corsa MY26 datasheet).",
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
        "applicable_date_note": "Preisstand/Stand stated on page 1: '01. Dezember 2026'. Retained R1 source edition; direct 2026-12-16 retrieval returned HTTP 403 and an accessible live page showed Stand 01. Oktober 2026 with identical prices (documented in evidence_recovery.json r4_verification_notes).",
        "exact_variant_evidence": "Elektromotor 156 (115 kW) – 55-kWh-Batterie: Style 43.635 €, Business 45.305 €, Allure Plus 46.595 €, GT Plus 51.020 €, GT Exclusive 51.740 €; WLTP 15,1–15,7 kWh/100 km; Batterie 55 kWh netto / 58 kWh brutto; zulässiges Gesamtgewicht 2.200 kg (official Peugeot DE Preisliste 308 / 308 SW, Stand 01.12.2026).",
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
BASE_HEAD = "7368919adc1b70b1815002a344de8a389f04f128"
READ_ONLY_LEDGER_HEAD = "443fed8fe8f33d35cfe00a02967b704bb8eab41e"
READ_ONLY_LEDGER_INVENTORY_SHA256 = "e4755144fd91091723c6c0a57c7e40cb7879d84c1efcc24c8887cde25be66a98"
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


# ---------------------------------------------------------------------------
# DACH-008-R4: targeted German recovery sources (downloaded 2026-12-16).
# Used artifacts are committed under data/research/price_atlas/dach008/artifacts/
# so every hash cited in R4 evidence can be independently re-verified.
# ---------------------------------------------------------------------------
R4_OFFICIAL_SOURCES: dict[str, dict[str, Any]] = {
    "skoda_elroq_de_preisliste_2025_08_18": {
        "source_url": "https://www.skoda-media.de/model_optional/genpdf/117/23/276",
        "source_sha256": "e558514ce006aeb1b64d11090469157330789dc815b4b9167fb727537ecb9a60",
        "bytes": 316829,
        "content_type": "application/pdf",
        "artifact_relpath": "data/research/price_atlas/dach008/artifacts/skoda_elroq_preisliste_2025-08-18.pdf",
        "applicable_date": "2025-08-18",
        "applicable_date_note": "PDF 'Elroq 2025' edition; PDF metadata CreationDate 2025-08-18 (no printed Stand date; day taken from explicit document metadata, not retrieval date).",
        "market": "DE",
    },
    "skoda_elroq_de_press_2024_12_20": {
        "source_url": "https://www.skoda-media.de/press/detail/4405",
        "source_sha256": "06d4fbd2d761bdb25dea80a51a0f1b1da1e86344fdf7f820abfbde1f00d00911",
        "bytes": 53071,
        "content_type": "text/html",
        "artifact_relpath": "data/research/price_atlas/dach008/artifacts/skoda_press_4405_elroq_2024-12-20.html",
        "applicable_date": "2024-12-20",
        "applicable_date_note": "Official Skoda Media press release dated 20. Dezember 2024.",
        "market": "DE",
    },
    "skoda_enyaq_de_press_2025_01_09": {
        "source_url": "https://www.skoda-media.de/press/detail/4408",
        "source_sha256": "e69a9b2616d31042b0fde83cd83ce74e68c7095c212a3742a51c5ce27f59a5e8",
        "bytes": 56170,
        "content_type": "text/html",
        "artifact_relpath": "data/research/price_atlas/dach008/artifacts/skoda_press_4408_enyaq_2025-01-09.html",
        "applicable_date": "2025-01-09",
        "applicable_date_note": "Official Skoda Media press release dated 9. Januar 2025.",
        "market": "DE",
    },
    "skoda_enyaq_rs_de_press_2025_05_13": {
        "source_url": "https://www.skoda-media.de/press/detail/4463",
        "source_sha256": "d9dc997f09015ef764ba72dde565ff60e39f31d54fd9560a1b0e856f815f3c34",
        "bytes": 54034,
        "content_type": "text/html",
        "artifact_relpath": "data/research/price_atlas/dach008/artifacts/skoda_press_4463_enyaq_rs_2025-05-13.html",
        "applicable_date": "2025-05-13",
        "applicable_date_note": "Official Skoda Media press release dated 13. Mai 2025.",
        "market": "DE",
    },
    "kia_ev3_de_preisliste_my2025_2025_05_21": {
        "source_url": "https://www.autohaus-dorn.de/wp-content/uploads/2026/01/Kia-Germany-EV3-Preisliste.pdf",
        "source_sha256": "069f97dd249f175728faa1ccf57d33557a68c8776d92eb819224d34cf2dc777d",
        "bytes": 1666764,
        "content_type": "application/pdf",
        "artifact_relpath": "data/research/price_atlas/dach008/artifacts/kia_ev3_preisliste_my2025_2025-05-21.pdf",
        "applicable_date": "2025-05-21",
        "applicable_date_note": "Official Kia Deutschland GmbH price list PDF, Modelljahr 2025, Stand: 21. Mai 2025; stored copy is hosted by an authorized Kia dealer (current kia.com URL serves the MY2027 edition).",
        "market": "DE",
    },
    "kia_niro_ev_de_preisliste_my2024_2024_02_05": {
        "source_url": "https://www.perras.de/wp-content/uploads/2024/02/Kia-Germany-Niro-EV-Preisliste-1.pdf",
        "source_sha256": "87f8835a3dc3e33cb7e15df8b947877ab1ccdeb7b26904f755dd9dc781e11d4e",
        "bytes": 1265067,
        "content_type": "application/pdf",
        "artifact_relpath": "data/research/price_atlas/dach008/artifacts/kia_niro_ev_preisliste_my2024_2024-02-05.pdf",
        "applicable_date": "2024-02-05",
        "applicable_date_note": "Official Kia Deutschland GmbH price list PDF, Modelljahr 2024, Stand: 5. Februar 2024; stored copy is hosted by an authorized Kia dealer (current kia.com Niro EV URL returned HTTP 404).",
        "market": "DE",
    },
    "toyota_bz4x_de_preisliste_2026_08": {
        "source_url": "https://scene7.toyota.eu/is/content/toyotaeurope/toyota/nmsc/germany/broschueren-preislisten/preislisten/preisliste_bz4x.pdf",
        "source_sha256": "650cde7f4be18691bb60886633b4c7b1a8e729bf44c98e1e94dbd2936316ae4b",
        "bytes": 4004427,
        "content_type": "application/pdf",
        "artifact_relpath": "data/research/price_atlas/dach008/artifacts/toyota_bz4x_preisliste_2026-08.pdf",
        "applicable_date": "2026-08",
        "applicable_date_note": "Toyota bZ4X 'Preise und Fakten' German price list; back page states Stand: August 2026 (month precision).",
        "market": "DE",
    },
    "nissan_leaf_de_preisliste_2026_11_03": {
        "source_url": "https://www.nissan.de/content/dam/Nissan/de/Pricelists_and_Brochures/Leaf/leaf-preisliste.pdf",
        "source_sha256": "96a8b957915f49f249be9461e1500ff33a514cb2b286af351c3e3e0fb0a442e4",
        "bytes": 5563862,
        "content_type": "application/pdf",
        "artifact_relpath": "data/research/price_atlas/dach008/artifacts/nissan_leaf_preisliste_2026-11-03.pdf",
        "applicable_date": "2026-11-03",
        "applicable_date_note": "Nissan Leaf German price list; footer states Stand: 03.11.2026 (day precision).",
        "market": "DE",
    },
}


def _r4_evidence(
    *,
    config_id: str,
    source_key: str,
    make: str,
    model: str,
    display_model: str,
    power_kw: int,
    power_ps: int,
    drivetrain: str,
    variant_designation: str | None = None,
    battery_pair: tuple[float, ...] | None = None,
    min_model_year: int | None = None,
    exact_model_year: int | None = None,
    excluded_generations: tuple[str, ...] = (),
    locator: str,
    excerpt: str,
    price_eur: float,
    price_trim: str | None,
    price_type: str,
    price_excerpt: str,
    price_locator: str,
    match_basis_extra: str | None = None,
) -> dict[str, Any]:
    src = R4_OFFICIAL_SOURCES[source_key]
    parts = [f"make={make}", f"model={model}"]
    if variant_designation:
        parts.append(f"variant_designation={variant_designation}")
    parts.extend([f"power_kw={power_kw}", f"power_ps={power_ps}"])
    if battery_pair:
        parts.append("battery_kwh=" + "/".join(f"{x:g}" for x in battery_pair))
    parts.append(f"drivetrain={drivetrain}")
    if min_model_year is not None:
        parts.append(f"model_year>={min_model_year}")
    if exact_model_year is not None:
        parts.append(f"model_year={exact_model_year}")
    if match_basis_extra:
        parts.append(match_basis_extra)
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
        "min_model_year": min_model_year,
        "exact_model_year": exact_model_year,
        "excluded_generations": list(excluded_generations),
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


_R4_EVIDENCE_LIST: list[dict[str, Any]] = [
    # Mission B: Kia EV3 MY2025 Long Range FWD (documented equivalence to DE trims).
    _r4_evidence(
        config_id="kia.ev3.sv1.long-range-fwd.my2025.bev",
        source_key="kia_ev3_de_preisliste_my2025_2025_05_21",
        make="Kia", model="EV3", display_model="Kia EV3",
        variant_designation="Long Range", power_kw=150, power_ps=204,
        battery_pair=(81.4,), drivetrain="FWD", exact_model_year=2025,
        locator="Kia EV3 Preisliste Modelljahr 2025, Stand 21. Mai 2025; page 4 'Preise' table, row '81,4-kWh-Batterie, 150 kW (204 PS), Frontantrieb', column Air",
        excerpt="Kia EV3 81,4-kWh-Batterie, 150 kW (204 PS), Frontantrieb: Air 41.390,00 EUR inkl. 19% MwSt.; Earth 43.690,00 EUR; GT-line 48.690,00 EUR (Modelljahr 2025, Stand 21. Mai 2025).",
        price_eur=41390.0, price_trim="Air",
        price_type="unverbindliche Preisempfehlung der Kia Deutschland GmbH inkl. 19% MwSt. (Einstiegsausstattung Air)",
        price_excerpt="EV3 81,4-kWh-Batterie, 150 kW (204 PS), Frontantrieb, Air: 41.390,00 EUR inkl. 19% MwSt. (Modelljahr 2025, Stand 21. Mai 2025).",
        price_locator="page 4 'Preise' table, 81,4-kWh FWD row, column Air",
        match_basis_extra="documented_equivalence=MY2025_Long_Range_FWD_german_trims_Air_Earth_GTline_base_Air",
    ),
    # Mission B: Kia Niro EV MY2024 historical edition.
    _r4_evidence(
        config_id="kia.niro.sg2.ev-150-kw-64-8-kwh.fwd.crossover-suv.my2025.bev",
        source_key="kia_niro_ev_de_preisliste_my2024_2024_02_05",
        make="Kia", model="Niro", display_model="Kia Niro EV",
        variant_designation=None, power_kw=150, power_ps=204,
        battery_pair=(64.8,), drivetrain="FWD",
        locator="Kia Niro EV Preisliste Modelljahr 2024, Stand 5. Februar 2024; page 2 'Preise' table, row 'Elektromotor 64,8 kWh 150 (204) ... 16,2 ...', columns Vision/Inspiration",
        excerpt="Kia Niro EV Elektromotor 64,8 kWh, 150 kW (204 PS), 16,2 kWh/100 km, 0 g/km: Vision 45.690,00 EUR inkl. 19% MwSt.; Inspiration 47.590,00 EUR (Modelljahr 2024, Stand 5. Februar 2024).",
        price_eur=45690.0, price_trim="Vision",
        price_type="unverbindliche Preisempfehlung der Kia Deutschland GmbH inkl. 19% MwSt. (Einstiegsausstattung Vision)",
        price_excerpt="Kia Niro EV 64,8 kWh 150 kW (204 PS), Vision: 45.690,00 EUR inkl. 19% MwSt. (Modelljahr 2024, Stand 5. Februar 2024).",
        price_locator="page 2 'Preise' table, row 'Elektromotor 64,8 kWh 150 (204)', column Vision",
        match_basis_extra="historical_edition=MY2024;official_gross_mass_2200_kg;official_own_weight_1757_1814_kg",
    ),
    # Mission B: Skoda Elroq 50 generation-I historical edition.
    _r4_evidence(
        config_id="skoda.elroq.elroq-i-model-period-01-2025-04-2026.50-125-kw-170-ps.bev",
        source_key="skoda_elroq_de_preisliste_2025_08_18",
        make="Skoda", model="Elroq", display_model="Skoda Elroq",
        variant_designation="50", power_kw=125, power_ps=170, drivetrain="RWD",
        locator="Preise und Ausstattung Elroq 2025, page 1 'Motoren' table, column 50; footnote 'Stromverbrauch (kombiniert): 15,7 - 17,1 kWh/100 km'",
        excerpt="Elroq 50: 33.900,00 EUR; 50: 125 kW (170 PS); Stromverbrauch (kombiniert) 15,7 - 17,1 kWh/100 km (Preise und Ausstattung Elroq 2025; PDF edition 2025-08-18).",
        price_eur=33900.0, price_trim=None,
        price_type="unverbindliche Preisempfehlung inkl. 19% MwSt. (Elroq 50)",
        price_excerpt="Elroq 50: 33.900,00 EUR inkl. 19% MwSt. (Preise und Ausstattung Elroq 2025; 125 kW/170 PS; 15,7-17,1 kWh/100 km).",
        price_locator="page 1 'Motoren' table, column 50",
        match_basis_extra="historical_edition=Elroq_2025;battery_not_stated_in_source",
    ),
    # Mission B: Skoda Elroq 60 generation-I historical edition.
    _r4_evidence(
        config_id="skoda.elroq.elroq-i-model-period-01-2025-04-2026.60-150-kw-204-ps.bev",
        source_key="skoda_elroq_de_press_2024_12_20",
        make="Skoda", model="Elroq", display_model="Skoda Elroq",
        variant_designation="60", power_kw=150, power_ps=204,
        battery_pair=(59.0, 63.0), drivetrain="RWD",
        locator="Pressemitteilung 20. Dezember 2024; Tabelle 'Skoda Elroq - Motorisierungen und Preise in Euro', Zeile 'Elroq 60 150 kW (204 PS) 1-Gang (EV) 38.400'; Text '63 kWh (59 kWh netto)'",
        excerpt="Elroq 60 150 kW (204 PS), 1-Gang (EV), Preis 38.400 EUR; Batterie 63 kWh (59 kWh netto); WLTP 15,82-15,96 kWh/100 km (Pressemitteilung Skoda Auto Deutschland, 20. Dezember 2024).",
        price_eur=38400.0, price_trim=None,
        price_type="unverbindliche Preisempfehlung inkl. 19% MwSt. (Elroq 60)",
        price_excerpt="Skoda Elroq 60 150 kW (204 PS), 1-Gang (EV): 38.400 EUR (Pressemitteilung 20. Dezember 2024).",
        price_locator="Pressemitteilungstabelle 'Skoda Elroq - Motorisierungen und Preise in Euro', row Elroq 60",
        match_basis_extra="historical_edition=Elroq_2024-12-20",
    ),
    # Mission B: Skoda Enyaq facelift-2025 historical edition (9 Jan 2025).
    _r4_evidence(
        config_id="skoda.enyaq.facelift-2025.60.rwd.suv.my2025.bev",
        source_key="skoda_enyaq_de_press_2025_01_09",
        make="Skoda", model="Enyaq", display_model="Skoda Enyaq",
        variant_designation="60", power_kw=150, power_ps=204,
        battery_pair=(63.0,), drivetrain="RWD",
        locator="Pressemitteilung 9. Januar 2025; Tabelle 'Skoda Enyaq - Motorisierungen und Preise in Euro', Zeile 'Enyaq 60 150 kW (204 PS) 1-Gang (EV), Heck 44.400'; Text WLTP 15,5-16,7 kWh/100 km",
        excerpt="Enyaq 60 150 kW (204 PS), 1-Gang (EV), Heck: 44.400 EUR; Stromverbrauch 15,5-16,7 kWh/100 km; Batterie 63 kWh brutto (Pressemitteilung Skoda Auto Deutschland, 9. Januar 2025).",
        price_eur=44400.0, price_trim=None,
        price_type="unverbindliche Preisempfehlung inkl. 19% MwSt. (Enyaq 60)",
        price_excerpt="Skoda Enyaq 60 150 kW (204 PS), Heck: 44.400 EUR (Pressemitteilung 9. Januar 2025).",
        price_locator="Preistabelle 'Skoda Enyaq - Motorisierungen und Preise in Euro', row Enyaq 60",
        match_basis_extra="historical_edition=MY2025_facelift_2025-01-09",
    ),
    _r4_evidence(
        config_id="skoda.enyaq.facelift-2025.85.rwd.suv.my2025.bev",
        source_key="skoda_enyaq_de_press_2025_01_09",
        make="Skoda", model="Enyaq", display_model="Skoda Enyaq",
        variant_designation="85", power_kw=210, power_ps=286,
        battery_pair=(82.0,), drivetrain="RWD",
        locator="Pressemitteilung 9. Januar 2025; Tabelle 'Skoda Enyaq - Motorisierungen und Preise in Euro', Zeile 'Enyaq 85 210 kW (286 PS) 1-Gang (EV), Heck 48.900'; Text WLTP 14,9-16,0 kWh/100 km",
        excerpt="Enyaq 85 210 kW (286 PS), 1-Gang (EV), Heck: 48.900 EUR; Stromverbrauch 14,9-16,0 kWh/100 km; Batterie 82 kWh brutto (Pressemitteilung Skoda Auto Deutschland, 9. Januar 2025).",
        price_eur=48900.0, price_trim=None,
        price_type="unverbindliche Preisempfehlung inkl. 19% MwSt. (Enyaq 85)",
        price_excerpt="Skoda Enyaq 85 210 kW (286 PS), Heck: 48.900 EUR (Pressemitteilung 9. Januar 2025).",
        price_locator="Preistabelle 'Skoda Enyaq - Motorisierungen und Preise in Euro', row Enyaq 85",
        match_basis_extra="historical_edition=MY2025_facelift_2025-01-09",
    ),
    _r4_evidence(
        config_id="skoda.enyaq-coupe.facelift-2025.60.rwd.suv.my2025.bev",
        source_key="skoda_enyaq_de_press_2025_01_09",
        make="Skoda", model="Enyaq Coupe", display_model="Skoda Enyaq Coupe",
        variant_designation="60", power_kw=150, power_ps=204,
        battery_pair=(63.0,), drivetrain="RWD",
        locator="Pressemitteilung 9. Januar 2025; Tabelle 'Skoda Enyaq Coupe - Motorisierungen und Preise in Euro', Zeile 'Enyaq Coupe 60 150 kW (204 PS) 1-Gang (EV), Heck 46.850'; Text WLTP 15,1-16,2 kWh/100 km",
        excerpt="Enyaq Coupe 60 150 kW (204 PS), 1-Gang (EV), Heck: 46.850 EUR; Stromverbrauch 15,1-16,2 kWh/100 km; Batterie 63 kWh brutto (Pressemitteilung Skoda Auto Deutschland, 9. Januar 2025).",
        price_eur=46850.0, price_trim=None,
        price_type="unverbindliche Preisempfehlung inkl. 19% MwSt. (Enyaq Coupe 60)",
        price_excerpt="Skoda Enyaq Coupe 60 150 kW (204 PS), Heck: 46.850 EUR (Pressemitteilung 9. Januar 2025).",
        price_locator="Preistabelle 'Skoda Enyaq Coupe - Motorisierungen und Preise in Euro', row Enyaq Coupe 60",
        match_basis_extra="historical_edition=MY2025_facelift_2025-01-09",
    ),
    _r4_evidence(
        config_id="skoda.enyaq-coupe.facelift-2025.85.rwd.suv.my2025.bev",
        source_key="skoda_enyaq_de_press_2025_01_09",
        make="Skoda", model="Enyaq Coupe", display_model="Skoda Enyaq Coupe",
        variant_designation="85", power_kw=210, power_ps=286,
        battery_pair=(82.0,), drivetrain="RWD",
        locator="Pressemitteilung 9. Januar 2025; Tabelle 'Skoda Enyaq Coupe - Motorisierungen und Preise in Euro', Zeile 'Enyaq Coupe 85 210 kW (286 PS) 1-Gang (EV), Heck 51.150'; Text WLTP 14,7-15,6 kWh/100 km",
        excerpt="Enyaq Coupe 85 210 kW (286 PS), 1-Gang (EV), Heck: 51.150 EUR; Stromverbrauch 14,7-15,6 kWh/100 km; Batterie 82 kWh brutto (Pressemitteilung Skoda Auto Deutschland, 9. Januar 2025).",
        price_eur=51150.0, price_trim=None,
        price_type="unverbindliche Preisempfehlung inkl. 19% MwSt. (Enyaq Coupe 85)",
        price_excerpt="Skoda Enyaq Coupe 85 210 kW (286 PS), Heck: 51.150 EUR (Pressemitteilung 9. Januar 2025).",
        price_locator="Preistabelle 'Skoda Enyaq Coupe - Motorisierungen und Preise in Euro', row Enyaq Coupe 85",
        match_basis_extra="historical_edition=MY2025_facelift_2025-01-09",
    ),
    _r4_evidence(
        config_id="skoda.enyaq-coupe.facelift-2025.85x.awd.suv.my2025.bev",
        source_key="skoda_enyaq_de_press_2025_01_09",
        make="Skoda", model="Enyaq Coupe", display_model="Skoda Enyaq Coupe",
        variant_designation="85x", power_kw=210, power_ps=286,
        battery_pair=(82.0,), drivetrain="AWD",
        locator="Pressemitteilung 9. Januar 2025; Tabelle 'Skoda Enyaq Coupe - Motorisierungen und Preise in Euro', Zeile 'Enyaq Coupe 85x 210 kW (286 PS) 2x1-Gang (EV), Allrad 53.400'; Text WLTP 15,4-16,3 kWh/100 km",
        excerpt="Enyaq Coupe 85x 210 kW (286 PS), 2x1-Gang (EV), Allrad: 53.400 EUR; Stromverbrauch 15,4-16,3 kWh/100 km; Batterie 82 kWh brutto (Pressemitteilung Skoda Auto Deutschland, 9. Januar 2025).",
        price_eur=53400.0, price_trim=None,
        price_type="unverbindliche Preisempfehlung inkl. 19% MwSt. (Enyaq Coupe 85x)",
        price_excerpt="Skoda Enyaq Coupe 85x 210 kW (286 PS), Allrad: 53.400 EUR (Pressemitteilung 9. Januar 2025).",
        price_locator="Preistabelle 'Skoda Enyaq Coupe - Motorisierungen und Preise in Euro', row Enyaq Coupe 85x",
        match_basis_extra="historical_edition=MY2025_facelift_2025-01-09",
    ),
    # Mission B: Skoda Enyaq / Enyaq Coupe RS historical edition (13 May 2025).
    _r4_evidence(
        config_id="skoda.enyaq.facelift-2025.rs.awd.suv.my2025.bev",
        source_key="skoda_enyaq_rs_de_press_2025_05_13",
        make="Skoda", model="Enyaq", display_model="Skoda Enyaq",
        variant_designation="RS", power_kw=250, power_ps=340,
        battery_pair=(79.0, 84.0), drivetrain="AWD",
        locator="Pressemitteilung 13. Mai 2025; Preistabelle 'Skoda Enyaq - Motorisierungen und Preise in Euro', Zeile 'Enyaq RS 250 kW (340 PS) ... 58.600'; Text '84 kWh (79 kWh netto)' und WLTP 16,0-16,6 kWh/100 km",
        excerpt="Enyaq RS 250 kW (340 PS), 84 kWh brutto / 79 kWh netto, Preis 58.600 EUR; Stromverbrauch 16,0-16,6 kWh/100 km (Pressemitteilung Skoda Auto Deutschland, 13. Mai 2025).",
        price_eur=58600.0, price_trim=None,
        price_type="unverbindliche Preisempfehlung inkl. 19% MwSt. (Enyaq RS)",
        price_excerpt="Skoda Enyaq RS 250 kW (340 PS): 58.600 EUR (Pressemitteilung 13. Mai 2025).",
        price_locator="Preistabelle 'Skoda Enyaq - Motorisierungen und Preise in Euro', row Enyaq RS",
        match_basis_extra="historical_edition=MY2025_RS_2025-05-13",
    ),
    _r4_evidence(
        config_id="skoda.enyaq-coupe.facelift-2025.rs.awd.suv.my2025.bev",
        source_key="skoda_enyaq_rs_de_press_2025_05_13",
        make="Skoda", model="Enyaq Coupe", display_model="Skoda Enyaq Coupe",
        variant_designation="RS", power_kw=250, power_ps=340,
        battery_pair=(79.0, 84.0), drivetrain="AWD",
        locator="Pressemitteilung 13. Mai 2025; Preistabelle 'Skoda Enyaq Coupe - Motorisierungen und Preise in Euro', Zeile 'Enyaq Coupe RS ... 60.850'; Text WLTP 15,8-16,2 kWh/100 km",
        excerpt="Enyaq Coupe RS 250 kW (340 PS), 84 kWh brutto / 79 kWh netto, Preis 60.850 EUR; Stromverbrauch 15,8-16,2 kWh/100 km (Pressemitteilung Skoda Auto Deutschland, 13. Mai 2025).",
        price_eur=60850.0, price_trim=None,
        price_type="unverbindliche Preisempfehlung inkl. 19% MwSt. (Enyaq Coupe RS)",
        price_excerpt="Skoda Enyaq Coupe RS 250 kW (340 PS): 60.850 EUR (Pressemitteilung 13. Mai 2025).",
        price_locator="Preistabelle 'Skoda Enyaq Coupe - Motorisierungen und Preise in Euro', row Enyaq Coupe RS",
        match_basis_extra="historical_edition=MY2025_RS_2025-05-13",
    ),
    # Mission C: Toyota bZ4X German price list (Stand August 2026).
    _r4_evidence(
        config_id="toyota.bz4x.123-kw-167-ps-bev-58-kwh-brutto-fwd-1-stufiges-reduktionsgetriebe-active.bev",
        source_key="toyota_bz4x_de_preisliste_2026_08",
        make="Toyota", model="bZ4X", display_model="Toyota bZ4X",
        power_kw=123, power_ps=167, battery_pair=(54.0, 58.0), drivetrain="FWD",
        min_model_year=2026,
        locator="Toyota bZ4X Preise und Fakten, Stand August 2026; page 2 'DIE PREISE', row 'Elektromotor, 123 kW (167 PS), Frontantrieb, 58 kWh Batterie', column bZ4X Comfort 42.990; page 9 'Batterie und Laden' brutto/netto 58/54 kWh",
        excerpt="bZ4X Elektromotor 123 kW (167 PS), Frontantrieb, 58 kWh Batterie: Comfort 42.990,- EUR; WLTP 13,9 kWh/100 km; Batterie 58/54 kWh brutto/netto; zulässiges Gesamtgewicht 2.465 kg, Leergewicht 2.014 kg (Stand August 2026).",
        price_eur=42990.0, price_trim="Comfort",
        price_type="unverbindliche Preisempfehlung der Toyota Deutschland GmbH inkl. 19% MwSt. zzgl. Überführungskosten (Ausstattungslinie Comfort)",
        price_excerpt="Toyota bZ4X 123 kW (167 PS) FWD 58 kWh: Comfort 42.990,- EUR inkl. 19% MwSt. (Preisliste Stand August 2026).",
        price_locator="page 2 'DIE PREISE' table, 123 kW/167 PS FWD row, column bZ4X Comfort",
        match_basis_extra="german_trim=Comfort;canonical_variant_trim_suffix_Active_not_DE",
    ),
    _r4_evidence(
        config_id="toyota.bz4x.165-kw-224-ps-bev-73-kwh-brutto-fwd-1-stufiges-reduktionsgetriebe-active-drive-lounge.bev",
        source_key="toyota_bz4x_de_preisliste_2026_08",
        make="Toyota", model="bZ4X", display_model="Toyota bZ4X",
        power_kw=165, power_ps=224, battery_pair=(69.0, 73.0), drivetrain="FWD",
        min_model_year=2026,
        locator="Toyota bZ4X Preise und Fakten, Stand August 2026; page 2 'DIE PREISE', row 'Elektromotor, 165 kW (224 PS), Frontantrieb, 73 kWh Batterie', columns Teamplayer 47.990 / Lounge 52.990; page 9 brutto/netto 73/69 kWh",
        excerpt="bZ4X Elektromotor 165 kW (224 PS), Frontantrieb, 73 kWh Batterie: Teamplayer 47.990,- EUR, Lounge 52.990,- EUR; WLTP 13,9-15,4 kWh/100 km; Batterie 73/69 kWh brutto/netto (Stand August 2026).",
        price_eur=47990.0, price_trim="Teamplayer",
        price_type="unverbindliche Preisempfehlung der Toyota Deutschland GmbH inkl. 19% MwSt. zzgl. Überführungskosten (niedrigste Ausstattungslinie Teamplayer)",
        price_excerpt="Toyota bZ4X 165 kW (224 PS) FWD 73 kWh: Teamplayer 47.990,- EUR inkl. 19% MwSt. (Preisliste Stand August 2026).",
        price_locator="page 2 'DIE PREISE' table, 165 kW/224 PS FWD row, column bZ4X Teamplayer",
        match_basis_extra="german_trim=Teamplayer;canonical_variant_trim_suffix_Active_Drive_Lounge_not_DE",
    ),
    _r4_evidence(
        config_id="toyota.bz4x.252-kw-343-ps-awd-bev-73-kwh-brutto-e-motor-vorn-165-kw-hinten-88-kw-1-stufiges-redu.bev",
        source_key="toyota_bz4x_de_preisliste_2026_08",
        make="Toyota", model="bZ4X", display_model="Toyota bZ4X",
        power_kw=252, power_ps=343, battery_pair=(69.0, 73.0), drivetrain="AWD",
        min_model_year=2026,
        locator="Toyota bZ4X Preise und Fakten, Stand August 2026; page 2 'DIE PREISE', row 'Elektromotor, 252 kW (343 PS), Allradantrieb, 73 kWh Batterie', columns Teamplayer 50.990 / Lounge 55.990; page 9 brutto/netto 73/69 kWh",
        excerpt="bZ4X Elektromotor 252 kW (343 PS), Allradantrieb, 73 kWh Batterie: Teamplayer 50.990,- EUR, Lounge 55.990,- EUR; WLTP 14,5-15,9 kWh/100 km; Batterie 73/69 kWh brutto/netto (Stand August 2026).",
        price_eur=50990.0, price_trim="Teamplayer",
        price_type="unverbindliche Preisempfehlung der Toyota Deutschland GmbH inkl. 19% MwSt. zzgl. Überführungskosten (niedrigste Ausstattungslinie Teamplayer)",
        price_excerpt="Toyota bZ4X 252 kW (343 PS) AWD 73 kWh: Teamplayer 50.990,- EUR inkl. 19% MwSt. (Preisliste Stand August 2026).",
        price_locator="page 2 'DIE PREISE' table, 252 kW/343 PS AWD row, column bZ4X Teamplayer",
        match_basis_extra="german_trim=Teamplayer;canonical_variant_trim_suffix_Active_Drive_Lounge_not_DE",
    ),
    # Mission C: Nissan Leaf Engage+ German price list (Stand 03.11.2026).
    _r4_evidence(
        config_id="nissan.leaf.gen3-2026.engage.fwd.my2026.bev",
        source_key="nissan_leaf_de_preisliste_2026_11_03",
        make="Nissan", model="Leaf", display_model="Nissan Leaf",
        variant_designation="Engage+", power_kw=160, power_ps=217,
        battery_pair=(75.1,), drivetrain="FWD", min_model_year=2026,
        locator="Nissan Leaf Preisliste, Stand 03.11.2026; page 3 'Ausstattungsvarianten' LEAF ENGAGE+ ab 42.700; page 28 'Technische Daten' 160 kW (217 PS), Batteriekapazität netto 75,1 kWh, WLTP 13,8-14,7 kWh/100 km; page 29 zulässiges Gesamtgewicht 2.400 kg, Leergewicht min. 1.956 kg",
        excerpt="LEAF ENGAGE+: 42.700 EUR inkl. 19% MwSt.; 160 kW (217 PS); Batteriekapazität netto 75,1 kWh; WLTP 13,8-14,7 kWh/100 km; zulässiges Gesamtgewicht 2.400 kg; Leergewicht min. 1.956 kg (Preisliste Stand 03.11.2026).",
        price_eur=42700.0, price_trim="Engage+",
        price_type="unverbindliche Preisempfehlung inkl. 19% MwSt. ab Auslieferungslager der Nissan Deutschland GmbH zzgl. Überführung und Zulassung (Ausstattungsvariante Engage+)",
        price_excerpt="Nissan Leaf ENGAGE+: ab 42.700 EUR inkl. 19% MwSt. (Preisliste Stand 03.11.2026).",
        price_locator="page 3 'Ausstattungsvarianten', LEAF ENGAGE+, 'ab 42.700'; page 28 Technische Daten 160 kW, 75,1 kWh netto",
        match_basis_extra="battery_net_kwh=75.1",
    ),
]

R4_DE_OFFICIAL_EVIDENCE_BY_CONFIG: dict[str, dict[str, Any]] = {
    e["config_id"]: e for e in _R4_EVIDENCE_LIST
}
if len(R4_DE_OFFICIAL_EVIDENCE_BY_CONFIG) != len(_R4_EVIDENCE_LIST):
    raise RuntimeError("duplicate config_id in R4_DE_OFFICIAL_EVIDENCE")


# Mission A: gross German list prices from the two retained official documents.
R4_EXISTING_OFFICIAL_PRICES: dict[str, dict[str, Any]] = {
    "opel.corsa.electric-156-ps-115-kw.bev": {
        "source_key": "opel_corsa_my26_de",
        "gross_list_price_eur": 31490.0,
        "trim": "Start",
        "price_type": "unverbindliche Preisempfehlung inkl. 19% MwSt. (Einstiegsausstattung Start)",
        "supporting_excerpt": "Electric 115 kW (156 PS) Automatik: Start 31.490 EUR, Edition 31.990 EUR, Yes 32.890 EUR, GS 34.290 EUR, Ultimate 36.890 EUR; 51 kWh netto; WLTP 14,5 kWh/100 km (offizielles Opel DE Datenblatt Corsa MY26).",
        "page_or_locator": "section 'Motoren und Preise' / row 'Electric 115 kW (156 PS) Automatik' (column Start)",
        "manufacturer": "Opel", "model": "Opel Corsa Electric", "power_kw": 115,
    },
    "peugeot.e-308-sw.p52-facelift.sw-elektro-156-55-4-kwh.fwd.estate-station-wagon.my2026.bev": {
        "source_key": "peugeot_308_308sw_preisliste_2026_12_01",
        "gross_list_price_eur": 43635.0,
        "trim": "Style",
        "price_type": "unverbindliche Preisempfehlung inkl. 19% MwSt. (Einstiegsausstattung Style)",
        "supporting_excerpt": "Elektromotor 156 (115 kW) - 55-kWh-Batterie: Style 43.635 EUR, Business 45.305 EUR, Allure Plus 46.595 EUR, GT Plus 51.020 EUR, GT Exclusive 51.740 EUR; WLTP 15,1-15,7 kWh/100 km (offizielle Peugeot DE Preisliste 308 / 308 SW, Stand 01.12.2026).",
        "page_or_locator": "page 4 'PREISE 308 SW' / row 'Elektromotor 156 (115 kW) - 55-kWh-Batterie' / column Style",
        "manufacturer": "Peugeot", "model": "Peugeot E-308 SW", "power_kw": 115,
    },
}


# Research attempt ledger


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


def _r4_doc(source_key: str, result: str) -> dict[str, Any]:
    src = R4_OFFICIAL_SOURCES[source_key]
    return {
        "source_key": source_key,
        "source_url": src["source_url"],
        "source_sha256": src["source_sha256"],
        "effective_date": src["applicable_date"],
        "result": result,
    }


RESEARCH_ATTEMPTS["Cupra"].update({
    "note": "R4 identity reconciliation processed 1 unresolved Cupra target (Born VZ): official 15.12.2026 list VZ 240 kW (326 PS)/79-84 kWh conflicts with canonical 59 kWh/70 kW identity -> IDENTITY_CONFLICT; kept UNCONFIRMED.",
})
RESEARCH_ATTEMPTS["Skoda"].update({
    "attempted_urls": [
        *RESEARCH_ATTEMPTS["Skoda"]["attempted_urls"],
        R4_OFFICIAL_SOURCES["skoda_elroq_de_preisliste_2025_08_18"]["source_url"],
        R4_OFFICIAL_SOURCES["skoda_elroq_de_press_2024_12_20"]["source_url"],
        R4_OFFICIAL_SOURCES["skoda_enyaq_de_press_2025_01_09"]["source_url"],
        R4_OFFICIAL_SOURCES["skoda_enyaq_rs_de_press_2025_05_13"]["source_url"],
    ],
    "documents_checked": [
        *RESEARCH_ATTEMPTS["Skoda"]["documents_checked"],
        _r4_doc("skoda_elroq_de_preisliste_2025_08_18", "used_for_R4_historical_match_Elroq_50"),
        _r4_doc("skoda_elroq_de_press_2024_12_20", "used_for_R4_historical_match_Elroq_60"),
        _r4_doc("skoda_enyaq_de_press_2025_01_09", "used_for_R4_historical_matches_Enyaq_facelift_2025"),
        _r4_doc("skoda_enyaq_rs_de_press_2025_05_13", "used_for_R4_historical_matches_Enyaq_RS"),
    ],
    "outcome": "official_german_price_list_verified",
    "outcome_label": ATTEMPT_OUTCOME_LABELS["official_german_price_list_verified"],
    "note": "R4 identity reconciliation processed 16 Skoda targets: 9 HISTORICAL_MATCH promoted, 5 POSSIBLE_DUPLICATE, 2 IDENTITY_CONFLICT; 2024/2025 official editions recovered and hashed; current 15.10.2026 list retained for conflict evidence.",
})
RESEARCH_ATTEMPTS["Kia"].update({
    "attempted_urls": [
        *RESEARCH_ATTEMPTS["Kia"]["attempted_urls"],
        R4_OFFICIAL_SOURCES["kia_ev3_de_preisliste_my2025_2025_05_21"]["source_url"],
        R4_OFFICIAL_SOURCES["kia_niro_ev_de_preisliste_my2024_2024_02_05"]["source_url"],
    ],
    "documents_checked": [
        *RESEARCH_ATTEMPTS["Kia"]["documents_checked"],
        _r4_doc("kia_ev3_de_preisliste_my2025_2025_05_21", "used_for_R4_documented_equivalence_EV3_Long_Range_MY2025"),
        _r4_doc("kia_niro_ev_de_preisliste_my2024_2024_02_05", "used_for_R4_historical_match_Niro_EV_MY2024"),
    ],
    "outcome": "official_german_price_list_verified",
    "outcome_label": ATTEMPT_OUTCOME_LABELS["official_german_price_list_verified"],
    "note": "R4 processed 3 Kia identity cases: EV3 Long Range MY2025 DOCUMENTED_EQUIVALENCE promoted (Air 41,390 EUR, Stand 21.05.2025), Niro EV MY2025 HISTORICAL_MATCH via MY2024 edition (Vision 45,690 EUR, Stand 05.02.2024), EV3 Standard POSSIBLE_DUPLICATE (kept UNCONFIRMED). Current kia.com Niro EV URL returned 404; MY2024/MY2025 PDFs are official Kia Deutschland documents stored via authorized dealer mirrors.",
})
RESEARCH_ATTEMPTS["Toyota"].update({
    "attempted_urls": [
        *RESEARCH_ATTEMPTS["Toyota"]["attempted_urls"],
        R4_OFFICIAL_SOURCES["toyota_bz4x_de_preisliste_2026_08"]["source_url"],
        "https://scene7.toyota.eu/is/content/toyotaeurope/toyota/nmsc/germany/broschueren-preislisten/preislisten/preisliste_proace.pdf",
    ],
    "documents_checked": [
        _r4_doc("toyota_bz4x_de_preisliste_2026_08", "used_for_R4_exact_identity_matches_bZ4X_3_configs"),
        {"source_key": "toyota_proace_de_preisliste", "source_url": "https://scene7.toyota.eu/is/content/toyotaeurope/toyota/nmsc/germany/broschueren-preislisten/preislisten/preisliste_proace.pdf", "source_sha256": None, "effective_date": None, "result": "http_404_not_found"},
    ],
    "outcome": "official_german_price_list_verified",
    "outcome_label": ATTEMPT_OUTCOME_LABELS["official_german_price_list_verified"],
    "note": "R4 retrieved official German Toyota bZ4X price list (Stand August 2026); 3 bZ4X configurations confirmed (Comfort/Teamplayer base trims; AT-derived variant trim suffixes are not DE designations). Proace Electric price-list URLs returned HTTP 404; 2 Proace targets remain UNCONFIRMED.",
})
RESEARCH_ATTEMPTS["Nissan"].update({
    "attempted_urls": [
        *RESEARCH_ATTEMPTS["Nissan"]["attempted_urls"],
        R4_OFFICIAL_SOURCES["nissan_leaf_de_preisliste_2026_11_03"]["source_url"],
        "https://www.nissan.de/content/dam/Nissan/de/Pricelists_and_Brochures/Townstar-Kombi/townstar-ev-kombi-preisliste.pdf",
    ],
    "documents_checked": [
        _r4_doc("nissan_leaf_de_preisliste_2026_11_03", "used_for_R4_exact_identity_match_Leaf_Engage_plus"),
    ],
    "outcome": "official_german_price_list_verified",
    "outcome_label": ATTEMPT_OUTCOME_LABELS["official_german_price_list_verified"],
    "note": "R4 retrieved official Nissan Leaf price list (Stand 03.11.2026) and confirmed Leaf Engage+ 75 kWh (42,700 EUR); official Townstar EV Kombi price list (Stand 03.11.2026) was also inspected but lists separate L1 5-seater/L2 7-seater variants (gross 2,370/2,635 kg) while the target combines Kombi/Evalia designation and cannot be assigned uniquely without merging variants; Townstar remains UNCONFIRMED.",
})
RESEARCH_ATTEMPTS["Suzuki"].update({
    "attempted_urls": [
        *RESEARCH_ATTEMPTS["Suzuki"]["attempted_urls"],
        "https://presse.suzuki.de/cms/api/delivery/file/portal_1/page_2797/widget_18501/de/Suzuki_Deutschland_e-VITARA_Preise.original.pdf",
    ],
    "note": "R4 retrieved official Suzuki Deutschland e-Vitara price press PDF (17.12.2025): German trims are Club, Comfort, Comfort+; the unresolved inventory targets specify trim Shine, which is not a German trim designation; no exact match promoted (both targets remain UNCONFIRMED).",
})
RESEARCH_ATTEMPTS["Renault"].update({
    "attempted_urls": [
        *RESEARCH_ATTEMPTS["Renault"]["attempted_urls"],
        "https://www.renault.de/elektromodelle/r4-e-tech-elektrisch-my26/versionen-und-preise.html",
        "https://www.renault.de/elektromodelle/scenic-e-tech-elektrisch/versionen-und-preise.html",
        "https://www.renault.de/elektromodelle/megane-e-tech-elektrisch/versionen-und-preise.html",
    ],
    "note": "R4 official Renault DE version/price pages inspected (R4, Scenic, Megane) together with repository archives; no archived official German PDF edition or trim/technical match verified for 13 unresolved configurations; none promoted.",
})
RESEARCH_ATTEMPTS["Volkswagen"].update({
    "attempted_urls": [
        *RESEARCH_ATTEMPTS["Volkswagen"]["attempted_urls"],
        "https://www.volkswagen.de/de/modelle/der-neue-id3-neo.html",
        "https://www.volkswagen.de/de/modelle/id7.html",
    ],
    "note": "R4 official VW DE ID.3 Neo/ID.7/ID. Polo model pages inspected; pages show from-prices/model line-ups but no archived official price list edition matching the 12 unresolved configurations; none promoted.",
})
RESEARCH_ATTEMPTS["smart"].update({
    "attempted_urls": [
        *RESEARCH_ATTEMPTS["smart"]["attempted_urls"],
        "https://de.smart.com/de/models/",
    ],
    "note": "R4 official smart DE model/specification pages inspected; no archived official German price list edition verified for 9 unresolved configurations; none promoted.",
})
RESEARCH_ATTEMPTS["BYD"].update({
    "attempted_urls": [
        "https://www.byd.com/de",
        "https://www.byd.com/de/model/atto2",
    ],
    "note": "R4 official BYD DE model page inspected; available pricing was promotional/financing-led and no clean official gross list-price edition matched the 8 unresolved configurations; none promoted.",
})
RESEARCH_ATTEMPTS["MG"].update({
    "attempted_urls": [
        *RESEARCH_ATTEMPTS["MG"]["attempted_urls"],
        "https://www.mgmotor.de/configurator/mg4-urban",
        "https://www.mgmotor.de/configurator/mgs5-ev",
        "https://www.mgmotor.de/model/mgs5",
    ],
    "note": "R4 official MG DE configurator/model pages inspected; MGS5 variants/battery/power do not match the 4 unresolved target identities and MG4 is a different model; none promoted.",
})
for _make, _extra_url, _note in [
    ("Alpine", "https://www.alpinecars.de/", "R4 official site and repository archives rechecked; no exact-variant German price list/technical document verified for the 1 unresolved target."),
    ("Dongfeng", "https://www.dongfeng-global.com/", "R4 global site rechecked; no German official model/price document verified for the 1 unresolved target."),
    ("Lotus", "https://www.lotuscars.com/de-de", "R4 official German site and repository archives rechecked; no exact-variant German price list/technical document verified for the 3 unresolved targets."),
    ("Polestar", "https://www.polestar.com/de/", "R4 official German site and repository archives rechecked; no archived official German price list matching the 1 unresolved target."),
    ("Rimac", "https://www.rimac-automobili.com/", "R4 official site rechecked; no German official model/price document verified for the 2 unresolved targets."),
    ("XPeng", "https://www.xpeng.com/de", "R4 official German site and repository archives rechecked; no exact-variant German price list/technical document verified for the 5 unresolved targets."),
]:
    RESEARCH_ATTEMPTS[_make].update({
        "attempted_urls": [*RESEARCH_ATTEMPTS[_make]["attempted_urls"], _extra_url],
        "note": _note,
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

# DACH-008-R4 precise unresolved reasons (remaining Mission B cases and checked Mission C cases).
UNRESOLVED_OFFICIAL_NOTES.update({
    "cupra.born.vz.bev": "R4 IDENTITY_CONFLICT: official CUPRA Born price list (Stand 15.12.2026) lists Born VZ as 240 kW (326 PS), 79 kWh netto / 84 kWh brutto; canonical record carries 59 kWh usable, 70 kW continuous and no peak power, which conflicts with the VZ identity; kept UNCONFIRMED.",
    "kia.ev3.standard.bev": "R4 POSSIBLE_DUPLICATE: official Kia EV3 price list (Stand 01.10.2026) lists MY2027 58,3-kWh FWD Air/Earth at 35.990/38.290 EUR and 81,4-kWh FWD Air/Earth/GT-line at 41.390/43.690/48.690 EUR; canonical target carries 50 kW continuous and no battery/peak value and is a likely duplicate of kia.ev3.sv.air-standard-range.suv.my2027.bev; not merged or minted; kept UNCONFIRMED.",
    "skoda.elroq-50-52-kwh-net-125-kw-max-70-kw-30-min-my2026.standard.bev": "R4 POSSIBLE_DUPLICATE: official Elroq 2025 price list lists Elroq 50 125 kW (170 PS) at 33.900 EUR; this canonical record is a likely duplicate of the generation-I Elroq 50 target skoda.elroq.elroq-i-model-period-01-2025-04-2026.50-125-kw-170-ps.bev; not merged or minted; kept UNCONFIRMED.",
    "skoda.elroq.50.bev": "R4 POSSIBLE_DUPLICATE: official Elroq 2025 price list lists Elroq 50 125 kW (170 PS) at 33.900 EUR; this canonical record is a likely duplicate of the generation-I Elroq 50 target skoda.elroq.elroq-i-model-period-01-2025-04-2026.50-125-kw-170-ps.bev; not merged or minted; kept UNCONFIRMED.",
    "skoda.enyaq-coupe.85.bev": "R4 IDENTITY_CONFLICT: official Skoda Enyaq Coupe price list (Stand 15.10.2026) and 2025 edition list Enyaq Coupe 85 as 210 kW (286 PS) with 77 kWh netto / 82 kWh brutto; canonical record carries 79 kWh usable (>82 gross family and not the 85 battery) and no peak power; exact identity not established; kept UNCONFIRMED.",
    "skoda.enyaq-coupe.gen2-facelift-2025.85x.awd.suv.my2026.bev": "R4 POSSIBLE_DUPLICATE: official Skoda press release 09.01.2025 lists Enyaq Coupe 85x 210 kW (286 PS), 82 kWh brutto, 53.400 EUR; canonical record matches 77/82 kWh and 210 kW but labels gen2 MY2026 and has no WLTP/mass/own-weight; likely duplicate of skoda.enyaq-coupe.facelift-2025.85x.awd.suv.my2025.bev; not merged or minted; kept UNCONFIRMED.",
    "skoda.enyaq.bev-220-kw-299-ps-2-elektromotoren-85x.bev": "R4 IDENTITY_CONFLICT: official Skoda Enyaq price list (Stand 15.10.2026) lists Enyaq 85x as 220 kW (299 PS) with 77 kWh netto / 82 kWh brutto; canonical record carries 58 kWh usable, conflicting with the 85x battery identity; kept UNCONFIRMED.",
    "skoda.enyaq.gen2-facelift-2025.60.rwd.suv.my2026.bev": "R4 POSSIBLE_DUPLICATE: official Skoda press release 09.01.2025 lists Enyaq 60 150 kW (204 PS), 63 kWh brutto, 44.400 EUR; canonical record carries 150 kW but 58 kWh usable / 61 kWh gross and gen2 MY2026, likely duplicate of skoda.enyaq.facelift-2025.60.rwd.suv.my2025.bev; not merged or minted; kept UNCONFIRMED.",
    "skoda.enyaq.gen2-facelift-2025.85x.awd.suv.my2026.bev": "R4 POSSIBLE_DUPLICATE: current Skoda Enyaq price list (Stand 15.10.2026) lists Enyaq 85x as 220 kW (299 PS), while canonical gen2 record carries 210 kW and no technical mass/WLTP values; likely duplicate/variant conflict of confirmed Enyaq 85x (skoda.enyaq.85x-awd.bev); not merged or minted; kept UNCONFIRMED.",
    "nissan.townstar.kombi-evalia-ev-45-kwh-90-kw-122-ps-bev-44-kwh-nutzbar-fwd-1-gang-reduktionsgetriebe.bev": "Official Nissan Townstar EV Kombi price list (Stand 03.11.2026) inspected: separate L1 5-seater (Acenta 36.490 EUR, gross 2.370 kg, WLTP 19,3-20,1) and L2 7-seater (Acenta 41.820 EUR, gross 2.635 kg) variants; canonical target combines Kombi/Evalia designation and cannot be uniquely assigned without merging variants; kept UNCONFIRMED.",
    "toyota.proace.electric-50-kwh-100-kw-136-ps-bev-1-gang-reduktionsgetriebe-fwd.bev": "R4 official Toyota Proace Electric price-list URLs returned HTTP 404; no applicable current German price list retrieved; kept UNCONFIRMED.",
    "suzuki.vitara-e-vitara.vitara-ii-facelift-ab-07-2024-e-vitara-ab-01-2026.e-vitara-61-kwh-2wd-shine-128-kw-174-ps-stand-jan-2026.bev": "R4 official Suzuki Deutschland e-Vitara price press PDF (17.12.2025) lists German trims Club/Comfort/Comfort+; canonical target trim Shine is not a German trim designation; no exact identity match; kept UNCONFIRMED.",
    "suzuki.vitara-e-vitara.vitara-ii-facelift-ab-07-2024-e-vitara-ab-01-2026.e-vitara-61-kwh-allgrip-e-shine-135-kw-183-ps-stand-jan-2026.bev": "R4 official Suzuki Deutschland e-Vitara price press PDF (17.12.2025) lists German trims Club/Comfort/Comfort+; canonical target trim Shine is not a German trim designation; no exact identity match; kept UNCONFIRMED.",
})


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
    for registry in (NEW_OFFICIAL_SOURCES, R4_OFFICIAL_SOURCES):
        for key, src in sorted(registry.items()):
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
        pair_set = {float(x) for x in pair}
        canon = {
            float(specs[k])
            for k in ("battery_usable_kwh", "battery_gross_kwh")
            if isinstance(specs.get(k), (int, float)) and specs[k] > 0
        }
        if len(pair_set) >= 2:
            if canon and not canon.issubset(pair_set):
                raise SystemExit(f"new official evidence battery mismatch for {cid}: {canon} not subset of {pair_set}")
        elif canon and pair_set.isdisjoint(canon):
            raise SystemExit(f"new official evidence battery mismatch for {cid}: {pair_set} not in {canon}")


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


def validate_r4_official_record(rec: dict[str, Any], cfg: dict[str, Any]) -> None:
    cid = rec["config_id"]
    if fold_text(rec["make"]) != fold_text(cfg.get("make")):
        raise SystemExit(f"R4 official evidence make mismatch: {cid}")
    if fold_text(rec["model"]) != fold_text(cfg.get("model")):
        raise SystemExit(f"R4 official evidence model mismatch: {cid}")
    if rec["drivetrain"] != (cfg.get("drivetrain") or "").upper():
        raise SystemExit(f"R4 official evidence drivetrain mismatch: {cid}")
    if rec.get("excluded_generations") and cfg.get("generation") in rec["excluded_generations"]:
        raise SystemExit(f"R4 official evidence excluded generation: {cid}")
    my = cfg.get("model_year")
    if rec.get("exact_model_year") is not None and my != rec["exact_model_year"]:
        raise SystemExit(f"R4 official evidence exact model year mismatch: {cid} ({my})")
    if rec.get("min_model_year") is not None and (not isinstance(my, int) or my < rec["min_model_year"]):
        raise SystemExit(f"R4 official evidence model year mismatch: {cid} ({my})")
    desig = rec.get("variant_designation")
    if desig:
        vf = fold_text(cfg.get("variant"))
        tok = fold_text(desig)
        if not re.search(r"(?<![a-z0-9])" + re.escape(tok) + r"(?![a-z0-9])", vf):
            raise SystemExit(f"R4 official evidence variant designation {desig!r} not in {cfg.get('variant')!r}: {cid}")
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
        raise SystemExit(f"R4 official evidence power mismatch for {cid}: {powers} vs {rec['power_kw']}")
    mps = re.search(r"(\d{2,3})\s*ps(?![a-z])", variant, re.I)
    if mps and int(mps.group(1)) != rec["power_ps"]:
        raise SystemExit(f"R4 official evidence PS mismatch for {cid}")
    pair = rec.get("battery_pair")
    if pair:
        pair_set = {float(x) for x in pair}
        canon = {
            float(specs[k])
            for k in ("battery_usable_kwh", "battery_gross_kwh")
            if isinstance(specs.get(k), (int, float)) and specs[k] > 0
        }
        if len(pair_set) >= 2:
            if canon and not canon.issubset(pair_set):
                raise SystemExit(f"R4 official evidence battery mismatch for {cid}: {canon} not subset of {pair_set}")
        elif canon and pair_set.isdisjoint(canon):
            raise SystemExit(f"R4 official evidence battery mismatch for {cid}: {pair_set} not in {canon}")


def r4_evidence_for_target(target: dict[str, Any], cfg: dict[str, Any]) -> list[dict[str, Any]]:
    rec = R4_DE_OFFICIAL_EVIDENCE_BY_CONFIG.get(target["config_id"])
    if not rec:
        return []
    validate_r4_official_record(rec, cfg)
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


# Mission B identity reconciliation metadata (20 cases; duplicates are recorded, never merged).
R4_IDENTITY_CASES: dict[str, dict[str, Any]] = {
    "kia.ev3.sv1.long-range-fwd.my2025.bev": {
        "outcome": "DOCUMENTED_EQUIVALENCE",
        "official_designation": "Kia EV3 81,4-kWh-Batterie, 150 kW (204 PS), Frontantrieb (Air/Earth/GT-line)",
        "official_generation": "SV1", "official_model_year": 2025,
        "official_battery_gross_kwh": None, "official_battery_usable_kwh": 81.4,
        "official_body_style": "SUV", "official_trim": "Air (base); Earth; GT-line",
        "official_german_designation": "Kia EV3 81,4-kWh-Batterie, 150 kW (204 PS), Frontantrieb, Air/Earth/GT-line",
        "official_availability_period": "Modelljahr 2025; official Kia Deutschland price list Stand 21. Mai 2025",
        "comparison_assessment": "Model year 2025, SV1 and 150 kW/204 PS FWD Long Range match; canonical trim is absent, so German trims Air/Earth/GT-line are a documented equivalence and base Air is priced. Source calls the battery 81.4 kWh without gross/net distinction.",
        "notes": "Promoted as DOCUMENTED_EQUIVALENCE; price 41,390 EUR gross for base Air; battery fields remain from canonical ledger (null) and are not manufactured.",
    },
    "kia.niro.sg2.ev-150-kw-64-8-kwh.fwd.crossover-suv.my2025.bev": {
        "outcome": "HISTORICAL_MATCH",
        "official_designation": "Kia Niro EV Elektromotor 64,8 kWh, 150 kW (204 PS), 16,2 kWh/100 km (Vision/Inspiration)",
        "official_generation": "SG2", "official_model_year": 2024,
        "official_battery_gross_kwh": None, "official_battery_usable_kwh": 64.8,
        "official_body_style": "Crossover SUV", "official_trim": "Vision (base); Inspiration",
        "official_german_designation": "Kia Niro EV 64,8 kWh, 150 kW (204 PS), Vision/Inspiration",
        "official_availability_period": "Modelljahr 2024; official Kia Deutschland price list Stand 5. Februar 2024 (earlier edition)",
        "comparison_assessment": "Generation SG2, 64.8 kWh battery, 150 kW/204 PS, FWD and WLTP 16.2 match the MY2024 German edition; target model year is 2025 and official weights (gross 2,200 kg, own 1,757-1,814 kg) differ slightly from canonical (2,230/1,737 kg).",
        "notes": "Promoted as HISTORICAL_MATCH using MY2024 edition; price 45,690 EUR gross for base Vision; weight variance documented, not hidden.",
    },
    "skoda.elroq.elroq-i-model-period-01-2025-04-2026.50-125-kw-170-ps.bev": {
        "outcome": "HISTORICAL_MATCH",
        "official_designation": "Skoda Elroq 50, 125 kW (170 PS), Stromverbrauch 15,7-17,1 kWh/100 km",
        "official_generation": "Elroq I (model period 2025-01 to 2026-04)", "official_model_year": 2025,
        "official_battery_gross_kwh": None, "official_battery_usable_kwh": None,
        "official_body_style": "SUV", "official_trim": "Elroq 50 (entry model)",
        "official_german_designation": "Skoda Elroq 50 125 kW (170 PS)",
        "official_availability_period": "Elroq 2025 edition (PDF 2025-08-18); target generation-I model period 2025-01 to 2026-04",
        "comparison_assessment": "Variant 50, 125 kW/170 PS, RWD and WLTP 15.7-17.1 match; generation-I period matches; price list does not print battery gross/usable, so canonical 52/55 kWh is not contradicted but source is silent on battery.",
        "notes": "Promoted as HISTORICAL_MATCH; price 33,900 EUR gross; battery gross/usable remain canonical values and are not attributed to this source.",
    },
    "skoda.elroq.elroq-i-model-period-01-2025-04-2026.60-150-kw-204-ps.bev": {
        "outcome": "HISTORICAL_MATCH",
        "official_designation": "Skoda Elroq 60, 150 kW (204 PS), 63 kWh brutto / 59 kWh netto",
        "official_generation": "Elroq I (model period 2025-01 to 2026-04)", "official_model_year": 2025,
        "official_battery_gross_kwh": 63.0, "official_battery_usable_kwh": 59.0,
        "official_body_style": "SUV", "official_trim": "Elroq 60",
        "official_german_designation": "Skoda Elroq 60 150 kW (204 PS), 1-Gang (EV)",
        "official_availability_period": "Elroq launch press release 20.12.2024; generation-I model period 2025-01 to 2026-04",
        "comparison_assessment": "Generation-I period, variant 60, 150 kW/204 PS, RWD, 59 kWh usable / 63 kWh gross and WLTP 15.82-15.96 match canonical values.",
        "notes": "Promoted as HISTORICAL_MATCH; price 38,400 EUR gross.",
    },
    "skoda.enyaq-coupe.facelift-2025.60.rwd.suv.my2025.bev": {
        "outcome": "HISTORICAL_MATCH",
        "official_designation": "Skoda Enyaq Coupe 60, 150 kW (204 PS), 1-Gang (EV), Heck",
        "official_generation": "facelift-2025", "official_model_year": 2025,
        "official_battery_gross_kwh": 63.0, "official_battery_usable_kwh": None,
        "official_body_style": "SUV Coupe", "official_trim": "Enyaq Coupe 60",
        "official_german_designation": "Skoda Enyaq Coupe 60 150 kW (204 PS), 1-Gang (EV), Heck",
        "official_availability_period": "MY2025 facelift; order start 09.01.2025 (superseded by 15.10.2026 list)",
        "comparison_assessment": "Generation facelift-2025, MY2025, 60 variant, 150 kW/204 PS, RWD, 63 kWh gross and WLTP 15.1-16.2 match canonical (59 kWh usable canonical; press release states gross battery only).",
        "notes": "Promoted as HISTORICAL_MATCH; price 46,850 EUR gross.",
    },
    "skoda.enyaq-coupe.facelift-2025.85.rwd.suv.my2025.bev": {
        "outcome": "HISTORICAL_MATCH",
        "official_designation": "Skoda Enyaq Coupe 85, 210 kW (286 PS), 1-Gang (EV), Heck",
        "official_generation": "facelift-2025", "official_model_year": 2025,
        "official_battery_gross_kwh": 82.0, "official_battery_usable_kwh": None,
        "official_body_style": "SUV Coupe", "official_trim": "Enyaq Coupe 85",
        "official_german_designation": "Skoda Enyaq Coupe 85 210 kW (286 PS), 1-Gang (EV), Heck",
        "official_availability_period": "MY2025 facelift; order start 09.01.2025 (superseded by 15.10.2026 list)",
        "comparison_assessment": "Generation facelift-2025, MY2025, 85 variant, 210 kW/286 PS, RWD, 82 kWh gross, WLTP 14.7-15.6 match canonical; source states gross battery only, canonical usable 77 kWh consistent with 82 gross family.",
        "notes": "Promoted as HISTORICAL_MATCH; price 51,150 EUR gross.",
    },
    "skoda.enyaq-coupe.facelift-2025.85x.awd.suv.my2025.bev": {
        "outcome": "HISTORICAL_MATCH",
        "official_designation": "Skoda Enyaq Coupe 85x, 210 kW (286 PS), 2x1-Gang (EV), Allrad",
        "official_generation": "facelift-2025", "official_model_year": 2025,
        "official_battery_gross_kwh": 82.0, "official_battery_usable_kwh": None,
        "official_body_style": "SUV Coupe", "official_trim": "Enyaq Coupe 85x",
        "official_german_designation": "Skoda Enyaq Coupe 85x 210 kW (286 PS), 2x1-Gang (EV), Allrad",
        "official_availability_period": "MY2025 facelift; order start 09.01.2025 (superseded by 15.10.2026 list)",
        "comparison_assessment": "Generation facelift-2025, MY2025, 85x variant, 210 kW/286 PS, AWD, 82 kWh gross, WLTP 15.4-16.3 match canonical.",
        "notes": "Promoted as HISTORICAL_MATCH; price 53,400 EUR gross.",
    },
    "skoda.enyaq-coupe.facelift-2025.rs.awd.suv.my2025.bev": {
        "outcome": "HISTORICAL_MATCH",
        "official_designation": "Skoda Enyaq Coupe RS, 250 kW (340 PS), 84 kWh brutto / 79 kWh netto",
        "official_generation": "facelift-2025", "official_model_year": 2025,
        "official_battery_gross_kwh": 84.0, "official_battery_usable_kwh": 79.0,
        "official_body_style": "SUV Coupe", "official_trim": "Enyaq Coupe RS",
        "official_german_designation": "Skoda Enyaq Coupe RS 250 kW (340 PS)",
        "official_availability_period": "MY2025 RS order start 13.05.2025 (superseded by 15.10.2026 list)",
        "comparison_assessment": "Generation facelift-2025, MY2025, RS variant, 250 kW/340 PS, AWD, 79/84 kWh and WLTP 15.8-16.2 match canonical values.",
        "notes": "Promoted as HISTORICAL_MATCH; price 60,850 EUR gross.",
    },
    "skoda.enyaq.facelift-2025.60.rwd.suv.my2025.bev": {
        "outcome": "HISTORICAL_MATCH",
        "official_designation": "Skoda Enyaq 60, 150 kW (204 PS), 1-Gang (EV), Heck",
        "official_generation": "facelift-2025", "official_model_year": 2025,
        "official_battery_gross_kwh": 63.0, "official_battery_usable_kwh": None,
        "official_body_style": "SUV", "official_trim": "Enyaq 60",
        "official_german_designation": "Skoda Enyaq 60 150 kW (204 PS), 1-Gang (EV), Heck",
        "official_availability_period": "MY2025 facelift; order start 09.01.2025 (superseded by 15.10.2026 list)",
        "comparison_assessment": "Generation facelift-2025, MY2025, 60 variant, 150 kW/204 PS, RWD, 63 kWh gross and WLTP 15.5-16.7 match canonical (59 kWh usable canonical; press release states gross battery only).",
        "notes": "Promoted as HISTORICAL_MATCH; price 44,400 EUR gross.",
    },
    "skoda.enyaq.facelift-2025.85.rwd.suv.my2025.bev": {
        "outcome": "HISTORICAL_MATCH",
        "official_designation": "Skoda Enyaq 85, 210 kW (286 PS), 1-Gang (EV), Heck",
        "official_generation": "facelift-2025", "official_model_year": 2025,
        "official_battery_gross_kwh": 82.0, "official_battery_usable_kwh": None,
        "official_body_style": "SUV", "official_trim": "Enyaq 85",
        "official_german_designation": "Skoda Enyaq 85 210 kW (286 PS), 1-Gang (EV), Heck",
        "official_availability_period": "MY2025 facelift; order start 09.01.2025 (superseded by 15.10.2026 list)",
        "comparison_assessment": "Generation facelift-2025, MY2025, 85 variant, 210 kW/286 PS, RWD, 82 kWh gross and WLTP 14.9-16.0 match canonical.",
        "notes": "Promoted as HISTORICAL_MATCH; price 48,900 EUR gross.",
    },
    "skoda.enyaq.facelift-2025.rs.awd.suv.my2025.bev": {
        "outcome": "HISTORICAL_MATCH",
        "official_designation": "Skoda Enyaq RS, 250 kW (340 PS), 84 kWh brutto / 79 kWh netto",
        "official_generation": "facelift-2025", "official_model_year": 2025,
        "official_battery_gross_kwh": 84.0, "official_battery_usable_kwh": 79.0,
        "official_body_style": "SUV", "official_trim": "Enyaq RS",
        "official_german_designation": "Skoda Enyaq RS 250 kW (340 PS)",
        "official_availability_period": "MY2025 RS order start 13.05.2025 (superseded by 15.10.2026 list)",
        "comparison_assessment": "Generation facelift-2025, MY2025, RS variant, 250 kW/340 PS, AWD, 79/84 kWh and WLTP 16.0-16.6 match canonical values.",
        "notes": "Promoted as HISTORICAL_MATCH; price 58,600 EUR gross.",
    },
    "cupra.born.vz.bev": {
        "outcome": "IDENTITY_CONFLICT",
        "official_designation": "CUPRA Born VZ, 240 kW (326 PS), 79 kWh netto / 84 kWh brutto",
        "official_generation": "CUPRA Born K11 (2026 price list)", "official_model_year": 2026,
        "official_battery_gross_kwh": 84.0, "official_battery_usable_kwh": 79.0,
        "official_body_style": "Hatchback", "official_trim": "VZ",
        "official_power_kw": 240, "official_power_ps": 326, "official_drivetrain": "RWD",
        "official_german_designation": "CUPRA Born VZ 240 kW (326 PS) 79/84 kWh",
        "official_availability_period": "Current DE price list Stand 15.12.2026; VZ listed at 50,990 EUR gross",
        "comparison_assessment": "Canonical 59 kWh usable / 70 kW continuous and no peak power conflict with official VZ 79 kWh usable / 84 kWh gross and 240 kW/326 PS; canonical battery matches non-VZ Born 140 kW family, not VZ.",
        "notes": "IDENTITY_CONFLICT; no price added to canonical target; kept UNCONFIRMED.",
        "sources": [{"source_key": "cupra_born_de_preisliste_2026_12_15", "locator": "CUPRA Born Preisliste Stand 15. Dezember 2026, page 5 'MOTORISIERUNG / PREIS', row 240/326 kW/PS, 79/84 kWh", "excerpt": "CUPRA Born VZ 240 kW (326 PS), 1-Gang-Automatik, Batterie 79/84 kWh, VERKAUFSPREIS 50.990,- EUR inkl. MwSt."}],
    },
    "skoda.enyaq-coupe.85.bev": {
        "outcome": "IDENTITY_CONFLICT",
        "official_designation": "Skoda Enyaq Coupe 85, 210 kW (286 PS), 77 kWh netto / 82 kWh brutto",
        "official_generation": "Enyaq Coupe facelift/current", "official_model_year": 2026,
        "official_battery_gross_kwh": 82.0, "official_battery_usable_kwh": 77.0,
        "official_body_style": "SUV Coupe", "official_trim": "Selection",
        "official_power_kw": 210, "official_power_ps": 286, "official_drivetrain": "RWD",
        "official_german_designation": "Skoda Enyaq Coupe 85 (1 Elektromotor) 210 kW (286 PS)",
        "official_availability_period": "Current DE price list Stand 15.10.2026; Enyaq Coupe 85 Selection 53,690 EUR",
        "comparison_assessment": "Canonical record says '85 (79 kWh)' with 79 kWh usable / 82 kWh gross and no peak power; official 85 has 77 kWh usable / 82 kWh gross; 79 kWh usable is not the 85 battery value and 82 gross cannot accommodate 79 usable plus buffer; conflict.",
        "notes": "IDENTITY_CONFLICT; no merge/mint; kept UNCONFIRMED.",
        "sources": [{"source_key": "skoda_enyaq_de_preisliste_2026_10_15", "locator": "Skoda Enyaq und Enyaq Coupe Preisliste Stand 15.10.2026, page 3, row Enyaq Coupe 85 210 kW (286 PS), battery table gross/net", "excerpt": "Enyaq Coupe 85 (1 Elektromotor) 210 kW (286 PS) 1-Gang (EV), Selection 53.690,-; 85 variant battery 77 kWh netto / 82 kWh brutto per official model data."}],
    },
    "skoda.enyaq.bev-220-kw-299-ps-2-elektromotoren-85x.bev": {
        "outcome": "IDENTITY_CONFLICT",
        "official_designation": "Skoda Enyaq 85x, 220 kW (299 PS), 77 kWh netto / 82 kWh brutto",
        "official_generation": "Enyaq facelift/current", "official_model_year": 2026,
        "official_battery_gross_kwh": 82.0, "official_battery_usable_kwh": 77.0,
        "official_body_style": "SUV", "official_trim": "Selection",
        "official_power_kw": 220, "official_power_ps": 299, "official_drivetrain": "AWD",
        "official_german_designation": "Skoda Enyaq 85x (2 Elektromotoren) 220 kW (299 PS)",
        "official_availability_period": "Current DE price list Stand 15.10.2026; Enyaq 85x Selection 53,790 EUR",
        "comparison_assessment": "Canonical carries 58 kWh usable battery with 220 kW/299 PS 85x designation; official 85x uses 77 kWh usable / 82 kWh gross; 58 kWh conflicts with 85x battery identity.",
        "notes": "IDENTITY_CONFLICT; likely mislabelled duplicate candidate with conflicting battery, not merged/minted; kept UNCONFIRMED.",
        "sources": [{"source_key": "skoda_enyaq_de_preisliste_2026_10_15", "locator": "Skoda Enyaq und Enyaq Coupe Preisliste Stand 15.10.2026, page 2, row Enyaq 85x 220 kW (299 PS)", "excerpt": "Enyaq 85x (2 Elektromotoren) 220 kW (299 PS) 2x 1-Gang (EV): Selection 53.790,-; 85x battery 77 kWh netto / 82 kWh brutto per official model data."}],
    },
    "kia.ev3.standard.bev": {
        "outcome": "POSSIBLE_DUPLICATE",
        "possible_duplicate_of": "kia.ev3.sv.air-standard-range.suv.my2027.bev",
        "official_designation": "Kia EV3 58,3-kWh-Batterie, 150 kW (204 PS), Frontantrieb, Air (Standard Range Air/Earth)",
        "official_generation": "SV", "official_model_year": 2027,
        "official_battery_gross_kwh": None, "official_battery_usable_kwh": 58.3,
        "official_body_style": "SUV", "official_trim": "Air Standard Range",
        "official_power_kw": 150, "official_power_ps": 204, "official_drivetrain": "FWD",
        "official_german_designation": "Kia EV3 58,3-kWh-Batterie, 150 kW (204 PS), Frontantrieb, Air/Earth",
        "official_availability_period": "Modelljahr 2027; official DE price list Stand 1. Oktober 2026",
        "comparison_assessment": "Canonical is MY2027, FWD, 50 kW continuous, no peak/battery, WLTP 14.9; official MY2027 58.3 kWh Air Standard Range has 150 kW/204 PS and WLTP 14.9; likely duplicate identity of kia.ev3.sv.air-standard-range.suv.my2027.bev with differing technical values.",
        "notes": "POSSIBLE_DUPLICATE recorded only; not merged or minted; kept UNCONFIRMED.",
        "sources": [{"source_key": "kia_ev3_de_preisliste_2026_10_01", "source_url": "https://www.kia.com/content/dam/kwcms/kme/de/de/assets/contents/utility/Preisliste/Kia-Germany-EV3-Preisliste.pdf", "source_sha256": "e5d504504071c0b9bae5b05e6036d3721c7ba7e37f3341b71d3377b83832ab36", "effective_date": "2026-10-01", "locator": "Kia EV3 Preisliste Stand 1. Oktober 2026, page 4 Preis table, 58,3-kWh FWD row, Air column", "excerpt": "EV3 58,3-kWh-Batterie, 150 kW (204 PS), Frontantrieb, Air: 35.990,00 EUR inkl. 19% MwSt. (MY2027, Stand 1. Oktober 2026)."}],
    },
    "skoda.elroq-50-52-kwh-net-125-kw-max-70-kw-30-min-my2026.standard.bev": {
        "outcome": "POSSIBLE_DUPLICATE",
        "possible_duplicate_of": "skoda.elroq.elroq-i-model-period-01-2025-04-2026.50-125-kw-170-ps.bev",
        "official_designation": "Skoda Elroq 50, 125 kW (170 PS), 15,7-17,1 kWh/100 km",
        "official_generation": "Elroq I (model period 2025-01 to 2026-04)", "official_model_year": 2025,
        "official_battery_gross_kwh": None, "official_battery_usable_kwh": None,
        "official_body_style": "SUV", "official_trim": None,
        "official_power_kw": 125, "official_power_ps": 170, "official_drivetrain": "RWD",
        "official_german_designation": "Skoda Elroq 50 125 kW (170 PS)",
        "official_availability_period": "Elroq 2025 edition (PDF 2025-08-18); generation-I period",
        "comparison_assessment": "Canonical target 50 (52 kWh usable, 125 kW, 70 kW continuous, WLTP 15.7) matches the generation-I Elroq 50 target identity; official price list 33,900 EUR applies to that target, so this row is recorded only as POSSIBLE_DUPLICATE.",
        "notes": "POSSIBLE_DUPLICATE; no duplicate price added; not merged/minted; kept UNCONFIRMED.",
        "sources": [{"source_key": "skoda_elroq_de_preisliste_2025_08_18", "locator": "Preise und Ausstattung Elroq 2025 page 1 'Motoren' table, column 50", "excerpt": "Elroq 50: 33.900,00 EUR; 50: 125 kW (170 PS); Stromverbrauch 15,7-17,1 kWh/100 km (PDF edition 2025-08-18)."}],
    },
    "skoda.elroq.50.bev": {
        "outcome": "POSSIBLE_DUPLICATE",
        "possible_duplicate_of": "skoda.elroq.elroq-i-model-period-01-2025-04-2026.50-125-kw-170-ps.bev",
        "official_designation": "Skoda Elroq 50, 125 kW (170 PS), 15,7-17,1 kWh/100 km",
        "official_generation": "Elroq I (model period 2025-01 to 2026-04)", "official_model_year": 2025,
        "official_battery_gross_kwh": None, "official_battery_usable_kwh": None,
        "official_body_style": "SUV", "official_trim": None,
        "official_power_kw": 125, "official_power_ps": 170, "official_drivetrain": "RWD",
        "official_german_designation": "Skoda Elroq 50 125 kW (170 PS)",
        "official_availability_period": "Elroq 2025 edition (PDF 2025-08-18); generation-I period",
        "comparison_assessment": "Canonical target 50 with 52/55 kWh, 70 kW continuous and WLTP 15.8 matches generation-I Elroq 50 identity; official price 33,900 EUR allocated only to the generation-I target, so this row is POSSIBLE_DUPLICATE.",
        "notes": "POSSIBLE_DUPLICATE; no duplicate price added; not merged/minted; kept UNCONFIRMED.",
        "sources": [{"source_key": "skoda_elroq_de_preisliste_2025_08_18", "locator": "Preise und Ausstattung Elroq 2025 page 1 'Motoren' table, column 50", "excerpt": "Elroq 50: 33.900,00 EUR; 50: 125 kW (170 PS); Stromverbrauch 15,7-17,1 kWh/100 km (PDF edition 2025-08-18)."}],
    },
    "skoda.enyaq-coupe.gen2-facelift-2025.85x.awd.suv.my2026.bev": {
        "outcome": "POSSIBLE_DUPLICATE",
        "possible_duplicate_of": "skoda.enyaq-coupe.facelift-2025.85x.awd.suv.my2025.bev",
        "official_designation": "Skoda Enyaq Coupe 85x, 210 kW (286 PS), 2x1-Gang (EV), Allrad",
        "official_generation": "facelift-2025", "official_model_year": 2025,
        "official_battery_gross_kwh": 82.0, "official_battery_usable_kwh": None,
        "official_body_style": "SUV Coupe", "official_trim": "Enyaq Coupe 85x",
        "official_power_kw": 210, "official_power_ps": 286, "official_drivetrain": "AWD",
        "official_german_designation": "Skoda Enyaq Coupe 85x 210 kW (286 PS), 2x1-Gang (EV), Allrad",
        "official_availability_period": "MY2025 facelift order start 09.01.2025; superseded by 15.10.2026 list",
        "comparison_assessment": "Canonical gen2 MY2026 record carries 210 kW/286 PS, 77/82 kWh and no WLTP/mass/own weight; these match the MY2025 facelift Enyaq Coupe 85x promoted historically, not the current 220 kW 2026 list; likely duplicate of skoda.enyaq-coupe.facelift-2025.85x.awd.suv.my2025.bev.",
        "notes": "POSSIBLE_DUPLICATE; not merged/minted; kept UNCONFIRMED despite missing technical fields.",
        "sources": [{"source_key": "skoda_enyaq_de_press_2025_01_09", "locator": "Pressemitteilung 09.01.2025, Tabelle 'Skoda Enyaq Coupe - Motorisierungen und Preise in Euro', row Enyaq Coupe 85x", "excerpt": "Enyaq Coupe 85x 210 kW (286 PS), 2x1-Gang (EV), Allrad: 53.400 EUR; Batterie 82 kWh brutto (Pressemitteilung 9. Januar 2025)."}],
    },
    "skoda.enyaq.gen2-facelift-2025.60.rwd.suv.my2026.bev": {
        "outcome": "POSSIBLE_DUPLICATE",
        "possible_duplicate_of": "skoda.enyaq.facelift-2025.60.rwd.suv.my2025.bev",
        "official_designation": "Skoda Enyaq 60, 150 kW (204 PS), 1-Gang (EV), Heck",
        "official_generation": "facelift-2025", "official_model_year": 2025,
        "official_battery_gross_kwh": 63.0, "official_battery_usable_kwh": None,
        "official_body_style": "SUV", "official_trim": "Enyaq 60",
        "official_power_kw": 150, "official_power_ps": 204, "official_drivetrain": "RWD",
        "official_german_designation": "Skoda Enyaq 60 150 kW (204 PS), 1-Gang (EV), Heck",
        "official_availability_period": "MY2025 facelift order start 09.01.2025; superseded by 15.10.2026 list",
        "comparison_assessment": "Canonical gen2 MY2026 record carries 150 kW/204 PS but 58 kWh usable / 61 kWh gross and no WLTP/mass/own weight; official MY2025 Enyaq 60 has 150 kW, 59 kWh usable / 63 kWh gross; likely duplicate of skoda.enyaq.facelift-2025.60.rwd.suv.my2025.bev with conflicting battery values; current 2026 list has 140 kW.",
        "notes": "POSSIBLE_DUPLICATE with battery conflict; not merged/minted; kept UNCONFIRMED.",
        "sources": [{"source_key": "skoda_enyaq_de_press_2025_01_09", "locator": "Pressemitteilung 09.01.2025, Tabelle 'Skoda Enyaq - Motorisierungen und Preise in Euro', row Enyaq 60", "excerpt": "Enyaq 60 150 kW (204 PS), 1-Gang (EV), Heck: 44.400 EUR; Batterie 63 kWh brutto (Pressemitteilung 9. Januar 2025)."}],
    },
    "skoda.enyaq.gen2-facelift-2025.85x.awd.suv.my2026.bev": {
        "outcome": "POSSIBLE_DUPLICATE",
        "possible_duplicate_of": "skoda.enyaq.85x-awd.bev",
        "official_designation": "Skoda Enyaq 85x, 220 kW (299 PS), 2x 1-Gang (EV), Allrad",
        "official_generation": "Enyaq facelift/current", "official_model_year": 2026,
        "official_battery_gross_kwh": 82.0, "official_battery_usable_kwh": 77.0,
        "official_body_style": "SUV", "official_trim": "Selection",
        "official_power_kw": 220, "official_power_ps": 299, "official_drivetrain": "AWD",
        "official_german_designation": "Skoda Enyaq 85x (2 Elektromotoren) 220 kW (299 PS)",
        "official_availability_period": "Current DE price list Stand 15.10.2026; Enyaq 85x Selection 53,790 EUR",
        "comparison_assessment": "Canonical gen2 MY2026 record carries 210 kW/286 PS, 77/82 kWh and no WLTP/mass/own weight; current official Enyaq 85x is 220 kW/299 PS, while the confirmed Enyaq 85x target skoda.enyaq.85x-awd.bev is 220 kW/299 PS; likely duplicate/variant conflict of confirmed target, not a new mint.",
        "notes": "POSSIBLE_DUPLICATE with power/technical conflict; not merged/minted; kept UNCONFIRMED.",
        "sources": [{"source_key": "skoda_enyaq_de_preisliste_2026_10_15", "locator": "Skoda Enyaq und Enyaq Coupe Preisliste Stand 15.10.2026, page 2, row Enyaq 85x 220 kW (299 PS)", "excerpt": "Enyaq 85x (2 Elektromotoren) 220 kW (299 PS) 2x 1-Gang (EV): Selection 53.790,- (Stand 15.10.2026)."}],
    },
}


def _source_meta_by_key(source_key: str) -> dict[str, Any]:
    for registry in (R4_OFFICIAL_SOURCES, NEW_OFFICIAL_SOURCES, RECOVERED_SOURCES):
        if source_key in registry:
            return registry[source_key]
    raise SystemExit(f"unknown official source key: {source_key}")


def build_identity_reconciliations(
    inv_by_id: dict[str, dict[str, Any]],
    targets_by_id: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for cid in sorted(R4_IDENTITY_CASES):
        meta = R4_IDENTITY_CASES[cid]
        cfg = inv_by_id.get(cid)
        if cfg is None:
            raise SystemExit(f"identity reconciliation config not in inventory: {cid}")
        if cid not in targets_by_id:
            raise SystemExit(f"identity reconciliation config not in target set: {cid}")
        specs = cfg.get("specs") or {}
        rec = R4_DE_OFFICIAL_EVIDENCE_BY_CONFIG.get(cid)
        variant = cfg.get("variant") or ""
        mkw = re.search(r"(\d{2,3})\s*kw(?![a-z])", variant, re.I)
        mps = re.search(r"(\d{2,3})\s*ps(?![a-z])", variant, re.I)
        variant_power_kw = int(mkw.group(1)) if mkw else None
        variant_power_ps = int(mps.group(1)) if mps else None
        peak_kw = specs.get("system_power_kw") or specs.get("electric_peak_power_kw")
        canonical = {
            "config_id": cid,
            "identity": f"{cfg.get('make')} {cfg.get('model')} {variant}".strip(),
            "make": cfg.get("make"),
            "model": cfg.get("model"),
            "variant": variant,
            "trim": cfg.get("trim"),
            "generation": cfg.get("generation"),
            "model_year": cfg.get("model_year"),
            "body_style": cfg.get("body_style"),
            "drivetrain": (cfg.get("drivetrain") or "").upper(),
            "powertrain": cfg.get("powertrain"),
            "battery_gross_kwh": specs.get("battery_gross_kwh"),
            "battery_usable_kwh": specs.get("battery_usable_kwh"),
            "motor_power_kw": peak_kw if peak_kw is not None else variant_power_kw,
            "motor_power_ps": variant_power_ps,
            "continuous_power_kw": specs.get("electric_continuous_power_kw"),
            "wltp_consumption_kwh_100km": specs.get("wltp_consumption_kwh_100km"),
            "gross_vehicle_weight_kg": specs.get("gross_vehicle_weight_kg"),
            "at_own_weight_kg": specs.get("at_own_weight_kg"),
        }
        period_match = re.search(r"model-period-(\d{4}-\d{2})-(\d{4}-\d{2})", cid)
        canonical["production_period"] = (
            f"{period_match.group(1)} to {period_match.group(2)}" if period_match else None
        )
        source_refs = meta.get("sources")
        if not source_refs and rec:
            source_refs = [{"source_key": rec["source_key"], "locator": rec["locator"], "excerpt": rec["excerpt"]}]
        source_documents: list[dict[str, Any]] = []
        for ref in source_refs or []:
            if ref.get("source_url"):
                src = {
                    "source_url": ref["source_url"],
                    "source_sha256": ref.get("source_sha256"),
                    "applicable_date": ref.get("effective_date"),
                }
                key = ref.get("source_key")
            else:
                key = ref["source_key"]
                src = _source_meta_by_key(key)
            source_documents.append({
                "source_key": key,
                "source_url": src["source_url"],
                "source_sha256": src["source_sha256"],
                "source_market": "DE",
                "effective_date": src.get("applicable_date"),
                "date_precision": date_precision(src.get("applicable_date")),
                "page_or_locator": ref.get("locator"),
                "supporting_excerpt": ref.get("excerpt"),
            })
        if not source_documents:
            raise SystemExit(f"identity case lacks source document: {cid}")
        official = {
            "identity": meta["official_designation"],
            "generation": meta.get("official_generation"),
            "model_year": meta.get("official_model_year"),
            "battery_gross_kwh": meta.get("official_battery_gross_kwh"),
            "battery_usable_kwh": meta.get("official_battery_usable_kwh"),
            "motor_power_kw": meta.get("official_power_kw", rec["power_kw"] if rec else None),
            "motor_power_ps": meta.get("official_power_ps", rec["power_ps"] if rec else None),
            "drivetrain": meta.get("official_drivetrain", rec["drivetrain"] if rec else None),
            "body_style": meta.get("official_body_style"),
            "trim": meta.get("official_trim"),
            "german_commercial_designation": meta["official_german_designation"],
            "official_german_availability_period": meta["official_availability_period"],
            "source_url": source_documents[0]["source_url"],
            "source_sha256": source_documents[0]["source_sha256"],
            "effective_date": source_documents[0]["effective_date"],
            "date_precision": source_documents[0]["date_precision"],
            "page_or_locator": source_documents[0]["page_or_locator"],
            "supporting_excerpt": source_documents[0]["supporting_excerpt"],
        }
        comparison = {
            "canonical_identity": canonical["identity"],
            "generation": {"canonical": canonical["generation"], "official": official["generation"]},
            "production_period": {
                "canonical": canonical["production_period"],
                "official_availability_period": official["official_german_availability_period"],
            },
            "model_year": {"canonical": canonical["model_year"], "official": official["model_year"]},
            "battery_gross_kwh": {"canonical": canonical["battery_gross_kwh"], "official": official["battery_gross_kwh"]},
            "battery_usable_kwh": {"canonical": canonical["battery_usable_kwh"], "official": official["battery_usable_kwh"]},
            "motor_power": {
                "canonical_kw": canonical["motor_power_kw"],
                "canonical_ps": canonical["motor_power_ps"],
                "canonical_continuous_kw": canonical["continuous_power_kw"],
                "official_kw": official["motor_power_kw"],
                "official_ps": official["motor_power_ps"],
            },
            "drivetrain": {"canonical": canonical["drivetrain"], "official": official["drivetrain"]},
            "body_style": {"canonical": canonical["body_style"], "official": official["body_style"]},
            "trim": {"canonical": canonical["trim"], "official": official["trim"]},
            "german_commercial_designation": {
                "canonical": canonical["identity"], "official": official["german_commercial_designation"]
            },
            "assessment": meta["comparison_assessment"],
        }
        promoted = rec is not None
        if promoted and meta["outcome"] not in {"DOCUMENTED_EQUIVALENCE", "HISTORICAL_MATCH"}:
            raise SystemExit(f"unexpected promotion for identity outcome {meta['outcome']}: {cid}")
        if not promoted and meta["outcome"] in {"DOCUMENTED_EQUIVALENCE", "HISTORICAL_MATCH", "EXACT_MATCH"}:
            raise SystemExit(f"promotable identity outcome lacks official evidence: {cid}")
        rows.append({
            "ca_id": targets_by_id[cid]["ca_id"],
            "config_id": cid,
            "make": cfg.get("make"),
            "model": cfg.get("model"),
            "outcome": meta["outcome"],
            "canonical": canonical,
            "official": official,
            "comparison": comparison,
            "identity_match_basis": rec["match_basis"] if promoted else f"no_exact_identity_match;outcome={meta['outcome']}",
            "possible_duplicate_of": meta.get("possible_duplicate_of"),
            "price_recovered": promoted,
            "gross_list_price_eur": rec["price"]["gross_list_price_eur"] if promoted else None,
            "price_trim": rec["price"]["trim"] if promoted else None,
            "availability_status_before": "UNCONFIRMED",
            "availability_status_after": "OFFICIAL_NEW" if promoted else "UNCONFIRMED",
            "review_state_before": "PENDING",
            "review_state_after": "CHECKED" if promoted else "PENDING",
            "source_documents": source_documents,
            "notes": meta["notes"],
        })
    return rows


def build_calculation_candidates(
    rows: list[dict[str, Any]],
    price_rows: list[dict[str, Any]],
    inv_by_id: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    """DACH-008-R4 Mission D: one calculation candidate per confirmed price.

    DE operating requirements follow #432: BEV price/offer, M1/scenario identity
    supplied by the bridge, max permissible mass, own weight and WLTP/measured
    consumption evidence. Continuous power is NOT required for DE BEV. Values are
    reused only from canonical ledger specs; missing values are never invented.
    Ownership stays blocked because no German residual-value/customer-resale
    curve exists in #432/#445 (RESIDUAL_VALUE_REQUIRED).
    """
    row_by_id = {r["config_id"]: r for r in rows}
    candidates: list[dict[str, Any]] = []
    for p in sorted(price_rows, key=lambda x: x["config_id"]):
        cid = p["config_id"]
        row = row_by_id.get(cid)
        cfg = inv_by_id.get(cid)
        if row is None or cfg is None:
            raise SystemExit(f"calculation candidate missing row/config: {cid}")
        specs = cfg.get("specs") or {}
        wltp = specs.get("wltp_consumption_kwh_100km")
        measured = specs.get("measured_consumption_kwh_100km")
        gross = specs.get("gross_vehicle_weight_kg")
        own = specs.get("at_own_weight_kg")
        technical_missing: list[str] = []
        blocking_reasons: list[str] = []
        if not isinstance(gross, (int, float)) or gross <= 0:
            technical_missing.append("max_permissible_mass_kg")
            blocking_reasons.append("MISSING_MAX_PERMISSIBLE_MASS")
        consumption_present = any(
            isinstance(v, (int, float)) and v > 0 for v in (wltp, measured)
        )
        if not consumption_present:
            technical_missing.append("wltp_consumption_kwh_100km")
            blocking_reasons.append("MISSING_WLTP_CONSUMPTION")
        if not isinstance(own, (int, float)) or own <= 0:
            technical_missing.append("own_weight_kg")
            blocking_reasons.append("MISSING_OWN_WEIGHT")
        price_ready = bool(
            row["status"] == "OFFICIAL_NEW"
            and row["review_state"] == "CHECKED"
            and isinstance(p.get("gross_list_price_eur"), (int, float))
            and p["gross_list_price_eur"] > 0
            and p.get("source_url")
            and p.get("source_sha256")
            and p.get("supporting_excerpt")
            and p.get("identity_match_basis", "").startswith("exact_identity_match:")
        )
        technical_ready = not technical_missing
        operating_candidate = price_ready and technical_ready
        ownership_candidate = False
        blocking_reasons.extend([
            "RESIDUAL_VALUE_REQUIRED",
            "CUSTOMER_RESALE_EVIDENCE_UNAVAILABLE",
        ])
        candidates.append({
            "ca_id": row["ca_id"],
            "config_id": cid,
            "market": "DE",
            "availability_status": row["status"],
            "gross_list_price_eur": float(p["gross_list_price_eur"]),
            "currency": p["currency"],
            "effective_date": p["effective_date"],
            "date_precision": p["date_precision"],
            "source_url": p["source_url"],
            "source_sha256": p["source_sha256"],
            "page_or_locator": p["page_or_locator"],
            "supporting_excerpt": p["supporting_excerpt"],
            "identity_match_basis": p["identity_match_basis"],
            "wltp_consumption_kwh_100km": wltp if isinstance(wltp, (int, float)) else None,
            "max_permissible_mass_kg": gross if isinstance(gross, (int, float)) else None,
            "technical_missing": technical_missing,
            "price_ready": price_ready,
            "technical_ready": technical_ready,
            "operating_candidate": operating_candidate,
            "ownership_candidate": ownership_candidate,
            "blocking_reasons": blocking_reasons,
            "review_state": row["review_state"],
        })
    return candidates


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
    if inventory_sha != READ_ONLY_LEDGER_INVENTORY_SHA256:
        raise SystemExit(
            f"inventory differs from read-only ledger head 443fed: {inventory_sha} != {READ_ONLY_LEDGER_INVENTORY_SHA256}"
        )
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
    for cid in sorted(R4_DE_OFFICIAL_EVIDENCE_BY_CONFIG):
        if cid not in targets_by_id:
            raise SystemExit(f"R4 official evidence config not in target set: {cid}")
        validate_r4_official_record(R4_DE_OFFICIAL_EVIDENCE_BY_CONFIG[cid], inv_by_id[cid])
    for cid in sorted(R4_EXISTING_OFFICIAL_PRICES):
        if cid not in targets_by_id:
            raise SystemExit(f"R4 existing-document price config not in target set: {cid}")
    for cid in sorted(R4_IDENTITY_CASES):
        if cid not in targets_by_id:
            raise SystemExit(f"R4 identity case config not in target set: {cid}")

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
        r4_ev = r4_evidence_for_target(t, cfg)
        if r4_ev:
            evidence = evidence + r4_ev
        status, reason, match_basis = classify_from_evidence(evidence, t, cfg)
        if status not in ALLOWED_STATUS:
            raise SystemExit(f"invalid status {status} for {cid}")

        if status == "UNCONFIRMED":
            make = cfg.get("make") or t.get("make") or ""
            reason = enrich_unresolved_reason(make, reason, cid)
        elif cid in NEW_DE_OFFICIAL_EVIDENCE_BY_CONFIG or cid in R4_DE_OFFICIAL_EVIDENCE_BY_CONFIG:
            rec_reason = NEW_DE_OFFICIAL_EVIDENCE_BY_CONFIG.get(cid) or R4_DE_OFFICIAL_EVIDENCE_BY_CONFIG[cid]
            if cid in R4_DE_OFFICIAL_EVIDENCE_BY_CONFIG:
                reason = (
                    "R4 identity-matched official German manufacturer price list/edition confirms local new-sale "
                    "evidence for this configuration (model, power, battery and drivetrain checked; historical "
                    f"edition {rec_reason['applicable_date']}; see identity_reconciliation.jsonl where applicable)."
                )
            else:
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
    r3_new_price_count = 0
    r4_price_count = 0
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
                "date_precision": date_precision(src["applicable_date"]),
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
            r3_new_price_count += 1
        elif cid in R4_DE_OFFICIAL_EVIDENCE_BY_CONFIG:
            rec = R4_DE_OFFICIAL_EVIDENCE_BY_CONFIG[cid]
            if r["status"] != "OFFICIAL_NEW":
                raise SystemExit(f"R4 official evidence not classified OFFICIAL_NEW: {cid}")
            pr = rec["price"]
            src = R4_OFFICIAL_SOURCES[rec["source_key"]]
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
                "date_precision": date_precision(src["applicable_date"]),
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
            r4_price_count += 1
        elif cid in R4_EXISTING_OFFICIAL_PRICES:
            p = R4_EXISTING_OFFICIAL_PRICES[cid]
            if r["status"] != "OFFICIAL_NEW":
                raise SystemExit(f"existing official document price not OFFICIAL_NEW: {cid}")
            src = RECOVERED_SOURCES[p["source_key"]]
            price_rows.append({
                "ca_id": r["ca_id"],
                "config_id": cid,
                "market": "DE",
                "source_market": "DE",
                "currency": "EUR",
                "gross_list_price_eur": float(p["gross_list_price_eur"]),
                "vat_included": True,
                "vat_rate": 19,
                "price_type": p["price_type"],
                "effective_date": src["applicable_date"],
                "date_precision": date_precision(src["applicable_date"]),
                "source_url": src["source_url"],
                "source_sha256": src["source_sha256"],
                "page_or_locator": p["page_or_locator"],
                "supporting_excerpt": p["supporting_excerpt"],
                "manufacturer": p["manufacturer"],
                "model": p["model"],
                "trim": p["trim"],
                "power_kw": p["power_kw"],
                "battery_gross_kwh": specs.get("battery_gross_kwh"),
                "battery_usable_kwh": specs.get("battery_usable_kwh"),
                "drivetrain": (cfg.get("drivetrain") or "").upper(),
                "identity_match_basis": r["match_basis"],
                "review_state": r["review_state"],
            })
            r4_price_count += 1
    price_rows.sort(key=lambda x: x["config_id"])
    if len({p["config_id"] for p in price_rows}) != len(price_rows):
        raise SystemExit("duplicate config_id in price observations")
    month_prices = sum(1 for p in price_rows if p["date_precision"] == "MONTH")
    day_prices = sum(1 for p in price_rows if p["date_precision"] == "DAY")
    undated_prices = sum(1 for p in price_rows if p["date_precision"] is None)
    price_by_id = {p["config_id"]: p for p in price_rows}
    price_by_ca = {p["ca_id"]: p for p in price_rows}
    mission_a_prices = {
        "opel": price_by_ca.get("ca.92b9c2cd6960") or {},
        "peugeot": price_by_ca.get("ca.9d18b312bbc4") or {},
    }
    if not mission_a_prices["opel"].get("gross_list_price_eur"):
        raise SystemExit("Mission A Opel price missing after R4 assembly")
    if not mission_a_prices["peugeot"].get("gross_list_price_eur"):
        raise SystemExit("Mission A Peugeot price missing after R4 assembly")
    identity_rows = build_identity_reconciliations(inv_by_id, targets_by_id)
    candidate_rows = build_calculation_candidates(rows, price_rows, inv_by_id)
    outcome_counts = {
        k: sum(1 for r in identity_rows if r["outcome"] == k)
        for k in [
            "EXACT_MATCH", "DOCUMENTED_EQUIVALENCE", "HISTORICAL_MATCH",
            "IDENTITY_CONFLICT", "POSSIBLE_DUPLICATE", "INSUFFICIENT_EVIDENCE",
        ]
    }
    mission_b_configs = set(R4_IDENTITY_CASES)
    mission_b_makes = {"Cupra", "Skoda", "Kia"}
    mission_c_makes = [
        m for m, a in sorted(RESEARCH_ATTEMPTS.items())
        if not a["network_blocked"] and m not in mission_b_makes
    ]
    mission_c_targets = [
        t for t in targets
        if (inv_by_id[t["config_id"]].get("make") or t.get("make")) in mission_c_makes
        and t["config_id"] not in mission_b_configs
    ]
    mission_c_target_count = len(mission_c_targets)
    mission_c_confirmed = sorted(
        cid for cid in R4_DE_OFFICIAL_EVIDENCE_BY_CONFIG
        if cid in {t["config_id"] for t in mission_c_targets}
    )
    candidate_counts = {
        "total": len(candidate_rows),
        "price_ready": sum(1 for c in candidate_rows if c["price_ready"]),
        "technical_ready": sum(1 for c in candidate_rows if c["technical_ready"]),
        "operating_candidates": sum(1 for c in candidate_rows if c["operating_candidate"]),
        "ownership_candidates": sum(1 for c in candidate_rows if c["ownership_candidate"]),
        "technically_blocked": sum(1 for c in candidate_rows if not c["technical_ready"]),
    }

    blocked_manufacturers = [m for m, a in sorted(RESEARCH_ATTEMPTS.items()) if a["network_blocked"]]
    unresolved_manufacturers = sorted({x["manufacturer"] for x in unresolved_items})
    unresolved_blocked_rows = sum(
        1 for x in unresolved_items
        if RESEARCH_ATTEMPTS.get(x["manufacturer"], {}).get("network_blocked")
    )
    distinct_docs = 3 + len(NEW_OFFICIAL_SOURCES) + len(R4_OFFICIAL_SOURCES)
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
            **{k: v["source_sha256"] for k, v in R4_OFFICIAL_SOURCES.items()},
        },
        "research": {
            "as_of": AS_OF,
            "manufacturers_processed": len(RESEARCH_ATTEMPTS),
            "unresolved_manufacturers": len(unresolved_manufacturers),
            "network_blocked_manufacturers": len(blocked_manufacturers),
            "network_blocked_manufacturer_names": blocked_manufacturers,
            "network_blocked_unresolved_rows": unresolved_blocked_rows,
            "reachable_manufacturers": sum(1 for a in RESEARCH_ATTEMPTS.values() if not a["network_blocked"]),
            "new_official_documents_verified": len(NEW_OFFICIAL_SOURCES) + len(R4_OFFICIAL_SOURCES),
            "r3_new_official_documents_verified": len(NEW_OFFICIAL_SOURCES),
            "r4_new_official_documents_verified": len(R4_OFFICIAL_SOURCES),
            "official_documents_supporting_evidence_total": distinct_docs,
            "new_official_findings": len(NEW_DE_OFFICIAL_EVIDENCE_BY_CONFIG) + len(R4_DE_OFFICIAL_EVIDENCE_BY_CONFIG),
            "r3_official_findings": len(NEW_DE_OFFICIAL_EVIDENCE_BY_CONFIG),
            "r4_official_findings": len(R4_DE_OFFICIAL_EVIDENCE_BY_CONFIG),
            "new_official_findings_manufacturers": sorted({e["make"] for e in NEW_DE_OFFICIAL_EVIDENCE_BY_CONFIG.values()} | {e["make"] for e in R4_DE_OFFICIAL_EVIDENCE_BY_CONFIG.values()}),
            "unresolved_after_r4": len(unresolved_items),
        },
        "worklist": {
            "count": len(unresolved_items),
            "manufacturers": len(unresolved_manufacturers),
            "model_family_groups": len(groups),
            "priority_counts": priority_counts,
        },
        "prices": {
            "total_observations": len(price_rows),
            "new_german_prices": r4_price_count,
            "r3_new_german_prices": r3_new_price_count,
            "r4_new_german_prices": r4_price_count,
            "mission_a_recovered_prices": len(R4_EXISTING_OFFICIAL_PRICES),
            "month_precision_prices": month_prices,
            "day_precision_prices": day_prices,
            "undated_prices": undated_prices,
        },
        "identity_reconciliation": {
            "cases": len(identity_rows),
            "outcomes": outcome_counts,
            "promoted": sum(1 for r in identity_rows if r["availability_status_after"] == "OFFICIAL_NEW"),
            "kept_unconfirmed": sum(1 for r in identity_rows if r["availability_status_after"] == "UNCONFIRMED"),
            "possible_duplicates": outcome_counts["POSSIBLE_DUPLICATE"],
            "conflicts": outcome_counts["IDENTITY_CONFLICT"],
        },
        "calculation_candidates": candidate_counts,
        "r4": {
            "operation": "OPERATION DACH-008-R4",
            "base_head": BASE_HEAD,
            "read_only_ledger_head": READ_ONLY_LEDGER_HEAD,
            "as_of": AS_OF,
            "mission_a": {
                "opel": {
                    "config_id": mission_a_prices["opel"].get("config_id"),
                    "ca_id": "ca.92b9c2cd6960",
                    "gross_list_price_eur": mission_a_prices["opel"].get("gross_list_price_eur"),
                    "effective_date": mission_a_prices["opel"].get("effective_date"),
                    "date_precision": mission_a_prices["opel"].get("date_precision"),
                    "source_url": mission_a_prices["opel"].get("source_url"),
                    "source_sha256": mission_a_prices["opel"].get("source_sha256"),
                    "trim": mission_a_prices["opel"].get("trim"),
                },
                "peugeot": {
                    "config_id": mission_a_prices["peugeot"].get("config_id"),
                    "ca_id": "ca.9d18b312bbc4",
                    "gross_list_price_eur": mission_a_prices["peugeot"].get("gross_list_price_eur"),
                    "effective_date": mission_a_prices["peugeot"].get("effective_date"),
                    "date_precision": mission_a_prices["peugeot"].get("date_precision"),
                    "source_url": mission_a_prices["peugeot"].get("source_url"),
                    "source_sha256": mission_a_prices["peugeot"].get("source_sha256"),
                    "trim": mission_a_prices["peugeot"].get("trim"),
                },
            },
            "mission_b": {
                "cases_processed": len(identity_rows),
                "outcomes": outcome_counts,
                "promoted_configs": sorted(r["config_id"] for r in identity_rows if r["availability_status_after"] == "OFFICIAL_NEW"),
                "unpromoted_configs": sorted(r["config_id"] for r in identity_rows if r["availability_status_after"] == "UNCONFIRMED"),
                "duplicates_recorded_not_merged": sorted(r["config_id"] for r in identity_rows if r["outcome"] == "POSSIBLE_DUPLICATE"),
                "conflicts": sorted(r["config_id"] for r in identity_rows if r["outcome"] == "IDENTITY_CONFLICT"),
            },
            "mission_c": {
                "unresolved_baseline": 192,
                "network_blocked_baseline": 104,
                "reachable_baseline": 88,
                "excluded_mission_b_targets": len(mission_b_configs),
                "reachable_processed": mission_c_target_count,
                "reachable_makes_processed": mission_c_makes,
                "reachable_makes_count": len(mission_c_makes),
                "confirmed_configs": mission_c_confirmed,
                "confirmed_count": len(mission_c_confirmed),
                "unresolved_after": len(unresolved_items),
                "network_blocked_after": unresolved_blocked_rows,
            },
            "mission_d": {
                "output": "data/research/price_atlas/dach008/de_calculation_candidates.jsonl",
                "contract_basis": "#432 read-only ledger head 443fed8fe8f33d35cfe00a02967b704bb8eab41e; DE operating requires max permissible mass, own weight and WLTP/measured consumption; continuous power not required for DE BEV",
                "candidates": candidate_counts["total"],
                "price_ready": candidate_counts["price_ready"],
                "technical_ready": candidate_counts["technical_ready"],
                "operating_candidates": candidate_counts["operating_candidates"],
                "ownership_candidates": candidate_counts["ownership_candidates"],
                "technically_blocked": candidate_counts["technically_blocked"],
                "ownership_blocker": "RESIDUAL_VALUE_REQUIRED",
            },
        },
    }
    return rows, {
        "meta": meta,
        "evidence_index": evidence_index_items,
        "price_observations": price_rows,
        "identity_reconciliation": identity_rows,
        "calculation_candidates": candidate_rows,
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
        out_dir / "de_calculation_candidates.jsonl",
        out_dir / "identity_reconciliation.jsonl",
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
    r4_artifacts = []
    for key, src in sorted(R4_OFFICIAL_SOURCES.items()):
        r4_artifacts.append({
            "source_key": key,
            "source_url": src["source_url"],
            "artifact_path": src["artifact_relpath"],
            "sha256": src["source_sha256"],
            "bytes": src["bytes"],
            "effective_date": src["applicable_date"],
            "market": "DE",
            "status": src.get("artifact_status", "downloaded_hash_verified_used"),
            "edition_note": src.get("edition_note") or src.get("applicable_date_note"),
            "mirror_or_access_note": src.get("access_note") or src.get("applicable_date_note"),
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
        "schema_version": "dach008-evidence-recovery-2",
        "as_of": AS_OF,
        "searched_archives": [
            "data/research/price_atlas (b001_census, dach_readiness, evidence and extracted text)",
            "data/research/motor_atlas_* (technical AT/global atlas records; not German official availability evidence)",
            "ROSETTA-9.json (de_availability targets and hints; hints are leads only)",
            "data/inventory/nexus_public_observations.json (80 DE observations; none newly identity-matched to the 214 targets)",
            "data/research/captures/b013 (Audi PDF price lists; AT market, excluded)",
            "data/research/price_atlas/artifacts (AT PDF artifacts; not committed, all file names are *_at_*)",
            "R4: existing recovered documents re-inspected (Opel, Peugeot, Cupra Born, Skoda Elroq/Enyaq current lists)",
            "R4: official German manufacturer press archives recovered for earlier Skoda Elroq/Enyaq editions and Kia MY2025/MY2024 price lists (dealer mirrors where manufacturer CDN blocked/rotated)",
            "R4: official German manufacturer price-list pages for Toyota bZ4X and Nissan Leaf (PDF editions 2026-08 and 2026-11-03)",
            "R4: Mission C reachable-manufacturer official sites/search archives checked without repeating blocked-domain sweep; no definitive evidence for Renault/VW/smart/BYD/MG/Alpine/Dongfeng/Lotus/Polestar/Rimac/XPeng etc.",
        ],
        "retained_existing_official_de": retained,
        "new_official_de_artifacts": new_artifacts,
        "r4_official_de_artifacts": r4_artifacts,
        "excluded_existing_at_pdfs": excluded,
        "excluded_existing_at_extracted_texts": extracted,
        "recovery_summary": {
            "existing_verified_source_records_retained": len(retained),
            "new_official_documents": len(new_artifacts),
            "new_official_artifact_files": len(new_artifacts),
            "r4_new_official_documents": len(r4_artifacts),
            "r4_new_official_artifact_files": len(r4_artifacts),
            "new_official_artifact_files_total": len(new_artifacts) + len(r4_artifacts),
            "excluded_at_pdfs": len(excluded),
            "excluded_at_extracted_texts": len(extracted),
            "additional_german_documents_recovered_from_repo_archives": 0,
            "mission_a_recovered_from_existing_documents": len(R4_EXISTING_OFFICIAL_PRICES),
            "mission_b_identity_cases": len(R4_IDENTITY_CASES),
            "mission_c_reachable_targets_processed": 68,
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
        "operation": "DACH-008-R4",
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

    identity_path = out_dir / "identity_reconciliation.jsonl"
    with identity_path.open("w", encoding="utf-8", newline="\n") as f:
        for rec in bundle["identity_reconciliation"]:
            f.write(json.dumps(rec, ensure_ascii=False, sort_keys=True) + "\n")

    candidates_path = out_dir / "de_calculation_candidates.jsonl"
    with candidates_path.open("w", encoding="utf-8", newline="\n") as f:
        for rec in bundle["calculation_candidates"]:
            f.write(json.dumps(rec, ensure_ascii=False, sort_keys=True) + "\n")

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
    r4m = meta["r4"]
    lines.append("## Operation DACH-008-R4 (as of 2026-12-16)")
    lines.append("")
    lines.append(f"- base_head: {r4m['base_head']}")
    lines.append(f"- read_only_ledger_head: {r4m['read_only_ledger_head']}")
    lines.append("")
    lines.append("### Mission A - two missing German prices")
    lines.append("")
    lines.append("| target | ca_id | gross_list_price_eur | effective_date | date_precision | source_url | source_sha256 |")
    lines.append("|---|---|---:|---|---|---|---|")
    for label, key in [("Opel Corsa Electric 156 PS / 115 kW", "opel"), ("Peugeot E-308 SW 156 / 55.4 kWh MY2026", "peugeot")]:
        m = r4m["mission_a"][key]
        lines.append(
            f"| {label} | {m['config_id']} | {m['gross_list_price_eur']} | {m['effective_date']} | "
            f"{m['date_precision']} | {m['source_url']} | {m['source_sha256']} |"
        )
    lines.append("")
    lines.append("Opel retained R1 hash/date null (no date printed; retrieval date not invented). Peugeot retained R1 effective 2026-12-01; live page now shows Stand 01.10.2026 with identical list prices (documented in evidence). No promotional/leasing/wrong-battery prices used.")
    lines.append("")
    lines.append("### Mission B - 20 identity mismatches")
    lines.append("")
    lines.append("| outcome | count |")
    lines.append("|---|---:|")
    for k in ["EXACT_MATCH", "DOCUMENTED_EQUIVALENCE", "HISTORICAL_MATCH", "IDENTITY_CONFLICT", "POSSIBLE_DUPLICATE", "INSUFFICIENT_EVIDENCE"]:
        lines.append(f"| {k} | {r4m['mission_b']['outcomes'][k]} |")
    lines.append("")
    lines.append("| config_id | outcome | price_recovered | gross_list_price_eur | possible_duplicate_of |")
    lines.append("|---|---|---|---:|---|")
    for rec in bundle["identity_reconciliation"]:
        lines.append(
            f"| {rec['config_id']} | {rec['outcome']} | {rec['price_recovered']} | "
            f"{rec['gross_list_price_eur'] or ''} | {rec['possible_duplicate_of'] or ''} |"
        )
    lines.append("")
    lines.append("Promoted (DOCUMENTED_EQUIVALENCE or HISTORICAL_MATCH with exact official evidence): 11. Conflicts and possible duplicates are recorded only; no identities merged or minted; all 9 remain UNCONFIRMED/PENDING.")
    lines.append("")
    lines.append("### Mission C - remaining reachable targets")
    lines.append("")
    mc = r4m["mission_c"]
    lines.append(f"- baseline unresolved: {mc['unresolved_baseline']} = {mc['network_blocked_baseline']} network-blocked + {mc['reachable_baseline']} reachable")
    lines.append(f"- excluded Mission B targets: {mc['excluded_mission_b_targets']}")
    lines.append(f"- reachable targets processed: {mc['reachable_processed']} across {mc['reachable_makes_count']} makes: {', '.join(mc['reachable_makes_processed'])}")
    lines.append(f"- confirmed in Mission C: {mc['confirmed_count']} ({', '.join(mc['confirmed_configs']) or 'none'})")
    lines.append(f"- unresolved after R4: {mc['unresolved_after']} (network-blocked rows unchanged: {mc['network_blocked_after']})")
    lines.append("")
    lines.append("No blocked-domain sweep repeated. Official docs inspected/pages attempted are recorded per manufacturer in de_research_attempts.json. Townstar (L1/L2 trim ambiguity) and Suzuki (Shine not a DE trim) were not promoted; Proace PDF URLs 404.")
    lines.append("")
    lines.append("### Mission D - calculation candidates")
    lines.append("")
    md = r4m["mission_d"]
    lines.append(f"- output: {md['output']}")
    lines.append(f"- candidates: {md['candidates']} (one per confirmed German price observation)")
    lines.append(f"- price_ready: {md['price_ready']} / technical_ready: {md['technical_ready']} / operating_candidate: {md['operating_candidates']} / ownership_candidate: {md['ownership_candidates']} / technically_blocked: {md['technically_blocked']}")
    lines.append(f"- contract basis: {md['contract_basis']}")
    lines.append("- DE BEV operating requires max permissible mass, own weight and WLTP/measured consumption; continuous power is NOT required for DE BEV. Missing canonical values are never manufactured; blocked rows list exact technical_missing fields.")
    lines.append("- Acquisition-price readiness is tracked separately from residual-value availability: all ownership candidates are false and blocked by RESIDUAL_VALUE_REQUIRED / CUSTOMER_RESALE_EVIDENCE_UNAVAILABLE.")
    lines.append("")
    lines.append("### R4 output files sha256")
    lines.append("")
    lines.append(f"- de_calculation_candidates.jsonl: {sha256_path(out_dir / 'de_calculation_candidates.jsonl')}")
    lines.append(f"- identity_reconciliation.jsonl: {sha256_path(out_dir / 'identity_reconciliation.jsonl')}")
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
        "schema_version": "dach008-research-attempts-2",
        "operation": "OPERATION DACH-008-R4",
        "as_of": AS_OF,
        "summary": {
            "manufacturers_processed": len(RESEARCH_ATTEMPTS),
            "network_blocked_manufacturers": sum(1 for a in RESEARCH_ATTEMPTS.values() if a["network_blocked"]),
            "reachable_manufacturers": sum(1 for a in RESEARCH_ATTEMPTS.values() if not a["network_blocked"]),
            "unresolved_after_r4": meta["rows_unconfirmed"],
            "mission_c": meta["r4"]["mission_c"],
            "mission_d": meta["r4"]["mission_d"],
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
        "de_calculation_candidates_jsonl": str(candidates_path.relative_to(ROOT)).replace("\\", "/"),
        "identity_reconciliation_jsonl": str(identity_path.relative_to(ROOT)).replace("\\", "/"),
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
        "identity_reconciliation": bundle["meta"]["identity_reconciliation"],
        "calculation_candidates": bundle["meta"]["calculation_candidates"],
        "r4": bundle["meta"]["r4"],
        "outputs": paths,
        "output_sha256": outputs_sha256(out_dir),
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
