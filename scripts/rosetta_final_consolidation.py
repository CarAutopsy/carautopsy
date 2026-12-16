#!/usr/bin/env python3
"""ROSETTA — Final Catalogue Consolidation (downstream of FINGERPRINT PR #417).

Standardizes BEV identity & display fields, recovers strictly evidenced metadata,
fixes confirmed classification errors (SEAT Ibiza BEV -> ICE Petrol) without
deleting identity history, enforces the pre-2025-only historical/used policy,
and separates current local OEM list prices from historical, promotional, and
foreign-market BDP reference observations.

No autonomous merging of uncertain duplicates, no pending alias activation,
no invented values, no external research campaigns, and no changes to permanent
ca_id or config_id keys.
"""
from __future__ import annotations

import copy
import re
from collections import Counter, defaultdict
from typing import Any

SEAT_IBIZA_BEV_ID = (
    "seat.ibiza-entry-at-promo-page-located-unbundled-list-price-pdf-pending."
    "ibiza-entry-at-promo-page-located-unbundled-list-price-pdf-pending.bev"
)

USED_MARKET_STATUS = frozenset({"historical", "used_market_only", "not_sold_new"})

PROMO_BASIS_TOKENS = (
    "promo",
    "aktion",
    "aktionspreis",
    "bonus",
    "rabatt",
    "finanz",
    "leas",
)

HISTORICAL_BASIS_TOKENS = ("historical", "historical_list_price")

# Five single-drivetrain BEVs whose inventory same-model siblings are 100% FWD.
RECOVERABLE_FWD_CONFIGS = frozenset({
    "abarth.500e.turismo-cabrio-elettrica-42-2-kwh.bev",
    "abarth.500e.turismo-hatchback-elettrica-42-2-kwh.bev",
    "dacia.spring.expression-electric-45.bev",
    "nissan.leaf-40kwh.leaf-40kwh.bev",
    "opel.corsa.electric-136-ps.bev",
})

# Canonical body-style normalization map (Title Case vocabulary).
BODY_STYLE_CANON = {
    "suv": "SUV",
    "compact suv": "SUV",
    "suv (5-door)": "SUV",
    "crossover suv": "Crossover SUV",
    "crossover suv (5-door)": "Crossover SUV",
    "crossover": "Crossover",
    "crossover (5-door)": "Crossover",
    "suv-coupe": "SUV Coupé",
    "suv coupe (5-door)": "SUV Coupé",
    "suv coupé": "SUV Coupé",
    "hatchback": "Hatchback",
    "hatchback (5-door)": "Hatchback",
    "sedan": "Sedan",
    "sedan (4-door)": "Sedan",
    "sedan / fastback (4/5-door)": "Liftback",
    "hatchback (5-door) / fastback (4-door)": "Fastback",
    "liftback": "Liftback",
    "fastback": "Fastback",
    "estate": "Estate",
    "estate / station wagon": "Estate",
    "estate / station wagon (5-door)": "Estate",
    "convertible": "Convertible",
    "cabrio": "Convertible",
    "coupé": "Coupé",
    "coupe": "Coupé",
    "mpv": "MPV",
    "mpv / van": "MPV",
    "mpv / van (5-door, 7-seater)": "MPV",
    "mpv / 7-seat crossover-van": "MPV",
    "7-seat van/mpv": "MPV",
    "van": "Van",
    "pickup": "Pickup",
    "shooting brake": "Shooting Brake",
}

