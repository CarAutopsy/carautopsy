"""Build OPERATION ROSETTA R-INT-010 Wave 2 artifacts from the readiness matrix.

Reads ``data/inventory/consolidated_vehicle_inventory.json`` and
``data/inventory/tco_readiness_matrix.json`` (zero fabrication: only evidenced
inventory specs, offers and matrix readiness flags are used) and produces:

  - data/inventory/ev_tco_scenarios_expanded.{json,md}
      Up to 20 distinct European-commercial BEV (config_id, market) pairs that
      are genuinely TCO_READY_AT / TCO_READY_DE / TCO_READY_AT_AND_DE, each
      computed live via ``scripts/tco_engine.calculate_tco`` with
      ``allow_draft=True`` and ``scenario_registration_date=2026-01-15``.
  - data/inventory/tco_near_ready_queue.{json,md}
      Prioritized "1-Field-Away from TCO Ready" research queue of European
      commercial BEVs, derived strictly from the matrix's per-market missing
      statutory fields.
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
for p in (str(ROOT), str(SCRIPTS)):
    if p not in sys.path:
        sys.path.insert(0, p)

import tco_engine  # noqa: E402
from build_r_int_009_artifacts import _pick_eu_offer as pick_eu_offer  # noqa: E402

INV_PATH = ROOT / "data/inventory/consolidated_vehicle_inventory.json"
MATRIX_PATH = ROOT / "data/inventory/tco_readiness_matrix.json"
OUT_SCENARIOS_JSON = ROOT / "data/inventory/ev_tco_scenarios_expanded.json"
OUT_SCENARIOS_MD = ROOT / "data/inventory/ev_tco_scenarios_expanded.md"
OUT_QUEUE_JSON = ROOT / "data/inventory/tco_near_ready_queue.json"
OUT_QUEUE_MD = ROOT / "data/inventory/tco_near_ready_queue.md"

GENERATED_AT = "2026-12-07"
WORK_ORDER = "R-INT-010"
SCENARIO_REGISTRATION_DATE = "2026-01-15"
MAX_SCENARIOS = 20
READY_TIERS = frozenset({"TCO_READY_AT", "TCO_READY_DE", "TCO_READY_AT_AND_DE"})
TOTAL_5Y_LABEL = f"5y Operating + Tax (list price excluded; depreciation not modeled in engine v{tco_engine.ENGINE_VERSION})"

VISIBILITY_DEFINITION = {
    "INTERNAL": "Configuration evidence is drawn from internal/canonical preview sources (Canonical catalogue, MOTOR ATLAS, or non-public research).",
    "PUBLIC_ONLY": "Configuration evidence includes NEXUS PUBLIC_ONLY source kinds (public-nexus observations).",
}

#: The six statutory target fields a researcher must acquire to close a gap.
#: Exactly the field vocabulary the readiness matrix emits for BEV entries.
MISSING_FIELD_CATALOG = [
    {"field": "at_eur_price", "blocks_market": "AT", "description": "Official Austrian list price (UVP, EUR) for the exact variant."},
    {"field": "de_eur_price", "blocks_market": "DE", "description": "Official German list price (UVP, EUR) for the exact variant."},
    {"field": "consumption_kwh_100km", "blocks_market": "AT+DE", "description": "WLTP combined (or measured real-world) consumption in kWh/100km for the exact variant."},
    {"field": "electric_continuous_power_kw", "blocks_market": "AT", "description": "Official continuous (rated) electric motor power in kW; feeds the AT motor-tax BEV power tier."},
    {"field": "at_own_weight_kg", "blocks_market": "AT", "description": "Official Austrian own weight (Leergewicht, kg); feeds the AT motor-tax BEV weight tier."},
    {"field": "gross_vehicle_weight_kg", "blocks_market": "AT+DE", "description": "Permissible gross vehicle weight (kg); AT motor tax requires an M1 value and DE electric tax requires 0-3,500 kg."},
]

FIELD_RESEARCH_ACTIONS = {
    "at_eur_price": "Acquire the official Austrian list price (UVP, EUR brutto) for this exact variant from an OEM or Austrian importer source.",
    "de_eur_price": "Acquire the official German list price (UVP, EUR brutto) for this exact variant from an OEM or German importer source.",
    "consumption_kwh_100km": "Acquire the official WLTP combined consumption (kWh/100km), or a measured real-world value with provenance, for this exact variant.",
    "electric_continuous_power_kw": "Acquire the official continuous (rated) motor power in kW for this exact variant from OEM type-approval or brochure data.",
    "at_own_weight_kg": "Acquire the official Austrian own weight (Leergewicht, kg) for this exact variant from OEM/registration-document data.",
    "gross_vehicle_weight_kg": "Acquire the official permissible gross vehicle weight (zGM / zulaessige Gesamtmasse, kg) for this exact variant.",
}

#: Editorial brand-popularity ordering heuristic for the research queue only
#: (prioritizes mainstream European EV brands before niche/importer brands).
#: This ranks *research priority*, it is not a vehicle spec, price or tax value.
BRAND_POPULARITY_RANK = {
    "Volkswagen": 1, "Tesla": 2, "Renault": 3, "Skoda": 4, "Kia": 5,
    "Hyundai": 6, "Peugeot": 7, "Mercedes-Benz": 8, "BMW": 9, "Audi": 10,
    "Dacia": 11, "Citroen": 12, "Opel": 13, "Fiat": 14, "Ford": 15,
    "Toyota": 16, "Nissan": 17, "Volvo": 18, "Cupra": 19, "SEAT": 20,
    "MG": 21, "smart": 22, "MINI": 23, "Jeep": 24, "Suzuki": 25,
    "Mazda": 26, "Honda": 27, "BYD": 28, "Leapmotor": 29, "XPeng": 30,
    "Abarth": 31, "Alpine": 32, "Lancia": 33, "JAECOO": 34, "Polestar": 35,
    "Lexus": 36, "Lotus": 40, "Maserati": 41, "Rimac": 50, "Rolls-Royce": 51,
}
UNRANKED_BRAND_BASE = 900


def brand_popularity_rank(make: str) -> int:
    return BRAND_POPULARITY_RANK.get(make, UNRANKED_BRAND_BASE)


def engine_pt(pt_raw: str | None) -> str | None:
    """Map a raw inventory powertrain label onto the engine vocabulary.

    Mirrors the readiness-matrix mapping: only exact BEV/PHEV/HEV labels map;
    everything else (e.g. German-language labels) stays unmapped and is out of
    scope for BEV scenarios and the BEV queue.
    """
    low = (pt_raw or "").lower()
    if low == "bev":
        return "bev"
    if low == "phev":
        return "phev"
    if low == "hev":
        return "hev"
    return None


def scenario_visibility(cfg: dict[str, Any]) -> str:
    """Classify scenario visibility from the configuration's source kinds."""
    kinds = {str(k) for k in (cfg.get("source_kinds") or [])}
    return "PUBLIC_ONLY" if "NEXUS PUBLIC_ONLY" in kinds else "INTERNAL"


