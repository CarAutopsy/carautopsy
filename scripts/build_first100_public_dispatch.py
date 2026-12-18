#!/usr/bin/env python3
"""Build the sanitized PUBLIC_ONLY 41-family FIRST100 research dispatch.

Produces:
  - data/inventory/first100_public_research_dispatch.json
  - data/inventory/first100_public_research_dispatch.md

Preserves the frozen 41-family NEXUS-Intel-Hub/nexus#303 assignment snapshot
while explicitly reporting current dynamic backlog counts and reconciling any
additional scope-delta families separately without mutating the snapshot.
"""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
ASSIGNMENTS_PATH = ROOT / "data/inventory/first100_missing_41_assignments.json"
LEDGER_PATH = ROOT / "data/research/first100/first100_family_ledger_20261205_v3.json"
ALIAS_REPORT_PATH = ROOT / "data/inventory/first100_alias_reconciliation_report.json"
TCO_MATRIX_PATH = ROOT / "data/inventory/tco_readiness_matrix.json"
OUT_JSON_PATH = ROOT / "data/inventory/first100_public_research_dispatch.json"
OUT_MD_PATH = ROOT / "data/inventory/first100_public_research_dispatch.md"

CHINESE_MANUFACTURERS = frozenset({"BYD", "Dongfeng", "Forthing", "MG", "JAECOO", "OMODA"})

AGENT_BY_FAMILY: dict[str, str] = {
    # Cline (20): 100% of Chinese OEM families
    "BYD Dolphin": "Cline",
    "BYD Dolphin G DM-i": "Cline",
    "BYD Seal": "Cline",
    "BYD Sealion 7": "Cline",
    "Dongfeng Mage": "Cline",
    "Forthing 4er": "Cline",
    "Forthing 5er": "Cline",
    "Forthing 7er": "Cline",
    "Forthing 9er": "Cline",
    "MG3 Hybrid+": "Cline",
    "BYD Seal U / Seal U DM-i": "Cline",
    "BYD Shark": "Cline",
    "JAECOO 8": "Cline",
    "MG HS": "Cline",
    "MG ZS": "Cline",
    "MG4 EV": "Cline",
    "MGS5 EV": "Cline",
    "OMODA 5": "Cline",
    "OMODA 7": "Cline",
    "OMODA 9": "Cline",
    # Gemini (9): Korean / French-German EVs / Nissan
    "Hyundai i20": "Gemini",
    "Hyundai i10": "Gemini",
    "Kia EV6": "Gemini",
    "Kia Niro": "Gemini",
    "Peugeot 308 / 308 SW / e-308": "Gemini",
    "VW ID. Polo": "Gemini",
    "KGM Actyon": "Gemini",
    "Nissan Leaf": "Gemini",
    "Nissan X-Trail": "Gemini",
    # DeepSeek (10): Legacy EU & Japanese ICE/HEV/PHEV
    "Audi A4": "DeepSeek",
    "Ford Focus": "DeepSeek",
    "Honda CR-V": "DeepSeek",
    "Honda Civic": "DeepSeek",
    "Honda HR-V": "DeepSeek",
    "Honda Jazz": "DeepSeek",
    "Mazda 3": "DeepSeek",
    "Mazda CX-5": "DeepSeek",
    "Mitsubishi ASX": "DeepSeek",
    "Toyota C-HR": "DeepSeek",
    # OpenCode (2): EU Ford alias-reconciled completion
    "Ford Puma": "OpenCode",
    "Ford Tourneo Courier / E-Tourneo Courier": "OpenCode",
}

FROZEN_NEXUS_303_FAMILIES: tuple[str, ...] = tuple(AGENT_BY_FAMILY.keys())

DYNAMIC_SCOPE_DELTA_DISPOSITIONS: dict[str, dict[str, str]] = {
    "Ford Explorer EV": {
        "classification": "GENUINE_PUBLIC_ONLY_GAP_SCOPE_DELTA",
        "reason": "Absent from exported sanitized inventory (populated only in non-public workspace sources not publishable externally); public submission NEXUS #147 lacks extracted public configuration data.",
        "disposition": "Track separately in dynamic PUBLIC_ONLY backlog without mutating the frozen NEXUS #303 41-family snapshot.",
    },
    "VW ID.Buzz": {
        "classification": "GENUINE_PUBLIC_ONLY_GAP_SCOPE_DELTA",
        "reason": "Absent from exported sanitized inventory (populated only in non-public workspace sources not publishable externally) with zero public-scope submissions.",
        "disposition": "Track separately in dynamic PUBLIC_ONLY backlog without mutating the frozen NEXUS #303 41-family snapshot.",
    },
}