# Exact per-(make, model) model display name cleanup for BEVs.
BEV_MODEL_EXACT = {
    ("Alpine", "A290 (GT / GT Performance / GTS)"): ("A290", "GT / GT Performance / GTS", None),
    ("BMW", "iX3 40 sDrive (Neue Klasse NA5, MY2026)"): ("iX3", "40 sDrive", "NA5"),
    ("BMW", "iX3 40 xDrive (Neue Klasse NA5, Order Code 21HR, MY2026)"): ("iX3", "40 xDrive", "NA5"),
    ("BMW", "iX3 50 xDrive (Neue Klasse NA5, Order Code 31HR, MY2026)"): ("iX3", "50 xDrive", "NA5"),
    ("Citroen", "C3 / e-C3"): ("e-C3", None, None),
    ("Citroen", "C4 / e-C4"): ("e-C4", None, None),
    ("Fiat", "500 / 500e"): ("500e", None, None),
    ("Ford", "Capri (EV)"): ("Capri", None, None),
    ("Ford", "E-Tourneo Courier (V769, M1 Passenger)"): ("E-Tourneo Courier", None, "V769"),
    ("Ford", "E-Tourneo Custom (V710, M1 Passenger up to 9 seats)"): ("E-Tourneo Custom", None, "V710"),
    ("Ford", "Puma Gen-E (BX726)"): ("Puma Gen-E", None, "BX726"),
    ("Leapmotor", "B10 BEV EU (Zaragoza)"): ("B10", None, None),
    ("Lotus", "Eletre 900 (MY2025-2026)"): ("Eletre", "900", None),
    ("Lotus", "Emeya 600 / Emeya 900 (MY2025-2026)"): ("Emeya", None, None),
    ("MINI", "Countryman Electric (U25): Countryman E / Countryman SE ALL4"): ("Countryman Electric", "Countryman E / SE ALL4", "U25"),
    ("Mercedes-Benz", "CLA 200 elektrisch (MMA, 800V)"): ("CLA Electric", "200", "MMA"),
    ("Mercedes-Benz", "CLA 250 elektrisch (MMA, 800V)"): ("CLA Electric", "250", "MMA"),
    ("Mercedes-Benz", "CLA 350 4MATIC elektrisch (MMA, 800V)"): ("CLA Electric", "350 4MATIC", "MMA"),
    ("Mercedes-Benz", "GLA elektrisch"): ("GLA Electric", None, None),
    ("Mercedes-Benz", "GLB Electric (200 / 250+ / 350 4MATIC, replaces EQB)"): ("GLB Electric", None, None),
    ("Mercedes-Benz", "GLC Electric (250 / 300 4MATIC / 400 4MATIC)"): ("GLC Electric", None, None),
    ("Mercedes-Benz", "GLC elektrisch"): ("GLC Electric", None, None),
    ("Nissan", "Leaf 40KWH"): ("Leaf", "40 kWh", None),
    ("Peugeot", "2008 / E-2008"): ("E-2008", None, None),
    ("Peugeot", "208 / E-208"): ("E-208", None, None),
    ("Peugeot", "3008 / E-3008"): ("E-3008", None, None),
    ("Peugeot", "308 / E-308"): ("E-308", None, None),
    ("Peugeot", "5008 / E-5008"): ("E-5008", None, None),
    ("Peugeot", "408"): ("E-408", None, None),
    ("Rimac", "Nevera & Nevera R"): ("Nevera", None, None),
    ("Rolls-Royce", "Spectre Black Badge (RR25, ab 11/26)"): ("Spectre", "Black Badge", "RR25"),
    ("Rolls-Royce", "Spectre Series II (RR25, ab 11/26)"): ("Spectre", "Series II", "RR25"),
    ("Skoda", "Elroq 50 (52 kWh net, 125 kW max / 70 kW 30-min, MY2026)"): ("Elroq", "50 (52 kWh, 125 kW)", None),
    ("Skoda", "Elroq 85 (77 kWh net, 210 kW max / 89 kW 30-min, MY2026)"): ("Elroq", "85 (77 kWh, 210 kW)", None),
    ("Suzuki", "Vitara / e Vitara"): ("e Vitara", None, None),
    ("XPeng", "G9 (previous edition)"): ("G9", None, "Gen 1 (Previous Edition)"),
    ("XPeng", "G9 first generation (pre-facelift)"): ("G9", None, "Gen 1 (Pre-Facelift)"),
    ("XPeng", "L03 (D03V)"): ("L03", None, "D03V"),
}

# Explicit clean generation normalization for noisy BEV generation values.
GENERATION_CLEAN = {
    "Elroq I, model period 01/2025–04/2026": "I",
    "Vitara II Facelift (ab 07/2024) & e Vitara (ab 01/2026)": "I",
    "II (Phase 2, 'Neuer Spring')": "II Phase 2",
    "L (seit 2021, Facelift 2026)": "L (Facelift)",
    "Original (2023-2024)": "Original",
    "I (E-Tech elektrisch, seit 2022)": "I",
    "I (E-Tech elektrisch, seit 2024)": "I",
    "I (E-Tech elektrisch, seit 2025)": "I",
    "B (seit 2020)": "B",
    "B (seit 2024)": "B",
    "F (seit 2019)": "F",
    "II (seit 2019)": "II",
    "II (seit 2020)": "II",
    "II (seit 2024/2025)": "II",
    "II (seit 2025)": "II",
    "III (seit 2020)": "III",
    "III (seit 2023)": "III",
    "III (seit 2024)": "III",
    "CV PE (2025-2026)": "CV PE",
    "CV Pre-FL (2021-2024)": "CV Pre-FL",
    "Oct 2025 Historical": "Gen 1 (Oct 2025)",
    "Oct 2026": "Facelift",
    "Oct 2026 Facelift": "Facelift",
    "2026 Launch": "Launch",
    "EU-2026": "EU",
    "MY27.25": "MY27.25",
    "MY27.75": "MY27.75",
}

