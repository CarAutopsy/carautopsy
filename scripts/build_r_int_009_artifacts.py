"""Build OPERATION ROSETTA R-INT-009 artifacts from the consolidated inventory.

Produces:
  - data/inventory/first100_missing_41_assignments.{json,md}
  - data/inventory/tco_readiness_matrix.{json,md}
  - data/inventory/ev_tco_scenarios_10.{json,md}
  - data/inventory/rosetta_r_int_009_report.json
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

PUBLIC_SOURCE_ID_RE = re.compile(
    r"^(?:\d+(?::.*)?|NEXUS(?:[\s#-]+\d+).*|R-INT-0(?:08|10|12|13|14|15|16|17).*|ROSETTA-R-INT-\d+.*|R17:.*|CARAUTOPSY-PR32[23].*)$",
    re.I,
)
RESTRICTED_SOURCE_TOKENS = (
    "atlas",
    "candidate",
    "catalog",
    "curated",
    "eurotax",
    "owner_internal",
    "local_only",
    "restricted",
)


def is_public_source_id(source_id: Any) -> bool:
    """Fail-closed allowlist for per-field public-only provenance identifiers."""
    if not isinstance(source_id, str):
        return False
    s = source_id.strip()
    if not s:
        return False
    low = s.lower()
    if any(tok in low for tok in RESTRICTED_SOURCE_TOKENS):
        return False
    if re.search(r"\b316\b", s):
        return False
    return bool(PUBLIC_SOURCE_ID_RE.match(s))


def filter_public_source_ids(source_ids: list[Any] | None) -> list[str]:
    return [str(sid).strip() for sid in (source_ids or []) if is_public_source_id(sid)]


def scenario_field_eligibility(
    cfg: dict[str, Any],
    market: str,
    offer: dict[str, Any] | None = None,
) -> tuple[bool, str]:
    """Verify every field consumed by a TCO scenario is explicitly authorized PUBLIC_ONLY."""
    kinds = {str(k) for k in (cfg.get("source_kinds") or [])}
    if "NEXUS PUBLIC_ONLY" not in kinds:
        return False, "missing_nexus_public_only_kind"
    sp = cfg.get("specs") or {}
    prov = cfg.get("spec_provenance") or {}
    if not offer:
        return False, "missing_offer"
    offer_sids = list(offer.get("source_ids") or ([offer.get("source_id")] if offer.get("source_id") else []))
    if not offer_sids or not all(is_public_source_id(s) for s in offer_sids):
        return False, f"unauthorized_offer_provenance:{offer_sids}"
    cons_field = "measured_consumption_kwh_100km" if sp.get("measured_consumption_kwh_100km") else "wltp_consumption_kwh_100km"
    if not is_public_source_id(prov.get(cons_field)):
        return False, f"unauthorized_consumption_provenance:{cons_field}:{prov.get(cons_field)}"
    if not is_public_source_id(prov.get("gross_vehicle_weight_kg")):
        return False, f"unauthorized_gvw_provenance:{prov.get('gross_vehicle_weight_kg')}"
    if market == "AT":
        if not is_public_source_id(prov.get("at_own_weight_kg")):
            return False, f"unauthorized_at_own_weight_provenance:{prov.get('at_own_weight_kg')}"
        pwr_field = "electric_continuous_power_kw" if sp.get("electric_continuous_power_kw") else "electric_peak_power_kw"
        if not is_public_source_id(prov.get(pwr_field)):
            return False, f"unauthorized_at_power_provenance:{pwr_field}:{prov.get(pwr_field)}"
    if not filter_public_source_ids(cfg.get("provenance")):
        return False, "no_public_provenance_ids"
    return True, "ok"

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
for p in (str(ROOT), str(SCRIPTS)):
    if p not in sys.path:
        sys.path.insert(0, p)

import tco_engine  # noqa: E402

INV_PATH = ROOT / "data/inventory/consolidated_vehicle_inventory.json"
OUT_41_JSON = ROOT / "data/inventory/first100_missing_41_assignments.json"
OUT_41_MD = ROOT / "data/inventory/first100_missing_41_assignments.md"
OUT_TCO_MATRIX_JSON = ROOT / "data/inventory/tco_readiness_matrix.json"
OUT_TCO_MATRIX_MD = ROOT / "data/inventory/tco_readiness_matrix.md"
OUT_SCENARIOS_JSON = ROOT / "data/inventory/ev_tco_scenarios_10.json"
OUT_SCENARIOS_MD = ROOT / "data/inventory/ev_tco_scenarios_10.md"
OUT_REPORT_JSON = ROOT / "data/inventory/rosetta_r_int_009_report.json"

OPENCODE_ALIAS_RECON: dict[str, str] = {
    "BYD Seal U / Seal U DM-i": "byd.seal-u-dm-i (+ boost-comfort-design-awd)",
    "BYD Shark": "byd.shark-dmo",
    "Ford Puma": "ford.puma-gen-e-bx726",
    "Ford Tourneo Courier / E-Tourneo Courier": "ford.e-tourneo-courier-v769-m1-passenger",
    "JAECOO 8": "jaecoo.8-plug-in-hybrid-shs-awd",
    "MG HS": "mg.hs-phev-comfort-luxury",
    "MG ZS": "mg.zs-hybrid-select-comfort-luxury",
    "MG4 EV": "mg.mg4-ev-urban",
    "MGS5 EV": "mg.mgs5-ev",
    "OMODA 5": "omoda.5-hybrid-shs (+ comfort-premium)",
    "OMODA 7": "omoda.7-plug-in-hybrid-shs",
    "OMODA 9": "omoda.9-plug-in-hybrid-shs-awd",
}

CLINE_PRIMARY_TARGETS = frozenset({
    "Hyundai i20",
    "Hyundai i10",
    "BYD Dolphin",
    "BYD Dolphin G DM-i",
    "BYD Seal",
    "BYD Sealion 7",
    "Ford Explorer EV",
    "Kia EV6",
    "Kia Niro",
    "Peugeot 308 / 308 SW / e-308",
    "VW ID. Polo",
    "VW ID.Buzz",
})

DEEPSEEK_EU_LEGACY_TARGETS = frozenset({
    "Audi A4",
    "Ford Focus",
    "Honda CR-V",
    "Honda Civic",
    "Honda HR-V",
    "Honda Jazz",
    "Mazda 3",
    "Mazda CX-5",
    "Mitsubishi ASX",
    "Toyota C-HR",
})

GEMINI_ASIA_EU_TARGETS = frozenset({
    "Dongfeng Mage",
    "Forthing 4er",
    "Forthing 5er",
    "Forthing 7er",
    "Forthing 9er",
    "KGM Actyon",
    "MG3 Hybrid+",
    "Nissan Leaf",
    "Nissan X-Trail",
})

EV_TCO_SCENARIO_TARGETS: list[tuple[str, str, str]] = [
    ("renault.r5.i.techno-150-comfort-range.hatchback.my2026.bev", "AT", "Renault 5 E-Tech Techno (AT)"),
    ("kia.ev3.sv.air-standard-range.suv.my2027.bev", "AT", "Kia EV3 Air Standard Range (AT)"),
    ("volkswagen.id-3.neo-e3.style-79-kwh.hatchback.my2026.bev", "AT", "VW ID.3 Style 79 kWh (AT)"),
    ("renault.scenic.i.iconic-220-long-range.suv.my2026.bev", "AT", "Renault Scenic E-Tech Iconic 220 (AT)"),
    ("skoda.elroq.85.bev", "AT", "Skoda Elroq 85 (AT)"),
    ("tesla.model-y.juniper.long-range-awd.my2025.bev", "AT", "Tesla Model Y Juniper LR AWD (AT)"),
    ("tesla.model-y.juniper.standard-rwd.my2025.bev", "AT", "Tesla Model Y Juniper SR RWD (AT)"),
    ("skoda.elroq.60.bev", "AT", "Skoda Elroq 60 (AT)"),
    ("tesla.model-3.highland.standard-rwd.my2023.bev", "DE", "Tesla Model 3 Highland SR RWD (DE)"),
    ("xpeng.g6.oct-2026-facelift.rwd-long-range.my2026.bev", "DE", "XPeng G6 Oct 2026 Facelift LR RWD (DE)"),
]
PUBLIC_ONLY_FALLBACK_SCENARIO = (
    "tesla.model-y.juniper.long-range-awd.my2025.bev",
    ("xpeng.p7-plus.oct-2026.rwd-long-range.my2026.bev", "DE", "XPeng P7+ Oct 2026 LR RWD (DE)"),
)


def _active_scenario_targets(inv: dict[str, Any]) -> list[tuple[str, str, str]]:
    by_id = {c["config_id"]: c for c in inv.get("configurations", [])}
    lrawd = by_id.get(PUBLIC_ONLY_FALLBACK_SCENARIO[0]) or {}
    if inv.get("nexus_scope") == "PUBLIC_ONLY" or not (lrawd.get("specs") or {}).get("electric_continuous_power_kw"):
        return [
            PUBLIC_ONLY_FALLBACK_SCENARIO[1] if cid == PUBLIC_ONLY_FALLBACK_SCENARIO[0] else (cid, mkt, lbl)
            for cid, mkt, lbl in EV_TCO_SCENARIO_TARGETS
        ]
    return list(EV_TCO_SCENARIO_TARGETS)

EU_MARKETS = frozenset({"AT", "DE", "EU", "NL", "FR", "IT", "ES", "NO", "SE", "CH"})
HISTORICAL_GEN_KEYWORDS = ("pre-highland", "pre-juniper", "original", "facelift-2016", "historical", "2023-2024", "2025 historical")


def classify_inventory_segment(cfg: dict[str, Any]) -> str:
    mk_slug = (cfg.get("make_slug") or "").lower()
    mos = cfg.get("market_observations") or []
    markets = {(m.get("market") or "").upper() for m in mos if m.get("market")}
    gen_low = (cfg.get("generation") or "").lower()
    my = cfg.get("model_year")

    if mk_slug == "exeed" or ("CN" in markets and not (markets & EU_MARKETS) and not (cfg.get("identifiers") or [])):
        return "Non-European research"
    if any(k in gen_low for k in HISTORICAL_GEN_KEYWORDS):
        return "Historical research"
    if isinstance(my, int) and my <= 2024 and not ("highland" in gen_low):
        return "Historical research"
    return "European commercial"


def _pick_eu_offer(cfg: dict[str, Any], country: str) -> dict[str, Any] | None:
    for m in cfg.get("market_observations") or []:
        if (m.get("market") or "").upper() == country and (m.get("currency") or "").upper() == "EUR":
            basis = str(m.get("price_basis") or "").lower()
            if any(tok in basis for tok in ("promo", "aktions", "dealer")):
                continue
            val = m.get("price_value")
            if isinstance(val, (int, float)) and val > 0:
                return m
    return None


def _engine_pt(pt_raw: str | None) -> str | None:
    low = (pt_raw or "").lower()
    if low == "bev":
        return "bev"
    if low == "phev":
        return "phev"
    if low == "hev":
        return "hev"
    if "diesel" in low:
        return "ice_diesel"
    if "petrol" in low or low == "ice":
        return "ice_petrol"
    return None


def build_missing_41_assignments(inv: dict[str, Any]) -> dict[str, Any]:
    gaps = inv.get("family_gaps") or []
    assert 0 <= len(gaps) <= 41, f"Expected 0..41 gaps, found {len(gaps)}"

    assignments: list[dict[str, Any]] = []
    seen: set[str] = set()
    by_assignee: Counter[str] = Counter()

    for g in gaps:
        fam = g["canonical_family"]
        assert fam not in seen, f"Duplicate gap family: {fam}"
        seen.add(fam)
        if fam in OPENCODE_ALIAS_RECON:
            assignee = "OpenCode"
            track = "OC-ALIAS-RECON"
            action = f"Normalize family alias -> {OPENCODE_ALIAS_RECON[fam]} and verify exact trim/code mapping"
            priority = "P1"
        elif fam in CLINE_PRIMARY_TARGETS:
            assignee = "Cline"
            track = "CL-EU-PRIMARY"
            action = "Acquire official AT/DE brochure/price PDF (SHA-256 pinned, primary OEM specs + UVP)"
            priority = "P0" if g.get("target_rank") else "P1"
        elif fam in DEEPSEEK_EU_LEGACY_TARGETS:
            assignee = "DeepSeek"
            track = "DS-EU-LEGACY"
            action = "Extract European WLTP/CO2/displacement/price observations from official AT/DE sources"
            priority = "P2"
        elif fam in GEMINI_ASIA_EU_TARGETS:
            assignee = "Gemini"
            track = "GM-ASIA-EU"
            action = "Verify AT/EU importer status, official retail price, and homologation specs without fabrication"
            priority = "P2"
        else:
            raise AssertionError(f"Unassigned gap family: {fam}")

        by_assignee[assignee] += 1
        assignments.append({
            "canonical_family": fam,
            "make": g["make"],
            "target_rank": g.get("target_rank"),
            "ledger_status": g.get("ledger_status"),
            "source_count": g.get("source_count", 0),
            "assignee": assignee,
            "track": track,
            "priority": priority,
            "action": action,
            "missing_mandatory_fields": g.get("missing_mandatory_fields", []),
        })

    # Preserve the 12 OC-ALIAS-RECON assignments as reconciled once consolidated_vehicle_inventory.py resolves them
    for fam, target_slug in OPENCODE_ALIAS_RECON.items():
        if fam not in seen:
            seen.add(fam)
            by_assignee["OpenCode"] += 1
            assignments.append({
                "canonical_family": fam,
                "make": fam.split()[0],
                "target_rank": None,
                "ledger_status": "reconciled_via_oc_alias_recon",
                "source_count": 1,
                "assignee": "OpenCode",
                "track": "OC-ALIAS-RECON",
                "priority": "P1",
                "action": f"Reconciled alias -> {target_slug}",
                "missing_mandatory_fields": [],
            })

    # Preserve the 10 R-INT-012 (DS-EU-LEGACY) assignments once populated via NEXUS #304-#313
    for fam in sorted(DEEPSEEK_EU_LEGACY_TARGETS):
        if fam not in seen:
            seen.add(fam)
            by_assignee["DeepSeek"] += 1
            assignments.append({
                "canonical_family": fam,
                "make": fam.split()[0],
                "target_rank": None,
                "ledger_status": "reconciled_via_r_int_012",
                "source_count": 1,
                "assignee": "DeepSeek",
                "track": "DS-EU-LEGACY",
                "priority": "P2",
                "action": "Integrated via R-INT-012 (NEXUS #304-#313); remaining statutory TCO fields staged for follow-up",
                "missing_mandatory_fields": [
                    "AT/DE statutory TCO scalars (Eigengewicht, official dated UVP, exact non-range WLTP/CO2/kW)"
                ],
            })

    # Preserve the 4 R-INT-013 assignments once populated via NEXUS #318-#320
    r_int_013_preserved = {
        "VW ID. Polo": ("Cline", "CL-EU-PRIMARY", "Volkswagen"),
        "KGM Actyon": ("Gemini", "GM-ASIA-EU", "KGM"),
        "Nissan Leaf": ("Gemini", "GM-ASIA-EU", "Nissan"),
        "Nissan X-Trail": ("Gemini", "GM-ASIA-EU", "Nissan"),
    }
    for fam, (assignee, track, make_name) in sorted(r_int_013_preserved.items()):
        if fam not in seen:
            seen.add(fam)
            by_assignee[assignee] += 1
            assignments.append({
                "canonical_family": fam,
                "make": make_name,
                "target_rank": None,
                "ledger_status": "reconciled_via_r_int_013",
                "source_count": 3,
                "assignee": assignee,
                "track": track,
                "priority": "P1",
                "action": "Integrated via R-INT-013 (Qwen #320 baseline vs Gemini #319 / DeepSeek #318); conflicts staged for follow-up",
                "missing_mandatory_fields": [
                    "AT statutory Eigengewicht / continuous 30-min power / unresolved UVP conflicts"
                ],
            })

    # Preserve the 6 R-INT-014 mainstream assignments once populated via NEXUS #321-#331
    r_int_014_preserved = {
        "Hyundai i10": ("Cline", "CL-EU-PRIMARY", "Hyundai", 91),
        "Hyundai i20": ("Cline", "CL-EU-PRIMARY", "Hyundai", 18),
        "Kia EV6": ("Cline", "CL-EU-PRIMARY", "Kia", 92),
        "Kia Niro": ("Cline", "CL-EU-PRIMARY", "Kia", 93),
        "Peugeot 308 / 308 SW / e-308": ("Cline", "CL-EU-PRIMARY", "Peugeot", 94),
        "MG3 Hybrid+": ("Gemini", "GM-ASIA-EU", "MG", 95),
    }
    for fam, (assignee, track, make_name, _rank) in sorted(r_int_014_preserved.items()):
        if fam not in seen:
            seen.add(fam)
            by_assignee[assignee] += 1
            assignments.append({
                "canonical_family": fam,
                "make": make_name,
                "target_rank": 18 if fam == "Hyundai i20" else None,
                "ledger_status": "reconciled_via_r_int_014",
                "source_count": 2,
                "assignee": assignee,
                "track": track,
                "priority": "P0" if fam == "Hyundai i20" else "P1",
                "action": "Integrated via R-INT-014 (NEXUS #321-#331); remaining statutory mass/price fields staged for follow-up",
                "missing_mandatory_fields": [
                    "AT statutory Eigengewicht / GVW / verified net NoVA base"
                ],
            })

    # Preserve the 8 populated R-INT-015 Chinese OEM families (BYD 4 + Forthing 4)
    r_int_015_preserved = {
        "BYD Dolphin": ("Cline", "CL-EU-PRIMARY", "BYD"),
        "BYD Dolphin G DM-i": ("Cline", "CL-EU-PRIMARY", "BYD"),
        "BYD Seal": ("Cline", "CL-EU-PRIMARY", "BYD"),
        "BYD Sealion 7": ("Cline", "CL-EU-PRIMARY", "BYD"),
        "Forthing 4er": ("Gemini", "GM-ASIA-EU", "Forthing"),
        "Forthing 5er": ("Gemini", "GM-ASIA-EU", "Forthing"),
        "Forthing 7er": ("Gemini", "GM-ASIA-EU", "Forthing"),
        "Forthing 9er": ("Gemini", "GM-ASIA-EU", "Forthing"),
    }
    for fam, (assignee, track, make_name) in sorted(r_int_015_preserved.items()):
        if fam not in seen:
            seen.add(fam)
            by_assignee[assignee] += 1
            assignments.append({
                "canonical_family": fam,
                "make": make_name,
                "target_rank": None,
                "ledger_status": "reconciled_via_r_int_015",
                "source_count": 2,
                "assignee": assignee,
                "track": track,
                "priority": "P1",
                "action": "Integrated via R-INT-015 (NEXUS #332-#333); promo/mandatory packages & DE IndiMO starting prices preserved separately",
                "missing_mandatory_fields": [
                    "AT/DE statutory Eigengewicht / GVW / exact 30-min power"
                ],
            })

    return {
        "schema_version": 1,
        "generated_at": "2026-12-07",
        "total_missing_families": len(assignments),
        "remaining_open_gaps": len(gaps),
        "non_overlapping_verified": True,
        "counts_by_assignee": dict(sorted(by_assignee.items())),
        "assignments": sorted(assignments, key=lambda r: (r["assignee"], r["target_rank"] or 9999, r["canonical_family"])),
    }


def evaluate_tco_readiness(inv: dict[str, Any]) -> dict[str, Any]:
    by_tier: Counter[str] = Counter()
    by_segment: Counter[str] = Counter()
    by_pt_ready: Counter[str] = Counter()
    scenario_ids = {cid for cid, _, _ in _active_scenario_targets(inv)}
    entries: list[dict[str, Any]] = []

    for cfg in inv.get("configurations", []):
        cid = cfg["config_id"]
        segment = classify_inventory_segment(cfg)
        by_segment[segment] += 1
        sp = cfg.get("specs") or {}
        pt = _engine_pt(cfg.get("powertrain"))
        at_offer = _pick_eu_offer(cfg, "AT")
        de_offer = _pick_eu_offer(cfg, "DE")

        missing_at: list[str] = []
        missing_de: list[str] = []

        if not at_offer:
            missing_at.append("at_eur_price")
        if not de_offer:
            missing_de.append("de_eur_price")

        if pt == "bev":
            has_elec_cons = bool(sp.get("measured_consumption_kwh_100km") or sp.get("wltp_consumption_kwh_100km"))
            if not has_elec_cons:
                missing_at.append("consumption_kwh_100km")
                missing_de.append("consumption_kwh_100km")
            if not sp.get("electric_continuous_power_kw"):
                missing_at.append("electric_continuous_power_kw")
            if not sp.get("at_own_weight_kg"):
                missing_at.append("at_own_weight_kg")
            gvw = sp.get("gross_vehicle_weight_kg")
            if not (isinstance(gvw, (int, float)) and gvw > 0):
                missing_at.append("gross_vehicle_weight_kg")
            if not (isinstance(gvw, (int, float)) and 0 < gvw <= 3500):
                missing_de.append("gross_vehicle_weight_kg")
        elif pt in {"hev", "phev", "ice_petrol", "ice_diesel"}:
            assertions = {str(a.get("field") or "").lower(): a.get("value") for a in (cfg.get("spec_assertions") or [])}
            has_fuel_cons = bool(sp.get("wltp_consumption_l_100km"))
            has_co2 = any(assertions.get(k) is not None for k in ("co2_wltp_gpkm", "wltp_co2_g_km"))
            has_disp = any(isinstance(assertions.get(k), (int, float)) and assertions.get(k) > 0 for k in ("engine_displacement_cm3", "displacement_cc"))
            if not has_fuel_cons:
                missing_at.append("fuel_consumption_l_100km")
                missing_de.append("fuel_consumption_l_100km")
            if not sp.get("combustion_power_kw"):
                missing_at.append("combustion_power_kw")
            if not has_co2:
                missing_at.append("co2_wltp_gpkm")
                missing_de.append("co2_wltp_gpkm")
            if not has_disp:
                missing_de.append("engine_displacement_cm3")
            if not at_offer:
                pass
            elif "at_purchase_price_excl_vat_nova_base" not in missing_at:
                missing_at.append("purchase_price_excl_vat_eur")
        else:
            missing_at.append("supported_powertrain")
            missing_de.append("supported_powertrain")

        at_ready = len(missing_at) == 0 and segment == "European commercial"
        de_ready = len(missing_de) == 0 and segment == "European commercial"

        if segment != "European commercial":
            tier = "NON_EU_OR_HISTORICAL_RESEARCH"
        elif at_ready and de_ready:
            tier = "TCO_READY_AT_AND_DE"
        elif at_ready:
            tier = "TCO_READY_AT"
        elif de_ready:
            tier = "TCO_READY_DE"
        else:
            tier = "PARTIAL_MISSING_STATUTORY_FIELDS"

        by_tier[tier] += 1
        if at_ready or de_ready:
            by_pt_ready[cfg.get("powertrain") or "UNKNOWN"] += 1

        entries.append({
            "config_id": cid,
            "make": cfg["make"],
            "model": cfg["model"],
            "variant": cfg["variant"],
            "powertrain": cfg.get("powertrain"),
            "segment": segment,
            "tier": tier,
            "at_ready": at_ready,
            "de_ready": de_ready,
            "scenario_verified": cid in scenario_ids,
            "missing_at_fields": missing_at,
            "missing_de_fields": missing_de,
        })

    return {
        "schema_version": 1,
        "generated_at": "2026-12-07",
        "total_configurations": len(entries),
        "counts_by_segment": dict(sorted(by_segment.items())),
        "counts_by_tier": dict(sorted(by_tier.items())),
        "tco_ready_by_powertrain": dict(sorted(by_pt_ready.items())),
        "entries": entries,
    }


def run_10_ev_tco_scenarios(inv: dict[str, Any]) -> dict[str, Any]:
    by_id = {c["config_id"]: c for c in inv.get("configurations", [])}
    is_public = inv.get("nexus_scope") == "PUBLIC_ONLY"
    packs = {c: tco_engine.load_country_config(ROOT, c) for c in ("AT", "DE")}
    scenarios: list[dict[str, Any]] = []

    for cid, market, label in _active_scenario_targets(inv):
        cfg = by_id[cid]
        sp = cfg["specs"]
        offer = _pick_eu_offer(cfg, market)
        if not offer:
            raise RuntimeError(f"Missing {market}/EUR offer for scenario {cid}")
        field_ok, _ = scenario_field_eligibility(cfg, market, offer)
        visibility = "PUBLIC_ONLY" if field_ok else "INTERNAL"
        if is_public and visibility != "PUBLIC_ONLY":
            continue

        list_eur = float(offer["price_value"])
        vat_div = 1.20 if market == "AT" else 1.19
        cons_basis = "real_world" if sp.get("measured_consumption_kwh_100km") else "wltp_combined"
        cons_kwh = sp.get("measured_consumption_kwh_100km") or sp.get("wltp_consumption_kwh_100km")
        if not cons_kwh:
            raise RuntimeError(f"Missing EV consumption for scenario {cid}")
        wh_km = round(float(cons_kwh) * 10.0, 2)

        payload: dict[str, Any] = {
            "variant_id": cid,
            "identity": {
                "make": cfg["make"],
                "model": cfg["model"],
                "variant_name": cfg["variant"],
                "powertrain": "bev",
                "vehicle_class": "M1",
            },
            "dimensions": {},
            "performance": {},
            "emissions": {"co2_wltp_gpkm": 0},
            "energy": {"consumption_wh_km": {cons_basis: wh_km}},
            "offers": [{
                "country": market,
                "currency": "EUR",
                "list_price_minor": int(round(list_eur * 100)),
                "purchase_price_excl_vat_eur": round(list_eur / vat_div, 2),
            }],
            "provenance": {"confidence": cfg.get("confidence", "research")},
        }
        if sp.get("at_own_weight_kg"):
            payload["dimensions"]["own_weight_kg"] = float(sp["at_own_weight_kg"])
        if sp.get("gross_vehicle_weight_kg"):
            payload["dimensions"]["max_permissible_mass_kg"] = float(sp["gross_vehicle_weight_kg"])
        if sp.get("electric_continuous_power_kw"):
            payload["performance"]["electric_motor_continuous_power_w"] = float(sp["electric_continuous_power_kw"]) * 1000.0
        elif sp.get("electric_peak_power_kw"):
            payload["performance"]["power_w"] = float(sp["electric_peak_power_kw"]) * 1000.0

        t, d, i = packs[market]
        res = tco_engine.calculate_tco(
            payload, t, d, i,
            allow_draft=True,
            country=market,
            scenario_registration_date="2026-01-15",
        )
        scenarios.append({
            "config_id": cid,
            "label": label,
            "market": market,
            "make": cfg["make"],
            "model": cfg["model"],
            "variant": cfg["variant"],
            "visibility": visibility,
            "consumption_kwh_100km": float(cons_kwh),
            "consumption_basis": cons_basis,
            "list_price_eur": res["list_price_eur"],
            "nova_eur": res["nova_eur"],
            "motor_tax_monthly_eur": res["motor_tax_monthly_eur"],
            "motor_tax_horizon_eur": res["motor_tax_horizon_eur"],
            "energy_5y_eur": res["energy_5y_eur"],
            "maintenance_5y_eur": res["maintenance_5y_eur"],
            "insurance_5y_eur": res["insurance_5y_eur"],
            "tyres_5y_eur": res["tyres_5y_eur"],
            "inspection_5y_eur": res["inspection_5y_eur"],
            "total_5y_eur": res["total_5y_eur"],
            "monthly_eur": res["monthly_eur"],
            "operating_5y_excl_list_eur": round(
                res["nova_eur"] + res["motor_tax_horizon_eur"] + res["energy_5y_eur"] +
                res["maintenance_5y_eur"] + res["insurance_5y_eur"] + res["tyres_5y_eur"] + res["inspection_5y_eur"],
                2,
            ),
            "country_pack": res["country_pack"],
            "country_pack_status": t.get("status"),
            "cost_provenance": res["cost_provenance"],
            "source_ids": (filter_public_source_ids(cfg.get("provenance")) if is_public else (cfg.get("provenance") or []))[:5],
            "note": "Engine calculation uses scenario_registration_date=2026-01-15 under draft statutory pack; depreciation not modeled in v0.5.1 engine total.",
        })

    return {
        "schema_version": 1,
        "generated_at": "2026-12-07",
        "scenarios_count": len(scenarios),
        "markets": dict(Counter(s["market"] for s in scenarios)),
        "visibility_counts": dict(sorted(Counter(s["visibility"] for s in scenarios).items())),
        "scenarios": scenarios,
    }


def write_markdown_outputs(a41: dict[str, Any], mat: dict[str, Any], sc10: dict[str, Any]) -> None:
    lines41 = [
        "# Missing 41 FIRST100 Families — Non-Overlapping Research Assignments (R-INT-009)",
        "",
        f"Total missing families: **{a41['total_missing_families']}** · Assignment split: `{a41['counts_by_assignee']}`",
        "",
        "| # | Assignee | Track | Priority | Canonical Family | Target Rank | Status | Sources | Action |",
        "|---:|---|---|---|---:|---:|---|---:|---|",
    ]
    for idx, r in enumerate(a41["assignments"], 1):
        lines41.append(
            f"| {idx} | {r['assignee']} | `{r['track']}` | {r['priority']} | {r['canonical_family']} | {r['target_rank'] or '—'} | {r['ledger_status']} | {r['source_count']} | {r['action']} |"
        )
    OUT_41_MD.write_text("\n".join(lines41) + "\n", encoding="utf-8")

    lines_mat = [
        "# Configuration-Level TCO Readiness Matrix (R-INT-009)",
        "",
        f"Total configurations evaluated: **{mat['total_configurations']}**",
        f"- **By segment:** `{mat['counts_by_segment']}`",
        f"- **By readiness tier:** `{mat['counts_by_tier']}`",
        f"- **TCO-ready configurations by powertrain:** `{mat['tco_ready_by_powertrain']}`",
        "",
        "## Sample Ready & Blocked Configurations",
        "",
        "| Config ID | Segment | Tier | AT Ready | DE Ready | Missing AT | Missing DE |",
        "|---|---|---|---|---|---|---|",
    ]
    ready_first = sorted(mat["entries"], key=lambda e: (not (e["at_ready"] or e["de_ready"]), not e["scenario_verified"], e["config_id"]))
    for e in ready_first[:40]:
        lines_mat.append(
            f"| `{e['config_id']}` | {e['segment']} | `{e['tier']}` | {e['at_ready']} | {e['de_ready']} | {', '.join(e['missing_at_fields']) or '—'} | {', '.join(e['missing_de_fields']) or '—'} |"
        )
    OUT_TCO_MATRIX_MD.write_text("\n".join(lines_mat) + "\n", encoding="utf-8")

    lines_sc = [
        "# First 10 Evidence-Supported European EV TCO Scenarios (R-INT-009)",
        "",
        "Generated via `scripts/tco_engine.py` (`allow_draft=True`, `scenario_registration_date=2026-01-15`, 5-year horizon / 15,000 km/year). No fabricated values.",
        "",
        "| # | Market | Vehicle | List Price | 5y Tax | 5y Energy | 5y Maint/Ins/Tyres/Insp | 5y Operating + Tax Total | Monthly | Energy Basis | Pack |",
        "|---:|---|---|---:|---:|---:|---:|---:|---:|---|---|",
    ]
    for idx, s in enumerate(sc10["scenarios"], 1):
        other = round(s["maintenance_5y_eur"] + s["insurance_5y_eur"] + s["tyres_5y_eur"] + s["inspection_5y_eur"], 2)
        lines_sc.append(
            f"| {idx} | `{s['market']}` | {s['label']} | €{s['list_price_eur']:,.0f} | €{s['motor_tax_horizon_eur']:,.2f} | €{s['energy_5y_eur']:,.2f} | €{other:,.2f} | €{s['total_5y_eur']:,.2f} | €{s['monthly_eur']:,.2f} | `{s['consumption_basis']}` (`{s['consumption_kwh_100km']}`) | `{s['country_pack']}` |"
        )
    OUT_SCENARIOS_MD.write_text("\n".join(lines_sc) + "\n", encoding="utf-8")


def main() -> None:
    inv = json.loads(INV_PATH.read_text(encoding="utf-8"))
    a41 = build_missing_41_assignments(inv)
    mat = evaluate_tco_readiness(inv)
    sc10 = run_10_ev_tco_scenarios(inv)

    OUT_41_JSON.write_text(json.dumps(a41, indent=2, ensure_ascii=False), encoding="utf-8")
    OUT_TCO_MATRIX_JSON.write_text(json.dumps(mat, indent=2, ensure_ascii=False), encoding="utf-8")
    OUT_SCENARIOS_JSON.write_text(json.dumps(sc10, indent=2, ensure_ascii=False), encoding="utf-8")
    write_markdown_outputs(a41, mat, sc10)

    report = {
        "schema_version": 1,
        "generated_at": "2026-12-07",
        "work_order": "R-INT-009",
        "baseline_commit": "7a746e67be312670282931016958241d2191dfea",
        "nexus_and_pr_intake": {
            "latest_nexus_issue": 301,
            "nexus_299_300_301_status": "DIGESTED_AND_INTEGRATED_IN_R_INT_008",
            "pr_317_europa": {
                "branch": "research/rosetta-europa-bulk",
                "commit": "23972f6",
                "disposition": "DEFERRED_CONNECTIVITY_BLOCKED_NO_ROWS",
                "rows_ingested": 0,
            },
        },
        "missing_41_assignments_summary": a41["counts_by_assignee"],
        "tco_readiness_summary": {
            "total": mat["total_configurations"],
            "counts_by_segment": mat["counts_by_segment"],
            "counts_by_tier": mat["counts_by_tier"],
            "tco_ready_by_powertrain": mat["tco_ready_by_powertrain"],
        },
        "ev_tco_scenarios_10_summary": {
            "count": sc10["scenarios_count"],
            "markets": sc10["markets"],
            "config_ids": [s["config_id"] for s in sc10["scenarios"]],
        },
    }
    OUT_REPORT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(
        f"Built R-INT-009 artifacts: 41_gaps={a41['counts_by_assignee']}, "
        f"segments={mat['counts_by_segment']}, tco_tiers={mat['counts_by_tier']}, "
        f"ev_scenarios={sc10['scenarios_count']} ({sc10['markets']})."
    )


if __name__ == "__main__":
    main()