AUTHORITATIVE_SOURCES_BY_MAKE: dict[str, list[str]] = {
    "Audi": [
        "audi.at & audi.de official technical data / price PDF (if A4 successor A5 replaced B9/B10 in market, record historical EU status explicitly)",
        "EU CoC / WLTP homologation sheets (kW, CO2 g/km, displacement_cc, Eigengewicht_kg)",
    ],
    "BYD": [
        "bydauto.at & byd.com/de official Austrian & German retail price list + technical specification PDFs (SHA-256 pinned)",
        "BYD Europe CoC / WLTP spec tables & ADAC Fahrzeugkatalog cross-check",
    ],
    "Dongfeng": [
        "Official AT/DE importer press/retail price list & technical sheet (verify EU active distributor status first; no fabrication if absent)",
        "EU WVTA / WLTP homologation record or KBA/ADAC verified spec sheet",
    ],
    "Ford": [
        "ford.at & ford.de official price list + brochure PDF (SHA-256 pinned; UVP inkl. NoVA & MwSt in AT, inkl. MwSt in DE)",
        "Ford Europe WLTP / CoC mass in running order & consumption sheets",
    ],
    "Forthing": [
        "Official AT/DE importer (e.g. Indimo / Denzel / official EU distributor) retail price list & technical sheet; verify market availability explicitly",
        "EU CoC / WLTP homologation specifications & ADAC technical verification",
    ],
    "Honda": [
        "honda.at & honda.de official price list & technical brochure PDFs (e:HEV / e:PHEV / e:Ny1 data, SHA-256 pinned)",
        "Honda Europe WLTP CO2 g/km, displacement_cc, Eigengewicht_kg & ADAC cross-check",
    ],
    "Hyundai": [
        "hyundai.at & hyundai.de official 2025/2026 Preisliste & Technische Daten PDFs (SHA-256 pinned)",
        "Hyundai Motor Europe WLTP / CoC Eigengewicht, CO2 g/km, displacement_cc, trim UVPs",
    ],
    "JAECOO": [
        "jaecoo.de / jaecoo.at (Chery Europe) official EU specification & retail price PDFs (SHA-256 pinned)",
        "EU WVTA / WLTP hybrid SHS homologation specifications (electric + ICE combined & own weight)",
    ],
    "KGM": [
        "kgm-motors.at / kgm-motors.de (Astara) official price list & technical brochure PDFs (SHA-256 pinned)",
        "EU CoC / WLTP mass in running order, CO2 g/km, displacement_cc & kW ratings",
    ],
    "Kia": [
        "kia.com/at & kia.com/de official MY2025/MY2026 price list & technical data PDFs (EV6 facelift + Niro HEV/PHEV/EV, SHA-256 pinned)",
        "Kia Europe CoC / WLTP continuous 30-min kW (BEV), battery usable kWh & AT Eigengewicht_kg",
    ],
    "MG": [
        "mgmotor.at & mgmotor.de (SAIC Motor) official retail price list & technical specification PDFs (SHA-256 pinned)",
        "MG Europe CoC / WLTP datasheets (30-min continuous kW for BEVs, CO2/cc/power for Hybrid+/PHEV, Eigengewicht_kg)",
    ],
    "Mazda": [
        "mazda.at & mazda.de official Preisliste & Technische Daten PDFs (SHA-256 pinned)",
        "Mazda Europe WLTP CO2 g/km, displacement_cc, Eigengewicht_kg & NoVA calculation basis",
    ],
    "Mitsubishi": [
        "mitsubishi-motors.at & mitsubishi-motors.de official price list & technical data PDFs (SHA-256 pinned)",
        "Mitsubishi Europe WLTP / CoC specifications (mass in running order, CO2 g/km, displacement_cc)",
    ],
    "Nissan": [
        "nissan.at & nissan.de official price list & technical brochure PDFs (Leaf Gen2/Gen3 status & X-Trail e-POWER/e-4ORCE, SHA-256 pinned)",
        "Nissan Europe CoC / WLTP sheets & ADAC Fahrzeugkatalog cross-check",
    ],
    "OMODA": [
        "omoda.de / omoda.at (Chery Europe) official EU specification & retail price PDFs (SHA-256 pinned)",
        "EU WVTA / WLTP SHS hybrid/PHEV homologation specs (CO2 g/km, displacement_cc, mass in running order)",
    ],
    "Peugeot": [
        "peugeot.at & peugeot.de official price list & technical brochure PDFs (308, 308 SW & E-308, SHA-256 pinned)",
        "Stellantis EU CoC / WLTP technical sheets (30-min BEV kW, Hybrid/PHEV CO2/cc, AT Eigengewicht_kg)",
    ],
    "Toyota": [
        "toyota.at & toyota.de official Preisliste & Technische Daten PDFs (C-HR HEV & PHEV, SHA-256 pinned)",
        "Toyota Europe CoC / WLTP specifications & ADAC technical verification",
    ],
    "VW": [
        "volkswagen.at & volkswagen.de official press/product announcements & Preisliste (verify ID. Polo production availability vs pre-launch status; zero fabrication)",
        "VW Group WLTP technical release & ADAC model dossier",
    ],
}