# Explicit config_id overrides for truncated, commentary-heavy, or OCR-damaged variants.
CONFIG_DISPLAY_OVERRIDES = {
    "polestar.4.long-range-dual-motor-00-kw-5-ps-awd-9-kwh-nutzbar-performance-paket-ohne-eigene-antri.bev": (
        "Long Range Dual Motor (400 kW / 544 PS, 94 kWh)",
        None,
    ),
    "polestar.4.long-range-single-motor-rear-motor-200-kw-272-ps-rwd-9-kwh-nutzbar.bev": (
        "Long Range Single Motor (200 kW / 272 PS, 94 kWh)",
        None,
    ),
    "bmw.i4.xdrive40-gran-coup-295-kw-401-ps-blockzuordnung-aus-leistung-antrieb.awd.my2026.bev": (
        "xDrive40 Gran Coupé (295 kW / 401 PS)",
        None,
    ),
    "bmw.i4.m50-xdrive-gran-coup-400-kw-544-ps-techdaten-block-nicht-in-aktueller-at-preisliste.awd.my2025.bev": (
        "M50 xDrive Gran Coupé (400 kW / 544 PS)",
        None,
    ),
    "bmw.i4.m60-xdrive-gran-coup-442-kw-601-ps-nachfolger-des-m50.awd.my2026.bev": (
        "M60 xDrive Gran Coupé (442 kW / 601 PS)",
        None,
    ),
    "ds-automobiles.ds-3.pallas-e-tense-pallas-startpreis.fwd.bev": (
        "E-TENSE Pallas",
        "Pallas",
    ),
    "ds-automobiles.ds-n-4.e-tense-motorleistung-nicht-ausgewiesen.fwd.bev": (
        "E-TENSE",
        None,
    ),
    "ds-automobiles.ds-n-8.pallas-e-tense-fwd-standard-range-pallas-aktionspreis.bev": (
        "E-TENSE FWD Standard Range",
        "Pallas",
    ),
    "peugeot.208.e-elektromotor-156-ps-115-kw-51-kwh-net-54-kwh-gross-bev-plus-turbo-100-ice-at-price-baseline.bev": (
        "Elektromotor 156 (115 kW / 156 PS, 51 kWh)",
        None,
    ),
    "peugeot.408.e-58-kwh-my26-bev-157-kw-213-ps-fwd-run-out-de-bestellbar-05-12-2026-nicht-mehr-ko.my2026.bev": (
        "E-408 58 kWh (157 kW / 213 PS)",
        None,
    ),
    "mercedes-benz.eqe.300-limousine-bev-z-hlt-laut-kba-systematik-zur-e-class-familie.rwd.bev": (
        "300 Limousine",
        None,
    ),
    "mercedes-benz.citan.e-eqt-200-90-kw-122-ps-bev-45-kwh-netto-eingang-reduktionsgetriebe-fwd-auslauf-05-2.bev": (
        "eCitan / EQT 200 (90 kW / 122 PS, 45 kWh)",
        None,
    ),
    "mercedes-benz.v-class.eqv-300-lang-90-kwh-bev-150-kw-204-ps-01-2024-07-2026-ausgelaufen.fwd.my2024.bev": (
        "EQV 300 lang (150 kW / 204 PS, 90 kWh)",
        None,
    ),
    "mercedes-benz.sprinter.e-100-kw-136-ps-e-motor-56-81-113-kwh-batterie-1-gang-rwd.bev": (
        "eSprinter (100 kW / 136 PS, 56/81/113 kWh)",
        None,
    ),
    "mercedes-benz.sprinter.e-150-kw-204-ps-e-motor-113-kwh-batterie-3-varianten-verf-gbar-1-gang-rwd.bev": (
        "eSprinter (150 kW / 204 PS, 113 kWh)",
        None,
    ),
    "polestar.coup.live-page-undated.bev": (
        "Unresolved Coupé",
        None,
    ),
    "skoda.rs.live-page-undated.bev": (
        "Unresolved RS",
        None,
    ),
    "kia.ev6.cv-pre-fl-2021-2024.pre-facelift-58-77-4-kwh-historical.crossover-suv.my2024.bev": (
        "58/77.4 kWh",
        None,
    ),
    "rimac.nevera-nevera-r.nevera-150-units.bev": (
        "Nevera",
        None,
    ),
    "citroen.berlingo.citro-n-elektromotor-136-standard-range-100-kw-136-ps-bev-50-kwh-fwd-automatik-l.bev": (
        "Elektromotor 136 Standard-Range (100 kW / 136 PS, 50 kWh)",
        None,
    ),
    "citroen.spacetourer.citro-n-jumpy-100-kw-136-ps-long-range-bev-69-kwh-nutzbar-75-kwh-brutto-fwd-1-g.bev": (
        "100 kW / 136 PS Long Range (69 kWh)",
        None,
    ),
    "citroen.spacetourer.citro-n-jumpy-100-kw-136-ps-standard-range-bev-42-kwh-nutzbar-49-kwh-brutto-fwd.bev": (
        "100 kW / 136 PS Standard Range (42 kWh)",
        None,
    ),
    "volkswagen.e-transporter.vw-t7-2025-100-kw-136-ps-elektro-1-gang-hinterrad.rwd.my2025.bev": (
        "100 kW / 136 PS",
        None,
    ),
    "volkswagen.e-transporter.vw-e-caravelle-t7-2025-210-kw-286-ps-elektro-lang-1-gang-hinterrad.rwd.my2025.bev": (
        "e-Caravelle lang (210 kW / 286 PS)",
        None,
    ),
    "suzuki.vitara-e-vitara.vitara-ii-facelift-ab-07-2024-e-vitara-ab-01-2026.e-vitara-61-kwh-2wd-shine-128-kw-174-ps-stand-jan-2026.bev": (
        "61 kWh 2WD (128 kW / 174 PS)",
        "Shine",
    ),
    "suzuki.vitara-e-vitara.vitara-ii-facelift-ab-07-2024-e-vitara-ab-01-2026.e-vitara-61-kwh-allgrip-e-shine-135-kw-183-ps-stand-jan-2026.bev": (
        "61 kWh ALLGRIP-e (135 kW / 183 PS)",
        "Shine",
    ),
    "porsche.taycan.basis-performancebatterie-300-kw-408-ps-rwd-82-3-kwh-netto-2-gang-ha.my2027.bev": (
        "Basis Performancebatterie (300 kW / 408 PS, 82.3 kWh)",
        None,
    ),
    "porsche.taycan.basis-performancebatterie-plus-320-kw-435-ps-rwd-97-kwh-netto-2-gang-ha.my2027.bev": (
        "Basis Performancebatterie Plus (320 kW / 435 PS, 97 kWh)",
        None,
    ),
    "porsche.taycan.turbo-gt-580-kw-789-ps-lc-760-kw-1034-ps-awd-97-kwh-netto-weissach-paket-gleiche-leis.my2027.bev": (
        "Turbo GT (580 kW / 789 PS, LC 760 kW, 97 kWh)",
        "Weissach-Paket",
    ),
    "bmw.ix.xdrive40-240-kw-326-ps-bev-74-1-kwh-awd-1-gang-vorfacelift-07-2021-01-2025-run-out.bev": (
        "xDrive40 (240 kW / 326 PS, 74.1 kWh)",
        None,
    ),
    "bmw.ix.xdrive45-300-kw-408-ps-bev-94-8-kwh-netto-awd-1-gang-facelift-03-2025-12-2026-auslau.bev": (
        "xDrive45 (300 kW / 408 PS, 94.8 kWh)",
        None,
    ),
    "bmw.ix.xdrive60-400-kw-544-ps-bev-109-1-kwh-awd-1-gang-facelift-03-2025-12-2026-auslauf.bev": (
        "xDrive60 (400 kW / 544 PS, 109.1 kWh)",
        None,
    ),
    "bmw.ix.m70-xdrive-485-kw-659-ps-bev-108-9-kwh-awd-1-gang-facelift-03-2025-12-2026-auslauf.bev": (
        "M70 xDrive (485 kW / 659 PS, 108.9 kWh)",
        None,
    ),
}

