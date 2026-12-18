"""Isolated Austrian BEV demonstration adapter (FIRST TEN B001-B).

Reads one JSON request from stdin, resolves supported inputs from the committed
consolidated vehicle ledger, and calls the existing TCO engine and finance
functions. This module does not change admission rules, inventory, tax packs,
or production publication behavior.

Usage:
    python scripts/first_ten_demo.py < request.json
"""
from __future__ import annotations

import copy
import json
import math
import sys
from functools import lru_cache
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
for _path in (str(ROOT), str(SCRIPTS)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import tco_engine  # noqa: E402
from engine.finance import FinanceError, cash_purchase  # noqa: E402
from offer_selection import select_offer  # noqa: E402
from rosetta_readiness import readiness_blockers  # noqa: E402

LEDGER_PATH = ROOT / "data/inventory/consolidated_vehicle_inventory.json"
MATRIX_PATH = ROOT / "data/inventory/tco_readiness_matrix.json"
SUPPORTED_MARKET = "AT"
DEMO_SCENARIO_REGISTRATION_DATE = "2026-01-15"
DEMO_ONLY_WARNING = "DEMO_ONLY: demonstration calculation; production admission and publication rules are unchanged"
DRAFT_PACK_WARNING = "DRAFT_TAX_PACK: calculate_tco runs with allow_draft=True; this is not a published result"
SCENARIO_DATE_WARNING = (
    f"SCENARIO_ASSUMPTION: registration and ownership start date is fixed to "
    f"{DEMO_SCENARIO_REGISTRATION_DATE} for the demonstration"
)
OWNERSHIP_WARNING = (
    "OWNERSHIP_DEMO_BASIS: purchase price plus operating cost, modelled with "
    "engine.finance.cash_purchase at zero resale; depreciation, residual value and "
    "financing policy remain UNDEFINED"
)
PROMO_TOKENS = ("promo", "aktions", "dealer")

# Ledger field resolution for the engine contract.
TECH_FIELDS: tuple[tuple[str, str, str], ...] = (
    ("dimensions.own_weight_kg", "at_own_weight_kg", "specs.at_own_weight_kg"),
    ("dimensions.max_permissible_mass_kg", "gross_vehicle_weight_kg", "specs.gross_vehicle_weight_kg"),
    (
        "performance.electric_motor_continuous_power_w",
        "electric_continuous_power_kw",
        "specs.electric_continuous_power_kw",
    ),
)

MATRIX_MISSING_MAP = {
    "at_eur_price": "purchase_price_eur",
    "consumption_kwh_100km": "energy.consumption_wh_km.real_world",
    "electric_continuous_power_kw": "performance.electric_motor_continuous_power_w",
    "at_own_weight_kg": "dimensions.own_weight_kg",
    "gross_vehicle_weight_kg": "dimensions.max_permissible_mass_kg",
}


@lru_cache(maxsize=1)
def _default_inventory() -> dict[str, Any]:
    return json.loads(LEDGER_PATH.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def _default_matrix() -> dict[str, Any]:
    return json.loads(MATRIX_PATH.read_text(encoding="utf-8"))


def _positive_number(value: Any) -> bool:
    return (
        not isinstance(value, bool)
        and isinstance(value, (int, float))
        and math.isfinite(value)
        and value > 0
    )


def _whole_years(value: Any) -> bool:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        return False
    return value > 0 and float(value).is_integer()


def _base_result(canonical_id: Any, market: Any) -> dict[str, Any]:
    return {
        "canonical_id": canonical_id if isinstance(canonical_id, str) and canonical_id.strip() else None,
        "market": market.strip().upper() if isinstance(market, str) and market.strip() else None,
        "calculation_status": "BLOCKED",
        "operating_cost_total": None,
        "ownership_cost_total": None,
        "monthly_cost": None,
        "cost_per_km": None,
        "ownership_monthly_cost": None,
        "ownership_cost_per_km": None,
        "cost_breakdown": {},
        "input_provenance": {},
        "missing_fields": [],
        "warnings": [],
        "demo_only": True,
    }


def _assertion_provenance(cfg: dict[str, Any], ledger_field: str) -> dict[str, Any]:
    assertions = [
        a for a in (cfg.get("spec_assertions") or [])
        if a.get("field") == ledger_field
    ]
    if not assertions:
        return {}
    item = assertions[0]
    return {
        "source_id": item.get("source_id"),
        "source_kind": item.get("source_kind"),
        "source_market": item.get("source_market"),
        "source_url": item.get("source_url"),
        "basis": item.get("basis"),
        "value_status": item.get("value_status"),
    }


def _ledger_field_provenance(cfg: dict[str, Any], ledger_field: str, value: Any) -> dict[str, Any]:
    result = {
        "value": value,
        "source": "LEDGER",
        "provenance": "LEDGER",
        "ledger_field": f"specs.{ledger_field}",
        "spec_provenance_source_id": (cfg.get("spec_provenance") or {}).get(ledger_field),
    }
    assertion = _assertion_provenance(cfg, ledger_field)
    if assertion:
        result["assertion"] = assertion
    return result


def _select_at_offer(cfg: dict[str, Any]) -> dict[str, Any]:
    """The unified selection policy (scripts/offer_selection.py, v1).

    No array-position choice: exclusions, ranking, conflict detection and the
    labelled BDP fallback live in the shared policy module.
    """
    return select_offer(cfg)


def _missing_from_matrix(entry: dict[str, Any] | None) -> list[str]:
    if not entry:
        return []
    out = []
    for name in entry.get("missing_at_fields") or []:
        mapped = MATRIX_MISSING_MAP.get(name, name)
        if mapped not in out:
            out.append(mapped)
    return out


def _add_missing(target: list[str], value: str) -> None:
    if value not in target:
        target.append(value)


def evaluate_request(
    request: Any,
    *,
    inventory: dict[str, Any] | None = None,
    matrix: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Evaluate one demonstration request without mutating any input."""
    if not isinstance(request, dict):
        result = _base_result(None, None)
        result["warnings"].append("INVALID_REQUEST: request must be a JSON object")
        return result

    canonical_id = request.get("canonical_id")
    market_raw = request.get("market")
    result = _base_result(canonical_id, market_raw)
    warnings: list[str] = result["warnings"]
    provenance: dict[str, Any] = result["input_provenance"]
    missing: list[str] = result["missing_fields"]

    if not isinstance(canonical_id, str) or not canonical_id.strip():
        result["warnings"].append("INVALID_CANONICAL_ID: canonical_id must be a non-empty string")
        return result
    canonical_id = canonical_id.strip()
    result["canonical_id"] = canonical_id

    if not isinstance(market_raw, str) or not market_raw.strip():
        warnings.append("INVALID_MARKET: market is required and only AT is supported")
        return result
    market = market_raw.strip().upper()
    result["market"] = market
    if market != SUPPORTED_MARKET:
        warnings.append(
            f"PROHIBITED_MARKET_SUBSTITUTION: only market {SUPPORTED_MARKET} is supported; "
            f"requested {market!r}; AT data is never substituted for another market"
        )
        return result

    # Validate optional scenario overrides before touching the ledger.
    override_annual_km = request.get("annual_km")
    if override_annual_km is not None and not _positive_number(override_annual_km):
        warnings.append("INVALID_INPUT: annual_km must be a positive finite number")
        return result
    override_years = request.get("ownership_years")
    if override_years is not None and not _whole_years(override_years):
        warnings.append("INVALID_INPUT: ownership_years must be a positive whole number")
        return result
    override_tariff = request.get("electricity_price_eur_kwh")
    if override_tariff is not None and not _positive_number(override_tariff):
        warnings.append("INVALID_INPUT: electricity_price_eur_kwh must be a positive finite number")
        return result
    override_purchase = request.get("purchase_price_eur")
    if override_purchase is not None and not _positive_number(override_purchase):
        warnings.append("INVALID_INPUT: purchase_price_eur must be a positive finite number")
        return result
    override_consumption = request.get("consumption_kwh_100km")
    if override_consumption is not None and not _positive_number(override_consumption):
        warnings.append("INVALID_INPUT: consumption_kwh_100km must be a positive finite number")
        return result

    doc = inventory if inventory is not None else _default_inventory()
    matrix_doc = matrix if matrix is not None else _default_matrix()
    by_id = {c.get("config_id"): c for c in doc.get("configurations") or [] if isinstance(c, dict)}
    cfg = by_id.get(canonical_id)
    if cfg is None:
        warnings.append(f"UNKNOWN_CANONICAL_ID: {canonical_id!r} is not in the consolidated ledger")
        return result

    entries = {e.get("config_id"): e for e in matrix_doc.get("entries") or [] if isinstance(e, dict)}
    entry = entries.get(canonical_id)
    specs = cfg.get("specs") or {}

    # Resolve technical fields and consumption from the ledger or explicit overrides.
    tech_values: dict[str, Any] = {}
    for engine_path, ledger_field, ledger_path in TECH_FIELDS:
        raw = specs.get(ledger_field)
        if _positive_number(raw):
            tech_values[engine_path] = raw
            provenance[engine_path] = _ledger_field_provenance(cfg, ledger_field, raw)
        else:
            _add_missing(missing, engine_path)

    consumption_kwh: float | None = None
    if override_consumption is not None:
        consumption_kwh = float(override_consumption)
        provenance["consumption_kwh_100km"] = {
            "value": consumption_kwh,
            "source": "USER_OVERRIDE",
            "provenance": "USER_OVERRIDE",
        }
    else:
        wltp = specs.get("wltp_consumption_kwh_100km")
        measured = specs.get("measured_consumption_kwh_100km")
        if _positive_number(wltp):
            consumption_kwh = float(wltp)
            provenance["consumption_kwh_100km"] = _ledger_field_provenance(cfg, "wltp_consumption_kwh_100km", consumption_kwh)
            provenance["consumption_kwh_100km"]["basis"] = "WLTP"
        elif _positive_number(measured):
            consumption_kwh = float(measured)
            provenance["consumption_kwh_100km"] = _ledger_field_provenance(cfg, "measured_consumption_kwh_100km", consumption_kwh)
            provenance["consumption_kwh_100km"]["basis"] = "MEASURED"
            warnings.append("CONSUMPTION_BASIS_MEASURED: WLTP consumption is missing; measured ledger value is used")
        else:
            _add_missing(missing, "energy.consumption_wh_km.real_world")

    # Resolve purchase price from an explicit override or the ledger AT/EUR offers.
    purchase_price: float | None = None
    selected_offer: dict[str, Any] | None = None
    if override_purchase is not None:
        purchase_price = float(override_purchase)
        provenance["purchase_price_eur"] = {
            "value": purchase_price,
            "source": "USER_OVERRIDE",
            "provenance": "USER_OVERRIDE",
        }
    else:
        selection = _select_at_offer(cfg)
        provenance["offer_selection"] = {
            "policy_version": selection.get("policy_version"),
            "status": selection.get("status"),
            "selected_index": (selection.get("selected") or {}).get("index"),
            "source_document_date": selection.get("source_document_date"),
            "price_effective_date": selection.get("price_effective_date"),
            "candidates": [
                {k: c.get(k) for k in ("index", "market", "price_value", "price_basis", "price_date", "source_id", "disposition", "reason")}
                for c in selection.get("candidates") or []
            ],
        }
        if selection.get("status") == "SELECTED":
            selected_offer = selection["selected"]
            purchase_price = float(selected_offer["price_value"])
            provenance["purchase_price_eur"] = {
                "value": purchase_price,
                "source": "LEDGER",
                "provenance": "LEDGER_AT_OFFER",
                "selection_policy": selection.get("policy_version"),
                "currency": selected_offer.get("currency"),
                "price_basis": selected_offer.get("price_basis"),
                "price_date": selected_offer.get("price_date"),
                "price_effective_date": selection.get("price_effective_date"),
                "source_document_date": selection.get("source_document_date"),
                "source_id": selected_offer.get("source_id"),
                "source_ids": selected_offer.get("source_ids"),
                "source_kind": selected_offer.get("source_kind"),
                "source_url": selected_offer.get("source_url"),
            }
            if selected_offer.get("price_basis_class") == "starting":
                warnings.append("STARTING_PRICE: the selected Austrian price is a documented starting price ('ab'), not an exact-variant price")
            if selected_offer.get("source_document_date") and not selected_offer.get("price_effective_date"):
                warnings.append(f"SOURCE_DOCUMENT_DATE_ONLY: {selected_offer['source_document_date']} is the document revision date, not a price effective date")
        elif selection.get("status") == "BDP_FALLBACK_ESTIMATE":
            fallback = selection["fallback"]
            purchase_price = float(fallback["price_value"])
            provenance["purchase_price_eur"] = {
                "value": purchase_price, "source": "LEDGER", "provenance": "BDP_DEMONSTRATION_ESTIMATE",
                "original_market": fallback.get("original_market"), "is_demo_estimate": True,
                "price_basis": fallback.get("price_basis"), "source_id": fallback.get("source_id"),
            }
            warnings.append(f"BDP_DEMONSTRATION_ESTIMATE: no Austrian gross price; using BDP price from {fallback.get('original_market')} as a labelled demonstration estimate")
        elif selection.get("status") == "CONFLICT":
            warnings.append(
                "PRICE_CONFLICT: Austrian offers disagree at equal rank; no position-based choice made; "
                "a manual purchase price is required: " + json.dumps(selection.get("conflict_candidates"), ensure_ascii=False, sort_keys=True)
            )
            _add_missing(missing, "purchase_price_eur")
        else:
            reasons = sorted({c.get("reason") for c in selection.get("candidates") or [] if c.get("reason")})
            warnings.append("NO_SUPPORTED_AT_OFFER: " + ", ".join(reasons))
            _add_missing(missing, "purchase_price_eur")

    # Preserve production admission and quarantine restrictions.
    blockers = readiness_blockers(cfg)
    policy_blockers: list[str] = []
    if str(cfg.get("powertrain")).strip().lower() != "bev":
        policy_blockers.append("UNSUPPORTED_POWERTRAIN: demonstration adapter supports BEV only")
    if entry is None:
        policy_blockers.append("NOT_IN_READINESS_MATRIX: production readiness entry is absent")
    else:
        if entry.get("powertrain") != "BEV":
            policy_blockers.append("MATRIX_POWERTRAIN_NOT_BEV")
        if not entry.get("at_ready"):
            policy_blockers.append("NOT_AT_READY: readiness matrix does not mark this configuration AT-ready")
        for mapped in _missing_from_matrix(entry):
            _add_missing(missing, mapped)
    for blocker in blockers:
        if blocker == "QUARANTINED":
            policy_blockers.append("QUARANTINED: ledger quarantine notices block this configuration")
        elif blocker == "UNRESOLVED_IDENTITY":
            policy_blockers.append("UNRESOLVED_IDENTITY: ledger identity is not resolved")
        else:
            policy_blockers.append(f"PRICE_HOLD: {blocker}")

    if policy_blockers:
        warnings.extend(policy_blockers)
        result["calculation_status"] = "BLOCKED"
        return result

    technical_missing = [name for name in missing if name != "purchase_price_eur"]
    if technical_missing:
        warnings.append(
            "MISSING_REQUIRED_INPUTS: " + ", ".join(sorted(technical_missing))
        )
        result["calculation_status"] = "BLOCKED"
        return result

    # Load the existing Austrian pack and apply scenario overrides in memory only.
    try:
        taxes, defaults, inspections = tco_engine.load_country_config(ROOT, SUPPORTED_MARKET)
    except (OSError, ValueError) as exc:
        warnings.append(f"ENGINE_CONFIG_ERROR: {exc}")
        result["calculation_status"] = "BLOCKED"
        return result

    annual_km: float
    if override_annual_km is not None:
        annual_km = float(override_annual_km)
        provenance["annual_km"] = {
            "value": annual_km, "source": "USER_OVERRIDE", "provenance": "USER_OVERRIDE",
        }
    else:
        annual_km = float(defaults["annual_km_default"])
        provenance["annual_km"] = {
            "value": annual_km,
            "source": "COUNTRY_PACK_DEFAULT",
            "provenance": "UNSOURCED_DEFAULT",
        }

    years_f = defaults["horizon_years_default"] if override_years is None else float(override_years)
    years = int(years_f)
    if override_years is not None:
        provenance["ownership_years"] = {
            "value": years, "source": "USER_OVERRIDE", "provenance": "USER_OVERRIDE",
        }
    else:
        provenance["ownership_years"] = {
            "value": years,
            "source": "COUNTRY_PACK_DEFAULT",
            "provenance": "UNSOURCED_DEFAULT",
        }

    if override_tariff is not None:
        tariff = float(override_tariff)
        provenance["electricity_price_eur_kwh"] = {
            "value": tariff, "source": "USER_OVERRIDE", "provenance": "USER_OVERRIDE",
        }
    else:
        tariff = float(defaults["electricity"]["default_tariff_eur_kwh"])
        provenance["electricity_price_eur_kwh"] = {
            "value": tariff,
            "source": "COUNTRY_PACK_DEFAULT",
            "provenance": "UNSOURCED_DEFAULT",
        }

    provenance["scenario_registration_date"] = {
        "value": DEMO_SCENARIO_REGISTRATION_DATE,
        "source": "SCENARIO_ASSUMPTION",
        "provenance": "SCENARIO_ASSUMPTION",
    }

    engine_defaults = copy.deepcopy(defaults)
    engine_defaults["annual_km_default"] = annual_km
    engine_defaults["horizon_years_default"] = years
    engine_defaults["electricity"]["default_tariff_eur_kwh"] = tariff

    wh_km = round(float(consumption_kwh) * 10.0, 2)
    payload: dict[str, Any] = {
        "variant_id": canonical_id,
        "identity": {
            "make": cfg.get("make"),
            "model": cfg.get("model"),
            "variant_name": cfg.get("variant"),
            "powertrain": "bev",
            "vehicle_class": "M1",
        },
        "dimensions": {
            "own_weight_kg": float(tech_values["dimensions.own_weight_kg"]),
            "max_permissible_mass_kg": float(tech_values["dimensions.max_permissible_mass_kg"]),
        },
        "performance": {
            "electric_motor_continuous_power_w": float(
                tech_values["performance.electric_motor_continuous_power_w"]
            ) * 1000.0,
        },
        "energy": {"consumption_wh_km": {"real_world": wh_km}},
        "provenance": {"confidence": cfg.get("confidence")},
    }
    if purchase_price is not None:
        payload["offers"] = [{
            "country": SUPPORTED_MARKET,
            "currency": "EUR",
            "list_price_minor": int(round(purchase_price * 100)),
        }]

    try:
        engine_result = tco_engine.calculate_tco(
            payload,
            taxes,
            engine_defaults,
            inspections,
            allow_draft=True,
            country=SUPPORTED_MARKET,
            scenario_registration_date=DEMO_SCENARIO_REGISTRATION_DATE,
        )
    except (ValueError, TypeError, KeyError) as exc:
        warnings.append(f"ENGINE_REFUSED: {exc}")
        result["calculation_status"] = "BLOCKED"
        return result

    operating_total = round(float(engine_result["total_5y_eur"]), 2)
    result["operating_cost_total"] = operating_total
    result["monthly_cost"] = round(float(engine_result["monthly_eur"]), 2)
    result["cost_per_km"] = round(operating_total / (annual_km * years), 2)
    result["cost_breakdown"] = {
        "engine_version": tco_engine.ENGINE_VERSION,
        "country_pack": engine_result.get("country_pack"),
        "country_pack_status": taxes.get("status"),
        "operating": {
            "nova": engine_result.get("nova_eur"),
            "motor_tax": engine_result.get("motor_tax_horizon_eur"),
            "energy": engine_result.get("energy_5y_eur"),
            "maintenance": engine_result.get("maintenance_5y_eur"),
            "insurance": engine_result.get("insurance_5y_eur"),
            "tyres": engine_result.get("tyres_5y_eur"),
            "inspection": engine_result.get("inspection_5y_eur"),
            "total": operating_total,
        },
        "engine_cost_provenance": engine_result.get("cost_provenance"),
        "engine_contains_unsourced": engine_result.get("contains_unsourced"),
    }
    provenance["engine_cost_provenance"] = engine_result.get("cost_provenance")

    warnings.append(DEMO_ONLY_WARNING)
    warnings.append(DRAFT_PACK_WARNING)
    warnings.append(SCENARIO_DATE_WARNING)
    if cfg.get("conflicts"):
        warnings.append(
            "LEDGER_CONFLICT_PRESENT: "
            + json.dumps(cfg.get("conflicts"), ensure_ascii=False, sort_keys=True)
        )

    if purchase_price is not None and operating_total is not None:
        try:
            finance_result = cash_purchase(
                cash_price_cents=int(round(purchase_price * 100)),
                resale_cents=0,
                horizon_months=years * 12,
                operating_cents=int(round(operating_total * 100)),
            )
        except (FinanceError, ValueError) as exc:
            warnings.append(f"ENGINE_FINANCE_REFUSED: {exc}")
            result["calculation_status"] = "PARTIAL"
            return result
        ownership_total = round(finance_result["totals"]["economic_cost_cents"] / 100.0, 2)
        result["ownership_cost_total"] = ownership_total
        result["ownership_monthly_cost"] = round(ownership_total / (years * 12), 2)
        result["ownership_cost_per_km"] = round(ownership_total / (annual_km * years), 2)
        result["cost_breakdown"]["ownership"] = {
            "purchase_price": purchase_price,
            "resale": 0.0,
            "operating": operating_total,
            "total": ownership_total,
            "finance_acquisition": finance_result.get("acquisition"),
            "finance_horizon_months": finance_result.get("horizon_months"),
            "finance_components": finance_result.get("components"),
        }
        warnings.append(OWNERSHIP_WARNING)
        result["calculation_status"] = "OK"
    else:
        warnings.append("OWNERSHIP_UNAVAILABLE: purchase_price_eur is unavailable")
        result["calculation_status"] = "PARTIAL"

    return result


def main(argv: list[str] | None = None) -> int:
    del argv
    try:
        request = json.load(sys.stdin)
    except json.JSONDecodeError as exc:
        result = _base_result(None, None)
        result["warnings"].append(f"INVALID_JSON: {exc}")
        print(json.dumps(result, indent=2, ensure_ascii=False, sort_keys=True))
        return 2
    result = evaluate_request(request)
    print(json.dumps(result, indent=2, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