FAMILY_MISSING_CONFIG_GUIDANCE: dict[str, str] = {
    "Audi A4": "Zero active consolidated configs (legacy B9 discontinued / superseded by Audi A5 in EU — document active vs historical status + final EU ICE/TFSI/TDI trims).",
    "BYD Dolphin": "Zero consolidated configs — need active EU trims (Active / Boost / Comfort / Design; 44.9 kWh LFP & 60.4 kWh Blade BEV).",
    "BYD Dolphin G DM-i": "Zero consolidated configs — verify EU homologation/commercial launch status and official AT/DE PHEV trims if marketed in EU.",
    "BYD Seal": "Zero consolidated configs — need active EU trims (Design RWD 82.5 kWh 230 kW, Excellence AWD 82.5 kWh 390 kW, Comfort if offered).",
    "BYD Sealion 7": "Zero consolidated configs — need active EU trims (Comfort RWD 82.5 kWh, Design AWD 82.5 kWh, Excellence AWD 91.3 kWh).",
    "Dongfeng Mage": "Zero consolidated configs — verify official EU/AT/DE commercial availability and complete ICE/HEV/EV trim lineup.",
    "Ford Focus": "Zero consolidated configs — need final active/closing EU MY2025 1.0 EcoBoost Hybrid / 1.5 EcoBlue / ST trims + Estate variants.",
    "Ford Puma": "1 alias-reconciled config linked (Puma Gen-E BEV); missing mild-hybrid EcoBoost mHEV (125/155 PS) & ST Powershift trims plus DE pricing.",
    "Ford Tourneo Courier / E-Tourneo Courier": "1 alias-reconciled config linked (E-Tourneo Courier BEV); missing ICE 1.0 EcoBoost trims + AT/DE retail prices, Eigengewicht & battery/power specs.",
    "Forthing 4er": "Zero consolidated configs — confirm EU importer nomenclature (Forthing U-Tour / 4) and full active AT/DE trim & powertrain lineup.",
    "Forthing 5er": "Zero consolidated configs — confirm EU importer nomenclature (Forthing Friday / T5 EVO / 5) and official EU homologated trims.",
    "Forthing 7er": "Zero consolidated configs — confirm EU importer nomenclature (Xinghai S7 / 7) and official AT/DE retail availability.",
    "Forthing 9er": "Zero consolidated configs — confirm EU importer nomenclature (Forthing V9 / U-Tour V9) and official AT/DE availability.",
    "Honda CR-V": "Zero consolidated configs — need active EU e:HEV 2WD/AWD & e:PHEV Advance Tech trims.",
    "Honda Civic": "Zero consolidated configs — need active EU e:HEV (Elegance / Sport / Advance) & Type R trims.",
    "Honda HR-V": "Zero consolidated configs — need active EU e:HEV (Elegance / Advance / Advance Style / Plus) trims.",
    "Honda Jazz": "Zero consolidated configs — need active EU e:HEV & Crosstar trims.",
    "Hyundai i10": "Zero consolidated configs — need active EU ICE (1.0 MPI / 1.2 MPI / N Line, MT & AMT) trims.",
    "Hyundai i20": "Zero consolidated configs — P0 gap; need full active EU 1.2 MPI / 1.0 T-GDI / mHEV / N Line trims with AT & DE pricing.",
    "JAECOO 8": "1 alias-reconciled config linked (JAECOO 8 SHS PHEV AWD); missing standalone SHS trims + AT/DE official pricing, CO2, displacement & mass specs.",
    "KGM Actyon": "Zero consolidated configs — verify AT/DE MY2025/2026 commercial launch trims (1.5 T-GDI ICE / Hybrid).",
    "Kia EV6": "Zero consolidated configs — need active MY2025 facelift EU trims (63 kWh RWD, 84 kWh RWD, 84 kWh AWD, GT).",
    "Kia Niro": "Zero consolidated configs — need full active EU tri-powertrain lineup (Niro HEV, Niro PHEV, Niro EV 64.8 kWh).",
    "Mazda 3": "Zero consolidated configs — need active EU Hatchback & Fastback trims (e-Skyactiv G 140 / e-Skyactiv X 186, MT/AT, FWD/AWD).",
    "Mazda CX-5": "Zero consolidated configs — need active EU e-Skyactiv G / Skyactiv-D / MY2025-2026 trims (Centre-Line / Exclusive-Line / Homura / Takumi).",
    "MG HS": "1 alias-reconciled config linked (MG HS PHEV); missing pure petrol HS 1.5T MT/DCT + Hybrid+ trims and separated Comfort/Luxury trim records.",
    "MG ZS": "1 alias-reconciled config linked (MG ZS Hybrid+); missing separated Select/Comfort/Luxury trims, Legacy ZS EV / petrol trims & DE/AT complete specs.",
    "MG3 Hybrid+": "Zero consolidated configs — need all active EU trims (Standard / Comfort / Luxury 1.5 Hybrid+ 143 kW).",
    "MG4 EV": "3 alias-reconciled configs linked (MG4 EV Urban MY2026); missing Standard/Comfort/Luxury/XPower & Trophy Extended Range 77 kWh EU trims + continuous kW/AT mass.",
    "MGS5 EV": "3 alias-reconciled configs linked (MGS5 EV); missing separated SE/Trophy/Luxury AT+DE trims and AT statutory Eigengewicht / continuous kW.",
    "Mitsubishi ASX": "Zero consolidated configs — need active EU MY2024/2025 facelift trims (1.0 MPI-T, 1.3 DI-T mHEV, 1.6 Full Hybrid).",
    "Nissan Leaf": "Zero consolidated configs — document EU run-out Leaf ZE1 (39 kWh / 59 kWh) vs incoming MY2026 Leaf EV EU status without mixing generations.",
    "Nissan X-Trail": "Zero consolidated configs — need active EU T33 trims (mHEV 163 / e-POWER 204 FWD / e-4ORCE 213 AWD, 5-seat & 7-seat).",
    "OMODA 5": "2 alias-reconciled configs linked (OMODA 5 Hybrid SHS variants); missing OMODA 5 EV (61 kWh) & 1.6 T-GDI ICE trims + AT/DE retail prices.",
    "OMODA 7": "1 alias-reconciled config linked (OMODA 7 SHS PHEV); missing separated trim levels, official AT/DE UVPs & full statutory mass/CO2 fields.",
    "OMODA 9": "1 alias-reconciled config linked (OMODA 9 SHS AWD PHEV); missing separated EU trims, official AT/DE UVPs & full statutory mass/CO2 fields.",
    "Peugeot 308 / 308 SW / e-308": "Zero consolidated configs — need Hatchback & SW bodies across Hybrid 136/145, Plug-in Hybrid 180/195, and E-308 54/58 kWh trims.",
    "Toyota C-HR": "Zero consolidated configs — need active MY2025 EU Hybrid 140, Hybrid 200 (FWD/AWD-i) & Plug-in Hybrid 220 trims.",
    "VW ID. Polo": "Zero consolidated configs — verify official VW EU production/preorder status (ID. Polo / ID.2all production naming); supply official specs only when published.",
}