# Model-year spans explicitly embedded in existing record text (non-merged records only).
EXPLICIT_MY_SPAN_BY_PREFIX = {
    "xpeng.p7.original-2023-2024.": (None, 2023, 2024),
    "bmw.ix.xdrive40-240-kw-326-ps-bev-74-1-kwh-awd-1-gang-vorfacelift-07-2021-01-2025-run-out.bev": (None, 2021, 2025),
    "kia.ev6.cv-pre-fl-2021-2024.": (2024, 2021, 2024),
    "lotus.eletre-900-my2025-2026.": (None, 2025, 2026),
    "lotus.emeya-600-emeya-900-my2025-2026.": (None, 2025, 2026),
}


def _snapshot_source_names(cfg: dict[str, Any]) -> dict[str, Any]:
    if "source_names" in cfg and isinstance(cfg["source_names"], dict):
        return cfg["source_names"]
    snap = {
        "make": cfg.get("make"),
        "model": cfg.get("model"),
        "generation": cfg.get("generation"),
        "variant": cfg.get("variant"),
        "trim": cfg.get("trim"),
        "body_style": cfg.get("body_style"),
        "powertrain": cfg.get("powertrain"),
        "drivetrain": cfg.get("drivetrain"),
    }
    cfg["source_names"] = snap
    return snap


def _canon_body_style(raw: str | None) -> str | None:
    if not raw:
        return None
    low = " ".join(str(raw).strip().lower().split())
    if low in BODY_STYLE_CANON:
        return BODY_STYLE_CANON[low]
    return BODY_STYLE_CANON.get(low.rstrip("s"), raw.strip())


def _infer_body_style_from_record_text(cfg: dict[str, Any]) -> str | None:
    """Recover body_style ONLY when the record itself explicitly states a body-style word."""
    cid = str(cfg.get("config_id") or "").lower()
    src = _snapshot_source_names(cfg)
    blob = " ".join(
        str(src.get(k) or cfg.get(k) or "")
        for k in ("model", "variant", "trim")
    ).lower()
    text = f"{cid} {blob}"

    # Most specific compound forms first
    if re.search(r"enyaq-coupe|suv-coupe|coupe-suv|suv coupé|coupé-suv", text):
        return "SUV Coupé"
    if re.search(r"\b(?:shooting[- ]brake)\b", text):
        return "Shooting Brake"
    if re.search(r"\b(?:touring|avant|sport[- ]tourer|estate|station wagon|\bsw\b)\b", text):
        return "Estate"
    if re.search(r"\b(?:gran[- ]coup[eé]|sportback|fastback)\b", text):
        return "Fastback"
    if re.search(r"\b(?:cabrio|convertible|roadster)\b", text):
        return "Convertible"
    if re.search(r"\b(?:coup[eé])\b", text):
        return "Coupé"
    if re.search(r"\b(?:e-?tourneo|caravelle|v-class|\beqv\b|m1[- ]passenger|spacetourer|evalia)\b", text):
        return "MPV"
    if re.search(r"\b(?:e-?transporter|sprinter|kastenwagen)\b", text):
        return "Van"
    if re.search(r"\b(?:crossover[- ]suv)\b", text):
        return "Crossover SUV"
    if re.search(r"\b(?:suv)\b", text):
        return "SUV"
    if re.search(r"\b(?:hatchback|schr[aä]gheck)\b", text):
        return "Hatchback"
    if re.search(r"\b(?:limousine|sedan|saloon)\b", text):
        return "Sedan"
    if re.search(r"\b(?:crossover)\b", text):
        return "Crossover"
    return None


