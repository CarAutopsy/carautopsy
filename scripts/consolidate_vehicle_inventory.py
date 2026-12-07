"""Consolidate all eligible CarAutopsy research & catalogue records into one authoritative inventory.

Sources ingested (read-only):
  1. MOTOR ATLAS (15 batches b001-b015) with all 18 review_corrections overlays/overrides applied
  2. Canonical catalogue (catalog/variants/*.json) with quarantine & incomplete-identity guards
  3. Owner-approved approximate candidates (catalog/candidates/owner-approved-approximate-2026-11-22/*.json)
  4. Extracted PUBLIC_ONLY NEXUS observations (data/inventory/nexus_public_observations.json)
  5. FIRST100 family ledger v3 + intake_digest_209_219 for family linking & P1 gap tracking

Outputs:
  - data/inventory/consolidated_vehicle_inventory.json
  - data/inventory/inventory_reconciliation_report.md
"""
from __future__ import annotations

import argparse
import copy
import datetime
import json
import math
import os
import re
import sqlite3
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import catalog_quality  # noqa: E402
import extract_rosetta_identifiers as eri  # noqa: E402

FIRST100_PATH = ROOT / "data/research/first100/first100_family_ledger_20261205_v3.json"
DIGEST_PATH = ROOT / "data/research/first100/intake_digest_209_219_20261205.json"
RETRACTED_PATH = ROOT / "data/research/RETRACTED_EVIDENCE_MANIFEST.json"
NEXUS_OBS_PATH = ROOT / "data/inventory/nexus_public_observations.json"
ROSETTA_OBS_PATH = ROOT / "data/inventory/rosetta_identifier_observations.json"
ROSETTA_DISPOSITIONS_PATH = ROOT / "data/inventory/rosetta_dispositions.json"
ROSETTA_CROSSCHECK_SAMPLE_PATH = ROOT / "data/inventory/rosetta_crosscheck_sample.json"
EURO_MANIFEST_PATH = ROOT / "data/autobahn/eu_top100_manifest.json"
CANONICAL_DIR = ROOT / "catalog/variants"
CANDIDATE_DIR = ROOT / "catalog/candidates/owner-approved-approximate-2026-11-22"
RESEARCH_DIR = ROOT / "data/research"

OUT_JSON = ROOT / "data/inventory/consolidated_vehicle_inventory.json"
OUT_DB = ROOT / "data/inventory/carautopsy.db"
OUT_REPORT = ROOT / "data/inventory/inventory_reconciliation_report.md"

MAKE_DISPLAY = {
    "vw": "Volkswagen",
    "volkswagen": "Volkswagen",
    "skoda": "Skoda",
    "škoda": "Skoda",
    "citroen": "Citroen",
    "citroën": "Citroen",
    "mercedes": "Mercedes-Benz",
    "mercedes-benz": "Mercedes-Benz",
    "cupra": "Cupra",
    "seat": "SEAT",
    "mini": "MINI",
    "mg": "MG",
    "byd": "BYD",
    "bmw": "BMW",
    "kgm": "KGM",
    "xpeng": "XPeng",
    "smart": "smart",
    "ds": "DS",
    "nio": "NIO",
    "lynk & co": "Lynk & Co",
    "alfa romeo": "Alfa Romeo",
    "leapmotor": "Leapmotor",
    "tesla": "Tesla",
}

POWERTRAIN_MAP = {
    "bev": "BEV",
    "electric": "BEV",
    "elektro": "BEV",
    "battery-electric": "BEV",
    "phev": "PHEV",
    "plug-in hybrid": "PHEV",
    "plug-in-hybrid": "PHEV",
    "hev": "HEV",
    "full hybrid": "HEV",
    "full-hybrid": "HEV",
    "vollhybrid": "HEV",
    "mhev": "MHEV",
    "mild hybrid": "MHEV",
    "mild-hybrid": "MHEV",
    "hybrid": "HEV",
    "diesel": "ICE Diesel",
    "ice_diesel": "ICE Diesel",
    "petrol": "ICE Petrol",
    "benzin": "ICE Petrol",
    "ice_petrol": "ICE Petrol",
    "ice": "ICE",
}

MODEL_ALIASES: dict[tuple[str, str], tuple[str, str]] = {
    ("citroen", "e-c3"): ("c3", "C3 / e-C3"),
    ("citroen", "e-c3-aircross"): ("c3-aircross", "C3 Aircross"),
    ("citroen", "c3"): ("c3", "C3 / e-C3"),
    ("citroen", "c4-e-c4"): ("c4", "C4 / e-C4"),
    ("citroen", "c4"): ("c4", "C4 / e-C4"),
    ("renault", "renault-5"): ("r5", "Renault 5 E-Tech"),
    ("renault", "r5"): ("r5", "Renault 5 E-Tech"),
    ("renault", "5"): ("r5", "Renault 5 E-Tech"),
    ("renault", "5-e-tech"): ("r5", "Renault 5 E-Tech"),
    ("renault", "5-e-tech-electric"): ("r5", "Renault 5 E-Tech"),
    ("renault", "renault-4"): ("r4", "Renault 4 E-Tech"),
    ("renault", "r4"): ("r4", "Renault 4 E-Tech"),
    ("renault", "4"): ("r4", "Renault 4 E-Tech"),
    ("renault", "scenic-e-tech"): ("scenic", "Scenic E-Tech"),
    ("renault", "scenic"): ("scenic", "Scenic E-Tech"),
    ("renault", "megane-e-tech"): ("megane", "Megane E-Tech"),
    ("renault", "megane"): ("megane", "Megane E-Tech"),
    ("peugeot", "e-3008"): ("3008", "3008 / E-3008"),
    ("peugeot", "3008"): ("3008", "3008 / E-3008"),
    ("peugeot", "e-208"): ("208", "208 / E-208"),
    ("peugeot", "208"): ("208", "208 / E-208"),
    ("peugeot", "e-2008"): ("2008", "2008 / E-2008"),
    ("peugeot", "2008"): ("2008", "2008 / E-2008"),
    ("peugeot", "e-5008"): ("5008", "5008 / E-5008"),
    ("peugeot", "5008"): ("5008", "5008 / E-5008"),
    ("peugeot", "e-308"): ("308", "308 / E-308"),
    ("peugeot", "308"): ("308", "308 / E-308"),
    ("peugeot", "308-308-sw-e-308"): ("308", "308 / E-308"),
    ("opel", "corsa-electric"): ("corsa", "Corsa"),
    ("opel", "mokka-electric"): ("mokka", "Mokka"),
    ("opel", "astra-electric"): ("astra", "Astra"),
    ("opel", "astra-sports-tourer"): ("astra", "Astra"),
    ("opel", "astra-astra-st"): ("astra", "Astra"),
    ("fiat", "500e"): ("500", "500 / 500e"),
    ("fiat", "500"): ("500", "500 / 500e"),
    ("fiat", "grande-panda"): ("grande-panda", "Grande Panda"),
    ("volkswagen", "id-3"): ("id-3", "ID.3"),
    ("volkswagen", "id-4"): ("id-4", "ID.4"),
    ("volkswagen", "id-5"): ("id-5", "ID.5"),
    ("volkswagen", "id-7"): ("id-7", "ID.7"),
    ("volkswagen", "id-buzz"): ("id-buzz", "ID.Buzz"),
    ("volkswagen", "golf-variant"): ("golf", "Golf"),
    ("bmw", "3er"): ("3-series", "3 Series"),
    ("bmw", "3-series"): ("3-series", "3 Series"),
    ("bmw", "5er"): ("5-series", "5 Series"),
    ("bmw", "5-series"): ("5-series", "5 Series"),
    ("bmw", "7er"): ("7-series", "7 Series"),
    ("bmw", "7-series"): ("7-series", "7 Series"),
    ("tesla", "model-3"): ("model-3", "Model 3"),
    ("tesla", "model-y"): ("model-y", "Model Y"),
    ("skoda", "enyaq-iv"): ("enyaq", "Enyaq"),
    ("skoda", "enyaq"): ("enyaq", "Enyaq"),
    ("skoda", "enyaq-coup"): ("enyaq-coupe", "Enyaq Coupe"),
    ("skoda", "enyaq-coupe"): ("enyaq-coupe", "Enyaq Coupe"),
    ("skoda", "citigoe-iv"): ("citigo-e-iv", "Citigo-e iV"),
    ("skoda", "citigo-e-iv"): ("citigo-e-iv", "Citigo-e iV"),
    ("skoda", "elroq"): ("elroq", "Elroq"),
    ("kia", "ev3"): ("ev3", "EV3"),
    ("hyundai", "instero"): ("inster", "Inster"),
}

SPEC_KEYS = (
    "electric_continuous_power_kw",
    "electric_peak_power_kw",
    "system_power_kw",
    "combustion_power_kw",
    "battery_usable_kwh",
    "battery_gross_kwh",
    "battery_unspecified_kwh",
    "wltp_consumption_kwh_100km",
    "measured_consumption_kwh_100km",
    "wltp_consumption_l_100km",
    "wltp_range_km",
    "measured_range_km",
    "at_own_weight_kg",
    "curb_weight_kg",
    "gross_vehicle_weight_kg",
)


def clean_str(val: Any) -> str | None:
    if isinstance(val, str):
        s = re.sub(r"\s+", " ", val.strip())
        return s if s else None
    return None


def norm_make(raw: Any) -> str | None:
    s = clean_str(raw)
    if not s:
        return None
    return MAKE_DISPLAY.get(s.lower(), s)


def pos_float(val: Any) -> float | None:
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        f = float(val)
        return round(f, 4) if math.isfinite(f) and f > 0 else None
    return None


def scaled(val: Any, div: float) -> float | None:
    v = pos_float(val)
    return round(v / div, 4) if v is not None else None


def norm_powertrain(raw: Any) -> str | None:
    s = clean_str(raw)
    if not s:
        return None
    low = s.lower()
    if low in POWERTRAIN_MAP:
        return POWERTRAIN_MAP[low]
    for k, v in POWERTRAIN_MAP.items():
        if k in low:
            return v
    return s


def load_manifest_aliases() -> dict[tuple[str, str], str]:
    aliases: dict[tuple[str, str], str] = {}
    if not EURO_MANIFEST_PATH.exists():
        return aliases
    manifest = json.loads(EURO_MANIFEST_PATH.read_text(encoding="utf-8"))
    for entry in manifest.get("entries", []):
        make = catalog_quality.slugify(entry.get("make", ""))
        canonical = catalog_quality.slugify(entry.get("model", ""))
        if not make or not canonical:
            continue
        aliases[(make, canonical)] = canonical
        for alias in entry.get("aliases", []):
            a_slug = catalog_quality.slugify(alias)
            if a_slug:
                aliases[(make, a_slug)] = canonical
    return aliases


