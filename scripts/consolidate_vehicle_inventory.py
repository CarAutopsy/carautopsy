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
import first100_alias_reconciler  # noqa: E402
import ingest_rosetta_bulk_corpora as irbc  # noqa: E402
import merge_model_identity  # noqa: E402
import rosetta_final_consolidation  # noqa: E402

# Makes whose per-model-year configurations are folded into one config_id per car (merge_model_identity).
IDENTITY_MERGE_MAKES = ("tesla", "byd", "xpeng", "omoda", "jaecoo")

FIRST100_PATH = ROOT / "data/research/first100/first100_family_ledger_20261205_v3.json"
DIGEST_PATH = ROOT / "data/research/first100/intake_digest_209_219_20261205.json"
RETRACTED_PATH = ROOT / "data/research/RETRACTED_EVIDENCE_MANIFEST.json"
NEXUS_OBS_PATH = ROOT / "data/inventory/nexus_public_observations.json"
ROSETTA_OBS_PATH = ROOT / "data/inventory/rosetta_identifier_observations.json"
ROSETTA_LOCAL_294_296_PATH = ROOT / "data/inventory/rosetta_local_294_296.json"
ROSETTA_297_298_DIGEST_PATH = ROOT / "data/inventory/rosetta_297_298_digest.json"
ROSETTA_R_INT_008_DIGEST_PATH = ROOT / "data/inventory/rosetta_r_int_008_digest.json"
ROSETTA_R_INT_010_DIGEST_PATH = ROOT / "data/inventory/rosetta_r_int_010_digest.json"
ROSETTA_R_INT_012_DIGEST_PATH = ROOT / "data/inventory/rosetta_r_int_012_digest.json"
ROSETTA_R_INT_013_DIGEST_PATH = ROOT / "data/inventory/rosetta_r_int_013_digest.json"
ROSETTA_R_INT_014_DIGEST_PATH = ROOT / "data/inventory/rosetta_r_int_014_digest.json"
ROSETTA_R_INT_015_DIGEST_PATH = ROOT / "data/inventory/rosetta_r_int_015_digest.json"
ROSETTA_R_INT_016_DIGEST_PATH = ROOT / "data/inventory/rosetta_r_int_016_digest.json"
ROSETTA_R_INT_017_DIGEST_PATH = ROOT / "data/inventory/rosetta_r_int_017_digest.json"
ROSETTA_R_INT_018_DIGEST_PATH = ROOT / "data/inventory/rosetta_r_int_018_digest.json"
ROSETTA_R_INT_028_DIGEST_PATH = ROOT / "data/inventory/rosetta_r_int_028_digest.json"
ROSETTA_R_INT_029_DIGEST_PATH = ROOT / "data/inventory/rosetta_r_int_029_digest.json"
ROSETTA_R_INT_031_DIGEST_PATH = ROOT / "data/inventory/rosetta_r_int_031_digest.json"
ROSETTA_ADEME_318_QUARANTINE_PATH = ROOT / "data/inventory/rosetta_ademe_318_quarantine.json"
ROSETTA_XPENG_CHERY_REPORT_PATH = ROOT / "data/inventory/rosetta_xpeng_chery_report.json"
ROSETTA_EU_274_REPORT_PATH = ROOT / "data/inventory/rosetta_eu_274_reconciliation.json"
ROSETTA_DISPOSITIONS_PATH = ROOT / "data/inventory/rosetta_dispositions.json"
ROSETTA_CROSSCHECK_SAMPLE_PATH = ROOT / "data/inventory/rosetta_crosscheck_sample.json"
EURO_MANIFEST_PATH = ROOT / "data/autobahn/eu_top100_manifest.json"

PUBLIC_EXPORT_RIGHTS_ALLOWLIST = frozenset({
    "CC BY 4.0",
    "CC BY 4.0 (EEA type-approval microdata)",
    "CC0 1.0",
    "DL_DE_BY_2_0",
})


def is_public_export_allowed(rights_status: Any, source_scope: Any) -> bool:
    if source_scope != "PUBLIC_ONLY":
        return False
    r = clean_str(rights_status)
    return bool(r and r in PUBLIC_EXPORT_RIGHTS_ALLOWLIST)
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
    "omoda": "OMODA",
    "jaecoo": "JAECOO",
    "exeed": "EXEED",
}

POWERTRAIN_MAP = {
    "strom": "BEV",
    "elektrizitaet": "BEV",
    "super/strom": "PHEV",
    "super plus/strom": "PHEV",
    "super": "ICE Petrol",
    "super plus": "ICE Petrol",
    "erev": "EREV",
    "reev": "EREV",
    "range extender": "EREV",
    "phev (c-dm)": "PHEV",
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
    ("xpeng", "g6-rwd-standard-range"): ("g6", "G6"),
    ("xpeng", "g6-rwd-long-range"): ("g6", "G6"),
    ("xpeng", "g6-awd-performance"): ("g6", "G6"),
    ("xpeng", "p7-plus"): ("p7-plus", "P7+"),
    ("chery", "tiggo-4-hybrid-csh"): ("tiggo-4", "Tiggo 4"),
    ("chery", "tiggo-4-hybrid-comfort-unique"): ("tiggo-4", "Tiggo 4"),
    ("chery", "tiggo-7-hev-phev-benzin-awd"): ("tiggo-7", "Tiggo 7"),
    ("chery", "tiggo-8-phev-7-seater"): ("tiggo-8", "Tiggo 8"),
    ("chery", "tiggo-9-phev-awd-csh-7-seater"): ("tiggo-9", "Tiggo 9"),
    ("chery", "tiggo-9-phev-awd-unique"): ("tiggo-9", "Tiggo 9"),
    ("omoda", "7-phev"): ("7-plug-in-hybrid-shs", "7 Plug-in Hybrid SHS"),
    ("omoda", "7-phev-4x2"): ("7-plug-in-hybrid-shs", "7 Plug-in Hybrid SHS"),
    ("omoda", "9-phev"): ("9-plug-in-hybrid-shs-awd", "9 Plug-in Hybrid SHS AWD"),
    ("jaecoo", "8-phev"): ("8-plug-in-hybrid-shs-awd", "8 Plug-in Hybrid SHS AWD"),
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
    "wltp_co2_g_km",
    "wltp_co2_weighted_g_km",
    "fuel_type",
    "phev_discharged_l_100km",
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
    hits = [(low.find(k), -len(k), v) for k, v in POWERTRAIN_MAP.items() if k in low]
    if hits:
        hits.sort()
        return hits[0][2]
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
    if make_slug == "xpeng" and "p7" in low_m and "+" in m_clean:
        return "p7-plus", "P7+"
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

    # Normalize variant for newly consolidated model families (XPeng & Chery)
    if make_slug == "xpeng":
        low = raw.lower()
        if model_slug == "g6":
            if "awd" in low and "performance" in low:
                return "awd-performance", "AWD Performance"
            if "long range" in low or "long-range" in low:
                return "rwd-long-range", "RWD Long Range"
            if "standard range" in low or "standard-range" in low or low == "standard":
                return "rwd-standard-range", "RWD Standard Range"
        if model_slug == "g9":
            if "awd" in low and "performance" in low:
                return "awd-performance", "AWD Performance"
            if "long range" in low or "long-range" in low:
                return "rwd-long-range", "RWD Long Range"
            if "standard range" in low or "standard-range" in low or low == "standard":
                return "rwd-standard-range", "RWD Standard Range"
        if model_slug == "p7-plus":
            cleaned_p7 = re.sub(r"^\+\s*", "", raw).strip()
            clow = cleaned_p7.lower()
            if "awd" in clow and "performance" in clow:
                return "awd-performance", "AWD Performance"
            if "long range" in clow or "long-range" in clow:
                return "rwd-long-range", "RWD Long Range"
            if "standard range" in clow or "standard-range" in clow or clow == "standard":
                return "rwd-standard-range", "RWD Standard Range"
            return catalog_quality.slugify(cleaned_p7) or "standard", cleaned_p7 or "Standard"
        if model_slug == "p7":
            if "wing" in low:
                return "wing-edition", "P7 Wing Edition"
            if "awd" in low and "performance" in low:
                return "awd-performance", "AWD Performance"
            if "long range" in low or "long-range" in low:
                return "rwd-long-range", "RWD Long Range"
        if model_slug == "x9":
            if "awd" in low or "performance" in low:
                return "performance-awd", "Performance (AWD)"
            if "long range" in low or "long-range" in low:
                return "long-range-fwd", "Long Range (FWD)"
            if "standard" in low:
                return "standard-range-fwd", "Standard Range (FWD)"
        if model_slug == "l03":
            if "powerx" in low or pt == "EREV":
                return "powerx-long-range", "PowerX Long Range (EREV)"
            if "ultra" in low:
                return "performance-ultra", "Performance Ultra"
            if "performance" in low:
                return "performance", "Performance"
            if "long range" in low or "long-range" in low:
                return "long-range", "Long Range"
            if "standard" in low:
                return "standard-range", "Standard Range"

    if make_slug == "chery":
        cleaned_ch = raw.strip()
        if cleaned_ch.lower() == "standard":
            cleaned_ch = raw
        v_slug_c = catalog_quality.slugify(cleaned_ch) or "standard"
        return v_slug_c, cleaned_ch

    # Owner decision 2026-12-12: AT offers the Tang in a single trim named "Flagship" (BYD AT
    # Broschüre TANG, Stand 1.7.2026). Keep the legacy 'Standard' variant key — no new config —
    # and record Flagship as the AT trim name via IDENTITY_NOTES below.
    if make_slug == "byd" and model_slug == "tang":
        return "standard", "Standard"

    # Strip redundant make/model words from variant string
    cleaned = raw
    for prefix in ((make_slug or "").replace("-", " "), (model_slug or "").replace("-", " ")):
        if prefix:
            cleaned = re.sub(rf"(?i)\b{re.escape(prefix)}\b", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" -–—,/")
    if not cleaned:
        cleaned = raw

    v_slug = catalog_quality.slugify(cleaned) or "standard"
    return v_slug, cleaned


def make_empty_specs() -> dict[str, Any]:
    return {k: None for k in SPEC_KEYS}


# Owner decision 2026-12-12: prose drivetrain strings are normalized to FWD/RWD/AWD with this
# explicit table; anything not listed (incl. ambiguous "FWD / AWD" offers) stays NULL so the car
# remains blocked in the shadow MASTER — never guessed.
DRIVETRAIN_ALIASES: dict[str, str] = {
    "frontantrieb": "FWD", "vorderradantrieb": "FWD", "vorderraeder": "FWD", "front": "FWD",
    "heckantrieb": "RWD", "hinterradantrieb": "RWD", "heck": "RWD", "sdrive": "RWD",
    "allradantrieb": "AWD", "allrad": "AWD", "4x4": "AWD", "4wd": "AWD", "all-wheel-drive": "AWD",
    "allrad (4drive)": "AWD", "allrad (4x4)": "AWD", "allrad (quattro)": "AWD", "allrad (xdrive)": "AWD",
}
_DRIVETRAIN_PREFIX_RE = re.compile(r"^\s*(FWD|RWD|AWD)\s*\(", re.I)


def normalize_drivetrain(raw: str | None) -> str | None:
    s = clean_str(raw)
    if not s:
        return None
    if s.upper() in ("FWD", "RWD", "AWD"):
        return s.upper()
    if s.lower() in DRIVETRAIN_ALIASES:
        return DRIVETRAIN_ALIASES[s.lower()]
    m = _DRIVETRAIN_PREFIX_RE.match(s)  # canonical token with an explanatory parenthetical
    if m and "/" not in re.sub(r"\([^()]*\)", "", s):  # ambiguous "FWD (E) / AWD (...)" offers stay NULL
        return m.group(1).upper()
    return None


def r_int_023_fold(inventory: dict[str, Any], keep_id: str, merged_ids: list[str]) -> None:
    """R-INT-023: fold `merged_ids` into the surviving row `keep_id` (one car, one ID).

    List-valued fields are unioned (survivor first), NULL specs/text fields are filled from
    the folded rows, and every folded id is recorded in the survivor's `merged_from` so the
    old ids stay resolvable. Raises if any row is missing (fail loud, never delete silently).
    """
    by_id = {c["config_id"]: c for c in inventory["configurations"]}
    if keep_id not in by_id:
        raise ValueError(f"R-INT-023 fold: survivor missing: {keep_id}")
    missing = [m for m in merged_ids if m not in by_id]
    if missing:
        raise ValueError(f"R-INT-023 fold: rows to fold missing: {missing}")
    keep = by_id[keep_id]
    rows = [by_id[m] for m in merged_ids]
    for lk in ("spec_assertions", "conflicts", "market_observations", "quarantine_notices",
               "evidence_flags", "provenance", "source_kinds"):
        acc: list[Any] = []
        for c in [keep] + rows:
            for x in (c.get(lk) or []):
                if x not in acc:
                    acc.append(x)
        keep[lk] = acc
    for c in rows:
        for sk, sv in (c.get("specs") or {}).items():
            if sv is not None and keep["specs"].get(sk) is None:
                keep["specs"][sk] = sv
                prov = c.get("spec_provenance") or {}
                keep.setdefault("spec_provenance", {})[sk] = prov.get(sk) or f"folded:{c['config_id']}"
        for tk in ("generation", "trim", "drivetrain", "body_style"):
            if keep.get(tk) is None and c.get(tk):
                keep[tk] = c[tk]
        if keep.get("confidence") != "canonical" and c.get("confidence") == "canonical":
            keep["confidence"] = "canonical"
    lineage = set(merged_ids)
    for c in rows:
        lineage.update(c.get("merged_from") or [])
    lineage.discard(keep_id)
    keep["merged_from"] = sorted(set(keep.get("merged_from") or []) | lineage)
    keep.pop("_spec_ranks", None)
    gone = set(merged_ids)
    inventory["configurations"] = [c for c in inventory["configurations"] if c["config_id"] not in gone]


# Owner decision 2026-12-12: identity notes/aliases recorded on the ledger rows (no new configs).
IDENTITY_NOTES: dict[str, dict[str, str]] = {
    "byd.tang.standard.bev": {
        "trim": "Flagship",
        "note": "AT trim name: Flagship (BYD AT Broschüre TANG, Stand 1.7.2026, single AT trim); variant key 'Standard' retained per owner decision 2026-12-12",
    },
    "byd.atto-2.standard.bev": {
        "note": "no primary source for a Standard trim (AT/DE lineup: Active, Boost, Comfort; NEXUS #336, accessed 2026-12-12); left blocked",
    },
}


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
) -> dict[str, Any] | None:
    make_disp = norm_make(make_raw)
    m_clean = clean_str(model_raw)
    if not make_disp or not m_clean:
        return None
    make_slug = catalog_quality.slugify(make_disp)
    model_slug, model_disp = norm_model(make_disp, m_clean, manifest_aliases)
    eff_variant_raw = variant_raw
    if make_slug == "xpeng" and re.match(r"^G6\s+(?:AWD|RWD)\b", m_clean, re.I) and (not clean_str(variant_raw) or clean_str(variant_raw).lower() == "standard"):
        eff_variant_raw = re.sub(r"^G6\s+", "", m_clean, flags=re.I)
    elif make_slug == "chery" and re.match(r"^Tiggo\s+\d+\s+", m_clean, re.I) and (not clean_str(variant_raw) or clean_str(variant_raw).lower() == "standard"):
        eff_variant_raw = re.sub(r"^Tiggo\s+\d+\s+", "", m_clean, flags=re.I).strip()
    _r23_hev = False
    pt = norm_powertrain(powertrain_raw)
    # R-INT-023 (rule 4): "Vollhybrid" is a full hybrid (HEV), never ICE Petrol. The raw AT
    # label "Super"/"Super Plus" normalizes to ICE Petrol, but rows whose name says
    # Vollhybrid are full hybrids.
    if pt == "ICE Petrol" and "vollhybrid" in (
        f"{clean_str(variant_raw) or ''} {clean_str(trim_raw) or ''} {m_clean}"
    ).lower():
        pt = "HEV"
        _r23_hev = True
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
    if make_slug == "xpeng" and not gen:
        if model_slug == "g6":
            gen = "Oct 2026 Facelift"
            model_year = 2026
        elif model_slug == "g9":
            gen = "Oct 2026 Facelift"
            model_year = 2026
        elif model_slug == "p7-plus":
            gen = "Oct 2026"
            model_year = 2026
        elif model_slug == "x9":
            gen = "H93aEVR"
            model_year = 2026
        elif model_slug == "l03":
            gen = "D03V"
            model_year = 2026
    v_key, v_disp = canonical_variant_key(make_slug, model_slug, eff_variant_raw, trim_raw, pt)
    if make_slug == "xpeng" and not clean_str(drivetrain_raw):
        vlow = v_disp.lower()
        if "awd" in vlow or "wing" in vlow or "performance" in v_key:
            drivetrain_raw = "AWD"
        elif "fwd" in vlow:
            drivetrain_raw = "FWD"
        elif model_slug in {"g6", "g9", "p7-plus", "p7", "l03", "g9l"}:
            drivetrain_raw = "RWD"

    # F04: Never retain electric motor power on pure ICE vehicles
    if pt in ("ICE Petrol", "ICE Diesel", "ICE"):
        specs = dict(specs)
        specs["electric_continuous_power_kw"] = None
        specs["electric_peak_power_kw"] = None

    pt_key = catalog_quality.slugify(pt or "unknown")
    body_clean = clean_str(body_style_raw)
    body_slug = catalog_quality.slugify(body_clean) if body_clean else None
    dt_clean = normalize_drivetrain(drivetrain_raw)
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
            "drivetrain": dt_clean,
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

    # R-INT-023 (rule 3): when label normalisation changes the powertrain segment of the
    # config_id (e.g. "Elektrizitaet" -> BEV, "Super" -> ICE Petrol or HEV), record the id
    # this row carried before the rename so old ids stay resolvable via merged_from. Only
    # R-INT-023-caused renames are recorded: the six newly mapped labels and the Vollhybrid
    # override. Pre-existing mappings already shaped the base ids and get no lineage.
    _raw_pt = clean_str(powertrain_raw)
    if _raw_pt:
        _raw_pt_key = catalog_quality.slugify(_raw_pt)
        _r23_labels = ("strom", "elektrizitaet", "super", "super plus",
                       "super/strom", "super plus/strom")
        if _raw_pt_key != pt_key and (_raw_pt.lower() in _r23_labels or _r23_hev):
            _legacy_id = ".".join(id_parts[:-1] + [_raw_pt_key])
            if _legacy_id != cfg_id:
                _lineage = entry.setdefault("merged_from", [])
                if _legacy_id not in _lineage:
                    _lineage.append(_legacy_id)

    if source_id not in entry["provenance"]:
        entry["provenance"].append(source_id)
    if source_kind not in entry["source_kinds"]:
        entry["source_kinds"].append(source_kind)
    if not entry["generation"] and gen:
        entry["generation"] = gen
    if not entry["model_year"] and model_year:
        entry["model_year"] = model_year
    if not entry["drivetrain"] and dt_clean:
        entry["drivetrain"] = dt_clean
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
        return entry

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
    return entry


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
    r"(?:\b(?:allrad|combi|variant|kasten|iv|iii|ii|vi|vii|viii|b8|\d+kwh|\d+\s+kasten|hybrid|phev|csh|4x2|4x4)\b|\(variant\))",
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
    if obs.get("non_m1_excluded") or obs.get("identity_match_status") == "NON_M1_EXCLUDED":
        return False
    if obs.get("status") != "OBSERVED":
        return False
    raw_code = clean_str(obs.get("raw_code"))
    if not raw_code or raw_code in {"0", "0000", "0000/000"} or raw_code.startswith("0000/"):
        return False
    parts = obs.get("code_parts") or {}
    if obs.get("system") == "DE_HSN_TSN" and not clean_str(parts.get("tsn")):
        return False
    if not clean_str(obs.get("make")) or not clean_str(obs.get("model")):
        return False
    return True


