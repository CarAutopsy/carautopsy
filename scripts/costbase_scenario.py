"""Executable Austrian operating-cost scenario runner.

Uses the existing TCO engine; does not implement a second financial engine.
Usage:
  VARIANT_FILE=tests/fixtures/tco_adapter/end_to_end.json \
  SCENARIO=central \
  python3 scripts/costbase_scenario.py
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import yaml  # noqa: E402

from tco_engine import calculate_tco, load_country_config  # noqa: E402
from tco_adapter import adapt_record  # noqa: E402

SCENARIO_FILE = ROOT / "country-packs" / "AT" / "operating-cost-scenario.yaml"


def _scenario_values(name: str) -> dict[str, Any]:
    package = yaml.safe_load(SCENARIO_FILE.read_text(encoding="utf-8"))
    scenarios = (package.get("engine_inputs") or {}).get("scenarios", {})
    if name not in scenarios:
        raise ValueError(f"unknown scenario: {name}")
    return scenarios[name]


def run(variant: dict, scenario_name: str, annual_km: int, years: int, registration_date: str) -> dict:
    adapted = adapt_record(variant)
    if not adapted["accepted"]:
        raise ValueError("vehicle is not calculation-ready: " + ", ".join(adapted["missing_mandatory_inputs"]))
    taxes, defaults0, inspections = load_country_config(ROOT, "AT")
    defaults = dict(defaults0)
    values = _scenario_values(scenario_name)
    mapping = {
        "electricity.default_tariff_eur_kwh": ("electricity", "default_tariff_eur_kwh", values.get("electricity_eur_kwh")),
        "fuel.petrol_eur_l": ("fuel", "petrol_eur_l", values.get("petrol_eur_l")),
        "fuel.diesel_eur_l": ("fuel", "diesel_eur_l", values.get("diesel_eur_l")),
        "maintenance.bev_annual_eur": ("maintenance", "bev_annual_eur", values.get("maintenance_bev_annual_eur")),
        "maintenance.ice_annual_eur": ("maintenance", "ice_annual_eur", values.get("maintenance_ice_annual_eur")),
        "insurance_proxy.bev_annual_eur": ("insurance_proxy", "bev_annual_eur", values.get("insurance_proxy_bev_annual_eur")),
        "insurance_proxy.ice_annual_eur": ("insurance_proxy", "ice_annual_eur", values.get("insurance_proxy_ice_annual_eur")),
        "tyres.average_cost_eur": ("tyres", "average_cost_eur", values.get("tyre_average_cost_eur")),
        "inspections.defaults.average_cost_eur": ("defaults", "average_cost_eur", values.get("inspection_average_cost_eur")),
    }
    for path, (section, key, value) in mapping.items():
        if value not in (None, "UNKNOWN"):
            defaults.setdefault(section, {})[key] = value
    defaults["annual_km_default"] = annual_km
    defaults["horizon_years_default"] = years
    result = calculate_tco(
        adapted["tco_input"],
        taxes,
        defaults,
        inspections,
        allow_draft=True,
        country="AT",
        scenario_registration_date=registration_date,
    )
    return {
        "scenario": scenario_name,
        "scenario_values": values,
        "annual_km": annual_km,
        "years": years,
        "tco": result,
    }


def main() -> None:
    variant_path = os.environ.get("VARIANT_FILE")
    scenario_name = os.environ.get("SCENARIO", "central")
    annual_km = int(os.environ.get("ANNUAL_KM", "15000"))
    years = int(os.environ.get("YEARS", "5"))
    if not variant_path:
        raise SystemExit("VARIANT_FILE is required")
    variants = json.loads(Path(variant_path).read_text(encoding="utf-8"))
    if isinstance(variants, dict):
        variants = variants.get("records", [variants])
    if not variants:
        raise SystemExit("no variants found")
    variant = variants[0]
    registration_date = os.environ.get("REGISTRATION_DATE")
    if not registration_date:
        raise SystemExit("REGISTRATION_DATE is required (YYYY-MM-DD)")
    output = run(variant, scenario_name, annual_km, years, registration_date)
    print(json.dumps(output, indent=2, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()