def norm_model(make_display: str, raw_model: str, manifest_aliases: dict[tuple[str, str], str]) -> tuple[str, str]:
    make_slug = catalog_quality.slugify(make_display)
    m_clean = clean_str(raw_model) or "Unknown"
    if m_clean.lower().startswith(make_display.lower() + " "):
        m_clean = m_clean[len(make_display):].strip()
    # Collapse overlong variant strings placed in the model field (e.g. "Clio Evolution TCe 115...")
    prefix_rules = {
        "renault": [("clio", "Clio"), ("captur", "Captur"), ("5 e-tech", "5 E-Tech Electric"), ("4 e-tech", "4")],
        "peugeot": [("e-208", "E-208"), ("208", "208"), ("e-3008", "E-3008"), ("3008", "3008")],
        "kia": [("ev3", "EV3"), ("ev6", "EV6"), ("sportage", "Sportage"), ("niro", "Niro")],
    }
    low_m = m_clean.lower()
    for pfx, canon in prefix_rules.get(make_slug, []):
        if low_m.startswith(pfx + " ") and len(m_clean) > len(pfx) + 12:
            m_clean = canon
            break
    m_slug = catalog_quality.slugify(m_clean)
    if (make_slug, m_slug) in MODEL_ALIASES:
        return MODEL_ALIASES[(make_slug, m_slug)]
    if (make_slug, m_slug) in manifest_aliases:
        canon_slug = manifest_aliases[(make_slug, m_slug)]
        if (make_slug, canon_slug) in MODEL_ALIASES:
            return MODEL_ALIASES[(make_slug, canon_slug)]
        return canon_slug, m_clean
    return m_slug, m_clean


def is_local_only(record: dict[str, Any]) -> bool:
    scope = str(record.get("privacy_scope") or record.get("scope") or "")
    return "LOCAL_ONLY" in scope.upper()


def is_restricted(record: dict[str, Any]) -> bool:
    if record.get("restricted") is True:
        return True
    if bool((record.get("extensions") or {}).get("quarantine")):
        return True
    status = str(record.get("status") or "")
    return bool(re.search(r"retract|quarantin|held", status, flags=re.I))


def is_known_retracted_skoda(make: str | None, model: str | None, text: str) -> bool:
    if not make or not model:
        return False
    if make.lower() not in ("skoda", "škoda"):
        return False
    if not re.search(r"enyaq|elroq", model, flags=re.I):
        return False
    return bool(re.search(r"85\s*x|\bRS\b", text, flags=re.I))


def set_dotted(obj: dict[str, Any], dotted: str, value: Any) -> None:
    parts = dotted.split(".")
    cur: Any = obj
    for part in parts[:-1]:
        m = re.match(r"^([^\[]+)\[(\d+)\]$", part)
        if m:
            key, idx = m.group(1), int(m.group(2))
            if not isinstance(cur, dict) or key not in cur or not isinstance(cur[key], list):
                return
            if idx >= len(cur[key]):
                return
            cur = cur[key][idx]
        else:
            if not isinstance(cur, dict):
                return
            if part not in cur or not isinstance(cur[part], dict):
                cur[part] = {}
            cur = cur[part]
    last = parts[-1]
    m = re.match(r"^([^\[]+)\[(\d+)\]$", last)
    if m:
        key, idx = m.group(1), int(m.group(2))
        if isinstance(cur, dict) and isinstance(cur.get(key), list) and idx < len(cur[key]):
            cur[key][idx] = value
    elif isinstance(cur, dict):
        cur[last] = value


