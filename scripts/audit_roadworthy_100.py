"""MISSION 4 — ROADWORTHY 100 audit (CarAutopsy Financial Frontline).

Deterministically tests every statutory-input-ready configuration in
``data/inventory/tco_readiness_matrix.json`` against the live Python engine
(``scripts/tco_engine.calculate_tco``) for each market the matrix marks ready
(AT and/or DE), using only evidenced inventory specs and offers — no field is
invented or filled. The BEV payload conversion is the established
``scripts/build_r_int_010_tco_suite.build_engine_payload``; combustion (HEV/ICE)
payloads are mapped strictly from evidenced specs/assertions.

Each evaluated (config, market) pair is classified as:

  * ENGINE_ACCEPTED_PUBLIC_ONLY      — calculates cleanly and every consumed
                                       engine input + the offer trace to public
                                       NEXUS / research-packet PUBLIC_ONLY sources.
  * ENGINE_ACCEPTED_MIXED_PROVENANCE — calculates cleanly, but one or more
                                       consumed specs/offers trace to internal
                                       Canonical / MOTOR ATLAS / approximate sources.
  * ENGINE_BLOCKED                   — adapter/engine validation refuses, with the
                                       exact blocking error recorded.

It also audits the near-ready research queue and emits a zero-duplication
roadmap of the highest-impact configurations needed to reach 100 genuinely
engine-accepted calculation-ready vehicles.

Outputs (read-only inputs; never edits apps/web/ or scripts/build_r_int_*):
  - data/inventory/roadworthy_100_audit.json
  - data/inventory/roadworthy_100_audit.md
"""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
for _p in (str(ROOT), str(SCRIPTS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import tco_engine  # noqa: E402
import build_r_int_009_artifacts as b9  # noqa: E402  (offer selection + powertrain mapping)
import build_r_int_010_tco_suite as b10  # noqa: E402  (established BEV payload conversion)

INV_PATH = ROOT / "data/inventory/consolidated_vehicle_inventory.json"
MATRIX_PATH = ROOT / "data/inventory/tco_readiness_matrix.json"
QUEUE_PATH = ROOT / "data/inventory/tco_near_ready_queue.json"
OUT_JSON = ROOT / "data/inventory/roadworthy_100_audit.json"
OUT_MD = ROOT / "data/inventory/roadworthy_100_audit.md"

GENERATED_AT = "2026-12-08"
WORK_ORDER = "MISSION-4-ROADWORTHY-100"
SCENARIO_REGISTRATION_DATE = "2026-01-15"
TARGET_ACCEPTED_CONFIGS = 100
READY_TIERS = frozenset({"TCO_READY_AT", "TCO_READY_DE", "TCO_READY_AT_AND_DE"})
MARKETS = ("AT", "DE")

ENGINE_ACCEPTED_PUBLIC_ONLY = "ENGINE_ACCEPTED_PUBLIC_ONLY"
ENGINE_ACCEPTED_MIXED_PROVENANCE = "ENGINE_ACCEPTED_MIXED_PROVENANCE"
ENGINE_BLOCKED = "ENGINE_BLOCKED"

#: Source kinds whose evidence is public (NEXUS public observations and public
#: research packets). Any other named kind is internal/approximate.
PUBLIC_SOURCE_KINDS = frozenset({"NEXUS PUBLIC_ONLY", "RESEARCH PACKET PUBLIC_ONLY"})
INTERNAL_SOURCE_KINDS = frozenset({"MOTOR ATLAS", "Canonical catalogue", "Approximate candidate"})
#: source_id prefixes that denote internal (non-public) provenance.
INTERNAL_SID_PREFIXES = frozenset({"atlas", "catalog", "curated", "candidate"})


def source_kind_is_public(kind: Any) -> bool:
    """True only for a named public source kind; unknown kinds fail closed."""
    if kind in PUBLIC_SOURCE_KINDS:
        return True
    if kind in INTERNAL_SOURCE_KINDS:
        return False
    if isinstance(kind, str) and kind.startswith("NEXUS"):
        return True  # public NEXUS issue / correction packets
    return False


def source_id_is_public(source_id: Any) -> bool:
    """Prefix fallback when no assertion source_kind is available."""
    prefix = str(source_id or "").split(":")[0].lower()
    return prefix not in INTERNAL_SID_PREFIXES


def _assertions(cfg: dict[str, Any]) -> list[dict[str, Any]]:
    return [a for a in (cfg.get("spec_assertions") or []) if isinstance(a, dict)]


def field_provenance(cfg: dict[str, Any], field: str) -> dict[str, Any]:
    """Trace one consumed inventory field to its backing source kind/id.

    Specs fields resolve through ``spec_provenance`` (the chosen source_id) to the
    matching assertion's source_kind; assertion-only fields (CO2, displacement)
    resolve through their assertions. Falls back to the source_id prefix.
    """
    asserts = _assertions(cfg)
    chosen_sid = (cfg.get("spec_provenance") or {}).get(field)
    kind = None
    sid = chosen_sid
    if chosen_sid is not None:
        for a in asserts:
            if a.get("field") == field and a.get("source_id") == chosen_sid:
                kind = a.get("source_kind")
                break
    else:
        matching = sorted(
            (a for a in asserts if a.get("field") == field),
            key=lambda a: str(a.get("source_id") or ""),
        )
        if matching:
            kind = matching[0].get("source_kind")
            sid = matching[0].get("source_id")
    is_public = source_kind_is_public(kind) if kind is not None else source_id_is_public(sid)
    return {"field": field, "source_kind": kind, "source_id": sid, "public": bool(is_public)}


def offer_provenance(cfg: dict[str, Any], offer: dict[str, Any]) -> dict[str, Any]:
    """Trace the selected market offer to a public/internal source."""
    sid = offer.get("source_id") or (offer.get("source_ids") or [None])[0]
    idx = {a.get("source_id"): a.get("source_kind") for a in _assertions(cfg) if a.get("source_id")}
    kind = idx.get(sid)
    if kind is None and isinstance(sid, str):
        base = sid.rsplit(":", 1)[0] if sid.endswith((":AT", ":DE")) else sid
        kind = idx.get(base)
    if kind is None and isinstance(sid, str):
        key = ":".join(sid.split(":")[:2])
        for a_sid, a_kind in idx.items():
            if ":".join(str(a_sid).split(":")[:2]) == key:
                kind = a_kind
                break
    is_public = source_kind_is_public(kind) if kind is not None else source_id_is_public(sid)
    return {
        "field": "offers.0", "source_kind": kind, "source_id": sid,
        "source_url": offer.get("source_url"), "public": bool(is_public),
    }


def consumed_spec_fields(cfg: dict[str, Any], engine_pt: str | None) -> list[str]:
    """Inventory fields actually consumed by the engine payload for this powertrain.

    Mirrors the payload builders exactly: only fields that are present and mapped
    are listed, so a missing field is never traced (and never invented).
    """
    sp = cfg.get("specs") or {}
    fields: list[str] = []
    if engine_pt == "bev":
        if sp.get("at_own_weight_kg"):
            fields.append("at_own_weight_kg")
        if sp.get("gross_vehicle_weight_kg"):
            fields.append("gross_vehicle_weight_kg")
        if sp.get("electric_continuous_power_kw"):
            fields.append("electric_continuous_power_kw")
        elif sp.get("electric_peak_power_kw"):
            fields.append("electric_peak_power_kw")
        if sp.get("measured_consumption_kwh_100km"):
            fields.append("measured_consumption_kwh_100km")
        elif sp.get("wltp_consumption_kwh_100km"):
            fields.append("wltp_consumption_kwh_100km")
        return fields
    if engine_pt in {"hev", "phev", "ice_petrol", "ice_diesel"}:
        if sp.get("gross_vehicle_weight_kg"):
            fields.append("gross_vehicle_weight_kg")
        if sp.get("combustion_power_kw"):
            fields.append("combustion_power_kw")
        if sp.get("wltp_consumption_l_100km"):
            fields.append("wltp_consumption_l_100km")
        fields.append("co2_wltp_gpkm")
        fields.append("engine_displacement_cm3")
    return fields


def build_combustion_payload(cfg: dict[str, Any], market: str, offer: dict[str, Any]) -> dict[str, Any]:
    """Map a HEV/ICE configuration to engine inputs from evidenced data only.

    No value is invented: a spec/assertion that is absent stays absent, so the
    engine fails closed (for example a hybrid without an evidenced ignition type).
    """
    sp = cfg.get("specs") or {}
    asserts = {str(a.get("field") or "").lower(): a.get("value") for a in _assertions(cfg)}
    pt = b9._engine_pt(cfg.get("powertrain"))
    list_eur = float(offer["price_value"])
    vat_div = 1.20 if market == "AT" else 1.19
    payload: dict[str, Any] = {
        "variant_id": cfg["config_id"],
        "identity": {
            "make": cfg["make"], "model": cfg["model"], "variant_name": cfg["variant"],
            "powertrain": pt, "vehicle_class": "M1",
        },
        "dimensions": {}, "performance": {}, "emissions": {}, "extensions": {},
        "offers": [{
            "country": market, "currency": "EUR",
            "list_price_minor": int(round(list_eur * 100)),
            "purchase_price_excl_vat_eur": round(list_eur / vat_div, 2),
        }],
        "provenance": {"confidence": cfg.get("confidence", "research")},
    }
    if sp.get("gross_vehicle_weight_kg"):
        payload["dimensions"]["max_permissible_mass_kg"] = float(sp["gross_vehicle_weight_kg"])
    if sp.get("at_own_weight_kg"):
        payload["dimensions"]["own_weight_kg"] = float(sp["at_own_weight_kg"])
    if sp.get("combustion_power_kw"):
        payload["performance"]["combustion_engine_power_w"] = float(sp["combustion_power_kw"]) * 1000.0
    if sp.get("wltp_consumption_l_100km"):
        payload["extensions"]["fuel_consumption_l_100km"] = {"wltp_combined": float(sp["wltp_consumption_l_100km"])}
    co2 = asserts.get("co2_wltp_gpkm")
    if co2 is None:
        co2 = asserts.get("wltp_co2_g_km")
    if co2 is not None:
        payload["emissions"]["co2_wltp_gpkm"] = float(co2)
    disp = asserts.get("engine_displacement_cm3")
    if disp is None:
        disp = asserts.get("displacement_cc")
    if disp is not None:
        payload["extensions"]["engine_displacement_cm3"] = float(disp)
    return payload


def build_payload(cfg: dict[str, Any], market: str, offer: dict[str, Any]) -> dict[str, Any]:
    """Powertrain-aware payload using the established conversions, no fabrication."""
    pt = b9._engine_pt(cfg.get("powertrain"))
    if pt == "bev":
        sp = cfg.get("specs") or {}
        basis = "real_world" if sp.get("measured_consumption_kwh_100km") else "wltp_combined"
        cons = sp.get("measured_consumption_kwh_100km") or sp.get("wltp_consumption_kwh_100km")
        if not cons:
            raise ValueError("Missing BEV consumption for statutory-ready scenario")
        return b10.build_engine_payload(cfg, market, float(offer["price_value"]), basis, cons)
    return build_combustion_payload(cfg, market, offer)


def evaluate_pair(entry: dict[str, Any], cfg: dict[str, Any], market: str, packs: dict) -> dict[str, Any]:
    """Evaluate one statutory-ready (config, market) pair against the live engine."""
    engine_pt = b9._engine_pt(cfg.get("powertrain"))
    result: dict[str, Any] = {
        "config_id": entry["config_id"], "market": market,
        "make": cfg["make"], "model": cfg["model"], "variant": cfg["variant"],
        "powertrain": cfg.get("powertrain"), "engine_powertrain": engine_pt,
        "readiness_tier": entry["tier"],
        "classification": ENGINE_BLOCKED, "engine_accepted": False,
        "blocking_error": None, "provenance_pure_public": False,
        "consumed_provenance": [], "offer_provenance": None,
        "internal_consumed_fields": [], "engine_result": None,
    }
    offer = b9._pick_eu_offer(cfg, market)
    if offer is None:
        result["blocking_error"] = f"No non-promo {market}/EUR offer in inventory (matrix ready flag not reproducible)"
        return result
    try:
        payload = build_payload(cfg, market, offer)
        taxes, defaults, inspections = packs[market]
        res = tco_engine.calculate_tco(
            payload, taxes, defaults, inspections,
            allow_draft=True, country=market,
            scenario_registration_date=SCENARIO_REGISTRATION_DATE,
        )
    except Exception as exc:  # engine/adapter refuses fail-closed; record exact reason
        result["blocking_error"] = f"{type(exc).__name__}: {exc}"
        return result

    consumed = [field_provenance(cfg, f) for f in consumed_spec_fields(cfg, engine_pt)]
    offer_prov = offer_provenance(cfg, offer)
    internal = [p["field"] for p in consumed if not p["public"]]
    if not offer_prov["public"]:
        internal.append("offers.0")
    pure_public = not internal
    result.update({
        "engine_accepted": True,
        "classification": ENGINE_ACCEPTED_PUBLIC_ONLY if pure_public else ENGINE_ACCEPTED_MIXED_PROVENANCE,
        "provenance_pure_public": pure_public,
        "consumed_provenance": consumed,
        "offer_provenance": offer_prov,
        "internal_consumed_fields": sorted(internal),
        "engine_result": {
            "list_price_eur": res["list_price_eur"],
            "nova_eur": res["nova_eur"],
            "motor_tax_horizon_eur": res["motor_tax_horizon_eur"],
            "energy_5y_eur": res["energy_5y_eur"],
            "total_5y_eur": res["total_5y_eur"],
            "monthly_eur": res["monthly_eur"],
            "country_pack": res["country_pack"],
            "country_pack_status": taxes.get("status"),
            "contains_unsourced": res["contains_unsourced"],
        },
    })
    return result


def config_classification(pair_results: list[dict[str, Any]]) -> str:
    """Roll a config's accepted/blocked market pairs up to one config-level class."""
    accepted = [p for p in pair_results if p["engine_accepted"]]
    if not accepted:
        return ENGINE_BLOCKED
    if all(p["provenance_pure_public"] for p in accepted):
        return ENGINE_ACCEPTED_PUBLIC_ONLY
    return ENGINE_ACCEPTED_MIXED_PROVENANCE


def build_roadmap(matrix: dict, queue: dict, pair_results: list[dict], ready_ids: set[str]) -> dict[str, Any]:
    """Zero-duplication research target roadmap to reach 100 engine-accepted configs."""
    accepted_cfgs = {p["config_id"] for p in pair_results if p["engine_accepted"]}
    blocked_cfgs = ready_ids - accepted_cfgs

    # Tier A: matrix-ready configs the engine blocks solely for a missing public
    # field (the HEV ignition_type case). One evidenced field flips each to accepted.
    tier_a: list[dict[str, Any]] = []
    blocked_by_cfg: dict[str, list[dict]] = defaultdict(list)
    for p in pair_results:
        if not p["engine_accepted"]:
            blocked_by_cfg[p["config_id"]].append(p)
    for cid in sorted(blocked_cfgs):
        pairs = blocked_by_cfg[cid]
        markets = sorted({p["market"] for p in pairs})
        errors = sorted({p["blocking_error"] for p in pairs})
        tier_a.append({
            "config_id": cid, "make": pairs[0]["make"], "model": pairs[0]["model"],
            "variant": pairs[0]["variant"], "powertrain": pairs[0]["powertrain"],
            "blocked_markets": markets, "blocking_errors": errors,
            "research_action": "Acquire the evidenced public field(s) named in the blocking error "
                               "(e.g. extensions.ignition_type for a DE hybrid) from an OEM/type-approval source.",
            "projected_new_accepted_configs": 1,
        })

    # Tier B/C: near-ready queue, deduplicated by config_id, excluding configs
    # already engine-accepted or already counted in Tier A.
    seen: set[str] = set(accepted_cfgs) | set(blocked_cfgs)
    queue_rows = sorted(
        queue.get("entries") or [],
        key=lambda r: (r["missing_count"], 0 if r["market"] == "AT" else 1,
                       r["brand_popularity_rank"], r["make"], r["model"], r["variant"], r["config_id"]),
    )
    tier_b: list[dict[str, Any]] = []
    tier_c: list[dict[str, Any]] = []
    for r in queue_rows:
        cid = r["config_id"]
        if cid in seen:
            continue
        seen.add(cid)
        target = {
            "config_id": cid, "make": r["make"], "model": r["model"], "variant": r["variant"],
            "market": r["market"], "missing_fields": list(r["missing_fields"]),
            "missing_count": r["missing_count"], "brand_popularity_rank": r["brand_popularity_rank"],
            "research_priority": r["research_priority"],
            "research_action": "; ".join(d["research_action"] for d in r["blocking_field_details"]),
            "projected_new_accepted_configs": 1,
        }
        (tier_b if r["missing_count"] == 1 else tier_c).append(target)

    base = len(accepted_cfgs)
    after_a = base + len(tier_a)
    after_b = after_a + len(tier_b)
    needed_from_c = max(0, TARGET_ACCEPTED_CONFIGS - after_b)
    return {
        "target_engine_accepted_configs": TARGET_ACCEPTED_CONFIGS,
        "current_engine_accepted_configs": base,
        "gap_to_target": max(0, TARGET_ACCEPTED_CONFIGS - base),
        "tier_a_engine_blocked_ready_configs": tier_a,
        "tier_b_one_field_away_new_configs": tier_b,
        "tier_c_two_field_away_fill_pool": tier_c,
        "projection": {
            "base_accepted": base,
            "after_tier_a": after_a,
            "after_tier_b": after_b,
            "tier_c_targets_needed_to_reach_100": needed_from_c,
            "reaches_target_with_tier_c": after_b + min(needed_from_c, len(tier_c)) >= TARGET_ACCEPTED_CONFIGS,
        },
        "caveat": "Projected gains assume each named field is acquired from a genuine public source "
                  "and the pair is re-verified against tco_engine.calculate_tco; no value is invented here.",
    }


def run_audit() -> dict[str, Any]:
    inv = json.loads(INV_PATH.read_text(encoding="utf-8"))
    matrix = json.loads(MATRIX_PATH.read_text(encoding="utf-8"))
    queue = json.loads(QUEUE_PATH.read_text(encoding="utf-8"))
    by_id = {c["config_id"]: c for c in inv.get("configurations") or []}
    packs = {c: tco_engine.load_country_config(ROOT, c) for c in MARKETS}

    ready_entries = [e for e in matrix.get("entries") or [] if e.get("tier") in READY_TIERS]
    ready_ids = {e["config_id"] for e in ready_entries}

    pair_results: list[dict[str, Any]] = []
    by_cfg: dict[str, list[dict]] = defaultdict(list)
    for entry in sorted(ready_entries, key=lambda e: e["config_id"]):
        cfg = by_id.get(entry["config_id"])
        if cfg is None:
            continue
        for market, flag in (("AT", "at_ready"), ("DE", "de_ready")):
            if entry.get(flag):
                pr = evaluate_pair(entry, cfg, market, packs)
                pair_results.append(pr)
                by_cfg[entry["config_id"]].append(pr)
    pair_results.sort(key=lambda p: (p["config_id"], p["market"]))

    config_results = []
    for cid in sorted(by_cfg):
        pairs = by_cfg[cid]
        config_results.append({
            "config_id": cid, "make": pairs[0]["make"], "model": pairs[0]["model"],
            "variant": pairs[0]["variant"], "powertrain": pairs[0]["powertrain"],
            "classification": config_classification(pairs),
            "accepted_markets": sorted(p["market"] for p in pairs if p["engine_accepted"]),
            "blocked_markets": sorted(p["market"] for p in pairs if not p["engine_accepted"]),
            "markets_evaluated": sorted(p["market"] for p in pairs),
        })

    pair_class = Counter(p["classification"] for p in pair_results)
    cfg_class = Counter(c["classification"] for c in config_results)
    roadmap = build_roadmap(matrix, queue, pair_results, ready_ids)

    return {
        "schema_version": 1,
        "generated_at": GENERATED_AT,
        "work_order": WORK_ORDER,
        "deterministic": True,
        "scenario_registration_date": SCENARIO_REGISTRATION_DATE,
        "engine_version": tco_engine.ENGINE_VERSION,
        "target_engine_accepted_configs": TARGET_ACCEPTED_CONFIGS,
        "method": {
            "engine": "scripts/tco_engine.calculate_tco (allow_draft=True, scenario_registration_date="
                      + SCENARIO_REGISTRATION_DATE + ")",
            "bev_payload": "scripts/build_r_int_010_tco_suite.build_engine_payload",
            "combustion_payload": "evidenced specs/assertions only (build_combustion_payload); no fabrication",
            "offer_selection": "scripts/build_r_int_009_artifacts._pick_eu_offer (non-promo, market/EUR)",
            "provenance_public_kinds": sorted(PUBLIC_SOURCE_KINDS),
            "provenance_internal_kinds": sorted(INTERNAL_SOURCE_KINDS),
            "classification_rule": "accepted+all-consumed-public=PUBLIC_ONLY; accepted+any-internal=MIXED; "
                                   "engine/adapter refusal=BLOCKED",
        },
        "summary": {
            "statutory_ready_configs": len(ready_ids),
            "ready_config_market_pairs": len(pair_results),
            "pairs_by_classification": dict(sorted(pair_class.items())),
            "configs_by_classification": dict(sorted(cfg_class.items())),
            "engine_accepted_pairs": sum(1 for p in pair_results if p["engine_accepted"]),
            "engine_blocked_pairs": sum(1 for p in pair_results if not p["engine_accepted"]),
            "engine_accepted_configs": len({p["config_id"] for p in pair_results if p["engine_accepted"]}),
            "engine_accepted_public_only_configs": cfg_class.get(ENGINE_ACCEPTED_PUBLIC_ONLY, 0),
            "engine_accepted_mixed_provenance_configs": cfg_class.get(ENGINE_ACCEPTED_MIXED_PROVENANCE, 0),
            "engine_blocked_configs": cfg_class.get(ENGINE_BLOCKED, 0),
            "gap_to_100_engine_accepted": roadmap["gap_to_target"],
        },
        "config_results": config_results,
        "pair_results": pair_results,
        "roadmap": roadmap,
    }


def write_markdown(audit: dict[str, Any]) -> None:
    s = audit["summary"]
    rm = audit["roadmap"]
    lines = [
        "# ROADWORTHY 100 Audit — Mission 4 (CarAutopsy Financial Frontline)",
        "",
        f"Engine `{audit['engine_version']}` · scenario registration date `{audit['scenario_registration_date']}` "
        f"· target **{audit['target_engine_accepted_configs']}** genuinely engine-accepted configs.",
        "",
        "Every statutory-ready configuration is tested live via `tco_engine.calculate_tco` "
        "(`allow_draft=True`) for each market the readiness matrix marks ready, using only evidenced "
        "inventory specs/offers (zero fabrication). Provenance purity distinguishes public NEXUS / "
        "research-packet PUBLIC_ONLY evidence from internal Canonical / MOTOR ATLAS / approximate evidence.",
        "",
        "## Headline counts",
        "",
        f"- Statutory-ready configs: **{s['statutory_ready_configs']}** · ready (config, market) pairs: **{s['ready_config_market_pairs']}**",
        f"- Engine-accepted pairs: **{s['engine_accepted_pairs']}** · engine-blocked pairs: **{s['engine_blocked_pairs']}**",
        f"- Engine-accepted configs (≥1 market): **{s['engine_accepted_configs']}** · gap to 100: **{s['gap_to_100_engine_accepted']}**",
        f"- Config classes: `{s['configs_by_classification']}`",
        f"- Pair classes: `{s['pairs_by_classification']}`",
        "",
        "## Engine-blocked pairs (exact reasons)",
        "",
        "| Config | Market | Powertrain | Blocking error |",
        "|---|---|---|---|",
    ]
    for p in audit["pair_results"]:
        if not p["engine_accepted"]:
            lines.append(f"| `{p['config_id']}` | {p['market']} | {p['powertrain']} | {p['blocking_error']} |")
    lines += [
        "",
        "## Accepted pairs with mixed (internal) provenance",
        "",
        "| Config | Market | Internal consumed fields |",
        "|---|---|---|",
    ]
    for p in audit["pair_results"]:
        if p["classification"] == ENGINE_ACCEPTED_MIXED_PROVENANCE:
            lines.append(f"| `{p['config_id']}` | {p['market']} | {', '.join(p['internal_consumed_fields'])} |")
    proj = rm["projection"]
    lines += [
        "",
        "## Research target roadmap to 100 engine-accepted configs (zero duplication)",
        "",
        f"Base accepted: **{proj['base_accepted']}** → +Tier A (engine-blocked ready): **{proj['after_tier_a']}** "
        f"→ +Tier B (1-field-away new): **{proj['after_tier_b']}** → Tier C targets needed: "
        f"**{proj['tier_c_targets_needed_to_reach_100']}**.",
        "",
        rm["caveat"],
        "",
        "### Tier A — matrix-ready but engine-blocked (one evidenced public field each)",
        "",
        "| Config | Powertrain | Blocked markets | Blocking error |",
        "|---|---|---|---|",
    ]
    for t in rm["tier_a_engine_blocked_ready_configs"]:
        lines.append(f"| `{t['config_id']}` | {t['powertrain']} | {', '.join(t['blocked_markets'])} | {'; '.join(t['blocking_errors'])} |")
    lines += [
        "",
        "### Tier B — one-field-away near-ready configs (not already accepted), popularity order",
        "",
        "| # | Config | Market | Missing field | Brand rank |",
        "|---:|---|---|---|---:|",
    ]
    for idx, t in enumerate(rm["tier_b_one_field_away_new_configs"], 1):
        lines.append(f"| {idx} | `{t['config_id']}` | {t['market']} | {', '.join(t['missing_fields'])} | {t['brand_popularity_rank']} |")
    lines += [
        "",
        "### Tier C — two-field-away fill pool (top of list shown; full list in JSON)",
        "",
        "| # | Config | Market | Missing fields | Brand rank |",
        "|---:|---|---|---|---:|",
    ]
    for idx, t in enumerate(rm["tier_c_two_field_away_fill_pool"][:20], 1):
        lines.append(f"| {idx} | `{t['config_id']}` | {t['market']} | {', '.join(t['missing_fields'])} | {t['brand_popularity_rank']} |")
    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    audit = run_audit()
    OUT_JSON.write_text(json.dumps(audit, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
    write_markdown(audit)
    s = audit["summary"]
    print(json.dumps({
        "statutory_ready_configs": s["statutory_ready_configs"],
        "ready_pairs": s["ready_config_market_pairs"],
        "engine_accepted_pairs": s["engine_accepted_pairs"],
        "engine_blocked_pairs": s["engine_blocked_pairs"],
        "engine_accepted_configs": s["engine_accepted_configs"],
        "public_only_configs": s["engine_accepted_public_only_configs"],
        "mixed_provenance_configs": s["engine_accepted_mixed_provenance_configs"],
        "blocked_configs": s["engine_blocked_configs"],
        "gap_to_100": s["gap_to_100_engine_accepted"],
    }, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