def enrich_existing_configurations_from_local_294_296(
    store: dict[str, dict[str, Any]],
    manifest_aliases: dict[tuple[str, str], str],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Enrich existing configurations in `store` from LOCAL_ONLY #294-#296 without creating new configs."""
    if not ROSETTA_LOCAL_294_296_PATH.exists():
        return [], {"records_processed": 0, "configs_enriched": 0, "newly_populated_specs": {}, "conflicts_flagged": 0}

    payload = json.loads(ROSETTA_LOCAL_294_296_PATH.read_text(encoding="utf-8"))
    records = payload.get("records", [])
    by_family: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for cfg in store.values():
        by_family[(cfg["make_slug"], cfg["model_slug"])].append(cfg)

    newly_populated: Counter[str] = Counter()
    enriched_cfg_ids: set[str] = set()
    records_matched = 0
    conflicts_flagged = 0
    local_code_obs: list[dict[str, Any]] = []

    for rec in records:
        mk = norm_make(rec.get("make"))
        mod = clean_str(rec.get("model"))
        src_uid = rec["record_uid"]
        for code in rec.get("codes", []):
            local_code_obs.append({
                "observation_id": code["observation_id"],
                "source_issue": rec["source_issue"],
                "country": code["country"],
                "system": code["system"],
                "raw_code": code["raw_code"],
                "code_parts": code["code_parts"],
                "status": code.get("status") or "OBSERVED",
                "make": mk,
                "model": mod,
                "generation": rec.get("generation"),
                "variant": rec.get("variant"),
                "model_year": rec.get("model_year"),
                "drivetrain": rec.get("drivetrain"),
                "powertrain": rec.get("powertrain"),
                "source_ref": {
                    "source_id": f"NEXUS #{rec['source_issue']} ({rec['lane_id']})",
                    "url": rec.get("source_url"),
                    "document_date": rec.get("document_date"),
                    "pointer": src_uid,
                },
                "source_scope": "LOCAL_ONLY",
                "rights_status": rec.get("rights_status"),
                "candidate_config_ids": [],
                "identity_match_status": "AMBIGUOUS" if rec.get("match_class") == "AMBIGUOUS" else "CANDIDATE",
                "evidence_note": rec.get("notes"),
            })

        fam_key = _normalize_rosetta_family(mk, mod, manifest_aliases, by_family)
        pool = by_family.get(fam_key, []) if fam_key else []
        if not pool:
            continue

        rec_text = " ".join(str(x) for x in (mod, rec.get("generation"), rec.get("variant"), rec.get("drivetrain"), rec.get("powertrain")) if x)
        rec_tokens = _rosetta_tokens(rec_text)
        rec_dt = (rec.get("drivetrain") or "").lower()
        rec_pt = (rec.get("powertrain") or "").lower()
        rec_specs = rec.get("specs") or {}
        rec_kw = rec_specs.get("electric_peak_power_kw") or rec_specs.get("system_power_kw") or rec_specs.get("combustion_power_kw")

        best_score = -999.0
        best_cfgs: list[dict[str, Any]] = []
        for cfg in pool:
            cfg_dt = (cfg.get("drivetrain") or "").lower()
            cfg_pt = (cfg.get("powertrain") or "").lower()
            if rec_pt and cfg_pt and rec_pt != cfg_pt:
                continue
            if rec_dt in {"awd", "rwd", "fwd"} and cfg_dt in {"awd", "rwd", "fwd"} and rec_dt != cfg_dt:
                continue
            cfg_text = " ".join(str(x) for x in (cfg.get("model"), cfg.get("generation"), cfg.get("variant"), cfg.get("trim")) if x)
            score = float(len(rec_tokens & _rosetta_tokens(cfg_text)))
            if rec_dt and rec_dt == cfg_dt:
                score += 3.0
            if rec_kw is not None:
                sp = cfg.get("specs") or {}
                powers = [sp.get(k) for k in ("electric_peak_power_kw", "electric_continuous_power_kw", "system_power_kw", "combustion_power_kw") if sp.get(k) is not None]
                if powers:
                    if min(abs(p - rec_kw) for p in powers) <= 5.0:
                        score += 4.0
                    else:
                        score -= 4.0
            if score > best_score:
                best_score = score
                best_cfgs = [cfg]
            elif score == best_score:
                best_cfgs.append(cfg)

        if len(best_cfgs) != 1 or best_score < 2.0:
            continue
        target = best_cfgs[0]
        records_matched += 1
        retract_skoda = is_known_retracted_skoda(target["make"], target["model"], f"{target.get('variant') or ''} {target.get('trim') or ''}")
        if src_uid not in target["provenance"]:
            target["provenance"].append(src_uid)
        if "NEXUS LOCAL_ONLY #294-#296" not in target["source_kinds"]:
            target["source_kinds"].append("NEXUS LOCAL_ONLY #294-#296")
        if not target.get("drivetrain") and rec.get("drivetrain"):
            target["drivetrain"] = rec["drivetrain"]
        if not target.get("generation") and rec.get("generation"):
            target["generation"] = rec["generation"]

        for sk in SPEC_KEYS:
            val = pos_float(rec_specs.get(sk))
            if val is None:
                continue
            if sk == "electric_continuous_power_kw" and retract_skoda:
                continue
            assertion = {"field": sk, "value": float(val), "source_kind": "NEXUS LOCAL_ONLY #294-#296", "source_id": src_uid}
            if assertion not in target["spec_assertions"]:
                target["spec_assertions"].append(assertion)
            cur = target["specs"].get(sk)
            if cur is None:
                target["specs"][sk] = val
                target["spec_provenance"][sk] = src_uid
                newly_populated[sk] += 1
                enriched_cfg_ids.add(target["config_id"])
            elif abs(float(cur) - float(val)) > 0.05:
                target["conflicts"].append({
                    "field": sk,
                    "kept_value": cur,
                    "kept_source": target["spec_provenance"].get(sk),
                    "conflicting_value": val,
                    "conflicting_source": src_uid,
                })
                conflicts_flagged += 1

    return local_code_obs, {
        "records_processed": len(records),
        "records_matched_to_existing_config": records_matched,
        "configs_enriched": len(enriched_cfg_ids),
        "newly_populated_specs_total": sum(newly_populated.values()),
        "newly_populated_specs": dict(sorted(newly_populated.items())),
        "conflicts_flagged": conflicts_flagged,
    }


def enrich_from_297_298_and_ademe_318(
    store: dict[str, dict[str, Any]],
    manifest_aliases: dict[tuple[str, str], str],
    *,
    public_only_export: bool,
) -> tuple[list[dict[str, Any]], dict[str, Any], dict[str, Any]]:
    """Enrich existing configs from #298 Chery TAS register + CN prices and #318 ADEME without creating configs."""
    chery_obs: list[dict[str, Any]] = []
    chery_stats: dict[str, Any] = {"configs_enriched": 0, "newly_populated_specs": {}, "conflicts_flagged": 0, "cn_prices_added": 0}
    ademe_stats: dict[str, Any] = {"records_loaded": 0, "matched_existing_configs": 0, "body_styles_populated": 0, "provenance_gate": {}}

    # 1. #298 Chery / Omoda / Jaecoo & #297 XPeng digest
    if ROSETTA_297_298_DIGEST_PATH.exists():
        dig = json.loads(ROSETTA_297_298_DIGEST_PATH.read_text(encoding="utf-8"))
        ch298 = dig.get("chery_298") or {}
        chery_obs = list(ch298.get("code_observations", []))
        newly: Counter[str] = Counter()
        enriched_cfgs: set[str] = set()
        conflicts_added = 0
        cn_prices = 0

        chery_cfgs = [c for c in store.values() if c["make_slug"] in {"chery", "omoda", "jaecoo"}]
        for reg in ch298.get("register_enrichments", []):
            brand_slug = catalog_quality.slugify(reg.get("brand") or "")
            m_raw = (reg.get("model_as_registered") or "").lower()
            ovc = (reg.get("off_vehicle_charging_index") or "").upper()
            src_id = f"NEXUS-298:{reg['observation_id']}"
            matches = []
            for cfg in chery_cfgs:
                if cfg["make_slug"] != brand_slug:
                    continue
                ms = cfg["model_slug"]
                if "tiggo 7" in m_raw and ms == "tiggo-7":
                    if ovc == "TRUE" and cfg["powertrain"] == "PHEV":
                        matches.append(cfg)
                    elif ovc == "FALSE" and cfg["powertrain"] == "HEV":
                        matches.append(cfg)
                elif "tiggo 4" in m_raw and ms == "tiggo-4" and cfg["powertrain"] == "HEV":
                    matches.append(cfg)
                elif "tiggo 8" in m_raw and ms == "tiggo-8":
                    matches.append(cfg)
                elif "tiggo 9" in m_raw and ms == "tiggo-9":
                    matches.append(cfg)
                elif cfg["make_slug"] == "omoda" and "omoda 7" in m_raw and "7-plug-in-hybrid-shs" in ms:
                    matches.append(cfg)
                elif cfg["make_slug"] == "omoda" and "omoda 9" in m_raw and "9-plug-in-hybrid-shs" in ms:
                    matches.append(cfg)
            for cfg in matches:
                if src_id not in cfg["provenance"]:
                    cfg["provenance"].append(src_id)
                if "NEXUS #298 (Swiss ASTRA TAS)" not in cfg["source_kinds"]:
                    cfg["source_kinds"].append("NEXUS #298 (Swiss ASTRA TAS)")
                if reg.get("fuel_code_swiss") == "C" and cfg["model_slug"] in {"tiggo-8", "tiggo-9"}:
                    note = f"Swiss TAS code {reg['swiss_tg']} omits PHEV/AWD qualifier & keeps fuel_code='C' unmapped"
                    if not any(q.get("source_id") == src_id for q in cfg["quarantine_notices"]):
                        cfg["quarantine_notices"].append({"source_id": src_id, "reason": note})
                for sk, rk in (("gross_vehicle_weight_kg", "gross_vehicle_weight_kg"),):
                    val = pos_float(reg.get(rk))
                    if val is None:
                        continue
                    assertion = {"field": sk, "value": float(val), "source_kind": "NEXUS #298 (Swiss ASTRA TAS)", "source_id": src_id}
                    if assertion not in cfg["spec_assertions"]:
                        cfg["spec_assertions"].append(assertion)
                    cur = cfg["specs"].get(sk)
                    if cur is None:
                        cfg["specs"][sk] = val
                        cfg["spec_provenance"][sk] = src_id
                        newly[sk] += 1
                        enriched_cfgs.add(cfg["config_id"])
                    elif abs(float(cur) - float(val)) > 0.05:
                        cfg["conflicts"].append({
                            "field": sk,
                            "kept_value": cur,
                            "kept_source": cfg["spec_provenance"].get(sk),
                            "conflicting_value": val,
                            "conflicting_source": src_id,
                        })
                        conflicts_added += 1

                # R-INT-008 repair: preserve Swiss TAS max net power & running-order mass ONLY as explicitly
                # scoped register assertions; never promote them into canonical combustion_power_kw or curb_weight_kg.
                for raw_field, rk in (
                    ("swiss_tas_max_net_power_kw", "combustion_or_net_power_kw"),
                    ("swiss_tas_running_order_mass_kg", "curb_weight_kg"),
                ):
                    val = pos_float(reg.get(rk))
                    if val is None:
                        continue
                    assertion = {"field": raw_field, "value": float(val), "source_kind": "NEXUS #298 (Swiss ASTRA TAS Register Only)", "source_id": src_id}
                    if assertion not in cfg["spec_assertions"]:
                        cfg["spec_assertions"].append(assertion)
                if "SWISS_TAS_REGISTER_POWER_AND_RUNNING_ORDER_UNPROMOTED" not in cfg["evidence_flags"]:
                    cfg["evidence_flags"].append("SWISS_TAS_REGISTER_POWER_AND_RUNNING_ORDER_UNPROMOTED")

        # Add server-side CNY price for Tiggo 7 (clearly tagged market=CN currency=CNY)
        for p_ent in ch298.get("cn_prices", []):
            if "TIGGO 7" in (p_ent.get("family") or "") and p_ent.get("official_price_from_wan_cny"):
                cny_val = round(float(p_ent["official_price_from_wan_cny"]) * 10000.0, 2)
                for cfg in chery_cfgs:
                    if cfg["make_slug"] == "chery" and cfg["model_slug"] == "tiggo-7":
                        if not any(m.get("market") == "CN" and m.get("source_id") == "NEXUS-298:CN-PRICE" for m in cfg["market_observations"]):
                            cfg["market_observations"].append({
                                "market": "CN",
                                "price_value": cny_val,
                                "currency": "CNY",
                                "price_basis": "cn_official_starting_price_incl_vat",
                                "price_date": "2026-12-08",
                                "vat_status": "incl_vat",
                                "source_id": "NEXUS-298:CN-PRICE",
                            })
                            cn_prices += 1

        chery_stats = {
            "configs_enriched": len(enriched_cfgs),
            "newly_populated_specs_total": sum(newly.values()),
            "newly_populated_specs": dict(sorted(newly.items())),
            "conflicts_flagged": conflicts_added,
            "cn_prices_added": cn_prices,
        }

    # 2. PR #318 French ADEME Car Labelling (STRICTLY QUARANTINED in R-INT-008: zero config/provenance mutation)
    if not public_only_export:
        ademe_recs, ademe_meta = irbc.load_318_gallia_ademe_corpus()
        by_mm_pt: dict[tuple[str, str, str], list[dict[str, Any]]] = defaultdict(list)
        for r in ademe_recs:
            ci = r.get("canonical_identity") or {}
            mk = ci.get("make_slug") or ""
            md = ci.get("model_slug") or ""
            pt = (ci.get("powertrain") or "").replace("_", "-")
            if mk and md:
                by_mm_pt[(mk, md, pt)].append(r)

        would_match_cfgs = 0
        would_populate_bodies = 0
        for cfg in store.values():
            pt_slug = (cfg.get("powertrain") or "").lower().replace(" ", "-")
            hits = by_mm_pt.get((cfg["make_slug"], cfg["model_slug"], pt_slug), [])
            if not hits:
                continue
            would_match_cfgs += 1
            body = clean_str((hits[0].get("identity") or {}).get("body_style"))
            if not cfg.get("body_style") and body:
                would_populate_bodies += 1

        quarantine_doc = {
            "schema_version": 1,
            "generated_at": "2026-12-07",
            "status": "QUARANTINED_PROVENANCE_UNVERIFIED",
            "reason": "payload_bound_to_metadata=false, SYNTHETIC_FIXTURE_UNVERIFIED, license_verified=false",
            "records_loaded": len(ademe_recs),
            "quarantined_config_matches": would_match_cfgs,
            "quarantined_body_styles_withheld": would_populate_bodies,
            "applied_to_inventory_configs": 0,
            "provenance_contaminated_configs": 0,
            **ademe_meta,
        }
        ROSETTA_ADEME_318_QUARANTINE_PATH.write_text(json.dumps(quarantine_doc, indent=2, ensure_ascii=False), encoding="utf-8")

        ademe_stats = {
            **ademe_meta,
            "quarantined": True,
            "payload_bound_to_metadata": False,
            "quarantine_reason": quarantine_doc["reason"],
            "records_loaded": len(ademe_recs),
            "matched_existing_configs": 0,
            "body_styles_populated": 0,
            "provenance_contaminated_configs": 0,
            "quarantined_matched_configs": would_match_cfgs,
            "quarantined_body_styles": would_populate_bodies,
        }

    return chery_obs, chery_stats, ademe_stats


def _b002_num(val: Any) -> float | None:
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        f = float(val)
        return round(f, 4) if math.isfinite(f) and f > 0 else None
    if isinstance(val, dict):
        for k in ("combined", "without_towbar", "total"):
            if k in val:
                return _b002_num(val[k])
        return None
    if isinstance(val, str):
        low = val.strip().lower()
        if not low or low == "tba":
            return None
        m = re.search(r"(\d+(?:\.\d+)?)", low.replace(",", "."))
        if m:
            f = float(m.group(1))
            return round(f, 4) if math.isfinite(f) and f > 0 else None
    return None


def integrate_r_int_008(
    store: dict[str, dict[str, Any]],
    manifest_aliases: dict[tuple[str, str], str],
    raw_counts: Counter[str],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Integrate XPENG B002 (#301 d5653c6), OMODA/JAECOO (#299 48c93e8), and EXEED (#300 140619f)."""
    if not ROSETTA_R_INT_008_DIGEST_PATH.exists():
        return [], {"enabled": False}

    dig = json.loads(ROSETTA_R_INT_008_DIGEST_PATH.read_text(encoding="utf-8"))
    extra_obs: list[dict[str, Any]] = []
    stats: dict[str, Any] = {
        "enabled": True,
        "xpeng_variants_ingested": 0,
        "xpeng_provisional_rated_power_assertions": 0,
        "omoda_jaecoo_299_configs_touched": 0,
        "exeed_300_configs_ingested": 0,
    }

    # 1. XPENG B002 (#301) — preserve P7 vs P7+, historical G9 vs facelift G9, and L03 EREV vs BEV
    xb = dig.get("xpeng_b002") or {}
    x_contradictions = xb.get("edition_contradictions") or []
    x_inconsistencies = xb.get("internal_inconsistencies") or []
    for ed in xb.get("parsed_editions", []):
        mlabel = ed["model"]
        src_key = ed["source"]
        src_meta = ed.get("source_meta") or {}
        market = clean_str(src_meta.get("market")) or "DE"
        currency = clean_str(src_meta.get("currency")) or "EUR"
        src_id = f"NEXUS-301:{src_key}"
        raw_counts["r_int_008_xpeng_editions"] += 1

        if mlabel == "XPENG G6 (facelift)":
            model_disp, gen_disp, myear = "G6", "Oct 2026 Facelift", 2026
            model_notice = []
        elif mlabel == "XPENG G9 (new generation)":
            model_disp, gen_disp, myear = "G9", "Oct 2026 Facelift", 2026
            model_notice = [f"{c['id']}: {c['field']} ({c.get('status')})" for c in x_contradictions if c.get("model") == "G9"]
        elif mlabel == "XPENG G9 (previous edition)":
            model_disp, gen_disp, myear = "G9", "Oct 2025 Historical", 2025
            model_notice = [f"{c['id']}: {c['field']} ({c.get('status')})" for c in x_contradictions if c.get("model") == "G9"]
        elif mlabel.startswith("XPENG P7+"):
            model_disp, gen_disp, myear = "P7+", "Oct 2026", 2026
            model_notice = [f"{c['id']}: {c['field']} ({c.get('status')})" for c in x_contradictions if c.get("model") == "P7+"]
        elif mlabel == "XPENG P7 (original generation)":
            model_disp, gen_disp, myear = "P7", "Original (2023-2024)", None
            model_notice = ["Legacy P7 NCM 86.2/82.7 kWh generation (separate from LFP P7+); rated power absent in brochure"]
        elif mlabel == "XPENG X9 (new generation, H93aEVR)":
            model_disp, gen_disp, myear = "X9", "H93aEVR", 2026
            model_notice = [f"{c['id']}: {c['field']} ({c.get('status')})" for c in x_contradictions if c.get("model") == "X9"] + [
                f"{c['id']}: {c['detail']}" for c in x_inconsistencies if c.get("model") == "X9"
            ]
        elif mlabel == "XPENG L03 (D03V)":
            model_disp, gen_disp, myear = "L03", "D03V", 2026
            model_notice = [
                f"{c['id']}: {c['detail']}" for c in x_inconsistencies if str(c.get("model", "")).startswith("L03")
            ]
        else:
            continue

        ed_warn = clean_str(ed.get("edition_warnings"))
        for v in ed.get("variants", []):
            vname = v["variant"]
            is_erev = "erev" in vname.lower() or "powerx" in vname.lower()
            pt = "EREV" if is_erev else "BEV"
            drive_raw = clean_str(v.get("drive")) or ""
            if "awd" in drive_raw.lower() or "awd" in vname.lower() or "wing" in vname.lower() or (model_disp == "L03" and "performance" in vname.lower()):
                dt = "AWD"
            elif "fwd" in drive_raw.lower() or "fwd" in vname.lower():
                dt = "FWD"
            else:
                dt = "RWD"

            specs = make_empty_specs()
            specs["battery_gross_kwh"] = _b002_num(v.get("battery_gross_kwh"))
            specs["battery_usable_kwh"] = _b002_num(v.get("battery_net_kwh"))
            specs["electric_peak_power_kw"] = _b002_num(v.get("peak_power_kw"))
            specs["wltp_range_km"] = _b002_num(v.get("range_wltp_km") if v.get("range_wltp_km") is not None else v.get("range_wltp_electric_only_km"))
            specs["wltp_consumption_kwh_100km"] = _b002_num(
                v.get("consumption_wltp_kwh_100km")
                or v.get("consumption_wltp_electric_kwh_100km")
                or v.get("consumption_kwh_100km")
            )
            re_ext = v.get("range_extender") or {}
            if is_erev and isinstance(re_ext, dict):
                specs["wltp_consumption_l_100km"] = _b002_num(re_ext.get("fuel_consumption_wltp_charge_sustaining_l_100km"))
            # Strictly map German Leergewicht/kerb to curb_weight_kg; NEVER infer at_own_weight_kg
            specs["curb_weight_kg"] = _b002_num(v.get("kerb_weight_kg"))
            specs["gross_vehicle_weight_kg"] = _b002_num(v.get("gvw_kg"))

            market_obs = None
            p_val = None
            p_basis = None
            if v.get("price_eur") is not None:
                p_val = _b002_num(v.get("price_eur"))
                p_basis = "uvp_incl_mwst"
            elif v.get("price_eur_total_incl_bpm_btw_fees") is not None:
                p_val = _b002_num(v.get("price_eur_total_incl_bpm_btw_fees"))
                p_basis = "nl_all_in_incl_bpm_btw"
            elif v.get("price_nok_from") is not None:
                p_val = _b002_num(v.get("price_nok_from"))
                currency = "NOK"
                p_basis = "no_veiledende_inkl_vrakpant_frakt"
            elif v.get("price_sek_from") is not None:
                p_val = _b002_num(v.get("price_sek_from"))
                currency = "SEK"
                p_basis = "se_recommended_retail_incl_moms"
            if p_val is not None:
                market_obs = {
                    "market": market,
                    "price_value": p_val,
                    "currency": currency,
                    "price_basis": p_basis,
                    "price_date": clean_str(src_meta.get("edition_label")) or "2026-12-07",
                    "source_id": src_id,
                }

            flags = ["XPENG_B002_PRIMARY_BROCHURE"]
            rated_val = _b002_num(v.get("rated_power_kw"))
            if rated_val is not None:
                flags.append("PROVISIONAL_RATED_POWER_30MIN_UNCONFIRMED")
            if is_erev:
                flags.append("L03_EREV_POWERX")
            if model_disp == "G9" and myear == 2025:
                flags.append("HISTORICAL_EDITION_OCT_2025")

            entry = add_observation_to_store(
                store,
                manifest_aliases,
                source_kind="NEXUS PUBLIC_ONLY",
                source_id=src_id,
                make_raw="XPeng",
                model_raw=model_disp,
                generation_raw=gen_disp,
                variant_raw=vname,
                trim_raw=None,
                model_year=myear,
                powertrain_raw=pt,
                drivetrain_raw=dt,
                body_style_raw=None,
                specs=specs,
                market_obs=market_obs,
                evidence_flags=flags,
                confidence="nexus_research",
            )
            if not entry:
                continue
            stats["xpeng_variants_ingested"] += 1
            if rated_val is not None:
                assertion = {
                    "field": "xpeng_brochure_rated_power_kw_provisional",
                    "value": float(rated_val),
                    "source_kind": "NEXUS #301 (Provisional Brochure Nennleistung)",
                    "source_id": src_id,
                }
                if assertion not in entry["spec_assertions"]:
                    entry["spec_assertions"].append(assertion)
                    stats["xpeng_provisional_rated_power_assertions"] += 1
            if ed_warn:
                qn = {"source_id": src_id, "reason": ed_warn}
                if qn not in entry["quarantine_notices"]:
                    entry["quarantine_notices"].append(qn)
            for mn in model_notice:
                qn = {"source_id": f"{src_id}:contradiction", "reason": mn}
                if qn not in entry["quarantine_notices"]:
                    entry["quarantine_notices"].append(qn)

    # 2. OMODA / JAECOO B002 (#299, 48c93e8)
    oj = dig.get("omoda_jaecoo_299") or {}
    extra_obs.extend(copy.deepcopy(oj.get("code_observations", [])))
    existing_oj_targets = {
        ("OMODA", "7 PHEV 4x2"): "omoda.7-plug-in-hybrid-shs.standard.phev",
        ("OMODA", "9 PHEV"): "omoda.9-plug-in-hybrid-shs-awd.standard.phev",
        ("JAECOO", "8 PHEV"): "jaecoo.8-plug-in-hybrid-shs-awd.standard.phev",
    }
    for reg in oj.get("register_rows", []):
        brand = reg["brand"]
        m_eu = reg["model_eu"]
        oid = reg["observation_id"]
        src_id = f"NEXUS-299:{oid}"
        pt = reg.get("powertrain") or "PHEV"
        dt = "AWD" if "4X4" in m_eu.upper() or "GL" in str((reg.get("tvv") or {}).get("variant")) else ("FWD" if "4X2" in m_eu.upper() else None)
        specs = make_empty_specs()
        specs["gross_vehicle_weight_kg"] = pos_float(reg.get("laden_min_kg"))
        flags = ["SWISS_TAS_REGISTER_POWER_AND_RUNNING_ORDER_UNPROMOTED"]
        if reg.get("off_vehicle_charging_index") in ("TRUE", "FALSE"):
            flags.append("RD_B001_C02_RESOLVED_BY_OVC_INDEX")

        target_cid = existing_oj_targets.get((brand, m_eu))
        if target_cid and target_cid in store:
            entry = store[target_cid]
            if src_id not in entry["provenance"]:
                entry["provenance"].append(src_id)
            if "NEXUS PUBLIC_ONLY" not in entry["source_kinds"]:
                entry["source_kinds"].append("NEXUS PUBLIC_ONLY")
            if dt and not entry.get("drivetrain"):
                entry["drivetrain"] = dt
            for fl in flags:
                if fl not in entry["evidence_flags"]:
                    entry["evidence_flags"].append(fl)
            gvw = specs.get("gross_vehicle_weight_kg")
            if gvw is not None:
                a_gvw = {"field": "gross_vehicle_weight_kg", "value": float(gvw), "source_kind": "NEXUS PUBLIC_ONLY", "source_id": src_id}
                if a_gvw not in entry["spec_assertions"]:
                    entry["spec_assertions"].append(a_gvw)
                if entry["specs"].get("gross_vehicle_weight_kg") is None:
                    entry["specs"]["gross_vehicle_weight_kg"] = gvw
                    entry["spec_provenance"]["gross_vehicle_weight_kg"] = src_id
        else:
            entry = add_observation_to_store(
                store,
                manifest_aliases,
                source_kind="NEXUS PUBLIC_ONLY",
                source_id=src_id,
                make_raw=brand,
                model_raw=m_eu.split()[0],
                generation_raw=None,
                variant_raw=m_eu,
                trim_raw=None,
                model_year=None,
                powertrain_raw=pt,
                drivetrain_raw=dt,
                body_style_raw=None,
                specs=specs,
                market_obs=None,
                evidence_flags=flags,
                confidence="nexus_research",
            )
        if not entry:
            continue
        stats["omoda_jaecoo_299_configs_touched"] += 1
        for raw_field, rk in (("swiss_tas_max_net_power_kw", "max_net_power_kw"), ("swiss_tas_running_order_mass_kg", "running_order_min_kg")):
            rval = pos_float(reg.get(rk))
            if rval is not None:
                a = {"field": raw_field, "value": float(rval), "source_kind": "NEXUS #299 (Swiss ASTRA TAS Register Only)", "source_id": src_id}
                if a not in entry["spec_assertions"]:
                    entry["spec_assertions"].append(a)

    # 3. EXEED CN B003 (#300, 140619f)
    ex = dig.get("exeed_300") or {}
    for c in ex.get("configs", []):
        oid = c["observation_id"]
        src_id = f"NEXUS-300:{oid}"
        sp_raw = c.get("specs") or {}
        specs = make_empty_specs()
        pt = norm_powertrain(c.get("powertrain") or "ICE") or "ICE"
        if isinstance(sp_raw.get("battery_capacity_kwh"), (int, float)):
            specs["battery_unspecified_kwh"] = pos_float(sp_raw["battery_capacity_kwh"])
        elif isinstance(sp_raw.get("battery_kwh"), (int, float)):
            specs["battery_unspecified_kwh"] = pos_float(sp_raw["battery_kwh"])
        elif "19.53kWh" in str(sp_raw.get("battery") or ""):
            specs["battery_unspecified_kwh"] = 19.53
        if isinstance(sp_raw.get("reev_awd"), dict) and sp_raw["reev_awd"].get("combined_power_kw"):
            specs["system_power_kw"] = pos_float(sp_raw["reev_awd"]["combined_power_kw"])
        elif isinstance(sp_raw.get("bev_awd"), dict) and sp_raw["bev_awd"].get("combined_power_kw"):
            specs["system_power_kw"] = pos_float(sp_raw["bev_awd"]["combined_power_kw"])
        elif sp_raw.get("combined_power_ps"):
            specs["system_power_kw"] = round(float(sp_raw["combined_power_ps"]) * 0.735499, 1)

        pr_obj = c.get("price_cny_wan") or {}
        mo = None
        if isinstance(pr_obj, dict) and pr_obj.get("from"):
            mo = {
                "market": "CN",
                "price_value": round(float(pr_obj["from"]) * 10000.0, 2),
                "currency": "CNY",
                "price_basis": "cn_official_msrp_from",
                "price_date": "2026-12-07",
                "source_id": src_id,
            }
        exeed_model_map = {
            "EX7": "EX7",
            "ES": "ES",
            "LANYUE": "Lanyue",
            "YAOGUANG": "Yaoguang",
            "LINGYUN": "Lingyun",
            "ENJOYTIME5": "enjoyTime5",
        }
        m_ascii = "EXEED"
        for mk_tok, mk_disp in exeed_model_map.items():
            if f"_{mk_tok}" in oid.upper():
                m_ascii = mk_disp
                break
        label = clean_str(c.get("export_name_hint")) or clean_str(c.get("cn_name")) or oid
        if oid == "RED_DRAGON_CN_EXEED_YAOGUANG_NEW":
            label = f"{c.get('cn_name')} (Night Edition)"
        flags = ["EXEED_CN_B003_PRIMARY_SOURCE", "RD_B003_C01_CN_EXPORT_MAPPING"]
        if any(k.startswith("cltc_") for k in sp_raw):
            flags.append("CN_CLTC_CYCLE_NOT_WLTP")
        entry = add_observation_to_store(
            store,
            manifest_aliases,
            source_kind="NEXUS PUBLIC_ONLY",
            source_id=src_id,
            make_raw="EXEED",
            model_raw=m_ascii,
            generation_raw="CN Spec",
            variant_raw=label,
            trim_raw=clean_str(pr_obj.get("trim")) if isinstance(pr_obj, dict) else None,
            model_year=2026,
            powertrain_raw=pt,
            drivetrain_raw="AWD" if ("reev_awd" in sp_raw or "bev_awd" in sp_raw) else None,
            body_style_raw=None,
            specs=specs,
            market_obs=mo,
            evidence_flags=flags,
            confidence="nexus_research",
        )
        if not entry:
            continue
        stats["exeed_300_configs_ingested"] += 1
        # Keep China CLTC range distinct from WLTP via scoped spec_assertions
        for rk in ("cltc_electric_only_km", "cltc_range_km", "cltc_combined_km"):
            rval = sp_raw.get(rk)
            if isinstance(rval, (int, float)):
                a = {"field": f"cn_{rk}", "value": float(rval), "source_kind": "NEXUS #300 (CN CLTC)", "source_id": src_id}
                if a not in entry["spec_assertions"]:
                    entry["spec_assertions"].append(a)

    return extra_obs, stats


def integrate_r_int_010(
    store: dict[str, dict[str, Any]],
    manifest_aliases: dict[tuple[str, str], str],
    raw_counts: Counter[str],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Integrate R-INT-010: XPENG B003 (c9a0615: B002 correction addendum + G9L variants)
    and MG Europe B001 (a9d9208: MG4 Urban / MGS5 EV / MG HS PHEV / IM5 DE prices).

    Self-contained helper: consumes only the verified PUBLIC_ONLY records of
    ``rosetta_r_int_010_digest.json`` (built by scripts/audit_and_digest_r_int_010.py directly
    from the pinned git objects). Missing values stay null (no null-to-zero coercion), the
    R-INT-008 digest artifacts are never altered, and existing specs are only filled when
    currently null - corroborating values are recorded as additional spec_assertions.
    """
    if not ROSETTA_R_INT_010_DIGEST_PATH.exists():
        return [], {"enabled": False}

    dig = json.loads(ROSETTA_R_INT_010_DIGEST_PATH.read_text(encoding="utf-8"))
    stats: dict[str, Any] = {
        "enabled": True,
        "digest_scope": dig.get("scope"),
        "b002_corrections_applied": 0,
        "b002_correction_configs_touched": 0,
        "xpeng_g9l_variants_ingested": 0,
        "mg_b001_configs_enriched": 0,
        "mg_b001_configs_added": 0,
        "mg_b001_targets_missing": 0,
    }
    correction_src = "R-INT-010:c9a0615:b002-correction-addendum"
    touched_all: set[str] = set()

    def _get_entry(target: str) -> dict[str, Any] | None:
        entries = _get_entries(target)
        return entries[0] if len(entries) == 1 else None

    def _get_entries(target: str) -> list[dict[str, Any]]:
        if target in store:
            return [store[target]]
        return [e for cid, e in store.items() if cid.startswith(target)]

    def _add_notice(entry: dict[str, Any], source_id: str, reason: str) -> None:
        qn = {"source_id": source_id, "reason": reason}
        if qn not in entry["quarantine_notices"]:
            entry["quarantine_notices"].append(qn)

    def _add_flag(entry: dict[str, Any], flag: str) -> None:
        if flag not in entry["evidence_flags"]:
            entry["evidence_flags"].append(flag)

    def _add_assertion(entry: dict[str, Any], field: str, value: Any, source_kind: str, source_id: str) -> None:
        if value is None:
            return
        a = {"field": field, "value": float(value), "source_kind": source_kind, "source_id": source_id}
        if a not in entry["spec_assertions"]:
            entry["spec_assertions"].append(a)

    # 1. XPENG B002 corrections (B003 visual-render addendum, authoritative over B002 values)
    for corr in (dig.get("xpeng_b002_corrections") or {}).get("corrections", []):
        integ = corr.get("integration") or {}
        applied = False
        for target in integ.get("targets", []):
            for entry in _get_entries(target):
                if entry is None:
                    continue
                for spec_field, val in (integ.get("spec_updates") or {}).items():
                    if val is None:
                        continue
                    old = entry["specs"].get(spec_field)
                    if old is None or abs(float(old) - float(val)) > 1e-9:
                        entry["specs"][spec_field] = val
                        entry["spec_provenance"][spec_field] = correction_src
                        entry.setdefault("_spec_ranks", {})[spec_field] = 99
                for sup in integ.get("supersede_assertions") or []:
                    sup_field = sup.get("field")
                    sup_value = sup.get("value")
                    sup_prefix = str(sup.get("source_prefix") or "NEXUS-301:")
                    entry["spec_assertions"] = [
                        a for a in entry["spec_assertions"]
                        if not (
                            a.get("field") == sup_field
                            and a.get("value") is not None
                            and sup_value is not None
                            and abs(float(a["value"]) - float(sup_value)) <= 1e-9
                            and str(a.get("source_id", "")).startswith(sup_prefix)
                        )
                    ]
                for a_field, a_val in (integ.get("assertion_updates") or {}).items():
                    _add_assertion(entry, a_field, a_val, "NEXUS B003 correction addendum", correction_src)
                for fl in integ.get("flags") or []:
                    _add_flag(entry, fl)
                _add_flag(entry, "XPENG_B003_B002_CORRECTION_APPLIED")
                if integ.get("notice"):
                    _add_notice(entry, correction_src, integ["notice"])
                if corr.get("evidence"):
                    _add_notice(entry, correction_src + ":evidence", corr["evidence"])
                touched_all.add(entry["config_id"])
                applied = True
        if applied:
            stats["b002_corrections_applied"] += 1
            raw_counts["r_int_010_b002_corrections"] += 1
    stats["b002_correction_configs_touched"] = len(touched_all)

    # 2. XPENG G9L variants (B003 newsroom, provisional WLTP consumption flagged)
    for rec in dig.get("xpeng_g9l_variants", []):
        integ = rec.get("integration") or {}
        src_id = f"R-INT-010:c9a0615:xpeng-europe-b003:{rec.get('source_id')}"
        specs = make_empty_specs()
        for k, v in (integ.get("specs") or {}).items():
            if v is not None and k in specs:
                specs[k] = v
        market_obs = None
        for m in integ.get("market_observations") or []:
            market_obs = {**m, "source_id": src_id}
        entry = add_observation_to_store(
            store,
            manifest_aliases,
            source_kind="RESEARCH PACKET PUBLIC_ONLY",
            source_id=src_id,
            make_raw=rec.get("make") or "XPeng",
            model_raw=rec.get("model") or "G9L",
            generation_raw=rec.get("generation"),
            variant_raw=integ.get("variant_raw"),
            trim_raw=None,
            model_year=integ.get("model_year"),
            powertrain_raw=integ.get("powertrain"),
            drivetrain_raw=integ.get("drivetrain"),
            body_style_raw=None,
            specs=specs,
            market_obs=market_obs,
            evidence_flags=list(integ.get("flags") or []),
            confidence="nexus_research",
        )
        if not entry:
            continue
        at_mo = integ.get("at_market_observation")
        if integ.get("attach_at_from_price") and at_mo:
            add_observation_to_store(
                store,
                manifest_aliases,
                source_kind="RESEARCH PACKET PUBLIC_ONLY",
                source_id=src_id,
                make_raw=rec.get("make") or "XPeng",
                model_raw=rec.get("model") or "G9L",
                generation_raw=rec.get("generation"),
                variant_raw=integ.get("variant_raw"),
                trim_raw=None,
                model_year=integ.get("model_year"),
                powertrain_raw=integ.get("powertrain"),
                drivetrain_raw=integ.get("drivetrain"),
                body_style_raw=None,
                specs=make_empty_specs(),
                market_obs={**at_mo, "source_id": src_id},
                confidence="nexus_research",
            )
        for a_field, a_val in (integ.get("assertions") or {}).items():
            _add_assertion(entry, a_field, a_val, "RESEARCH PACKET PUBLIC_ONLY", src_id)
        for reason in integ.get("notices") or []:
            _add_notice(entry, src_id, reason)
        raw_counts["r_int_010_g9l_variants"] += 1
        stats["xpeng_g9l_variants_ingested"] += 1

    # 3. MG Europe B001 (MG4 Urban tech tables, MGS5 EV partial, HS PHEV, IM5 DE prices)
    for rec in dig.get("mg_b001_observations", []):
        oid = rec.get("observation_id")
        src_id = f"R-INT-010:a9d9208:mg-europe-b001:{oid}"
        for tint in rec.get("target_integrations") or []:
            entry = store.get(tint.get("config_id"))
            if entry is None:
                stats["mg_b001_targets_missing"] += 1
                continue
            if src_id not in entry["provenance"]:
                entry["provenance"].append(src_id)
            if "RESEARCH PACKET PUBLIC_ONLY" not in entry["source_kinds"]:
                entry["source_kinds"].append("RESEARCH PACKET PUBLIC_ONLY")
            for k, v in (tint.get("specs_fill") or {}).items():
                if v is None or k not in entry["specs"]:
                    continue
                if entry["specs"].get(k) is None:
                    entry["specs"][k] = v
                    entry["spec_provenance"][k] = src_id
                    entry.setdefault("_spec_ranks", {})[k] = 99
                _add_assertion(entry, k, v, "RESEARCH PACKET PUBLIC_ONLY", src_id)
            for a_field, a_val in (tint.get("assertions") or {}).items():
                _add_assertion(entry, a_field, a_val, "RESEARCH PACKET PUBLIC_ONLY", src_id)
            for fl in tint.get("flags") or []:
                _add_flag(entry, fl)
            for reason in tint.get("notices") or []:
                _add_notice(entry, src_id, reason)
            stats["mg_b001_configs_enriched"] += 1
            raw_counts["r_int_010_mg_b001_records"] += 1
        for nc in rec.get("add_as_new_configs") or []:
            specs = make_empty_specs()
            for k, v in (nc.get("specs") or {}).items():
                if v is not None and k in specs:
                    specs[k] = v
            mo = None
            if nc.get("market_observation"):
                mo = {**nc["market_observation"], "source_id": src_id}
            entry = add_observation_to_store(
                store,
                manifest_aliases,
                source_kind="RESEARCH PACKET PUBLIC_ONLY",
                source_id=src_id,
                make_raw="MG",
                model_raw=nc.get("model_raw") or "IM5",
                generation_raw=nc.get("generation_raw"),
                variant_raw=nc.get("variant_raw"),
                trim_raw=None,
                model_year=nc.get("model_year"),
                powertrain_raw=nc.get("powertrain"),
                drivetrain_raw=nc.get("drivetrain"),
                body_style_raw=None,
                specs=specs,
                market_obs=mo,
                evidence_flags=list(nc.get("flags") or []),
                confidence="nexus_research",
            )
            if not entry:
                continue
            for a_field, a_val in (nc.get("assertions") or {}).items():
                _add_assertion(entry, a_field, a_val, "RESEARCH PACKET PUBLIC_ONLY", src_id)
            for reason in nc.get("notices") or []:
                _add_notice(entry, src_id, reason)
            stats["mg_b001_configs_added"] += 1
            raw_counts["r_int_010_mg_b001_records"] += 1

    return [], stats


def integrate_r_int_012(
    store: dict[str, dict[str, Any]],
    manifest_aliases: dict[tuple[str, str], str],
    raw_counts: Counter[str],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Integrate independently audited R-INT-012 NEXUS #304-#313 configurations and staged identifiers."""
    stats: dict[str, Any] = {
        "present": False,
        "independent_reviewer": None,
        "packets_processed": 0,
        "configs_ingested": 0,
        "active_ingested": 0,
        "historical_ingested": 0,
        "market_observations_ingested": 0,
        "staged_identifier_observations": 0,
    }
    if not ROSETTA_R_INT_012_DIGEST_PATH.exists():
        return [], stats
    dig = json.loads(ROSETTA_R_INT_012_DIGEST_PATH.read_text(encoding="utf-8"))
    if dig.get("independent_of_submitter") is not True:
        raise ValueError("R-INT-012 digest refused: independent_of_submitter must be true")

    stats["present"] = True
    stats["independent_reviewer"] = dig.get("independent_reviewer")
    stats["packets_processed"] = len(dig.get("packet_receipts") or [])

    def _add_notice(entry: dict[str, Any], source_id: str, reason: str) -> None:
        qn = {"source_id": source_id, "reason": reason}
        if qn not in entry["quarantine_notices"]:
            entry["quarantine_notices"].append(qn)

    def _add_flag(entry: dict[str, Any], flag: str) -> None:
        if flag not in entry["evidence_flags"]:
            entry["evidence_flags"].append(flag)

    def _add_assertion(entry: dict[str, Any], field: str, value: Any, source_kind: str, source_id: str) -> None:
        if value is None:
            return
        a = {"field": field, "value": float(value), "source_kind": source_kind, "source_id": source_id}
        if a not in entry["spec_assertions"]:
            entry["spec_assertions"].append(a)

    for rec in dig.get("records") or []:
        src_id = rec.get("source_id") or f"NEXUS-{rec.get('nexus_issue')}:{rec.get('research_id')}"
        specs = make_empty_specs()
        for k, v in (rec.get("specs") or {}).items():
            if v is not None and k in specs:
                specs[k] = v
        mos = list(rec.get("market_observations") or [])
        first_mo = {**mos[0], "source_id": mos[0].get("source_id") or src_id} if mos else None
        entry = add_observation_to_store(
            store,
            manifest_aliases,
            source_kind="RESEARCH PACKET PUBLIC_ONLY",
            source_id=src_id,
            make_raw=rec.get("make"),
            model_raw=rec.get("model_raw"),
            generation_raw=rec.get("generation_raw"),
            variant_raw=rec.get("variant_raw"),
            trim_raw=None,
            model_year=rec.get("model_year"),
            powertrain_raw=rec.get("powertrain"),
            drivetrain_raw=rec.get("drivetrain"),
            body_style_raw=None,
            specs=specs,
            market_obs=first_mo,
            evidence_flags=list(rec.get("flags") or []),
            confidence="nexus_research",
        )
        if not entry:
            continue
        for extra_mo in mos[1:]:
            add_observation_to_store(
                store,
                manifest_aliases,
                source_kind="RESEARCH PACKET PUBLIC_ONLY",
                source_id=src_id,
                make_raw=rec.get("make"),
                model_raw=rec.get("model_raw"),
                generation_raw=rec.get("generation_raw"),
                variant_raw=rec.get("variant_raw"),
                trim_raw=None,
                model_year=rec.get("model_year"),
                powertrain_raw=rec.get("powertrain"),
                drivetrain_raw=rec.get("drivetrain"),
                body_style_raw=None,
                specs=make_empty_specs(),
                market_obs={**extra_mo, "source_id": extra_mo.get("source_id") or src_id},
                evidence_flags=list(rec.get("flags") or []),
                confidence="nexus_research",
            )
        for a_field, a_val in (rec.get("assertions") or {}).items():
            _add_assertion(entry, a_field, a_val, "RESEARCH PACKET PUBLIC_ONLY", src_id)
        for fl in rec.get("flags") or []:
            _add_flag(entry, fl)
        for notice in rec.get("notices") or []:
            _add_notice(entry, src_id, notice)

        stats["configs_ingested"] += 1
        if rec.get("lifecycle_status") == "active":
            stats["active_ingested"] += 1
        else:
            stats["historical_ingested"] += 1
        stats["market_observations_ingested"] += len(mos)
        raw_counts["r_int_012_records"] += 1

    staged_obs = list(dig.get("staged_identifier_observations") or [])
    stats["staged_identifier_observations"] = len(staged_obs)
    raw_counts["r_int_012_staged_identifiers"] += len(staged_obs)
    return staged_obs, stats


def integrate_r_int_013(
    store: dict[str, dict[str, Any]],
    manifest_aliases: dict[tuple[str, str], str],
    raw_counts: Counter[str],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Integrate ROSETTA R-INT-013 reconciled records and enrichments (excluding #316 LOCAL_ONLY)."""
    stats: dict[str, Any] = {
        "present": False,
        "isolation_316_enforced": True,
        "configs_ingested": 0,
        "existing_configs_enriched": 0,
        "market_observations_ingested": 0,
        "duplicate_observations_prevented": 0,
    }
    if not ROSETTA_R_INT_013_DIGEST_PATH.exists():
        return [], stats
    dig = json.loads(ROSETTA_R_INT_013_DIGEST_PATH.read_text(encoding="utf-8"))
    if dig.get("independent_of_submitter") is not True:
        raise ValueError("R-INT-013 digest refused: independent_of_submitter must be true")
    iso = dig.get("isolation_316") or {}
    if not iso.get("isolated") or iso.get("database_integrated"):
        raise ValueError("R-INT-013 digest refused: NEXUS #316 must remain LOCAL_ONLY isolated")

    stats["present"] = True
    stats["duplicate_observations_prevented"] = int((dig.get("summary") or {}).get("duplicate_observations_prevented") or 0)

    def _add_notice(entry: dict[str, Any], source_id: str, reason: str) -> None:
        qn = {"source_id": source_id, "reason": reason}
        if qn not in entry["quarantine_notices"]:
            entry["quarantine_notices"].append(qn)

    def _add_flag(entry: dict[str, Any], flag: str) -> None:
        if flag not in entry["evidence_flags"]:
            entry["evidence_flags"].append(flag)

    def _add_assertion(entry: dict[str, Any], field: str, value: Any, source_kind: str, source_id: str) -> None:
        if value is None:
            return
        a = {"field": field, "value": float(value), "source_kind": source_kind, "source_id": source_id}
        if a not in entry["spec_assertions"]:
            entry["spec_assertions"].append(a)

    # 1. Enrich existing configurations (Gemini #317, PR #322/#323, Ford existing)
    enriched_targets: set[str] = set()
    for patch in dig.get("enrichments") or []:
        tcid = patch.get("target_config_id")
        entry = store.get(tcid)
        if entry is None:
            continue
        src_id = patch.get("source_id") or "ROSETTA-R-INT-013"
        if src_id not in entry["provenance"]:
            entry["provenance"].append(src_id)
        if "RESEARCH PACKET PUBLIC_ONLY" not in entry["source_kinds"]:
            entry["source_kinds"].append("RESEARCH PACKET PUBLIC_ONLY")
        for k, v in (patch.get("specs_fill") or {}).items():
            if v is None or k not in entry["specs"]:
                continue
            if entry["specs"].get(k) is None:
                entry["specs"][k] = v
                entry["spec_provenance"][k] = src_id
                entry.setdefault("_spec_ranks", {})[k] = 99
            _add_assertion(entry, k, v, "RESEARCH PACKET PUBLIC_ONLY", src_id)
        for a_field, a_val in (patch.get("assertions") or {}).items():
            _add_assertion(entry, a_field, a_val, "RESEARCH PACKET PUBLIC_ONLY", src_id)
        for mo in patch.get("market_observations") or []:
            if not mo or mo.get("price_value") is None:
                continue
            sid = mo.get("source_id") or src_id
            mo_clean = {
                **mo,
                "source_id": sid,
                "source_ids": mo.get("source_ids") or [sid],
            }
            dup = any(
                m.get("market") == mo_clean.get("market")
                and m.get("price_value") == mo_clean.get("price_value")
                and (sid in (m.get("source_ids") or []) or m.get("source_id") == sid)
                for m in entry["market_observations"]
            )
            if not dup:
                entry["market_observations"].append(mo_clean)
                stats["market_observations_ingested"] += 1
        for fl in patch.get("flags") or []:
            _add_flag(entry, fl)
        for notice in patch.get("notices") or []:
            _add_notice(entry, src_id, notice)
        enriched_targets.add(tcid)
        raw_counts["r_int_013_enrichments"] += 1

    stats["existing_configs_enriched"] = len(enriched_targets)

    # 2. Add reconciled unique configurations (Qwen #320 baseline + OMODA 5 EV)
    ingested_cids: set[str] = set()
    for rec in dig.get("records") or []:
        src_id = rec.get("source_id") or "ROSETTA-R-INT-013"
        specs = make_empty_specs()
        for k, v in (rec.get("specs") or {}).items():
            if v is not None and k in specs:
                specs[k] = v
        mos = list(rec.get("market_observations") or [])
        first_mo = {**mos[0], "source_id": mos[0].get("source_id") or src_id} if mos else None
        entry = add_observation_to_store(
            store,
            manifest_aliases,
            source_kind="RESEARCH PACKET PUBLIC_ONLY",
            source_id=src_id,
            make_raw=rec.get("make"),
            model_raw=rec.get("model_raw"),
            generation_raw=rec.get("generation_raw"),
            variant_raw=rec.get("variant_raw"),
            trim_raw=None,
            model_year=rec.get("model_year"),
            powertrain_raw=rec.get("powertrain"),
            drivetrain_raw=rec.get("drivetrain"),
            body_style_raw=None,
            specs=specs,
            market_obs=first_mo,
            evidence_flags=list(rec.get("flags") or []),
            confidence="nexus_research",
        )
        if not entry:
            continue
        for extra_mo in mos[1:]:
            add_observation_to_store(
                store,
                manifest_aliases,
                source_kind="RESEARCH PACKET PUBLIC_ONLY",
                source_id=src_id,
                make_raw=rec.get("make"),
                model_raw=rec.get("model_raw"),
                generation_raw=rec.get("generation_raw"),
                variant_raw=rec.get("variant_raw"),
                trim_raw=None,
                model_year=rec.get("model_year"),
                powertrain_raw=rec.get("powertrain"),
                drivetrain_raw=rec.get("drivetrain"),
                body_style_raw=None,
                specs=make_empty_specs(),
                market_obs={**extra_mo, "source_id": extra_mo.get("source_id") or src_id},
                evidence_flags=list(rec.get("flags") or []),
                confidence="nexus_research",
            )
        for a_field, a_val in (rec.get("assertions") or {}).items():
            _add_assertion(entry, a_field, a_val, "RESEARCH PACKET PUBLIC_ONLY", src_id)
        for fl in rec.get("flags") or []:
            _add_flag(entry, fl)
        for notice in rec.get("notices") or []:
            _add_notice(entry, src_id, notice)
        ingested_cids.add(entry["config_id"])
        stats["market_observations_ingested"] += len(mos)
        raw_counts["r_int_013_records"] += 1

    stats["configs_ingested"] = len(ingested_cids)
    return [], stats


def integrate_r_int_014(
    store: dict[str, dict[str, Any]],
    manifest_aliases: dict[tuple[str, str], str],
    raw_counts: Counter[str],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Integrate ROSETTA R-INT-014 mainstream reconciliation, UVP corrections, and statutory assertions."""
    stats: dict[str, Any] = {
        "present": False,
        "configs_ingested": 0,
        "existing_configs_enriched": 0,
        "market_observations_ingested": 0,
        "duplicate_observations_prevented": 0,
    }
    if not ROSETTA_R_INT_014_DIGEST_PATH.exists():
        return [], stats
    dig = json.loads(ROSETTA_R_INT_014_DIGEST_PATH.read_text(encoding="utf-8"))
    if dig.get("independent_of_submitter") is not True:
        raise ValueError("R-INT-014 digest refused: independent_of_submitter must be true")

    stats["present"] = True
    stats["duplicate_observations_prevented"] = int((dig.get("summary") or {}).get("duplicate_observations_prevented") or 0)

    def _add_notice(entry: dict[str, Any], source_id: str, reason: str) -> None:
        qn = {"source_id": source_id, "reason": reason}
        if qn not in entry["quarantine_notices"]:
            entry["quarantine_notices"].append(qn)

    def _add_flag(entry: dict[str, Any], flag: str) -> None:
        if flag not in entry["evidence_flags"]:
            entry["evidence_flags"].append(flag)

    def _add_assertion(entry: dict[str, Any], field: str, value: Any, source_kind: str, source_id: str) -> None:
        if value is None:
            return
        a = {"field": field, "value": float(value), "source_kind": source_kind, "source_id": source_id}
        if a not in entry["spec_assertions"]:
            entry["spec_assertions"].append(a)

    enriched_targets: set[str] = set()
    for patch in dig.get("enrichments") or []:
        tcid = patch.get("target_config_id")
        entry = store.get(tcid)
        if entry is None:
            continue
        src_id = patch.get("source_id") or "ROSETTA-R-INT-014"
        if src_id not in entry["provenance"]:
            entry["provenance"].append(src_id)
        if "RESEARCH PACKET PUBLIC_ONLY" not in entry["source_kinds"]:
            entry["source_kinds"].append("RESEARCH PACKET PUBLIC_ONLY")
        for k, v in (patch.get("specs_fill") or {}).items():
            if v is None or k not in entry["specs"]:
                continue
            if entry["specs"].get(k) is None:
                entry["specs"][k] = v
                entry["spec_provenance"][k] = src_id
                entry.setdefault("_spec_ranks", {})[k] = 99
            _add_assertion(entry, k, v, "RESEARCH PACKET PUBLIC_ONLY", src_id)
        for a_field, a_val in (patch.get("assertions") or {}).items():
            _add_assertion(entry, a_field, a_val, "RESEARCH PACKET PUBLIC_ONLY", src_id)
        for mo in patch.get("market_observations") or []:
            if not mo or mo.get("price_value") is None:
                continue
            sid = mo.get("source_id") or src_id
            mo_clean = {**mo, "source_id": sid, "source_ids": mo.get("source_ids") or [sid]}
            dup = any(
                m.get("market") == mo_clean.get("market")
                and m.get("price_value") == mo_clean.get("price_value")
                for m in entry["market_observations"]
            )
            if not dup:
                entry["market_observations"].append(mo_clean)
                stats["market_observations_ingested"] += 1
        for fl in patch.get("flags") or []:
            _add_flag(entry, fl)
        for notice in patch.get("notices") or []:
            _add_notice(entry, src_id, notice)
        enriched_targets.add(tcid)
        raw_counts["r_int_014_enrichments"] += 1

    stats["existing_configs_enriched"] = len(enriched_targets)

    ingested_cids: set[str] = set()
    for rec in dig.get("records") or []:
        src_id = rec.get("source_id") or "ROSETTA-R-INT-014"
        specs = make_empty_specs()
        for k, v in (rec.get("specs") or {}).items():
            if v is not None and k in specs:
                specs[k] = v
        mos = list(rec.get("market_observations") or [])
        first_mo = {**mos[0], "source_id": mos[0].get("source_id") or src_id} if mos else None
        entry = add_observation_to_store(
            store,
            manifest_aliases,
            source_kind="RESEARCH PACKET PUBLIC_ONLY",
            source_id=src_id,
            make_raw=rec.get("make"),
            model_raw=rec.get("model_raw"),
            generation_raw=rec.get("generation_raw"),
            variant_raw=rec.get("variant_raw"),
            trim_raw=None,
            model_year=rec.get("model_year"),
            powertrain_raw=rec.get("powertrain"),
            drivetrain_raw=rec.get("drivetrain"),
            body_style_raw=rec.get("body_style"),
            specs=specs,
            market_obs=first_mo,
            evidence_flags=list(rec.get("flags") or []),
            confidence="nexus_research",
        )
        if not entry:
            continue
        for extra_mo in mos[1:]:
            add_observation_to_store(
                store,
                manifest_aliases,
                source_kind="RESEARCH PACKET PUBLIC_ONLY",
                source_id=src_id,
                make_raw=rec.get("make"),
                model_raw=rec.get("model_raw"),
                generation_raw=rec.get("generation_raw"),
                variant_raw=rec.get("variant_raw"),
                trim_raw=None,
                model_year=rec.get("model_year"),
                powertrain_raw=rec.get("powertrain"),
                drivetrain_raw=rec.get("drivetrain"),
                body_style_raw=rec.get("body_style"),
                specs=make_empty_specs(),
                market_obs={**extra_mo, "source_id": extra_mo.get("source_id") or src_id},
                evidence_flags=list(rec.get("flags") or []),
                confidence="nexus_research",
            )
        for a_field, a_val in (rec.get("assertions") or {}).items():
            _add_assertion(entry, a_field, a_val, "RESEARCH PACKET PUBLIC_ONLY", src_id)
        for fl in rec.get("flags") or []:
            _add_flag(entry, fl)
        for notice in rec.get("notices") or []:
            _add_notice(entry, src_id, notice)
        ingested_cids.add(entry["config_id"])
        stats["market_observations_ingested"] += len(mos)
        raw_counts["r_int_014_records"] += 1

    stats["configs_ingested"] = len(ingested_cids)
    return [], stats


def integrate_r_int_015(
    store: dict[str, dict[str, Any]],
    manifest_aliases: dict[tuple[str, str], str],
    raw_counts: Counter[str],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Integrate ROSETTA R-INT-015 BYD/Forthing records (excluding Dongfeng Mage AT/DE unconfirmed)."""
    stats: dict[str, Any] = {
        "present": False,
        "configs_ingested": 0,
        "market_observations_ingested": 0,
        "duplicate_or_availability_rows_prevented": 0,
        "market_status_exceptions_count": 0,
    }
    if not ROSETTA_R_INT_015_DIGEST_PATH.exists():
        return [], stats
    dig = json.loads(ROSETTA_R_INT_015_DIGEST_PATH.read_text(encoding="utf-8"))
    if dig.get("independent_of_submitter") is not True:
        raise ValueError("R-INT-015 digest refused: independent_of_submitter must be true")

    stats["present"] = True
    stats["duplicate_or_availability_rows_prevented"] = int(
        (dig.get("summary") or {}).get("duplicate_or_availability_rows_prevented") or 0
    )
    stats["market_status_exceptions_count"] = len(dig.get("market_status_exceptions") or [])

    def _add_notice(entry: dict[str, Any], source_id: str, reason: str) -> None:
        qn = {"source_id": source_id, "reason": reason}
        if qn not in entry["quarantine_notices"]:
            entry["quarantine_notices"].append(qn)

    def _add_flag(entry: dict[str, Any], flag: str) -> None:
        if flag not in entry["evidence_flags"]:
            entry["evidence_flags"].append(flag)

    def _add_assertion(entry: dict[str, Any], field: str, value: Any, source_kind: str, source_id: str) -> None:
        if value is None:
            return
        a = {"field": field, "value": float(value), "source_kind": source_kind, "source_id": source_id}
        if a not in entry["spec_assertions"]:
            entry["spec_assertions"].append(a)

    ingested_cids: set[str] = set()
    for rec in dig.get("records") or []:
        src_id = rec.get("source_id") or "ROSETTA-R-INT-015"
        specs = make_empty_specs()
        for k, v in (rec.get("specs") or {}).items():
            if v is not None and k in specs:
                specs[k] = v
        mos = list(rec.get("market_observations") or [])
        first_mo = {**mos[0], "source_id": mos[0].get("source_id") or src_id} if mos else None
        entry = add_observation_to_store(
            store,
            manifest_aliases,
            source_kind="RESEARCH PACKET PUBLIC_ONLY",
            source_id=src_id,
            make_raw=rec.get("make"),
            model_raw=rec.get("model_raw"),
            generation_raw=rec.get("generation_raw"),
            variant_raw=rec.get("variant_raw"),
            trim_raw=None,
            model_year=rec.get("model_year"),
            powertrain_raw=rec.get("powertrain"),
            drivetrain_raw=rec.get("drivetrain"),
            body_style_raw=None,
            specs=specs,
            market_obs=first_mo,
            evidence_flags=list(rec.get("flags") or []),
            confidence="nexus_research",
        )
        if not entry:
            continue
        for extra_mo in mos[1:]:
            add_observation_to_store(
                store,
                manifest_aliases,
                source_kind="RESEARCH PACKET PUBLIC_ONLY",
                source_id=src_id,
                make_raw=rec.get("make"),
                model_raw=rec.get("model_raw"),
                generation_raw=rec.get("generation_raw"),
                variant_raw=rec.get("variant_raw"),
                trim_raw=None,
                model_year=rec.get("model_year"),
                powertrain_raw=rec.get("powertrain"),
                drivetrain_raw=rec.get("drivetrain"),
                body_style_raw=None,
                specs=make_empty_specs(),
                market_obs={**extra_mo, "source_id": extra_mo.get("source_id") or src_id},
                evidence_flags=list(rec.get("flags") or []),
                confidence="nexus_research",
            )
        for a_field, a_val in (rec.get("assertions") or {}).items():
            _add_assertion(entry, a_field, a_val, "RESEARCH PACKET PUBLIC_ONLY", src_id)
        for fl in rec.get("flags") or []:
            _add_flag(entry, fl)
        for notice in rec.get("notices") or []:
            _add_notice(entry, src_id, notice)
        ingested_cids.add(entry["config_id"])
        stats["market_observations_ingested"] += len(mos)
        raw_counts["r_int_015_records"] += 1

    stats["configs_ingested"] = len(ingested_cids)
    return [], stats


def integrate_r_int_016(
    store: dict[str, dict[str, Any]],
    manifest_aliases: dict[tuple[str, str], str],
    raw_counts: Counter[str],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Integrate ROSETTA R-INT-016 verified DE GVW/UVP promotions and public FIRST100 gap closures."""
    stats: dict[str, Any] = {
        "present": False,
        "configs_ingested": 0,
        "existing_configs_enriched": 0,
        "market_observations_ingested": 0,
        "market_status_exceptions_count": 0,
    }
    if not ROSETTA_R_INT_016_DIGEST_PATH.exists():
        return [], stats
    dig = json.loads(ROSETTA_R_INT_016_DIGEST_PATH.read_text(encoding="utf-8"))
    if dig.get("independent_of_submitter") is not True:
        raise ValueError("R-INT-016 digest refused: independent_of_submitter must be true")

    stats["present"] = True
    stats["market_status_exceptions_count"] = len(dig.get("market_status_exceptions") or [])

    def _add_notice(entry: dict[str, Any], source_id: str, reason: str) -> None:
        qn = {"source_id": source_id, "reason": reason}
        if qn not in entry["quarantine_notices"]:
            entry["quarantine_notices"].append(qn)

    def _add_flag(entry: dict[str, Any], flag: str) -> None:
        if flag not in entry["evidence_flags"]:
            entry["evidence_flags"].append(flag)

    def _add_assertion(entry: dict[str, Any], field: str, value: Any, source_kind: str, source_id: str) -> None:
        if value is None:
            return
        a = {"field": field, "value": float(value), "source_kind": source_kind, "source_id": source_id}
        if a not in entry["spec_assertions"]:
            entry["spec_assertions"].append(a)

    enriched_targets: set[str] = set()
    for patch in dig.get("enrichments") or []:
        tcid = patch.get("target_config_id")
        entry = store.get(tcid)
        if entry is None:
            continue
        src_id = patch.get("source_id") or "ROSETTA-R-INT-016"
        if src_id not in entry["provenance"]:
            entry["provenance"].append(src_id)
        if "RESEARCH PACKET PUBLIC_ONLY" not in entry["source_kinds"]:
            entry["source_kinds"].append("RESEARCH PACKET PUBLIC_ONLY")
        for k, v in (patch.get("specs_fill") or {}).items():
            if v is None or k not in entry["specs"]:
                continue
            if entry["specs"].get(k) is None:
                entry["specs"][k] = v
                entry["spec_provenance"][k] = src_id
                entry.setdefault("_spec_ranks", {})[k] = 99
            _add_assertion(entry, k, v, "RESEARCH PACKET PUBLIC_ONLY", src_id)
        for a_field, a_val in (patch.get("assertions") or {}).items():
            _add_assertion(entry, a_field, a_val, "RESEARCH PACKET PUBLIC_ONLY", src_id)
        for mo in patch.get("market_observations") or []:
            if not mo or mo.get("price_value") is None:
                continue
            sid = mo.get("source_id") or src_id
            mo_clean = {**mo, "source_id": sid, "source_ids": mo.get("source_ids") or [sid]}
            dup = any(
                m.get("market") == mo_clean.get("market")
                and m.get("price_value") == mo_clean.get("price_value")
                for m in entry["market_observations"]
            )
            if not dup:
                entry["market_observations"].append(mo_clean)
                stats["market_observations_ingested"] += 1
        for fl in patch.get("flags") or []:
            _add_flag(entry, fl)
        for notice in patch.get("notices") or []:
            _add_notice(entry, src_id, notice)
        enriched_targets.add(tcid)
        raw_counts["r_int_016_enrichments"] += 1

    stats["existing_configs_enriched"] = len(enriched_targets)

    ingested_cids: set[str] = set()
    for rec in dig.get("records") or []:
        src_id = rec.get("source_id") or "ROSETTA-R-INT-016"
        specs = make_empty_specs()
        for k, v in (rec.get("specs") or {}).items():
            if v is not None and k in specs:
                specs[k] = v
        mos = list(rec.get("market_observations") or [])
        first_mo = {**mos[0], "source_id": mos[0].get("source_id") or src_id} if mos else None
        entry = add_observation_to_store(
            store,
            manifest_aliases,
            source_kind="RESEARCH PACKET PUBLIC_ONLY",
            source_id=src_id,
            make_raw=rec.get("make"),
            model_raw=rec.get("model_raw"),
            generation_raw=rec.get("generation_raw"),
            variant_raw=rec.get("variant_raw"),
            trim_raw=None,
            model_year=rec.get("model_year"),
            powertrain_raw=rec.get("powertrain"),
            drivetrain_raw=rec.get("drivetrain"),
            body_style_raw=rec.get("body_style"),
            specs=specs,
            market_obs=first_mo,
            evidence_flags=list(rec.get("flags") or []),
            confidence="nexus_research",
        )
        if not entry:
            continue
        for extra_mo in mos[1:]:
            add_observation_to_store(
                store,
                manifest_aliases,
                source_kind="RESEARCH PACKET PUBLIC_ONLY",
                source_id=src_id,
                make_raw=rec.get("make"),
                model_raw=rec.get("model_raw"),
                generation_raw=rec.get("generation_raw"),
                variant_raw=rec.get("variant_raw"),
                trim_raw=None,
                model_year=rec.get("model_year"),
                powertrain_raw=rec.get("powertrain"),
                drivetrain_raw=rec.get("drivetrain"),
                body_style_raw=rec.get("body_style"),
                specs=make_empty_specs(),
                market_obs={**extra_mo, "source_id": extra_mo.get("source_id") or src_id},
                evidence_flags=list(rec.get("flags") or []),
                confidence="nexus_research",
            )
        for a_field, a_val in (rec.get("assertions") or {}).items():
            _add_assertion(entry, a_field, a_val, "RESEARCH PACKET PUBLIC_ONLY", src_id)
        for fl in rec.get("flags") or []:
            _add_flag(entry, fl)
        for notice in rec.get("notices") or []:
            _add_notice(entry, src_id, notice)
        ingested_cids.add(entry["config_id"])
        stats["market_observations_ingested"] += len(mos)
        raw_counts["r_int_016_records"] += 1

    stats["configs_ingested"] = len(ingested_cids)
    return [], stats


def integrate_r_int_017(
    store: dict[str, dict[str, Any]],
    manifest_aliases: dict[tuple[str, str], str],
    raw_counts: Counter[str],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Integrate ROSETTA R-INT-017 live primary-OEM gap-fill promotions and Ford DE MY2027.75 ladder."""
    stats: dict[str, Any] = {
        "present": False,
        "configs_ingested": 0,
        "existing_configs_enriched": 0,
        "market_observations_ingested": 0,
        "market_status_exceptions_count": 0,
    }
    if not ROSETTA_R_INT_017_DIGEST_PATH.exists():
        return [], stats
    dig = json.loads(ROSETTA_R_INT_017_DIGEST_PATH.read_text(encoding="utf-8"))
    if dig.get("independent_of_submitter") is not True:
        raise ValueError("R-INT-017 digest refused: independent_of_submitter must be true")

    stats["present"] = True
    stats["market_status_exceptions_count"] = len(dig.get("market_status_exceptions") or [])

    def _add_notice(entry: dict[str, Any], source_id: str, reason: str) -> None:
        qn = {"source_id": source_id, "reason": reason}
        if qn not in entry["quarantine_notices"]:
            entry["quarantine_notices"].append(qn)

    def _add_flag(entry: dict[str, Any], flag: str) -> None:
        if flag not in entry["evidence_flags"]:
            entry["evidence_flags"].append(flag)

    def _add_assertion(entry: dict[str, Any], field: str, value: Any, source_kind: str, source_id: str) -> None:
        if value is None:
            return
        a = {"field": field, "value": float(value), "source_kind": source_kind, "source_id": source_id}
        if a not in entry["spec_assertions"]:
            entry["spec_assertions"].append(a)

    enriched_targets: set[str] = set()
    for patch in dig.get("enrichments") or []:
        tcid = patch.get("target_config_id")
        entry = store.get(tcid)
        if entry is None:
            continue
        src_id = patch.get("source_id") or "ROSETTA-R-INT-017"
        if src_id not in entry["provenance"]:
            entry["provenance"].append(src_id)
        if "RESEARCH PACKET PUBLIC_ONLY" not in entry["source_kinds"]:
            entry["source_kinds"].append("RESEARCH PACKET PUBLIC_ONLY")
        for k, v in (patch.get("specs_fill") or {}).items():
            if v is None or k not in entry["specs"]:
                continue
            if entry["specs"].get(k) is None:
                entry["specs"][k] = v
                entry["spec_provenance"][k] = src_id
                entry.setdefault("_spec_ranks", {})[k] = 99
            _add_assertion(entry, k, v, "RESEARCH PACKET PUBLIC_ONLY", src_id)
        for a_field, a_val in (patch.get("assertions") or {}).items():
            _add_assertion(entry, a_field, a_val, "RESEARCH PACKET PUBLIC_ONLY", src_id)
        for mo in patch.get("market_observations") or []:
            if not mo or mo.get("price_value") is None:
                continue
            sid = mo.get("source_id") or src_id
            mo_clean = {**mo, "source_id": sid, "source_ids": mo.get("source_ids") or [sid]}
            dup = any(
                m.get("market") == mo_clean.get("market")
                and m.get("price_value") == mo_clean.get("price_value")
                for m in entry["market_observations"]
            )
            if not dup:
                entry["market_observations"].append(mo_clean)
                stats["market_observations_ingested"] += 1
        for fl in patch.get("flags") or []:
            _add_flag(entry, fl)
        for notice in patch.get("notices") or []:
            _add_notice(entry, src_id, notice)
        enriched_targets.add(tcid)
        raw_counts["r_int_017_enrichments"] += 1

    stats["existing_configs_enriched"] = len(enriched_targets)

    ingested_cids: set[str] = set()
    for rec in dig.get("records") or []:
        src_id = rec.get("source_id") or "ROSETTA-R-INT-017"
        specs = make_empty_specs()
        for k, v in (rec.get("specs") or {}).items():
            if v is not None and k in specs:
                specs[k] = v
        mos = list(rec.get("market_observations") or [])
        first_mo = {**mos[0], "source_id": mos[0].get("source_id") or src_id} if mos else None
        entry = add_observation_to_store(
            store,
            manifest_aliases,
            source_kind="RESEARCH PACKET PUBLIC_ONLY",
            source_id=src_id,
            make_raw=rec.get("make"),
            model_raw=rec.get("model_raw"),
            generation_raw=rec.get("generation_raw"),
            variant_raw=rec.get("variant_raw"),
            trim_raw=None,
            model_year=rec.get("model_year"),
            powertrain_raw=rec.get("powertrain"),
            drivetrain_raw=rec.get("drivetrain"),
            body_style_raw=rec.get("body_style"),
            specs=specs,
            market_obs=first_mo,
            evidence_flags=list(rec.get("flags") or []),
            confidence="nexus_research",
        )
        if not entry:
            continue
        for extra_mo in mos[1:]:
            add_observation_to_store(
                store,
                manifest_aliases,
                source_kind="RESEARCH PACKET PUBLIC_ONLY",
                source_id=src_id,
                make_raw=rec.get("make"),
                model_raw=rec.get("model_raw"),
                generation_raw=rec.get("generation_raw"),
                variant_raw=rec.get("variant_raw"),
                trim_raw=None,
                model_year=rec.get("model_year"),
                powertrain_raw=rec.get("powertrain"),
                drivetrain_raw=rec.get("drivetrain"),
                body_style_raw=rec.get("body_style"),
                specs=make_empty_specs(),
                market_obs={**extra_mo, "source_id": extra_mo.get("source_id") or src_id},
                evidence_flags=list(rec.get("flags") or []),
                confidence="nexus_research",
            )
        for a_field, a_val in (rec.get("assertions") or {}).items():
            _add_assertion(entry, a_field, a_val, "RESEARCH PACKET PUBLIC_ONLY", src_id)
        for fl in rec.get("flags") or []:
            _add_flag(entry, fl)
        for notice in rec.get("notices") or []:
            _add_notice(entry, src_id, notice)
        ingested_cids.add(entry["config_id"])
        stats["market_observations_ingested"] += len(mos)
        raw_counts["r_int_017_records"] += 1

    stats["configs_ingested"] = len(ingested_cids)
    return [], stats


def link_rosetta_identifiers(
    configs_list: list[dict[str, Any]],
    manifest_aliases: dict[tuple[str, str], str],
    *,
    public_only_export: bool = False,
    local_code_obs: list[dict[str, Any]] | None = None,
    extra_code_obs: list[dict[str, Any]] | None = None,
    include_bulk_corpora: bool = True,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    """Attach eligible ROSETTA identifier observations (incl. frozen #314/#315/#316 bulk) without mutating vehicle specs/counts."""
    for cfg in configs_list:
        cfg["identifiers"] = []

    raw_observations: list[dict[str, Any]] = []
    if ROSETTA_OBS_PATH.exists():
        raw_observations.extend(copy.deepcopy(json.loads(ROSETTA_OBS_PATH.read_text(encoding="utf-8")).get("identifier_observations", [])))

    if local_code_obs and not public_only_export:
        raw_observations.extend(copy.deepcopy(local_code_obs))

    if extra_code_obs:
        raw_observations.extend(copy.deepcopy(extra_code_obs))

    bulk_meta: dict[str, Any] = {}
    if include_bulk_corpora and not public_only_export:
        bulk_rows, bulk_meta = irbc.load_all_bulk_corpora()
        raw_observations.extend(bulk_rows)

    # Mission 3 + R-INT-008 lossless accounting: 274 PR #314 EU standalone inputs vs distinct sub-TVVs
    eu_314_rows = [o for o in raw_observations if o.get("country") == "EU" and o.get("source_issue") == 314]
    eu_v1_keys = {
        (o.get("system"), o.get("raw_code"), (norm_make(o.get("make")) or "").lower(), (clean_str(o.get("model")) or "").lower(), (clean_str(o.get("variant")) or "").lower())
        for o in raw_observations if o.get("country") == "EU" and o.get("source_issue") is None
    }
    seen_314_eu5: set[tuple[Any, ...]] = set()
    seen_314_tvv: set[tuple[Any, ...]] = set()
    intra_314_exact_tvv_dups = 0
    intra_314_distinct_sub_tvv = 0
    overlap_with_v1 = 0
    net_new_314_eu = 0
    for r in eu_314_rows:
        k5 = (r.get("system"), clean_str(r.get("raw_code")), (norm_make(r.get("make")) or "").lower(), (clean_str(r.get("model")) or "").lower(), (clean_str(r.get("variant")) or "").lower())
        cc = r.get("code_parts") or {}
        ktvv = (
            *k5,
            str(clean_str(cc.get("type")) or "").lower(),
            str(clean_str(cc.get("variant")) or "").lower(),
            str(clean_str(cc.get("version")) or "").lower(),
            str(clean_str(cc.get("eu_approval_extension") or cc.get("extension")) or "").lower(),
        )
        if ktvv in seen_314_tvv:
            intra_314_exact_tvv_dups += 1
            continue
        seen_314_tvv.add(ktvv)
        if k5 in seen_314_eu5:
            intra_314_distinct_sub_tvv += 1
            continue
        seen_314_eu5.add(k5)
        if k5 in eu_v1_keys:
            overlap_with_v1 += 1
        else:
            net_new_314_eu += 1
    eu_274_reconciliation = {
        "pr_314_standalone_eu_input_rows": len(eu_314_rows),
        "intra_314_identical_tvv_registration_duplicates": intra_314_exact_tvv_dups,
        "distinct_sub_tvv_restored": intra_314_distinct_sub_tvv,
        "unique_pr_314_sub_tvv_rows": len(seen_314_tvv),
        "exact_overlap_with_identity_map_v1": overlap_with_v1,
        "net_new_314_unique_5tuple_observations": net_new_314_eu,
        "accounting_check_sum": intra_314_exact_tvv_dups + intra_314_distinct_sub_tvv + overlap_with_v1 + net_new_314_eu,
        "identity_map_v1_eu_rows": len(eu_v1_keys),
        "nexus_294_296_eu_rows": sum(1 for o in raw_observations if o.get("country") == "EU" and o.get("source_issue") in (294, 295, 296)),
        "nexus_298_eu_rows": sum(1 for o in raw_observations if o.get("country") == "EU" and o.get("source_issue") == 298),
        "nexus_299_eu_rows": sum(1 for o in raw_observations if o.get("country") == "EU" and o.get("source_issue") == 299),
        "previous_r_int_006_staged_eu_total": len(eu_v1_keys) + net_new_314_eu + sum(1 for o in raw_observations if o.get("country") == "EU" and o.get("source_issue") in (294, 295, 296)),
        "previous_r_int_007_5tuple_collapsed_total": 165,
    }

    if not raw_observations:
        return [], [], {
            "total_observations": 0,
            "sqlite_staged_observations": 0,
            "exported_observations": 0,
            "eligible_for_linking": 0,
            "linked_observations": 0,
            "unmatched_observations": 0,
            "non_m1_excluded_count": 0,
            "total_links": 0,
            "exported_links": 0,
            "restricted_observations_count": 0,
            "public_export_withheld_rows": 0,
            "dedup_duplicates_merged": 0,
            "by_country": {},
            "by_system": {},
            "by_status": {},
            "links_by_system": {},
            "links_by_match_status": {},
            "coverage_by_country": {},
            "coverage_by_manufacturer": {},
            "coverage_by_make_and_country": [],
            "bulk_corpora_meta": {},
        }

    dedup_map: dict[tuple[Any, ...], dict[str, Any]] = {}
    dedup_merged = 0
    for obs in raw_observations:
        cp = obs.get("code_parts") or {}
        if obs.get("system") == "EU_TYPE_APPROVAL_TVV":
            # Lossless EU deduplication: include TVV type/variant/version/extension so distinct sub-TVVs stay separate
            dkey: tuple[Any, ...] = (
                str(obs.get("system") or ""),
                str(clean_str(obs.get("raw_code")) or obs.get("observation_id")),
                str(norm_make(obs.get("make")) or "").lower(),
                str(clean_str(obs.get("model")) or "").lower(),
                str(clean_str(obs.get("variant")) or "").lower(),
                str(clean_str(cp.get("type")) or "").lower(),
                str(clean_str(cp.get("variant")) or "").lower(),
                str(clean_str(cp.get("version")) or "").lower(),
                str(clean_str(cp.get("eu_approval_extension") or cp.get("extension")) or "").lower(),
            )
        else:
            dkey = (
                str(obs.get("system") or ""),
                str(clean_str(obs.get("raw_code")) or obs.get("observation_id")),
                str(norm_make(obs.get("make")) or "").lower(),
                str(clean_str(obs.get("model")) or "").lower(),
                str(clean_str(obs.get("variant")) or "").lower(),
            )
        if dkey in dedup_map:
            dedup_merged += 1
            existing = dedup_map[dkey]
            if not is_public_export_allowed(existing.get("rights_status"), existing.get("source_scope")) and is_public_export_allowed(obs.get("rights_status"), obs.get("source_scope")):
                existing["rights_status"] = obs.get("rights_status")
            if not existing.get("generation") and obs.get("generation"):
                existing["generation"] = obs["generation"]
            if not existing.get("model_year") and obs.get("model_year"):
                existing["model_year"] = obs["model_year"]
            continue
        dedup_map[dkey] = obs

    observations = list(dedup_map.values())

    configs_by_family_key: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    cfg_precomp: dict[str, tuple[set[str], str, list[float]]] = {}
    for cfg in configs_list:
        configs_by_family_key[(cfg["make_slug"], cfg["model_slug"])].append(cfg)
        cfg_text = " ".join(str(x) for x in (cfg.get("model"), cfg.get("generation"), cfg.get("variant"), cfg.get("trim"), cfg.get("drivetrain"), cfg.get("powertrain")) if x)
        sp = cfg.get("specs") or {}
        powers = [float(sp[k]) for k in ("electric_peak_power_kw", "electric_continuous_power_kw", "system_power_kw", "combustion_power_kw") if sp.get(k) is not None]
        cfg_precomp[cfg["config_id"]] = (_rosetta_tokens(cfg_text), (cfg.get("drivetrain") or "").lower(), powers)

    obs_by_country: Counter[str] = Counter()
    obs_by_system: Counter[str] = Counter()
    obs_by_status: Counter[str] = Counter()
    links_by_system: Counter[str] = Counter()
    links_by_match_status: Counter[str] = Counter()
    country_stats: dict[str, dict[str, Any]] = {}
    make_stats: dict[str, dict[str, Any]] = {}
    make_country_stats: dict[tuple[str, str], dict[str, Any]] = {}

    eligible_count = 0
    linked_obs_count = 0
    non_m1_excluded_count = 0
    ambiguous_obs_count = 0
    family_candidate_obs_count = 0
    exact_obs_count = 0
    total_links = 0
    restricted_count = 0
    max_candidates_per_observation = 0

    for obs in observations:
        ctry = obs["country"]
        obs_by_country[ctry] += 1
        obs_by_system[obs["system"]] += 1
        obs_by_status[obs["status"]] += 1
        public_allowed = is_public_export_allowed(obs.get("rights_status"), obs.get("source_scope"))
        obs["public_export_allowed"] = public_allowed
        if not public_allowed:
            restricted_count += 1
        obs["candidate_config_ids"] = []

        mk_label = norm_make(obs.get("make")) or "UNSPECIFIED"
        c_ent = country_stats.setdefault(ctry, {"observations": 0, "linked_observations": 0, "total_links": 0, "restricted_observations": 0, "matched_config_ids": set()})
        c_ent["observations"] += 1
        if not public_allowed:
            c_ent["restricted_observations"] += 1

        if obs.get("non_m1_excluded") or obs.get("identity_match_status") == "NON_M1_EXCLUDED":
            obs["identity_match_status"] = "NON_M1_EXCLUDED"
            non_m1_excluded_count += 1
            continue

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

        obs_text = " ".join(str(x) for x in (obs.get("model"), obs.get("generation"), obs.get("variant"), obs.get("drivetrain"), obs.get("powertrain"), obs.get("evidence_note")) if x)
        obs_tokens = _rosetta_tokens(obs_text)
        low_txt = obs_text.lower()
        obs_is_awd = any(k in low_txt for k in ("allrad", "awd", "4motion", "4x4", "4m", "xdrive", "quattro"))
        obs_is_rwd = "rwd" in low_txt or "heckantrieb" in low_txt
        obs_kw_m = re.search(r"\b(\d{2,3})\s*kW\b", obs_text, re.I)
        obs_kw = float(obs_kw_m.group(1)) if obs_kw_m else None

        obs_pt = (clean_str(obs.get("powertrain")) or "").lower()
        scored: list[tuple[float, dict[str, Any]]] = []
        for cfg in pool:
            cfg_tokens, cfg_dt, powers = cfg_precomp[cfg["config_id"]]
            cfg_pt = (cfg.get("powertrain") or "").lower()
            score = float(len(obs_tokens & cfg_tokens))
            if obs_pt == "bev" and cfg_pt in {"erev", "phev", "hev", "ice", "ice petrol", "ice diesel"}:
                score -= 6.0
            elif obs_pt == "phev" and cfg_pt in {"bev", "hev"}:
                score -= 5.0
            elif obs_pt == "hev" and cfg_pt in {"bev", "phev"}:
                score -= 5.0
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
            if obs_kw is not None and powers:
                if min(abs(p - obs_kw) for p in powers) <= 5.0:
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
            ambiguous_obs_count += 1
        elif (
            len(matched_cfgs) == 1
            and obs.get("peer_verification_status") == "PEER_MATCH"
            and obs.get("independent_identity_acceptance") is True
            and accepted_cfg_id == matched_cfgs[0]["config_id"]
        ):
            link_match_status = "EXACT_CONFIGURATION"
            exact_obs_count += 1
        else:
            link_match_status = "FAMILY_CANDIDATE"
            family_candidate_obs_count += 1

        obs["identity_match_status"] = link_match_status
        obs["candidate_config_ids"] = [c["config_id"] for c in matched_cfgs]
        linked_obs_count += 1

        c_ent["linked_observations"] += 1
        c_ent["total_links"] += len(matched_cfgs)
        c_ent["matched_config_ids"].update(obs["candidate_config_ids"])

        m_ent = make_stats.setdefault(mk_label, {"observations": 0, "linked_observations": 0, "total_links": 0, "restricted_observations": 0, "matched_config_ids": set()})
        mc_ent = make_country_stats.setdefault((mk_label, ctry), {"make": mk_label, "country": ctry, "observations": 0, "linked_observations": 0, "total_links": 0, "restricted_observations": 0, "matched_config_ids": set()})
        for ent in (m_ent, mc_ent):
            ent["observations"] += 1
            ent["linked_observations"] += 1
            ent["total_links"] += len(matched_cfgs)
            ent["matched_config_ids"].update(obs["candidate_config_ids"])
            if not public_allowed:
                ent["restricted_observations"] += 1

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

    sqlite_observations = (
        [o for o in observations if o["public_export_allowed"]]
        if public_only_export
        else observations
    )
    json_observations = [
        o for o in sqlite_observations
        if o.get("source_issue") not in (314, 315, 316) or bool(o.get("candidate_config_ids")) or o.get("non_m1_excluded")
    ]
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
        for k in sorted(make_stats, key=lambda x: (-make_stats[x]["total_links"], x))[:30]
    }
    coverage_by_make_and_country = [
        {"make": v["make"], "country": v["country"], **_finalize_cov(v)}
        for _, v in sorted(make_country_stats.items(), key=lambda kv: (-kv[1]["total_links"], kv[0][0], kv[0][1]))[:40]
    ]

    summary = {
        "total_observations": len(observations),
        "sqlite_staged_observations": len(sqlite_observations),
        "exported_observations": len(json_observations),
        "dedup_duplicates_merged": dedup_merged,
        "eligible_for_linking": eligible_count,
        "linked_observations": linked_obs_count,
        "matched_exact_observations": exact_obs_count,
        "matched_family_candidate_observations": family_candidate_obs_count,
        "matched_ambiguous_observations": ambiguous_obs_count,
        "unmatched_observations": len(observations) - linked_obs_count - non_m1_excluded_count,
        "non_m1_excluded_count": non_m1_excluded_count,
        "total_links": total_links,
        "exported_links": exported_links,
        "max_candidates_per_observation": max_candidates_per_observation,
        "restricted_observations_count": restricted_count,
        "public_export_withheld_rows": len(observations) - len(sqlite_observations),
        "by_country": dict(sorted(obs_by_country.items())),
        "by_system": dict(sorted(obs_by_system.items())),
        "by_status": dict(sorted(obs_by_status.items())),
        "links_by_system": dict(sorted(links_by_system.items())),
        "links_by_match_status": dict(sorted(links_by_match_status.items())),
        "coverage_by_country": coverage_by_country,
        "coverage_by_manufacturer": coverage_by_make,
        "coverage_by_make_and_country": coverage_by_make_and_country,
        "bulk_corpora_meta": bulk_meta,
        "eu_274_reconciliation": eu_274_reconciliation,
    }
    return sqlite_observations, json_observations, summary


def integrate_r_int_028(
    store: dict[str, dict[str, Any]],
    manifest_aliases: dict[tuple[str, str], str],
    raw_counts: Counter[str],
    *,
    work_order: str = "R-INT-028",
    digest_path: Path | None = None,
    src_tag: str = "R-INT-028",
    count_key: str = "r_int_028_records",
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """R-INT-028/029: add top-200 research-batch configs through the normal ingest path (pilot mode).

    New configs are created via add_observation_to_store (same id scheme as the rest of the
    ledger) and carry pilot metadata: research answers are never "verified", every applied
    field is flagged needs_research. Fills for already-existing configs are applied post-fold
    in build_inventory so a folded id lands on its surviving row. R-INT-029 reuses this
    integration for research batches 6-7 via the keyword parameters.
    """
    stats: dict[str, Any] = {"present": False, "configs_added": 0, "specs_applied": 0, "prices_applied": 0}
    digest_path = digest_path or ROSETTA_R_INT_028_DIGEST_PATH
    if not digest_path.exists():
        return [], stats
    dig = json.loads(digest_path.read_text(encoding="utf-8"))
    if dig.get("work_order") != work_order:
        return [], stats
    stats["present"] = True

    def _apply_meta(entry: dict[str, Any], field: str, meta: dict[str, Any]) -> None:
        conf = entry.setdefault("spec_confidence", {})
        basis = entry.setdefault("spec_basis", {})
        prov = entry.setdefault("spec_provenance", {})
        nr = entry.setdefault("needs_research_fields", [])
        conf[field] = meta.get("confidence") or "secondary-low"
        prov[field] = src_tag + ":" + str(meta.get("class")) + ":" + (meta.get("url") or "")
        basis[field] = {"class": meta.get("class"), "source_rank": meta.get("source_rank_name"),
                        "url": meta.get("url"), "quote": meta.get("quote"),
                        "label": meta.get("label"), "market": meta.get("market"),
                        "date": meta.get("date")}
        if field not in nr:
            nr.append(field)

    added: set[str] = set()
    for rec in dig.get("records") or []:
        src_id = rec.get("source_id") or src_tag
        specs = make_empty_specs()
        for k, v in (rec.get("specs") or {}).items():
            if v is not None and k in specs and k != "fuel_type":
                specs[k] = v
        fuel_type = (rec.get("specs") or {}).get("fuel_type")
        mos = rec.get("market_observations") or []
        first_mo = mos[0] if mos else None
        entry = add_observation_to_store(
            store, manifest_aliases,
            source_kind="RESEARCH PACKET PUBLIC_ONLY", source_id=src_id,
            make_raw=rec.get("make"), model_raw=rec.get("model_raw"),
            generation_raw=rec.get("generation_raw"), variant_raw=rec.get("variant_raw"),
            trim_raw=rec.get("trim_raw"), model_year=rec.get("model_year"),
            powertrain_raw=(rec.get("powertrain_raw") or rec.get("powertrain")), drivetrain_raw=rec.get("drivetrain"),
            body_style_raw=rec.get("body_style"), specs=specs, market_obs=first_mo,
            confidence="research",
        )
        if not entry:
            continue
        for extra_mo in mos[1:]:
            add_observation_to_store(
                store, manifest_aliases,
                source_kind="RESEARCH PACKET PUBLIC_ONLY", source_id=src_id,
                make_raw=rec.get("make"), model_raw=rec.get("model_raw"),
                generation_raw=rec.get("generation_raw"), variant_raw=rec.get("variant_raw"),
                trim_raw=rec.get("trim_raw"), model_year=rec.get("model_year"),
                powertrain_raw=(rec.get("powertrain_raw") or rec.get("powertrain")), drivetrain_raw=rec.get("drivetrain"),
                body_style_raw=rec.get("body_style"), specs=make_empty_specs(), market_obs=extra_mo,
                confidence="research",
            )
        if fuel_type is not None:
            entry["specs"]["fuel_type"] = fuel_type
        for field, meta in (rec.get("spec_meta") or {}).items():
            if entry["specs"].get(field) is None:
                continue
            _apply_meta(entry, field, meta)
            stats["specs_applied"] += 1
        sa = entry.setdefault("spec_assertions", [])
        for field, val in (rec.get("assertions") or {}).items():
            if val is None:
                continue
            a = {"field": field, "value": float(val), "source_kind": "RESEARCH PACKET PUBLIC_ONLY", "source_id": src_id}
            if a not in sa:
                sa.append(a)
        stats["prices_applied"] += len(mos)
        if entry["config_id"] not in added:
            added.add(entry["config_id"])
            raw_counts[count_key] += 1
    stats["configs_added"] = len(added)
    return [], stats


def r_int_031_fold(inventory: dict[str, Any], keep_id: str, merged_ids: list[str]) -> None:
    """R-INT-031: fold `merged_ids` into the canonical Renault 5 row `keep_id`.

    Same contract as r_int_023_fold (list fields unioned survivor-first, NULL specs filled
    from the folded rows, every folded id recorded in merged_from, fail loud on missing
    rows) plus the research bookkeeping the late fold must keep: spec_confidence,
    spec_basis and needs_research_fields are carried over from the folded rows when the
    survivor has no entry of its own.
    """
    by_id = {c["config_id"]: c for c in inventory["configurations"]}
    if keep_id not in by_id:
        raise ValueError(f"R-INT-031 fold: survivor missing: {keep_id}")
    missing = [m for m in merged_ids if m not in by_id]
    if missing:
        raise ValueError(f"R-INT-031 fold: rows to fold missing: {missing}")
    keep = by_id[keep_id]
    rows = [by_id[m] for m in merged_ids]
    for lk in ("spec_assertions", "conflicts", "market_observations", "quarantine_notices",
               "evidence_flags", "provenance", "source_kinds"):
        acc: list[Any] = []
        for c in [keep] + rows:
            for x in (c.get(lk) or []):
                if x not in acc:
                    acc.append(x)
        keep[lk] = acc
    for c in rows:
        for sk, sv in (c.get("specs") or {}).items():
            if sv is not None and keep["specs"].get(sk) is None:
                keep["specs"][sk] = sv
                prov = c.get("spec_provenance") or {}
                keep.setdefault("spec_provenance", {})[sk] = prov.get(sk) or f"folded:{c['config_id']}"
                conf = c.get("spec_confidence") or {}
                if conf.get(sk):
                    keep.setdefault("spec_confidence", {})[sk] = conf[sk]
                basis = c.get("spec_basis") or {}
                if basis.get(sk):
                    keep.setdefault("spec_basis", {})[sk] = basis[sk]
        for tk in ("generation", "trim", "drivetrain", "body_style"):
            if keep.get(tk) is None and c.get(tk):
                keep[tk] = c[tk]
        if keep.get("confidence") != "canonical" and c.get("confidence") == "canonical":
            keep["confidence"] = "canonical"
        for f in (c.get("needs_research_fields") or []):
            if f not in keep.setdefault("needs_research_fields", []):
                keep["needs_research_fields"].append(f)
    lineage = set(merged_ids)
    for c in rows:
        lineage.update(c.get("merged_from") or [])
    lineage.discard(keep_id)
    keep["merged_from"] = sorted(set(keep.get("merged_from") or []) | lineage)
    keep.pop("_spec_ranks", None)
    gone = set(merged_ids)
    inventory["configurations"] = [c for c in inventory["configurations"] if c["config_id"] not in gone]


def r_int_031_integrate(inventory: dict[str, Any]) -> dict[str, Any]:
    """R-INT-031: Renault 5 E-Tech - canonical trims and official AT prices.

    The owner supplied the official AT price list (Renault Österreich Preisliste Renault 5
    E-Tech, unverbindlich empfohlener Verkaufspreis, supplied by the owner 2026-12-14;
    confidence verified, needs_research=false; brutto inkl. 20 % USt, NoVA-Satz 0 %; zzgl.
    EUR 350 netto Auslieferungspauschale, not included). The ledger held 13 overlapping R5
    rows (garbled trim names, duplicate hardware). They fold into exactly five canonical
    MY2026 BEV FWD trims named "<Trim> 120 PS urban range" / "<Trim> 150 PS comfort range";
    Iconic Five and Roland Garros are created with the Techno 150 hardware values (marked
    inferred_from_sibling). Specs per hardware (own weight, GVW, WLTP, continuous power) are
    shared across the trims of the same hardware. One AT list-price observation per trim
    replaces the older/weaker R5 AT prices (history kept, older AT observations marked
    superseded_by R-INT-031). Every old config_id stays resolvable via merged_from.
    """
    stats: dict[str, Any] = {"present": False, "folded": 0, "created": 0, "prices_added": 0,
                             "prices_superseded": 0, "spec_conflicts": 0}
    dig_path = ROSETTA_R_INT_031_DIGEST_PATH
    if not dig_path.exists():
        return stats
    dig = json.loads(dig_path.read_text(encoding="utf-8"))
    if dig.get("work_order") != "R-INT-031":
        return stats
    stats["present"] = True
    model = dig["model"]
    trims = dig.get("trims") or []
    by_id = {c["config_id"]: c for c in inventory["configurations"]}

    # Fail loud: the digest must describe exactly the R5 rows the ledger holds.
    problems: list[str] = []
    seen_old: set[str] = set()
    for t in trims:
        cid = t["config_id"]
        if cid in by_id:
            problems.append(f"canonical row already exists: {cid}")
        for old in (t.get("fold") or []):
            if old in seen_old:
                problems.append(f"fold source listed twice: {old}")
            seen_old.add(old)
            if old not in by_id:
                problems.append(f"fold source missing: {old}")
            elif not str(old).startswith("renault.r5."):
                problems.append(f"fold source is not a Renault 5 row: {old}")
    held_r5 = sorted(cid for cid in by_id if str(cid).startswith("renault.r5."))
    if held_r5 != sorted(seen_old):
        problems.append(f"digest fold map does not cover every R5 row; uncovered: {sorted(set(held_r5) - seen_old)}")
    if problems:
        raise ValueError("R-INT-031: " + "; ".join(problems))

    # 1. Create the canonical rows (empty specs; data flows in through the fold).
    for t in trims:
        inventory["configurations"].append({
            "config_id": t["config_id"],
            "identity_status": "RESOLVED_CONFIGURATION",
            "make": model["make"],
            "make_slug": model["make_slug"],
            "model": model["model"],
            "model_slug": model["model_slug"],
            "generation": model["generation"],
            "variant": t["trim"],
            "trim": t["trim"],
            "model_year": model["model_year"],
            "powertrain": model["powertrain"],
            "drivetrain": model["drivetrain"],
            "body_style": model["body_style"],
            "specs": make_empty_specs(),
            "spec_provenance": {},
            "spec_confidence": {},
            "spec_basis": {},
            "spec_assertions": [],
            "conflicts": [],
            "market_observations": [],
            "provenance": [],
            "source_kinds": [],
            "quarantine_notices": [],
            "evidence_flags": [],
            "needs_research_fields": [],
            "confidence": "research",
            "research_visibility": "INTERNAL_PREVIEW",
            "hidden_shell": False,
            "merged_from": [],
        })
        stats["created"] += 1

    # 2. Fold the old rows in (union keeps every observation/assertion; NULL specs,
    #    confidence, basis and needs_research flags fill from the folded rows).
    for t in trims:
        if t.get("fold"):
            r_int_031_fold(inventory, t["config_id"], list(t["fold"]))
            stats["folded"] += len(t["fold"])
    by_id = {c["config_id"]: c for c in inventory["configurations"]}

    # 3. Canonical identity + shared per-hardware specs on every trim of the same hardware.
    hardware = dig.get("hardware") or {}
    for t in trims:
        row = by_id[t["config_id"]]
        row["make"] = model["make"]
        row["make_slug"] = model["make_slug"]
        row["model"] = model["model"]
        row["model_slug"] = model["model_slug"]
        row["generation"] = model["generation"]
        row["variant"] = t["trim"]
        row["trim"] = t["trim"]
        row["model_year"] = model["model_year"]
        row["powertrain"] = model["powertrain"]
        row["drivetrain"] = model["drivetrain"]
        row["body_style"] = model["body_style"]
        row["identity_status"] = "RESOLVED_CONFIGURATION"
        row["research_visibility"] = "INTERNAL_PREVIEW"
        row["hidden_shell"] = False
        hw = hardware[t["hardware"]]
        sib = t.get("created_from_sibling")
        flag = ("R-INT-031: Renault 5 E-Tech MY2026 BEV FWD, " + hw["label"]
                + ", Ladeleistung " + hw["charger"]
                + "; AT Preise: " + dig["source"]["name"] + ", supplied by the owner "
                + dig["source"]["supplied_date"] + " (verified)")
        if flag not in row["evidence_flags"]:
            row["evidence_flags"].append(flag)
        for field, meta in (hw.get("shared_specs") or {}).items():
            dv = meta.get("value")
            prov = row.setdefault("spec_provenance", {})
            conf = row.setdefault("spec_confidence", {})
            nr = row.setdefault("needs_research_fields", [])
            cur = row["specs"].get(field)
            differs = cur is None or (dv is not None and abs(float(cur) - float(dv)) > 0.05)
            use_sibling = bool(sib) and differs
            if differs:
                if cur is not None and prov.get(field):
                    row.setdefault("conflicts", []).append({
                        "field": field,
                        "kept_value": dv,
                        "kept_source": "R-INT-031",
                        "conflicting_value": cur,
                        "conflicting_source": prov.get(field),
                    })
                    stats["spec_conflicts"] += 1
                row["specs"][field] = dv
                if use_sibling:
                    prov[field] = "inferred:sibling_hardware:" + str(sib)
                    conf[field] = "inferred"
                else:
                    prov[field] = meta.get("provenance")
                    if meta.get("confidence"):
                        conf[field] = meta["confidence"]
                    else:
                        conf.pop(field, None)
                    if meta.get("basis"):
                        row.setdefault("spec_basis", {})[field] = meta["basis"]
                if meta.get("needs_research") or use_sibling:
                    if field not in nr:
                        nr.append(field)
                elif field in nr:
                    nr.remove(field)
            else:
                # equal value: keep the row's own provenance, restore the shared confidence
                if meta.get("confidence") and not conf.get(field):
                    conf[field] = meta["confidence"]
                if meta.get("needs_research") and field not in nr:
                    nr.append(field)
                elif not meta.get("needs_research"):
                    # a value the shared source states verified (or the canonical catalogue /
                    # atlas states directly) is no longer a research gap
                    p = str(prov.get(field) or "")
                    if conf.get(field) == "verified" or p.startswith(("catalog:", "atlas:")):
                        if field in nr:
                            nr.remove(field)
        # sibling-inferred hardware values are never "verified"
        if sib:
            for field in (hw.get("shared_specs") or {}):
                if str(prov.get(field, "")).startswith("inferred:sibling_hardware:"):
                    conf[field] = "inferred"

    # 4. One AT list-price observation per trim; older AT observations are marked
    #    superseded_by R-INT-031 (history kept in the ledger and in the SQLite table).
    src = dig["source"]
    note = (src["name"] + ", supplied by the owner " + src["supplied_date"]
            + " (" + src["gross_basis"] + "; " + src["not_included"]
            + "; confidence verified, needs_research=false)")
    for t in trims:
        row = by_id[t["config_id"]]
        mos = row.setdefault("market_observations", [])
        for m in mos:
            if m.get("market") != "AT":
                continue
            m["superseded_by"] = "R-INT-031"
            stats["prices_superseded"] += 1
        mos.append({
            "market": "AT",
            "currency": "EUR",
            "price_value": float(t["brutto_eur"]),
            "price_basis": "list",
            "price_date": "2026-12",
            "vat_status": "brutto_incl_vat",
            "source_url": "",
            "source_id": "R-INT-031",
            "source_ids": ["R-INT-031"],
            "note": note,
            "kind": "list_price_observation",
            "confidence": "verified",
        })
        stats["prices_added"] += 1

    # 5. Remap provenance pointers that name a folded id, recompute completeness, restore order.
    old_to_new = {}
    for t in trims:
        for old in (t.get("fold") or []):
            old_to_new[old] = t["config_id"]
    for t in trims:
        row = by_id[t["config_id"]]
        for f, p in list((row.get("spec_provenance") or {}).items()):
            np = p
            for old, new in old_to_new.items():
                if old in np:
                    np = np.replace(old, new)
            if np != p:
                row["spec_provenance"][f] = np
    for row in inventory["configurations"]:
        if str(row.get("config_id", "")).startswith("renault.r5."):
            row["completeness_score"] = compute_completeness_score(row)
    inventory["configurations"].sort(
        key=lambda c: (c["make"], c["model"], -c["completeness_score"], c["variant"], c["config_id"])
    )
    inventory["summary"]["r_int_031"] = dict(stats)
    print("R-INT-031 Renault 5 E-Tech:", {k: v for k, v in stats.items() if k != "present"})
    return stats


ROSETTA_R_INT_032_DIGEST_PATH = ROOT / "data/inventory/rosetta_r_int_032_digest.json"
ROSETTA_R_INT_033_DIGEST_PATH = ROOT / "data/inventory/rosetta_r_int_033_digest.json"
ROSETTA_R_INT_034_DIGEST_PATH = ROOT / "data/inventory/rosetta_r_int_034_digest.json"


def r_int_032_apply_spec(row: dict[str, Any], field: str, meta: dict[str, Any],
                         stats: dict[str, Any]) -> None:
    """R-INT-032: one research value per spec field, never over a verified value.

    NULL fields are filled directly; a differing existing value is replaced only after it
    is recorded as a conflict (and only when it is not "verified" - a verified value makes
    the build fail loud); an equal value keeps the row's own provenance.
    """
    value = meta.get("value")
    prov = row.setdefault("spec_provenance", {})
    conf = row.setdefault("spec_confidence", {})
    nr = row.setdefault("needs_research_fields", [])
    cur = (row.get("specs") or {}).get(field)
    if cur is not None and value is not None and abs(float(cur) - float(value)) <= 0.05:
        # equal value: keep the row's own provenance, restore the shared confidence
        if meta.get("confidence") and not conf.get(field):
            conf[field] = meta["confidence"]
        if meta.get("needs_research"):
            if field not in nr:
                nr.append(field)
        else:
            p = str(prov.get(field) or "")
            if conf.get(field) == "verified" or p.startswith(("catalog:", "atlas:")):
                if field in nr:
                    nr.remove(field)
        return
    if cur is not None:
        if conf.get(field) == "verified":
            raise ValueError(
                f"R-INT-032: refusing to change verified {field} on {row['config_id']}")
        row.setdefault("conflicts", []).append({
            "field": field,
            "kept_value": float(value),
            "kept_source": "R-INT-032",
            "conflicting_value": float(cur),
            "conflicting_source": prov.get(field),
        })
        stats["spec_conflicts"] += 1
    row["specs"][field] = value
    prov[field] = meta.get("provenance")
    if meta.get("confidence"):
        conf[field] = meta["confidence"]
    else:
        conf.pop(field, None)
    if meta.get("basis"):
        row.setdefault("spec_basis", {})[field] = meta["basis"]
    if meta.get("needs_research"):
        if field not in nr:
            nr.append(field)
    elif field in nr:
        nr.remove(field)



def r_int_032_integrate(inventory: dict[str, Any]) -> dict[str, Any]:
    """R-INT-032: Renault line-up Austria - canonical identities + official AT prices.

    Round-9 vetting (derive-inputs/RESEARCH_ROUND9_RENAULT_VETTING_2026-12-14.md): the
    Gemini rows are the official renault.at price lists (PRIMARY); DeepSeek rows fill only
    the rows the vetting lists, labelled secondary + needs_research. One config per
    price-list row (model x trim x engine); overlapping existing rows fold into the
    canonical row (old ids stay resolvable via merged_from); rows that cannot be matched
    to a current price-list row stay in the ledger marked market_status historical. The
    five Renault 5 rows of R-INT-031 (owner-verified prices) are protected: the digest may
    not reference them. Hybrids are HEV / MHEV / PHEV per vetting rule 4, never "ICE".
    """
    stats: dict[str, Any] = {"present": False, "folded": 0, "created": 0, "prices_added": 0,
                             "prices_superseded": 0, "spec_conflicts": 0, "historical": 0,
                             "renamed": 0, "pre_existing_ids_lost": 0}
    dig_path = ROSETTA_R_INT_032_DIGEST_PATH
    if not dig_path.exists():
        return stats
    dig = json.loads(dig_path.read_text(encoding="utf-8"))
    if dig.get("work_order") != "R-INT-032":
        return stats
    stats["present"] = True
    pre_ids = [c["config_id"] for c in inventory["configurations"]]
    by_id = {c["config_id"]: c for c in inventory["configurations"]}

    # -- fail loud: the digest must describe exactly the rows the ledger holds ----------
    problems: list[str] = []
    seen_folds: set[str] = set()
    hist_ids = {h["config_id"] for h in (dig.get("historical") or [])}
    for c in (dig.get("configs") or []):
        cid = c["config_id"]
        if str(cid).startswith("renault.r5.") or any(
                str(o).startswith("renault.r5.") for o in (c.get("fold") or [])):
            problems.append(f"R-INT-031 Renault 5 row touched: {cid}")
        exists = cid in by_id
        if c.get("existing") and not exists:
            problems.append(f"existing canonical row missing: {cid}")
        if not c.get("existing") and exists:
            problems.append(f"canonical row already exists: {cid}")
        for old in (c.get("fold") or []):
            if old == cid:
                problems.append(f"fold source is the survivor: {old}")
            if old in seen_folds:
                problems.append(f"fold source listed twice: {old}")
            seen_folds.add(old)
            if old not in by_id:
                problems.append(f"fold source missing: {old}")
            elif not str(old).startswith("renault."):
                problems.append(f"fold source is not a Renault row: {old}")
        if c.get("sibling") and c["sibling"] not in by_id and c["sibling"] not in {
                x["config_id"] for x in dig["configs"]}:
            problems.append(f"sibling row missing: {c['sibling']}")
    overlap = seen_folds & hist_ids
    if overlap:
        problems.append(f"rows both folded and historical: {sorted(overlap)}")
    for h in dig.get("historical") or []:
        if h["config_id"] not in by_id:
            problems.append(f"historical row missing: {h['config_id']}")
        elif str(h["config_id"]).startswith("renault.r5."):
            problems.append(f"R-INT-031 Renault 5 row touched: {h['config_id']}")
    for r in dig.get("renames") or []:
        if r["config_id"] not in by_id:
            problems.append(f"rename target missing: {r['config_id']}")
    for f in dig.get("powertrain_fixes") or []:
        if f["config_id"] not in by_id:
            problems.append(f"powertrain fix target missing: {f['config_id']}")
    for cid in dig.get("model_year_fills") or []:
        if cid not in by_id:
            problems.append(f"model-year fill target missing: {cid}")
    if problems:
        raise ValueError("R-INT-032: " + "; ".join(problems))


    # -- 1. create the missing canonical rows, then fold the overlapping rows ----------
    for c in (dig.get("configs") or []):
        if c["config_id"] in by_id:
            continue
        inventory["configurations"].append({
            "config_id": c["config_id"],
            "identity_status": "RESOLVED_CONFIGURATION",
            "make": "Renault",
            "make_slug": "renault",
            "model": c["model"],
            "model_slug": c["model_slug"],
            "generation": c.get("generation"),
            "variant": c["variant"],
            "trim": c["trim"],
            "model_year": c.get("model_year"),
            "powertrain": c["powertrain"],
            "drivetrain": c["drivetrain"],
            "gearbox": c.get("gearbox"),
            "body_style": c.get("body_style"),
            "specs": make_empty_specs(),
            "spec_provenance": {},
            "spec_confidence": {},
            "spec_basis": {},
            "spec_assertions": [],
            "conflicts": [],
            "market_observations": [],
            "provenance": [],
            "source_kinds": [],
            "quarantine_notices": [],
            "evidence_flags": [],
            "needs_research_fields": [],
            "confidence": "research",
            "research_visibility": "INTERNAL_PREVIEW",
            "hidden_shell": False,
            "merged_from": [],
        })
        stats["created"] += 1
    for c in (dig.get("configs") or []):
        if c.get("fold"):
            r_int_031_fold(inventory, c["config_id"], list(c["fold"]))
            stats["folded"] += len(c["fold"])
    by_id = {c["config_id"]: c for c in inventory["configurations"]}

    # -- 2. canonical identity + research specs on every config of the digest ----------
    for c in (dig.get("configs") or []):
        row = by_id[c["config_id"]]
        old_pt = row.get("powertrain")
        old_trim = row.get("trim")
        row["make"] = "Renault"
        row["make_slug"] = "renault"
        row["model"] = c["model"]
        row["model_slug"] = c["model_slug"]
        row["generation"] = c.get("generation")
        row["variant"] = c["variant"]
        row["trim"] = c["trim"]
        row["model_year"] = c.get("model_year")
        row["powertrain"] = c["powertrain"]
        row["drivetrain"] = c["drivetrain"]
        row["gearbox"] = c.get("gearbox")
        row["body_style"] = c.get("body_style") or row.get("body_style")
        row["identity_status"] = "RESOLVED_CONFIGURATION"
        row["research_visibility"] = "INTERNAL_PREVIEW"
        row["hidden_shell"] = False
        changes = []
        if old_pt != c["powertrain"]:
            changes.append(f"powertrain {old_pt} -> {c['powertrain']} (vetting rule 4)")
        if old_trim not in (None, c["trim"]):
            changes.append(f"trim {old_trim!r} -> {c['trim']!r}")
        flag = ("R-INT-032: " + c["model"] + " " + c["variant"]
                + ("; " + "; ".join(changes) if changes else "")
                + "; gearbox " + str(c.get("gearbox")) + "; MY" + str(c.get("model_year")))
        if flag not in row["evidence_flags"]:
            row["evidence_flags"].append(flag)
        for field, meta in (c.get("specs") or {}).items():
            r_int_032_apply_spec(row, field, meta, stats)

    # -- 3. sibling hardware inference (only into NULL fields, always inferred) --------
    for c in (dig.get("configs") or []):
        if not c.get("sibling"):
            continue
        row = by_id[c["config_id"]]
        sib = by_id.get(c["sibling"])
        if sib is None:
            raise ValueError("R-INT-032: sibling row missing after fold: " + c["sibling"])
        for field in (c.get("sibling_fields") or []):
            if row["specs"].get(field) is None and sib["specs"].get(field) is not None:
                row["specs"][field] = sib["specs"][field]
                row.setdefault("spec_provenance", {})[field] = (
                    "inferred:sibling_hardware:" + c["sibling"])
                row.setdefault("spec_confidence", {})[field] = "inferred"
                if field not in row.setdefault("needs_research_fields", []):
                    row["needs_research_fields"].append(field)


    # -- 4. one AT list-price observation per priced config; older AT observations are --
    #       marked superseded_by R-INT-032 (history kept in the ledger and in SQLite).
    for c in (dig.get("configs") or []):
        p = c.get("price")
        if not p:
            continue
        row = by_id[c["config_id"]]
        mos = row.setdefault("market_observations", [])
        for m in mos:
            if m.get("market") != "AT" or "superseded_by" in m:
                continue
            m["superseded_by"] = "R-INT-032"
            # the flag alone never reaches SQLite: the basis carries it, so the gateway never prefills it again
            if not str(m.get("price_basis") or "").startswith("superseded:"):
                m["price_basis"] = "superseded:" + str(m.get("price_basis") or "unknown")
            stats["prices_superseded"] += 1
        mos.append({
            "market": "AT",
            "currency": "EUR",
            "price_value": float(p["gross_eur"]),
            "price_basis": "list",
            "price_date": p["price_date"],
            "vat_status": "brutto_incl_vat",
            "source_url": p.get("source_url") or "",
            "source_id": "R-INT-032",
            "source_ids": ["R-INT-032"],
            "note": p["note"],
            "kind": "list_price_observation",
            "confidence": p["confidence"],
        })
        stats["prices_added"] += 1

    # -- 5. unmatched rows stay, marked historical; renames; powertrain/MY fills -------
    for h in (dig.get("historical") or []):
        row = by_id[h["config_id"]]
        row["market_status"] = "historical"
        row["market_status_reason"] = h["reason"]
        flag = "R-INT-032: market_status historical - " + h["reason"]
        if flag not in row["evidence_flags"]:
            row["evidence_flags"].append(flag)
        stats["historical"] += 1
    for r in (dig.get("renames") or []):
        row = by_id[r["config_id"]]
        old_model = row.get("model")
        row["model"] = r["model"]
        row["model_slug"] = r["model_slug"]
        flag = "R-INT-032: model " + repr(old_model) + " -> " + repr(r["model"]) + " (" + r["reason"] + ")"
        if flag not in row["evidence_flags"]:
            row["evidence_flags"].append(flag)
        stats["renamed"] += 1
    for f in (dig.get("powertrain_fixes") or []):
        row = by_id[f["config_id"]]
        old_pt = row.get("powertrain")
        row["powertrain"] = f["powertrain"]
        flag = f"R-INT-032: powertrain {old_pt} -> {f['powertrain']} (vetting rule 4)"
        if flag not in row["evidence_flags"]:
            row["evidence_flags"].append(flag)
    for cid in (dig.get("model_year_fills") or []):
        row = by_id[cid]
        if row.get("model_year") is None:
            row["model_year"] = 2026
            flag = "R-INT-032: model year 2026 (MY26.2 price list)"
            if flag not in row["evidence_flags"]:
                row["evidence_flags"].append(flag)

    # -- 6. safety: no pre-existing config_id may be lost (present or merged_from) -----
    merged: dict[str, str] = {}
    for c in inventory["configurations"]:
        for m in (c.get("merged_from") or []):
            merged.setdefault(m, c["config_id"])
    now_ids = {c["config_id"] for c in inventory["configurations"]}
    lost = [cid for cid in pre_ids if cid not in now_ids and cid not in merged]
    stats["pre_existing_ids_lost"] = len(lost)
    if lost:
        raise ValueError("R-INT-032: config ids lost: " + ", ".join(sorted(lost)[:20]))

    touched = {c["config_id"] for c in (dig.get("configs") or [])}
    touched |= hist_ids
    touched |= {r["config_id"] for r in (dig.get("renames") or [])}
    touched |= {f["config_id"] for f in (dig.get("powertrain_fixes") or [])}
    touched |= set(dig.get("model_year_fills") or [])
    for cid in touched:
        row = by_id.get(cid)
        if row is not None:
            row["completeness_score"] = compute_completeness_score(row)
    inventory["configurations"].sort(
        key=lambda c: (c["make"], c["model"], -c["completeness_score"], c["variant"], c["config_id"])
    )
    inventory["summary"]["r_int_032"] = dict(stats)
    print("R-INT-032 Renault line-up AT:", {k: v for k, v in stats.items() if k != "present"})
    return stats


def r_int_033_apply_spec(row: dict[str, Any], field: str, meta: dict[str, Any],
                         stats: dict[str, Any]) -> None:
    """R-INT-033: one consensus value per spec field, never over an existing value.

    NULL fields are filled; an equal existing value keeps its own provenance (a
    consensus fill upgrades the confidence to secondary); a differing value is only
    recorded as a conflict - the row keeps its own value.
    """
    value = meta.get("value")
    prov = row.setdefault("spec_provenance", {})
    conf = row.setdefault("spec_confidence", {})
    nr = row.setdefault("needs_research_fields", [])
    cur = (row.get("specs") or {}).get(field)
    if cur is not None:
        if value is not None and abs(float(cur) - float(value)) <= max(0.05, 0.002 * abs(float(cur))):
            if meta.get("confidence") == "secondary" and conf.get(field) != "verified":
                conf[field] = "secondary"
                if field in nr:
                    nr.remove(field)
                stats["consensus_upgrades"] += 1
            return
        row.setdefault("conflicts", []).append({
            "field": field,
            "kept_value": float(cur),
            "kept_source": prov.get(field) or "existing",
            "conflicting_value": float(value) if value is not None else None,
            "conflicting_source": meta.get("provenance"),
        })
        stats["spec_conflicts"] += 1
        return
    if value is None:
        return
    row["specs"][field] = value
    prov[field] = meta.get("provenance")
    if meta.get("confidence"):
        conf[field] = meta["confidence"]
    if meta.get("basis"):
        row.setdefault("spec_basis", {})[field] = meta["basis"]
    if meta.get("needs_research"):
        if field not in nr:
            nr.append(field)
    elif field in nr:
        nr.remove(field)


def r_int_033_promotable(basis: Any) -> str | None:
    """Gateway tier of an AT price basis: 'list', 'from' or None."""
    if not basis:
        return None
    b = str(basis).strip()
    if str(basis) in GROSS_LIST_BASES or b in GROSS_LIST_BASES:
        return "list"
    lb = b.lower()
    if any(t in lb for t in ("superseded", "promo", "observed", "netto", "net_",
                             "leasing", "lager", "dealer")):
        return None
    if lb in ("ab", "starting_from") or lb.startswith("ab "):
        return "from"
    if lb == "list" or any(t in lb for t in ("uvp", "upe", "richtpreis", "listenpreis",
                                             "list_price", "listprice", "kaufpreis",
                                             "list price")):
        return "list"
    return None


GROSS_LIST_BASES = {"uvp_gross", "uvp_incl_mwst", "oem_list_price_brutto_eur",
                    "canonical_list_price"}


def r_int_033_integrate(inventory: dict[str, Any]) -> dict[str, Any]:
    """R-INT-033: round-10 consensus fills for the 224 app-gap configurations.

    The digest (scripts/r_int_033_consensus.py) carries, per config: consensus tech
    values (own weight, GVW, WLTP, 30-min power, battery, range), AT gross prices
    (basis list for exact trim rows, ab for model "Preis ab" tiers), sibling
    fallbacks (inferred) and the historical known facts (Skoda Citigo-e iV, BMW iX
    xDrive40 pre-facelift, Tesla Model S/X 75D/100D/P100D). Existing values are
    never overwritten: an equal value upgrades to consensus, a differing value is
    recorded as a conflict. Older AT list prices of a re-priced config are marked
    superseded (R-INT-032 rule).
    """
    stats: dict[str, Any] = {"present": False, "specs_applied": 0, "prices_added": 0,
                             "prices_superseded": 0, "prices_kept": 0,
                             "consensus_upgrades": 0, "spec_conflicts": 0,
                             "sibling_fills": 0, "sibling_sources_corrected": 0,
                             "historical": 0,
                             "pre_existing_ids_lost": 0}
    dig_path = ROSETTA_R_INT_033_DIGEST_PATH
    if not dig_path.exists():
        return stats
    dig = json.loads(dig_path.read_text(encoding="utf-8"))
    if dig.get("work_order") != "R-INT-033":
        return stats
    stats["present"] = True
    pre_ids = [c["config_id"] for c in inventory["configurations"]]
    tesla_before = sum(1 for c in inventory["configurations"] if c.get("make") == "Tesla")
    by_id = {c["config_id"]: c for c in inventory["configurations"]}

    # -- fail loud: every digest config must exist -------------------------------------
    problems = [c["config_id"] for c in (dig.get("configs") or []) if c["config_id"] not in by_id]
    if problems:
        raise ValueError("R-INT-033: digest configs missing from the ledger: "
                         + ", ".join(problems[:10]))

    for c in (dig.get("configs") or []):
        row = by_id[c["config_id"]]
        applied = []
        for field, meta in (c.get("fills") or {}).items():
            before = (row.get("specs") or {}).get(field)
            r_int_033_apply_spec(row, field, meta, stats)
            if before is None and (row.get("specs") or {}).get(field) is not None:
                applied.append(field)
                stats["specs_applied"] += 1
        # -- price -------------------------------------------------------------------
        p = c.get("price")
        price_flag = None
        # reconcile observations this work order added on an earlier run: the digest is
        # the source of truth, so a withdrawn or re-tiered price must not survive as is
        mos = row.setdefault("market_observations", [])
        prior = [m for m in mos
                 if m.get("market") == "AT"
                 and not str(m.get("price_basis") or "").startswith("superseded")
                 and ("R-INT-033" in (m.get("source_ids") or [])
                      or m.get("source_id") == "R-INT-033")]

        def _retract(m: dict[str, Any], why: str) -> None:
            m["superseded_by"] = "R-INT-033"
            if not str(m.get("price_basis") or "").startswith("superseded:"):
                m["price_basis"] = "superseded:" + str(m.get("price_basis") or "unknown")
            m["superseded_reason"] = why
            stats["prices_superseded"] += 1

        if p is None and not c.get("price_skip") and row.get("market_status") != "historical":
            for m in prior:
                _retract(m, "withdrawn by the R-INT-033 consensus digest")
        elif p:
            for m in prior:
                same = abs(float(m.get("price_value") or 0) - float(p["gross_eur"])) <= 0.005
                if (not same or r_int_033_promotable(m.get("price_basis"))
                        != r_int_033_promotable(p["basis"])):
                    _retract(m, "replaced by the R-INT-033 consensus price")
        if p and row.get("market_status") != "historical":
            gross = float(p["gross_eur"])
            existing = [m for m in mos
                        if m.get("market") == "AT"
                        and not str(m.get("price_basis") or "").startswith("superseded")
                        and m.get("kind") != "historical"
                        and m.get("price_basis") != "historical_list_price"
                        and r_int_033_promotable(m.get("price_basis"))]
            equal = [m for m in existing if abs(float(m["price_value"]) - gross) <= 0.005]
            if equal and r_int_033_promotable(equal[0].get("price_basis")) in ("list", "from"):
                price_flag = ("R-INT-033: existing AT "
                              + str(r_int_033_promotable(equal[0].get("price_basis")))
                              + f" price {gross:,.2f} kept (research value equal, "
                              + p["row_key"] + ")")
                stats["prices_kept"] += 1
            else:
                if p["basis"] == "list":
                    for m2 in existing:
                        if r_int_033_promotable(m2.get("price_basis")) in ("list", "from"):
                            m2["superseded_by"] = "R-INT-033"
                            if not str(m2.get("price_basis") or "").startswith("superseded:"):
                                m2["price_basis"] = "superseded:" + str(m2.get("price_basis") or "unknown")
                            stats["prices_superseded"] += 1
                mos.append({
                    "market": "AT",
                    "currency": "EUR",
                    "price_value": gross,
                    "price_basis": p["basis"],
                    "price_date": p.get("price_date"),
                    "vat_status": "brutto_incl_vat",
                    "source_url": p.get("source_url") or "",
                    "source_id": "R-INT-033",
                    "source_ids": ["R-INT-033"],
                    "note": p["note"],
                    "kind": "list_price_observation",
                    "confidence": p.get("confidence"),
                })
                _nr = bool(p.get("needs_research", p["basis"] != "list"))
                price_flag = ("R-INT-033: AT gross " + p["basis"] + " price "
                              + f"{gross:,.2f} EUR ({p['row_key']}, "
                              + ("needs_research=true" if _nr
                                 else "needs_research=false") + ")")
                stats["prices_added"] += 1
                applied.append("gross price")
        elif p and row.get("market_status") == "historical":
            price_flag = "R-INT-033: research price not applied - config marked historical"
        elif c.get("price_skip"):
            price_flag = "R-INT-033: " + c["price_skip"]
            row.setdefault("conflicts", []).append({
                "field": "gross price",
                "kept_source": "existing AT observation",
                "conflicting_source": c["price_skip"],
            })
        # -- sibling fallback ----------------------------------------------------------
        for field, sib_id in sorted((c.get("sibling") or {}).items()):
            sib = by_id.get(sib_id)
            if sib is None:
                raise ValueError("R-INT-033: sibling row missing: " + sib_id)
            cur = (row.get("specs") or {}).get(field)
            if cur is not None:
                old_prov = str((row.get("spec_provenance") or {}).get(field) or "")
                old_basis = str(((row.get("spec_basis") or {}).get(field) or {}).get("label") or "")
                # a circular R-INT-033 sibling chain is re-pointed to the real origin
                if (old_prov.startswith("inferred:sibling_hardware:")
                        and old_basis.startswith("sibling:")
                        and not old_prov.startswith("inferred:sibling_hardware:" + sib_id)):
                    row["spec_provenance"][field] = "inferred:sibling_hardware:" + sib_id
                    row["spec_basis"][field] = {"label": "sibling:" + sib_id, "market": "AT"}
                    applied.append(field + " (sibling source corrected)")
                    stats["sibling_sources_corrected"] += 1
                continue
            if (row.get("specs") or {}).get(field) is None and (sib.get("specs") or {}).get(field) is not None:
                row["specs"][field] = sib["specs"][field]
                row.setdefault("spec_provenance", {})[field] = (
                    "inferred:sibling_hardware:" + sib_id)
                row.setdefault("spec_confidence", {})[field] = "inferred"
                row.setdefault("spec_basis", {})[field] = {
                    "label": "sibling:" + sib_id, "market": "AT"}
                if field not in row.setdefault("needs_research_fields", []):
                    row["needs_research_fields"].append(field)
                applied.append(field + " (sibling)")
                stats["sibling_fills"] += 1
        # -- historical known facts ------------------------------------------------------
        ms = c.get("market_status")
        if ms:
            row["market_status"] = ms["status"]
            row["market_status_reason"] = ms["reason"]
            stats["historical"] += 1
            applied.append("market_status historical")
        if applied or price_flag:
            flag = ("R-INT-033: " + str(row.get("make")) + " " + str(row.get("model"))
                    + " " + str(row.get("variant"))[:60]
                    + "; " + ", ".join(applied)
                    + (("; " + price_flag) if price_flag else ""))
            if flag not in row.setdefault("evidence_flags", []):
                row["evidence_flags"].append(flag)
        row["identity_status"] = "RESOLVED_CONFIGURATION"
        row["research_visibility"] = "INTERNAL_PREVIEW"
        row.pop("hidden_shell", None)

    # -- safety: no pre-existing config_id may be lost --------------------------------
    merged: dict[str, str] = {}
    for c in inventory["configurations"]:
        for m in (c.get("merged_from") or []):
            merged.setdefault(m, c["config_id"])
    now_ids = {c["config_id"] for c in inventory["configurations"]}
    lost = [cid for cid in pre_ids if cid not in now_ids and cid not in merged]
    stats["pre_existing_ids_lost"] = len(lost)
    if lost:
        raise ValueError("R-INT-033: config ids lost: " + ", ".join(sorted(lost)[:20]))
    tesla_after = sum(1 for c in inventory["configurations"] if c.get("make") == "Tesla")
    if tesla_before != tesla_after or tesla_after != 26:
        raise ValueError(f"R-INT-033: Tesla baseline changed: {tesla_before} -> {tesla_after}")

    touched = {c["config_id"] for c in (dig.get("configs") or [])}
    for cid in touched:
        row = by_id.get(cid)
        if row is not None:
            row["completeness_score"] = compute_completeness_score(row)
    inventory["configurations"].sort(
        key=lambda c: (c["make"], c["model"], -c["completeness_score"], c["variant"], c["config_id"])
    )
    inventory["summary"]["r_int_033"] = dict(stats)
    print("R-INT-033 consensus fills:", {k: v for k, v in stats.items() if k != "present"})
    return stats


def r_int_034_observation(row: dict[str, Any], obs: dict[str, Any],
                          stats: dict[str, Any]) -> str:
    """Apply one R-INT-034 observation; return a short label for the evidence flag.

    An accepted list/from price follows the R-INT-033 rule: an equal active price
    is kept, a new list price supersedes older AT list/from observations. Observed,
    promo, DE-only and historical values are appended (never promoted) and stay
    out of the prefill through shadow_pack.PROMO_OR_OBSERVED.
    """
    mos = row.setdefault("market_observations", [])
    value = float(obs["gross_eur"])
    market = obs.get("market") or "AT"
    basis = str(obs.get("basis") or "observed_gross")
    kind = obs.get("kind") or "accepted"
    tier = r_int_033_promotable(basis)
    label = f"{market} {basis} {value:,.2f}"
    if kind == "accepted" and tier:
        active = [m for m in mos
                  if m.get("market") == market
                  and not str(m.get("price_basis") or "").startswith("superseded")
                  and m.get("kind") != "historical"
                  and m.get("price_basis") != "historical_list_price"
                  and r_int_033_promotable(m.get("price_basis"))]
        # price-age rule (owner 2026-12): AT/DE prices dated before 2024-12 are older than
        # two years and never stay live next to a fresh vetted AT price on the same config;
        # applied before the equal-price shortcut so it also holds for kept prices
        stale = [m for m in mos
                 if m.get("market") in ("AT", "DE")
                 and not str(m.get("price_basis") or "").startswith("superseded")
                 and r_int_033_promotable(m.get("price_basis"))
                 and str(m.get("price_date") or "9999")[:7] < "2024-12"]
        for m in stale:
            m["superseded_by"] = "R-INT-034"
            m["price_basis"] = "superseded:" + str(m.get("price_basis") or "unknown")
            stats["prices_superseded"] += 1
        active = [m for m in active if m not in stale]
        if obs.get("authoritative"):
            # official configurator price (round 14): every other live AT price on the
            # config is superseded; an equal one is kept and takes the stronger basis
            for m in active:
                if abs(float(m.get("price_value") or 0) - value) > 0.005:
                    m["superseded_by"] = "R-INT-034"
                    m["price_basis"] = "superseded:" + str(m.get("price_basis") or "unknown")
                    stats["prices_superseded"] += 1
            active = [m for m in active
                      if not str(m.get("price_basis") or "").startswith("superseded")]
        equal = [m for m in active if abs(float(m.get("price_value") or 0) - value) <= 0.005]
        if equal:
            if basis == "list":
                for m in equal:
                    if m.get("price_basis") != "list":
                        m["price_basis"] = "list"
                        m["note"] = (str(m.get("note") or "") + "; basis upgraded to list by R-INT-034").lstrip("; ")
            stats["prices_kept"] += 1
            return label + " kept (equal existing price)"
        # newest vetted source wins (owner 2026-12-12): a list price replaces every active
        # price; an older-dated active price is replaced by any newer accepted price
        new_date = str(obs.get("price_date") or "")
        to_supersede = active if basis == "list" else [
            m for m in active
            if new_date and str(m.get("price_date") or "") and str(m.get("price_date"))[:7] < new_date[:7]]
        if to_supersede:
            for m in to_supersede:
                m["superseded_by"] = "R-INT-034"
                if not str(m.get("price_basis") or "").startswith("superseded:"):
                    m["price_basis"] = "superseded:" + str(m.get("price_basis") or "unknown")
                stats["prices_superseded"] += 1
        mos.append({
            "market": market,
            "currency": "EUR",
            "price_value": value,
            "price_basis": basis,
            "price_date": obs.get("price_date"),
            "vat_status": "brutto_incl_vat" if market == "AT" else "unknown",
            "source_url": obs.get("source_url") or "",
            "source_id": "R-INT-034",
            "source_ids": ["R-INT-034"],
            "note": obs.get("note") or "",
            "kind": "list_price_observation",
            "confidence": obs.get("confidence") or "secondary-official",
        })
        stats["prices_added"] += 1
        return label + " added"
    # never-prefill values: observed / promo / DE-only / historical
    if any(m.get("market") == market
           and abs(float(m.get("price_value") or 0) - value) <= 0.005
           and str(m.get("price_basis") or "") == basis for m in mos):
        stats["observations_kept"] += 1
        return label + " kept (equal observation)"
    mos.append({
        "market": market,
        "currency": "EUR",
        "price_value": value,
        "price_basis": basis,
        "price_date": obs.get("price_date"),
        "vat_status": "brutto_incl_vat" if market == "AT" else "unknown",
        "source_url": obs.get("source_url") or "",
        "source_id": "R-INT-034",
        "source_ids": ["R-INT-034"],
        "note": obs.get("note") or "",
        "kind": ("historical_price" if kind == "historical"
                 else "promo_price" if kind == "promo" else "observed_price"),
        "confidence": obs.get("confidence") or "secondary",
    })
    key = {"promo": "promo_added", "de": "de_added",
           "historical": "historical_prices"}.get(kind, "observed_added")
    stats[key] += 1
    return label + " recorded" + (" (historical)" if kind == "historical" else "")



# -- R-INT-035: BMW BEV generation / model-year identity (owner 2026-12-14) ------------
# Pilot rule: fill the best available value, labelled. Generations come from the BMW
# chassis code (or the facelift note in the config id); model_year is the year of the
# current AT price list (2026-11) the config's live price comes from. Every filled value
# is derived, never official, and is flagged needs_research. Existing values are kept.
R_INT_035_GENERATION = (
    ("bmw.i4.", "G26"),
    ("bmw.i5.", "G60"),
    ("bmw.i7.", "G70"),
    ("bmw.ix.", "I20"),
    ("bmw.ix1.", "U11"),
    ("bmw.ix2.", "U10"),
    ("bmw.ix3-", "NA5"),
    ("bmw.x5.i-60", "G65"),
)
R_INT_035_FOLDS = (
    ("bmw.ix1.u11.edrive20.bev", ["bmw.ix1.edrive20-150-kw-204-ps-1-stufen-getriebe.bev"]),
    ("bmw.ix1.u11.xdrive30.bev", ["bmw.ix1.xdrive30-225-kw-306-ps-1-stufen-getriebe.awd.bev"]),
)
R_INT_035_HISTORICAL = ("bmw.ix.xdrive40-240-kw-326-ps-bev-74-1-kwh-awd-1-gang-vorfacelift",)


def r_int_035_integrate(inventory: dict[str, Any]) -> dict[str, Any]:
    stats = {"generation_filled": 0, "model_year_filled": 0, "folded": 0, "historical": 0}
    for keep_id, merged in R_INT_035_FOLDS:
        ids = {c["config_id"] for c in inventory["configurations"]}
        if keep_id in ids and all(m in ids for m in merged):
            r_int_031_fold(inventory, keep_id, merged)
            stats["folded"] += len(merged)
    for c in inventory["configurations"]:
        cid = c["config_id"]
        if c.get("make_slug") != "bmw" or c.get("powertrain") != "BEV":
            continue
        nrf = c.setdefault("needs_research_fields", [])
        if any(cid.startswith(h) for h in R_INT_035_HISTORICAL):
            if c.get("market_status") is None:
                c["market_status"] = "historical"
                c["market_status_reason"] = ("R-INT-035: pre-facelift iX (until 03/2025); "
                                             "not in the current AT price list")
                stats["historical"] += 1
        if not c.get("generation"):
            gen = next((g for pre, g in R_INT_035_GENERATION if cid.startswith(pre)), None)
            if gen:
                c["generation"] = gen
                c["generation_provenance"] = "derived:R-INT-035:bmw_chassis_code"
                c["generation_confidence"] = "derived"
                if "generation" not in nrf:
                    nrf.append("generation")
                stats["generation_filled"] += 1
        if not c.get("model_year"):
            # live = what the calculator would prefill (production rule, shadow_pack)
            from shadow_pack import list_price_basis as _lpb
            live = [m for m in c.get("market_observations") or []
                    if m.get("market") == "AT" and m.get("price_value")
                    and str(m.get("price_date") or "").startswith("2026")
                    and not str(m.get("price_basis") or "").startswith("superseded")
                    and _lpb(m.get("price_basis")) is not None]
            if live:
                c["model_year"] = 2026
                c["model_year_provenance"] = "derived:R-INT-035:current_at_price_list_2026"
                c["model_year_confidence"] = "derived"
                if "model_year" not in nrf:
                    nrf.append("model_year")
                stats["model_year_filled"] += 1
    inventory["summary"]["r_int_035"] = {"present": True, **stats}
    print("R-INT-035 BMW identity:", stats)
    return stats


# -- R-INT-036: model_year for every BEV with a live 2026 AT price (owner 2026-12-14) ---
# Same rule as R-INT-035 for BMW, for all makes: a config whose live AT prefill price
# (production rule, shadow_pack.list_price_basis) is dated 2026 is in the current model
# year. Derived, labelled, needs_research; existing values are never overwritten.
def r_int_036_integrate(inventory: dict[str, Any]) -> dict[str, Any]:
    from shadow_pack import list_price_basis as _lpb
    filled = 0
    for c in inventory["configurations"]:
        if c.get("powertrain") != "BEV" or c.get("model_year"):
            continue
        if c.get("model_year_from") or c.get("model_year_to"):
            continue  # a stated year span already drives the calculator's year list
        if c.get("market_status") in ("historical", "not_sold_new"):
            continue
        live = [m for m in c.get("market_observations") or []
                if m.get("market") == "AT" and m.get("price_value")
                and str(m.get("price_date") or "").startswith("2026")
                and not str(m.get("price_basis") or "").startswith("superseded")
                and _lpb(m.get("price_basis")) is not None]
        if not live:
            continue
        c["model_year"] = 2026
        c["model_year_provenance"] = "derived:R-INT-036:current_at_price_list_2026"
        c["model_year_confidence"] = "derived"
        nrf = c.setdefault("needs_research_fields", [])
        if "model_year" not in nrf:
            nrf.append("model_year")
        filled += 1
    inventory["summary"]["r_int_036"] = {"present": True, "model_year_filled": filled}
    print("R-INT-036 model years:", filled)
    return {"model_year_filled": filled}


# -- R-INT-037: fold vetted duplicate BEV configurations (owner 2026-12-14) -------------
# Candidate groups from a Qwen scan, vetted by Claude against make/model, battery, power,
# drivetrain, generation and price. Only same-car groups in the same generation are
# folded; cross-generation or price-conflicting groups (Skoda Enyaq/Elroq, Tesla spans,
# GLC 250 Oesterreich-Edition, ID.7, ID. Polo (drivetrain conflict FWD/RWD), XPeng L03, G9 previous edition, G9L
# standard, e-C3 Urban) stay separate. A folded row's live AT price that differs from
# the survivor's own live price is superseded (the survivor carries the dated price).
R_INT_037_FOLDS = (
    ("alfa-romeo.junior.elettrica-115-kw-156-ps.my2026.bev", ["alfa-romeo.junior.elettrica-54-kwh-115-kw-156-ps.bev"]),
    ("alfa-romeo.junior.elettrica-280-veloce-207-kw-280-ps.my2026.bev", ["alfa-romeo.junior.elettrica-veloce-207-kw-280-ps.bev"]),
    ("byd.atto-3.design.fwd.bev", ["byd.atto-3.ev-design.bev"]),
    ("byd.seal.eu-2026.design-rwd-230-kw-82-5-kwh-lfp.bev", ["byd.seal.design-rwd.sedan.bev"]),
    ("byd.seal.eu-2026.excellence-awd-390-kw-82-5-kwh-lfp.bev", ["byd.seal.excellence-awd.sedan.bev"]),
    ("byd.sealion-7.eu-2026.comfort-rwd.bev", ["byd.sealion-7.comfort.suv-coupe.bev"]),
    ("byd.sealion-7.eu-2026.design-awd.bev", ["byd.sealion-7.design.suv-coupe.bev"]),
    ("byd.sealion-7.eu-2026.excellence-awd.bev", ["byd.sealion-7.excellence.suv-coupe.bev"]),
    ("citroen.c3-aircross.ii-seit-2025.max-elektro-113-extended-range.fwd.bev",
     ["citroen.c3-aircross.ii-seit-2025.max-elektromotor-113-extended-range.fwd.bev",
      "citroen.c3-aircross.elektro-113ps-extended-range.bev"]),
    ("citroen.c3-aircross.ii-seit-2025.you-elektromotor-113-standard-range.fwd.bev",
     ["citroen.c3-aircross.elektro-113ps-standard-range.bev"]),
    ("citroen.c3.iii-seit-2024.you-elektro-113-standard-range.fwd.bev",
     ["citroen.c3.iii-seit-2024.you-elektromotor-113-standard-range.fwd.bev",
      "citroen.c3.citro-n-standard-range-you.bev", "citroen.c3.standard-range-you.bev"]),
    ("citroen.c5-aircross.ii-seit-2025.you-elektromotor-210-komfort-range.fwd.bev",
     ["citroen.c5-aircross.elektro-210-standard-range.bev"]),
    ("citroen.c5-aircross.ii-seit-2025.plus-elektromotor-230-long-range.fwd.bev",
     ["citroen.c5-aircross.elektro-230-long-range.bev"]),
    ("fiat.grande-panda.elektro.my2026.bev",
     ["fiat.grande-panda.elektro-pop.bev", "fiat.grande-panda.pop-elektro-44-kwh-lfp.bev"]),
    ("jaecoo.5.bev-comfort-line.fwd.bev", ["jaecoo.5.bev.bev"]),
    ("kia.ev3.sv.air-standard-range.suv.my2027.bev", ["kia.ev3.58-3-kwh-air.bev"]),
    ("mercedes-benz.cla-200-elektrisch-mma-800v.standard.rwd.bev", ["mercedes-benz.cla-elektrisch.cla-200-elektrisch.rwd.bev"]),
    ("mercedes-benz.cla-250-elektrisch-mma-800v.standard.rwd.bev", ["mercedes-benz.cla-elektrisch.cla-250-elektrisch.rwd.bev"]),
    ("mercedes-benz.cla-350-4matic-elektrisch-mma-800v.standard.awd.bev", ["mercedes-benz.cla-elektrisch.cla-350-4matic-elektrisch.awd.bev"]),
    ("mercedes-benz.glc-elektrisch.glc-300-4matic-elektrisch.awd.bev", ["mercedes-benz.glc-electric-250-300-4matic-400-4matic.glc-300-4matic.bev"]),
    ("mercedes-benz.glc-elektrisch.glc-400-4matic-elektrisch-mit-eq-technologie.awd.bev", ["mercedes-benz.glc-electric-250-300-4matic-400-4matic.glc-400-4matic.bev"]),
    ("peugeot.2008.ii-seit-2020.style-elektro-156.bev",
     ["peugeot.2008.ii-seit-2020.style-elektromotor-156.fwd.bev", "peugeot.2008.elektro-156-51-kwh.bev"]),
    ("peugeot.208.ii-seit-2019.style-elektro-136.bev", ["peugeot.208.ii-seit-2019.style-elektromotor-136.fwd.bev"]),
    ("volkswagen.id-3.neo-50-kwh-life.bev",
     ["volkswagen.id-3.id-3-neo-50-kwh-life.bev", "volkswagen.id-3.neo-125-kw-50-kwh.rwd.bev"]),
    ("xpeng.g6.oct-2026-facelift.rwd-standard-range.bev", ["xpeng.g6-facelift.rwd-standard-range.bev"]),
    ("xpeng.g6.oct-2026-facelift.rwd-long-range.bev", ["xpeng.g6-facelift.rwd-long-range.bev"]),
    ("xpeng.g6.oct-2026-facelift.awd-performance.bev", ["xpeng.g6-facelift.awd-performance.bev"]),
    ("xpeng.g9.oct-2026-facelift.rwd-standard-range.bev", ["xpeng.g9-new-generation.rwd-standard-range.bev"]),
    ("xpeng.g9.oct-2026-facelift.rwd-long-range.bev", ["xpeng.g9-new-generation.rwd-long-range.bev"]),
    ("xpeng.g9.oct-2026-facelift.awd-performance.bev", ["xpeng.g9-new-generation.awd-performance.bev"]),
    ("xpeng.g9l.2026-launch.rwd-long-range-ultra-7-seater.bev", ["xpeng.g9l.long-range-2wd-7-seat-ultra.rwd.bev"]),
)


def r_int_037_integrate(inventory: dict[str, Any]) -> dict[str, Any]:
    stats = {"groups": 0, "folded": 0, "prices_superseded": 0, "skipped_missing": 0}
    for keep_id, merged in R_INT_037_FOLDS:
        by_id = {c["config_id"]: c for c in inventory["configurations"]}
        present = [m for m in merged if m in by_id]
        if keep_id not in by_id or not present:
            stats["skipped_missing"] += 1
            continue
        keep = by_id[keep_id]
        own_ids = {id(m) for m in keep.get("market_observations") or []}
        own_live = {round(float(m["price_value"]), 2) for m in keep.get("market_observations") or []
                    if m.get("market") == "AT" and m.get("price_value")
                    and not str(m.get("price_basis") or "").startswith(("superseded", "observed"))}
        r_int_031_fold(inventory, keep_id, present)
        keep = next(c for c in inventory["configurations"] if c["config_id"] == keep_id)
        if own_live:
            for m in keep.get("market_observations") or []:
                if id(m) in own_ids or m.get("market") != "AT" or not m.get("price_value"):
                    continue
                basis = str(m.get("price_basis") or "")
                if basis.startswith(("superseded", "observed")):
                    continue
                if round(float(m["price_value"]), 2) not in own_live:
                    m["superseded_by"] = "R-INT-037"
                    m["price_basis"] = "superseded:" + (basis or "unknown")
                    stats["prices_superseded"] += 1
        stats["groups"] += 1
        stats["folded"] += len(present)
    # owner 2026-12-14 ("Cupra: no year"): after the folds, a BEV that is offered new now
    # (not historical / not_sold_new / used-only, no year or span) and carries a live AT
    # prefill price of any date gets model_year 2026, labelled "currently offered" with
    # a weaker confidence than R-INT-036's dated rule.
    from shadow_pack import list_price_basis as _lpb
    yr = 0
    for c in inventory["configurations"]:
        if c.get("powertrain") != "BEV" or c.get("model_year"):
            continue
        if c.get("model_year_from") or c.get("model_year_to"):
            continue
        if c.get("market_status") in ("historical", "not_sold_new", "used_market_only"):
            continue
        if any(m.get("market") == "AT" and m.get("price_value")
               and not str(m.get("price_basis") or "").startswith("superseded")
               and _lpb(m.get("price_basis")) is not None
               for m in c.get("market_observations") or []):
            c["model_year"] = 2026
            c["model_year_provenance"] = "derived:R-INT-037:currently_offered_at"
            c["model_year_confidence"] = "derived_weak"
            nrf = c.setdefault("needs_research_fields", [])
            if "model_year" not in nrf:
                nrf.append("model_year")
            yr += 1
    stats["model_year_currently_offered"] = yr

    # Remaining no-year BEVs: agent research (Qwen, 2026-12-14), vetted by Claude.
    # YEAR -> model_year (derived_weak, needs_research); HIST -> historical status.
    # DUP suggestions are NOT applied (several were wrong, e.g. Born e-Boost vs VZ).
    cls_path = ROOT / "data/inventory/r_int_037_no_year_classification.md"
    by_id = {c["config_id"]: c for c in inventory["configurations"]}
    stats["research_year"] = stats["research_hist"] = 0
    for line in cls_path.read_text(encoding="utf-8").splitlines():
        parts = [x.strip() for x in line.split("|")]
        if len(parts) < 3 or parts[0] not in by_id:
            continue
        c, verdict = by_id[parts[0]], parts[1]
        if c.get("model_year") or c.get("model_year_from") or c.get("model_year_to"):
            continue
        m = re.fullmatch(r"YEAR (20\d\d)", verdict)
        if m:
            c["model_year"] = int(m.group(1))
            c["model_year_provenance"] = "derived:R-INT-037:agent_research"
            c["model_year_confidence"] = "derived_weak"
            nrf = c.setdefault("needs_research_fields", [])
            if "model_year" not in nrf:
                nrf.append("model_year")
            stats["research_year"] += 1
        elif verdict == "HIST" and c.get("market_status") is None:
            c["market_status"] = "historical"
            c["market_status_reason"] = "R-INT-037 agent research: " + parts[2]
            stats["research_hist"] += 1
    inventory["summary"]["r_int_037"] = {"present": True, **stats}
    print("R-INT-037 duplicate folds:", stats)
    return stats


# -- R-INT-038: one-pass gap fill from agent research (owner 2026-12-14) ---------------
# Qwen / OpenCode / Nemotron researched every missing calculator field; Claude vetted
# the output (official AT manufacturer domains only for prices, dated 2025+, plausible
# ranges, valid drivetrain/year). Input: data/inventory/r_int_038_agent_fills.json.
# Values only fill gaps (never overwrite), every value is labelled agent_research and
# flagged needs_research. A price fills only a config with no live AT prefill price.
R_INT_038_SPEC = {"unladen_mass_kg": "at_own_weight_kg", "max_permissible_mass_kg": "gross_vehicle_weight_kg",
                  "wltp_kwh_100km": "wltp_consumption_kwh_100km", "continuous_power_kw": "electric_continuous_power_kw"}

R_INT_038_REJECT = {
    ("kia.ev3.58-3-kwh-earth.bev", "at_list_price_eur"),  # price of the 81.4 kWh Long Range
    ("kia.ev3.standard.bev", "at_list_price_eur"),        # trim mapping guessed by the agent
}


def r_int_038_integrate(inventory: dict[str, Any]) -> dict[str, Any]:
    from shadow_pack import list_price_basis as _lpb
    fills = json.loads((ROOT / "data/inventory/r_int_038_agent_fills.json").read_text(encoding="utf-8"))
    by_id = {c["config_id"]: c for c in inventory["configurations"]}
    for c in inventory["configurations"]:
        for old in c.get("merged_from") or []:
            by_id.setdefault(old, c)
    stats: dict[str, int] = {}

    def bump(k):
        stats[k] = stats.get(k, 0) + 1

    def flag(c, f):
        nrf = c.setdefault("needs_research_fields", [])
        if f not in nrf:
            nrf.append(f)

    for r in fills:
        c = by_id.get(r["config_id"])
        if c is None:
            bump("unknown_config")
            continue
        f, v = r["field"], r["value"]
        cid = c["config_id"]
        # old generations never take current prices/years/specs from a research pass
        if (re.search(r"pre-facelift|previous|first-generation|vorfacelift|historical|gen1-20(1|20|21)", cid)
                or c.get("market_status") in ("historical", "not_sold_new", "used_market_only")):
            bump("skipped_old_generation")
            continue
        # configs with curated same-hardware copies keep their copies only
        if f in R_INT_038_SPEC and any("R-INT-034: new current-generation config" in str(e)
                                       for e in c.get("evidence_flags") or []):
            bump("skipped_curated_specs")
            continue
        # vetting rejections (Claude, 2026-12-14); the former BYD Atto 2 drivetrain
        # rejection was lifted by the owner decision of 2026-12-15 (R-INT-044: FWD)
        if (cid, f) in R_INT_038_REJECT:
            bump("rejected_by_vetting")
            continue
        prov = "agent_research:R-INT-038:" + (r.get("source_url") or "")
        if f == "drivetrain":
            if not c.get("drivetrain"):
                c["drivetrain"] = v
                c["drivetrain_provenance"] = prov
                c["drivetrain_confidence"] = "agent_research"
                c["drivetrain_needs_research"] = True
                flag(c, "drivetrain")
                bump("drivetrain")
        elif f == "model_year":
            if v == "historical":
                if c.get("market_status") is None:
                    c["market_status"] = "historical"
                    c["market_status_reason"] = "R-INT-038 agent research: " + (r.get("note") or "not sold new")
                    bump("historical")
            elif not (c.get("model_year") or c.get("model_year_from") or c.get("model_year_to")):
                c["model_year"] = int(v)
                c["model_year_provenance"] = prov
                c["model_year_confidence"] = "derived_weak"
                flag(c, "model_year")
                bump("model_year")
        elif f == "at_list_price_eur":
            live = [m for m in c.get("market_observations") or []
                    if m.get("market") == "AT" and m.get("price_value")
                    and not str(m.get("price_basis") or "").startswith("superseded")
                    and _lpb(m.get("price_basis")) is not None]
            if not live:
                c.setdefault("market_observations", []).append({
                    "market": "AT", "currency": "EUR", "price_value": float(v), "price_basis": "ab",
                    "price_date": str(r.get("source_date") or "")[:10] or None, "vat_status": "brutto_incl_vat",
                    "source_url": r.get("source_url") or "", "source_id": "R-INT-038", "source_ids": ["R-INT-038"],
                    "note": "agent research, official AT source; needs_research. " + (r.get("note") or ""),
                    "kind": "list_price_observation", "confidence": "agent_research"})
                flag(c, "price")
                bump("at_price")
        elif f in R_INT_038_SPEC:
            key = R_INT_038_SPEC[f]
            specs = c.setdefault("specs", {})
            if specs.get(key) is None:
                specs[key] = float(v)
                c.setdefault("spec_provenance", {})[key] = prov
                c.setdefault("spec_confidence", {})[key] = "agent_research"
                flag(c, key)
                bump(key)
    inventory["summary"]["r_int_038"] = {"present": True, **stats}
    print("R-INT-038 agent fills:", stats)
    return stats


# -- R-INT-039: derived drivetrains and powertrain fixes (owner 2026-12-14) --
# (1) Drivetrain for configs with none (gap only, never overwrite): the e Vitara ALLGRIP-e
# token is AWD; the single-motor Opel/Peugeot EV rows follow their FWD siblings.
# (2) Powertrain corrections so mislabelled rows leave the BEV lists: the Yaris Cross
# Teamplayer 1.5L Hybrid is HEV, the Sandero MY26 AT-lineup row is ICE, and any XPeng
# config tagged EREV in its id/variant is EREV.
R_INT_039_DRIVETRAIN = {
    "suzuki.vitara-e-vitara.vitara-ii-facelift-ab-07-2024-e-vitara-ab-01-2026."
    "e-vitara-61-kwh-allgrip-e-shine-135-kw-183-ps-stand-jan-2026.bev": ("AWD", "allgrip-e-token"),
    "opel.corsa.electric-long-range.bev": ("FWD", "siblings-state-fwd"),
    "opel.astra.electric-gs.bev": ("FWD", "siblings-state-fwd"),
    "opel.grandland.electric-long-range-97-kwh-gs.bev": ("FWD", "siblings-state-fwd"),
    "peugeot.3008.e-210-gt.bev": ("FWD", "siblings-state-fwd"),
    "peugeot.5008.e-230-long-range-gt-exclusive.bev": ("FWD", "siblings-state-fwd"),
}

R_INT_039_POWERTRAIN = {
    "toyota.yaris-cross-teamplayer-1-5l-hybrid-2wd-automatik-e-cvt-96-kw-130-ps-hev."
    "yaris-cross-teamplayer-1-5l-hybrid-2wd-automatik-e-cvt-96-kw-130-ps-hev.bev":
        ("HEV", "id-and-variant-state-1-5l-hybrid"),
    "dacia.sandero-my26-at-lineup-tce-100-tce-110-hybrid-155-s001-entry-reconciled-at-13-490-gross-10-984-13-net."
    "sandero-my26-at-lineup-tce-100-tce-110-hybrid-155-s001-entry-reconciled-at-13-490-gross-10-984-13-net.bev":
        ("ICE", "at-lineup-row-is-tce-ice"),
}


def _r_int_039_flag(c: dict[str, Any], fl: str) -> None:
    ef = c.setdefault("evidence_flags", [])
    if fl not in ef:
        ef.append(fl)


def r_int_039_integrate(inventory: dict[str, Any]) -> dict[str, Any]:
    stats = {"drivetrain_filled": 0, "powertrain_corrected": 0}
    by_id = {c["config_id"]: c for c in inventory["configurations"]}
    for cid, (dt, ev) in R_INT_039_DRIVETRAIN.items():
        c = by_id.get(cid)
        if c is None or c.get("drivetrain"):
            continue  # gap only: an existing value is never overwritten
        c["drivetrain"] = dt
        c["drivetrain_provenance"] = "derived:R-INT-039:" + ev
        c["drivetrain_confidence"] = "derived"
        c["drivetrain_needs_research"] = True
        stats["drivetrain_filled"] += 1
    # The former BYD Atto 2 FWD->RWD correction was removed: owner decision 2026-12-15
    # (R-INT-044) states the car is front-wheel drive, sourced from the official BYD site.
    for cid, (pt, ev) in R_INT_039_POWERTRAIN.items():
        c = by_id.get(cid)
        if c is None or c.get("powertrain") == pt:
            continue
        old = c.get("powertrain")
        c["powertrain"] = pt
        _r_int_039_flag(c, "R-INT-039: powertrain corrected %s->%s (%s)" % (old, pt, ev))
        stats["powertrain_corrected"] += 1
    for c in inventory["configurations"]:
        if c.get("make_slug") != "xpeng" or c.get("powertrain") == "EREV":
            continue
        if "erev" not in c["config_id"].lower() and "erev" not in str(c.get("variant") or "").lower():
            continue
        old = c.get("powertrain")
        c["powertrain"] = "EREV"
        _r_int_039_flag(c, "R-INT-039: powertrain corrected %s->EREV (tagged EREV in id/variant)" % old)
        stats["powertrain_corrected"] += 1
    inventory["summary"]["r_int_039"] = {"present": True, **stats}
    print("R-INT-039 drivetrains/powertrains:", stats)
    return stats


# -- R-INT-040: Fiat 600e derived drivetrain, Duster MHEV powertrain fix (owner 2026-12-14) --
# The aggregate BEV row (POP / ICON / LA PRIMA / SPORT, 54 kWh) carries no drivetrain. The
# three siblings of the same model state FWD in the R-INT-038 fills, so the row follows them;
# the value is derived, labelled and flagged for research (gap only, never overwrite).
R_INT_040_DRIVETRAIN = {
    "fiat.600.alle-trims-pop-icon-la-prima-sport-elettrica-54-kwh.bev": ("FWD", "fiat.600e siblings state FWD"),
}

# The Dacia Duster "Expression Mild Hybrid 140" row is tagged BEV, but id and variant state a
# 1.2-litre mild hybrid petrol (103 kW / 140 PS, 1,199 ccm) with a 6-speed manual.
R_INT_040_POWERTRAIN = {
    "dacia.duster-expression-mild-hybrid-140-my26-103-kw-140-ps-1-199-ccm-6-gang-manual-fwd."
    "duster-expression-mild-hybrid-140-my26-103-kw-140-ps-1-199-ccm-6-gang-manual-fwd.bev":
        ("MHEV", "Mild Hybrid 140, 1,199 ccm"),
}


def _r_int_040_flag(c: dict[str, Any], fl: str) -> None:
    ef = c.setdefault("evidence_flags", [])
    if fl not in ef:
        ef.append(fl)


def r_int_040_integrate(inventory: dict[str, Any]) -> dict[str, Any]:
    stats = {"drivetrain_filled": 0, "powertrain_corrected": 0}
    by_id = {c["config_id"]: c for c in inventory["configurations"]}
    for cid, (dt, ev) in R_INT_040_DRIVETRAIN.items():
        c = by_id.get(cid)
        if c is None or c.get("drivetrain"):
            continue  # gap only: an existing value is never overwritten
        c["drivetrain"] = dt
        c["drivetrain_provenance"] = "derived:R-INT-040:" + ev
        c["drivetrain_confidence"] = "derived"
        c["drivetrain_needs_research"] = True
        stats["drivetrain_filled"] += 1
    for cid, (pt, ev) in R_INT_040_POWERTRAIN.items():
        c = by_id.get(cid)
        if c is None or c.get("powertrain") == pt:
            continue
        old = c.get("powertrain")
        c["powertrain"] = pt
        _r_int_040_flag(c, "R-INT-040: powertrain corrected %s->%s (%s)" % (old, pt, ev))
        stats["powertrain_corrected"] += 1
    inventory["summary"]["r_int_040"] = {"present": True, **stats}
    print("R-INT-040 drivetrains/powertrains:", stats)
    return stats


# -- R-INT-041: Skoda duplicate folds and the Tesla Long Range power error (owner 2026-12-14) --
# PART A: the same Skoda variant is stored twice under an old and a new id (candidates from
# the Qwen dup scan, checked row by row against consolidated_vehicle_inventory.json). Only
# pairs with the same body (SUV never folds with Coupe), the same trim and equipment line,
# the same battery/power/drivetrain and a live AT price within 3 % are folded. The survivor
# is the row with the newest generation id (gen2-facelift-2025 / model-period ids) unless
# that row has clearly fewer filled specs. A "Selection" trim is a separate variant and is
# never folded into a non-Selection row. r_int_041_integrate repeats the checks at run time
# and refuses a pair that no longer matches.
R_INT_041_FOLDS = (
    # group 16, SUV part: Enyaq 85 SUV. Both rows are non-Selection, 77 kWh / 210 kW / RWD
    # and carry the same 44,780 ab price; the old Strom-transcribed row has 7 filled specs
    # against 8 on the survivor. The gen2 row of this group is NOT folded (see the refusal
    # list: R-INT-034 keeps it price-free on purpose).
    ("skoda.enyaq.85-suv.bev",
     ["skoda.enyaq.bev-210-kw-286-ps-1-elektromotor-85.bev"]),
)

# Candidate pairs that must stay separate, with the reason that was checked in the ledger.
R_INT_041_REFUSED = (
    ("skoda.elroq.85.bev", "skoda.elroq.elroq-i-model-period-01-2025-04-2026.85-210-kw.bev",
     "AT price differs > 3 %: 53,850 observed_gross vs 46,620 observed_gross (+15.5 %)"),
    ("skoda.enyaq-coupe.bev-210-kw-286-ps-1-elektromotor-85.bev",
     "skoda.enyaq-coupe.gen2-facelift-2025.85.rwd.suv.my2026.bev",
     "AT price differs > 3 %: 44,780 ab vs 57,890 list (+29.3 %)"),
    ("skoda.enyaq.85-suv.bev", "skoda.enyaq.gen2-facelift-2025.85.rwd.suv.my2026.bev",
     "newest-generation row is the R-INT-034 current config, kept price-free by the round-12 "
     "vetting; folding the priced old row in would invent a current price, folding it away "
     "would drop the curated row"),
    ("skoda.enyaq.gen2-facelift-2025.rs.awd.suv.my2026.bev",
     "skoda.enyaq.bev-250-kw-340-ps-2-elektromotoren-rs.bev",
     "true duplicate (79 kWh / 250 kW / AWD, 60,390 AT on both), but the newest-generation row "
     "is the R-INT-034 config whose copied-hardware evidence contract pins copied:same_hardware; "
     "folded old-generation provenance would break it, so it stays for a separate decision"),
    ("skoda.enyaq-coupe.gen2-facelift-2025.rs.awd.suv.my2026.bev",
     "skoda.enyaq-coupe.bev-250-kw-340-ps-2-elektromotoren-rs.bev",
     "true duplicate (79 kWh / 250 kW / AWD, 63,090 AT on both), blocked by the same R-INT-034 "
     "copied-hardware evidence contract on the newest-generation row"),
    ("skoda.enyaq.85-suv.bev", "skoda.enyaq.85-selection-suv.bev",
     "different trim: Selection is a separate variant"),
    ("skoda.enyaq.coup-85.bev", "skoda.enyaq.coup-85-selection.bev",
     "different trim: Selection is a separate variant"),
    ("skoda.enyaq.85-suv.bev", "skoda.enyaq.coup-85.bev",
     "different body: Coupe never folds into SUV"),
    ("skoda.enyaq.bev-220-kw-299-ps-2-elektromotoren-85x.bev", "skoda.enyaq.85x-selection-suv.bev",
     "different trim: Selection is a separate variant"),
)

# PART B: the pre-Highland Model 3 Long Range AWD and the pre-Juniper Model Y Long Range AWD
# (MY2021-2023) carry 338 kW, which is the Performance figure: the nexus observation 281
# behind both rows is the record the Performance rows use. No repo source states the Long
# Range AWD power of these two rows; the only Long Range AWD figure in the ledger (255 kW,
# ROSETTA NX-65-9) belongs to the MY2024-2025 Model Y row, so copying it across the year
# span would be an invention. The value is cleared and the field marked for research.
R_INT_041_TESLA_LR = (
    "tesla.model-3.pre-highland.long-range-awd.bev",
    "tesla.model-y.pre-juniper.long-range-awd.2021-2023.bev",
)


def _r_int_041_body(c: dict[str, Any]) -> str:
    text = " ".join(str(x or "") for x in (c["config_id"], c.get("model"), c.get("variant"))).lower()
    return "coupe" if ("coup" in text or "coup\u00e9" in text) else "suv"


def _r_int_041_selection(c: dict[str, Any]) -> bool:
    text = " ".join(str(x or "") for x in (c["config_id"], c.get("trim"), c.get("variant"))).lower()
    return "selection" in text


def _r_int_041_hardware(c: dict[str, Any]) -> tuple[Any, Any, Any]:
    sp = c.get("specs") or {}
    battery = sp.get("battery_usable_kwh") or sp.get("battery_gross_kwh") or sp.get("battery_unspecified_kwh")
    power = sp.get("electric_peak_power_kw") or sp.get("system_power_kw") or sp.get("electric_continuous_power_kw")
    return (battery, power, c.get("drivetrain"))


def _r_int_041_live_at(c: dict[str, Any]) -> list[float]:
    return [float(m["price_value"]) for m in c.get("market_observations") or []
            if m.get("market") == "AT" and m.get("price_value")
            and not str(m.get("price_basis") or "").startswith("superseded")]


def _r_int_041_refusal(keep: dict[str, Any], fold: dict[str, Any]) -> str | None:
    """The reason a pair must stay separate, or None when the fold is safe."""
    if _r_int_041_body(keep) != _r_int_041_body(fold):
        return "different body: %s vs %s" % (_r_int_041_body(keep), _r_int_041_body(fold))
    if _r_int_041_selection(keep) != _r_int_041_selection(fold):
        return "different trim: Selection is a separate variant"
    if _r_int_041_hardware(keep) != _r_int_041_hardware(fold):
        return "different hardware: %s vs %s" % (_r_int_041_hardware(keep), _r_int_041_hardware(fold))
    prices = _r_int_041_live_at(keep) + _r_int_041_live_at(fold)
    if prices and max(prices) > min(prices) * 1.03:
        return "AT price differs > 3 %%: %s vs %s" % (min(prices), max(prices))
    return None


def r_int_041_integrate(inventory: dict[str, Any]) -> dict[str, Any]:
    stats: dict[str, Any] = {"present": True, "groups": 0, "folded": 0, "refused": 0,
                             "tesla_cleared": 0, "tesla_kept": 0}
    for pair in R_INT_041_REFUSED:
        print("R-INT-041 refuse fold %s <- %s: %s" % pair)
        stats["refused"] += 1
    for keep_id, merged in R_INT_041_FOLDS:
        by_id = {c["config_id"]: c for c in inventory["configurations"]}
        if keep_id not in by_id:
            print("R-INT-041 fold skipped: survivor missing:", keep_id)
            stats["refused"] += 1
            continue
        accepted: list[str] = []
        for m in merged:
            if m not in by_id:
                print("R-INT-041 fold skipped: row already gone:", m)
                continue
            why = _r_int_041_refusal(by_id[keep_id], by_id[m])
            if why:
                print("R-INT-041 refuse fold %s <- %s: %s" % (keep_id, m, why))
                stats["refused"] += 1
                continue
            accepted.append(m)
        if not accepted:
            continue
        r_int_031_fold(inventory, keep_id, accepted)
        for m in accepted:
            print("R-INT-041 fold %s <- %s" % (keep_id, m))
        stats["groups"] += 1
        stats["folded"] += len(accepted)
    by_id = {c["config_id"]: c for c in inventory["configurations"]}
    for cid in R_INT_041_TESLA_LR:
        c = by_id.get(cid)
        if c is None:
            continue
        sp = c.setdefault("specs", {})
        if sp.get("electric_peak_power_kw") != 338.0:
            stats["tesla_kept"] += 1
            continue
        sp["electric_peak_power_kw"] = None
        (c.get("spec_provenance") or {}).pop("electric_peak_power_kw", None)
        (c.get("spec_confidence") or {}).pop("electric_peak_power_kw", None)
        nrf = c.setdefault("needs_research_fields", [])
        if "electric_peak_power_kw" not in nrf:
            nrf.append("electric_peak_power_kw")
        ef = c.setdefault("evidence_flags", [])
        note = ("R-INT-041: peak power 338 kW cleared (Performance value copied from the same "
                "nexus observation 281); no repo source for the Long Range AWD value")
        if note not in ef:
            ef.append(note)
        stats["tesla_cleared"] += 1
    inventory["summary"]["r_int_041"] = dict(stats)
    print("R-INT-041 Skoda folds / Tesla power:", stats)
    return stats


# -- R-INT-042: vetted research fills (owner 2026-12-14) --------------------------------
# 27 vetted research values (20 drivetrains, 7 AT list prices) with source_url and quote,
# researched by the owner's agents. Values only fill gaps (never overwrite); historical /
# not_sold_new / used_market_only configs are skipped. Drivetrain provenance is
# "research:R-INT-042:<source_url>" with drivetrain_confidence from source_type (official
# or database) and drivetrain_needs_research True. A price fills only a config with no
# live AT prefill price (same liveness rule as R-INT-038): basis "ab", confidence
# "research", dated with source_date. Runs after R-INT-041.
# R-INT-043 reuses the same integration for a second digest (fills_file/tag), running
# after the R-INT-042 pass; the summary key is the lowercased tag.
def r_int_042_integrate(inventory: dict[str, Any],
                        fills_file: str = "r_int_042_research_fills.json",
                        tag: str = "R-INT-042") -> dict[str, Any]:
    from shadow_pack import list_price_basis as _lpb
    fills = json.loads((ROOT / "data/inventory" / fills_file).read_text(encoding="utf-8"))
    by_id = {c["config_id"]: c for c in inventory["configurations"]}
    for c in inventory["configurations"]:
        for old in c.get("merged_from") or []:
            by_id.setdefault(old, c)
    stats: dict[str, int] = {}

    def bump(k):
        stats[k] = stats.get(k, 0) + 1

    def flag(c, f):
        nrf = c.setdefault("needs_research_fields", [])
        if f not in nrf:
            nrf.append(f)

    for r in fills:
        c = by_id.get(r["config_id"])
        if c is None:
            bump("unknown_config")
            continue
        f, v = r["field"], r["value"]
        if c.get("market_status") in ("historical", "not_sold_new", "used_market_only"):
            bump("skipped_old_generation")
            continue
        prov = "research:" + tag + ":" + (r.get("source_url") or "")
        if f == "drivetrain":
            if c.get("drivetrain"):
                bump("drivetrain_present")
                continue
            c["drivetrain"] = v
            c["drivetrain_provenance"] = prov
            c["drivetrain_confidence"] = r.get("source_type") or "database"
            c["drivetrain_needs_research"] = True
            flag(c, "drivetrain")
            bump("drivetrain")
        elif f == "at_list_price_eur":
            live = [m for m in c.get("market_observations") or []
                    if m.get("market") == "AT" and m.get("price_value")
                    and not str(m.get("price_basis") or "").startswith("superseded")
                    and _lpb(m.get("price_basis")) is not None]
            if live:
                bump("price_present")
                continue
            c.setdefault("market_observations", []).append({
                "market": "AT", "currency": "EUR", "price_value": float(v), "price_basis": "ab",
                "price_date": str(r.get("source_date") or "")[:10] or None, "vat_status": "brutto_incl_vat",
                "source_url": r.get("source_url") or "", "source_id": tag, "source_ids": [tag],
                "note": "research fill, official AT source; needs_research",
                "kind": "list_price_observation", "confidence": "research"})
            flag(c, "price")
            bump("at_price")
    key = tag.lower().replace("-", "_")
    inventory["summary"][key] = {"present": True, **stats}
    print(tag, "research fills:", stats)
    return stats


# -- R-INT-044: BYD Atto 2 is front-wheel drive (owner decision 2026-12-15) --------------
# Owner decision 2026-12-15 based on the official BYD source ("Front-wheel drive"):
# every byd.atto-2.* config gets drivetrain FWD with official confidence and no research
# flag. This supersedes the earlier RWD assumption (the R-INT-039 FWD->RWD correction,
# now removed, and the R-INT-038 vetting rejection of the agent FWD fill, now lifted).
# Runs after the earlier passes so it overwrites whatever they recorded.
R_INT_044_SOURCE_URL = "https://www.byd.com/sg/car/atto2"
R_INT_044_FLAG = ("R-INT-044: owner decision 2026-12-15 - BYD Atto 2 is front-wheel drive "
                  "(official BYD source states 'Front-wheel drive', " + R_INT_044_SOURCE_URL + "); "
                  "supersedes the earlier RWD assumption (R-INT-039 FWD->RWD correction, removed)")


def r_int_044_integrate(inventory: dict[str, Any]) -> dict[str, Any]:
    stats = {"drivetrain_set": 0}
    for c in inventory["configurations"]:
        if not c["config_id"].startswith("byd.atto-2."):
            continue
        c["drivetrain"] = "FWD"
        c["drivetrain_provenance"] = "official:R-INT-044:" + R_INT_044_SOURCE_URL
        c["drivetrain_confidence"] = "official"
        c["drivetrain_needs_research"] = False
        nrf = c.get("needs_research_fields") or []
        if "drivetrain" in nrf:
            nrf.remove("drivetrain")
        ef = c.setdefault("evidence_flags", [])
        if R_INT_044_FLAG not in ef:
            ef.append(R_INT_044_FLAG)
        stats["drivetrain_set"] += 1
    inventory["summary"]["r_int_044"] = {"present": True, **stats}
    print("R-INT-044 BYD Atto 2 FWD:", stats)
    return stats


# -- R-INT-045: best deterministic price (BDP) from the closest market (owner 2026-12-15) --
# A current config (not historical / not_sold_new / used_market_only) with NO live Austrian
# list/ab prefill price takes the closest market's list price as its AT price: Germany first,
# else Italy. The source price is picked with the same rules as the AT prefill: list/ab bases
# only (shadow_pack.list_price_basis), not superseded, not historical, at most two years old
# (owner decision 2026-12, same cutoff as the R-INT-034 price-age rule); the choice among the
# candidates is delegated to shadow_gateway.Gateway.price_refs, the AT prefill itself, so
# competing prices the prefill calls ambiguous yield NO BDP; dealer/leasing/stock/promo/
# marketplace observations never qualify (list_price_basis refuses them). The new AT observation keeps
# basis "bdp", the source market, the source price date, provenance
# "bdp:R-INT-045:<original provenance>", confidence "bdp" and needs_research. A config with a
# real AT price is never touched. Runs after the R-INT-046 replace/drop pass and before the
# R-INT-046 relabel pass.
R_INT_045_MIN_MONTH = "2024-12"  # two years before the owner decision (2026-12-15)


def r_int_045_pick(observations: list[dict[str, Any]], market: str) -> dict[str, Any] | None:
    """The best list/ab price observation for one market under the AT-prefill rules, or None.

    The choice itself is delegated to shadow_gateway.Gateway.price_refs — the very function the
    AT prefill uses — so BDP can never resolve a case the prefill calls ambiguous: competing
    values in the winning tier yield NO BDP unless the newest numbered NEXUS source carries a
    single value. Only the candidate set is filtered here (list/ab bases, not superseded, not
    historical, at most two years old).
    """
    from shadow_gateway import Gateway
    from shadow_pack import list_price_basis as _lpb
    eligible = []
    for o in observations or []:
        if o.get("market") != market or str(o.get("currency") or "EUR") != "EUR":
            continue
        v = o.get("price_value")
        if not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v) or v <= 0:
            continue
        basis = str(o.get("price_basis") or "")
        if o.get("kind") == "historical" or basis == "historical_list_price" or o.get("superseded_by"):
            continue
        if _lpb(basis) is None:  # superseded/dealer/leasing/promo/observed/marketplace never qualify
            continue
        d = str(o.get("price_date") or "")
        if d and d[:7] < R_INT_045_MIN_MONTH:  # older than two years: never a current price
            continue
        ids = o.get("source_ids") or ([o["source_id"]] if o.get("source_id") else [])
        if not isinstance(ids, list):
            ids = [ids]
        # price_refs reads o["price_date"] directly; some ledger observations omit the key
        eligible.append({**o, "price_date": o.get("price_date"), "source_ids_json": json.dumps(ids)})
    if not eligible:
        return None
    res = Gateway.price_refs({"observations": eligible}, market)
    if res.get("ambiguous") or res.get("prefill") is None:
        return None
    best = [o for o in eligible if o["price_value"] == res["prefill"]]
    dated = [o for o in best if o.get("price_date") == res.get("date")]
    return (dated or best)[0]


def r_int_045_integrate(inventory: dict[str, Any]) -> dict[str, Any]:
    from shadow_pack import list_price_basis as _lpb
    stats = {"de": 0, "it": 0, "none": 0}
    for c in inventory["configurations"]:
        if c.get("market_status") in ("historical", "not_sold_new", "used_market_only"):
            continue
        mos = c.get("market_observations") or []
        # a live AT list/ab prefill price (production rule, shadow_pack) means: never touch
        live_at = [m for m in mos
                   if m.get("market") == "AT" and m.get("price_value")
                   and not str(m.get("price_basis") or "").startswith("superseded")
                   and m.get("kind") != "historical"
                   and str(m.get("price_basis")) != "historical_list_price"
                   and _lpb(m.get("price_basis")) is not None]
        if live_at:
            continue
        src_market, src = "DE", r_int_045_pick(mos, "DE")
        if src is None:
            src_market, src = "IT", r_int_045_pick(mos, "IT")
        if src is None:
            stats["none"] += 1
            continue
        orig_prov = str(src.get("source_url") or src.get("source_id") or "unknown")
        c.setdefault("market_observations", []).append({
            "market": "AT", "currency": "EUR", "price_value": float(src["price_value"]),
            "price_basis": "bdp", "price_date": src.get("price_date"),
            "vat_status": src.get("vat_status") or "unknown",
            "source_market": src_market,
            "source_url": src.get("source_url") or "",
            "source_id": "R-INT-045", "source_ids": ["R-INT-045"],
            "provenance": "bdp:R-INT-045:" + orig_prov,
            "note": (f"R-INT-045 best deterministic price (owner decision 2026-12-15): no live AT "
                     f"list/ab price, so the closest-market ({src_market}) list price is the AT price; "
                     "needs_research"),
            "kind": "list_price_observation", "confidence": "bdp",
            "needs_research": True,
        })
        stats[src_market.lower()] += 1
    inventory["summary"]["r_int_045"] = {"present": True, **stats}
    print("R-INT-045 best deterministic prices:", stats)
    return stats


# -- R-INT-046: price and spec fixes from the 2026-12-15 copied-price audit --
# Part A (data/inventory/r_int_046_price_fixes.csv) audits the AT prices that earlier rounds
# copied from a model base or another market onto BEV rows:
#   replace - the copied AT price observation is superseded and the row's own trim price
#             becomes a new AT observation that copies the source/provenance of the config
#             named in the CSV provenance (basis as stated there), labelled
#             "R-INT-046: own trim price";
#   relabel - the copied AT price stays but its basis becomes "ab_model" (a model-level
#             starting price, NOT a trim price; shadow_pack.list_price_basis returns None
#             for it, so it can never be a prefill basis);
#   drop    - the copied AT price is superseded with the audit reason;
#   keep    - nothing.
# Rows whose config_id ends in ".ice" or whose inventory powertrain is not BEV are skipped.
# Replace/drop run BEFORE R-INT-045 so the BDP step is recomputed on the corrected rows (a
# dropped AT price can fall back to the closest-market BDP). The relabel pass runs AFTER the
# BDP step: some relabel rows (DS N°4/N°7) carry no AT observation at all until BDP copies
# the model-level DE price, and the audit wants exactly that copied price relabelled.
# Part B: clear two implausible spec values (needs_research), correct the KGM Actyon
# powertrain to HEV and flag the Enyaq 60 weight pair (payload 229 kg) without changing it.
R_INT_046_CSV = ROOT / "data/inventory/r_int_046_price_fixes.csv"

# (config_id, spec field, implausible value, evidence note)
R_INT_046_SPEC_CLEARS = (
    ("bmw.x5.i-60-xdrive-g65-bev.awd.my2027.bev", "battery_usable_kwh", 141.2,
     "implausible usable battery for a BEV of this class"),
)
# config_id prefix match (the audit row names the id with a wildcard suffix)
R_INT_046_SPEC_CLEAR_PREFIXES = (
    ("bmw.ix.xdrive45-300-kw-408-ps-bev-94-8-kwh-netto-awd-1-",
     "wltp_consumption_kwh_100km", 58.9, "implausible WLTP consumption for a 94.8 kWh iX xDrive45"),
)
R_INT_046_POWERTRAIN_FIXES = {
    "kgm.actyon.standard.suv-5-door.bev":
        ("HEV", "battery 1.83 kWh; official KGM page lists a 1.5 l gasoline engine"),
}
# (config_id, fields, evidence note) - flagged needs_research, values unchanged
R_INT_046_RESEARCH_FLAGS = (
    ("skoda.enyaq.facelift-2025.60.rwd.suv.my2025.bev",
     ("at_own_weight_kg", "gross_vehicle_weight_kg"),
     "payload 229 kg (2504 - 2275) is implausibly low; values kept, flagged for research"),
)


def _r_int_046_rows() -> list[dict[str, Any]]:
    import csv as _csv
    with R_INT_046_CSV.open(encoding="utf-8", newline="") as fh:
        return list(_csv.DictReader(fh))


def _r_int_046_live_at(m: dict[str, Any]) -> bool:
    return bool(m.get("market") == "AT"
                and not str(m.get("price_basis") or "").startswith("superseded")
                and m.get("kind") != "historical"
                and m.get("price_basis") != "historical_list_price"
                and not m.get("superseded_by"))


def _r_int_046_flag(c: dict[str, Any], fl: str) -> None:
    ef = c.setdefault("evidence_flags", [])
    if fl not in ef:
        ef.append(fl)


def _r_int_046_proposed(prov: str) -> dict[str, Any]:
    """Parse the "PROPOSED own AT: ..." segment of a CSV provenance cell."""
    seg = str(prov or "").split(" || CURRENT")[0].replace("PROPOSED own AT: ", "", 1)

    def grab(pattern: str) -> str | None:
        m = re.search(pattern, seg)
        return m.group(1).strip() if m else None

    return {
        "config": grab(r"config=([^;]+)"),
        "price": grab(r"\bAT ([\d.]+) EUR"),
        "basis": grab(r"basis=([^;]+)"),
        "date": grab(r"date=([^;]*)"),
        "vat": grab(r"vat=([^;]*)"),
        "source_id": grab(r"source_id=([^;]+)"),
        "url": grab(r"url=([^;]+)"),
        "note": grab(r"note=(.*)$"),
    }


def _r_int_046_supersede(m: dict[str, Any]) -> None:
    m["superseded_by"] = "R-INT-046"
    if not str(m.get("price_basis") or "").startswith("superseded:"):
        m["price_basis"] = "superseded:" + str(m.get("price_basis") or "unknown")


def _r_int_046_price_targets(c: dict[str, Any], value: float) -> list[dict[str, Any]]:
    return [m for m in c.get("market_observations") or []
            if _r_int_046_live_at(m)
            and abs(float(m.get("price_value") or 0) - value) <= 0.005]


def _r_int_046_replace(c: dict[str, Any], row: dict[str, Any],
                       by_id: dict[str, Any], stats: dict[str, Any]) -> None:
    cur = float(row["current_price"])
    new_value = float(row["proposed_price"])
    mos = c.setdefault("market_observations", [])
    targets = _r_int_046_price_targets(c, cur)
    if not targets:
        stats["unmatched"] += 1
        print("R-INT-046 replace unmatched: %s has no live AT price %s" % (c["config_id"], cur))
        return
    prop = _r_int_046_proposed(row["provenance"])
    # copy the source/provenance of the config named in the CSV provenance cell
    src_obs = None
    src_cfg = by_id.get(prop["config"]) if prop["config"] else None
    if src_cfg is not None:
        cands = [m for m in src_cfg.get("market_observations") or []
                 if m.get("market") == "AT"
                 and abs(float(m.get("price_value") or 0) - new_value) <= 0.005]
        src_obs = (cands or [None])[0]
    if src_obs is not None:
        new = dict(src_obs)
    else:
        new = {"price_date": prop["date"], "vat_status": prop["vat"] or "brutto_incl_vat",
               "source_url": prop["url"] or "", "source_id": prop["source_id"] or "R-INT-046",
               "note": prop["note"] or ""}
    new.update({
        "market": "AT", "currency": "EUR",
        "price_value": new_value,
        "price_basis": row["proposed_basis"],
        "note": ("R-INT-046: own trim price" + ("; " + str(new.get("note")) if new.get("note") else "")),
        "kind": "list_price_observation",
    })
    new.setdefault("vat_status", "brutto_incl_vat")
    new.setdefault("source_id", "R-INT-046")
    new.setdefault("confidence", "secondary-official")
    ids = new.get("source_ids") or [new["source_id"]]
    new["source_ids"] = list(ids) + (["R-INT-046"] if "R-INT-046" not in ids else [])
    for m in targets:
        _r_int_046_supersede(m)
    mos.append(new)
    _r_int_046_flag(c, "R-INT-046: AT price replaced %s -> %s (%s, own trim price from %s)"
                    % (f"{cur:g}", f"{new_value:g}", row["proposed_basis"], prop["config"] or "?"))
    stats["replaced"] += 1


def _r_int_046_drop(c: dict[str, Any], row: dict[str, Any], stats: dict[str, Any]) -> None:
    cur = float(row["current_price"])
    targets = _r_int_046_price_targets(c, cur)
    if not targets:
        stats["unmatched"] += 1
        print("R-INT-046 drop unmatched: %s has no live AT price %s" % (c["config_id"], cur))
        return
    for m in targets:
        _r_int_046_supersede(m)
        m["note"] = (str(m.get("note") or "") + "; R-INT-046 drop: " + row["reason"]).lstrip("; ")
    _r_int_046_flag(c, "R-INT-046: copied AT price %s dropped (%s)" % (f"{cur:g}", row["reason"]))
    stats["dropped"] += 1


def _r_int_046_relabel_row(c: dict[str, Any], row: dict[str, Any], stats: dict[str, Any]) -> bool:
    cur = float(row["current_price"])
    targets = [m for m in _r_int_046_price_targets(c, cur)
               if m.get("price_basis") != "ab_model"]
    if not targets:
        return False
    for m in targets:
        m["price_basis"] = "ab_model"
        m["note"] = (str(m.get("note") or "")
                     + "; R-INT-046 relabel: model-level starting price (ab_model), "
                       "not a trim price").lstrip("; ")
    _r_int_046_flag(c, "R-INT-046: AT price %s relabelled ab_model (model-level starting "
                       "price, never a prefill)" % f"{cur:g}")
    stats["relabelled"] += 1
    return True


def r_int_046_spec_fixes(inventory: dict[str, Any], stats: dict[str, Any]) -> None:
    by_id = {c["config_id"]: c for c in inventory["configurations"]}

    def clear(c: dict[str, Any], field: str, value: float, why: str) -> None:
        sp = c.setdefault("specs", {})
        if sp.get(field) != value:
            stats["specs_unmatched"] += 1
            print("R-INT-046 spec clear skipped: %s.%s != %s" % (c["config_id"], field, value))
            return
        sp[field] = None
        (c.get("spec_provenance") or {}).pop(field, None)
        (c.get("spec_confidence") or {}).pop(field, None)
        nrf = c.setdefault("needs_research_fields", [])
        if field not in nrf:
            nrf.append(field)
        _r_int_046_flag(c, "R-INT-046: %s %s cleared (%s); needs_research" % (field, value, why))
        stats["specs_cleared"] += 1

    for cid, field, value, why in R_INT_046_SPEC_CLEARS:
        if (c := by_id.get(cid)) is not None:
            clear(c, field, value, why)
    for prefix, field, value, why in R_INT_046_SPEC_CLEAR_PREFIXES:
        for c in inventory["configurations"]:
            if c["config_id"].startswith(prefix):
                clear(c, field, value, why)
    for cid, (pt, ev) in R_INT_046_POWERTRAIN_FIXES.items():
        c = by_id.get(cid)
        if c is None or c.get("powertrain") == pt:
            continue
        old = c.get("powertrain")
        c["powertrain"] = pt
        _r_int_046_flag(c, "R-INT-046: powertrain corrected %s->%s (%s)" % (old, pt, ev))
        stats["powertrain_corrected"] += 1
    for cid, fields, why in R_INT_046_RESEARCH_FLAGS:
        c = by_id.get(cid)
        if c is None:
            continue
        nrf = c.setdefault("needs_research_fields", [])
        for field in fields:
            if field not in nrf:
                nrf.append(field)
        _r_int_046_flag(c, "R-INT-046: %s flagged needs_research (%s)" % ("/".join(fields), why))
        stats["research_flagged"] += 1


def r_int_046_integrate(inventory: dict[str, Any]) -> dict[str, Any]:
    """R-INT-046 part A replace/drop + part B spec fixes. Runs BEFORE r_int_045_integrate.

    Returns the stats dict; r_int_046_relabel (called after the BDP step) finishes the
    relabel rows and writes the summary entry.
    """
    stats: dict[str, Any] = {"rows": 0, "replaced": 0, "dropped": 0, "relabelled": 0,
                             "kept": 0, "skipped_non_bev": 0, "unmatched": 0,
                             "specs_cleared": 0, "specs_unmatched": 0,
                             "powertrain_corrected": 0, "research_flagged": 0}
    by_id = {c["config_id"]: c for c in inventory["configurations"]}
    relabel_rows: list[tuple[dict[str, Any], dict[str, Any]]] = []
    for row in _r_int_046_rows():
        stats["rows"] += 1
        action = (row.get("action") or "").strip()
        if action == "keep":
            stats["kept"] += 1
            continue
        cid = row["config_id"]
        c = by_id.get(cid)
        if c is None or cid.endswith(".ice") or c.get("powertrain") != "BEV":
            stats["skipped_non_bev"] += 1
            continue
        if action == "replace":
            _r_int_046_replace(c, row, by_id, stats)
        elif action == "drop":
            _r_int_046_drop(c, row, stats)
        elif action == "relabel":
            relabel_rows.append((c, row))
        else:
            print("R-INT-046 unknown action %r for %s" % (action, cid))
            stats["unmatched"] += 1
    r_int_046_spec_fixes(inventory, stats)
    print("R-INT-046 price/spec fixes (pre-BDP):", stats)
    inventory["summary"]["r_int_046"] = {"present": True, **stats}
    global _R_INT_046_PENDING_RELABEL
    _R_INT_046_PENDING_RELABEL = relabel_rows
    return stats


# relabel rows waiting for the post-BDP pass, filled by r_int_046_integrate
_R_INT_046_PENDING_RELABEL: list[tuple[dict[str, Any], dict[str, Any]]] = []


def r_int_046_relabel(inventory: dict[str, Any]) -> dict[str, Any]:
    """R-INT-046 relabel pass. Runs AFTER r_int_045_integrate (the BDP step): relabel rows
    whose config had no AT observation before BDP (DS N°4/N°7) relabel the price BDP just
    copied; the others relabel their pre-existing copied AT price."""
    global _R_INT_046_PENDING_RELABEL
    stats = inventory["summary"]["r_int_046"]
    pending, _R_INT_046_PENDING_RELABEL = _R_INT_046_PENDING_RELABEL, []
    for c, row in pending:
        if not _r_int_046_relabel_row(c, row, stats):
            stats["unmatched"] += 1
            print("R-INT-046 relabel unmatched: %s has no live AT price %s"
                  % (c["config_id"], row["current_price"]))
    print("R-INT-046 price/spec fixes (final):", stats)
    return stats


def r_int_034_integrate(inventory: dict[str, Any]) -> dict[str, Any]:
    """R-INT-034: round-11/12/13 AT prices and the current Enyaq/G9 configurations.

    The digest (scripts/r_int_034_round11.py) carries every accepted vetting row
    (basis list for exact list rows, ab for from rows, needs_research as vetted),
    observed-only and DE-only values, the two new current-generation families
    (Skoda Enyaq / Enyaq Coupe facelift and XPeng G9 MY2026) and the vetted
    not-sold-new statuses. Existing values are never overwritten: an equal price
    is kept, a new list price supersedes the older AT list/from observation.
    """
    stats: dict[str, Any] = {"present": False, "created": 0, "prices_added": 0,
                             "prices_kept": 0, "prices_superseded": 0,
                             "observed_added": 0, "promo_added": 0, "de_added": 0,
                             "historical_prices": 0, "observations_kept": 0,
                             "specs_applied": 0, "spec_conflicts": 0,
                             "consensus_upgrades": 0, "not_sold_new": 0,
                             "not_sold_new_already_marked": 0, "historical": 0,
                             "pre_existing_ids_lost": 0}
    dig_path = ROSETTA_R_INT_034_DIGEST_PATH
    if not dig_path.exists():
        return stats
    dig = json.loads(dig_path.read_text(encoding="utf-8"))
    if dig.get("work_order") != "R-INT-034":
        return stats
    stats["present"] = True
    pre_ids = [c["config_id"] for c in inventory["configurations"]]
    tesla_before = sum(1 for c in inventory["configurations"] if c.get("make") == "Tesla")
    by_id = {c["config_id"]: c for c in inventory["configurations"]}

    # -- fail loud: every existing digest config must be in the ledger -------------------
    missing = [e["config_id"] for e in (dig.get("configs") or [])
               if e["config_id"] not in by_id]
    for n in (dig.get("not_sold_new") or []):
        if n["config_id"] not in by_id:
            missing.append(n["config_id"])
    if missing:
        raise ValueError("R-INT-034: digest configs missing from the ledger: "
                         + ", ".join(missing[:10]))

    # -- 1. create the new current-generation configurations ------------------------------
    for nc in (dig.get("new_configs") or []):
        cid = nc["config_id"]
        if cid in by_id:
            raise ValueError("R-INT-034: new config already exists: " + cid)
        row = {
            "config_id": cid,
            "identity_status": "RESOLVED_CONFIGURATION",
            "make": nc["make"],
            "make_slug": nc["make_slug"],
            "model": nc["model"],
            "model_slug": nc["model_slug"],
            "generation": nc.get("generation"),
            "variant": nc["variant"],
            "trim": nc.get("trim"),
            "model_year": nc.get("model_year"),
            "powertrain": nc["powertrain"],
            "drivetrain": nc["drivetrain"],
            "gearbox": None,
            "body_style": nc.get("body_style"),
            "specs": make_empty_specs(),
            "spec_provenance": {},
            "spec_confidence": {},
            "spec_basis": {},
            "spec_assertions": [],
            "conflicts": [],
            "market_observations": [],
            "provenance": [],
            "source_kinds": [],
            "quarantine_notices": [],
            "evidence_flags": ["R-INT-034: new current-generation config (owner decision "
                               "2026-12-14); hardware copied from " + nc["hardware_from"]],
            "needs_research_fields": [],
            "confidence": "research",
            "research_visibility": "INTERNAL_PREVIEW",
            "hidden_shell": False,
            "merged_from": [],
        }
        inventory["configurations"].append(row)
        by_id[cid] = row
        stats["created"] += 1

    # -- 2. specs and observations of the new configs -------------------------------------
    for nc in (dig.get("new_configs") or []):
        row = by_id[nc["config_id"]]
        for field, meta in (nc.get("specs") or {}).items():
            before = (row.get("specs") or {}).get(field)
            r_int_033_apply_spec(row, field, meta, stats)
            if before is None and (row.get("specs") or {}).get(field) is not None:
                stats["specs_applied"] += 1
        for field in (nc.get("needs_research_fields") or []):
            if (row.get("specs") or {}).get(field) is None \
                    and field not in row["needs_research_fields"]:
                row["needs_research_fields"].append(field)
        for obs in (nc.get("observations") or []):
            r_int_034_observation(row, obs, stats)

    # -- 3. existing configs: specs, observations, market status --------------------------
    for e in (dig.get("configs") or []):
        row = by_id[e["config_id"]]
        applied: list[str] = []
        for field, meta in (e.get("specs") or {}).items():
            before = (row.get("specs") or {}).get(field)
            r_int_033_apply_spec(row, field, meta, stats)
            if before is None and (row.get("specs") or {}).get(field) is not None:
                applied.append(field)
                stats["specs_applied"] += 1
        for obs in (e.get("observations") or []):
            applied.append(r_int_034_observation(row, obs, stats))
        ms = e.get("market_status")
        if ms:
            row["market_status"] = ms["status"]
            row["market_status_reason"] = ms["reason"]
            stats["historical"] += 1
            applied.append("market_status " + ms["status"])
        if applied:
            flag = ("R-INT-034: " + str(row.get("make")) + " " + str(row.get("model"))
                    + " " + str(row.get("variant"))[:60] + "; " + ", ".join(applied))
            if flag not in row.setdefault("evidence_flags", []):
                row["evidence_flags"].append(flag)

    # -- 4. not sold new: only when no status is set (never overwrite one) ----------------
    for n in (dig.get("not_sold_new") or []):
        row = by_id[n["config_id"]]
        if row.get("market_status") is None:
            row["market_status"] = "not_sold_new"
            row["market_status_reason"] = n["reason"]
            stats["not_sold_new"] += 1
            flag = "R-INT-034: market_status not_sold_new - " + n["reason"]
            if flag not in row.setdefault("evidence_flags", []):
                row["evidence_flags"].append(flag)
        else:
            stats["not_sold_new_already_marked"] += 1

    # -- 5. safety: no pre-existing config_id may be lost --------------------------------
    now_ids = {c["config_id"] for c in inventory["configurations"]}
    lost = [cid for cid in pre_ids if cid not in now_ids]
    stats["pre_existing_ids_lost"] = len(lost)
    if lost:
        raise ValueError("R-INT-034: config ids lost: " + ", ".join(sorted(lost)[:20]))
    tesla_after = sum(1 for c in inventory["configurations"] if c.get("make") == "Tesla")
    if tesla_before != tesla_after or tesla_after != 26:
        raise ValueError(f"R-INT-034: Tesla baseline changed: {tesla_before} -> {tesla_after}")

    touched = {e["config_id"] for e in (dig.get("configs") or [])}
    touched |= {nc["config_id"] for nc in (dig.get("new_configs") or [])}
    touched |= {n["config_id"] for n in (dig.get("not_sold_new") or [])}
    for cid in touched:
        row = by_id.get(cid)
        if row is not None:
            row["completeness_score"] = compute_completeness_score(row)
    inventory["configurations"].sort(
        key=lambda c: (c["make"], c["model"], -c["completeness_score"], c["variant"], c["config_id"]))
    inventory["summary"]["r_int_034"] = dict(stats)
    print("R-INT-034 round-11/12/13 prices:", {k: v for k, v in stats.items() if k != "present"})
    return stats


def write_sqlite_db(
    db_path: Path,
    inventory: dict[str, Any],
    *,
    staged_observations: list[dict[str, Any]] | None = None,
) -> dict[str, int]:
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
                model_year_from INTEGER,
                model_year_to INTEGER,
                merged_from_json TEXT,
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
                wltp_co2_g_km REAL,
                wltp_co2_weighted_g_km REAL,
                fuel_type TEXT,
                phev_discharged_l_100km REAL,
                completeness_score INTEGER NOT NULL,
                source_count INTEGER NOT NULL,
                conflict_count INTEGER NOT NULL,
                quarantine_count INTEGER NOT NULL,
                confidence TEXT NOT NULL,
                identity_status TEXT NOT NULL,
                market_status TEXT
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
                source_ids_json TEXT NOT NULL,
                source_market TEXT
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
                    model_year_from, model_year_to, merged_from_json,
                    powertrain, drivetrain, body_style,
                    electric_continuous_power_kw, electric_peak_power_kw, system_power_kw, combustion_power_kw,
                    battery_usable_kwh, battery_gross_kwh, battery_unspecified_kwh,
                    wltp_consumption_kwh_100km, measured_consumption_kwh_100km, wltp_consumption_l_100km,
                    wltp_range_km, measured_range_km, at_own_weight_kg, curb_weight_kg, gross_vehicle_weight_kg,
                    wltp_co2_g_km, wltp_co2_weighted_g_km, fuel_type, phev_discharged_l_100km,
                    completeness_score, source_count, conflict_count, quarantine_count, confidence, identity_status, market_status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    cfg["config_id"], mod_id, cfg["make"], cfg["model"], cfg.get("generation"),
                    cfg["variant"], cfg.get("trim"), cfg.get("model_year"),
                    cfg.get("model_year_from"), cfg.get("model_year_to"),
                    json.dumps(cfg["merged_from"], ensure_ascii=False) if cfg.get("merged_from") is not None else None,
                    cfg.get("powertrain"), cfg.get("drivetrain"), cfg.get("body_style"),
                    s["electric_continuous_power_kw"], s["electric_peak_power_kw"], s["system_power_kw"], s["combustion_power_kw"],
                    s["battery_usable_kwh"], s["battery_gross_kwh"], s["battery_unspecified_kwh"],
                    s["wltp_consumption_kwh_100km"], s["measured_consumption_kwh_100km"], s["wltp_consumption_l_100km"],
                    s["wltp_range_km"], s["measured_range_km"], s["at_own_weight_kg"], s["curb_weight_kg"], s["gross_vehicle_weight_kg"],
                    s.get("wltp_co2_g_km"), s.get("wltp_co2_weighted_g_km"), s.get("fuel_type"), s.get("phev_discharged_l_100km"),
                    cfg["completeness_score"], len(cfg["provenance"]), len(cfg["conflicts"]), len(cfg["quarantine_notices"]),
                    cfg["confidence"], cfg.get("identity_status", "UNRESOLVED_OBSERVATION"), cfg.get("market_status"),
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
                    "INSERT INTO market_observations (config_id, market, price_value, currency, price_basis, price_date, vat_status, source_ids_json, source_market) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        cfg["config_id"], mo.get("market") or "EU", mo["price_value"], mo.get("currency") or "EUR",
                        mo.get("price_basis"), mo.get("price_date"), mo.get("vat_status"),
                        json.dumps(mo.get("source_ids") or ([mo["source_id"]] if mo.get("source_id") else []), ensure_ascii=False),
                        mo.get("source_market"),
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

        obs_rows_to_insert = []
        for id_obs in (staged_observations if staged_observations is not None else inventory.get("identifier_observations", [])):
            src_ref = id_obs.get("source_ref") or {}
            obs_rows_to_insert.append((
                id_obs["observation_id"], id_obs.get("source_issue"), id_obs["country"], id_obs["system"],
                id_obs.get("raw_code"), json.dumps(id_obs.get("code_parts") or {}, ensure_ascii=False),
                id_obs["status"], id_obs.get("make"), id_obs.get("model"), id_obs.get("generation"),
                id_obs.get("variant"), id_obs.get("model_year"), id_obs.get("drivetrain"), id_obs.get("powertrain"),
                src_ref.get("source_id"), src_ref.get("url"), src_ref.get("document_date"), src_ref.get("pointer"),
                id_obs["source_scope"], id_obs.get("rights_status"),
                1 if id_obs.get("public_export_allowed", False) else 0,
                id_obs["identity_match_status"],
                id_obs.get("evidence_note"),
            ))
        conn.executemany(
            """
            INSERT INTO identifier_observations (
                observation_id, source_issue, country, system, raw_code, code_parts_json,
                status, make, model, generation, variant, model_year, drivetrain, powertrain,
                source_id, source_url, document_date, source_pointer, source_scope,
                rights_status, public_export_allowed, identity_match_status, evidence_note
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            obs_rows_to_insert,
        )
        counts["identifier_observations"] = len(obs_rows_to_insert)

        link_rows_to_insert = []
        for cfg in inventory["configurations"]:
            for ident in cfg.get("identifiers", []):
                link_rows_to_insert.append((
                    cfg["config_id"], ident["observation_id"], ident["system"],
                    ident["raw_code"], ident["match_status"], ident.get("rights_status"),
                    1 if ident.get("public_export_allowed", False) else 0,
                ))
        conn.executemany(
            """
            INSERT INTO configuration_identifier_links (
                config_id, observation_id, system, raw_code, match_status, rights_status, public_export_allowed
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            link_rows_to_insert,
        )
        counts["configuration_identifier_links"] = len(link_rows_to_insert)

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




# R-INT-030: at_own_weight_kg may be derived from curb_weight_kg ONLY when the curb
# value's own source label/provenance explicitly says the value is a driver-less kerb
# weight (DIN, "ohne Fahrer", Eigengewicht) - then own = curb. Everything else (EU
# running order, "fahrbereit", "inkl. Fahrer", ADAC "Leergewicht", or a label that
# does not say) includes the 75 kg driver, so own = curb - 75 with basis
# "derived:eu_running_order_minus_75:curb_weight"; an unknown label gets confidence
# "inferred", a known non-DIN label "derived". needs_research stays set either way.
_DIN_CURB_LABEL_RE = re.compile(r"(?i)(?<![a-z])din(?![a-z])|ohne fahrer|without driver|(?<![a-z])eigengewicht(?![a-z])")
_RUNNING_ORDER_CURB_LABEL_RE = re.compile(r"(?i)(?<![a-z])(eu|fahrbereit|fahrer|leergewicht|running order|curb)(?![a-z])")


def _own_weight_from_curb(curb_kg, curb_label):
    """R-INT-030 own-weight rule -> (value, provenance, confidence)."""
    label = " ".join(str(curb_label or "").replace("-", " ").replace("_", " ").split()).lower()
    if label and _DIN_CURB_LABEL_RE.search(label):
        return float(curb_kg), "derived:din_leergewicht_without_driver:curb_weight", "derived"
    value = round(float(curb_kg) - 75.0, 1)
    if label and _RUNNING_ORDER_CURB_LABEL_RE.search(label):
        return value, "derived:eu_running_order_minus_75:curb_weight", "derived"
    return value, "derived:eu_running_order_minus_75:curb_weight", "inferred"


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

    # 4. Extracted NEXUS observations (truthfully enforce & propagate scope)
    nexus_payload = json.loads(NEXUS_OBS_PATH.read_text(encoding="utf-8"))
    nexus_scope = nexus_payload.get("scope")
    if nexus_scope not in ("PUBLIC_ONLY", "OWNER_INTERNAL_ALL_SCOPES"):
        raise ValueError(f"Refusing unrecognized NEXUS payload scope={nexus_scope}")
    if public_only and nexus_scope != "PUBLIC_ONLY":
        raise ValueError(f"Refusing --public-only build from nexus_scope={nexus_scope}; regenerate nexus_public_observations.json in PUBLIC_ONLY first.")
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

    local_code_obs: list[dict[str, Any]] = []
    local_enrichment_stats: dict[str, Any] = {"records_processed": 0, "configs_enriched": 0, "newly_populated_specs": {}, "conflicts_flagged": 0}
    if nexus_scope == "OWNER_INTERNAL_ALL_SCOPES" and not public_only:
        local_code_obs, local_enrichment_stats = enrich_existing_configurations_from_local_294_296(store, manifest_aliases)

    extra_code_obs, chery_298_stats, ademe_318_stats = enrich_from_297_298_and_ademe_318(
        store, manifest_aliases, public_only_export=bool(public_only or nexus_scope == "PUBLIC_ONLY")
    )
    r8_code_obs, r_int_008_stats = integrate_r_int_008(store, manifest_aliases, raw_counts)
    extra_code_obs.extend(r8_code_obs)
    r10_extra_obs, r_int_010_stats = integrate_r_int_010(store, manifest_aliases, raw_counts)
    extra_code_obs.extend(r10_extra_obs)
    r12_extra_obs, r_int_012_stats = integrate_r_int_012(store, manifest_aliases, raw_counts)
    extra_code_obs.extend(r12_extra_obs)
    r13_extra_obs, r_int_013_stats = integrate_r_int_013(store, manifest_aliases, raw_counts)
    extra_code_obs.extend(r13_extra_obs)
    r14_extra_obs, r_int_014_stats = integrate_r_int_014(store, manifest_aliases, raw_counts)
    extra_code_obs.extend(r14_extra_obs)
    r15_extra_obs, r_int_015_stats = integrate_r_int_015(store, manifest_aliases, raw_counts)
    extra_code_obs.extend(r15_extra_obs)
    r16_extra_obs, r_int_016_stats = integrate_r_int_016(store, manifest_aliases, raw_counts)
    extra_code_obs.extend(r16_extra_obs)
    r17_extra_obs, r_int_017_stats = integrate_r_int_017(store, manifest_aliases, raw_counts)
    extra_code_obs.extend(r17_extra_obs)
    r28_extra_obs, r_int_028_stats = integrate_r_int_028(store, manifest_aliases, raw_counts)
    extra_code_obs.extend(r28_extra_obs)
    r29_extra_obs, r_int_029_stats = integrate_r_int_028(
        store, manifest_aliases, raw_counts,
        work_order="R-INT-029", digest_path=ROSETTA_R_INT_029_DIGEST_PATH,
        src_tag="R-INT-029", count_key="r_int_029_records",
    )
    extra_code_obs.extend(r29_extra_obs)

    # 4b. One car, one ID: fold per-model-year configs into one config per car with a model-year span.
    merged_list = list(store.values())
    for mk in IDENTITY_MERGE_MAKES:
        merged_list, _ = merge_model_identity.merge_configs(merged_list, mk)
    store = {c["config_id"]: c for c in merged_list}

    for cid, meta in IDENTITY_NOTES.items():
        cfg = store.get(cid)
        if not cfg:
            continue
        if meta.get("trim") and not cfg.get("trim"):
            cfg["trim"] = meta["trim"]
        if meta["note"] not in cfg["evidence_flags"]:
            cfg["evidence_flags"].append(meta["note"])

    # 5. Map FIRST100 families & identify P1 gaps (0 concrete configurations)
    f100 = json.loads(FIRST100_PATH.read_text(encoding="utf-8"))
    digest = json.loads(DIGEST_PATH.read_text(encoding="utf-8"))
    configs_by_family_key = defaultdict(list)
    configs_by_canonical_family = defaultdict(list)
    for cfg in store.values():
        configs_by_family_key[(cfg["make_slug"], cfg["model_slug"])].append(cfg["config_id"])
        alias_fam = first100_alias_reconciler.canonical_family_for_config(cfg)
        if alias_fam:
            configs_by_canonical_family[alias_fam].append(cfg["config_id"])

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
        elif cfam.startswith("MG3 "):
            f_make, f_mod = "MG", cfam
        else:
            f_mod = parts[1] if len(parts) > 1 else cfam
        if not f_make:
            continue
        m_slug = catalog_quality.slugify(f_make)
        mod_slug, _ = norm_model(f_make, f_mod, manifest_aliases)
        matched = configs_by_family_key.get((m_slug, mod_slug), []) or configs_by_canonical_family.get(cfam, [])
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
    rosetta_sqlite_obs, rosetta_json_obs, rosetta_summary = link_rosetta_identifiers(
        configs_list,
        manifest_aliases,
        public_only_export=public_only_export,
        local_code_obs=local_code_obs,
        extra_code_obs=extra_code_obs,
        include_bulk_corpora=not public_only_export,
    )
    rosetta_summary["local_294_296_enrichment"] = local_enrichment_stats
    rosetta_summary["chery_298_enrichment"] = chery_298_stats
    rosetta_summary["ademe_318_enrichment"] = ademe_318_stats
    rosetta_summary["r_int_008_integration"] = r_int_008_stats
    rosetta_summary["r_int_010_integration"] = r_int_010_stats
    rosetta_summary["r_int_012_integration"] = r_int_012_stats
    rosetta_summary["r_int_013_integration"] = r_int_013_stats
    rosetta_summary["r_int_014_integration"] = r_int_014_stats
    rosetta_summary["r_int_015_integration"] = r_int_015_stats
    rosetta_summary["r_int_016_integration"] = r_int_016_stats
    rosetta_summary["r_int_017_integration"] = r_int_017_stats
    rosetta_summary["r_int_028_integration"] = r_int_028_stats
    rosetta_summary["r_int_029_integration"] = r_int_029_stats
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
        "identifier_observations": rosetta_json_obs,
        "family_gaps": sorted(family_gaps, key=lambda g: (g["target_rank"] if isinstance(g["target_rank"], int) else 9999, g["canonical_family"])),
    }
    # R-INT-018 post-processing: apply vetted primary values to the consolidated inventory
    # (target ids in the digest are raw; map to final config ids by prefix/exact match).
    try:
        _dig18 = json.loads((ROOT / "data/inventory/rosetta_r_int_018_digest.json").read_text(encoding="utf-8"))
    except Exception:
        _dig18 = None
    if _dig18 is not None and _dig18.get("independent_of_submitter") is True:
        _by_id = {c["config_id"]: c for c in inventory["configurations"]}
        _final_ids = list(_by_id.keys())
        def _resolve(raw):
            if raw in _by_id:
                return raw
            cands = [fid for fid in _final_ids if fid == raw or fid.startswith(raw)]
            # prefer exact raw, then shortest (base) id
            if raw in cands:
                return raw
            if cands:
                return sorted(cands, key=len)[0]
            # prefix on core (strip .bev)
            core = raw[:-4] if raw.endswith(".bev") else raw
            cands = [fid for fid in _final_ids if fid.startswith(core)]
            if cands:
                return sorted(cands, key=len)[0]
            return None
        for _patch in (_dig18.get("enrichments") or []):
            _tcid = _resolve(_patch.get("target_config_id"))
            if _tcid is None:
                continue
            _cfg = _by_id[_tcid]
            _specs = _cfg.setdefault("specs", {})
            _prov = _cfg.setdefault("spec_provenance", {})
            _src = _patch.get("source_id") or "ROSETTA-R-INT-018"
            _sa = _cfg.setdefault("spec_assertions", [])
            for _k, _v in (_patch.get("specs_fill") or {}).items():
                if _v is None:
                    continue
                if _k not in _specs:
                    _specs[_k] = _v
                    _prov[_k] = _src
                elif _specs.get(_k) is None:
                    _specs[_k] = _v
                    _prov[_k] = _src
                try:
                    _num = float(_v)
                except (TypeError, ValueError):
                    _num = None
                if _num is not None:
                    _a = {"field": _k, "value": _num, "source_kind": "RESEARCH PACKET PUBLIC_ONLY", "source_id": _src}
                    if _a not in _sa:
                        _sa.append(_a)
            # drivetrain
            _dt = _patch.get("drivetrain")
            if _dt is None:
                _dt = (_patch.get("assertions") or {}).get("drivetrain")
            if _dt is not None and _cfg.get("drivetrain") is None:
                # normalize via DRIVETRAIN_ALIASES
                _norm = None
                try:
                    import importlib.util
                except Exception:
                    pass
                _s = str(_dt).strip()
                if _s.upper() in ("FWD", "RWD", "AWD"):
                    _norm = _s.upper()
                else:
                    # try alias map from consolidator module namespace
                    try:
                        _norm = DRIVETRAIN_ALIASES.get(_s.lower())
                    except Exception:
                        _norm = None
                if _norm:
                    _cfg["drivetrain"] = _norm
                    _prov["drivetrain"] = _src
            # assertions -> spec_assertions list
            _sa = _cfg.setdefault("spec_assertions", [])
            for _af, _av in (_patch.get("assertions") or {}).items():
                if _af == "drivetrain":
                    continue
                try:
                    _num = float(_av)
                except (TypeError, ValueError):
                    continue
                _a = {"field": _af, "value": _num, "source_kind": "RESEARCH PACKET PUBLIC_ONLY", "source_id": _src}
                if _a not in _sa:
                    _sa.append(_a)
            # market observations
            _mos = _cfg.setdefault("market_observations", [])
            for _mo in (_patch.get("market_observations") or []):
                if not _mo or _mo.get("price_value") is None:
                    continue
                _dup = any(m.get("market") == _mo.get("market") and m.get("price_value") == _mo.get("price_value") and m.get("price_date") == _mo.get("price_date") for m in _mos)
                if not _dup:
                    _mos.append(_mo)
            # flags
            for _fl in (_patch.get("flags") or []):
                if _fl not in _cfg.setdefault("evidence_flags", []):
                    _cfg["evidence_flags"].append(_fl)
            # notices
            for _nt in (_patch.get("notices") or []):
                _cfg.setdefault("quarantine_notices", []).append({"source_id": _src, "reason": _nt})
        # records (new configs): apply specs/market obs/drivetrain
            for _rec in (_dig18.get("records") or []):
                _tcid = _resolve(_rec.get("target_config_id"))
                if _tcid is None:
                    continue
                _cfg = _by_id[_tcid]
                _specs = _cfg.setdefault("specs", {})
                _prov = _cfg.setdefault("spec_provenance", {})
                _src = _rec.get("source_id") or "ROSETTA-R-INT-018"
                for _k, _v in (_rec.get("specs") or {}).items():
                    if _v is None:
                        continue
                    if _k not in _specs or _specs.get(_k) is None:
                        _specs[_k] = _v
                        _prov[_k] = _src
                _dt = _rec.get("drivetrain")
                if _dt is not None and _cfg.get("drivetrain") is None:
                    _s = str(_dt).strip()
                    _norm = _s.upper() if _s.upper() in ("FWD", "RWD", "AWD") else DRIVETRAIN_ALIASES.get(_s.lower())
                    if _norm:
                        _cfg["drivetrain"] = _norm
                        _prov["drivetrain"] = _src
                _mos = _cfg.setdefault("market_observations", [])
                for _mo in (_rec.get("market_observations") or []):
                    if not _mo or _mo.get("price_value") is None:
                        continue
                    _dup = any(m.get("market") == _mo.get("market") and m.get("price_value") == _mo.get("price_value") and m.get("price_date") == _mo.get("price_date") for m in _mos)
                    if not _dup:
                        _mos.append(_mo)
                for _af, _av in (_rec.get("assertions") or {}).items():
                    if _af == "drivetrain":
                        continue
                    try:
                        _num = float(_av)
                    except (TypeError, ValueError):
                        continue
                    _sa = _cfg.setdefault("spec_assertions", [])
                    _a = {"field": _af, "value": _num, "source_kind": "RESEARCH PACKET PUBLIC_ONLY", "source_id": _src}
                    if _a not in _sa:
                        _sa.append(_a)
                for _k, _v in (_rec.get("specs") or {}).items():
                    if _v is None:
                        continue
                    try:
                        _num = float(_v)
                    except (TypeError, ValueError):
                        continue
                    _sa = _cfg.setdefault("spec_assertions", [])
                    _a = {"field": _k, "value": _num, "source_kind": "RESEARCH PACKET PUBLIC_ONLY", "source_id": _src}
                    if _a not in _sa:
                        _sa.append(_a)

# records (new configs) - dolphin active already handled by record path; skip here to avoid dup



    # R-INT-021 post-processing: extend used_market_only rule (generic)
    # A config is used_market_only if discontinued (newer generation exists or production_to set)
    # AND no AT list price dated >= 2025-01-01.
    _by_id = {c["config_id"]: c for c in inventory["configurations"]}
    # build model -> set of generations
    _model_gens = {}
    for _c in inventory["configurations"]:
        _model_gens.setdefault((_c["make_slug"], _c["model"]), set()).add(_c.get("generation") or "")
    # determine newest generation per (make, model) by year
    _gen_year = {}
    for _c in inventory["configurations"]:
        g = _c.get("generation") or ""
        y = _c.get("model_year_from") or _c.get("model_year")
        if y is not None:
            key = (_c["make_slug"], _c["model"], g)
            if key not in _gen_year or y > _gen_year[key]:
                _gen_year[key] = y
    # newest generation per model = the one with the highest year
    _newest_gen = {}
    for (mk, mod, g), y in _gen_year.items():
        if mk not in _newest_gen or mod not in _newest_gen.get(mk, {}) or y > _newest_gen[mk].get(mod, (None, -999))[1]:
            _newest_gen.setdefault(mk, {})[mod] = (g, y)
    _discontinued_markers = ["pre-highland", "pre-juniper", "facelift-2016", "original-2016",
                            "oct-2025-historical", "original-2023-2024", "first-generation-pre-facelift",
                            "2021-2023"]
    for _cfg in inventory["configurations"]:
        if _cfg.get("market_status") == "used_market_only":
            continue
        _cid = _cfg["config_id"]
        _prod_to = _cfg.get("model_year_to")
        _gens = _model_gens.get((_cfg["make_slug"], _cfg["model"]), set())
        _gen = _cfg.get("generation") or ""
        # discontinued if: legacy marker (or production_to set)
        _is_legacy = any(m in _cid.lower() for m in _discontinued_markers) or (_prod_to is not None and _prod_to < 2025)
        # Only apply to BEV (electric) configs
        if _cfg.get("powertrain") != "BEV":
            continue
        if not _is_legacy:
            continue
        # check no AT list price >= 2025-01-01
        _at = [m for m in (_cfg.get("market_observations") or []) if m.get("market") == "AT"]
        _has_current = any((m.get("price_date") or "") >= "2025-01-01" for m in _at)
        if _has_current:
            continue
        _cfg["market_status"] = "used_market_only"
        _cfg["market_status_reason"] = "model discontinued; no current new price"

    # R-INT-023 post-processing: EU5 cleanup
    import re as _re
    _by_id = {c["config_id"]: c for c in inventory["configurations"]}
    _brands = {"bmw", "mercedes-benz", "renault", "skoda", "volkswagen"}
    # wrong row: BMW X1 two cars in one row -> quarantine
    _x1 = "bmw.x1-sdrive18i-steptronic-100-kw-136-ps-petrol-fwd-xdrive30e-240-kw-326-ps-phev-awd.x1-sdrive18i-steptronic-100-kw-136-ps-petrol-fwd-xdrive30e-240-kw-326-ps-phev-awd.bev"
    if _x1 in _by_id:
        _by_id[_x1].setdefault("quarantine_notices", []).append({"source_id": "R-INT-023", "reason": "mixed two cars in one row"})
        _by_id[_x1]["market_status"] = "quarantined"
        _by_id[_x1]["powertrain"] = None
    # Renault Clio Petrol row labelled BEV -> ICE Petrol
    _clio = "renault.clio.evolution-tce-115-my26-84-kw-115-ps-6-speed-manual-petrol.bev"
    if _clio in _by_id:
        _by_id[_clio]["powertrain"] = "ICE Petrol"
    # name-derived values for EU5 brands
    for _cfg in inventory["configurations"]:
        if _cfg.get("make_slug") not in _brands and _cfg.get("make", "").lower() not in ("bmw", "mercedes-benz", "renault", "skoda", "volkswagen"):
            continue
        if _cfg.get("powertrain") not in ("BEV", None):
            continue  # R-INT-023 rule 1 scope: non-BEV rows get label normalisation only;
                      # never derive electric specs from combustion model names (F04)
        _cid = _cfg["config_id"]
        _txt = (_cid + " " + str(_cfg.get("variant") or "")).lower()
        _specs = _cfg.setdefault("specs", {})
        _prov = _cfg.setdefault("spec_provenance", {})
        _src = "derived:name:" + _cid
        # drivetrain
        if _cfg.get("drivetrain") is None:
            _dt = None
            if any(w in _txt for w in ["4matic", "xdrive", "allrad", "2 elektromotoren", "awd", "4m"]):
                _dt = "AWD"
            elif "ix1" in _txt and "edrive" in _txt:
                _dt = "FWD"
            elif any(w in _txt for w in ["heck", "1 elektromotor", "sdrive", "rwd"]):
                _dt = "RWD"
            elif "edrive" in _txt:
                _dt = "RWD"
            if _dt is not None:
                _cfg["drivetrain"] = _dt
                _prov["drivetrain"] = _src
        # battery usable
        if _specs.get("battery_usable_kwh") is None:
            m = _re.search(r"(\d+(?:\.\d+)?)\s*-?\s*kwh", _txt)
            if m:
                try:
                    _specs["battery_usable_kwh"] = float(m.group(1))
                    _prov["battery_usable_kwh"] = _src
                except ValueError:
                    pass
        # peak power: pattern "210 kw max" or "210-kw" or "210 kw peak"
        if _specs.get("electric_peak_power_kw") is None:
            m = _re.search(r"(\d+(?:\.\d+)?)\s*-?\s*kw\s*(?:max|peak)", _txt)
            if not m:
                m = _re.search(r"(\d+(?:\.\d+)?)\s*-\s*kw(?![a-z])", _txt)
            if m:
                try:
                    _specs["electric_peak_power_kw"] = float(m.group(1))
                    _prov["electric_peak_power_kw"] = _src
                except ValueError:
                    pass
        # continuous power: "89 kw 30-min" or "89-kw-30"
        if _specs.get("electric_continuous_power_kw") is None:
            m = _re.search(r"(\d+(?:\.\d+)?)\s*-?\s*kw[-\s]*(?:30|min|continuous)", _txt)
            if m:
                try:
                    _specs["electric_continuous_power_kw"] = float(m.group(1))
                    _prov["electric_continuous_power_kw"] = _src
                except ValueError:
                    pass
    # R-INT-023 (rules 1-3): scoped BEV fold for the five EU5 brands. ONLY BEV rows (or
    # powertrain-unknown rows that provably duplicate BEV hardware) of BMW, Mercedes-Benz,
    # Renault, Skoda and Volkswagen may fold, and only when make, model, body, battery AND
    # power are present and equal on both rows, generation is equal on both rows (generation
    # is identity per merge_model_identity), and drivetrain is equal or NULL on one side.
    # Rows with mostly NULL specs are never a hardware match. Petrol, diesel, hybrid and
    # other-brand rows are never folded or deleted (label normalisation only). Every folded
    # id is recorded in the survivor's merged_from.
    _fold_groups: dict[tuple, list] = {}
    for _cfg in inventory["configurations"]:
        _mk = (_cfg.get("make_slug") or "").lower()
        if _mk not in ("bmw", "mercedes-benz", "renault", "skoda", "volkswagen"):
            continue
        if _cfg.get("powertrain") not in ("BEV", None):
            continue
        _s = _cfg.get("specs") or {}
        _bu, _bg = _s.get("battery_usable_kwh"), _s.get("battery_gross_kwh")
        _pk, _ct = _s.get("electric_peak_power_kw"), _s.get("electric_continuous_power_kw")
        if _cfg.get("model") is None or not _cfg.get("body_style") or _bu is None or _pk is None:
            continue  # battery AND power (and body) must be present; NULL-heavy rows never match
        _fold_groups.setdefault((
            _mk, _cfg["model"], _cfg["body_style"], _bu, _bg, _pk, _ct,
            _cfg.get("generation") or "",
        ), []).append(_cfg)
    for _grp in _fold_groups.values():
        if len(_grp) < 2:
            continue
        if len({c.get("drivetrain") for c in _grp if c.get("drivetrain")}) > 1:
            continue  # drivetrain must be equal or NULL on one side
        if not any(c.get("powertrain") == "BEV" for c in _grp):
            continue  # the group must be a BEV car
        _keep = sorted(_grp, key=lambda c: (
            c.get("powertrain") != "BEV",
            -sum(1 for v in (c.get("specs") or {}).values() if v is not None),
            c["config_id"],
        ))[0]
        r_int_023_fold(
            inventory,
            _keep["config_id"],
            sorted(c["config_id"] for c in _grp if c["config_id"] != _keep["config_id"]),
        )
    # R-INT-023 (rule 5): the three "Elroq 85 (77 kWh net ...)" rows are the same car -> fold.
    r_int_023_fold(
        inventory,
        "skoda.elroq-85-77-kwh-net-210-kw-max-89-kw-30-min-my2026.standard.bev",
        [
            "skoda.elroq-85-77-kwh-net-82-kwh-gross-nmc-210-kw-peak-my2026.standard.unknown",
            "skoda.elroq-85-77-kwh-net-210-kw-peak-89-kw-30-min-my2026.standard.unknown",
        ],
    )
    _by_id = {c["config_id"]: c for c in inventory["configurations"]}
    # R-INT-024 post-processing: EU5 round-6 prices
    _by_id = {c["config_id"]: c for c in inventory["configurations"]}
    _prices = [
        ("renault.r5.i-e-tech-elektrisch-seit-2024.evolution-e-tech-elektrisch-120-urban-range.fwd.bev", 27590.0, "2026-11", "Evolution 120 urban"),
        ("renault.r5.i-e-tech-elektrisch-seit-2024.techno-e-tech-elektrisch-120-urban-range.fwd.bev", 29690.0, "2026-11", "Techno 120 urban"),
        ("renault.r5.i-e-tech-elektrisch-seit-2024.techno-e-tech-elektrisch-150-comfort-range.fwd.bev", 32690.0, "2026-11", "Techno 150 comfort"),
        ("renault.r5.i-e-tech-elektrisch-seit-2024.roland-garros-e-tech-elektrisch-150-comfort-range.fwd.bev", 36590.0, "2026-11", "Roland Garros 150"),
        ("renault.r4.i-e-tech-elektrisch-seit-2025.evolution-e-tech-elektrisch-120-urban-range.fwd.bev", 29690.0, "2026-11", "Evolution 120 urban"),
        ("renault.r4.i-e-tech-elektrisch-seit-2025.techno-e-tech-elektrisch-150-comfort-range.fwd.bev", 32690.0, "2026-11", "Evolution 150 comfort"),
        ("renault.megane.i-e-tech-elektrisch-seit-2022.techno-e-tech-elektrisch-220.fwd.bev", 38490.0, "2026-08", "Techno 220 comfort"),
        ("renault.megane.i-e-tech-elektrisch-seit-2022.esprit-alpine-e-tech-elektrisch-220.fwd.bev", 41490.0, "2026-08", "Esprit Alpine 220"),
        ("renault.twingo-e-tech-electric-80-urban-range.standard.fwd.bev", 19990.0, "2026-01", "Evolution"),
        ("skoda.elroq-50-52-kwh-net-125-kw-max-70-kw-30-min-my2026.standard.bev", 37780.0, "2026-12", "Essence 50"),
        ("skoda.elroq.elroq-i-model-period-01-2025-04-2026.60-150-kw-204-ps.bev", 42660.0, "2026-12", "Selection 60"),
        ("skoda.elroq-85-77-kwh-net-210-kw-max-89-kw-30-min-my2026.standard.bev", 46620.0, "2026-12", "Selection 85"),
        ("skoda.elroq.bev-220-kw-299-ps-allrad-85x.awd.bev", 49220.0, "2026-12", "Selection 85x"),
        ("skoda.elroq.bev-250-kw-340-ps-allrad-rs.awd.bev", 55460.0, "2026-12", "RS"),
        ("skoda.enyaq.60-suv.bev", 44780.0, "2026-12", "60"),
        ("skoda.enyaq.rs-suv.bev", 60390.0, "2026-12", "RS"),
        ("volkswagen.id-7.pure-150-kw-59-kwh.rwd.bev", 52490.0, "2026-12", "Pure"),
        ("volkswagen.id-7.pro-210-kw-77-kwh.rwd.bev", 58890.0, "2026-12", "Pro"),
        ("volkswagen.id-7.pro-s-210-kw-86-kwh.rwd.bev", 62890.0, "2026-12", "Pro S"),
        ("volkswagen.id-7.gtx-4motion-250-kw-86-kwh.awd.bev", 70890.0, "2026-12", "GTX"),
        ("volkswagen.id-3.neo-125-kw-50-kwh.rwd.bev", 36690.0, "2026-12", "Life 125 kW 50 kWh"),
        ("volkswagen.id-3.neo-170-kw-79-kwh.rwd.bev", 40090.0, "2026-12", "Style 170 kW 79 kWh"),
        ("bmw.ix3-50-xdrive-neue-klasse-na5-order-code-31hr-my2026.standard.awd.bev", 70900.0, "2026-07", "iX3 50 xDrive"),
    ]
    for _cid, _pv, _pd, _trim in _prices:
        if _cid not in _by_id:
            continue
        _cfg = _by_id[_cid]
        _mos = _cfg.setdefault("market_observations", [])
        _mo = {"market":"AT","currency":"EUR","price_value":_pv,"price_basis":"uvp_gross","price_date":_pd,"vat_status":"brutto_incl_vat","source_url":"","source_id":"R-INT-024","source_ids":["R-INT-024"],"note":f"from {_trim}, {_pd}"}
        _dup = any(m.get("price_value")==_pv and m.get("price_date")==_pd for m in _mos)
        if not _dup:
            _mos.append(_mo)
    # petrol rows not BEV (D): give them the powertrain their name states
    _petrol_ice = ["skoda.koda-karoq-selection-85-110-kw-115-150-ps.koda-karoq-selection-85-110-kw-115-150-ps.bev",
                   "volkswagen.polo-4me-life-1-0-tsi-70-kw-95-ps-schaltgetriebe-fwd-petrol.polo-4me-life-1-0-tsi-70-kw-95-ps-schaltgetriebe-fwd-petrol.bev",
                   "volkswagen.t-cross-4me-life-1-0-tsi-70-kw-95-ps-5-gang-85-kw-115-ps-6-gang-7-gang-dsg-fwd-petrol.t-cross-4me-life-1-0-tsi-70-kw-95-ps-5-gang-85-kw-115-ps-6-gang-7-gang-dsg-fwd-petrol.bev"]
    for _pcid in _petrol_ice:
        if _pcid in _by_id:
            _by_id[_pcid]["powertrain"] = "ICE Petrol"
            _s = _by_id[_pcid].setdefault("specs", {})
            _s["electric_peak_power_kw"] = None
            _s["electric_continuous_power_kw"] = None
            _s["system_power_kw"] = None
    _tig = "volkswagen.tiguan-4me-life-1-5-etsi-dsg-96-kw-130-ps-118-kw-160-ps-mild-hybrid-petrol.tiguan-4me-life-1-5-etsi-dsg-96-kw-130-ps-118-kw-160-ps-mild-hybrid-petrol.bev"
    if _tig in _by_id:
        _by_id[_tig]["powertrain"] = "MHEV"
    # Group 2: not offered in AT
    for _cid in ("byd.seal.eu-2026.comfort-rwd-82-5-kwh-lfp.bev",
                 "byd.sealion-7.eu-2026.design-awd.bev"):
        if _cid in _by_id:
            _by_id[_cid]["market_status"] = "not_offered_in_AT"
            _by_id[_cid]["market_status_reason"] = "not offered in AT"
    # R-INT-022 post-processing: BEV round-5 ingest
    try:
        _dig22 = json.loads((ROOT / "data/inventory/rosetta_r_int_022_digest.json").read_text(encoding="utf-8"))
    except Exception:
        _dig22 = None
    if _dig22 is not None and _dig22.get("independent_of_submitter") is True:
        _by_id = {c["config_id"]: c for c in inventory["configurations"]}
        for _patch in (_dig22.get("enrichments") or []):
            _tcid = _patch.get("target_config_id")
            if _tcid not in _by_id:
                continue
            _cfg = _by_id[_tcid]
            _specs = _cfg.setdefault("specs", {})
            _prov = _cfg.setdefault("spec_provenance", {})
            _src = _patch.get("source_id") or "ROSETTA-R-INT-022"
            _sa = _cfg.setdefault("spec_assertions", [])
            for _k, _v in (_patch.get("specs_fill") or {}).items():
                if _v is None:
                    continue
                if _k not in _specs or _specs.get(_k) is None:
                    _specs[_k] = _v
                    _prov[_k] = _src
                try:
                    _num = float(_v)
                except (TypeError, ValueError):
                    _num = None
                if _num is not None:
                    _a = {"field": _k, "value": _num, "source_kind": "RESEARCH PACKET PUBLIC_ONLY", "source_id": _src}
                    if _a not in _sa:
                        _sa.append(_a)
            for _af, _av in (_patch.get("assertions") or {}).items():
                if _af == "fuel_type":
                    _specs[_af] = _av
                    _prov[_af] = _src
                    continue
                try:
                    _num = float(_av)
                except (TypeError, ValueError):
                    continue
                _a = {"field": _af, "value": _num, "source_kind": "RESEARCH PACKET PUBLIC_ONLY", "source_id": _src}
                if _a not in _sa:
                    _sa.append(_a)
            _mos = _cfg.setdefault("market_observations", [])
            for _mo in (_patch.get("market_observations") or []):
                if not _mo or _mo.get("price_value") is None:
                    continue
                _dup = any(m.get("market") == _mo.get("market") and m.get("price_value") == _mo.get("price_value") and m.get("price_date") == _mo.get("price_date") for m in _mos)
                if not _dup:
                    _mos.append(_mo)
            for _fl in (_patch.get("flags") or []):
                if _fl not in _cfg.setdefault("evidence_flags", []):
                    _cfg["evidence_flags"].append(_fl)
        for _rec in (_dig22.get("records") or []):
            _tcid = _rec.get("target_config_id")
            if _tcid not in _by_id:
                continue
            _cfg = _by_id[_tcid]
            _specs = _cfg.setdefault("specs", {})
            _prov = _cfg.setdefault("spec_provenance", {})
            _src = _rec.get("source_id") or "ROSETTA-R-INT-022"
            for _k, _v in (_rec.get("specs") or {}).items():
                if _v is None:
                    continue
                if _k not in _specs or _specs.get(_k) is None:
                    _specs[_k] = _v
                    _prov[_k] = _src
            for _mo in (_rec.get("market_observations") or []):
                if not _mo or _mo.get("price_value") is None:
                    continue
                _mos = _cfg.setdefault("market_observations", [])
                _dup = any(m.get("market") == _mo.get("market") and m.get("price_value") == _mo.get("price_value") and m.get("price_date") == _mo.get("price_date") for m in _mos)
                if not _dup:
                    _mos.append(_mo)
        # at_own_weight prefill (secondary exception)
        for _pw in (_dig22.get("at_own_weight_prefill") or []):
            _cid = _pw.get("config_id")
            if _cid not in _by_id:
                continue
            _cfg = _by_id[_cid]
            _specs = _cfg.setdefault("specs", {})
            _prov = _cfg.setdefault("spec_provenance", {})
            if _specs.get("at_own_weight_kg") is None:
                _specs["at_own_weight_kg"] = _pw.get("value")
            _prov["at_own_weight_kg"] = _pw.get("label") or "ROSETTA-R-INT-022"
        for _exc in (_dig22.get("market_status_exceptions") or []):
            _cid = _exc.get("config_id")
            if _cid in _by_id:
                _by_id[_cid]["market_status"] = "not_offered_in_AT"
                _by_id[_cid]["market_status_reason"] = _exc.get("reason", "not offered in AT")
    # R-INT-024 post-processing: derived own weights (EU running order - 75)
    try:
        _dig24 = json.loads((ROOT / "data/inventory/rosetta_r_int_024_digest.json").read_text(encoding="utf-8"))
    except Exception:
        _dig24 = None
    if _dig24 is not None and _dig24.get("independent_of_submitter") is True:
        _by_id = {c["config_id"]: c for c in inventory["configurations"]}
        for _pw in (_dig24.get("at_own_weight_prefill") or []):
            _cid = _pw.get("config_id")
            if _cid not in _by_id:
                continue
            _cfg = _by_id[_cid]
            _specs = _cfg.setdefault("specs", {})
            _prov = _cfg.setdefault("spec_provenance", {})
            if _specs.get("at_own_weight_kg") is None:
                _specs["at_own_weight_kg"] = _pw.get("value")
            # never overwrite existing; only set provenance if we derived
            if _specs.get("at_own_weight_kg") == _pw.get("value"):
                _prov["at_own_weight_kg"] = _pw.get("provenance") or _pw.get("label") or "derived:eu_running_order_minus_75:R-INT-024"
        # primary continuous power (round 7)
        for _mt, _vt, _pv in (_dig24.get("primary_power") or []):
            for _cfg in inventory["configurations"]:
                if _cfg.get("powertrain") != "BEV":
                    continue
                _cid = _cfg["config_id"]
                if _mt not in _cid:
                    continue
                if _vt not in _cid:
                    continue
                _specs = _cfg.setdefault("specs", {})
                _prov = _cfg.setdefault("spec_provenance", {})
                if _specs.get("electric_continuous_power_kw") is None:
                    _specs["electric_continuous_power_kw"] = float(_pv)
                    _prov["electric_continuous_power_kw"] = "R-INT-024:primary:" + _mt + ":" + _vt
                # list conflicts (do not overwrite)
                elif _specs.get("electric_continuous_power_kw") != float(_pv):
                    _cfg.setdefault("conflicts", []).append({"field": "electric_continuous_power_kw", "existing": _specs.get("electric_continuous_power_kw"), "proposed": _pv, "source": "R-INT-024"})
    try:
        _dig19 = json.loads((ROOT / "data/inventory/rosetta_r_int_019_digest.json").read_text(encoding="utf-8"))
    except Exception:
        _dig19 = None
    if _dig19 is not None and _dig19.get("independent_of_submitter") is True:
        _by_id = {c["config_id"]: c for c in inventory["configurations"]}
        # Part A: locked XPeng AT prices
        for _patch in (_dig19.get("enrichments") or []):
            _tcid = _patch.get("target_config_id")
            if _tcid not in _by_id:
                continue
            _cfg = _by_id[_tcid]
            _mos = _cfg.setdefault("market_observations", [])
            for _mo in (_patch.get("market_observations") or []):
                if not _mo or _mo.get("price_value") is None:
                    continue
                _dup = any(m.get("market") == _mo.get("market") and m.get("price_value") == _mo.get("price_value") and m.get("price_date") == _mo.get("price_date") for m in _mos)
                if not _dup:
                    _mos.append(_mo)
            _cfg.setdefault("evidence_flags", [])
            for _fl in (_patch.get("flags") or []):
                if _fl not in _cfg["evidence_flags"]:
                    _cfg["evidence_flags"].append(_fl)
            _cfg["price_lock"] = _patch.get("price_lock") or _dig19.get("price_lock")
        # Part B: used-market-only flag
        for _cid in (_dig19.get("used_market_configs") or []):
            if _cid not in _by_id:
                continue
            _cfg = _by_id[_cid]
            _cfg["market_status"] = "used_market_only"
            _cfg["market_status_reason"] = "model discontinued; no current new price"
            _rec = next((r for r in (_dig19.get("records") or []) if r.get("target_config_id") == _cid), None)
            if _rec and _rec.get("historical_price"):
                _hp = _rec["historical_price"]
                _mos = _cfg.setdefault("market_observations", [])
                _hmo = {
                    "market": "AT",
                    "currency": "EUR",
                    "price_value": _hp["value"],
                    "price_basis": "historical",
                    "price_date": _hp["price_date"],
                    "vat_status": "brutto_incl_vat",
                    "source_url": "",
                    "source_id": "R-INT-019",
                    "source_ids": ["R-INT-019"],
                    "kind": "historical",
                    "note": "historical list price {} EUR ({})".format(_hp["value"], _hp["price_date"]),
                }
                _dup = any(m.get("price_value") == _hmo["price_value"] and m.get("price_date") == _hmo["price_date"] and m.get("kind") == "historical" for m in _mos)
                if not _dup:
                    _mos.append(_hmo)
        # price-outdated (still sold, needs current price)
        for _cid in (_dig19.get("price_outdated_configs") or []):
            if _cid not in _by_id:
                continue
            _cfg = _by_id[_cid]
            _cfg["market_status"] = "price_outdated"
            _cfg["market_status_reason"] = "price outdated, needs a current price"

    # R-INT-020 post-processing: hybrid/ICE research
    try:
        _dig20 = json.loads((ROOT / "data/inventory/rosetta_r_int_020_digest.json").read_text(encoding="utf-8"))
    except Exception:
        _dig20 = None
    if _dig20 is not None and _dig20.get("independent_of_submitter") is True:
        _by_id = {c["config_id"]: c for c in inventory["configurations"]}
        for _patch in (_dig20.get("enrichments") or []):
            _tcid = _patch.get("target_config_id")
            if _tcid not in _by_id:
                continue
            _cfg = _by_id[_tcid]
            _specs = _cfg.setdefault("specs", {})
            _prov = _cfg.setdefault("spec_provenance", {})
            _src = _patch.get("source_id") or "ROSETTA-R-INT-020"
            _sa = _cfg.setdefault("spec_assertions", [])
            for _k, _v in (_patch.get("specs_fill") or {}).items():
                if _v is None:
                    continue
                if _k not in _specs or _specs.get(_k) is None:
                    _specs[_k] = _v
                    _prov[_k] = _src
                try:
                    _num = float(_v)
                except (TypeError, ValueError):
                    _num = None
                if _num is not None:
                    _a = {"field": _k, "value": _num, "source_kind": "RESEARCH PACKET PUBLIC_ONLY", "source_id": _src}
                    if _a not in _sa:
                        _sa.append(_a)
            for _af, _av in (_patch.get("assertions") or {}).items():
                if _af == "fuel_type":
                    _specs[_af] = _av
                    _prov[_af] = _src
                    continue
                try:
                    _num = float(_av)
                except (TypeError, ValueError):
                    continue
                _a = {"field": _af, "value": _num, "source_kind": "RESEARCH PACKET PUBLIC_ONLY", "source_id": _src}
                if _a not in _sa:
                    _sa.append(_a)
            _mos = _cfg.setdefault("market_observations", [])
            for _mo in (_patch.get("market_observations") or []):
                if not _mo or _mo.get("price_value") is None:
                    continue
                _dup = any(m.get("market") == _mo.get("market") and m.get("price_value") == _mo.get("price_value") and m.get("price_date") == _mo.get("price_date") for m in _mos)
                if not _dup:
                    _mos.append(_mo)
            for _fl in (_patch.get("flags") or []):
                if _fl not in _cfg.setdefault("evidence_flags", []):
                    _cfg["evidence_flags"].append(_fl)
        for _rec in (_dig20.get("records") or []):
            _tcid = _rec.get("target_config_id")
            if _tcid not in _by_id:
                continue
            _cfg = _by_id[_tcid]
            _specs = _cfg.setdefault("specs", {})
            _prov = _cfg.setdefault("spec_provenance", {})
            _src = _rec.get("source_id") or "ROSETTA-R-INT-020"
            for _k, _v in (_rec.get("specs") or {}).items():
                if _v is None:
                    continue
                if _k not in _specs or _specs.get(_k) is None:
                    _specs[_k] = _v
                    _prov[_k] = _src
            for _mo in (_rec.get("market_observations") or []):
                if not _mo or _mo.get("price_value") is None:
                    continue
                _mos = _cfg.setdefault("market_observations", [])
                _dup = any(m.get("market") == _mo.get("market") and m.get("price_value") == _mo.get("price_value") and m.get("price_date") == _mo.get("price_date") for m in _mos)
                if not _dup:
                    _mos.append(_mo)
        for _exc in (_dig20.get("market_status_exceptions") or []):
            _cid = _exc.get("config_id")
            if _cid in _by_id:
                _by_id[_cid]["market_status"] = "not_offered_in_AT"
                _by_id[_cid]["market_status_reason"] = _exc.get("reason", "not offered in AT")
    # R-INT-025: fill the ledger with best available data (pilot mode).
    _by_id = {c["config_id"]: c for c in inventory["configurations"]}
    import re as _re25

    def _infer_drivetrain(cfg):
        cid = (cfg.get("config_id") or "").lower()
        make = (cfg.get("make") or "").lower()
        model = (cfg.get("model") or "").lower()
        variant = (str(cfg.get("variant") or "") + " " + str(cfg.get("trim") or "")).lower()
        text = cid + " " + variant
        # explicit token in id
        m = _re25.search(r"(?:^|[.\-_])(rwd|fwd|awd)(?:[.\-_]|$)", cid)
        if m:
            return m.group(1).upper(), "inferred:id_token:drivetrain"
        if any(t in text for t in ("4motion", "xdrive", "4matic", "awd", "dual motor", "dual-motor", "85x")):
            return "AWD", "inferred:name:awd_marker"
        if make in ("renault",):
            if any(t in (model + " " + cid) for t in ("r5", "r4", "megane", "scenic", "twingo")):
                return "FWD", "inferred:name:renault_fwd"
        if make in ("mercedes-benz", "mercedes"):
            if "cla" in model or "cla" in cid:
                if "4matic" not in text:
                    return "RWD", "inferred:name:cla_eq_rwd"
            if "gla" in model or "glb" in model or "gla" in cid or "glb" in cid:
                if "4matic" not in text:
                    return "FWD", "inferred:name:glx_fwd"
        if make in ("volkswagen", "skoda", "cupra", "seat", "vw"):
            if "4motion" not in text and "4matic" not in text and "xdrive" not in text:
                return "RWD", "inferred:name:meb_rwd"
        return None, None

    for _cfg in inventory["configurations"]:
        if _cfg.get("drivetrain") is None:
            _dt, _basis = _infer_drivetrain(_cfg)
            if _dt is not None:
                _cfg["drivetrain"] = _dt
                _cfg["drivetrain_confidence"] = "inferred"
                _cfg["drivetrain_basis"] = _basis
                _cfg["drivetrain_needs_research"] = True
        else:
            _cfg.setdefault("drivetrain_confidence", "verified")
            _cfg.setdefault("drivetrain_basis", "source:existing")
            _cfg.setdefault("drivetrain_needs_research", False)

    # spec fills
    def _sib(cfg, field):
        s = cfg.get("specs") or {}
        for o in inventory["configurations"]:
            if o is cfg or o.get("config_id") == cfg.get("config_id"):
                continue
            os_ = o.get("specs") or {}
            if o.get("make") != cfg.get("make"):
                continue
            if o.get("model") != cfg.get("model"):
                continue
            if o.get("drivetrain") != cfg.get("drivetrain"):
                continue
            if s.get("electric_peak_power_kw") is not None and os_.get("electric_peak_power_kw") is not None and s.get("electric_peak_power_kw") != os_.get("electric_peak_power_kw"):
                continue
            if os_.get(field) is not None:
                return o.get("config_id"), os_.get(field)
        return None, None

    for _cfg in inventory["configurations"]:
        _specs = _cfg.setdefault("specs", {})
        _prov = _cfg.setdefault("spec_provenance", {})
        _conf = _cfg.setdefault("spec_confidence", {})
        _nr = _cfg.setdefault("needs_research_fields", [])
        # at_own_weight_kg (R-INT-030 rule, see _own_weight_from_curb: the derivation
        # only fills a missing value, so verified own weights are never touched)
        if _specs.get("at_own_weight_kg") is None:
            if _specs.get("curb_weight_kg") is not None:
                _ow_val, _ow_prov, _ow_conf = _own_weight_from_curb(_specs.get("curb_weight_kg"), _prov.get("curb_weight_kg"))
                _specs["at_own_weight_kg"] = _ow_val
                _prov["at_own_weight_kg"] = _ow_prov
                _conf["at_own_weight_kg"] = _ow_conf
                if "at_own_weight_kg" not in _nr:
                    _nr.append("at_own_weight_kg")
            else:
                _dc, _dv = _sib(_cfg, "at_own_weight_kg")
                if _dv is not None:
                    _specs["at_own_weight_kg"] = _dv
                    _prov["at_own_weight_kg"] = "inferred:sibling_hardware:{}:range_lower_end".format(_dc)
                    _conf["at_own_weight_kg"] = "inferred"
                    if "at_own_weight_kg" not in _nr:
                        _nr.append("at_own_weight_kg")
        else:
            _conf.setdefault("at_own_weight_kg", "verified" if str(_prov.get("at_own_weight_kg", "")).startswith(("catalog:", "atlas:", "primary")) else "secondary")
            # mark derived if provenance says derived
            if str(_prov.get("at_own_weight_kg", "")).startswith("derived:"):
                _conf["at_own_weight_kg"] = "derived"
            if str(_prov.get("at_own_weight_kg", "")).startswith("inferred:"):
                _conf["at_own_weight_kg"] = "inferred"
        # gross_vehicle_weight_kg
        if _specs.get("gross_vehicle_weight_kg") is None:
            _base = _specs.get("at_own_weight_kg") or _specs.get("curb_weight_kg")
            if _base is not None:
                _specs["gross_vehicle_weight_kg"] = round(float(_base) + 480.0, 1)
                _prov["gross_vehicle_weight_kg"] = "derived:own_weight_plus_typical_payload_480kg"
                _conf["gross_vehicle_weight_kg"] = "derived"
                if "gross_vehicle_weight_kg" not in _nr:
                    _nr.append("gross_vehicle_weight_kg")
            else:
                _dc, _dv = _sib(_cfg, "gross_vehicle_weight_kg")
                if _dv is not None:
                    _specs["gross_vehicle_weight_kg"] = _dv
                    _prov["gross_vehicle_weight_kg"] = "inferred:sibling_hardware:{}".format(_dc)
                    _conf["gross_vehicle_weight_kg"] = "inferred"
                    if "gross_vehicle_weight_kg" not in _nr:
                        _nr.append("gross_vehicle_weight_kg")
        else:
            _conf.setdefault("gross_vehicle_weight_kg", "verified")
            if str(_prov.get("gross_vehicle_weight_kg", "")).startswith("derived:"):
                _conf["gross_vehicle_weight_kg"] = "derived"
            if str(_prov.get("gross_vehicle_weight_kg", "")).startswith("inferred:"):
                _conf["gross_vehicle_weight_kg"] = "inferred"
        # max permissible from sibling already handled; curb fill own-75? leave
        # needs_research flag for all non-verified spec fields
        for _f, _v in list(_specs.items()):
            if _v is None:
                continue
            if _f not in _prov:
                continue
            if str(_prov.get(_f, "")).startswith(("derived:", "inferred:", "secondary")):
                if _f not in _nr:
                    _nr.append(_f)

    # empty shells: hide from selector
    for _cfg in inventory["configurations"]:
        _specs = _cfg.get("specs") or {}
        _all_null = all(_specs.get(k) is None for k in ("battery_usable_kwh", "battery_gross_kwh", "battery_unspecified_kwh",
                                                       "electric_continuous_power_kw", "electric_peak_power_kw",
                                                       "at_own_weight_kg", "curb_weight_kg", "gross_vehicle_weight_kg"))
        if _all_null and not (_cfg.get("market_observations") or []):
            _cfg["research_visibility"] = "HIDDEN_SHELL"
            _cfg["hidden_shell"] = True
        else:
            _cfg.setdefault("research_visibility", "INTERNAL_PREVIEW")
            _cfg.setdefault("hidden_shell", False)

    # fold true duplicates (identical make+model+body+battery+peak power+drivetrain), keep fullest
    _groups = {}
    for _cfg in inventory["configurations"]:
        _s = _cfg.get("specs") or {}
        _bat = _s.get("battery_usable_kwh") or _s.get("battery_gross_kwh") or _s.get("battery_unspecified_kwh")
        _pk = _s.get("electric_peak_power_kw")
        if _bat is None and _pk is None:
            # Fold only exact duplicate records (identical specs) sharing the same
            # make/model/variant/drivetrain/powertrain/generation/body_style.
            _key2 = (_cfg.get("make"), _cfg.get("model"), _cfg.get("variant"),
                     _cfg.get("drivetrain"), _cfg.get("powertrain"), _cfg.get("body_style"),
                     _cfg.get("generation"), _cfg.get("trim"),
                     json.dumps(_s, sort_keys=True))
            _groups.setdefault(_key2, []).append(_cfg)
            continue
        if not _cfg.get("body_style"):
            _groups.setdefault(("__nodedup__", _cfg["config_id"]), []).append(_cfg)
            continue
        _key = (_cfg.get("make"), _cfg.get("model"), _cfg.get("body_style"), _bat, _pk, _cfg.get("drivetrain"), _cfg.get("trim"), _cfg.get("variant"), _cfg.get("generation"))
        _groups.setdefault(_key, []).append(_cfg)
    _LOCKED_IDS = {
        "xpeng.g6.oct-2026-facelift.rwd-long-range.bev",
        "xpeng.g6.oct-2026-facelift.awd-performance.bev",
        "xpeng.l03.d03v.long-range.rwd.bev",
        "xpeng.l03.d03v.performance.awd.bev",
        "xpeng.l03.d03v.performance-ultra.awd.bev",
        "xpeng.g9.oct-2026-facelift.rwd-long-range.bev",
        "xpeng.g9.oct-2026-facelift.awd-performance.bev",
    }
    _new_configs = []
    for _key, _grp in _groups.items():
        if len(_grp) <= 1:
            _new_configs.extend(_grp)
            continue
        if any((_c.get("config_id") in _LOCKED_IDS) for _c in _grp):
            _new_configs.extend(_grp)
            continue
        if any((str(_c.get("make_slug") or "").lower() == "tesla") for _c in _grp):
            _new_configs.extend(_grp)
            continue
        if any((_c.get("market_status") == "used_market_only") for _c in _grp):
            _new_configs.extend(_grp)
            continue
        if any("vollhybrid" in str(_c.get("config_id") or "").lower() for _c in _grp):
            _new_configs.extend(_grp)
            continue
        def _score(c):
            s = c.get("specs") or {}
            return (c.get("completeness_score") or 0,
                    sum(1 for v in s.values() if v is not None),
                    len(c.get("market_observations") or []))
        _survivor = max(_grp, key=_score)
        _survivor.setdefault("merged_from", [])
        for _c in _grp:
            if _c is _survivor:
                continue
            if _c["config_id"] not in _survivor["merged_from"]:
                _survivor["merged_from"].append(_c["config_id"])
        _new_configs.append(_survivor)
    inventory["configurations"] = _new_configs
    # R-INT-026: ingest research round 8 (Qwen) for Renault / Skoda / VW / BMW / Mercedes-Benz BEV
    # under the R-INT-025 pilot rules. Research answers are never "verified": a class-primary value
    # quoted from an official AT/EU site and a class-secondary value both land as confidence
    # "secondary" (official source ranked above a database site), and every applied field is flagged
    # needs_research. A verified value is never touched; a filled non-verified value is replaced only
    # by a strictly better source (official > database site > inferred). Runs after folding so a
    # config_id the ledger no longer keeps as its own row is applied to the row it was folded into.
    try:
        _dig26 = json.loads((ROOT / "data/inventory/rosetta_r_int_026_digest.json").read_text(encoding="utf-8"))
    except Exception:
        _dig26 = None
    if _dig26 is not None and _dig26.get("work_order") == "R-INT-026":
        _by_id26 = {c["config_id"]: c for c in inventory["configurations"]}
        _merged26 = {}
        for _c in inventory["configurations"]:
            for _m in (_c.get("merged_from") or []):
                _merged26[_m] = _c["config_id"]
        _OFFICIAL26 = ("bmw.at", "mercedes-benz.at", "volkswagen.at", "vw-nutzfahrzeuge.at", "skoda.at",
                       "cdn.skoda-storyboard.com", "skoda-storyboard.com", "cdn.group.renault.com",
                       "group.renault.com", "renault.at", "volkswagen-newsroom.com", "skoda-auto.com",
                       "mercedes-benz.com", "bmw.com", "volkswagen.com", "renault.com")
        _EU_MARKERS26 = ("(eu)", "(eg)", "fahrbereit", "inkl. fahrer", "mit fahrer", "tatsächliche masse",
                         "running order", "eu-leergewicht", "leergewicht eu", "weight unladen (eu)")
        _ASIS_MARKERS26 = ("din", "ohne fahrer", "eigengewicht")

        def _source_rank26(meta):
            _url = (meta.get("url") or "").lower()
            if meta.get("class") == "primary" and any(_d in _url for _d in _OFFICIAL26):
                return 3, "official"
            return 2, "database"

        def _existing_rank26(cfg, field):
            _cv = (cfg.get("spec_confidence") or {}).get(field)
            if _cv == "verified":
                return 99
            if _cv == "secondary":
                return 2
            if _cv == "derived":
                return 1
            if _cv == "inferred":
                return 0
            _pv = str((cfg.get("spec_provenance") or {}).get(field, ""))
            if _pv.startswith("inferred:"):
                return 0
            if _pv.startswith("derived:"):
                return 1
            return 2

        def _weight_value26(meta):
            _v = float(meta["value"])
            _lab = (meta.get("label") or "").lower()
            if any(_m in _lab for _m in _ASIS_MARKERS26):
                return _v
            if any(_m in _lab for _m in _EU_MARKERS26):
                return _v - 75.0
            return _v

        _r26 = Counter()
        for _entry in (_dig26.get("configs") or []):
            _cid = _entry.get("config_id")
            _surv_id = _cid if _cid in _by_id26 else _merged26.get(_cid)
            if _surv_id is None:
                _r26["skipped_missing_config"] += len(_entry.get("values") or {})
                continue
            _cfg = _by_id26[_surv_id]
            _specs = _cfg.setdefault("specs", {})
            _prov = _cfg.setdefault("spec_provenance", {})
            _conf = _cfg.setdefault("spec_confidence", {})
            _basis = _cfg.setdefault("spec_basis", {})
            _nr = _cfg.setdefault("needs_research_fields", [])
            _sa = _cfg.setdefault("spec_assertions", [])
            _mos = _cfg.setdefault("market_observations", [])
            for _f, _meta in (_entry.get("values") or {}).items():
                if _meta is None or _meta.get("value") is None:
                    _r26["skipped_no_value"] += 1
                    continue
                if _f == "at_gross_list_price_eur":
                    _lab = (_meta.get("label") or "")
                    _mo = {"market": _meta.get("market") or "AT", "currency": "EUR",
                           "price_value": float(_meta["value"]),
                           "price_basis": ("configurator_gross" if "konfigurator" in _lab.lower() else "uvp_gross"),
                           "price_date": _meta.get("date"), "vat_status": "brutto_incl_vat",
                           "source_url": _meta.get("url") or "", "source_id": "R-INT-026",
                           "source_ids": ["R-INT-026"], "note": _lab, "kind": "list_price_observation"}
                    _dup = any(m.get("market") == _mo["market"] and m.get("price_value") == _mo["price_value"]
                               and m.get("price_date") == _mo["price_date"] for m in _mos)
                    if not _dup:
                        _mos.append(_mo)
                        _r26["prices_applied"] += 1
                    else:
                        _r26["prices_duplicate"] += 1
                    continue
                _new_rank, _rank_name = _source_rank26(_meta)
                _cur = _specs.get(_f)
                if _cur is not None:
                    if _conf.get(_f) == "verified":
                        _r26["skipped_verified"] += 1
                        continue
                    if _new_rank <= _existing_rank26(_cfg, _f):
                        _r26["skipped_not_better_source"] += 1
                        continue
                _val = _weight_value26(_meta) if _f == "at_own_weight_kg" else float(_meta["value"])
                _specs[_f] = _val
                _prov[_f] = "R-INT-026:" + str(_meta.get("class")) + ":" + (_meta.get("url") or "")
                _conf[_f] = "secondary"
                _basis[_f] = {"class": _meta.get("class"), "source_rank": _rank_name,
                              "url": _meta.get("url"), "quote": _meta.get("quote"),
                              "label": _meta.get("label"), "market": _meta.get("market"),
                              "date": _meta.get("date")}
                if _f not in _nr:
                    _nr.append(_f)
                _a = {"field": _f, "value": float(_val), "source_kind": "RESEARCH PACKET PUBLIC_ONLY",
                      "source_id": "R-INT-026"}
                if _a not in _sa:
                    _sa.append(_a)
                _r26["specs_applied"] += 1
        inventory["summary"]["r_int_026"] = dict(_r26)
        print("R-INT-026 round-8 ingest:", dict(_r26))

    # R-INT-028/029: pilot fills for existing configs from the top-200 research batches.
    # Values are pre-parsed and weight-adjusted by scripts/audit_and_digest_r_int_028.py
    # and scripts/audit_and_digest_r_int_029.py. Research answers are never "verified"; a
    # filled non-verified value is replaced only by a strictly better source (official >
    # database > derived > inferred). Applied post-fold so a folded config_id lands on its
    # surviving row.
    for _dig_name, _dig_path in (
        ("r_int_028", ROOT / "data/inventory/rosetta_r_int_028_digest.json"),
        ("r_int_029", ROOT / "data/inventory/rosetta_r_int_029_digest.json"),
    ):
        _src = _dig_name.upper().replace("R_INT_", "R-INT-")
        try:
            _dig = json.loads(_dig_path.read_text(encoding="utf-8"))
        except Exception:
            _dig = None
        if _dig is None or _dig.get("work_order") != _src:
            continue
        _by_id = {c["config_id"]: c for c in inventory["configurations"]}
        _merged = {}
        for _c in inventory["configurations"]:
            for _m in (_c.get("merged_from") or []):
                _merged[_m] = _c["config_id"]

        def _existing_rank(cfg, field):
            _cv = (cfg.get("spec_confidence") or {}).get(field)
            if _cv == "verified":
                return 99
            if _cv in ("secondary", "secondary-low"):
                return 2
            if _cv == "derived":
                return 1
            if _cv == "inferred":
                return 0
            _pv = str((cfg.get("spec_provenance") or {}).get(field, ""))
            if _pv.startswith("inferred:"):
                return 0
            if _pv.startswith("derived:"):
                return 1
            return 2

        _rxx = Counter()
        _touched = set()
        for _entry in (_dig.get("fills") or []):
            _cid = _entry.get("config_id")
            _surv_id = _cid if _cid in _by_id else _merged.get(_cid)
            if _surv_id is None:
                _rxx["skipped_missing_config"] += len(_entry.get("values") or {})
                continue
            _cfg = _by_id[_surv_id]
            _specs = _cfg.setdefault("specs", {})
            _prov = _cfg.setdefault("spec_provenance", {})
            _conf = _cfg.setdefault("spec_confidence", {})
            _basis = _cfg.setdefault("spec_basis", {})
            _nr = _cfg.setdefault("needs_research_fields", [])
            _sa = _cfg.setdefault("spec_assertions", [])
            _mos = _cfg.setdefault("market_observations", [])
            for _f, _meta in (_entry.get("values") or {}).items():
                if _meta is None or _meta.get("value") is None:
                    _rxx["skipped_no_value"] += 1
                    continue
                _kind = _meta.get("kind")
                if _kind == "price":
                    _market = {"price_at_eur": "AT", "price_de_eur": "DE", "price_ch_chf": "CH"}.get(_f)
                    if _market is None:
                        continue
                    _cur = "CHF" if _f == "price_ch_chf" else "EUR"
                    _lab = (_meta.get("label") or "")
                    _basis_price = "ab" if re.search(r"\\bab\\b|ab-preis|start|ab ", _lab.lower()) else "list"
                    _mo = {"market": _market, "currency": _cur, "price_value": float(_meta["value"]),
                           "price_basis": _basis_price, "price_date": _meta.get("date"),
                           "vat_status": "brutto_incl_vat", "source_url": _meta.get("url") or "",
                           "source_id": _src, "source_ids": [_src],
                           "note": _lab, "kind": "list_price_observation"}
                    _dup = any(m.get("market") == _mo["market"] and m.get("price_value") == _mo["price_value"]
                               and m.get("price_date") == _mo["price_date"] for m in _mos)
                    if not _dup:
                        _mos.append(_mo)
                        _rxx["prices_applied"] += 1
                        _touched.add(_surv_id)
                    else:
                        _rxx["prices_duplicate"] += 1
                    continue
                if _kind == "assertion":
                    _a = {"field": _f, "value": float(_meta["value"]),
                          "source_kind": "RESEARCH PACKET PUBLIC_ONLY", "source_id": _src}
                    if _a not in _sa:
                        _sa.append(_a)
                        _rxx["assertions_applied"] += 1
                        _touched.add(_surv_id)
                    continue
                # spec field
                # F04: never put electric power on a row the ledger labels pure ICE.
                if _f in ("electric_continuous_power_kw", "electric_peak_power_kw") and _cfg.get("powertrain") in ("ICE Petrol", "ICE Diesel", "ICE"):
                    _rxx["skipped_ice_electric_power"] += 1
                    continue
                _new_rank = int(_meta.get("source_rank") or 2)
                _cur = _specs.get(_f)
                if _cur is not None:
                    if _conf.get(_f) == "verified":
                        _rxx["skipped_verified"] += 1
                        continue
                    if _new_rank <= _existing_rank(_cfg, _f):
                        _rxx["skipped_not_better_source"] += 1
                        continue
                _val = _meta["value"] if _f == "fuel_type" else float(_meta["value"])
                _specs[_f] = _val
                _prov[_f] = _src + ":" + str(_meta.get("class")) + ":" + (_meta.get("url") or "")
                _conf[_f] = _meta.get("confidence") or "secondary-low"
                _basis[_f] = {"class": _meta.get("class"), "source_rank": _meta.get("source_rank_name"),
                              "url": _meta.get("url"), "quote": _meta.get("quote"),
                              "label": _meta.get("label"), "market": _meta.get("market"),
                              "date": _meta.get("date")}
                if _f not in _nr:
                    _nr.append(_f)
                if _f != "fuel_type":
                    _a = {"field": _f, "value": float(_val), "source_kind": "RESEARCH PACKET PUBLIC_ONLY",
                          "source_id": _src}
                    if _a not in _sa:
                        _sa.append(_a)
                _rxx["specs_applied"] += 1
                _touched.add(_surv_id)
        # unhide shells that now carry data so they appear in the selector
        for _cid in _touched:
            _cfg = _by_id[_cid]
            _s = _cfg.get("specs") or {}
            _has = any(_s.get(k) is not None for k in ("battery_usable_kwh", "battery_gross_kwh",
                       "battery_unspecified_kwh", "electric_continuous_power_kw", "electric_peak_power_kw",
                       "at_own_weight_kg", "curb_weight_kg", "gross_vehicle_weight_kg")) or (_cfg.get("market_observations") or [])
            if _has:
                _cfg["research_visibility"] = "INTERNAL_PREVIEW"
                _cfg["hidden_shell"] = False
        inventory["summary"][_dig_name] = dict(_rxx)
        print(_src, "top-200 fills:", dict(_rxx))

    # R-INT-031: Renault 5 E-Tech - the owner supplied the official AT price list; the 13
    # overlapping R5 rows fold into exactly five canonical MY2026 BEV FWD trims with one AT
    # list-price observation each (older AT prices marked superseded, history kept).
    r_int_031_integrate(inventory)

    # R-INT-032: Renault line-up AT - canonical identities and official price-list
    # prices from the round-9 vetting (folds, historical rows, HEV/MHEV/PHEV rules);
    # the R-INT-031 Renault 5 rows are protected and stay untouched.
    r_int_032_integrate(inventory)

    # R-INT-033: round-10 consensus fills for the 224 app-gap configurations
    # (tech consensus, AT list/ab prices, sibling fallbacks, historical known facts);
    # existing values are never overwritten, differing ones recorded as conflicts.
    r_int_033_integrate(inventory)

    # R-INT-034: round-11/12/13 AT prices and the current Enyaq/G9 configurations
    # (accepted list/from prices, observed-only and DE-only values, not-sold-new
    # statuses); existing values are never overwritten.
    r_int_034_integrate(inventory)

    # R-INT-035: BMW BEV generation / model-year identity (derived, labelled) and the
    # two duplicate iX1 rows folded into their U11 survivors.
    r_int_035_integrate(inventory)

    # R-INT-036: model_year 2026 (derived, labelled) for every BEV whose live AT price
    # comes from a 2026 price list, so the calculator's year filter shows them.
    r_int_036_integrate(inventory)

    # R-INT-037: fold vetted same-car duplicate BEV configurations (ids kept in merged_from).
    r_int_037_integrate(inventory)

    # R-INT-038: one-pass gap fill from vetted agent research (labelled, needs_research).
    r_int_038_integrate(inventory)

    # R-INT-039: derived drivetrains for gap configs and powertrain fixes (HEV/ICE/EREV)
    # so mislabelled rows leave the BEV lists.
    r_int_039_integrate(inventory)

    # R-INT-040: derived drivetrain (FWD, gap only) for the Fiat 600e aggregate BEV row, and the
    # Duster Mild Hybrid 140 powertrain fix (BEV->MHEV).
    r_int_040_integrate(inventory)

    # R-INT-041: fold the true Skoda duplicates (SUV/Coupe never mixed, Selection kept apart,
    # AT price within 3 %) and clear the copied Performance peak power on the two pre-facelift
    # Tesla Long Range AWD rows. Runs after R-INT-040.
    r_int_041_integrate(inventory)

    # R-INT-042: vetted research fills (20 drivetrains, 7 AT list prices), gap only,
    # labelled research with needs_research. Runs after R-INT-041.
    r_int_042_integrate(inventory)

    # R-INT-043: 14 more vetted AT list prices through the same gap-only integration.
    # Runs after R-INT-042.
    r_int_042_integrate(inventory, "r_int_043_research_fills.json", "R-INT-043")

    # R-INT-044: owner decision 2026-12-15 - every BYD Atto 2 config is front-wheel drive
    # (official source), official confidence and no research flag.
    r_int_044_integrate(inventory)

    # R-INT-046: 2026-12-15 copied-price audit - replace/drop the audited copied AT prices
    # and apply the spec fixes BEFORE the BDP step, so R-INT-045 recomputes on the corrected
    # rows and a dropped AT price can fall back to the closest-market BDP.
    r_int_046_integrate(inventory)

    # R-INT-045: owner decision 2026-12-15 (best deterministic price) - a current config with
    # no live AT list/ab prefill price takes the closest market's list price (DE first, else
    # IT) as its AT price, labelled bdp with the source market and needs_research.
    r_int_045_integrate(inventory)

    # R-INT-046 relabel pass, after the BDP step: the audited copied AT prices become
    # ab_model (a model-level starting price, never a prefill basis). Rows whose config had
    # no AT observation before BDP (DS N°4/N°7) relabel the price BDP just copied. Runs last.
    r_int_046_relabel(inventory)

    # ROSETTA Final Consolidation (downstream of PR #417): fix SEAT Ibiza BEV classification,
    # standardize display names while preserving source_names, recover evidenced metadata,
    # enforce pre-2025-only historical/used policy, and separate BDP/promo/historical obs.
    final_stats = rosetta_final_consolidation.apply_final_consolidation(inventory)
    print("ROSETTA final consolidation:", final_stats["after"], "| recovered:", final_stats["recovered"])

    # The summary snapshot was taken before every post-processing fold; report the FINAL
    # configuration count so the JSON summary matches the produced artifact (same rule as
    # the R-INT-030 console summary fix).
    inventory["summary"]["unique_configurations"] = len(inventory["configurations"])

    db_counts = write_sqlite_db(OUT_DB, inventory, staged_observations=rosetta_sqlite_obs)
    inventory["summary"]["sqlite_table_counts"] = db_counts

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(inventory, indent=2, ensure_ascii=False), encoding="utf-8")

    # Emit R-INT-007 / R-INT-008 XPeng & Chery-group before/after completeness and EU 274 reconciliation artifacts
    xc_cfgs = [c for c in configs_list if c["make_slug"] in {"xpeng", "chery", "omoda", "jaecoo", "exeed"}]

    def _brand_stats(slug: str) -> dict[str, Any]:
        rows = [c for c in xc_cfgs if c["make_slug"] == slug]
        return {
            "configurations": len(rows),
            "avg_completeness": round(sum(c["completeness_score"] for c in rows) / len(rows), 1) if rows else 0.0,
            "with_power": sum(1 for c in rows if any(c["specs"][k] is not None for k in ("electric_continuous_power_kw", "electric_peak_power_kw", "system_power_kw", "combustion_power_kw"))),
            "with_battery": sum(1 for c in rows if any(c["specs"][k] is not None for k in ("battery_usable_kwh", "battery_gross_kwh", "battery_unspecified_kwh"))),
            "with_price": sum(1 for c in rows if c["market_observations"]),
        }

    xpeng_chery_doc = {
        "schema_version": 2,
        "before_baseline_bb5e23e": {"XPeng": 19, "Chery": 8, "Omoda": 4, "Jaecoo": 1},
        "after_r_int_007": {"XPeng": 17, "Chery": 8, "Omoda": 4, "Jaecoo": 1},
        "before_baseline_c9509220": {
            "XPeng": {"configurations": 17, "avg_completeness": 36.2, "with_power": 0, "with_battery": 6, "with_price": 15},
            "Chery": {"configurations": 8, "avg_completeness": 58.8, "with_power": 7, "with_battery": 0, "with_price": 6},
            "OMODA": {"configurations": 4, "avg_completeness": 35.0, "with_power": 1, "with_battery": 0, "with_price": 0},
            "JAECOO": {"configurations": 1, "avg_completeness": 35.0, "with_power": 0, "with_battery": 0, "with_price": 0},
            "EXEED": {"configurations": 0, "avg_completeness": 0.0, "with_power": 0, "with_battery": 0, "with_price": 0},
        },
        "after_r_int_008": {
            "XPeng": _brand_stats("xpeng"),
            "Chery": _brand_stats("chery"),
            "OMODA": _brand_stats("omoda"),
            "JAECOO": _brand_stats("jaecoo"),
            "EXEED": _brand_stats("exeed"),
        },
        "chery_298_enrichment": chery_298_stats,
        "r_int_008_integration": r_int_008_stats,
        "r_int_010_integration": r_int_010_stats,
        "configurations": [
            {
                "config_id": c["config_id"],
                "make": c["make"],
                "model": c["model"],
                "generation": c.get("generation"),
                "variant": c["variant"],
                "powertrain": c.get("powertrain"),
                "completeness_score": c["completeness_score"],
                "specs": {k: v for k, v in c["specs"].items() if v is not None},
                "market_observations": c["market_observations"],
                "conflicts": c["conflicts"],
                "evidence_flags": c.get("evidence_flags", []),
                "identifiers_count": len(c.get("identifiers", [])),
            }
            for c in xc_cfgs
        ],
    }
    ROSETTA_XPENG_CHERY_REPORT_PATH.write_text(json.dumps(xpeng_chery_doc, indent=2, ensure_ascii=False), encoding="utf-8")
    ROSETTA_EU_274_REPORT_PATH.write_text(json.dumps(rosetta_summary["eu_274_reconciliation"], indent=2, ensure_ascii=False), encoding="utf-8")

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
        f"- Total unique ROSETTA identifier observations staged in SQLite: **{rosetta_summary['sqlite_staged_observations']}** (`{rosetta_summary['dedup_duplicates_merged']}` exact duplicates merged; `{rosetta_summary['non_m1_excluded_count']}` Swiss non-M1 excluded)",
        f"- Eligible `OBSERVED` M1 linkable observations: **{rosetta_summary['eligible_for_linking']}**; linked: **{rosetta_summary['linked_observations']}** (`{rosetta_summary['total_links']}` links); unmatched: **{rosetta_summary['unmatched_observations']}**",
        f"- Link match status breakdown: `{rosetta_summary['links_by_match_status']}` (Exact: {rosetta_summary.get('matched_exact_observations', 0)}, Family candidate: {rosetta_summary.get('matched_family_candidate_observations', 0)}, Ambiguous: {rosetta_summary.get('matched_ambiguous_observations', 0)})",
        f"- LOCAL_ONLY `#294-#296` enrichment: **{local_enrichment_stats.get('configs_enriched', 0)}** existing configs enriched, **{local_enrichment_stats.get('newly_populated_specs_total', 0)}** new specs `{local_enrichment_stats.get('newly_populated_specs', {})}`, **{local_enrichment_stats.get('conflicts_flagged', 0)}** conflicts flagged",
        "",
        "| Country | Observations | Linked Obs | Unique Configs Linked | Total Links |",
        "|---|---:|---:|---:|---:|",
    ])
    for c_name, crow in sorted(rosetta_summary.get("coverage_by_country", {}).items()):
        lines.append(f"| `{c_name}` | {crow['observations']} | {crow['linked_observations']} | {crow['unique_configurations_linked']} | {crow['total_links']} |")
    lines.extend([
        "",
        "| Identifier System | Observations | Configuration Links |",
        "|---|---:|---:|",
    ])
    for sys_name, cnt in sorted(rosetta_summary["by_system"].items()):
        lnk = rosetta_summary["links_by_system"].get(sys_name, 0)
        lines.append(f"| `{sys_name}` | {cnt} | {lnk} |")

    lines.extend([
        "",
        "### Top Manufacturer & Country Linkages",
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

    eu_rec = rosetta_summary["eu_274_reconciliation"]
    ademe_enr = rosetta_summary.get("ademe_318_enrichment") or {}
    b8 = xpeng_chery_doc["before_baseline_c9509220"]
    a8 = xpeng_chery_doc["after_r_int_008"]
    lines.extend([
        "",
        "## 7. XPeng & Chery Consolidation & Research Audit (#297 / #298 / #299 / #300 / #301)",
        "",
        "| Brand | Before (`c9509220`) Configs / Avg | After (`R-INT-008`) Configs / Avg | Power (Before -> After) | Battery (Before -> After) | Prices (Before -> After) |",
        "|---|---|---|---|---|---|",
        *[
            f"| {mk} | `{b8[mk]['configurations']}` / `{b8[mk]['avg_completeness']}%` | `{a8[mk]['configurations']}` / `{a8[mk]['avg_completeness']}%` | `{b8[mk]['with_power']}` -> `{a8[mk]['with_power']}` | `{b8[mk]['with_battery']}` -> `{a8[mk]['with_battery']}` | `{b8[mk]['with_price']}` -> `{a8[mk]['with_price']}` |"
            for mk in ("XPeng", "Chery", "OMODA", "JAECOO", "EXEED")
        ],
        "",
        "- **#301 XPENG B002 (`d5653c6` / `2d8a591`):** Populated G6/G9/P7+/X9/L03/original P7 variants and DE/AT/NL/NO/SE prices; original `P7` kept separate from `P7+`, historical `G9` (`Oct 2025 Historical`) separate from facelift `G9`, and `L03 PowerX Long Range (EREV)` separate from `L03` BEV. Rated power retained provisionally in assertions; German kerb mass mapped strictly to `curb_weight_kg`; `p7plus-de-2026-02` flagged narrative-only.",
        "- **#314 XPENG Swiss reproduction:** Reproduced all `33` `CH_TG` rows in `ch-036.jsonl` and `ch-037.jsonl`, correcting `#301`'s `0 XPENG rows` negative scan error.",
        "- **#299 OMODA/JAECOO (`48c93e8`) & #300 EXEED (`140619f`):** Ingested `10` Swiss TAS rows (`20` `CH_TG`+`EU` obs), resolving `RD-B001-C02` via `off_vehicle_charging_index`, plus `11` EXEED CN observations with `CNY` prices and CLTC ranges preserved separately from WLTP.",
        f"- **R-INT-010 XPENG B003 (`c9a0615`) & MG B001 (`a9d9208`):** Applied `{r_int_010_stats.get('b002_corrections_applied', 0)}` B002 visual-render corrections across `{r_int_010_stats.get('b002_correction_configs_touched', 0)}` configs (X9 LR NCM/110/106.7 kWh & DC 542; G6 LR rated 110 kW / 440 Nm; G6 AWD DC 451; G9 DC 445/525 mapping; L03 visually confirmed), added `{r_int_010_stats.get('xpeng_g9l_variants_ingested', 0)}` G9L Ultra variants (DE 74.600/79.600/85.600 EUR, AT from 75.600 EUR, 110-kWh-NCM, 270/430 kW, 591/553 km, 540 kW DC), enriched `{r_int_010_stats.get('mg_b001_configs_enriched', 0)}` MG configs and added `{r_int_010_stats.get('mg_b001_configs_added', 0)}` MG IM5 configs from sha256-pinned media.mgmotor.eu sources (missing values stay null, zero null-to-zero coercions).",
        "",
        "## 8. Lossless EU 274 Reconciliation & R-INT-007 Correctness Repairs",
        "",
        f"- **PR #314 EU lossless reconciliation:** `{eu_rec['pr_314_standalone_eu_input_rows']}` raw EU input rows = `{eu_rec['intra_314_identical_tvv_registration_duplicates']}` identical TVV registration duplicates + `{eu_rec['unique_pr_314_sub_tvv_rows']}` distinct sub-TVVs (`{eu_rec['distinct_sub_tvv_restored']}` distinct sub-TVVs restored from R-INT-007's 5-tuple collapse) -> `{rosetta_summary['by_country'].get('EU', 0)}` total staged EU observations after `#298`/`#299`.",
        f"- **PR #318 ADEME Quarantine Repair:** `{ademe_enr.get('records_loaded', 0)}` records read (`payload_bound_to_metadata={ademe_enr.get('payload_bound_to_metadata')}`); strictly quarantined (`matched_existing_configs={ademe_enr.get('matched_existing_configs')}`, `body_styles_populated={ademe_enr.get('body_styles_populated')}`, `{ademe_enr.get('quarantined_matched_configs')}` matches / `{ademe_enr.get('quarantined_body_styles')}` body styles withheld in `rosetta_ademe_318_quarantine.json`).",
        "- **Chery `#298`/`#299` Power & Mass Semantics Repair:** Swiss TAS `max_net_power_kw` and `running_order_min_kg` kept strictly as scoped register assertions (`swiss_tas_max_net_power_kw`, `swiss_tas_running_order_mass_kg`); zero unsupported promotions into canonical `combustion_power_kw` or `curb_weight_kg`.",
        f"- **PR #316 German KBA commercial models:** `{rosetta_summary['by_system'].get('DE_KBA_HHN_PARTIAL', 0)}` TSN-only rows isolated under `DE_KBA_HHN_PARTIAL`.",
    ])

    report_text = "\n".join(lines) + "\n"
    OUT_REPORT.write_text(report_text, encoding="utf-8")
    # R-INT-030: report the FINAL configuration count (after the duplicate fold and every
    # post-processing block), not the pre-fold configs_list snapshot (printed 1351 while
    # the produced inventory had 1348). Also print the own-weight rule counts.
    _own_rule = Counter()
    for _c in inventory["configurations"]:
        _p = (_c.get("spec_provenance") or {}).get("at_own_weight_kg") or ""
        if _p == "derived:din_leergewicht_without_driver:curb_weight":
            _own_rule["din"] += 1
        elif _p == "derived:eu_running_order_minus_75:curb_weight":
            _own_rule["minus75"] += 1
            if (_c.get("spec_confidence") or {}).get("at_own_weight_kg") == "inferred":
                _own_rule["minus75_inferred"] += 1
    print(
        f"R-INT-030 own-weight rule: {_own_rule['din']} din_equal / "
        f"{_own_rule['minus75']} minus75 / {_own_rule['minus75_inferred']} inferred (unknown label)."
    )
    print(f"Consolidated {len(inventory['configurations'])} unique configurations across {len(by_make)} makes; {len(family_gaps)} FIRST100 family gaps.")
    return inventory, report_text


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Consolidate CarAutopsy inventory and ROSETTA identifier crosswalk.")
    ap.add_argument("--public-only", action="store_true", help="Enforce PUBLIC_ONLY scope and withhold EUROTAX_RESTRICTED raw codes from exports.")
    args = ap.parse_args()
    build_inventory(public_only=True if args.public_only else None)