def apply_motor_atlas_corrections(batches: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    """Apply all 18 MOTOR ATLAS review_corrections overlays/overrides deterministically."""
    by_id: dict[str, dict[str, Any]] = {}
    for b_name, rows in batches.items():
        for r in rows:
            r["_batch"] = b_name
            r["_corrections_applied"] = []
            r["_evidence_flags"] = []
            rid = r.get("record_id")
            if isinstance(rid, str) and rid:
                by_id.setdefault(rid, r)

    applied_count = 0
    corr_files = sorted(RESEARCH_DIR.glob("motor_atlas_mistral_*review_corrections*.json"))
    for cf in corr_files:
        data = json.loads(cf.read_text(encoding="utf-8"))
        # Determine batch prefix from filename (e.g. b001..b015)
        bm = re.search(r"_(b\d{3})_", cf.name)
        batch_tag = bm.group(1) if bm else None
        for c in data.get("corrections", []):
            cid = c.get("correction_id", cf.name)
            targets = c.get("applies_to") or c.get("record_ids") or []
            if targets == ["all_records"] and batch_tag:
                target_rows = [r for bname, rows in batches.items() if f"_{batch_tag}_" in bname for r in rows]
            else:
                target_rows = [by_id[tid] for tid in targets if tid in by_id]

            # 1. B001 mapping_override
            if isinstance(c.get("mapping_override"), dict):
                mo = c["mapping_override"]
                if "path" in mo:
                    for r in target_rows:
                        set_dotted(r, mo["path"], mo.get("value"))
                        r["_corrections_applied"].append(cid)
                    applied_count += len(target_rows)

            # 2. B002 replacement
            if "field" in c and "replacement" in c:
                for r in target_rows:
                    set_dotted(r, c["field"], c["replacement"])
                    r["_corrections_applied"].append(cid)
                applied_count += len(target_rows)

            # 3. B003 overrides
            if isinstance(c.get("overrides"), dict):
                for r in target_rows:
                    for path_k, val in c["overrides"].items():
                        set_dotted(r, path_k, val)
                    r["_corrections_applied"].append(cid)
                applied_count += len(target_rows)

            # 4. B004..B015 overlays
            ov = c.get("overlay")
            if isinstance(ov, dict):
                for ov_name, ov_body in ov.items():
                    if ov_name == "evidence_retention_overlay" and isinstance(ov_body, dict):
                        for r in target_rows:
                            r["_evidence_flags"].append(ov_body.get("value_treated_as") or "NOT_INDEPENDENTLY_AUDITABLE")
                            r["_corrections_applied"].append(cid)
                        applied_count += len(target_rows)
                    elif ov_name in ("combustion_engine_power_overlay", "combustion_engine_overlay") and isinstance(ov_body, dict):
                        for rid, patch in ov_body.items():
                            if rid in by_id and isinstance(patch, dict):
                                pt = by_id[rid].setdefault("powertrain", {})
                                ce = pt.setdefault("combustion_engine", {})
                                if not isinstance(ce, dict):
                                    ce = {}
                                    pt["combustion_engine"] = ce
                                for fk, fv in patch.items():
                                    ce[fk] = fv
                                by_id[rid]["_corrections_applied"].append(cid)
                                applied_count += 1
                    elif ov_name == "system_power_overlay" and isinstance(ov_body, dict):
                        for rid, patch in ov_body.items():
                            if rid in by_id and isinstance(patch, dict):
                                pt = by_id[rid].setdefault("powertrain", {})
                                for fk, fv in patch.items():
                                    pt[fk] = fv
                                by_id[rid]["_corrections_applied"].append(cid)
                                applied_count += 1
                    elif ov_name == "electric_motor_power_overlay" and isinstance(ov_body, dict):
                        for rid, patch in ov_body.items():
                            if rid in by_id and isinstance(patch, dict):
                                pt = by_id[rid].setdefault("powertrain", {})
                                em = pt.setdefault("electric_motor", {})
                                if not isinstance(em, dict):
                                    em = {}
                                    pt["electric_motor"] = em
                                for fk, fv in patch.items():
                                    em[fk] = fv
                                by_id[rid]["_corrections_applied"].append(cid)
                                applied_count += 1
                    elif ov_name == "powertrain_field_overlay" and isinstance(ov_body, dict):
                        for rid, patch in ov_body.items():
                            if rid in by_id and isinstance(patch, dict):
                                pt = by_id[rid].setdefault("powertrain", {})
                                for fk, fv in patch.items():
                                    pt[fk] = fv
                                by_id[rid]["_corrections_applied"].append(cid)
                                applied_count += 1
                    elif ov_name == "combustion_fuel_overlay" and isinstance(ov_body, dict):
                        for rid, patch in ov_body.items():
                            if rid in by_id and isinstance(patch, dict):
                                for fk, fv in patch.items():
                                    set_dotted(by_id[rid], f"powertrain.{fk}" if "." in fk else f"powertrain.combustion_engine.{fk}", fv)
                                by_id[rid]["_corrections_applied"].append(cid)
                                applied_count += 1
                    elif ov_name in ("trailer_mass_swap_overlay", "mass_binding_overlay", "mass_basis_overlay") and isinstance(ov_body, dict):
                        for rid, patch in ov_body.items():
                            if rid in by_id and isinstance(patch, dict):
                                mm = by_id[rid].setdefault("mass_measurements", {})
                                for fk, fv in patch.items():
                                    mm[fk] = fv
                                by_id[rid]["_corrections_applied"].append(cid)
                                applied_count += 1
                    elif ov_name == "start_price_overlay" and isinstance(ov_body, dict):
                        for rid, patch in ov_body.items():
                            if rid in by_id and isinstance(patch, dict):
                                by_id[rid]["_evidence_flags"].append(patch.get("start_price_value_treated_as") or "NOT_INDEPENDENTLY_AUDITABLE")
                                by_id[rid]["_corrections_applied"].append(cid)
                                applied_count += 1
                    elif ov_name in ("wltp_overlay", "acceleration_overlay", "seats_overlay") and isinstance(ov_body, dict):
                        for rid, patch in ov_body.items():
                            if rid in by_id and isinstance(patch, dict):
                                by_id[rid].setdefault("_overlay_notes", {})[ov_name] = patch
                                by_id[rid]["_corrections_applied"].append(cid)
                                applied_count += 1

    return {"correction_files": len(corr_files), "applications": applied_count}


SOURCE_PRECEDENCE = {
    "Canonical catalogue": 3,
    "MOTOR ATLAS": 2,
    "NEXUS PUBLIC_ONLY": 1,
    "Approximate candidate": 0,
}


def normalize_tesla_generation(
    model_slug: str,
    gen_raw: str | None,
    variant_raw: str | None,
    model_year: int | None,
    source_id: str,
) -> tuple[str | None, str | None]:
    """Normalize Tesla generation slug & display label when explicitly evidenced (never guess blindly)."""
    g = clean_str(gen_raw)
    if g:
        gs = catalog_quality.slugify(g)
        if "pre-highland" in gs:
            gs = "pre-highland"
        elif "highland" in gs:
            gs = "highland"
        elif "pre-juniper" in gs:
            gs = "pre-juniper"
        elif "juniper" in gs:
            gs = "juniper"
        elif model_slug == "model-y" and gs == "i":
            gs = "pre-juniper"
        disp_map = {
            "highland": "Highland",
            "pre-highland": "Pre-Highland",
            "juniper": "Juniper",
            "pre-juniper": "Pre-Juniper",
            "palladium": "Palladium",
            "facelift-2016": "Facelift 2016",
            "original-2016": "Original 2016",
        }
        return gs, disp_map.get(gs, g)

    hint = f"{variant_raw or ''} {source_id}".lower()
    if model_slug == "model-3":
        if "pre-highland" in hint or "standard range plus" in hint or (model_year and model_year <= 2023):
            return "pre-highland", "Pre-Highland"
        if any(tok in hint for tok in ("highland", "prismata", "basis", "lr rwd", "lr awd", "performance")) or (model_year and model_year >= 2024):
            return "highland", "Highland"
    if model_slug == "model-y":
        if source_id.startswith("65:") or (model_year and model_year <= 2024):
            return "pre-juniper", "Pre-Juniper"
        if any(tok in hint for tok in ("juniper", "534", "609", "facelift", "ab 10/2025", "maximum range", "standard rwd", "standard (rwd)", "147:", "143:", "165:")):
            return "juniper", "Juniper"
    return None, None


def canonical_variant_key(make_slug: str, model_slug: str, variant_raw: str | None, trim_raw: str | None, pt: str | None) -> tuple[str, str]:
    """Produce a deterministic variant key and display name for merging compatible observations."""
    raw = clean_str(variant_raw) or clean_str(trim_raw) or "Standard"

    # Tesla exact identity mapping across NEXUS + canonical
    if make_slug == "tesla":
        low = raw.lower()
        if model_slug == "model-3":
            if "standard range plus" in low or "sr+" in low:
                return "standard-range-plus", "Standard Range Plus"
            if "rwd" in low and ("55" in low or "lfp" in low):
                return catalog_quality.slugify(raw), raw
            if "performance" in low:
                return "performance", "Performance"
            if ("lr" in low or "long range" in low or "maximale reichweite" in low) and "awd" in low:
                return "long-range-awd", "Long Range AWD"
            if "lr" in low or "long range" in low or "maximale reichweite" in low:
                return "long-range-rwd", "Long Range RWD"
            if any(tok in low for tok in ("basis", "sr", "standard", "rwd", "hinterradantrieb", "prismata")):
                return "standard-rwd", "Standard Range RWD"
        if model_slug == "model-y":
            if "performance" in low:
                return "performance", "Performance"
            if ("lr" in low or "long range" in low or "maximale reichweite" in low) and "awd" in low:
                return "long-range-awd", "Long Range AWD"
            if any(tok in low for tok in ("maximum range", "long range", "609", "premium rwd", "lr rwd")):
                return "long-range-rwd", "Long Range RWD (Maximum Range)"
            if "rear-wheel drive" in low or any(tok in low for tok in ("standard", "hinterradantrieb", "534", "rwd")):
                return "standard-rwd", "Standard Range RWD"
        if model_slug in ("model-s", "model-x"):
            if "dual motor" in low or "long range awd" in low or "long-range-awd" in low:
                return "dual-motor-awd", "Dual Motor AWD"
            if "plaid" in low:
                return "plaid", "Plaid"

    # Strip redundant make/model words from variant string
    cleaned = raw
    for prefix in (make_slug.replace("-", " "), model_slug.replace("-", " ")):
        cleaned = re.sub(rf"(?i)\b{re.escape(prefix)}\b", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" -–—,/")
    if not cleaned:
        cleaned = raw

    v_slug = catalog_quality.slugify(cleaned) or "standard"
    return v_slug, cleaned


def make_empty_specs() -> dict[str, Any]:
    return {k: None for k in SPEC_KEYS}


def add_observation_to_store(
    store: dict[str, dict[str, Any]],
    manifest_aliases: dict[tuple[str, str], str],
    *,
    source_kind: str,
    source_id: str,
    make_raw: Any,
    model_raw: Any,
    generation_raw: Any,
    variant_raw: Any,
    trim_raw: Any,
    model_year: int | None,
    powertrain_raw: Any,
    drivetrain_raw: Any,
    body_style_raw: Any,
    specs: dict[str, Any],
    market_obs: dict[str, Any] | None,
    quarantined: bool = False,
    quarantine_reason: str | None = None,
    retracted_continuous_power: bool = False,
    evidence_flags: list[str] | None = None,
    confidence: str = "research",
) -> None:
    make_disp = norm_make(make_raw)
    m_clean = clean_str(model_raw)
    if not make_disp or not m_clean:
        return
    make_slug = catalog_quality.slugify(make_disp)
    model_slug, model_disp = norm_model(make_disp, m_clean, manifest_aliases)
    pt = norm_powertrain(powertrain_raw)
    if not pt:
        has_elec = any(
            specs.get(k) is not None
            for k in (
                "electric_continuous_power_kw",
                "electric_peak_power_kw",
                "battery_usable_kwh",
                "battery_gross_kwh",
                "battery_unspecified_kwh",
                "wltp_consumption_kwh_100km",
                "measured_consumption_kwh_100km",
            )
        )
        has_comb = specs.get("combustion_power_kw") is not None or specs.get("wltp_consumption_l_100km") is not None
        if make_slug == "tesla" or (has_elec and not has_comb):
            pt = "BEV"
    gen = clean_str(generation_raw)
    v_key, v_disp = canonical_variant_key(make_slug, model_slug, variant_raw, trim_raw, pt)

    # F04: Never retain electric motor power on pure ICE vehicles
    if pt in ("ICE Petrol", "ICE Diesel", "ICE"):
        specs = dict(specs)
        specs["electric_continuous_power_kw"] = None
        specs["electric_peak_power_kw"] = None

    pt_key = catalog_quality.slugify(pt or "unknown")
    body_clean = clean_str(body_style_raw)
    body_slug = catalog_quality.slugify(body_clean) if body_clean else None
    dt_clean = clean_str(drivetrain_raw)
    dt_slug = catalog_quality.slugify(dt_clean) if dt_clean else None
    if dt_slug in ("all-wheel-drive", "4wd", "4x4", "allrad"):
        dt_slug = "awd"

    if make_slug == "tesla":
        gen_slug, gen_disp = normalize_tesla_generation(model_slug, gen, variant_raw, model_year, source_id)
        if gen_disp:
            gen = gen_disp
        id_parts = [make_slug, model_slug]
        if gen_slug:
            id_parts.append(gen_slug)
        id_parts.append(v_key)
        if dt_slug and dt_slug not in v_key:
            id_parts.append(dt_slug)
        if isinstance(model_year, int):
            id_parts.append(f"my{model_year}")
        id_parts.append(pt_key)
        cfg_id = ".".join(id_parts)
    else:
        # R01: Include generation, body_style, drivetrain, and model_year when known to prevent collisions
        gen_slug = catalog_quality.slugify(gen) if gen else None
        id_parts = [make_slug, model_slug]
        if gen_slug:
            id_parts.append(gen_slug)
        id_parts.append(v_key)
        if dt_slug and dt_slug not in v_key:
            id_parts.append(dt_slug)
        if body_slug and body_slug not in v_key:
            id_parts.append(body_slug)
        if isinstance(model_year, int):
            id_parts.append(f"my{model_year}")
        id_parts.append(pt_key)
        cfg_id = ".".join(id_parts)

    identity_status = "RESOLVED_CONFIGURATION" if (gen or isinstance(model_year, int)) else "UNRESOLVED_OBSERVATION"

    entry = store.setdefault(
        cfg_id,
        {
            "config_id": cfg_id,
            "identity_status": identity_status,
            "make": make_disp,
            "make_slug": make_slug,
            "model": model_disp,
            "model_slug": model_slug,
            "generation": gen,
            "variant": v_disp,
            "trim": clean_str(trim_raw),
            "model_year": model_year,
            "powertrain": pt,
            "drivetrain": clean_str(drivetrain_raw),
            "body_style": clean_str(body_style_raw),
            "specs": make_empty_specs(),
            "spec_provenance": {},
            "spec_assertions": [],
            "conflicts": [],
            "market_observations": [],
            "provenance": [],
            "source_kinds": [],
            "quarantine_notices": [],
            "evidence_flags": [],
            "confidence": confidence,
            "research_visibility": "INTERNAL_PREVIEW",
        },
    )

    if source_id not in entry["provenance"]:
        entry["provenance"].append(source_id)
    if source_kind not in entry["source_kinds"]:
        entry["source_kinds"].append(source_kind)
    if not entry["generation"] and gen:
        entry["generation"] = gen
    if not entry["model_year"] and model_year:
        entry["model_year"] = model_year
    if not entry["drivetrain"] and clean_str(drivetrain_raw):
        entry["drivetrain"] = clean_str(drivetrain_raw)
    if not entry["body_style"] and clean_str(body_style_raw):
        entry["body_style"] = clean_str(body_style_raw)
    if confidence == "canonical" and entry["confidence"] != "canonical":
        entry["confidence"] = "canonical"
    if evidence_flags:
        for fl in evidence_flags:
            if fl not in entry["evidence_flags"]:
                entry["evidence_flags"].append(fl)

    if quarantined:
        entry["quarantine_notices"].append({"source_id": source_id, "reason": quarantine_reason or "Quarantined record"})
        # Do NOT merge numerical values from a quarantined record
        return

    if retracted_continuous_power:
        entry["quarantine_notices"].append({
            "source_id": source_id,
            "reason": "Skoda Enyaq/Elroq 85x/RS continuous power retracted/withheld",
        })

    # F05: Merge specs using deterministic source precedence (Canonical > MOTOR ATLAS > NEXUS > Candidate)
    # while preserving all assertions and logging explicit conflicts.
    inc_rank = SOURCE_PRECEDENCE.get(source_kind, 0)
    spec_ranks = entry.setdefault("_spec_ranks", {})
    for sk in SPEC_KEYS:
        val = specs.get(sk)
        if val is None:
            continue
        if sk == "electric_continuous_power_kw" and retracted_continuous_power:
            continue
        assertion = {"field": sk, "value": float(val), "source_kind": source_kind, "source_id": source_id}
        if assertion not in entry["spec_assertions"]:
            entry["spec_assertions"].append(assertion)
        cur = entry["specs"].get(sk)
        if cur is None:
            entry["specs"][sk] = val
            entry["spec_provenance"][sk] = source_id
            spec_ranks[sk] = inc_rank
        elif abs(float(cur) - float(val)) > 0.05:
            cur_rank = spec_ranks.get(sk, 0)
            if inc_rank > cur_rank:
                conflict = {
                    "field": sk,
                    "kept_value": val,
                    "kept_source": source_id,
                    "conflicting_value": cur,
                    "conflicting_source": entry["spec_provenance"].get(sk),
                }
                entry["specs"][sk] = val
                entry["spec_provenance"][sk] = source_id
                spec_ranks[sk] = inc_rank
            else:
                conflict = {
                    "field": sk,
                    "kept_value": cur,
                    "kept_source": entry["spec_provenance"].get(sk),
                    "conflicting_value": val,
                    "conflicting_source": source_id,
                }
            if conflict not in entry["conflicts"]:
                entry["conflicts"].append(conflict)

    if market_obs and market_obs.get("price_value") is not None:
        sig = (market_obs.get("market"), market_obs.get("price_value"), market_obs.get("price_basis"))
        matched_mo = None
        for existing in entry["market_observations"]:
            if (existing.get("market"), existing.get("price_value"), existing.get("price_basis")) == sig:
                matched_mo = existing
                break
        src = market_obs.get("source_id")
        if matched_mo is not None:
            if src and src not in matched_mo["source_ids"]:
                matched_mo["source_ids"].append(src)
            if not matched_mo.get("price_date") and market_obs.get("price_date"):
                matched_mo["price_date"] = market_obs["price_date"]
        else:
            mo_copy = dict(market_obs)
            mo_copy["source_ids"] = [src] if src else []
            entry["market_observations"].append(mo_copy)


def compute_completeness_score(cfg: dict[str, Any]) -> int:
    """Transparent 0-100 completeness score across core vehicle dimensions."""
    s = cfg["specs"]
    score = 0
    if cfg.get("powertrain"):
        score += 10
    if any(s.get(k) is not None for k in ("electric_continuous_power_kw", "electric_peak_power_kw", "system_power_kw", "combustion_power_kw")):
        score += 25
    if any(s.get(k) is not None for k in (
        "battery_usable_kwh", "battery_gross_kwh", "battery_unspecified_kwh",
        "wltp_consumption_kwh_100km", "measured_consumption_kwh_100km", "wltp_consumption_l_100km",
    )):
        score += 25
    if s.get("wltp_range_km") is not None or s.get("measured_range_km") is not None:
        score += 15
    if s.get("at_own_weight_kg") is not None or s.get("curb_weight_kg") is not None:
        score += 15
    if cfg.get("market_observations"):
        score += 10
    return score


ROSETTA_QUALIFIER_RE = re.compile(
    r"(?:\b(?:allrad|combi|variant|kasten|iv|iii|ii|vi|vii|viii|b8|\d+kwh|\d+\s+kasten)\b|\(variant\))",
    re.I,
)
ROSETTA_STOP_TOKENS = {
    "variant", "model", "allrad", "combi", "limousine", "avant", "kasten",
    "kw", "ps", "kwh", "ab", "bis", "facelift", "generation", "control",
}


def _rosetta_tokens(text: str) -> set[str]:
    cleaned = re.sub(r"[^a-z0-9.+]+", " ", text.lower())
    out: set[str] = set()
    for tok in cleaned.split():
        if len(tok) < 2 and tok not in {"s", "x"}:
            continue
        if tok in ROSETTA_STOP_TOKENS or re.fullmatch(r"\d{2}", tok):
            continue
        out.add(tok)
    return out


def _normalize_rosetta_family(
    make_name: str | None,
    raw_model: str | None,
    manifest_aliases: dict[tuple[str, str], str],
    configs_by_family_key: dict[tuple[str, str], list[dict[str, Any]]],
) -> tuple[str, str] | None:
    if not make_name or not raw_model:
        return None
    mk_slug = catalog_quality.slugify(make_name)
    mod_slug, _ = norm_model(make_name, raw_model, manifest_aliases)
    if (mk_slug, mod_slug) in configs_by_family_key:
        return (mk_slug, mod_slug)
    stripped = re.sub(r"\s+", " ", ROSETTA_QUALIFIER_RE.sub("", raw_model)).strip()
    if stripped and stripped != raw_model:
        mod_slug2, _ = norm_model(make_name, stripped, manifest_aliases)
        if (mk_slug, mod_slug2) in configs_by_family_key:
            return (mk_slug, mod_slug2)
    return None


def _is_eligible_rosetta_link(obs: dict[str, Any]) -> bool:
    if obs.get("status") != "OBSERVED":
        return False
    raw_code = clean_str(obs.get("raw_code"))
    if not raw_code or raw_code in {"0", "0000", "0000/000"} or raw_code.startswith("0000/"):
        return False
    parts = obs.get("code_parts") or {}
    if obs.get("system") == "DE_HSN_TSN" and not clean_str(parts.get("tsn")):
        return False
    return True


def link_rosetta_identifiers(
    configs_list: list[dict[str, Any]],
    manifest_aliases: dict[tuple[str, str], str],
    *,
    public_only_export: bool = False,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Attach eligible ROSETTA identifier observations to configurations without mutating vehicle specs/counts."""
    for cfg in configs_list:
        cfg["identifiers"] = []

    if not ROSETTA_OBS_PATH.exists():
        return [], {
            "total_observations": 0,
            "eligible_for_linking": 0,
            "linked_observations": 0,
            "unmatched_observations": 0,
            "total_links": 0,
            "restricted_observations_count": 0,
            "public_export_withheld_rows": 0,
            "max_candidates_per_observation": 0,
            "ambiguous_observations_count": 0,
            "by_system": {},
            "by_status": {},
            "links_by_system": {},
            "links_by_match_status": {},
            "coverage_by_country": {},
            "coverage_by_manufacturer": {},
            "coverage_by_make_and_country": [],
        }

    payload = json.loads(ROSETTA_OBS_PATH.read_text(encoding="utf-8"))
    observations: list[dict[str, Any]] = copy.deepcopy(payload.get("identifier_observations", []))

    configs_by_family_key: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for cfg in configs_list:
        configs_by_family_key[(cfg["make_slug"], cfg["model_slug"])].append(cfg)

    obs_by_system: Counter[str] = Counter()
    obs_by_status: Counter[str] = Counter()
    links_by_system: Counter[str] = Counter()
    links_by_match_status: Counter[str] = Counter()
    country_stats: dict[str, dict[str, Any]] = {}
    make_stats: dict[str, dict[str, Any]] = {}
    make_country_stats: dict[tuple[str, str], dict[str, Any]] = {}

    eligible_count = 0
    linked_obs_count = 0
    total_links = 0
    restricted_count = 0
    max_candidates_per_observation = 0
    ambiguous_observations_count = 0

    for obs in observations:
        obs_by_system[obs["system"]] += 1
        obs_by_status[obs["status"]] += 1
        public_allowed = eri.is_public_export_allowed(obs.get("rights_status"), obs.get("source_scope"))
        obs["public_export_allowed"] = public_allowed
        if not public_allowed:
            restricted_count += 1
        obs["candidate_config_ids"] = []

        ctry = obs["country"]
        mk_label = norm_make(obs.get("make")) or "UNSPECIFIED"
        c_ent = country_stats.setdefault(ctry, {"observations": 0, "linked_observations": 0, "total_links": 0, "restricted_observations": 0, "matched_config_ids": set()})
        m_ent = make_stats.setdefault(mk_label, {"observations": 0, "linked_observations": 0, "total_links": 0, "restricted_observations": 0, "matched_config_ids": set()})
        mc_ent = make_country_stats.setdefault((mk_label, ctry), {"make": mk_label, "country": ctry, "observations": 0, "linked_observations": 0, "total_links": 0, "restricted_observations": 0, "matched_config_ids": set()})
        for ent in (c_ent, m_ent, mc_ent):
            ent["observations"] += 1
            if not public_allowed:
                ent["restricted_observations"] += 1

        if not _is_eligible_rosetta_link(obs):
            obs["identity_match_status"] = "UNMATCHED"
            continue

        eligible_count += 1
        fam_key = _normalize_rosetta_family(
            norm_make(obs.get("make")),
            clean_str(obs.get("model")),
            manifest_aliases,
            configs_by_family_key,
        )
        pool = configs_by_family_key.get(fam_key, []) if fam_key else []
        if not pool:
            obs["identity_match_status"] = "UNMATCHED"
            continue

        obs_text = " ".join(
            str(x)
            for x in (
                obs.get("model"),
                obs.get("generation"),
                obs.get("variant"),
                obs.get("drivetrain"),
                obs.get("powertrain"),
                obs.get("evidence_note"),
            )
            if x
        )
        obs_tokens = _rosetta_tokens(obs_text)
        obs_is_awd = any(k in obs_text.lower() for k in ("allrad", "awd", "4motion", "4x4", "4m", "xdrive", "quattro"))
        obs_is_rwd = "rwd" in obs_text.lower() or "heckantrieb" in obs_text.lower()
        obs_kw_m = re.search(r"\b(\d{2,3})\s*kW\b", obs_text, re.I)
        obs_kw = float(obs_kw_m.group(1)) if obs_kw_m else None

        scored: list[tuple[float, dict[str, Any]]] = []
        for cfg in pool:
            cfg_text = " ".join(
                str(x)
                for x in (
                    cfg.get("model"),
                    cfg.get("generation"),
                    cfg.get("variant"),
                    cfg.get("trim"),
                    cfg.get("drivetrain"),
                    cfg.get("powertrain"),
                )
                if x
            )
            cfg_tokens = _rosetta_tokens(cfg_text)
            score = float(len(obs_tokens & cfg_tokens))
            cfg_dt = (cfg.get("drivetrain") or "").lower()
            if obs_is_awd:
                if "awd" in cfg_dt:
                    score += 3.0
                elif cfg_dt in {"rwd", "fwd"}:
                    score -= 3.0
            if obs_is_rwd:
                if "rwd" in cfg_dt:
                    score += 2.5
                elif "awd" in cfg_dt:
                    score -= 2.5
            if obs_kw is not None:
                sp = cfg.get("specs") or {}
                powers = [
                    sp.get(k)
                    for k in ("electric_peak_power_kw", "electric_continuous_power_kw", "system_power_kw", "combustion_power_kw")
                    if sp.get(k) is not None
                ]
                if powers and min(abs(p - obs_kw) for p in powers) <= 5.0:
                    score += 4.0
            scored.append((score, cfg))

        max_score = max(s for s, _ in scored)
        matched_cfgs = [c for s, c in scored if s >= max_score - 0.5]
        matched_cfgs.sort(key=lambda c: c["config_id"])
        if len(matched_cfgs) > max_candidates_per_observation:
            max_candidates_per_observation = len(matched_cfgs)

        accepted_cfg_id = clean_str(obs.get("accepted_config_id"))
        if obs.get("identity_match_status") == "AMBIGUOUS" or len(matched_cfgs) > 1:
            link_match_status = "AMBIGUOUS"
            ambiguous_observations_count += 1
        elif (
            len(matched_cfgs) == 1
            and obs.get("peer_verification_status") == "PEER_MATCH"
            and obs.get("independent_identity_acceptance") is True
            and accepted_cfg_id == matched_cfgs[0]["config_id"]
        ):
            link_match_status = "EXACT_CONFIGURATION"
        else:
            link_match_status = "FAMILY_CANDIDATE"

        obs["identity_match_status"] = link_match_status
        obs["candidate_config_ids"] = [c["config_id"] for c in matched_cfgs]
        linked_obs_count += 1

        for ent in (c_ent, m_ent, mc_ent):
            ent["linked_observations"] += 1
            ent["total_links"] += len(matched_cfgs)
            ent["matched_config_ids"].update(obs["candidate_config_ids"])

        src_ref = obs.get("source_ref") or {}
        if not public_only_export or public_allowed:
            for cfg in matched_cfgs:
                cfg["identifiers"].append({
                    "observation_id": obs["observation_id"],
                    "country": obs["country"],
                    "system": obs["system"],
                    "raw_code": obs["raw_code"],
                    "code_parts": obs.get("code_parts") or {},
                    "match_status": link_match_status,
                    "rights_status": obs["rights_status"],
                    "public_export_allowed": public_allowed,
                    "source_id": src_ref.get("source_id"),
                    "source_url": src_ref.get("url"),
                })
        for _ in matched_cfgs:
            links_by_system[obs["system"]] += 1
            links_by_match_status[link_match_status] += 1
            total_links += 1

    for cfg in configs_list:
        cfg["identifiers"].sort(key=lambda i: (i["system"], i["raw_code"], i["observation_id"]))

    exported_observations = (
        [o for o in observations if o["public_export_allowed"]]
        if public_only_export
        else observations
    )
    exported_links = sum(len(c["identifiers"]) for c in configs_list)

    def _finalize_cov(d: dict[str, Any]) -> dict[str, Any]:
        return {
            "observations": d["observations"],
            "linked_observations": d["linked_observations"],
            "unique_configurations_linked": len(d["matched_config_ids"]),
            "total_links": d["total_links"],
            "restricted_observations": d["restricted_observations"],
        }

    coverage_by_country = {k: _finalize_cov(country_stats[k]) for k in sorted(country_stats)}
    coverage_by_make = {
        k: _finalize_cov(make_stats[k])
        for k in sorted(make_stats, key=lambda x: (-make_stats[x]["observations"], x))
    }
    coverage_by_make_and_country = [
        {"make": v["make"], "country": v["country"], **_finalize_cov(v)}
        for _, v in sorted(make_country_stats.items(), key=lambda kv: (-kv[1]["observations"], kv[0][0], kv[0][1]))
    ]

    summary = {
        "total_observations": len(observations),
        "exported_observations": len(exported_observations),
        "eligible_for_linking": eligible_count,
        "linked_observations": linked_obs_count,
        "unmatched_observations": len(observations) - linked_obs_count,
        "total_links": total_links,
        "exported_links": exported_links,
        "restricted_observations_count": restricted_count,
        "public_export_withheld_rows": len(observations) - len(exported_observations),
        "max_candidates_per_observation": max_candidates_per_observation,
        "ambiguous_observations_count": ambiguous_observations_count,
        "by_system": dict(sorted(obs_by_system.items())),
        "by_status": dict(sorted(obs_by_status.items())),
        "links_by_system": dict(sorted(links_by_system.items())),
        "links_by_match_status": dict(sorted(links_by_match_status.items())),
        "coverage_by_country": coverage_by_country,
        "coverage_by_manufacturer": coverage_by_make,
        "coverage_by_make_and_country": coverage_by_make_and_country,
    }
    return exported_observations, summary


def write_sqlite_db(db_path: Path, inventory: dict[str, Any]) -> dict[str, int]:
    """Write normalized relational SQLite database (carautopsy.db) atomically."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = db_path.with_suffix(".db.tmp")
    if tmp_path.exists():
        tmp_path.unlink()

    conn = sqlite3.connect(str(tmp_path))
    try:
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.executescript(
            """
            CREATE TABLE manufacturers (
                make_slug TEXT PRIMARY KEY,
                display_name TEXT NOT NULL
            );
            CREATE TABLE models (
                model_id TEXT PRIMARY KEY,
                make_slug TEXT NOT NULL REFERENCES manufacturers(make_slug),
                model_slug TEXT NOT NULL,
                display_name TEXT NOT NULL
            );
            CREATE TABLE configurations (
                config_id TEXT PRIMARY KEY,
                model_id TEXT NOT NULL REFERENCES models(model_id),
                make TEXT NOT NULL,
                model TEXT NOT NULL,
                generation TEXT,
                variant TEXT NOT NULL,
                trim TEXT,
                model_year INTEGER,
                powertrain TEXT,
                drivetrain TEXT,
                body_style TEXT,
                electric_continuous_power_kw REAL,
                electric_peak_power_kw REAL,
                system_power_kw REAL,
                combustion_power_kw REAL,
                battery_usable_kwh REAL,
                battery_gross_kwh REAL,
                battery_unspecified_kwh REAL,
                wltp_consumption_kwh_100km REAL,
                measured_consumption_kwh_100km REAL,
                wltp_consumption_l_100km REAL,
                wltp_range_km REAL,
                measured_range_km REAL,
                at_own_weight_kg REAL,
                curb_weight_kg REAL,
                gross_vehicle_weight_kg REAL,
                completeness_score INTEGER NOT NULL,
                source_count INTEGER NOT NULL,
                conflict_count INTEGER NOT NULL,
                quarantine_count INTEGER NOT NULL,
                confidence TEXT NOT NULL,
                identity_status TEXT NOT NULL
            );
            CREATE TABLE spec_assertions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                config_id TEXT NOT NULL REFERENCES configurations(config_id),
                field_name TEXT NOT NULL,
                value_num REAL NOT NULL,
                source_kind TEXT NOT NULL,
                source_id TEXT NOT NULL
            );
            CREATE TABLE market_observations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                config_id TEXT NOT NULL REFERENCES configurations(config_id),
                market TEXT NOT NULL,
                price_value REAL NOT NULL,
                currency TEXT NOT NULL,
                price_basis TEXT,
                price_date TEXT,
                vat_status TEXT,
                source_ids_json TEXT NOT NULL
            );
            CREATE TABLE conflicts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                config_id TEXT NOT NULL REFERENCES configurations(config_id),
                field_name TEXT NOT NULL,
                kept_value REAL,
                kept_source TEXT,
                conflicting_value REAL,
                conflicting_source TEXT
            );
            CREATE TABLE quarantine_notices (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                config_id TEXT NOT NULL REFERENCES configurations(config_id),
                source_id TEXT NOT NULL,
                reason TEXT NOT NULL
            );
            CREATE TABLE family_gaps (
                canonical_family TEXT PRIMARY KEY,
                make TEXT NOT NULL,
                target_rank INTEGER,
                ledger_status TEXT,
                source_count INTEGER NOT NULL,
                missing_mandatory_fields_json TEXT NOT NULL
            );
            CREATE TABLE identifier_observations (
                observation_id TEXT PRIMARY KEY,
                source_issue INTEGER,
                country TEXT NOT NULL,
                system TEXT NOT NULL,
                raw_code TEXT,
                code_parts_json TEXT NOT NULL,
                status TEXT NOT NULL,
                make TEXT,
                model TEXT,
                generation TEXT,
                variant TEXT,
                model_year INTEGER,
                drivetrain TEXT,
                powertrain TEXT,
                source_id TEXT,
                source_url TEXT,
                document_date TEXT,
                source_pointer TEXT,
                source_scope TEXT NOT NULL,
                rights_status TEXT,
                public_export_allowed INTEGER NOT NULL,
                identity_match_status TEXT NOT NULL,
                evidence_note TEXT
            );
            CREATE TABLE configuration_identifier_links (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                config_id TEXT NOT NULL REFERENCES configurations(config_id),
                observation_id TEXT NOT NULL REFERENCES identifier_observations(observation_id),
                system TEXT NOT NULL,
                raw_code TEXT NOT NULL,
                match_status TEXT NOT NULL,
                rights_status TEXT,
                public_export_allowed INTEGER NOT NULL,
                UNIQUE(config_id, observation_id)
            );
            CREATE TABLE ingestion_runs (
                run_id TEXT PRIMARY KEY,
                generated_at TEXT NOT NULL,
                summary_json TEXT NOT NULL
            );
            CREATE INDEX idx_cfg_make ON configurations(make);
            CREATE INDEX idx_cfg_model ON configurations(model_id);
            CREATE INDEX idx_cfg_score ON configurations(completeness_score DESC);
            CREATE INDEX idx_mo_config ON market_observations(config_id);
            CREATE INDEX idx_sa_config ON spec_assertions(config_id);
            CREATE INDEX idx_id_obs_system ON identifier_observations(system);
            CREATE INDEX idx_id_obs_code ON identifier_observations(raw_code);
            CREATE INDEX idx_id_links_config ON configuration_identifier_links(config_id);
            CREATE INDEX idx_id_links_obs ON configuration_identifier_links(observation_id);
            """
        )

        seen_makes: set[str] = set()
        seen_models: set[str] = set()
        counts = Counter()

        for cfg in inventory["configurations"]:
            mk_slug = cfg["make_slug"]
            mod_id = f"{mk_slug}.{cfg['model_slug']}"
            if mk_slug not in seen_makes:
                conn.execute("INSERT INTO manufacturers (make_slug, display_name) VALUES (?, ?)", (mk_slug, cfg["make"]))
                seen_makes.add(mk_slug)
                counts["manufacturers"] += 1
            if mod_id not in seen_models:
                conn.execute(
                    "INSERT INTO models (model_id, make_slug, model_slug, display_name) VALUES (?, ?, ?, ?)",
                    (mod_id, mk_slug, cfg["model_slug"], cfg["model"]),
                )
                seen_models.add(mod_id)
                counts["models"] += 1

            s = cfg["specs"]
            conn.execute(
                """
                INSERT INTO configurations (
                    config_id, model_id, make, model, generation, variant, trim, model_year,
                    powertrain, drivetrain, body_style,
                    electric_continuous_power_kw, electric_peak_power_kw, system_power_kw, combustion_power_kw,
                    battery_usable_kwh, battery_gross_kwh, battery_unspecified_kwh,
                    wltp_consumption_kwh_100km, measured_consumption_kwh_100km, wltp_consumption_l_100km,
                    wltp_range_km, measured_range_km, at_own_weight_kg, curb_weight_kg, gross_vehicle_weight_kg,
                    completeness_score, source_count, conflict_count, quarantine_count, confidence, identity_status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    cfg["config_id"], mod_id, cfg["make"], cfg["model"], cfg.get("generation"),
                    cfg["variant"], cfg.get("trim"), cfg.get("model_year"),
                    cfg.get("powertrain"), cfg.get("drivetrain"), cfg.get("body_style"),
                    s["electric_continuous_power_kw"], s["electric_peak_power_kw"], s["system_power_kw"], s["combustion_power_kw"],
                    s["battery_usable_kwh"], s["battery_gross_kwh"], s["battery_unspecified_kwh"],
                    s["wltp_consumption_kwh_100km"], s["measured_consumption_kwh_100km"], s["wltp_consumption_l_100km"],
                    s["wltp_range_km"], s["measured_range_km"], s["at_own_weight_kg"], s["curb_weight_kg"], s["gross_vehicle_weight_kg"],
                    cfg["completeness_score"], len(cfg["provenance"]), len(cfg["conflicts"]), len(cfg["quarantine_notices"]),
                    cfg["confidence"], cfg.get("identity_status", "UNRESOLVED_OBSERVATION"),
                ),
            )
            counts["configurations"] += 1

            for sa in cfg.get("spec_assertions", []):
                conn.execute(
                    "INSERT INTO spec_assertions (config_id, field_name, value_num, source_kind, source_id) VALUES (?, ?, ?, ?, ?)",
                    (cfg["config_id"], sa["field"], sa["value"], sa["source_kind"], sa["source_id"]),
                )
                counts["spec_assertions"] += 1

            for mo in cfg.get("market_observations", []):
                conn.execute(
                    "INSERT INTO market_observations (config_id, market, price_value, currency, price_basis, price_date, vat_status, source_ids_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        cfg["config_id"], mo.get("market") or "EU", mo["price_value"], mo.get("currency") or "EUR",
                        mo.get("price_basis"), mo.get("price_date"), mo.get("vat_status"),
                        json.dumps(mo.get("source_ids") or ([mo["source_id"]] if mo.get("source_id") else []), ensure_ascii=False),
                    ),
                )
                counts["market_observations"] += 1

            for cf in cfg.get("conflicts", []):
                conn.execute(
                    "INSERT INTO conflicts (config_id, field_name, kept_value, kept_source, conflicting_value, conflicting_source) VALUES (?, ?, ?, ?, ?, ?)",
                    (cfg["config_id"], cf["field"], cf.get("kept_value"), cf.get("kept_source"), cf.get("conflicting_value"), cf.get("conflicting_source")),
                )
                counts["conflicts"] += 1

            for qn in cfg.get("quarantine_notices", []):
                conn.execute(
                    "INSERT INTO quarantine_notices (config_id, source_id, reason) VALUES (?, ?, ?)",
                    (cfg["config_id"], qn["source_id"], qn["reason"]),
                )
                counts["quarantine_notices"] += 1

        for fg in inventory["family_gaps"]:
            conn.execute(
                "INSERT INTO family_gaps (canonical_family, make, target_rank, ledger_status, source_count, missing_mandatory_fields_json) VALUES (?, ?, ?, ?, ?, ?)",
                (
                    fg["canonical_family"], fg["make"], fg.get("target_rank"), fg.get("ledger_status"),
                    fg.get("source_count") or 0, json.dumps(fg.get("missing_mandatory_fields") or [], ensure_ascii=False),
                ),
            )
            counts["family_gaps"] += 1

        for id_obs in inventory.get("identifier_observations", []):
            src_ref = id_obs.get("source_ref") or {}
            conn.execute(
                """
                INSERT INTO identifier_observations (
                    observation_id, source_issue, country, system, raw_code, code_parts_json,
                    status, make, model, generation, variant, model_year, drivetrain, powertrain,
                    source_id, source_url, document_date, source_pointer, source_scope,
                    rights_status, public_export_allowed, identity_match_status, evidence_note
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    id_obs["observation_id"], id_obs.get("source_issue"), id_obs["country"], id_obs["system"],
                    id_obs.get("raw_code"), json.dumps(id_obs.get("code_parts") or {}, ensure_ascii=False),
                    id_obs["status"], id_obs.get("make"), id_obs.get("model"), id_obs.get("generation"),
                    id_obs.get("variant"), id_obs.get("model_year"), id_obs.get("drivetrain"), id_obs.get("powertrain"),
                    src_ref.get("source_id"), src_ref.get("url"), src_ref.get("document_date"), src_ref.get("pointer"),
                    id_obs["source_scope"], id_obs["rights_status"],
                    1 if id_obs.get("public_export_allowed", False) else 0,
                    id_obs["identity_match_status"],
                    id_obs.get("evidence_note"),
                ),
            )
            counts["identifier_observations"] += 1

        for cfg in inventory["configurations"]:
            for ident in cfg.get("identifiers", []):
                conn.execute(
                    """
                    INSERT INTO configuration_identifier_links (
                        config_id, observation_id, system, raw_code, match_status, rights_status, public_export_allowed
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        cfg["config_id"], ident["observation_id"], ident["system"],
                        ident["raw_code"], ident["match_status"], ident["rights_status"],
                        1 if ident.get("public_export_allowed", False) else 0,
                    ),
                )
                counts["configuration_identifier_links"] += 1

        run_id = datetime.datetime.now(datetime.timezone.utc).strftime("run-%Y%m%dT%H%M%SZ")
        conn.execute(
            "INSERT INTO ingestion_runs (run_id, generated_at, summary_json) VALUES (?, ?, ?)",
            (run_id, inventory["generated_at"], json.dumps(inventory["summary"], ensure_ascii=False)),
        )
        counts["ingestion_runs"] += 1
        conn.commit()
    finally:
        conn.close()

    if db_path.exists():
        db_path.unlink()
    tmp_path.replace(db_path)
    return dict(counts)




def build_inventory(public_only: bool | None = None) -> tuple[dict[str, Any], str]:
    if public_only is None:
        public_only = os.environ.get("CARAUTOPSY_SCOPE", "").upper() == "PUBLIC_ONLY"
    manifest_aliases = load_manifest_aliases()
    retracted = json.loads(RETRACTED_PATH.read_text(encoding="utf-8"))
    blocked_issues = set()
    for grp in ("retracted", "held"):
        for item in retracted.get(grp, []):
            blocked_issues.update(item.get("nexus_issues", []))

    store: dict[str, dict[str, Any]] = {}
    raw_counts = Counter()

    # 1. MOTOR ATLAS (15 batches + 18 review_corrections)
    atlas_files = sorted(
        f for f in RESEARCH_DIR.iterdir()
        if re.match(r"^motor_atlas_mistral_b\d{3}_2026120[34]\.json$", f.name)
    )
    batches = {f.name: json.loads(f.read_text(encoding="utf-8")) for f in atlas_files}
    corr_stats = apply_motor_atlas_corrections(batches)

    for bname, rows in batches.items():
        for idx, rec in enumerate(rows):
            if is_local_only(rec) or is_restricted(rec):
                raw_counts["atlas_skipped_restricted"] += 1
                continue
            ident = rec.get("identity") or {}
            pt = rec.get("powertrain") or {}
            wltp = rec.get("wltp") or {}
            mm = rec.get("mass_measurements") or {}
            pr = rec.get("pricing") or {}
            make = clean_str(ident.get("make"))
            model = clean_str(ident.get("model"))
            if not make or not model:
                continue
            raw_counts["atlas_ingested"] += 1

            ce = pt.get("combustion_engine") if isinstance(pt.get("combustion_engine"), dict) else {}
            em = pt.get("electric_motor") if isinstance(pt.get("electric_motor"), dict) else {}
            variant_label = " ".join(p for p in (clean_str(ident.get("trim")), clean_str(ident.get("powertrain_name"))) if p) or clean_str(ident.get("powertrain_name"))
            retract_skoda = is_known_retracted_skoda(make, model, f"{variant_label or ''} {ident.get('variant') or ''}")

            specs = {
                "electric_continuous_power_kw": pos_float(em.get("power_30min_kW")),
                "electric_peak_power_kw": pos_float(em.get("peak_power_kW") or em.get("peak_power_kw") or em.get("power_kW")),
                "system_power_kw": pos_float(pt.get("system_power_kW")),
                "combustion_power_kw": pos_float(ce.get("power_kW")),
                "battery_usable_kwh": pos_float(pt.get("battery_usable_kwh")),
                "battery_gross_kwh": pos_float(pt.get("battery_gross_kwh")),
                "battery_unspecified_kwh": pos_float(pt.get("battery_kWh")),
                "wltp_consumption_kwh_100km": pos_float(wltp.get("consumption_combined_kwh_100km")),
                "measured_consumption_kwh_100km": None,
                "wltp_consumption_l_100km": pos_float(wltp.get("consumption_combined_l_100km")),
                "wltp_range_km": pos_float(wltp.get("range_km")),
                "measured_range_km": None,
                "at_own_weight_kg": pos_float(mm.get("own_weight_kg")) if mm.get("own_weight_kg") else None,
                "curb_weight_kg": pos_float(mm.get("curb_weight_kg")),
                "gross_vehicle_weight_kg": pos_float(mm.get("gross_vehicle_weight_kg")),
            }
            price_val = pos_float(pr.get("value_eur"))
            market_obs = {
                "market": clean_str(ident.get("market")) or "EU",
                "price_value": price_val,
                "currency": clean_str(pr.get("currency")) or "EUR",
                "price_basis": clean_str(pr.get("price_type")) or "observed",
                "price_date": clean_str(pr.get("price_date")),
                "vat_status": clean_str(pr.get("vat_status")),
                "source_id": f"atlas:{rec.get('record_id') or idx}",
            } if price_val is not None else None

            add_observation_to_store(
                store,
                manifest_aliases,
                source_kind="MOTOR ATLAS",
                source_id=f"atlas:{bname}:{rec.get('record_id') or idx}",
                make_raw=make,
                model_raw=model,
                generation_raw=ident.get("generation"),
                variant_raw=variant_label,
                trim_raw=ident.get("trim"),
                model_year=ident.get("model_year") if isinstance(ident.get("model_year"), int) else None,
                powertrain_raw=pt.get("fuel") or ident.get("powertrain_name"),
                drivetrain_raw=pt.get("drivetrain"),
                body_style_raw=ident.get("body_style"),
                specs=specs,
                market_obs=market_obs,
                retracted_continuous_power=retract_skoda,
                evidence_flags=rec.get("_evidence_flags"),
                confidence="research",
            )

    # 2. Canonical catalogue
    incomplete_canonical = []
    for cf in sorted(CANONICAL_DIR.glob("*.json")):
        rec = json.loads(cf.read_text(encoding="utf-8"))
        if is_local_only(rec):
            raw_counts["canonical_skipped_local"] += 1
            continue
        ident = rec.get("identity") or {}
        make = clean_str(ident.get("make"))
        model = clean_str(ident.get("model"))
        if not make or not model:
            raw_counts["canonical_incomplete_identity"] += 1
            incomplete_canonical.append(cf.name)
            continue
        raw_counts["canonical_ingested"] += 1
        quarantined = is_restricted(rec)
        q_reason = clean_str((rec.get("extensions") or {}).get("quarantine", {}).get("reason")) if isinstance((rec.get("extensions") or {}).get("quarantine"), dict) else ("Quarantined canonical record" if quarantined else None)
        p = rec.get("performance") or {}
        e = rec.get("energy") or {}
        d = rec.get("dimensions") or {}
        offer = rec["offers"][0] if isinstance(rec.get("offers"), list) and rec["offers"] else {}
        retract_skoda = is_known_retracted_skoda(make, model, f"{ident.get('variant_name') or ''} {ident.get('trim') or ''}")
        specs = {
            "electric_continuous_power_kw": scaled(p.get("electric_motor_continuous_power_w"), 1000),
            "electric_peak_power_kw": scaled(p.get("electric_motor_peak_power_w") or p.get("power_w"), 1000),
            "system_power_kw": None,
            "combustion_power_kw": scaled(p.get("combustion_engine_power_w"), 1000),
            "battery_usable_kwh": scaled(e.get("battery_usable_wh"), 1000),
            "battery_gross_kwh": scaled(e.get("battery_gross_wh"), 1000),
            "battery_unspecified_kwh": None,
            "wltp_consumption_kwh_100km": scaled((e.get("consumption_wh_km") or {}).get("wltp_combined") if isinstance(e.get("consumption_wh_km"), dict) else None, 10),
            "measured_consumption_kwh_100km": scaled((e.get("consumption_wh_km") or {}).get("real_world") if isinstance(e.get("consumption_wh_km"), dict) else None, 10),
            "wltp_consumption_l_100km": None,
            "wltp_range_km": scaled((e.get("range_m") or {}).get("wltp") if isinstance(e.get("range_m"), dict) else None, 1000),
            "measured_range_km": scaled((e.get("range_m") or {}).get("real_world") if isinstance(e.get("range_m"), dict) else None, 1000),
            "at_own_weight_kg": pos_float(d.get("own_weight_kg")),
            "curb_weight_kg": pos_float(d.get("curb_mass_kg")),
            "gross_vehicle_weight_kg": pos_float(d.get("max_permissible_mass_kg")),
        }
        # F03: FIRST100 (#205/#206) discipline prohibits transferring 16.4 kWh/100 km to Model Y Standard RWD
        if cf.name == "tesla.model-y.hinterradantrieb.rwd.json" and specs["measured_consumption_kwh_100km"] == 16.4:
            specs["measured_consumption_kwh_100km"] = None
        price_val = scaled(offer.get("list_price_minor"), 100)
        market_obs = {
            "market": clean_str(offer.get("market") or offer.get("country")) or "EU",
            "price_value": price_val,
            "currency": clean_str(offer.get("currency")) or "EUR",
            "price_basis": "canonical_list_price",
            "price_date": clean_str(offer.get("price_date") or offer.get("price_as_of")),
            "source_id": f"catalog:{cf.name}",
        } if (price_val is not None and not quarantined) else None

        add_observation_to_store(
            store,
            manifest_aliases,
            source_kind="Canonical catalogue",
            source_id=f"catalog:{cf.name}",
            make_raw=make,
            model_raw=model,
            generation_raw=ident.get("generation"),
            variant_raw=ident.get("variant_name") or ident.get("variant"),
            trim_raw=ident.get("trim"),
            model_year=ident.get("model_year_from") if isinstance(ident.get("model_year_from"), int) else None,
            powertrain_raw=ident.get("powertrain"),
            drivetrain_raw=ident.get("drivetrain"),
            body_style_raw=ident.get("body_style"),
            specs=specs,
            market_obs=market_obs,
            quarantined=quarantined,
            quarantine_reason=q_reason,
            retracted_continuous_power=retract_skoda,
            confidence="canonical",
        )

    # 3. Approximate candidates
    if CANDIDATE_DIR.exists():
        for pf in sorted(CANDIDATE_DIR.glob("*.json")):
            if not re.match(r"^\d{3}-", pf.name):
                continue
            rec = json.loads(pf.read_text(encoding="utf-8"))
            if is_local_only(rec) or is_restricted(rec):
                continue
            if (rec.get("approval") or {}).get("owner_approved_for_approximate_catalog_preparation_only") is not True:
                continue
            ident = rec.get("identity") or {}
            raw = rec.get("raw_staging_record") or {}
            pr = rec.get("price") or {}
            make = clean_str(ident.get("make"))
            model = clean_str(ident.get("model"))
            if not make or not model:
                continue
            raw_counts["candidates_ingested"] += 1
            specs = make_empty_specs()
            specs["wltp_range_km"] = pos_float(raw.get("wltp_range_km"))
            specs["battery_usable_kwh"] = pos_float(raw.get("battery_capacity_usable_kwh"))
            specs["battery_gross_kwh"] = pos_float(raw.get("battery_capacity_gross_kwh"))
            price_val = pos_float(pr.get("price_value"))
            market_obs = {
                "market": clean_str(raw.get("market")) or "EU",
                "price_value": price_val,
                "currency": clean_str(pr.get("currency")) or "EUR",
                "price_basis": clean_str(pr.get("price_basis")) or "indicative",
                "price_date": clean_str(pr.get("price_source_date")),
                "source_id": f"candidate:{pf.name}",
            } if price_val is not None else None
            add_observation_to_store(
                store,
                manifest_aliases,
                source_kind="Approximate candidate",
                source_id=f"candidate:{pf.name}",
                make_raw=make,
                model_raw=model,
                generation_raw=ident.get("generation"),
                variant_raw=ident.get("variant"),
                trim_raw=None,
                model_year=ident.get("model_year") if isinstance(ident.get("model_year"), int) else None,
                powertrain_raw=ident.get("powertrain"),
                drivetrain_raw=ident.get("drivetrain"),
                body_style_raw=None,
                specs=specs,
                market_obs=market_obs,
                confidence="approximate_candidate",
            )

    # 4. Extracted PUBLIC_ONLY NEXUS observations (fail closed on non-PUBLIC_ONLY)
    nexus_payload = json.loads(NEXUS_OBS_PATH.read_text(encoding="utf-8"))
    nexus_scope = nexus_payload.get("scope")
    if nexus_scope != "PUBLIC_ONLY" or nexus_payload.get("owner_authorized_issues"):
        raise ValueError(f"Refusing non-PUBLIC_ONLY NEXUS payload (scope={nexus_scope})")
    for obs in nexus_payload.get("observations", []):
        if obs.get("source_issue") in blocked_issues:
            raw_counts["nexus_blocked_skipped"] += 1
            continue
        raw_counts["nexus_ingested"] += 1
        retract_skoda = is_known_retracted_skoda(obs.get("make"), obs.get("model"), f"{obs.get('variant') or ''} {obs.get('trim') or ''}")
        specs = make_empty_specs()
        for k, v in (obs.get("specs") or {}).items():
            if k in specs:
                specs[k] = pos_float(v)
        add_observation_to_store(
            store,
            manifest_aliases,
            source_kind="NEXUS PUBLIC_ONLY",
            source_id=obs["obs_id"],
            make_raw=obs.get("make"),
            model_raw=obs.get("model"),
            generation_raw=obs.get("generation"),
            variant_raw=obs.get("variant"),
            trim_raw=obs.get("trim"),
            model_year=obs.get("model_year"),
            powertrain_raw=obs.get("powertrain"),
            drivetrain_raw=obs.get("drivetrain"),
            body_style_raw=obs.get("body_style"),
            specs=specs,
            market_obs=obs.get("market_observation"),
            retracted_continuous_power=retract_skoda,
            confidence="nexus_research",
        )

    # 5. Map FIRST100 families & identify P1 gaps (0 concrete configurations)
    f100 = json.loads(FIRST100_PATH.read_text(encoding="utf-8"))
    digest = json.loads(DIGEST_PATH.read_text(encoding="utf-8"))
    configs_by_family_key = defaultdict(list)
    for cfg in store.values():
        configs_by_family_key[(cfg["make_slug"], cfg["model_slug"])].append(cfg["config_id"])

    family_gaps: list[dict[str, Any]] = []
    covered_families = 0
    seen_family_names = set()
    for fam in f100.get("families", []):
        cfam = clean_str(fam.get("canonical_family"))
        if not cfam or cfam in seen_family_names:
            continue
        seen_family_names.add(cfam)
        parts = cfam.split(" ", 1)
        f_make = norm_make(parts[0]) if parts else None
        if cfam.startswith("Lynk & Co "):
            f_make, f_mod = "Lynk & Co", cfam[len("Lynk & Co "):]
        elif cfam.startswith("Alfa Romeo "):
            f_make, f_mod = "Alfa Romeo", cfam[len("Alfa Romeo "):]
        else:
            f_mod = parts[1] if len(parts) > 1 else cfam
        if not f_make:
            continue
        m_slug = catalog_quality.slugify(f_make)
        mod_slug, _ = norm_model(f_make, f_mod, manifest_aliases)
        matched = configs_by_family_key.get((m_slug, mod_slug), [])
        if matched:
            covered_families += 1
        else:
            family_gaps.append({
                "canonical_family": cfam,
                "make": f_make,
                "target_rank": fam.get("target_rank"),
                "ledger_status": fam.get("status"),
                "missing_mandatory_fields": fam.get("missing_mandatory_fields", []),
                "source_count": fam.get("source_count", 0),
            })

    configs_list = list(store.values())
    for cfg in configs_list:
        cfg.pop("_spec_ranks", None)
        cfg["completeness_score"] = compute_completeness_score(cfg)
    configs_list.sort(key=lambda c: (c["make"], c["model"], -c["completeness_score"], c["variant"], c["config_id"]))
    public_only_export = bool(public_only or nexus_scope == "PUBLIC_ONLY")
    rosetta_observations, rosetta_summary = link_rosetta_identifiers(
        configs_list,
        manifest_aliases,
        public_only_export=public_only_export,
    )
    by_make = Counter(c["make"] for c in configs_list)
    configs_with_price = sum(1 for c in configs_list if c["market_observations"])
    configs_with_battery = sum(1 for c in configs_list if any(c["specs"][k] is not None for k in ("battery_usable_kwh", "battery_gross_kwh", "battery_unspecified_kwh")))
    configs_with_power = sum(1 for c in configs_list if any(c["specs"][k] is not None for k in ("electric_continuous_power_kw", "electric_peak_power_kw", "system_power_kw", "combustion_power_kw")))
    configs_with_at_weight = sum(1 for c in configs_list if c["specs"]["at_own_weight_kg"] is not None)
    configs_with_conflicts = sum(1 for c in configs_list if c["conflicts"])
    configs_quarantined = sum(1 for c in configs_list if c["quarantine_notices"])
    avg_completeness = round(sum(c["completeness_score"] for c in configs_list) / len(configs_list), 1) if configs_list else 0.0

    inventory = {
        "schema_version": 2,
        "generated_at": "2026-12-07",
        "scope": "RESEARCH_CONSOLIDATED_OWNER_INTERNAL" if nexus_scope == "OWNER_INTERNAL_ALL_SCOPES" else "RESEARCH_CONSOLIDATED_INTERNAL_PREVIEW",
        "nexus_scope": nexus_scope,
        "safeguards": {
            "local_only_excluded": nexus_scope == "PUBLIC_ONLY",
            "s024_blocked_issues_excluded": sorted(blocked_issues),
            "null_to_zero_coercion": False,
            "quarantined_specs_withheld": True,
        },
        "summary": {
            "raw_sources_ingested": dict(raw_counts),
            "nexus_eligible_issues": nexus_payload["eligible_issues_count"],
            "nexus_contributing_issues": nexus_payload.get("issues_contributing_observations"),
            "motor_atlas_batches": len(atlas_files),
            "motor_atlas_correction_files": corr_stats["correction_files"],
            "motor_atlas_correction_applications": corr_stats["applications"],
            "unique_configurations": len(configs_list),
            "distinct_manufacturers": len(by_make),
            "configs_with_price": configs_with_price,
            "configs_with_battery": configs_with_battery,
            "configs_with_power": configs_with_power,
            "configs_with_at_own_weight": configs_with_at_weight,
            "configs_with_conflicts": configs_with_conflicts,
            "configs_with_quarantine_notices": configs_quarantined,
            "average_completeness_score": avg_completeness,
            "first100_families_total": len(seen_family_names),
            "first100_families_with_configs": covered_families,
            "first100_families_without_configs": len(family_gaps),
            "rosetta_identifiers": rosetta_summary,
            "by_make": dict(sorted(by_make.items(), key=lambda x: (-x[1], x[0]))),
        },
        "configurations": configs_list,
        "identifier_observations": rosetta_observations,
        "family_gaps": sorted(family_gaps, key=lambda g: (g["target_rank"] if isinstance(g["target_rank"], int) else 9999, g["canonical_family"])),
    }

    db_counts = write_sqlite_db(OUT_DB, inventory)
    inventory["summary"]["sqlite_table_counts"] = db_counts

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(inventory, indent=2, ensure_ascii=False), encoding="utf-8")

    # Build Markdown reconciliation report
    tesla_cfgs = [c for c in configs_list if c["make"] == "Tesla"]
    lines = [
        "# CarAutopsy Vehicle Inventory Reconciliation Report",
        "",
        "Generated: `2026-12-07` · Scope: consolidated research + canonical preview (no fabricated fields, S024/D-02/LOCAL_ONLY safeguards enforced)",
        "",
        "## 1. Before vs. After Consolidation",
        "",
        "| Metric | Count |",
        "|---|---:|",
        f"| MOTOR ATLAS raw observations ingested | {raw_counts['atlas_ingested']} |",
        f"| MOTOR ATLAS review correction applications (across {corr_stats['correction_files']} files) | {corr_stats['applications']} |",
        f"| Canonical catalogue records ingested (excl. {raw_counts['canonical_incomplete_identity']} incomplete identity) | {raw_counts['canonical_ingested']} |",
        f"| Owner-approved approximate candidates ingested | {raw_counts['candidates_ingested']} |",
        f"| Eligible NEXUS observations ingested ({nexus_scope}; {nexus_payload.get('issues_contributing_observations', '?')} contributing / {nexus_payload['eligible_issues_count']} eligible issues) | {raw_counts['nexus_ingested']} |",
        f"| **Unique consolidated vehicle configurations** | **{len(configs_list)}** |",
        f"| Distinct manufacturers | {len(by_make)} |",
        f"| Configurations with market price observation(s) | {configs_with_price} |",
        f"| Configurations with power data | {configs_with_power} |",
        f"| Configurations with battery data | {configs_with_battery} |",
        f"| Configurations with AT statutory Eigengewicht | {configs_with_at_weight} |",
        f"| Configurations with cross-source field conflicts flagged | {configs_with_conflicts} |",
        f"| Configurations carrying quarantine/retraction notices | {configs_quarantined} |",
        f"| Average configuration completeness score | {avg_completeness} / 100 |",
        f"| SQLite database (`data/inventory/carautopsy.db`) | {db_counts['configurations']} configs · {db_counts['spec_assertions']} assertions · {db_counts['market_observations']} prices |",
        "",
        "## 2. Safeguards Preserved",
        "",
        f"- **S024 retracted/held issues excluded:** `{sorted(blocked_issues)}`",
        "- **`LOCAL_ONLY` material:** " + ("excluded from ingestion." if nexus_scope == "PUBLIC_ONLY" else "included locally under `OWNER_INTERNAL_ALL_SCOPES` (do not publish externally)."),
        "- **Incomplete canonical identities excluded:** " + (", ".join(f"`{x}`" for x in incomplete_canonical) or "none"),
        "- **D-02 Tesla Model 3 quarantine (`tesla.model-3.highland.rwd-60.json`):** numerical values withheld; clean values sourced from NEXUS `#136`, `#142`, `#165`, `#169`.",
        "- **Skoda Enyaq / Elroq 85x & RS continuous power:** retracted/withheld across all sources.",
        "",
        "## 3. Tesla Consolidation Breakdown",
        "",
        f"Total consolidated Tesla configurations: **{len(tesla_cfgs)}**",
        "",
        "| Config ID | Model | Variant | Battery (Usable / Gross) | Power (30m Cont / Peak) | AT Eigengewicht | Markets / Prices | Sources |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for tc in tesla_cfgs:
        sp = tc["specs"]
        bat = f"{sp['battery_usable_kwh'] or '—'} / {sp['battery_gross_kwh'] or '—'} kWh"
        pwr = f"{sp['electric_continuous_power_kw'] or '—'} / {sp['electric_peak_power_kw'] or '—'} kW"
        wt = f"{sp['at_own_weight_kg']} kg" if sp["at_own_weight_kg"] else "—"
        prs = ", ".join(f"{m['market']} €{m['price_value']:,.0f}" for m in tc["market_observations"]) or "—"
        lines.append(f"| `{tc['config_id']}` | {tc['model']} | {tc['variant']} | {bat} | {pwr} | {wt} | {prs} | {len(tc['provenance'])} |")

    lines.extend([
        "",
        "## 4. Manufacturer Breakdown (Unique Consolidated Configurations)",
        "",
        "| Manufacturer | Configurations |",
        "|---|---:|",
    ])
    for mk, cnt in sorted(by_make.items(), key=lambda x: (-x[1], x[0])):
        lines.append(f"| {mk} | {cnt} |")

    lines.extend([
        "",
        f"## 5. P1 Research Gaps: FIRST100 Families with 0 Concrete Configurations ({len(family_gaps)} of {len(seen_family_names)})",
        "",
        "| Target Rank | Family | Ledger Status | Sources Cited |",
        "|---:|---|---|---:|",
    ])
    for fg in inventory["family_gaps"][:50]:
        rk = fg["target_rank"] if fg["target_rank"] is not None else "—"
        lines.append(f"| {rk} | {fg['canonical_family']} | {fg['ledger_status']} | {fg['source_count']} |")
    if len(family_gaps) > 50:
        lines.append(f"\n*...and {len(family_gaps) - 50} more unpopulated families in `data/inventory/consolidated_vehicle_inventory.json`.*")

    lines.extend([
        "",
        "## 6. ROSETTA National & EU Identifier Crosswalk Summary",
        "",
        f"- Total ROSETTA identifier observations analyzed: **{rosetta_summary['total_observations']}** (`{rosetta_summary['exported_observations']}` exported; `{rosetta_summary['public_export_withheld_rows']}` withheld in export due to rights)",
        f"- Eligible `OBSERVED` linkable observations: **{rosetta_summary['eligible_for_linking']}** (`EXCEPTION_MARKER` / `0000/000` / HSN-only anchors / `EXPLICITLY_NOT_ASSIGNED` / `UNKNOWN` excluded from configuration links)",
        f"- Linked observations: **{rosetta_summary['linked_observations']}** ({rosetta_summary['total_links']} links total, {rosetta_summary['exported_links']} exported); unmatched observations: **{rosetta_summary['unmatched_observations']}**",
        f"- Link match status breakdown: `{rosetta_summary['links_by_match_status']}`",
        "",
        "| Identifier System | Observations | Configuration Links |",
        "|---|---:|---:|",
    ])
    for sys_name, cnt in sorted(rosetta_summary["by_system"].items()):
        lnk = rosetta_summary["links_by_system"].get(sys_name, 0)
        lines.append(f"| `{sys_name}` | {cnt} | {lnk} |")

    lines.extend([
        "",
        "### Coverage by Manufacturer & Country",
        "",
        "| Manufacturer | Country | Observations | Linked Obs | Unique Configs Linked | Total Links | Restricted Obs |",
        "|---|---|---:|---:|---:|---:|---:|",
    ])
    for row in rosetta_summary.get("coverage_by_make_and_country", []):
        lines.append(
            f"| {row['make']} | {row['country']} | {row['observations']} | {row['linked_observations']} | {row['unique_configurations_linked']} | {row['total_links']} | {row['restricted_observations']} |"
        )

    if ROSETTA_DISPOSITIONS_PATH.exists():
        disp_doc = json.loads(ROSETTA_DISPOSITIONS_PATH.read_text(encoding="utf-8"))
        lines.extend(["", "### ROSETTA Source & Lane Dispositions", "", "| Source | Disposition | Action | Rows Ingested |", "|---|---|---|---:|"])
        for d in disp_doc.get("dispositions", []):
            lines.append(f"| {d['source_id']} | `{d['disposition']}` | `{d['issue_action']}` | {d['observed_code_rows_ingested']} |")

    if ROSETTA_CROSSCHECK_SAMPLE_PATH.exists():
        sc_doc = json.loads(ROSETTA_CROSSCHECK_SAMPLE_PATH.read_text(encoding="utf-8"))
        lines.append(
            f"\n- **Mandatory stratified random cross-check:** {sc_doc['sample_size']}/{sc_doc['total_observations']} "
            f"(`{round(100 * sc_doc['sample_size'] / sc_doc['total_observations'], 1)}%`) sampled across {sc_doc['strata_count']} strata "
            f"(manifest SHA-256 `{sc_doc['manifest_sha256'][:16]}...`)."
        )

    report_text = "\n".join(lines) + "\n"
    OUT_REPORT.write_text(report_text, encoding="utf-8")
    print(f"Consolidated {len(configs_list)} unique configurations across {len(by_make)} makes; {len(family_gaps)} FIRST100 family gaps.")
    return inventory, report_text


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Consolidate CarAutopsy inventory and ROSETTA identifier crosswalk.")
    ap.add_argument("--public-only", action="store_true", help="Enforce PUBLIC_ONLY scope and withhold EUROTAX_RESTRICTED raw codes from exports.")
    args = ap.parse_args()
    build_inventory(public_only=True if args.public_only else None)
