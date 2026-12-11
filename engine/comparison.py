"""Side-by-side comparison of stored scenarios.

The server resolves each scenario by ID from the repository. Stored figures are
shown unchanged as a historical reference. Changed assumptions rerun
``tco_engine.calculate_tco``; there is no scaling model here. A scenario the
engine cannot reproduce at its baseline is never recalculated.

The price behind a scenario is selected by ``engine.market_offer.select_offer``.
Competing observations select nothing: the stored figures stay a historical
reference that is neither recalculated nor ranked. Publication rights of the
selected fields are checked again on every request.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts")]

import tco_engine  # noqa: E402
from build_r_int_009_artifacts import scenario_field_eligibility  # noqa: E402
from build_r_int_010_tco_suite import build_engine_payload  # noqa: E402
from engine.market_offer import select_offer  # noqa: E402

SOURCES = ("data/inventory/ev_tco_scenarios_expanded.json", "data/inventory/ev_tco_scenarios_10.json")
INVENTORY = "data/inventory/consolidated_vehicle_inventory.json"
EVIDENCE_LABEL = ("Indicative only: draft statutory pack and an observed price that is not confirmed "
                  "as current or orderable.")
RESULT_FIELDS = ("list_price_eur", "nova_eur", "motor_tax_monthly_eur", "motor_tax_horizon_eur",
                 "energy_5y_eur", "maintenance_5y_eur", "insurance_5y_eur", "tyres_5y_eur",
                 "inspection_5y_eur", "total_5y_eur", "monthly_eur")
REPRODUCED = ("list_price_eur", "total_5y_eur", "motor_tax_horizon_eur", "energy_5y_eur", "tyres_5y_eur", "inspection_5y_eur")


def load_scenarios(root: Path = ROOT) -> tuple[dict[str, dict], str | None, str | None]:
    """``(rows by "config_id::market", scenario registration date, revision)``."""
    for name in SOURCES:
        path = root / name
        if path.is_file():
            raw = path.read_bytes()
            document = json.loads(raw)
            rows = {f"{row['config_id']}::{row['market']}": row for row in document["scenarios"]
                    if row.get("visibility") == "PUBLIC_ONLY"}
            digest = hashlib.sha256(raw.replace(b"\r\n", b"\n")).hexdigest()[:16]
            return rows, document.get("scenario_registration_date"), digest
    return {}, None, None


def _tariff(value: Any) -> float | None:
    if value is None or value == "":
        return None
    number = float(value)
    if not 0 < number < 10:
        raise ValueError("electricity tariff must be a positive EUR/kWh value")
    return number


def _observations(configuration, market: str) -> list[dict]:
    return [item for item in (configuration or {}).get("market_observations") or []
            if str(item.get("market") or "").upper() == market and item.get("currency") == "EUR"
            and type(item.get("price_value")) in (int, float) and item["price_value"] > 0]


def _selection(configuration, market: str) -> tuple[dict | None, str]:
    """``(observation, status)``; no observation unless exactly one may price."""
    observations = _observations(configuration, market)
    offers = [{**item, "country": market, "list_price_minor": round(item["price_value"] * 100)}
              for item in observations]
    chosen = select_offer({"offers": offers}, market)
    return (None if chosen["index"] is None else observations[chosen["index"]]), chosen["status"]


def _authorize(stored, configuration) -> None:
    """Refuse to disclose figures whose price evidence is not publicly authorized now."""
    behind = [item for item in _observations(configuration, stored["market"])
              if item["price_value"] == stored.get("list_price_eur")]
    if not behind or not all(scenario_field_eligibility(configuration, stored["market"], item)[0] for item in behind):
        raise ValueError(f"scenario is not authorized for publication: {stored.get('config_id')}::{stored['market']}")


def _engine_run(row, configuration, registered, taxes, defaults, inspections):
    offer, status = _selection(configuration, row["market"])
    if offer is None:
        raise ValueError(f"no single price observation can be selected ({status})")
    if not scenario_field_eligibility(configuration, row["market"], offer)[0]:
        raise ValueError("the selected price observation is not authorized for publication")
    payload = build_engine_payload(configuration, row["market"], float(offer["price_value"]),
                                   row["consumption_basis"], row["consumption_kwh_100km"])
    return tco_engine.calculate_tco(payload, taxes, defaults, inspections, allow_draft=True,
                                    country=row["market"], scenario_registration_date=registered)


def _row(stored, registered, configuration, annual_km, tariff, root) -> dict[str, Any]:
    for field in (*REPRODUCED, "maintenance_5y_eur", "insurance_5y_eur", "monthly_eur"):
        value = stored.get(field)
        if type(value) not in (int, float) or not math.isfinite(value):
            raise ValueError(f"TCO scenario {stored.get('config_id')} has missing or non-finite {field}; refusing to show costs")
    taxes, defaults, inspections = tco_engine.load_country_config(root, stored["market"])
    base_km = defaults["annual_km_default"]
    base_tariff = defaults["electricity"]["default_tariff_eur_kwh"]
    km = base_km if annual_km is None else annual_km
    rate = base_tariff if tariff is None else tariff
    years = int(defaults["horizon_years_default"])
    reference = {**stored, "annual_km": base_km, "isUserAssumption": False, "recomputeBlocked": None,
                 "provenanceBadge": f"Historical reference · {stored.get('country_pack')}",
                 "cost_per_km_eur": round(stored["total_5y_eur"] / (base_km * years), 2)}
    if _selection(configuration, stored["market"])[1] == "ambiguous":
        return {**reference, "recomputeBlocked": "competing price observations; no offer is selected",
                "provenanceBadge": "Historical reference · indicative, ambiguous price evidence"}
    if km == base_km and rate == base_tariff:
        return reference
    try:
        if configuration is None or not registered:
            raise ValueError("the scenario inputs are no longer available")
        baseline = _engine_run(stored, configuration, registered, taxes, defaults, inspections)
        if any(baseline[field] != stored.get(field) for field in REPRODUCED):
            raise ValueError("the engine does not reproduce the stored figures")
        changed = copy.deepcopy(defaults)
        changed["annual_km_default"] = km
        changed["electricity"]["default_tariff_eur_kwh"] = rate
        result = _engine_run(stored, configuration, registered, taxes, changed, inspections)
    except (ValueError, KeyError, TypeError) as error:
        return {**reference, "recomputeBlocked": str(error),
                "provenanceBadge": "Historical reference · recalculation blocked"}
    parts = ([f"{km} km/yr"] if km != base_km else []) + ([f"EUR {rate}/kWh"] if rate != base_tariff else [])
    return {**stored, **{field: result[field] for field in RESULT_FIELDS}, "annual_km": km,
            "operating_5y_excl_list_eur": result["total_5y_eur"], "isUserAssumption": True,
            "recomputeBlocked": None, **({"tariff_eur_kwh": rate, "baseline_tariff_eur_kwh": base_tariff}
                                         if rate != base_tariff else {}),
            "provenanceBadge": f"USER_ASSUMPTION ({'; '.join(parts)}); engine recalculation, draft pack",
            "cost_per_km_eur": round(result["total_5y_eur"] / (km * years), 2)}


def compare(ids: list[str], annual_km: Any = None, tariff: Any = None, root: Path = ROOT,
            expected_revision: Any = None) -> dict[str, Any]:
    if not isinstance(ids, list) or len(ids) > 3 or not all(isinstance(item, str) for item in ids):
        raise ValueError("ids must list at most three scenario keys")
    if annual_km is not None and (type(annual_km) is not int or not 1000 <= annual_km <= 100000):
        raise ValueError("annual_km must be a whole number from 1000 to 100000")
    rate = _tariff(tariff)
    stored, registered, scenarios_digest = load_scenarios(root)
    # The revision binds the scenarios and the price evidence they select from.
    raw = (root / INVENTORY).read_bytes()
    revision = hashlib.sha256(f"{scenarios_digest}:".encode() + raw.replace(b"\r\n", b"\n")).hexdigest()[:16]
    if expected_revision is not None and expected_revision != revision:
        raise ValueError("stale scenario revision")
    unknown = [key for key in ids if key not in stored]
    if unknown:
        raise ValueError(f"unknown or non-public scenario: {unknown[0]}")
    inventory = json.loads(raw)["configurations"] if ids else []
    configurations = {item["config_id"]: item for item in inventory}
    for key in ids:
        _authorize(stored[key], configurations.get(stored[key]["config_id"]))
    rows = [_row(stored[key], registered, configurations.get(stored[key]["config_id"]), annual_km, rate, root)
            for key in ids]
    # Rows are ranked only when all of them rest on the same assumptions.
    comparable = bool(rows) and not any(row["recomputeBlocked"] for row in rows)
    cheapest = min(rows, key=lambda row: row["monthly_eur"]) if comparable else None
    for row in rows:
        row["deltaMonthlyEur"] = round(row["monthly_eur"] - cheapest["monthly_eur"], 2) if cheapest else None
        row["delta5yEur"] = round(row["total_5y_eur"] - cheapest["total_5y_eur"], 2) if cheapest else None
        row["isLowestMonthly"] = bool(cheapest) and row["monthly_eur"] == cheapest["monthly_eur"]
    km = annual_km if annual_km is not None else (rows[0]["annual_km"] if rows else 15000)
    return {
        "annualKm": km, "tariffEurPerKwh": rate, "scenarioRevision": revision,
        "evidenceLabel": EVIDENCE_LABEL, "isUserAssumption": any(row["isUserAssumption"] for row in rows),
        "rows": rows,
        "summary": {"count": len(rows), "annualKm": km,
                    "isUserAssumption": any(row["isUserAssumption"] for row in rows),
                    "cheapestConfigId": cheapest and cheapest["config_id"],
                    "cheapestLabel": cheapest and cheapest["label"],
                    "cheapestMonthlyEur": cheapest and cheapest["monthly_eur"],
                    "cheapestTotal5yEur": cheapest and cheapest["total_5y_eur"]},
    }
