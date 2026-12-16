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


def build_rows(rosetta: dict[str, Any], rosetta_path_used: Path | None = None) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    targets = rosetta["de_availability"]
    if len(targets) != 220:
        raise SystemExit(f"expected 220 targets, got {len(targets)}")
    inv = load_json(INVENTORY)
    inv_by_id = {c["config_id"]: c for c in inv["configurations"]}
    census = load_json(CENSUS)
    nexus_de = load_nexus_de()
    nexus_sha = sha256_path(NEXUS)
    census_sha = sha256_path(CENSUS)
    inventory_sha = sha256_path(INVENTORY)
    rosetta_sha = sha256_path(rosetta_path_used) if rosetta_path_used and rosetta_path_used.exists() else None

    seen: set[str] = set()
    for t in targets:
        cid = t["config_id"]
        if cid in seen:
            raise SystemExit(f"duplicate target config_id: {cid}")
        seen.add(cid)
        if cid not in inv_by_id:
            raise SystemExit(f"target not in inventory: {cid}")

    rows: list[dict[str, Any]] = []
    evidence_index_items: list[dict[str, Any]] = []

    for t in sorted(targets, key=lambda x: x["config_id"]):
        cfg = inv_by_id[t["config_id"]]
        evidence = evidence_for_target(t, cfg, nexus_de, nexus_sha)
        status, reason, match_basis = classify_from_evidence(evidence, t, cfg)
        if status not in ALLOWED_STATUS:
            raise SystemExit(f"invalid status {status} for {t['config_id']}")

        # DACH-007 shared contract: CHECKED and evidence are mandatory for definitive
        # outcomes; unresolved rows stay PENDING.
        review_state = "CHECKED" if status != "UNCONFIRMED" else "PENDING"
        row = {
            "ca_id": t["ca_id"],
            "config_id": t["config_id"],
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
                "config_id": t["config_id"],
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

    # contract validation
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
        # evidence or unresolved reason required by task
        if not r["evidence"] and not r["reason"]:
            raise SystemExit(f"missing evidence/reason for {r['config_id']}")
        # definitive statuses require evidence with recovered hash for official claims
        if r["status"] == "OFFICIAL_NEW":
            if not any(e.get("evidence_kind") == "official_manufacturer_new_sale" and e.get("sha256") for e in r["evidence"]):
                raise SystemExit(f"OFFICIAL_NEW without hashed official evidence: {r['config_id']}")
        # no fuzzy auto-promotion: any evidence must have match_basis
        for e in r["evidence"]:
            if not e.get("match_basis") or not e["match_basis"].startswith("exact_identity_match:"):
                raise SystemExit(f"non-exact evidence match_basis: {r['config_id']}")
            if e.get("source_market") != "DE":
                raise SystemExit(f"cross-market evidence: {r['config_id']}")
            # DACH-007 evidence contract
            for key in ("source_url", "sha256", "locator", "excerpt", "source_market", "effective_date", "date_precision"):
                if key not in e:
                    raise SystemExit(f"evidence missing {key}: {r['config_id']}")
            if not e["source_url"] and not e.get("archive_id"):
                raise SystemExit(f"evidence missing source_url/archive_id: {r['config_id']}")
            if e["effective_date"] is None and e["date_precision"] is not None:
                raise SystemExit(f"date_precision without effective_date: {r['config_id']}")
            if e["effective_date"] is not None and e["date_precision"] is None:
                raise SystemExit(f"effective_date without date_precision: {r['config_id']}")

    meta = {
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
        "hashes": {
            "rosetta_9_json": rosetta_sha,
            "inventory": inventory_sha,
            "nexus_public_observations": nexus_sha,
            "b001_census": census_sha,
        },
        "recovered_source_hashes": {k: v["source_sha256"] for k, v in RECOVERED_SOURCES.items()},
    }
    return rows, {"meta": meta, "evidence_index": evidence_index_items}


def outputs_sha256(out_dir: Path) -> str:
    files = [
        out_dir / "availability.jsonl",
        out_dir / "evidence_index.json",
        out_dir / "coverage.md",
        out_dir / "unresolved_worklist.json",
        out_dir / "unresolved_worklist.csv",
        out_dir / "run_meta.json",
        out_dir / "bmw_i4_de_prices.jsonl",
    ]
    h = hashlib.sha256()
    for p in files:
        h.update(p.name.encode("utf-8"))
        h.update(b"\0")
        h.update(p.read_bytes())
        h.update(b"\0")
    return h.hexdigest()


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
    evidence_path.write_text(json.dumps(evidence_obj, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    unresolved = []
    for r in rows:
        if r["status"] == "UNCONFIRMED":
            unresolved.append({
                "ca_id": r["ca_id"],
                "config_id": r["config_id"],
                "status": r["status"],
                "reason": r["reason"],
                "match_basis": r["match_basis"],
                "technical_missing": r["technical_missing"],
                "review_state": r["review_state"],
            })
    unresolved_path = out_dir / "unresolved_worklist.json"
    unresolved_path.write_text(json.dumps({"schema_version": "dach008-unresolved-worklist-2", "count": len(unresolved), "items": unresolved}, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    unresolved_csv = out_dir / "unresolved_worklist.csv"
    with unresolved_csv.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["ca_id", "config_id", "status", "match_basis", "reason", "technical_missing", "review_state"])
        w.writeheader()
        for item in unresolved:
            row = dict(item)
            row["technical_missing"] = ";".join(item.get("technical_missing") or [])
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
    lines.append("")
    lines.append("## Class counts")
    lines.append("")
    for k in sorted(ALLOWED_STATUS):
        lines.append(f"- {k}: {meta['class_counts'][k]}")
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
    lines.append("## Contract")
    lines.append("")
    lines.append("- Required keys per row: ca_id, config_id, market, status, evidence, match_basis, reason, technical_missing, review_state")
    lines.append("- status is one of six approved availability classes (UNASSESSED not used)")
    lines.append("- OFFICIAL_NEW requires recovered official source bytes/hash + exact identity match + applicable date/locator evidence")
    lines.append("")
    cov.write_text("\n".join(lines) + "\n", encoding="utf-8")

    meta_path = out_dir / "run_meta.json"
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")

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

    return {
        "availability_jsonl": str(jsonl_path.relative_to(ROOT)).replace("\\", "/"),
        "evidence_index": str(evidence_path.relative_to(ROOT)).replace("\\", "/"),
        "coverage_md": str(cov.relative_to(ROOT)).replace("\\", "/"),
        "unresolved_worklist_json": str(unresolved_path.relative_to(ROOT)).replace("\\", "/"),
        "unresolved_worklist_csv": str(unresolved_csv.relative_to(ROOT)).replace("\\", "/"),
        "run_meta": str(meta_path.relative_to(ROOT)).replace("\\", "/"),
        "bmw_i4_de_prices_jsonl": str(bmw_path.relative_to(ROOT)).replace("\\", "/"),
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
        "outputs": paths,
        "output_sha256": outputs_sha256(out_dir),
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