FORBIDDEN_DISPATCH_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("LOCAL_ONLY marker", re.compile(r"\bLOCAL_ONLY\b", re.IGNORECASE)),
    ("OWNER_INTERNAL marker", re.compile(r"\bOWNER_INTERNAL(?:_ALL_SCOPES)?\b", re.IGNORECASE)),
    ("EUROTAX marker", re.compile(r"\bEUROTAX(?:_RESTRICTED)?\b", re.IGNORECASE)),
    ("Held issue #168", re.compile(r"(?:#|NEXUS\s*#)\s*168\b")),
    ("Internal research issue #150", re.compile(r"(?:#|NEXUS\s*#)\s*150\b")),
    ("Internal ROSETTA issues #294-#296", re.compile(r"(?:#|NEXUS\s*#)\s*29[456]\b")),
    ("Internal corpus issues #314-#316", re.compile(r"(?:#|CarAutopsy\s*#)\s*31[456]\b")),
    ("Internal SQLite DB", re.compile(r"carautopsy\.db", re.IGNORECASE)),
    ("Local filesystem path", re.compile(r"C:\\Users|C:/Users", re.IGNORECASE)),
    ("CH TG private ref 1JC201/1OG10x/AXB78x", re.compile(r"\b(?:1JC201|1OG10[12]|AXB78[29])\b")),
    ("National code identifier columns", re.compile(r"\b(?:AT_NATCODE|HSN/TSN|DE_HSN_TSN|CH_TG|identifier_observations|configuration_identifier_links)\b", re.IGNORECASE)),
]


