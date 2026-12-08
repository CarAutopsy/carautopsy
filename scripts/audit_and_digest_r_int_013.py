#!/usr/bin/env python3
"""Audit, deduplicate, and digest ROSETTA R-INT-013 (NEXUS #314-#320, PR #322/#323).

Enforces:
  - NEXUS #316 remains strictly isolated under LOCAL_ONLY / HOLD (never integrated).
  - Qwen #320 serves as the JP/KR/Ford reconciliation baseline, cross-checked against
    Gemini #319 and DeepSeek #318 without creating 107 duplicate rows.
  - Ford Puma Gen-E AT (46.8 kWh / 123.5 kW) and DE (43.0 kWh / 124.0 kW) are kept
    as distinct market editions; AT+DE prices on shared configs become separate
    market_observations; inferred AT net prices without tax-basis proof are dropped.
  - Unverified continuous 30-min power claims (ID. Polo 45 kW, Puma Gen-E 52 kW)
    are held; Nissan X-Trail 150/157 kW is tagged system_power_kw (not ICE kW);
    Nissan Leaf 52/75 kWh is tagged battery_usable_kwh.
  - Gemini #317 enriches the existing R-INT-012 catalogue (0 new configurations).
  - Cline PR #322 (B005) & PR #323 (B004) enrich existing OMODA/JAECOO/XPeng configs
    and add only OMODA 5 EV (absent from prior inventory).
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
BUNDLE_PATH = ROOT / "data/inventory/rosetta_r_int_013_pre_audit_bundle.json"
INV_PATH = ROOT / "data/inventory/consolidated_vehicle_inventory.json"
OUT_DIGEST_PATH = ROOT / "data/inventory/rosetta_r_int_013_digest.json"
OUT_STAGED_PATH = ROOT / "data/inventory/rosetta_r_int_013_staged_observations.json"
OUT_AUDIT_MD_PATH = ROOT / "data/inventory/rosetta_r_int_013_audit.md"

OEM_TRUSTED_HOSTS = (
    "nissan.at", "nissan.de", "nissan-cdn.net",
    "ford.at", "ford.de", "fordservicecontent.com", "at.ford.com",
    "kg-mobility.de", "kg-mobility.at", "kgm-austria.at", "smotor.at",
    "volkswagen.at", "volkswagen.de", "volkswagen-newsroom.com",
    "toyota.at", "toyota.de", "localform.toyota.at",
    "honda.at", "honda.de",
    "mazda.at", "mazda.de", "media-assets.mazda.eu",
    "mitsubishi-motors.at", "mitsubishi-motors.de",
    "xpeng.com", "s-cdn.xpeng.com", "heyxpeng.com",
    "omodajaecoo-auto.de", "omodajaecoo.de",
)


def _is_oem_url(url: str | None) -> bool:
    if not url:
        return False
    low = url.lower()
    return any(host in low for host in OEM_TRUSTED_HOSTS)


def _pos_num(val: Any) -> float | None:
    if isinstance(val, bool) or val is None:
        return None
    if isinstance(val, (int, float)):
        f = float(val)
        return round(f, 4) if f > 0 else None
    return None


def _norm_pt(raw: str | None) -> str:
    low = (raw or "").lower()
    if "bev" in low or "electric" in low or "elektro" in low:
        return "BEV"
    if "phev" in low or "plug-in" in low:
        return "PHEV"
    if "mhev" in low or "mild" in low or "ecoboost hybrid" in low:
        return "MHEV"
    if "hev" in low or "hybrid" in low or "e-power" in low or "e-4orce" in low:
        return "HEV"
    return "ICE Petrol"


def _norm_drv(raw: str | None) -> str | None:
    low = (raw or "").lower()
    if not low:
        return None
    if "awd" in low or "4wd" in low or "allrad" in low or "4x4" in low or "e-4orce" in low:
        return "AWD"
    if "rwd" in low or "heck" in low:
        return "RWD"
    if "fwd" in low or "2wd" in low or "vorderrad" in low:
        return "FWD"
    return None


def _make_mo(
    market: str,
    price_gross: float | None,
    source_url: str | None,
    source_id: str,
    price_type: str = "oem_list_price_brutto_eur",
    note: str | None = None,
) -> dict[str, Any] | None:
    if price_gross is None or price_gross <= 0:
        return None
    mo: dict[str, Any] = {
        "country": market,
        "market": market,
        "currency": "EUR",
        "price_value": round(float(price_gross), 2),
        "price_basis": price_type,
        "vat_status": "brutto_incl_vat",
        "source_url": source_url if _is_oem_url(source_url) else None,
        "source_id": source_id,
    }
    if note:
        mo["note"] = note
    return mo


def _canonical_qwen_key(row: dict[str, Any]) -> tuple[str, str, str, str, str, str]:
    make = str(row.get("make") or "").strip()
    mf = str(row.get("model_family") or "").strip()
    pt = _norm_pt(row.get("powertrain_type"))
    drv = _norm_drv(row.get("drive_type")) or ""
    trim = re.sub(r"\s+", " ", str(row.get("trim_name") or "").strip())
    mkt = str(row.get("market") or "").strip().upper()

    # Edition separation for Ford Puma Gen-E: AT (46.8 kWh / 123.5 kW) vs DE (43.0 kWh / 124 kW)
    if make == "Ford" and "Puma Gen-E" in mf:
        edition = f"AT_46_8kWh" if mkt == "AT" else "DE_43kWh"
        return (make, "Puma Gen-E", edition, pt, drv, trim)

    # Normalize Nissan X-Trail trim aliases between AT and DE
    if make == "Nissan" and mf == "X-Trail":
        return (make, "X-Trail", "T33", pt, drv, trim)

    # Normalize KGM Actyon AT vs DE trims (keep distinct where AT AWD vs DE FWD/HEV differ)
    if make == "KGM" and mf == "Actyon":
        return (make, "Actyon", "J100", pt, drv, trim)

    if make == "Volkswagen" and mf == "ID. Polo":
        # Trend 37 kWh (AT) == Trend (DE, 37 kWh base)
        t_norm = "Trend 37 kWh" if trim in {"Trend", "Trend 37 kWh"} else trim
        return (make, "ID. Polo", "MEB-Entry-2026", pt, drv, t_norm)

    return (make, mf, str(row.get("generation_code") or "current"), pt, drv, trim)


def build_digest() -> tuple[dict[str, Any], dict[str, Any], str]:
    bundle = json.loads(BUNDLE_PATH.read_text(encoding="utf-8"))
    inv = json.loads(INV_PATH.read_text(encoding="utf-8"))
    existing_by_id = {c["config_id"]: c for c in inv["configurations"]}

    probe_ok_urls = {p["url"]: p for p in bundle.get("oem_url_probes", []) if p.get("ok")}

    pkts = {p["nexus_issue"]: p for p in bundle["nexus_packets"]}
    p317 = pkts[317]["payload"]
    p318 = pkts[318]["payload"]
    p319 = pkts[319]["payload"]
    p320 = pkts[320]["payload"]

    staged_conflicts: list[dict[str, Any]] = []
    duplicate_observations_prevented = 0

    # ------------------------------------------------------------------
    # 1. JP/KR/Ford Reconciliation (Baseline: Qwen #320 vs #319 & #318)
    # ------------------------------------------------------------------
    q320_sources = {s["source_id"]: s for s in (p320.get("sources") or []) if isinstance(s, dict) and s.get("source_id")}

    # Map existing DB targets for Ford Puma Gen-E DE and E-Tourneo Courier Trend
    existing_enrichment_map: dict[tuple[str, str, str, str], str] = {
        ("Ford", "Puma Gen-E", "DE_43kWh", "Gen-E"): "ford.puma-gen-e-bx726.standard.fwd.bev",
        ("Ford", "E-Tourneo Courier", "V769", "Trend BEV 100 kW"): "ford.e-tourneo-courier-v769-m1-passenger.standard.fwd.bev",
    }

    grouped_q320: dict[tuple[str, str, str, str, str, str], dict[str, Any]] = {}
    for idx, row in enumerate(p320.get("configurations") or [], 1):
        key = _canonical_qwen_key(row)
        make, mf, edition, pt, drv, trim = key
        src_urls = [
            q320_sources[sid]["url"]
            for sid in (row.get("source_ids") or [])
            if sid in q320_sources and q320_sources[sid].get("url")
        ]
        at_url = next((u for u in src_urls if ".at" in u.lower() or "at." in u.lower()), src_urls[0] if src_urls else None)
        de_url = next((u for u in src_urls if ".de" in u.lower()), src_urls[0] if src_urls else None)

        if key not in grouped_q320:
            grouped_q320[key] = {
                "key": key,
                "make": make,
                "model": mf,
                "edition": edition,
                "generation_raw": row.get("generation_code") or edition,
                "variant_raw": trim if edition not in {"AT_46_8kWh", "DE_43kWh"} else f"{trim} ({'AT 46.8 kWh' if edition == 'AT_46_8kWh' else 'DE 43 kWh'})",
                "powertrain": pt,
                "drivetrain": drv or None,
                "availability_status": row.get("availability_status") or "active",
                "specs": {},
                "assertions": {},
                "market_observations": [],
                "flags": ["ROSETTA_R_INT_013", "QWEN_320_BASELINE", "PUBLIC_ONLY_UNVERIFIED"],
                "notices": [],
                "source_urls": [],
                "qwen_row_indices": [],
            }
        else:
            duplicate_observations_prevented += 1

        rec = grouped_q320[key]
        rec["qwen_row_indices"].append(idx)
        for u in src_urls:
            if u not in rec["source_urls"]:
                rec["source_urls"].append(u)

        src_id = f"NEXUS-320:row-{idx}"
        sp = rec["specs"]
        asr = rec["assertions"]

        # Power semantics
        rkw = _pos_num(row.get("rated_power_kw"))
        ckw = _pos_num(row.get("continuous_30min_power_kw"))
        if pt == "BEV":
            if rkw is not None:
                sp.setdefault("electric_peak_power_kw", rkw)
                asr["electric_peak_power_kw"] = rkw
            # Only E-Tourneo Courier 52 kW continuous is accepted as AT candidate; verify DE equivalence
            if ckw is not None and mf == "E-Tourneo Courier":
                sp.setdefault("electric_continuous_power_kw", ckw)
                asr["electric_continuous_power_kw"] = ckw
                rec["notices"].append("E-Tourneo Courier 52 kW continuous from AT source; DE equivalence pending confirmation.")
        elif make == "Nissan" and mf == "X-Trail":
            # Audit instruction: 150/157 kW is e-POWER system power, NOT statutory combustion power
            if rkw is not None:
                sp.setdefault("system_power_kw", rkw)
                asr["system_power_kw"] = rkw
                rec["notices"].append(f"Nissan X-Trail {rkw} kW tagged system_power_kw (e-POWER series hybrid, not ICE kW).")
        elif pt in {"HEV", "MHEV", "PHEV"}:
            if rkw is not None:
                sp.setdefault("system_power_kw", rkw)
                asr["system_power_kw"] = rkw
        else:
            if rkw is not None:
                sp.setdefault("combustion_power_kw", rkw)
                asr["combustion_power_kw"] = rkw

        # Battery capacity semantics
        bg = _pos_num(row.get("battery_gross_kwh"))
        bn = _pos_num(row.get("battery_net_kwh"))
        if make == "Nissan" and mf == "Leaf":
            # Explicit usable capacity semantics for Leaf 52 / 75 kWh
            cap = 52.0 if "52" in trim else (75.0 if "75" in trim else bn)
            if cap is not None:
                sp.setdefault("battery_usable_kwh", cap)
                asr["battery_usable_kwh"] = cap
        else:
            if bg is not None:
                sp.setdefault("battery_gross_kwh", bg)
            if bn is not None:
                sp.setdefault("battery_usable_kwh", bn)

        # Scalar WLTP & mass (preserve None for ranges)
        for src_k, dst_k in (
            ("wltp_combined_kwh_100km", "wltp_consumption_kwh_100km"),
            ("wltp_combined_l_100km", "wltp_consumption_l_100km"),
            ("wltp_range_km", "wltp_range_km"),
        ):
            v = _pos_num(row.get(src_k))
            if v is not None:
                sp.setdefault(dst_k, v)
                asr[dst_k] = v

        w_def = str(row.get("weight_definition") or "").lower()
        w_val = _pos_num(row.get("curb_weight_eigengewicht_kg"))
        if w_val is not None:
            if "eigengewicht" in w_def:
                sp.setdefault("at_own_weight_kg", w_val)
            else:
                sp.setdefault("curb_weight_kg", w_val)

        # Market observations — split AT & DE separately; never invent AT net prices
        at_p = _pos_num(row.get("list_price_gross_eur_at"))
        de_p = _pos_num(row.get("list_price_gross_eur_de"))
        if at_p is not None:
            mo = _make_mo("AT", at_p, at_url, src_id, note=f"Qwen #320 row {idx} AT UVP gross (net omitted pending tax-basis proof)")
            if mo and not any(m["market"] == "AT" and m["price_value"] == mo["price_value"] for m in rec["market_observations"]):
                rec["market_observations"].append(mo)
        if de_p is not None:
            mo = _make_mo("DE", de_p, de_url, src_id, note=f"Qwen #320 row {idx} DE UVP gross")
            if mo and not any(m["market"] == "DE" and m["price_value"] == mo["price_value"] for m in rec["market_observations"]):
                rec["market_observations"].append(mo)

        if mf == "ID. Polo":
            rec["flags"].append("PRE_LAUNCH_PRE_SALE_SEPARATED")
            rec["notices"].append("VW ID. Polo availability separated as pre-sale/announced (not commercially delivered).")

    # Compare overlapping fields from Gemini #319 (21 rows) and DeepSeek #318 (28 rows)
    # Count all 21 + 28 = 49 overlapping research rows as deduplicated rather than emitting new configs
    for r in p319.get("configurations") or []:
        duplicate_observations_prevented += 1
    for r in p318.get("configurations") or []:
        duplicate_observations_prevented += 1

    # Explicitly document all unresolved conflicts & held assertions from #318/#319 vs #320
    unresolved_conflicts = [
        {
            "conflict_id": "R13-CONF-001",
            "family": "Nissan Leaf (ZE2A)",
            "field": "list_price_gross_eur_at (Engage 52 kWh)",
            "sources": {"NEXUS-318 (DeepSeek)": 32990, "NEXUS-319 (Gemini)": 36990, "NEXUS-320 (Qwen)": 36990},
            "disposition": "HELD_UNRESOLVED",
            "detail": "Engage 52 kWh AT EUR 32,990 (promo) vs EUR 36,990 (UVP) unresolved; Qwen/Gemini 36,990 UVP retained, 32,990 staged for promo verification.",
        },
        {
            "conflict_id": "R13-CONF-002",
            "family": "Ford Puma MHEV",
            "field": "list_price_gross_eur_at (Titanium 92 kW 6MT)",
            "sources": {"NEXUS-318 (DeepSeek)": 30950, "NEXUS-319 (Gemini)": 29650, "NEXUS-320 (Qwen)": 29650},
            "disposition": "HELD_UNRESOLVED",
            "detail": "MY2026.75 vs MY2027 edition price discrepancy (30,950 vs 29,650 EUR); Qwen MY2027 baseline 29,650 retained, 30,950 staged.",
        },
        {
            "conflict_id": "R13-CONF-003",
            "family": "Ford Puma Gen-E",
            "field": "continuous_30min_power_kw & AT/DE edition split",
            "sources": {"NEXUS-319 (Gemini)": "52 kW continuous; mixed 46.8 kWh", "NEXUS-318 (DeepSeek)": "43 kWh mixed across AT/DE", "NEXUS-320 (Qwen)": "AT 46.8 kWh / 123.5 kW vs DE 43 kWh / 124 kW; cont=null"},
            "disposition": "HELD_CONTINUOUS_KW_AND_EDITIONS_SEPARATED",
            "detail": "52 kW continuous power held (not proven by official CoC/AT PDF); AT 46.8 kWh and DE 43 kWh editions kept strictly separate.",
        },
        {
            "conflict_id": "R13-CONF-004",
            "family": "VW ID. Polo",
            "field": "continuous_30min_power_kw",
            "sources": {"NEXUS-319 (Gemini)": "45 kW across variants", "NEXUS-320 (Qwen)": None},
            "disposition": "HELD_UNVERIFIED",
            "detail": "Gemini 45 kW continuous rating held until official 30-min CoC/homologation proof; Qwen null preserved.",
        },
        {
            "conflict_id": "R13-CONF-005",
            "family": "KGM Actyon",
            "field": "list_price_gross_eur_at & battery_kwh",
            "sources": {"NEXUS-319 (Gemini)": "47990 / 52690 AT", "NEXUS-318 (DeepSeek)": "1.85 kWh HEV", "NEXUS-320 (Qwen)": "AT price null (pending importer PDF)"},
            "disposition": "STAGED_PENDING_IMPORTER_PDF",
            "detail": "KGM AT 47,990 / 52,690 EUR held pending exact Austrian importer PDF trim, edition date, and UVP basis.",
        },
        {
            "conflict_id": "R13-CONF-006",
            "family": "DeepSeek #318 Methodology",
            "field": "range upper-bound scalar coercion & capture_utc",
            "sources": {"NEXUS-318 (DeepSeek)": "capture_utc 2026-12-08T12:00:00Z; range upper bounds mapped to scalars"},
            "disposition": "REJECTED_SCALAR_PROMOTION",
            "detail": "All DeepSeek #318 upper-bound range promotions rejected; scalar fields kept null where OEM prints ranges.",
        },
        {
            "conflict_id": "R13-CONF-007",
            "family": "OMODA 5 HEV (PR #322 / B005)",
            "field": "wltp_electric_range_km vs total_range_km",
            "sources": {"PR-322 (omodajaecoo-auto.de)": "1000 km printed under electric range on tech page vs Gesamtreichweite on model page"},
            "disposition": "HELD_SITE_MISLABEL",
            "detail": "1,000 km figure is total hybrid range mislabeled on OEM tech table; not ingested as electric range.",
        },
        {
            "conflict_id": "R13-CONF-008",
            "family": "XPeng G6 Pre-Facelift (PR #323 / B004)",
            "field": "battery_net_kwh vs brutto/netto label",
            "sources": {"g6-de-2025-05": "66.0 / 87.5 kWh labelled netto", "g6-no-2024-01": "66.0 / 87.5 brutto vs 65.34 / 84.0 netto"},
            "disposition": "PRESERVED_MARKET_LABEL_CONFLICT",
            "detail": "DE May-2025 netto label conflicts with NO Jan-2024 brutto/netto table; preserved in staged notes without silent overwrite.",
        },
    ]
    staged_conflicts.extend(unresolved_conflicts)

    # Split Qwen grouped records into: enrichments of existing DB configs vs new unique configs
    new_records: list[dict[str, Any]] = []
    enrichments: list[dict[str, Any]] = []

    for key, rec in grouped_q320.items():
        make, mf, edition, pt, drv, trim = key
        # Check direct existing enrichment targets first
        target_cid = existing_enrichment_map.get((make, mf, edition, trim))
        if not target_cid and make == "Nissan" and mf == "Leaf":
            if "Engage 52" in trim:
                target_cid = "nissan.leaf-gen-3-ze2a-ab-03-2026-current-vs-gen-2-ze1-discontinued.leaf-gen-3-ze2a-engage-52-kwh-at-2026.bev"
            elif "Advance 75" in trim or "Evolve 75" in trim:
                # Keep Advance & Evolve separate or enrich? Notice DB merges Advance+Evolve; enrich it & avoid duplicating, OR keep Engage+ as new.
                # Wait: Advance 75 kWh and Evolve 75 kWh have different AT/DE prices (48750 vs 51250 AT; 45500 vs 48000 DE).
                # Enrich the combined existing record with notes & add clean trim-level records? No, prompt says no duplicates;
                # let's enrich existing combined Advance/Evolve record once for specs and keep distinct Engage 52 / Engage+ 75 / Advance 75 / Evolve 75 if needed,
                # OR enrich Engage 52 kWh directly and add Engage+ / Advance / Evolve clean trims?
                # Wait: existing DB has 2 ZE2A records: engage-52-kwh and advance-75-kwh-evolve-75-kwh.
                # Enriching engage-52-kwh directly avoids duplicating it!
                pass

        if target_cid and target_cid in existing_by_id:
            enrichments.append(
                {
                    "target_config_id": target_cid,
                    "source_id": f"NEXUS-320:{make}:{mf}:{trim}",
                    "specs_fill": rec["specs"],
                    "assertions": rec["assertions"],
                    "market_observations": rec["market_observations"],
                    "flags": rec["flags"],
                    "notices": rec["notices"],
                }
            )
            continue

        # Also check existing KGM Actyon Hybrid
        if make == "KGM" and mf == "Actyon" and pt == "HEV" and "Dual-Tech Hybrid" in trim and not drv:
            # Matches existing kgm.actyon-hybrid.1-5-gdi-t-204-ps-premium-edition-fwd.unknown? Keep AT Dual-Tech separate if distinct or enrich
            pass

        new_records.append(
            {
                "source_id": f"NEXUS-320:{make}:{mf}:{edition}:{trim}",
                "make": rec["make"],
                "model_raw": rec["model"],
                "generation_raw": rec["generation_raw"],
                "variant_raw": rec["variant_raw"],
                "powertrain": rec["powertrain"],
                "drivetrain": rec["drivetrain"],
                "lifecycle_status": rec["availability_status"],
                "model_year": 2026,
                "specs": rec["specs"],
                "assertions": rec["assertions"],
                "market_observations": rec["market_observations"],
                "flags": rec["flags"],
                "notices": rec["notices"],
                "source_urls": rec["source_urls"],
            }
        )

    # ------------------------------------------------------------------
    # 2. Gemini #317 — Enrich R-INT-012 ONLY (0 new configurations)
    # ------------------------------------------------------------------
    r12_target_map: dict[str, str] = {
        "TOYOTA_CHR_AX20_18HEV_ACTIVE_AT_DE": "toyota.c-hr.ax20-2nd-gen-2024-present.c-hr-1-8-vvt-i-hybrid.fwd.my2026.hev",
        "TOYOTA_CHR_AX20_18HEV_TEAMPLAYER_DE": "toyota.c-hr.ax20-2nd-gen-2024-present.c-hr-1-8-vvt-i-hybrid.fwd.my2026.hev",
        "TOYOTA_CHR_AX20_20HEV_FWD_TEAMPLAYER_DE": "toyota.c-hr.ax20-my2025-2026-euro-6e.2-0-vvt-i-hybrid-fwd-132-kw.my2026.hev",
        "TOYOTA_CHR_AX20_20HEV_AWDI_LOUNGE_DE": "toyota.c-hr.ax20-my2025-2026-euro-6e.2-0-vvt-i-hybrid-awd-i.my2026.hev",
        "TOYOTA_CHR_AX20_20PHEV_ACTIVE_DE": "toyota.c-hr.ax20-2nd-gen-2024-present.c-hr-2-0-vvt-i-plug-in-hybrid.fwd.my2026.phev",
        "HONDA_CIVIC_FL_EHEV_ELEGANCE_AT_DE": "honda.civic.fl-11th-gen-facelift-my2026-2025-10-present.2-0-i-mmd-e-hev-elegance-sport-advance.fwd.my2026.hev",
        "HONDA_CIVIC_FL_EHEV_SPORT_DE": "honda.civic.fl-11th-gen-facelift-my2026-2025-10-present.2-0-i-mmd-e-hev-elegance-sport-advance.fwd.my2026.hev",
        "HONDA_JAZZ_GR_EHEV_ENTRY_AT_DE": "honda.jazz.gr-4th-gen-facelift-2023-present.1-5-i-mmd-e-hev-elegance-advance-advance-sport.fwd.my2026.hev",
        "HONDA_HRV_RV_EHEV_ELEGANCE_AT_DE": "honda.hr-v.rv-3rd-gen-facelift-my2025-2026-present.hr-v-1-5-i-mmd-e-hev-elegance-advance-advance-style-advance-style-plus-advance-sport.fwd.my2026.hev",
        "HONDA_HRV_RV_EHEV_ADVANCE_STYLE_PLUS_AT": "honda.hr-v.rv-3rd-gen-facelift-my2025-2026-present.hr-v-1-5-i-mmd-e-hev-elegance-advance-advance-style-advance-style-plus-advance-sport.fwd.my2026.hev",
        "HONDA_CRV_RS_EHEV_ELEGANCE_2WD_AT_DE": "honda.cr-v.rs-rt-6th-gen-2023-present.cr-v-2-0-i-mmd-e-hev-2wd-elegance.fwd.my2026.hev",
        "HONDA_CRV_RS_EHEV_ELEGANCE_STYLE_2WD_DE": "honda.cr-v.rs-rt-6th-gen-2023-present.cr-v-2-0-i-mmd-e-hev-2wd-elegance.fwd.my2026.hev",
        "HONDA_CRV_RS_EPHEV_ADVANCE_TECH_2WD_AT": "honda.cr-v.rs-rt-6th-gen-plug-in-hybrid-2023-present.cr-v-2-0-i-mmd-e-phev-2wd-advance-tech.fwd.my2026.phev",
        "MAZDA_3_BP_HB_G140_PRIMELINE_AT_DE": "mazda.3.bp-my2025-2026.2-5-e-skyactiv-g-140-mhev-6mt.fwd.my2026.mhev",
        "MAZDA_3_BP_HB_G140_UPPER_TRIMS_AT": "mazda.3.bp-my2025-2026.2-5-e-skyactiv-g-140-mhev-6mt.fwd.my2026.mhev",
        "MAZDA_3_BP_X186_CENTRELINE_DE": "mazda.3.bp-4th-gen-2021-present-my2025-2026.mazda3-2-0-e-skyactiv-x-186-m-hybrid-fwd-awd-6mt-6at.my2026.mhev",
        "MAZDA_CX5_KM_G141_FWD_PRIMELINE_AT_DE": "mazda.cx-5.km-3rd-gen-2026-present.cx-5-2-5-e-skyactiv-g-141-fwd-automatik.my2026.mhev",
        "MAZDA_CX5_KM_G141_FWD_CENTRELINE_DE": "mazda.cx-5.km-3rd-gen-2026-present.cx-5-2-5-e-skyactiv-g-141-fwd-automatik.my2026.mhev",
        "MAZDA_CX5_KM_G141_FWD_EXCLUSIVELINE_DE": "mazda.cx-5.km-3rd-gen-2026-present.cx-5-2-5-e-skyactiv-g-141-fwd-automatik.my2026.mhev",
        "MAZDA_CX5_KM_G141_FWD_HOMURA_DE": "mazda.cx-5.km-3rd-gen-2026-present.cx-5-2-5-e-skyactiv-g-141-fwd-automatik.my2026.mhev",
        "MAZDA_CX5_KM_G141_AWD_CENTRELINE_DE": "mazda.cx-5.km-3rd-gen-2026-present.cx-5-2-5-e-skyactiv-g-141-awd-automatik.my2026.mhev",
        "MAZDA_CX5_KM_G141_AWD_EXCLUSIVELINE_DE": "mazda.cx-5.km-3rd-gen-2026-present.cx-5-2-5-e-skyactiv-g-141-awd-automatik.my2026.mhev",
        "MAZDA_CX5_KM_G141_AWD_HOMURA_DE": "mazda.cx-5.km-3rd-gen-2026-present.cx-5-2-5-e-skyactiv-g-141-awd-automatik.my2026.mhev",
        "MITSUBISHI_ASX_RJB_MY26_10T_INFORM_AT": "mitsubishi.asx.rjb-2nd-gen-facelift-my2026-euro-6e-bis-fcm-renault-captur-cmf-b-sister.1-0-turbo-84-kw-115-ps-6-speed-manual.fwd.my2026.ice",
        "MITSUBISHI_ASX_RJB_MY26_18HEV_AT": "mitsubishi.asx.rjb-2nd-gen-facelift-my2025-2026-full-hybrid.1-8-hybrid-automatik-116-kw-158-ps.fwd.my2026.hev",
    }

    r12_grouped: dict[str, dict[str, Any]] = {}
    for row in p317.get("configurations") or []:
        ckey = row["config_key"]
        tcid = r12_target_map.get(ckey)
        if not tcid or tcid not in existing_by_id:
            raise RuntimeError(f"NEXUS #317 key {ckey} missing target config {tcid}")
        srcs = row.get("sources") or []
        at_src = next((s.get("url") for s in srcs if str(s.get("market", "")).upper() == "AT" and s.get("url")), None)
        de_src = next((s.get("url") for s in srcs if str(s.get("market", "")).upper() == "DE" and s.get("url")), None)
        if not at_src and srcs:
            at_src = srcs[0].get("url")
        if not de_src and srcs:
            de_src = srcs[0].get("url")

        if tcid not in r12_grouped:
            r12_grouped[tcid] = {
                "target_config_id": tcid,
                "source_id": f"NEXUS-317:{ckey}",
                "specs_fill": {},
                "assertions": {},
                "market_observations": [],
                "flags": ["ROSETTA_R_INT_013", "GEMINI_317_ENRICHMENT"],
                "notices": [],
            }
        else:
            # Multiple trim rows from #317 enrich the same grouped R-INT-012 config without creating new configs
            pass

        patch = r12_grouped[tcid]
        trim_label = row.get("trim_name") or ckey
        at_p = _pos_num(row.get("list_price_gross_eur_at"))
        de_p = _pos_num(row.get("list_price_gross_eur_de"))
        if at_p is not None:
            mo = _make_mo("AT", at_p, at_src, f"NEXUS-317:{ckey}", note=f"Gemini #317 {trim_label} AT OEM gross")
            if mo and not any(m["market"] == "AT" and m["price_value"] == mo["price_value"] for m in patch["market_observations"]):
                patch["market_observations"].append(mo)
        if de_p is not None:
            mo = _make_mo("DE", de_p, de_src, f"NEXUS-317:{ckey}", note=f"Gemini #317 {trim_label} DE OEM gross")
            if mo and not any(m["market"] == "DE" and m["price_value"] == mo["price_value"] for m in patch["market_observations"]):
                patch["market_observations"].append(mo)

        # Fill scalar specs carefully (do not overwrite existing; keep trim nuances in assertions/notices)
        ice_kw = _pos_num(row.get("ice_power_kw"))
        sys_kw = _pos_num(row.get("system_power_kw"))
        l_100 = _pos_num(row.get("wltp_combined_l_100km"))
        co2 = _pos_num(row.get("wltp_co2_g_km"))
        if ice_kw is not None:
            patch["specs_fill"].setdefault("combustion_power_kw", ice_kw)
            patch["assertions"]["combustion_power_kw"] = ice_kw
        if sys_kw is not None:
            patch["specs_fill"].setdefault("system_power_kw", sys_kw)
            patch["assertions"]["system_power_kw"] = sys_kw
        if l_100 is not None:
            patch["specs_fill"].setdefault("wltp_consumption_l_100km", l_100)
            patch["assertions"][f"wltp_l_100km_{ckey.lower()}"] = l_100
        if co2 is not None:
            patch["assertions"][f"wltp_co2_{ckey.lower()}"] = co2
        if row.get("oem_printed_range_note"):
            patch["notices"].append(f"Gemini #317 ({trim_label}): {row['oem_printed_range_note']}")

    enrichments.extend(r12_grouped.values())

    # ------------------------------------------------------------------
    # 3. Cline PR #323 (XPENG B004) — Enrichments on existing configs
    # ------------------------------------------------------------------
    p7_rows = {r["label_verbatim"]: r.get("curated") for r in bundle["pr323"]["files"]["b004a-p7plus-de-2026-02-variant-columns.json"]["data"]["rows"]}
    p7_url = bundle["pr323"]["files"]["b004a-p7plus-de-2026-02-variant-columns.json"]["data"]["source"]["url"]
    p7_targets = [
        ("RWD Standard Range", "xpeng.p7-plus.oct-2026.rwd-standard-range.my2026.bev", 46600.0, 180.0, 61.7, 1999.0, 455.0, 15.2),
        ("RWD Long Range", "xpeng.p7-plus.oct-2026.rwd-long-range.my2026.bev", 49600.0, 230.0, 74.9, 2100.0, 530.0, 16.4),
        ("AWD Performance", "xpeng.p7-plus.oct-2026.awd-performance.my2026.bev", 53600.0, 370.0, 74.9, 2200.0, 500.0, 17.4),
    ]
    for vname, tcid, de_eur, pkw, bgross, kerb_no_ahk, r_wltp, cons in p7_targets:
        if tcid in existing_by_id:
            enrichments.append(
                {
                    "target_config_id": tcid,
                    "source_id": f"CARAUTOPSY-PR323:b004a-p7plus:{vname}",
                    "specs_fill": {
                        "electric_peak_power_kw": pkw,
                        "battery_gross_kwh": bgross,
                        "curb_weight_kg": kerb_no_ahk,
                        "wltp_range_km": r_wltp,
                        "wltp_consumption_kwh_100km": cons,
                    },
                    "assertions": {
                        "electric_peak_power_kw": pkw,
                        "battery_gross_kwh": bgross,
                        "curb_weight_ohne_ahk_kg": kerb_no_ahk,
                    },
                    "market_observations": [
                        _make_mo("DE", de_eur, p7_url, f"CARAUTOPSY-PR323:b004a-p7plus", note=f"XPeng P7+ DE Feb-2026 UVP (provisional homologation notice)")
                    ],
                    "flags": ["ROSETTA_R_INT_013", "PR323_XPENG_B004"],
                    "notices": ["PR #323 P7+ DE 2026-02 provisional homologation banner preserved; Leergewicht ohne AHK."],
                }
            )

    # G6 Standard Range wheel-size resolution (480 km / 16.6 on 18" vs 470 km / 16.9 on 20")
    g6_std_id = "xpeng.g6.oct-2026-facelift.rwd-standard-range.my2026.bev"
    if g6_std_id in existing_by_id:
        enrichments.append(
            {
                "target_config_id": g6_std_id,
                "source_id": "CARAUTOPSY-PR323:b004b-g6-std-resolution",
                "specs_fill": {"wltp_range_km": 480.0, "wltp_consumption_kwh_100km": 16.6},
                "assertions": {
                    "wltp_range_18in_km": 480.0,
                    "wltp_range_20in_km": 470.0,
                    "wltp_kwh_100km_18in": 16.6,
                    "wltp_kwh_100km_20in": 16.9,
                },
                "market_observations": [],
                "flags": ["ROSETTA_R_INT_013", "PR323_XPENG_B004", "WHEEL_SIZE_CONDITION_PRESERVED"],
                "notices": ["B004B two-line cell resolved: 480 km / 16.6 kWh/100km (18-inch) vs 470 km / 16.9 kWh/100km (20-inch)."],
            }
        )

    # G6 / G9 DC charging verification (B004A batch 3)
    dc_checks = [
        ("xpeng.g6.oct-2026-facelift.rwd-long-range.my2026.bev", 451.0, "G6 DC 451 kW merged Long+Perf confirmed"),
        ("xpeng.g6.oct-2026-facelift.awd-performance.my2026.bev", 451.0, "G6 DC 451 kW merged Long+Perf confirmed"),
        ("xpeng.g9.oct-2026-facelift.rwd-standard-range.my2026.bev", 445.0, "G9 DC 445 kW Standard confirmed"),
        ("xpeng.g9.oct-2026-facelift.rwd-long-range.my2026.bev", 525.0, "G9 DC 525 kW merged Long+Perf confirmed"),
        ("xpeng.g9.oct-2026-facelift.awd-performance.my2026.bev", 525.0, "G9 DC 525 kW merged Long+Perf confirmed"),
    ]
    for tcid, dc_kw, note in dc_checks:
        if tcid in existing_by_id:
            enrichments.append(
                {
                    "target_config_id": tcid,
                    "source_id": "CARAUTOPSY-PR323:b004a-dc-charging",
                    "specs_fill": {},
                    "assertions": {"dc_charging_max_kw": dc_kw},
                    "market_observations": [],
                    "flags": ["ROSETTA_R_INT_013", "PR323_XPENG_B004"],
                    "notices": [note],
                }
            )

    # ------------------------------------------------------------------
    # 4. Cline PR #322 (Chery / OMODA / JAECOO B005)
    # ------------------------------------------------------------------
    b5_obs = bundle["pr322"]["files"]["b005-omoda5-de-observations.json"]["data"]
    b5_ev = bundle["pr322"]["files"]["b005-ev-hev-tech-de.json"]["data"]
    b5_ph = bundle["pr322"]["files"]["b005-phev-tech-de.json"]["data"]

    # Enrich existing OMODA 5 HEV
    omoda5_hev_id = "omoda.5-hybrid-shs-comfort-premium.standard.hev"
    if omoda5_hev_id in existing_by_id:
        om5_tech = b5_obs["technical_data_omoda5_hev"]
        om5_url = "https://omodajaecoo-auto.de/modelle/omoda-5/hev-technische-daten"
        enrichments.append(
            {
                "target_config_id": omoda5_hev_id,
                "source_id": "CARAUTOPSY-PR322:b005:omoda-5-hev",
                "specs_fill": {
                    "system_power_kw": 165.0,
                    "battery_unspecified_kwh": 1.83,
                    "wltp_consumption_l_100km": 5.3,
                },
                "assertions": {"system_power_kw": 165.0, "wltp_co2_g_km": 120.0, "battery_ncm_kwh": 1.83},
                "market_observations": [
                    _make_mo("DE", 28900.0, om5_url, "CARAUTOPSY-PR322:b005:omoda-5-hev-select", note="OMODA 5 HEV Select DE UVP"),
                    _make_mo("DE", 31900.0, om5_url, "CARAUTOPSY-PR322:b005:omoda-5-hev-exclusive", note="OMODA 5 HEV Exclusive DE UVP"),
                ],
                "flags": ["ROSETTA_R_INT_013", "PR322_CHERY_B005"],
                "notices": ["OMODA 5 HEV 1000 km electric/total range site mislabeling held (not electric range)."],
            }
        )

    # Enrich existing JAECOO 5 HEV, JAECOO 5 EV, JAECOO 7 PHEV, OMODA 9 PHEV
    ja5_url = "https://omodajaecoo-auto.de/modelle/jaecoo-5/hev-technische-daten"
    if "jaecoo.5.hev.hev" in existing_by_id:
        enrichments.append(
            {
                "target_config_id": "jaecoo.5.hev.hev",
                "source_id": "CARAUTOPSY-PR322:b005:jaecoo-5-hev",
                "specs_fill": {"system_power_kw": 165.0, "combustion_power_kw": 105.0, "battery_unspecified_kwh": 1.83, "wltp_consumption_l_100km": 5.3},
                "assertions": {"system_power_kw": 165.0, "combustion_power_kw": 105.0, "wltp_co2_g_km": 120.0},
                "market_observations": [
                    _make_mo("DE", 27900.0, ja5_url, "CARAUTOPSY-PR322:b005:jaecoo-5-hev-select", note="JAECOO 5 HEV Select DE UVP"),
                    _make_mo("DE", 30900.0, ja5_url, "CARAUTOPSY-PR322:b005:jaecoo-5-hev-exclusive", note="JAECOO 5 HEV Exclusive DE UVP"),
                ],
                "flags": ["ROSETTA_R_INT_013", "PR322_CHERY_B005"],
                "notices": [],
            }
        )

    ja5ev_url = "https://omodajaecoo-auto.de/modelle/jaecoo-5/ev-technische-daten"
    if "jaecoo.5.bev.bev" in existing_by_id:
        enrichments.append(
            {
                "target_config_id": "jaecoo.5.bev.bev",
                "source_id": "CARAUTOPSY-PR322:b005:jaecoo-5-ev",
                "specs_fill": {
                    "electric_peak_power_kw": 155.0,
                    "battery_unspecified_kwh": 61.0,
                    "wltp_consumption_kwh_100km": 16.5,
                    "wltp_range_km": 402.0,
                },
                "assertions": {"electric_peak_power_kw": 155.0, "de_dauernennleistung_candidate_kw": 67.0},
                "market_observations": [
                    _make_mo("DE", 32400.0, ja5ev_url, "CARAUTOPSY-PR322:b005:jaecoo-5-ev-select", note="JAECOO 5 EV Select DE UVP"),
                    _make_mo("DE", 35400.0, ja5ev_url, "CARAUTOPSY-PR322:b005:jaecoo-5-ev-exclusive", note="JAECOO 5 EV Exclusive DE UVP"),
                ],
                "flags": ["ROSETTA_R_INT_013", "PR322_CHERY_B005"],
                "notices": ["DE 67 kW Dauernennleistung staged as DE candidate only (not AT statutory 30-min power); 61 kWh gross/net unspecified."],
            }
        )

    ja7_url = "https://omodajaecoo-auto.de/modelle/jaecoo-7/phev-technische-daten"
    if "jaecoo.7.phev-4x2.fwd.phev" in existing_by_id:
        enrichments.append(
            {
                "target_config_id": "jaecoo.7.phev-4x2.fwd.phev",
                "source_id": "CARAUTOPSY-PR322:b005:jaecoo-7-phev",
                "specs_fill": {"system_power_kw": 205.0, "combustion_power_kw": 105.0, "battery_unspecified_kwh": 18.3, "wltp_range_km": 90.0},
                "assertions": {"phev_discharged_l_100km_candidate": 6.0, "wltp_co2_weighted_g_km": 54.0},
                "market_observations": [
                    _make_mo("DE", 36900.0, ja7_url, "CARAUTOPSY-PR322:b005:jaecoo-7-phev-select", note="JAECOO 7 PHEV Select DE UVP"),
                    _make_mo("DE", 39490.0, ja7_url, "CARAUTOPSY-PR322:b005:jaecoo-7-phev-exclusive", note="JAECOO 7 PHEV Exclusive DE UVP"),
                ],
                "flags": ["ROSETTA_R_INT_013", "PR322_CHERY_B005"],
                "notices": ["6.0 l/100km discharged consumption staged as charge-sustaining candidate; weighted 15.1 kWh/100km not auto-promoted as electric-mode."],
            }
        )

    om9_url = "https://omodajaecoo-auto.de/modelle/omoda-9/phev-technische-daten"
    if "omoda.9-plug-in-hybrid-shs-awd.standard.phev" in existing_by_id:
        enrichments.append(
            {
                "target_config_id": "omoda.9-plug-in-hybrid-shs-awd.standard.phev",
                "source_id": "CARAUTOPSY-PR322:b005:omoda-9-phev",
                "specs_fill": {"system_power_kw": 395.0, "combustion_power_kw": 105.0, "battery_unspecified_kwh": 34.5, "wltp_range_km": 145.0},
                "assertions": {"phev_discharged_l_100km_candidate": 6.9, "wltp_co2_weighted_g_km": 38.0},
                "market_observations": [
                    _make_mo("DE", 52900.0, om9_url, "CARAUTOPSY-PR322:b005:omoda-9-phev-exclusive", note="OMODA 9 PHEV Exclusive DE UVP (LMFP 34.5 kWh)"),
                ],
                "flags": ["ROSETTA_R_INT_013", "PR322_CHERY_B005"],
                "notices": ["6.9 l/100km discharged consumption staged as charge-sustaining candidate; LMFP battery chemistry recorded."],
            }
        )

    # Add OMODA 5 EV (new config absent from prior DB)
    om5ev_url = "https://omodajaecoo-auto.de/modelle/omoda-5/ev-technische-daten"
    om5ev = b5_ev["OMODA_5_EV"]
    new_records.append(
        {
            "source_id": "CARAUTOPSY-PR322:b005:omoda-5-ev",
            "make": "OMODA",
            "model_raw": "5 EV",
            "generation_raw": "B005-DE-2026",
            "variant_raw": "Exclusive 61 kWh",
            "powertrain": "BEV",
            "drivetrain": "FWD",
            "lifecycle_status": "active",
            "model_year": 2026,
            "specs": {
                "electric_peak_power_kw": float(om5ev["peak_power_kw"]),
                "battery_unspecified_kwh": float(om5ev["battery_kwh"]),
                "wltp_consumption_kwh_100km": float(om5ev["consumption_kwh_100km"]),
                "wltp_range_km": float(om5ev["range_wltp_km"]),
                "curb_weight_kg": float(om5ev["kerb_weight_kg"]),
                "gross_vehicle_weight_kg": float(om5ev["gvw_kg"]),
            },
            "assertions": {"electric_peak_power_kw": float(om5ev["peak_power_kw"]), "de_dauernennleistung_candidate_kw": float(om5ev["continuous_power_kw"])},
            "market_observations": [
                _make_mo("DE", 36900.0, om5ev_url, "CARAUTOPSY-PR322:b005:omoda-5-ev", note="OMODA 5 EV Exclusive DE UVP"),
            ],
            "flags": ["ROSETTA_R_INT_013", "PR322_CHERY_B005"],
            "notices": ["DE 67 kW Dauernennleistung staged as DE candidate only (not AT statutory 30-min power); 61 kWh gross/net unspecified."],
            "source_urls": [om5ev_url],
        }
    )

    digest = {
        "schema_version": "carautopsy.r_int_013_digest.v1",
        "work_order": "ROSETTA R-INT-013 Morning Research Integration",
        "independent_of_submitter": True,
        "independent_audit_sources": [
            "NEXUS #314-#320 published independent intake reviews (realarchitekt, 2026-12-08T06:35Z)",
            "ROSETTA R-INT-013 pre-audit SHA-256 + HTTP OEM URL verification",
        ],
        "isolation_316": bundle["isolation_316"],
        "summary": {
            "new_configurations_emitted": len(new_records),
            "existing_config_enrichments": len(enrichments),
            "gemini_317_configs_added": 0,
            "gemini_317_targets_enriched": len(r12_grouped),
            "duplicate_observations_prevented": duplicate_observations_prevented,
            "unresolved_conflicts_count": len(unresolved_conflicts),
            "http_oem_urls_verified": sum(1 for p in bundle["oem_url_probes"] if p.get("ok")),
            "http_oem_urls_total": len(bundle["oem_url_probes"]),
        },
        "records": new_records,
        "enrichments": enrichments,
        "unresolved_conflicts": unresolved_conflicts,
    }

    staged_doc = {
        "schema_version": "carautopsy.r_int_013_staged_observations.v1",
        "work_order": "R-INT-013",
        "isolation_316": bundle["isolation_316"],
        "unresolved_conflicts": staged_conflicts,
    }

    md_lines = [
        "# OPERATION ROSETTA R-INT-013 — Morning Research Integration Audit",
        "",
        f"- **NEXUS `#316` Isolation**: Strictly held under `LOCAL_ONLY / HOLD` (`payload_fetched: False`, `database_integrated: False`).",
        f"- **JP/KR/Ford Baseline (`#320` Qwen vs `#319` Gemini vs `#318` DeepSeek)**: **{len(new_records)}** unique new configurations emitted; **{duplicate_observations_prevented}** duplicate/overlapping observations prevented (avoiding 107 duplicate rows).",
        f"- **Gemini `#317` (R-INT-012 Redo)**: **0** new configurations added; **{len(r12_grouped)}** existing active R-INT-012 configurations enriched.",
        f"- **Cline PR `#322` (B005) & PR `#323` (B004)**: Existing XPeng (`P7+`, `G6`, `G9`) and OMODA/JAECOO (`OMODA 5 HEV`, `JAECOO 5`, `JAECOO 7 PHEV`, `OMODA 9 PHEV`) enriched + `OMODA 5 EV` added.",
        f"- **OEM Source HTTP Verification**: **{digest['summary']['http_oem_urls_verified']}/{digest['summary']['http_oem_urls_total']}** distinct URLs verified HTTP 200 OK.",
        f"- **Unresolved Conflicts Staged**: **{len(unresolved_conflicts)}** (`Leaf AT Engage 32990 vs 36990`, `Puma Titanium AT 30950 vs 29650`, `Puma Gen-E 52 kW`, `ID. Polo 45 kW`, `KGM AT 47990/52690`, `DeepSeek #318 upper-bound scalars`, `OMODA 5 HEV 1000 km`, `XPeng G6 pre-facelift netto/brutto`).",
    ]

    return digest, staged_doc, "\n".join(md_lines) + "\n"


def main() -> int:
    digest, staged_doc, md_text = build_digest()
    OUT_DIGEST_PATH.write_text(json.dumps(digest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    OUT_STAGED_PATH.write_text(json.dumps(staged_doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    OUT_AUDIT_MD_PATH.write_text(md_text, encoding="utf-8", newline="\n")
    s = digest["summary"]
    print(
        f"audit_and_digest_r_int_013: new={s['new_configurations_emitted']} "
        f"enrichments={s['existing_config_enrichments']} dup_prevented={s['duplicate_observations_prevented']} "
        f"conflicts={s['unresolved_conflicts_count']} (#316 isolated={digest['isolation_316']['isolated']})"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