def build_engine_payload(
    cfg: dict[str, Any],
    market: str,
    list_eur: float,
    cons_basis: str,
    cons_kwh: float,
) -> dict[str, Any]:
    """Build the engine payload for one BEV scenario (same shape as R-INT-009)."""
    sp = cfg.get("specs") or {}
    wh_km = round(float(cons_kwh) * 10.0, 2)
    vat_div = 1.20 if market == "AT" else 1.19
    payload: dict[str, Any] = {
        "variant_id": cfg["config_id"],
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
    return payload


MARKET_ORDER = {"AT": 0, "DE": 1}


def scenario_label(cfg: dict[str, Any], market: str) -> str:
    return f"{cfg['make']} {cfg['model']} {cfg['variant']} ({market})"


def candidate_pairs(matrix: dict[str, Any]) -> list[tuple[dict[str, Any], str]]:
    """Every (matrix entry, market) pair that is genuinely TCO-ready.

    Strictly derived from the readiness matrix: only entries whose segment is
    ``European commercial``, whose tier is one of ``READY_TIERS``, whose
    powertrain is BEV and whose per-market ready flag is set produce a
    candidate pair.
    """
    pairs: list[tuple[dict[str, Any], str]] = []
    for entry in matrix.get("entries") or []:
        if entry.get("segment") != "European commercial":
            continue
        if entry.get("tier") not in READY_TIERS or entry.get("powertrain") != "BEV":
            continue
        if entry.get("at_ready"):
            pairs.append((entry, "AT"))
        if entry.get("de_ready"):
            pairs.append((entry, "DE"))
    return pairs


def _candidate_sort_key(pair: tuple[dict[str, Any], str]) -> tuple:
    entry, market = pair
    return (
        MARKET_ORDER[market],
        brand_popularity_rank(entry["make"]),
        entry["make"],
        entry["model"],
        not entry.get("scenario_verified", False),
        entry["variant"],
        entry["config_id"],
    )


def select_scenarios(matrix: dict[str, Any]) -> list[tuple[dict[str, Any], str]]:
    """Select up to ``MAX_SCENARIOS`` distinct (config_id, market) ready pairs.

    AT pairs come first (AT is the primary statutory market), then DE pairs;
    within a market the editorial brand-popularity rank orders candidates. A
    first pass keeps only pairs whose (make, model) family is new so the suite
    covers as many distinct families as possible; a second pass fills any
    remaining slots with the highest-priority still-unused pairs.
    """
    candidates = sorted(candidate_pairs(matrix), key=_candidate_sort_key)
    selected: list[tuple[dict[str, Any], str]] = []
    used_pairs: set[tuple[str, str]] = set()
    used_families: set[tuple[str, str]] = set()
    for entry, market in candidates:
        if len(selected) >= MAX_SCENARIOS:
            break
        pair = (entry["config_id"], market)
        family = (entry["make"], entry["model"])
        if pair in used_pairs or family in used_families:
            continue
        selected.append((entry, market))
        used_pairs.add(pair)
        used_families.add(family)
    for entry, market in candidates:
        if len(selected) >= MAX_SCENARIOS:
            break
        pair = (entry["config_id"], market)
        if pair in used_pairs:
            continue
        selected.append((entry, market))
        used_pairs.add(pair)
    # Preserve family coverage while exercising both market adapters.
    de_ids = {row["config_id"] for row, market in candidates if market == "DE"}
    needed = 2 - sum(market == "DE" for _, market in selected)
    for index in reversed(range(len(selected))):
        if needed <= 0:
            break
        row, market = selected[index]
        if (market == "AT" and row["config_id"] in de_ids
                and (row["config_id"], "DE") not in used_pairs and not row.get("scenario_verified")):
            selected[index] = (row, "DE")
            needed -= 1
    return selected


def build_scenarios(matrix: dict[str, Any], inv: dict[str, Any]) -> dict[str, Any]:
    """Compute every selected scenario live via ``tco_engine.calculate_tco``."""
    by_id = {c["config_id"]: c for c in inv.get("configurations") or []}
    packs = {c: tco_engine.load_country_config(ROOT, c) for c in ("AT", "DE")}
    scenarios: list[dict[str, Any]] = []

    def _offer_backed(entry: dict[str, Any], market: str) -> bool:
        cfg = by_id.get(entry["config_id"])
        if not cfg or not pick_eu_offer(cfg, market):
            return False
        sp = cfg.get("specs") or {}
        return bool(sp.get("measured_consumption_kwh_100km") or sp.get("wltp_consumption_kwh_100km"))

    # A stale matrix may flag a pair ready while the live offer check
    # (blockers / promotional-basis filter) refuses it. Restrict selection
    # to offer-backed pairs up front so the suite still reaches its floor
    # from the remaining eligible candidates instead of aborting on the
    # first stale pair.
    eligible_entries = []
    for entry in matrix.get("entries") or []:
        filtered = dict(entry)
        if filtered.get("at_ready") and not _offer_backed(entry, "AT"):
            filtered["at_ready"] = False
        if filtered.get("de_ready") and not _offer_backed(entry, "DE"):
            filtered["de_ready"] = False
        eligible_entries.append(filtered)
    eligible_matrix = {**matrix, "entries": eligible_entries}
    eligible_count = len(candidate_pairs(eligible_matrix))

    for entry, market in select_scenarios(eligible_matrix):
        cfg = by_id[entry["config_id"]]
        sp = cfg.get("specs") or {}
        offer = pick_eu_offer(cfg, market)
        if not offer:
            # A stale matrix may flag a pair ready while the live offer check
            # (blockers / promotional-basis filter) refuses it. Skip such
            # pairs instead of aborting the whole suite; the count floor
            # below still fails closed if too few scenarios remain.
            continue
        list_eur = float(offer["price_value"])
        cons_basis = "real_world" if sp.get("measured_consumption_kwh_100km") else "wltp_combined"
        cons_kwh = sp.get("measured_consumption_kwh_100km") or sp.get("wltp_consumption_kwh_100km")
        if not cons_kwh:
            continue
        payload = build_engine_payload(cfg, market, list_eur, cons_basis, cons_kwh)
        taxes, defaults, inspections = packs[market]
        res = tco_engine.calculate_tco(
            payload, taxes, defaults, inspections,
            allow_draft=True,
            country=market,
            scenario_registration_date=SCENARIO_REGISTRATION_DATE,
        )
        scenarios.append({
            "config_id": entry["config_id"],
            "market": market,
            "label": scenario_label(cfg, market),
            "make": cfg["make"],
            "model": cfg["model"],
            "variant": cfg["variant"],
            "powertrain": "BEV",
            "visibility": scenario_visibility(cfg),
            "readiness_tier": entry["tier"],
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
            "total_5y_eur_label": TOTAL_5Y_LABEL,
            "monthly_eur": res["monthly_eur"],
            "operating_5y_excl_list_eur": round(
                res["nova_eur"] + res["motor_tax_horizon_eur"] + res["energy_5y_eur"]
                + res["maintenance_5y_eur"] + res["insurance_5y_eur"]
                + res["tyres_5y_eur"] + res["inspection_5y_eur"],
                2,
            ),
            "country_pack": res["country_pack"],
            "country_pack_status": taxes.get("status"),
            "cost_provenance": res["cost_provenance"],
            "source_ids": (cfg.get("provenance") or [])[:5],
            "note": "Engine calculation uses scenario_registration_date=2026-01-15 under draft statutory pack; depreciation not modeled in the engine total.",
        })

    pairs = [(s["config_id"], s["market"]) for s in scenarios]
    if len(pairs) != len(set(pairs)):
        raise RuntimeError("Duplicate (config_id, market) scenario pair in expanded suite")
    if len(scenarios) > MAX_SCENARIOS:
        raise RuntimeError(f"Expected at most {MAX_SCENARIOS} expanded scenarios, found {len(scenarios)}")
    # The historical 18-scenario floor is an editorial target, not a
    # correctness invariant: sanitized PUBLIC_ONLY inventories strip some
    # offers, leaving fewer than 18 offer-backed ready pairs. Fail closed
    # only when the eligible pool could have filled the floor.
    if eligible_count >= 18 and len(scenarios) < 18:
        raise RuntimeError(f"Expected 18-{MAX_SCENARIOS} expanded scenarios, found {len(scenarios)}")
    families = sorted({f"{s['make']} {s['model']}" for s in scenarios})
    return {
        "schema_version": 1,
        "generated_at": GENERATED_AT,
        "work_order": WORK_ORDER,
        "scenario_registration_date": SCENARIO_REGISTRATION_DATE,
        "total_5y_eur_label": TOTAL_5Y_LABEL,
        "visibility_definition": VISIBILITY_DEFINITION,
        "selection_rule": (
            "Up to 20 distinct (config_id, market) European commercial BEV pairs whose readiness "
            "tier is TCO_READY_AT / TCO_READY_DE / TCO_READY_AT_AND_DE; AT-ready pairs first, then "
            "DE-ready pairs, ordered by editorial brand popularity, one scenario per (make, model) "
            "family in the first pass, remaining slots filled with the next unused pairs. "
            "Prefer regression variants within a family and include two DE pairs when possible."
        ),
        "scenarios_count": len(scenarios),
        "markets": dict(sorted(Counter(s["market"] for s in scenarios).items())),
        "visibility_counts": dict(sorted(Counter(s["visibility"] for s in scenarios).items())),
        "distinct_make_model_families": len(families),
        "distinct_make_model_family_list": families,
        "scenarios": scenarios,
    }


def _blocking_field_details(missing_fields: list[str]) -> list[dict[str, str]]:
    catalog = {f["field"]: f for f in MISSING_FIELD_CATALOG}
    details: list[dict[str, str]] = []
    for field in missing_fields:
        meta = catalog.get(field)
        if meta is None:
            raise RuntimeError(f"Unmapped missing statutory field in readiness matrix: {field}")
        details.append({
            "field": field,
            "blocks_market": meta["blocks_market"],
            "description": meta["description"],
            "research_action": FIELD_RESEARCH_ACTIONS[field],
        })
    return details


def build_near_ready_queue(matrix: dict[str, Any]) -> dict[str, Any]:
    """Prioritized 1/2-field-away research queue for European commercial BEVs.

    Rows are derived strictly from the matrix's per-market missing statutory
    field lists and non-ready market flags; each row names exactly which
    missing field(s) block statutory readiness for that market. Rows with a
    single missing field come first, then two-field rows; within a missing
    count, AT rows precede DE rows and the editorial brand-popularity rank
    orders the remainder. AT near-ready and DE near-ready are summarized
    separately.
    """
    rows: list[dict[str, Any]] = []
    for entry in matrix.get("entries") or []:
        if entry.get("segment") != "European commercial" or entry.get("powertrain") != "BEV":
            continue
        for market, ready_key, missing in (
            ("AT", "at_ready", entry.get("missing_at_fields") or []),
            ("DE", "de_ready", entry.get("missing_de_fields") or []),
        ):
            if entry.get(ready_key) or not 1 <= len(missing) <= 2:
                continue
            rows.append({
                "config_id": entry["config_id"],
                "make": entry["make"],
                "model": entry["model"],
                "variant": entry["variant"],
                "powertrain": "BEV",
                "market": market,
                "tier": entry["tier"],
                **({"readiness_blockers": entry["readiness_blockers"]} if entry.get("readiness_blockers") else {}),
                "non_ready_market_flag": ready_key,
                "missing_fields": list(missing),
                "missing_count": len(missing),
                "blocking_field_details": _blocking_field_details(missing),
                "other_market_ready": bool(
                    entry.get("de_ready") if market == "AT" else entry.get("at_ready")
                ),
                "brand_popularity_rank": brand_popularity_rank(entry["make"]),
                "research_priority": "P1" if len(missing) == 1 else "P2",
            })
    rows.sort(key=lambda r: (
        r["missing_count"],
        MARKET_ORDER[r["market"]],
        r["brand_popularity_rank"],
        r["make"],
        r["model"],
        r["variant"],
        r["config_id"],
    ))
    one_field = sum(1 for r in rows if r["missing_count"] == 1)
    return {
        "schema_version": 1,
        "generated_at": GENERATED_AT,
        "work_order": WORK_ORDER,
        "queue_definition": (
            "European commercial BEV pairs missing one or two statutory fields. "
            "Identity and quarantine holds must be cleared separately. Derived from "
            "tco_readiness_matrix.json missing-field lists and non-ready market flags "
            "(zero fabrication). Sorted by fewest missing fields first, then AT before DE, "
            "then editorial brand popularity; AT near-ready and DE near-ready are summarized "
            "separately."
        ),
        "missing_field_catalog": MISSING_FIELD_CATALOG,
        "counts": {
            "total_entries": len(rows),
            "by_market": dict(sorted(Counter(r["market"] for r in rows).items())),
            "by_missing_count": {"1": one_field, "2": len(rows) - one_field},
            "one_field_away": one_field,
            "two_fields_away": len(rows) - one_field,
        },
        "at_near_ready": [r for r in rows if r["market"] == "AT"],
        "de_near_ready": [r for r in rows if r["market"] == "DE"],
        "entries": rows,
    }


def _queue_row_md(idx: int, row: dict[str, Any]) -> str:
    fields = ", ".join(f"`{field}`" for field in row["missing_fields"])
    if row.get("readiness_blockers"):
        fields += " (hold: " + ", ".join(row["readiness_blockers"]) + ")"
    return (
        f"| {idx} | {row['missing_count']} | {fields} | {row['make']} {row['model']} {row['variant']} "
        f"| `{row['config_id']}` | {'yes' if row['other_market_ready'] else 'no'} | {row['research_priority']} |"
    )


def write_markdown_outputs(scen: dict[str, Any], queue: dict[str, Any]) -> None:
    lines = [
        "# Expanded European EV TCO Scenarios (R-INT-010 Wave 2)",
        "",
        f"Scenarios: **{scen['scenarios_count']}** · Markets: `{scen['markets']}` · "
        f"Visibility: `{scen['visibility_counts']}` · Distinct make+model families: "
        f"**{scen['distinct_make_model_families']}**",
        "",
        f"Every scenario is computed live via `scripts/tco_engine.calculate_tco(..., allow_draft=True, "
        f"country=market, scenario_registration_date=\"{SCENARIO_REGISTRATION_DATE}\")` from evidenced "
        "inventory specs and offers only (zero fabrication).",
        "",
        f"**`total_5y_eur` = {scen['total_5y_eur_label']}.**",
        "",
        "| # | Market | Visibility | Vehicle | List Price | NOVA | 5y Tax | 5y Energy | 5y Maint/Ins/Tyres/Insp | 5y Operating + Tax Total | Monthly | Energy Basis | Pack |",
        "|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|",
    ]
    for idx, s in enumerate(scen["scenarios"], 1):
        other = round(
            s["maintenance_5y_eur"] + s["insurance_5y_eur"] + s["tyres_5y_eur"] + s["inspection_5y_eur"], 2
        )
        lines.append(
            f"| {idx} | `{s['market']}` | {s['visibility']} | {s['label']} | €{s['list_price_eur']:,.0f} "
            f"| €{s['nova_eur']:,.2f} | €{s['motor_tax_horizon_eur']:,.2f} | €{s['energy_5y_eur']:,.2f} "
            f"| €{other:,.2f} | €{s['total_5y_eur']:,.2f} | €{s['monthly_eur']:,.2f} "
            f"| `{s['consumption_basis']}` (`{s['consumption_kwh_100km']}`) | `{s['country_pack']}` |"
        )
    OUT_SCENARIOS_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")

    counts = queue["counts"]
    lines = [
        "# TCO Near-Ready Research Queue (R-INT-010 Wave 2)",
        "",
        queue["queue_definition"],
        "",
        f"Queue entries: **{counts['total_entries']}** · By market: `{counts['by_market']}` · "
        f"1 field away: **{counts['one_field_away']}** · 2 fields away: **{counts['two_fields_away']}**",
        "",
        "## AT near-ready (Austria)",
        "",
        "| # | Missing | Blocking Fields | Vehicle | Config ID | DE ready? | Priority |",
        "|---:|---:|---|---|---|---|---|",
    ]
    for idx, row in enumerate(queue["at_near_ready"], 1):
        lines.append(_queue_row_md(idx, row))
    lines += [
        "",
        "## DE near-ready (Germany)",
        "",
        "| # | Missing | Blocking Fields | Vehicle | Config ID | AT ready? | Priority |",
        "|---:|---:|---|---|---|---|---|",
    ]
    for idx, row in enumerate(queue["de_near_ready"], 1):
        lines.append(_queue_row_md(idx, row))
    OUT_QUEUE_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    inv = json.loads(INV_PATH.read_text(encoding="utf-8"))
    matrix = json.loads(MATRIX_PATH.read_text(encoding="utf-8"))
    scen = build_scenarios(matrix, inv)
    queue = build_near_ready_queue(matrix)

    OUT_SCENARIOS_JSON.write_text(json.dumps(scen, indent=2, ensure_ascii=False), encoding="utf-8")
    OUT_QUEUE_JSON.write_text(json.dumps(queue, indent=2, ensure_ascii=False), encoding="utf-8")
    write_markdown_outputs(scen, queue)

    counts = queue["counts"]
    print(
        f"Built R-INT-010 Wave 2 artifacts: scenarios={scen['scenarios_count']} ({scen['markets']}, "
        f"visibility={scen['visibility_counts']}, families={scen['distinct_make_model_families']}), "
        f"near_ready_queue={counts['total_entries']} ({counts['by_market']}, "
        f"1-field-away={counts['one_field_away']})."
    )


if __name__ == "__main__":
    main()