def _extract_make_model(canonical_family: str, raw_make: str) -> tuple[str, str]:
    make = raw_make.strip()
    if make in {"MG3", "MG4", "MGS5"}:
        return "MG", canonical_family
    prefix = f"{make} "
    model = canonical_family[len(prefix) :].strip() if canonical_family.startswith(prefix) else canonical_family
    return make, model


def _is_chinese_manufacturer(make: str) -> bool:
    return make in CHINESE_MANUFACTURERS


def _format_sales_priority_rank(entry: dict, ledger_entry: dict) -> str:
    rank = ledger_entry.get("target_rank") if ledger_entry.get("target_rank") is not None else entry.get("target_rank")
    priority = entry.get("priority", "P2")
    if rank is not None:
        return f"#{rank} (FIRST100 Core, {priority})"
    return f"Unranked in FIRST100 v3 (Priority {priority})"


def _sanitize_public_sources(ledger_entry: dict) -> list[str]:
    refs: list[str] = []
    seen: set[str] = set()
    for src in ledger_entry.get("sources") or []:
        if not isinstance(src, dict):
            continue
        scope = str(src.get("scope", "PUBLIC_ONLY")).strip()
        if scope != "PUBLIC_ONLY":
            continue
        if "nexus_issue" in src and src["nexus_issue"] is not None:
            ref = f"NEXUS #{src['nexus_issue']}"
        elif src.get("nexus_pr"):
            ref = str(src["nexus_pr"]).strip()
        else:
            continue
        if ref not in seen:
            seen.add(ref)
            refs.append(ref)
    return refs


