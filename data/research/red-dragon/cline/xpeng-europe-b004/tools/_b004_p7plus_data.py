"""Curated row data for the B004-A p7plus-de-2026-02 extraction (values verified against
the bound cell geometry and the 4x evidence renders)."""
P2_ROWS = [
    ("Preis UVP inkl. MwSt. (Euro)", "per_variant", {
        "RWD Standard Range": "46.600 EUR", "RWD Long Range": "49.600 EUR",
        "AWD Performance": "53.600 EUR"}),
    ("Länge x Breite x Höhe (mm)", "row_wide", {"value": "5071 x 1937 x 1512 mm"}),
    ("Radstand (mm)", "row_wide", {"value": "3000 mm"}),
    ("Spurweite vorne / hinten (mm)", "per_group", {
        "cells": {"RWD Standard Range": "1636 / 1666 mm",
                  "RWD Long Range + AWD Performance (merged cell)": "1632 / 1662 mm"}}),
    ("Wendekreis (m)", "row_wide", {"value": "11,70 m"}),
    ("Anzahl Sitze", "row_wide", {"value": "5"}),
    ("Leergewicht (kg)", "per_variant_two_line", {
        "RWD Standard Range": {"mit_AHK_kg": 2024, "ohne_AHK_kg": 1999},
        "RWD Long Range": {"mit_AHK_kg": 2125, "ohne_AHK_kg": 2100},
        "AWD Performance": {"mit_AHK_kg": 2225, "ohne_AHK_kg": 2200}}),
    ("Bruttomasse des Fahrzeugs (kg)", "per_variant", {
        "RWD Standard Range": 2485, "RWD Long Range": 2585, "AWD Performance": 2685}),
    ("Maximale Zuladung (kg)", "per_group", {
        "cells": {"RWD Standard Range": "461 (mit AHK) / 486 (ohne AHK) kg",
                  "RWD Long Range + AWD Performance (merged cell)": "460 (mit AHK) / 485 (ohne AHK) kg"}}),
    ("Kofferraumvolumen (L)", "row_wide", {"value": "573 / 1931 L (bei umgeklappter Rücksitzbank)"}),
    ("Traglast Gepäckträger (kg)", "row_wide", {"value": "75 kg"}),
    ("Anhängelast gebremst / ungebremst (kg)", "row_wide", {"value": "1500 / 750 kg"}),
]

P3_ROWS = [
    ("Antrieb", "per_variant", {
        "RWD Standard Range": "Heckantrieb", "RWD Long Range": "Heckantrieb",
        "AWD Performance": "Allrad"}),
    ("Motor", "per_variant_multiline", {
        "RWD Standard Range": "Permanent Magnet Synchronous",
        "RWD Long Range": "Permanent Magnet Synchronous",
        "AWD Performance": "Vorne: Induction / Hinten: Permanent Magnet Synchronous"}),
    ("Leistung (kW)", "per_variant", {
        "RWD Standard Range": 180, "RWD Long Range": 230,
        "AWD Performance": "370 (V140 + H230)"}),
    ("Leistung (PS)", "per_variant", {
        "RWD Standard Range": 245, "RWD Long Range": 313, "AWD Performance": 503}),
    ("Drehmoment (Nm)", "per_variant", {
        "RWD Standard Range": 450, "RWD Long Range": 450,
        "AWD Performance": "670 (V220 + H450)"}),
    ("Höchstgeschwindigkeit (km/h)", "row_wide", {
        "value": "200 (followed by a stray period glyph; per-variant Vmax not separately printed)"}),
    ("Beschleunigung 0-100km/h (s)", "per_variant", {
        "RWD Standard Range": "6,9 s", "RWD Long Range": "6,2 s", "AWD Performance": "4,3 s"}),
    ("Zellentyp", "middle_cell_row_wide", {"value": "LFP"}),
    ("Batteriekapazität brutto (kWh)", "per_group", {
        "cells": {"RWD Standard Range": "61,7 kWh",
                  "RWD Long Range + AWD Performance (merged cell)": "74,9 kWh"},
        "note": "no Batteriekapazität netto row exists in this edition"}),
    ("Reichweite (WLTP) kombiniert (km)", "per_variant", {
        "RWD Standard Range": "455 (R19)", "RWD Long Range": "530 (R20)",
        "AWD Performance": "500 (R20)"}),
    ("Energieverbrauch (WLTP) kombiniert (kWh/100km)", "per_variant", {
        "RWD Standard Range": "15,2 (R19)", "RWD Long Range": "16,4 (R20)",
        "AWD Performance": "17,4 (R20)"}),
    ("Ladeanschluss", "middle_cell_row_wide", {"value": "CCS2"}),
    ("Ladetechnik", "row_wide", {"value": "800 Volt"}),
    ("AC-Ladeleistung (kW)", "middle_cell_row_wide", {"value": "11 (3-phasig)"}),
    ("AC-Ladezeit 5-100% (h)", "per_variant", {
        "RWD Standard Range": "≥7,5h", "RWD Long Range": "≥8,5h", "AWD Performance": "≥8,5h"}),
    ("DC-Schnellladeleistung (kW)", "per_variant", {
        "RWD Standard Range": 350, "RWD Long Range": 446, "AWD Performance": 446}),
    ("DC-Ladezeit 20-80% (h)", "middle_cell_row_wide", {"value": "10 Min."}),
    ("V2L (Vehicle to Load)", "row_wide", {
        "value": "3,3 kW, 230V AC Steckdose; Adapter im Zubehör erhältlich"}),
    ("Federung", "row_wide", {
        "value": "Vorne Doppelquerlenker-Einzelradaufhängung / Hinten Mehrlenker-Einzelradaufhängung"}),
    ("Bremssystem", "row_wide", {"value": "Belüftete Bremsscheiben vorne und hinten"}),
    ("Luftwiderstandskoeffizient", "row_wide", {"value": "0,211"}),
]

BULLETS_P3 = [
    "Adaptives Fahrwerk (DCC)", "Notbremsassistent (EBA)",
    "Elektronische Stabilitätskontrolle (ESC)", "Mehrfachkollisionsbremsung (MCB)",
]
