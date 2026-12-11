"""Side-by-side operating-cost comparison over stored engine scenarios.

Energy and tyres are linear in distance and energy is linear in the tariff;
tax, maintenance, insurance and inspection do not change with either.
"""
from __future__ import annotations

import math
from typing import Any

BASELINE_KM = 15000
MARKET_TARIFF = {"AT": 0.35, "DE": 0.3618}  # country-packs/<market>/defaults.yaml
FIELDS = ("energy_5y_eur", "tyres_5y_eur", "motor_tax_horizon_eur", "maintenance_5y_eur",
          "insurance_5y_eur", "inspection_5y_eur")
COST_SCOPE = "5y operating + statutory tax only (excludes vehicle purchase price, depreciation, and financing)"


def _finite(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _round2(value: float) -> float:
    return math.floor(value * 100 + 0.5) / 100


def _km(value: Any) -> int:
    return value if _finite(value) and 1000 <= value <= 100000 else BASELINE_KM


def _tariff(value: Any):
    if isinstance(value, str) and value.strip():
        try:
            value = float(value.strip())
        except ValueError:
            return None
    return value if _finite(value) and value > 0 else None


def _operating(row: dict[str, Any]) -> float:
    return _round2(sum(row[field] for field in ("motor_tax_horizon_eur", "energy_5y_eur", "maintenance_5y_eur",
                                                "insurance_5y_eur", "tyres_5y_eur", "inspection_5y_eur")))


def _money_per_kwh(value: float) -> str:
    text = f"{value:,.4f}".rstrip("0")
    return f"€{text}{'0' * (2 - len(text.split('.')[1]))}/kWh" if len(text.split(".")[1]) < 2 else f"€{text}/kWh"


def scale_scenario(scenario: dict[str, Any], annual_km: Any = BASELINE_KM, tariff: Any = None) -> dict[str, Any]:
    market = str(scenario.get("market") or "").strip().upper()
    if market not in MARKET_TARIFF:
        raise ValueError(f"Missing or unsupported TCO market identity: {scenario.get('market')!r}")
    for field in FIELDS:
        if not _finite(scenario.get(field)):
            raise ValueError(f"TCO scenario {scenario.get('config_id', '(unknown config_id)')} has missing or "
                             f"non-finite {field}; refusing to compute costs")
    km = int(_km(annual_km))
    row = {**scenario, "annual_km": km}
    if km == BASELINE_KM:
        stored = scenario.get("operating_5y_excl_list_eur")
        operating = stored if _finite(stored) else _operating(scenario)
        row.update(isUserAssumption=False,
                   provenanceBadge=f"{scenario.get('country_pack_status')} ({scenario.get('country_pack')})")
    else:
        ratio = km / BASELINE_KM
        row.update(energy_5y_eur=_round2(scenario["energy_5y_eur"] * ratio),
                   tyres_5y_eur=_round2(scenario["tyres_5y_eur"] * ratio))
        operating = _operating(row)
        row.update(operating_5y_excl_list_eur=operating, total_5y_eur=operating,
                   monthly_eur=_round2(operating / 60), isUserAssumption=True,
                   provenanceBadge=f"USER_ASSUMPTION (energy and tyres scaled to {km} km/yr; draft statutory pack)")
    custom = _tariff(tariff)
    baseline = _tariff(scenario.get("electricity_tariff_eur_kwh")) or MARKET_TARIFF[market]
    if custom is not None and custom != baseline:
        row["energy_5y_eur"] = _round2(row["energy_5y_eur"] * (custom / baseline))
        operating = _operating(row)
        parts = ([f"energy and tyres scaled to {km} km/yr"] if km != BASELINE_KM else []) + [
            f"electricity tariff {_money_per_kwh(custom)} vs baseline {_money_per_kwh(baseline)}"]
        row.update(operating_5y_excl_list_eur=operating, total_5y_eur=operating,
                   monthly_eur=_round2(operating / 60), tariff_eur_kwh=custom, baseline_tariff_eur_kwh=baseline,
                   isUserAssumption=True,
                   provenanceBadge=f"USER_ASSUMPTION ({'; '.join(parts)}; draft statutory pack)")
    row["cost_per_km_eur"] = _round2(operating / (km * 5))
    row["other_ops_5y_eur"] = _round2(row["maintenance_5y_eur"] + row["insurance_5y_eur"]
                                      + row["tyres_5y_eur"] + row["inspection_5y_eur"])
    return row


def compare(scenarios: list[dict[str, Any]], annual_km: Any = BASELINE_KM, tariff: Any = None) -> dict[str, Any]:
    km, custom = int(_km(annual_km)), _tariff(tariff)
    scaled = [scale_scenario(item, km, custom) for item in scenarios]
    cheapest = min(scaled, key=lambda row: row["monthly_eur"]) if scaled else None
    rows = [{**row,
             "deltaMonthlyEur": _round2(row["monthly_eur"] - cheapest["monthly_eur"]),
             "delta5yEur": _round2(row["total_5y_eur"] - cheapest["total_5y_eur"]),
             "isLowestMonthly": row["monthly_eur"] == cheapest["monthly_eur"]} for row in scaled]
    assumed = km != BASELINE_KM or any(row["isUserAssumption"] for row in rows)
    return {
        "annualKm": km, "tariffEurPerKwh": custom, "isUserAssumption": assumed, "rows": rows,
        "summary": {
            "count": len(rows), "annualKm": km, "tariffEurPerKwh": custom, "isUserAssumption": assumed,
            "costScope": COST_SCOPE,
            "cheapestConfigId": cheapest and cheapest.get("config_id"),
            "cheapestLabel": cheapest and cheapest.get("label"),
            "cheapestMonthlyEur": cheapest and cheapest["monthly_eur"],
            "cheapestTotal5yEur": cheapest and cheapest["total_5y_eur"],
        },
    }