def _clean_text_fragment(text: str, make: str, clean_model: str, raw_model: str) -> str:
    s = " ".join(text.split()).strip()
    if not s:
        return ""

    # Preserve balanced parens when starting from truncated variant vs complete trim
    # Strip leading make / model duplicates when variant merely repeats header words.
    s = re.sub(rf"^{re.escape(make)}\s+", "", s, flags=re.I).strip()

    # Peugeot artifacts like "E- Elektromotor 156..." or "E- 58 kWh..."
    s = re.sub(r"^E-\s+", "", s)
    # Renault/Citroen artifacts like "Citroën ë- Elektromotor..." or "Citroën ë-Jumpy/ë- ..."
    s = re.sub(r"^Citro[eë]n\s+ë-\s*", "", s, flags=re.I)

    for cand in sorted({m for m in (clean_model, raw_model) if m and len(m) >= 2}, key=len, reverse=True):
        # Do not strip leading word if it leaves only empty string or matches parens-only rest.
        esc = re.escape(cand)
        if re.match(rf"^{esc}\s+\S", s, flags=re.I):
            rest = re.sub(rf"^{esc}\s+", "", s, flags=re.I).strip()
            if rest and not rest.startswith("("):
                s = rest

    # Extract & strip OEM MY markers cleanly (e.g. MY27.25, MY27, MY26)
    s = re.sub(r"\(\s*MY\s*\d{2,4}(?:\.\d+)?\s*\)", "", s, flags=re.I)
    s = re.sub(r"\s*[,;—–-]\s*MY\s*\d{2,4}(?:\.\d+)?\b", "", s, flags=re.I)
    s = re.sub(r"\bMY\s*\d{2,4}(?:\.\d+)?\b", "", s, flags=re.I)

    # Remove "(Stand Jan 2026)" / ", Stand Jan 2026"
    s = re.sub(r",?\s*\bStand\s+[A-Za-z]+\s+\d{4}\b", "", s, flags=re.I)
    # Remove promotional words / research noise
    s = re.sub(r"\(\s*Pallas,\s*(?:Startpreis|Aktionspreis)\s*\)", "", s, flags=re.I)
    s = re.sub(r",?\s*\b(?:Startpreis|Aktionspreis)\b", "", s, flags=re.I)
    s = re.sub(r"\s*—\s*(?:Nachfolger|Run-?out|Auslauf)[^)]*$", "", s, flags=re.I)
    s = re.sub(r",?\s*(?:Facelift\s+\d{2}/\d{4}\s*[-–]\s*\d{2}/\d{4},\s*Auslauf|Auslauf\s+\d{2}/\d{4}|Vorfacelift\s+\d{2}/\d{4}[-–]\d{2}/\d{4}[^)]*)", "", s, flags=re.I)
    s = re.sub(r",?\s*\bFacelift\s+\d{4}\b", "", s, flags=re.I)
    s = re.sub(r"\s*\(\s*T7,\s*2025\s*\)", "", s, flags=re.I)
    s = re.sub(r"\bMotorleistung nicht ausgewiesen\b", "", s, flags=re.I)
    s = re.sub(r"\bBEV\b\s*,?\s*", "", s)

    # Strip verbose gearbox/drive/overboost boilerplate inside parens
    s = re.sub(r"\bOverboost Launch Control;\s*", "", s, flags=re.I)
    s = re.sub(r"\bOverboost;\s*", "", s, flags=re.I)
    s = re.sub(r",?\s*\bOverboost\b", "", s, flags=re.I)
    s = re.sub(r",?\s*\b1-[Gg]ang-[Aa]utomatik\b", "", s)
    s = re.sub(r",?\s*\b(?:1-stufiges\s+|stufenlose\s+|Eingang-)?[Rr]eduktionsgetriebe\b", "", s)
    s = re.sub(r",?\s*\b1-Gang(?:\s+VA\s*\+\s*2-Gang\s+HA|\s+HA)?\b", "", s)
    s = re.sub(r",?\s*\b(?:2-Gang\s+HA|stufenlose\s+Automatik)\b", "", s)
    s = re.sub(r",?\s*\b1\s+Elektromotor\b|\b2\s+Elektromotoren\b", "", s)
    s = re.sub(r"\bNenn\s*/\s*(\d+\s*kW)\s*Boost", r"Boost \1", s)
    s = re.sub(r"\bN\s+Grin\s+Boost\s+", "Boost ", s)
    s = re.sub(r",?\s*\bnetto\b", "", s, flags=re.I)
    s = re.sub(r",?\s*\bbrutto\b", "", s, flags=re.I)
    s = re.sub(r",?\s*\bnutzbar\b", "", s, flags=re.I)
    s = re.sub(r",?\s*\bnominal\b", "", s, flags=re.I)

    # Normalize spacing around punctuation, commas inside parens, and trailing dangling punct
    s = s.replace(";", ",")
    s = re.sub(r"\(\s+", "(", s)
    s = re.sub(r"\s+\)", ")", s)
    s = re.sub(r"\(\s*,+\s*", "(", s)
    s = re.sub(r"\s*,+\s*\)", ")", s)
    s = re.sub(r",\s*,+", ",", s)
    s = re.sub(r"\(\s*\)", "", s)
    s = re.sub(r"\s+", " ", s).strip(" ,;-–")

    # Remove trailing unmatched ')' or fix unmatched '('
    if s.count("(") < s.count(")"):
        # Case like "Basis, Performancebatterie, 300 kW/408 PS, RWD, 82,3 kWh)"
        if "(" not in s and s.endswith(")"):
            s = s[:-1].strip()
    while s.count("(") > s.count(")"):
        s = s + ")"

    # Clean leading/trailing redundant punctuation after paren fixes
    s = re.sub(r"\(\s+", "(", s)
    s = re.sub(r"\s+\)", ")", s)
    s = re.sub(r"\s+([,)])", r"\1", s)
    s = re.sub(r"\s+", " ", s).strip(" ,;-–")
    return s


def _collect_source_evidence(cfg: dict[str, Any]) -> str:
    tokens: list[str] = []
    for p in cfg.get("provenance") or []:
        t = str(p).strip()
        if t and t not in tokens:
            tokens.append(t)
    for m in cfg.get("market_observations") or []:
        if m.get("superseded_by"):
            continue
        for t in (m.get("source_id"), m.get("source_url")):
            ts = str(t or "").strip()
            if ts and ts not in tokens:
                tokens.append(ts)
    return "; ".join(tokens[:8])


def is_pre_2025_only_config(cfg: dict[str, Any]) -> bool:
    my = cfg.get("model_year")
    my_from = cfg.get("model_year_from")
    my_to = cfg.get("model_year_to")
    if my_to is not None:
        return int(my_to) <= 2024
    if my_from is not None:
        return False
    if my is not None:
        return int(my) <= 2024
    return False