def _normalize_missing_tco_fields(
    canonical_family: str,
    make: str,
    assignment: dict,
    alias_entry: dict | None,
    matrix_by_id: dict[str, dict],
) -> list[str]:
    fields: list[str] = []
    seen: set[str] = set()

    def add(item: str) -> None:
        clean = item.strip()
        if clean and clean not in seen:
            seen.add(clean)
            fields.append(clean)

    if alias_entry and alias_entry.get("reconciled_configs"):
        for cid in alias_entry["reconciled_configs"]:
            m = matrix_by_id.get(cid)
            if not m:
                continue
            for f in m.get("missing_at_fields") or []:
                add(f"AT:{f}")
            for f in m.get("missing_de_fields") or []:
                add(f"DE:{f}")
            # Numerically complete rows can still be blocked by identity /
            # quarantine / price holds; surface those instead of reporting
            # an empty (falsely complete) missing-field list.
            for blocker in m.get("readiness_blockers") or []:
                add(f"readiness_blocker:{blocker}")

    for raw in assignment.get("missing_mandatory_fields") or []:
        low = raw.lower()
        if "eigengewicht" in low:
            add("at_own_weight_kg (COC/Typenschein Eigengewicht)")
        elif "list price" in low or "nova" in low:
            add("at_eur_price + de_eur_price (dated official UVP + NoVA basis)")
        elif "consumption" in low:
            add("wltp_consumption (kWh/100km or l/100km) + verified real-world baseline")
        elif "statutory" in low:
            if canonical_family in {"BYD Dolphin", "BYD Seal", "BYD Sealion 7", "Kia EV6", "Nissan Leaf", "VW ID. Polo"}:
                add("electric_continuous_power_kw (30-min peak-free BEV motor rating for AT motor tax)")
                add("battery_usable_kwh + peak_power_kw")
            else:
                add("peak_power_kw (kW) + wltp_co2_g_km + displacement_cc (ICE/HEV/PHEV) or continuous_kw (BEV)")
        else:
            add(raw)

    return fields


def assert_public_only_clean(text: str, label: str) -> None:
    hits = [desc for desc, pat in FORBIDDEN_DISPATCH_PATTERNS if pat.search(text)]
    if hits:
        raise ValueError(f"Fail-closed PUBLIC_ONLY violation in {label}: {', '.join(hits)}")