def _disambiguator_for_collision(cfg: dict[str, Any]) -> str:
    """Strictly factual token from existing record fields if two configs share display keys."""
    sp = cfg.get("specs") or {}
    parts = []
    if cfg.get("generation"):
        parts.append(str(cfg["generation"]))
    if sp.get("battery_usable_kwh"):
        parts.append(f"{float(sp['battery_usable_kwh']):g} kWh")
    elif sp.get("battery_gross_kwh"):
        parts.append(f"{float(sp['battery_gross_kwh']):g} kWh")
    if sp.get("electric_peak_power_kw"):
        parts.append(f"{float(sp['electric_peak_power_kw']):g} kW")
    if cfg.get("trim") and str(cfg["trim"]).lower() not in str(cfg.get("variant") or "").lower():
        parts.append(str(cfg["trim"]))
    if parts:
        return ", ".join(parts[:2])
    return cfg["config_id"].split(".")[2][:24]


def apply_final_consolidation(inventory: dict[str, Any]) -> dict[str, Any]:
    """Deterministically normalize and clean BEV records inside `inventory` in place."""
    configs: list[dict[str, Any]] = inventory.get("configurations") or []

    before_stats = {
        "total_configurations": len(configs),
        "bev_configurations": sum(1 for c in configs if str(c.get("powertrain") or "").upper() == "BEV"),
    }

    # 1. Confirmed classification fix: SEAT Ibiza (AT promo placeholder, never BEV)
    for cfg in configs:
        if cfg.get("config_id") == SEAT_IBIZA_BEV_ID:
            _snapshot_source_names(cfg)
            cfg["powertrain"] = "ICE Petrol"
            cfg["model"] = "Ibiza"
            cfg["variant"] = "Entry"
            cfg["trim"] = None
            cfg["drivetrain"] = None
            cfg["drivetrain_confidence"] = None
            cfg["drivetrain_basis"] = None
            cfg["drivetrain_provenance"] = None
            cfg["drivetrain_needs_research"] = False
            flags = cfg.setdefault("evidence_flags", [])
            msg = (
                "ROSETTA_FINAL: confirmed classification error corrected BEV->ICE Petrol; "
                "bogus meb_rwd cleared; permanent ca.884aba792930 identity history preserved"
            )
            if msg not in flags:
                flags.append(msg)

    bevs = [c for c in configs if str(c.get("powertrain") or "").upper() == "BEV"]

    # 2. Snapshot source_names BEFORE mutating any BEV field
    for cfg in bevs:
        _snapshot_source_names(cfg)

    # 3. Build conservative same-family lookup tables (before altering models)
    family_body_styles: dict[tuple[str, str], set[str]] = defaultdict(set)
    family_generations: dict[tuple[str, str], set[str]] = defaultdict(set)
    for cfg in configs:
        bs_clean = _canon_body_style(cfg.get("body_style"))
        if bs_clean:
            cfg["body_style"] = bs_clean
            family_body_styles[(cfg["make_slug"], cfg["model_slug"])].add(bs_clean)
        if cfg.get("generation") and str(cfg.get("powertrain") or "").upper() == "BEV":
            family_generations[(cfg["make_slug"], cfg["model_slug"])].add(str(cfg["generation"]))

    # 4. Metadata recovery + generation/body_style standardization + model_year span fixes
    recovered_counts = Counter()
    for cfg in bevs:
        cid = cfg["config_id"]
        src = cfg["source_names"]
        mk = str(cfg.get("make") or "")
        raw_md = str(src.get("model") or cfg.get("model") or "")
        raw_va = str(src.get("variant") or cfg.get("variant") or "")
        raw_tr = str(src.get("trim") or cfg.get("trim") or "")

        # 4a. OEM fractional MY code preservation (e.g., MY27.25 / MY27.75)
        for txt in (raw_md, str(src.get("generation") or ""), raw_va, raw_tr):
            m_my = re.search(r"\b(MY\s*27\.\d+)\b", txt, re.I)
            if m_my:
                cfg["oem_model_year_code"] = m_my.group(1).upper().replace(" ", "")
                break

        # 4b. Model normalization & exact overrides
        override = BEV_MODEL_EXACT.get((mk, raw_md))
        if override:
            clean_md, ov_var, ov_gen = override
            cfg["model"] = clean_md
            if ov_var and (not raw_va or raw_va == "Standard" or raw_md.startswith(("iX3 ", "CLA ", "Elroq ", "Leaf "))):
                cfg["variant"] = ov_var
            if ov_gen and not cfg.get("generation"):
                cfg["generation"] = ov_gen
                cfg.setdefault("generation_confidence", "derived")
                cfg.setdefault("generation_provenance", "recovered:record_text")
                recovered_counts["generation_from_record_text"] += 1
        elif mk == "Lotus" and raw_md.startswith("Emeya"):
            cfg["model"] = "Emeya"

        # Preserve Ford Puma Gen-E AT distinction clean
        if cfg["make"] == "Ford" and cfg["model"] == "Puma Gen-E" and not cfg.get("generation"):
            cfg["generation"] = "BX726"
            cfg["generation_confidence"] = "derived"
            cfg["generation_provenance"] = "recovered:same_model_siblings"
            recovered_counts["generation_from_siblings"] += 1

        # Normalize variant & trim (never alter canonical R-INT-031/032 Renault strings except dirty leftovers)
        if cid in CONFIG_DISPLAY_OVERRIDES:
            clean_va, clean_tr = CONFIG_DISPLAY_OVERRIDES[cid]
            cfg["variant"] = clean_va
            cfg["trim"] = clean_tr
        else:
            # Prefer complete trim string over truncated variant (either unbalanced '(' or length-clipped mid-word)
            base_va = str(cfg.get("variant") or "")
            raw_tr_no_make = re.sub(rf"^{re.escape(mk)}\s+", "", raw_tr, flags=re.I).strip()
            if raw_tr and (
                (base_va.count("(") > base_va.count(")") and raw_tr.count("(") == raw_tr.count(")"))
                or (len(base_va) >= 80 and raw_tr_no_make.lower().startswith(base_va.lower()[:60]) and len(raw_tr_no_make) > len(base_va) + 2)
            ):
                base_va = raw_tr
            if mk == "Renault" and cfg.get("identity_status") == "RESOLVED_CONFIGURATION" and base_va.count("(") == base_va.count(")") and not re.search(r";|\||\[|Stand |MY\d", base_va):
                pass  # preserve R-INT-031/032 exact canonical Renault names
            else:
                cfg["variant"] = _clean_text_fragment(base_va, mk, cfg["model"], raw_md) or base_va

            # Clean trim separately: keep genuine commercial trim, drop redundant copies of full car name
            if cfg.get("trim"):
                ct = _clean_text_fragment(str(cfg["trim"]), mk, cfg["model"], raw_md)
                va_low = (cfg.get("variant") or "").strip().lower()
                if not ct or ct.lower() == va_low or ct.lower().startswith(va_low + " (") and len(ct) <= len(va_low) + 2:
                    cfg["trim"] = None
                else:
                    # Extract short commercial trim if R-INT style or Keep cleaned distinct trim
                    cfg["trim"] = ct

        if mk == "Renault" and cfg.get("identity_status") == "RESOLVED_CONFIGURATION" and src.get("trim"):
            cfg["trim"] = cfg.get("trim") or cfg.get("variant")  # canonical R-INT-031/032: trim == variant

        # Special cleanups for Lotus Emeya variants ("Emeya 600 AWD" -> "600 AWD")
        if mk == "Lotus" and cfg["model"] == "Emeya":
            cfg["variant"] = re.sub(r"^Emeya\s+", "", str(cfg.get("variant") or "")).strip()
            cfg["trim"] = None

        # Ensure Ford Puma Gen-E AT configs preserve 'AT 46.8 kWh' cleanly
        # Ensure Kia EV6 keeps 'Air 62.9 kWh RWD' cleanly
        # Ensure Mercedes CLA/GLB/GLC/GLA have clean model+variant
        if mk == "Mercedes-Benz" and cfg["model"] == "GLC Electric":
            if str(cfg.get("variant") or "").lower().startswith("glc "):
                v = re.sub(r"^glc\s+", "", cfg["variant"], flags=re.I)
                v = re.sub(r"\s*elektrisch(?:\s*\(mit EQ Technologie\)|\s+mit EQ Technologie)?", "", v, flags=re.I).strip()
                if v:
                    cfg["variant"] = v
            if not cfg.get("variant") or cfg["variant"] == "Standard":
                cfg["variant"] = "250 / 300 4MATIC / 400 4MATIC"
        if mk == "Mercedes-Benz" and cfg["model"] == "GLA Electric":
            v = re.sub(r"^gla\s+", "", str(cfg.get("variant") or ""), flags=re.I)
            v = re.sub(r"\s*elektrisch$", "", v, flags=re.I).strip()
            if v:
                cfg["variant"] = v
        if mk == "Mercedes-Benz" and cfg["model"] == "GLB Electric":
            v = re.sub(r"^glb\s+", "", str(cfg.get("variant") or ""), flags=re.I)
            v = re.sub(r"\s*elektrisch$", "", v, flags=re.I).strip()
            if not v or v == "Standard":
                cfg["variant"] = "200 / 250+ / 350 4MATIC"
            else:
                cfg["variant"] = v

        # 4c. Normalize generation strings cleanly (preserve Distinct Pre-Highland/Highland etc.)
        if cfg.get("generation"):
            g_raw = str(cfg["generation"])
            g_new = GENERATION_CLEAN.get(g_raw, g_raw)
            if g_new != g_raw:
                cfg["generation"] = g_new
        else:
            # Recover unambiguous same-family BEV generation if no conflicting era token exists
            era_conflict = re.search(
                r"(pre-?facelift|vorfacelift|previous|original|gen1|40kwh|2021|2022|2023)",
                f"{cid} {raw_md} {raw_va}".lower(),
            )
            fam_gens = family_generations.get((cfg["make_slug"], cfg["model_slug"]), set())
            if not era_conflict and len(fam_gens) == 1:
                g_val = GENERATION_CLEAN.get(next(iter(fam_gens)), next(iter(fam_gens)))
                cfg["generation"] = g_val
                cfg["generation_confidence"] = "derived"
                cfg["generation_provenance"] = "recovered:same_model_siblings"
                recovered_counts["generation_from_siblings"] += 1

        # 4d. Recover body_style (strictly from record text or unanimous same-family siblings)
        if not cfg.get("body_style"):
            bs_txt = _infer_body_style_from_record_text(cfg)
            if bs_txt:
                cfg["body_style"] = bs_txt
                cfg["body_style_confidence"] = "derived"
                cfg["body_style_provenance"] = "recovered:record_text"
                recovered_counts["body_style_from_record_text"] += 1
            else:
                fam_bs = family_body_styles.get((cfg["make_slug"], cfg["model_slug"]), set())
                if len(fam_bs) == 1:
                    cfg["body_style"] = next(iter(fam_bs))
                    cfg["body_style_confidence"] = "derived"
                    cfg["body_style_provenance"] = "recovered:same_model_siblings"
                    recovered_counts["body_style_from_siblings"] += 1

        # 4e. Recover unambiguous FWD drivetrain on 5 verified single-drivetrain BEVs
        if not cfg.get("drivetrain") and cid in RECOVERABLE_FWD_CONFIGS:
            cfg["drivetrain"] = "FWD"
            cfg["drivetrain_confidence"] = "derived"
            cfg["drivetrain_basis"] = "recovered:same_model_bev_siblings_all_fwd"
            cfg["drivetrain_provenance"] = "recovered:same_model_bev_siblings_all_fwd"
            cfg["drivetrain_needs_research"] = True
            recovered_counts["drivetrain_fwd"] += 1

        # 4f. Recover explicit model_year_from / model_year_to spans embedded in text
        for prefix, (my_v, my_f, my_t) in EXPLICIT_MY_SPAN_BY_PREFIX.items():
            if cid.startswith(prefix):
                if cfg.get("model_year") is None and my_v is not None:
                    cfg["model_year"] = my_v
                if cfg.get("model_year_from") is None and my_f is not None:
                    cfg["model_year_from"] = my_f
                if cfg.get("model_year_to") is None and my_t is not None:
                    cfg["model_year_to"] = my_t
                if not cfg.get("model_year_confidence"):
                    cfg["model_year_confidence"] = "derived"
                    cfg["model_year_provenance"] = "recovered:record_text"
                recovered_counts["model_year_span"] += 1
                break

        # 5. Enforce Pre-2025-only historical/used policy
        if is_pre_2025_only_config(cfg):
            if cfg.get("market_status") not in USED_MARKET_STATUS:
                cfg["market_status"] = "historical"
                cfg["market_status_reason"] = (
                    "pre-2025-only configuration (excluded from automatic new-car pricing)"
                )
                recovered_counts["pre_2025_marked_historical"] += 1

        # 6. Classify market_observations cleanly without erasing evidence
        in_used = cfg.get("market_status") in USED_MARKET_STATUS
        for mo in cfg.get("market_observations") or []:
            if mo.get("superseded_by"):
                continue
            pb = str(mo.get("price_basis") or "").lower()
            if in_used:
                if pb == "bdp":
                    mo["superseded_by"] = "ROSETTA_FINAL:used_row_no_bdp"
                else:
                    mo["kind"] = mo.get("kind") or "historical"
                continue
            if pb == "bdp" or (str(mo.get("market") or "").upper() == "AT" and str(mo.get("source_market") or "").upper() not in ("", "AT")):
                mo["kind"] = "foreign_reference_estimate"
            elif any(tok in pb for tok in PROMO_BASIS_TOKENS):
                mo["kind"] = "promotional_observation"
            elif mo.get("kind") == "historical" or any(tok in pb for tok in HISTORICAL_BASIS_TOKENS):
                mo["kind"] = "historical"

        # 7. Keep concise source_evidence summary verbatim from provenance/sources
        cfg["source_evidence"] = _collect_source_evidence(cfg)

    # 8. Ensure ZERO (make, model, model_year_from, variant.lower(), drivetrain, section) key collisions
    def _gw_key(c: dict[str, Any]) -> tuple[Any, ...]:
        sec = "used" if (c.get("market_status") in USED_MARKET_STATUS or is_pre_2025_only_config(c)) else "new"
        return (
            c.get("make") or "",
            c.get("model") or "",
            c.get("model_year_from"),
            (c.get("variant") or "").strip().lower(),
            (c.get("drivetrain") or "").upper(),
            sec,
        )

    groups: dict[tuple[Any, ...], list[dict[str, Any]]] = defaultdict(list)
    for cfg in bevs:
        groups[_gw_key(cfg)].append(cfg)
    for key, grp in groups.items():
        if len(grp) <= 1:
            continue
        for idx, cfg in enumerate(sorted(grp, key=lambda x: x["config_id"])):
            token = _disambiguator_for_collision(cfg)
            base_v = (cfg.get("variant") or "").strip()
            if base_v and base_v.endswith(")"):
                candidate = f"{base_v[:-1]}, {token})"
            elif base_v:
                candidate = f"{base_v} ({token})"
            else:
                candidate = token
            if candidate.lower() in {g.get("variant", "").strip().lower() for g in grp if g is not cfg}:
                slug_id = cfg["config_id"].split(".")[2]
                candidate = f"{base_v[:-1]}, {slug_id})" if base_v.endswith(")") else (f"{base_v} ({slug_id})" if base_v else slug_id)
            cfg["variant"] = candidate
            recovered_counts["collision_disambiguated"] += 1

    # Rebuild SQLite/export-compatible summary
    bevs_after = [c for c in configs if str(c.get("powertrain") or "").upper() == "BEV"]
    stats = {
        "present": True,
        "before": before_stats,
        "after": {
            "total_configurations": len(configs),
            "bev_configurations": len(bevs_after),
            "section_new": sum(
                1 for c in bevs_after
                if not (c.get("market_status") in USED_MARKET_STATUS or is_pre_2025_only_config(c))
            ),
            "section_used": sum(
                1 for c in bevs_after
                if (c.get("market_status") in USED_MARKET_STATUS or is_pre_2025_only_config(c))
            ),
            "body_style_populated": sum(1 for c in bevs_after if c.get("body_style")),
            "generation_populated": sum(1 for c in bevs_after if c.get("generation")),
            "drivetrain_populated": sum(1 for c in bevs_after if c.get("drivetrain")),
            "model_year_or_from_populated": sum(
                1 for c in bevs_after if c.get("model_year") or c.get("model_year_from")
            ),
        },
        "recovered": dict(recovered_counts),
    }
    inventory.setdefault("summary", {})["rosetta_final"] = stats
    return stats