def build_dispatch() -> tuple[dict, str]:
    assign_doc = json.loads(ASSIGNMENTS_PATH.read_text(encoding="utf-8"))
    ledger_doc = json.loads(LEDGER_PATH.read_text(encoding="utf-8"))
    alias_doc = json.loads(ALIAS_REPORT_PATH.read_text(encoding="utf-8"))
    matrix_doc = json.loads(TCO_MATRIX_PATH.read_text(encoding="utf-8"))

    ledger_by_family = {f["canonical_family"]: f for f in ledger_doc["families"]}
    alias_by_family = {f["canonical_family"]: f for f in alias_doc["families"]}
    matrix_by_id = {e["config_id"]: e for e in matrix_doc["entries"]}

    assignments_by_family = {r["canonical_family"]: r for r in assign_doc["assignments"]}
    missing_from_input = [cf for cf in FROZEN_NEXUS_303_FAMILIES if cf not in assignments_by_family]
    if missing_from_input:
        raise ValueError(f"Missing frozen dispatch families in assignments file: {missing_from_input}")

    # Reconcile dynamic backlog separately from the frozen 41-family NEXUS #303 snapshot.
    additional_dynamic: list[dict] = []
    for cf, rec in assignments_by_family.items():
        if cf in AGENT_BY_FAMILY:
            continue
        ledger_entry = ledger_by_family.get(cf, {})
        disp = DYNAMIC_SCOPE_DELTA_DISPOSITIONS.get(
            cf,
            {
                "classification": "DYNAMIC_BACKLOG_DELTA",
                "reason": "Present in dynamic assignments manifest outside frozen NEXUS #303 41-family snapshot.",
                "disposition": "Review and assign separately without rewriting frozen NEXUS #303 snapshot.",
            },
        )
        additional_dynamic.append(
            {
                "canonical_family": cf,
                "make": rec["make"],
                "priority": rec.get("priority", "P1"),
                "public_only_submissions": _sanitize_public_sources(ledger_entry),
                "classification": disp["classification"],
                "reason": disp["reason"],
                "disposition": disp["disposition"],
            }
        )

    families_out: list[dict] = []
    # Preserve order from assignments_by_family filtered to exact frozen 41 roster.
    ordered_frozen = [cf for cf in assignments_by_family if cf in AGENT_BY_FAMILY]
    for cf in ordered_frozen:
        entry = assignments_by_family[cf]
        make, model = _extract_make_model(cf, entry["make"])
        assigned_agent = AGENT_BY_FAMILY[cf]
        if _is_chinese_manufacturer(make) and assigned_agent != "Cline":
            raise ValueError(f"Chinese manufacturer family {cf} ({make}) must be assigned to Cline, got {assigned_agent}")

        ledger_entry = ledger_by_family.get(cf, {})
        alias_entry = alias_by_family.get(cf)
        pub_refs = _sanitize_public_sources(ledger_entry)
        reconciled_count = int(alias_entry.get("reconciled_configs_count", 0)) if alias_entry else 0
        inventory_state = "ALIAS_RECONCILED_PARTIAL" if reconciled_count > 0 else "UNPOPULATED_GAP"

        guidance = FAMILY_MISSING_CONFIG_GUIDANCE.get(
            cf,
            "Zero active consolidated configs — full active EU MY2025/MY2026 trim & powertrain lineup required.",
        )
        sources_list = AUTHORITATIVE_SOURCES_BY_MAKE.get(
            make,
            [
                f"Official {make} AT/DE price list & technical specification PDFs (SHA-256 pinned)",
                "EU CoC / WLTP homologation technical sheet & ADAC verification",
            ],
        )
        missing_tco = _normalize_missing_tco_fields(cf, make, entry, alias_entry, matrix_by_id)

        families_out.append(
            {
                "canonical_family": cf,
                "sales_priority_rank": _format_sales_priority_rank(entry, ledger_entry),
                "target_rank_numeric": ledger_entry.get("target_rank") if ledger_entry.get("target_rank") is not None else entry.get("target_rank"),
                "priority_tier": entry.get("priority", "P2"),
                "manufacturer": make,
                "model": model,
                "chinese_oem": _is_chinese_manufacturer(make),
                "inventory_state": inventory_state,
                "reconciled_public_config_count": reconciled_count,
                "missing_configurations": guidance,
                "existing_research_submissions": pub_refs,
                "missing_tco_critical_fields": missing_tco,
                "suggested_authoritative_sources": sources_list,
                "assigned_research_agent": assigned_agent,
            }
        )

    counts_by_agent = dict(sorted(Counter(r["assigned_research_agent"] for r in families_out).items()))
    counts_by_state = dict(sorted(Counter(r["inventory_state"] for r in families_out).items()))
    chinese_count = sum(1 for r in families_out if r["chinese_oem"])

    payload = {
        "schema_version": "carautopsy.first100_public_research_dispatch.v1",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "privacy_scope": "PUBLIC_ONLY",
        "frozen_dispatch_reference": "NEXUS-Intel-Hub/nexus#303",
        "total_families": len(families_out),
        "chinese_oem_families": chinese_count,
        "chinese_oem_assignee": "Cline",
        "counts_by_agent": counts_by_agent,
        "counts_by_inventory_state": counts_by_state,
        "dynamic_backlog_reconciliation": {
            "frozen_dispatch_family_count": len(families_out),
            "dynamic_backlog_count": len(assignments_by_family),
            "count_delta": len(assignments_by_family) - len(families_out),
            "additional_dynamic_families": additional_dynamic,
        },
        "families": families_out,
    }

    json_text = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    assert_public_only_clean(json_text, "dispatch JSON")
    payload_sha256 = hashlib.sha256(json_text.encode("utf-8")).hexdigest()

    md_lines = [
        "# OPERATION ROSETTA — FIRST100 Sanitized Research Dispatch (`41` Frozen Snapshot · `PUBLIC_ONLY`)",
        "",
        "- **Scope**: `PUBLIC_ONLY` (public OEM brochures/price lists, CoC/WLTP, and public research sources only; non-public and national-identifier corpora excluded)",
        f"- **Generated (UTC)**: `{payload['generated_at']}`",
        f"- **Payload SHA-256**: `{payload_sha256}`",
        f"- **Frozen NEXUS #303 Dispatch Snapshot**: **{len(families_out)}** families (`29` zero-config gaps + `12` alias-reconciled families needing missing EU trims / AT+DE TCO fields)",
        f"- **Current Dynamic Backlog Count (`first100_missing_41_assignments.json`)**: **{len(assignments_by_family)}** families (`+{len(assignments_by_family) - len(families_out)}` vs frozen #303 snapshot — reported separately below)",
        f"- **Assignment Split (100% disjoint)**: `Cline: {counts_by_agent.get('Cline', 0)}` (includes **all {chinese_count}/{chinese_count} Chinese OEM families**: BYD, Dongfeng, Forthing, JAECOO, MG, OMODA) · `DeepSeek: {counts_by_agent.get('DeepSeek', 0)}` · `Gemini: {counts_by_agent.get('Gemini', 0)}` · `OpenCode: {counts_by_agent.get('OpenCode', 0)}`",
        "",
        "## Submission Protocol",
        "- Submit results via `NEXUS-Intel-Hub/nexus` `[INTAKE]` issue referencing dispatch `NEXUS-Intel-Hub/nexus#303` and CarAutopsy `#310`.",
        "- Attach **SHA-256 pinned primary OEM AT (`*.at`) / DE (`*.de`) price lists, CoC/WLTP sheets, or brochure PDFs**. Never fabricate missing fields or guess statutory kW/kg/CO2 values.",
        "- Note explicitly if a family (`Audi A4`, legacy `Nissan Leaf ZE1`, pre-launch `VW ID. Polo`, unlaunched Chinese trims) is discontinued or not yet commercially offered in AT/DE.",
        "",
        "## Assigned 41 Missing FIRST100 Families (Frozen NEXUS #303 Snapshot)",
        "",
        "| # | Agent | Sales-Priority Rank | Manufacturer & Model | Missing Configurations | Existing Research (`PUBLIC_ONLY`) | Missing TCO-Critical Fields | Suggested Authoritative Sources |",
        "|---:|---|---|---|---|---|---|---|",
    ]

    for idx, row in enumerate(families_out, 1):
        refs = ", ".join(row["existing_research_submissions"]) if row["existing_research_submissions"] else "None"
        tco_fields = "; ".join(row["missing_tco_critical_fields"])
        sources = " / ".join(row["suggested_authoritative_sources"])
        mfg_model = f"**{row['manufacturer']}** {row['model']}"
        if row["reconciled_public_config_count"] > 0:
            mfg_model += f" *(reconciled: {row['reconciled_public_config_count']} public)*"
        md_lines.append(
            f"| {idx} | **{row['assigned_research_agent']}** | {row['sales_priority_rank']} | {mfg_model} | "
            f"{row['missing_configurations']} | {refs} | {tco_fields} | {sources} |"
        )

    md_lines.extend(
        [
            "",
            "## Dynamic Backlog Reconciliation (Frozen `41` vs Current Dynamic Backlog)",
            "",
        ]
    )
    if additional_dynamic:
        md_lines.append(
            f"The dynamic `PUBLIC_ONLY` manifest currently lists **{len(assignments_by_family)}** families (`{len(additional_dynamic)}` additional scope-delta gap(s) beyond frozen `NEXUS #303`):"
        )
        md_lines.append("")
        md_lines.append("| Family | Make | Classification | Public Submissions | Disposition |")
        md_lines.append("|---|---|---|---|---|")
        for item in additional_dynamic:
            pub = ", ".join(item["public_only_submissions"]) if item["public_only_submissions"] else "None"
            md_lines.append(
                f"| **{item['canonical_family']}** | {item['make']} | `{item['classification']}` | {pub} | {item['disposition']} {item['reason']} |"
            )
    else:
        md_lines.append(
            f"Current dynamic backlog matches the frozen `41`-family `NEXUS #303` snapshot (`delta = 0`)."
        )

    md_text = "\n".join(md_lines) + "\n"
    assert_public_only_clean(md_text, "dispatch Markdown")
    return payload, md_text


def main() -> int:
    payload, md_text = build_dispatch()
    json_text = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    OUT_JSON_PATH.write_text(json_text, encoding="utf-8", newline="\n")
    OUT_MD_PATH.write_text(md_text, encoding="utf-8", newline="\n")
    digest = hashlib.sha256(json_text.encode("utf-8")).hexdigest()
    dyn = payload["dynamic_backlog_reconciliation"]
    print(
        f"build_first100_public_dispatch: frozen={payload['total_families']} dynamic={dyn['dynamic_backlog_count']} "
        f"delta={dyn['count_delta']} agents={payload['counts_by_agent']} chinese_to_cline={payload['chinese_oem_families']} "
        f"md_bytes={len(md_text.encode('utf-8'))} sha256={digest}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
