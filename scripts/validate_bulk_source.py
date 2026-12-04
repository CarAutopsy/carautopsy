"""Offline validation of a sampled EU type-approval bulk source.

Reads a small UTF-8 TSV sample from the EEA CO2 passenger-car microdata, maps
each row to the CarAutopsy variant shape, and runs the existing fail-closed
readiness gate. No full dataset download, no network call, no catalog write and
no production-script change is performed by this script.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Any

import yaml


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from validate_tco_readiness import validate_variant_readiness  # noqa: E402


REQUIRED_FIELDS = (
    "variant_id",
    "identity.make",
    "identity.model",
    "identity.powertrain",
    "identity.vehicle_class",
    "registration.first_registration_date",
    "dimensions.max_permissible_mass_kg",
    "performance.combustion_engine_power_w",
    "performance.electric_motor_continuous_power_w",
    "energy.consumption_wh_km",
    "emissions.co2_wltp_gpkm",
    "emissions.co2_nedc_gpkm",
    "offers.purchase_price_excl_vat_eur",
    "extensions.fuel_consumption",
)

# The EEA dataset uses short column codes. See docs/data-sources/bulk-source-selection.md.
COLUMNS = (
    "ID", "MS", "Mp", "VFN", "Mh", "Man", "MMS", "TAN", "T", "Va", "Ve", "Mk", "Cn",
    "Ct", "Cr", "m (kg)", "Mt", "Enedc (g/km)", "Ewltp (g/km)", "W (mm)", "At1 (mm)",
    "At2 (mm)", "Ft", "Fm", "ec (cm3)", "ep (KW)", "z (Wh/km)", "It", "Ernedc (g/km)",
    "Erwltp (g/km)", "De", "Vf", "r",
)
# Fuel type ("Ft") and fuel mode ("Fm") contract, from the European Commission
# "Guidelines on monitoring and reporting CO2 emissions from light-duty
# vehicles" for Member States (CIRCABC, Monitoring of CO2 emissions from cars
# and vans > Member States), all retrieved 2026-12-03:
#   reporting year 2019: Version 11 (December 2019), section 3.2.19, pages 16-18
#     (https://circabc.europa.eu/sd/a/d9cff59f-5117-48f4-9a37-07b94027110c/MS%20Guidelines%202019,
#     PDF sha256 5849a95a0f2057591d239315487e9b16c5e30116db895e512785e72e066a9763);
#   reporting year 2020: "MS Guidelines 2020(2021)", Version 12 (December 2020),
#     section 3.2.20 (https://circabc.europa.eu/sd/a/d344a40e-6776-4051-ba12-0ce2f07cbc7c/,
#     PDF sha256 47168bba08496696397b38af3db451ce2d3079f212293368161f61540334c134);
#     its Ft/Fm table is identical to Version 11.
# See docs/data-sources/eea-fuel-codes-by-year.md for every year 2019-2025.
# Fuel modes: M mono-fuel, B bi-fuel, F flex-fuel, E battery electric,
# P off-vehicle-charging hybrid (plug-in), H not-off-vehicle-charging hybrid.
# A non-plug-in hybrid keeps its single fuel type (Petrol, E85 or Diesel) with
# mode H; a plug-in hybrid reports a fuel/electric combination with mode P.
#
# Every (Ft, Fm) pair the guideline table permits, upper-cased:
PERMITTED_FUEL_MODES = {
    "PETROL": {"M", "H"},
    "DIESEL": {"M", "H"},
    "LPG": {"M", "B"},
    "NG": {"M"},
    "NG-BIOMETHANE": {"B"},
    "HYDROGEN": {"M", "B"},
    "E85": {"F", "H"},
    "ELECTRIC": {"E"},
    "PETROL/ELECTRIC": {"P"},
    "DIESEL/ELECTRIC": {"P"},
    "E85/ELECTRIC": {"P"},
    "HYDROGEN/ELECTRIC": {"P"},
}
# The subset CarAutopsy classifies. Gas, ethanol and hydrogen configurations are
# permitted by the guideline but stay unclassified: no fuel price, consumption
# or tax model exists for them.
SUPPORTED_POWERTRAINS = {
    ("PETROL", "M"): "ice_petrol",
    ("DIESEL", "M"): "ice_diesel",
    ("PETROL", "H"): "hev",
    ("DIESEL", "H"): "hev",
    ("PETROL/ELECTRIC", "P"): "phev",
    ("DIESEL/ELECTRIC", "P"): "phev",
    ("ELECTRIC", "E"): "bev",
}
# Ignition type of the combustion engine (the KraftStG § 9 distinction). Derived
# from the fuel type, not reported by the source, and only for classified pairs.
IGNITION_BY_FUEL = {
    "PETROL": "spark",
    "PETROL/ELECTRIC": "spark",
    "DIESEL": "compression",
    "DIESEL/ELECTRIC": "compression",
}
IGNITION_RULE = "petrol fuel types: spark ignition; diesel fuel types: compression ignition"
# Reporting years whose Ft/Fm conventions are evidenced. Other years stay
# "unverified_year" (no powertrain, no CO2 field) until an owner-accepted
# source covers them.
FUEL_CONTRACT_EVIDENCE = {
    2017: "committed sample docs/data-sources/sample/eea_at_2017_sample.tsv (and eea_at_120.tsv)",
    2018: "committed sample docs/data-sources/sample/eea_at_2018_wltp_sample.tsv",
    2019: "EC MS Guidelines Version 11 (December 2019), section 3.2.19",
    2020: "EC MS Guidelines 2020(2021) Version 12 (December 2020), section 3.2.20",
}
# Post-2020 reporting years are deliberately NOT enabled. The Member State
# guidelines are retrieved and compared, but the published EEA dataset for
# those years has not been sampled, and the Member State submission schema
# (cars-detailed.xsd) does not restrict Fm to the guideline codes from 2020 on.
FUEL_CONTRACT_PENDING = {
    2021: "Version 14 (January 2022) section 3.2.19: same Ft/Fm table as 2019-2020; adds Dr (first registration date, optional); EEA dataset not sampled",
    2022: "Version 15 (December 2022) section 3.2.19: same Ft/Fm table; Dr mandatory; EEA dataset not sampled",
    2023: "Version 16 (November 2023) section 3.2.18: same Ft/Fm table; EEA dataset not sampled",
    2024: "Version 17 (November 2024) section 3.2.18: Petrol-NG bi-fuel reported as Ft NG (was NG-biomethane); Ec blank for BEV and hydrogen; EEA dataset not sampled",
    2025: "Version 18 (December 2025) section 3.2.18: same table as 2024; EEA dataset not sampled",
}
# Guideline field table: engine capacity "Ec" is an integer of at most 4 digits.
MAX_ENGINE_CAPACITY_CM3 = 9999
MODEL_YEAR = 2017  # EEA annual microdata file used for this sample.


def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.casefold()).strip("-") or "unknown"


def _number(value: str) -> float | None:
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if result >= 0 else None


def _code(value: str | None) -> str:
    return (value or "").strip().upper()


def classify_fuel(
    fuel_type: str | None, fuel_mode: str | None, dataset_year: int
) -> tuple[str | None, str]:
    """``(powertrain, status)`` for an EEA "Ft"/"Fm" pair of one reporting year.

    ``status`` is ``supported``, ``unsupported`` (permitted but not modelled),
    ``inconsistent`` (a pair the guideline does not permit), ``unknown`` (a fuel
    type outside the guideline), ``missing``, or ``unverified_year`` (a dataset
    year outside ``FUEL_CONTRACT_EVIDENCE``). Only ``supported`` yields a
    powertrain; everything else stays unclassified rather than guessed.
    """
    if type(dataset_year) is not int or dataset_year not in FUEL_CONTRACT_EVIDENCE:
        return None, "unverified_year"
    fuel, mode = _code(fuel_type), _code(fuel_mode)
    if not fuel or not mode:
        return None, "missing"
    if fuel not in PERMITTED_FUEL_MODES:
        return None, "unknown"
    if mode not in PERMITTED_FUEL_MODES[fuel]:
        return None, "inconsistent"
    powertrain = SUPPORTED_POWERTRAINS.get((fuel, mode))
    return (powertrain, "supported") if powertrain else (None, "unsupported")


def map_powertrain(fuel_type: str | None, fuel_mode: str | None, dataset_year: int) -> str | None:
    """Powertrain from the EEA "Ft" and "Fm" codes, or ``None`` when not supported."""
    return classify_fuel(fuel_type, fuel_mode, dataset_year)[0]


def engine_capacity_cm3(value: str | None) -> int | None:
    """A finite, integral engine capacity of 1 to 9,999 cm3, else ``None``."""
    try:
        number = float((value or "").strip())
    except ValueError:
        return None
    if not math.isfinite(number) or not number.is_integer():
        return None
    number = int(number)
    return number if 0 < number <= MAX_ENGINE_CAPACITY_CM3 else None


def engine_extensions(row: dict[str, str], dataset_year: int) -> dict[str, Any]:
    """Source evidence and combustion-engine facts for one EEA row.

    The raw ``Ft``, ``Fm``, ``ec (cm3)``, ``Ewltp`` and ``Enedc`` cells and the
    fuel classification are always preserved, also when the row is unresolved.
    Engine displacement and the derived ignition type are recorded only for a
    supported combustion powertrain; the ignition type carries its derivation.
    """
    fuel, mode = _code(row.get("Ft")), _code(row.get("Fm"))
    powertrain, status = classify_fuel(fuel, mode, dataset_year)
    result: dict[str, Any] = {"eea_fuel_classification": status, "eea_dataset_year": dataset_year}
    for key, column in (("eea_fuel_type", "Ft"), ("eea_fuel_mode", "Fm"),
                        ("eea_engine_capacity_raw", "ec (cm3)"),
                        ("eea_co2_wltp_raw", "Ewltp (g/km)"), ("eea_co2_nedc_raw", "Enedc (g/km)")):
        raw = (row.get(column) or "").strip()
        if raw:
            result[key] = raw.upper() if column in ("Ft", "Fm") else raw
    if powertrain is None or powertrain == "bev":
        return result
    result["ignition_type"] = IGNITION_BY_FUEL[fuel]
    result["ignition_type_derivation"] = {
        "derived": True,
        "measured": False,
        "derived_from": "Ft",
        "rule": IGNITION_RULE,
    }
    capacity = engine_capacity_cm3(row.get("ec (cm3)"))
    if capacity is not None:
        result["engine_displacement_cm3"] = capacity
    return result


def co2_fields(row: dict[str, str], dataset_year: int) -> dict[str, float]:
    """CO2 under the key that says what it is, or nothing when that is not known.

    Guideline sections 3.2.16, 3.2.17 and 3.2.19: for fuel mode P the reported
    value is the weighted combined CO2, whatever the fuel combination (also an
    unsupported one such as E85/Electric), so it goes to the ``*_weighted_combined``
    keys and never to the ordinary combined ones. For an inconsistent, unknown,
    missing or unverified-year classification the basis is unknown, so no CO2
    field is emitted; the raw cells stay in ``engine_extensions``. NEDC is never
    relabelled as WLTP.
    """
    status = classify_fuel(row.get("Ft"), row.get("Fm"), dataset_year)[1]
    if status not in ("supported", "unsupported"):
        return {}
    weighted = _code(row.get("Fm")) == "P"
    wltp = _number(row.get("Ewltp (g/km)", ""))
    if wltp is not None:
        return {"co2_wltp_weighted_combined_gpkm" if weighted else "co2_wltp_gpkm": wltp}
    nedc = _number(row.get("Enedc (g/km)", ""))
    if nedc is not None:
        return {"co2_nedc_weighted_combined_gpkm" if weighted else "co2_nedc_gpkm": nedc}
    return {}


def dataset_year_registration(dataset_year: int) -> dict[str, Any]:
    """The reporting year as an explicitly labelled proxy, never a first-registration date.

    EEA rows carry the year of registration reporting, not the vehicle's first
    registration date. ``registration.first_registration_date`` therefore stays
    absent; a calculation must take an evidenced date or an explicit scenario
    input instead (#228).
    """
    return {"dataset_year_proxy": {
        "dataset_year": dataset_year,
        "basis": "EEA reporting (dataset) year",
        "is_first_registration_date": False,
    }}


def statutory_reference_date(record: dict[str, Any]) -> tuple[date, str]:
    """The date statutory rules are evaluated at, and where it came from.

    An evidenced ``registration.first_registration_date`` wins; otherwise the
    labelled dataset-year proxy gives 1 January of the reporting year. The basis
    (``first_registration_date`` or ``dataset_year_proxy``) is returned so that a
    proxy is never reported as an actual registration date.
    """
    registration = record.get("registration") or {}
    evidenced = registration.get("first_registration_date")
    if isinstance(evidenced, str) and evidenced.strip():
        return date.fromisoformat(evidenced.strip()[:10]), "first_registration_date"
    proxy = registration.get("dataset_year_proxy") or {}
    year = proxy.get("dataset_year")
    if isinstance(year, bool) or not isinstance(year, int):
        raise ValueError("record has neither a first_registration_date nor a dataset_year_proxy")
    return date(year, 1, 1), "dataset_year_proxy"


def read_sample(path: Path) -> list[dict[str, str]]:
    lines = path.read_text(encoding="utf-8").splitlines()
    if not lines:
        raise ValueError("sample file is empty")
    header = lines[0].split("\t")
    if tuple(header) != COLUMNS:
        raise ValueError("unexpected source schema")
    records = []
    for line in lines[1:]:
        parts = (line.split("\t") + [""] * len(COLUMNS))[: len(COLUMNS)]
        if parts[1] != "AT" or not parts[0].isdigit():
            continue
        records.append(dict(zip(COLUMNS, parts)))
    return records


def map_record(row: dict[str, str], dataset_year: int = MODEL_YEAR) -> dict[str, Any]:
    """Map one EEA row to the CarAutopsy variant shape, omitting unknown fields."""
    powertrain = map_powertrain(row.get("Ft"), row.get("Fm"), dataset_year)
    make = row.get("Mh") or row.get("Man") or "Unknown"
    model = row.get("Mk") or row.get("MMS") or "unknown"
    variant = row.get("Ve") or row.get("Va") or row.get("T") or "variant"
    power_kw = _number(row.get("ep (KW)", ""))
    mass_in_running_order_kg = _number(row.get("m (kg)", ""))
    electric_wh_km = _number(row.get("z (Wh/km)", ""))
    test_mass_kg = _number(row.get("Mt", ""))

    identity: dict[str, Any] = {
        "make": make.strip(),
        "model": model.strip(),
    }
    if powertrain:
        identity["powertrain"] = powertrain
    vehicle_class = (row.get("Ct") or row.get("Cr") or "").strip().upper()
    if vehicle_class:
        identity["vehicle_class"] = vehicle_class
    if row.get("TAN", "").strip():
        identity["type_approval_number"] = row["TAN"].strip()

    result: dict[str, Any] = {
        "schema_version": "1.0.0",
        "variant_id": f"eea-{row['ID']}-{_slug(make)}-{_slug(model)}",
        "status": "draft",
        "identity": identity,
        "registration": dataset_year_registration(dataset_year),
        "provenance": {
            "confidence": "low",
            "sources": [{"source_id": "eea-co2-mrv", "url": "https://co2cars.apps.eea.europa.eu/"}],
        },
    }

    # EEA "m (kg)" is the mass in running order and "Mt" is the WLTP test mass.
    # Neither is the technically permissible maximum laden mass, and neither is
    # the registration Eigengewicht, so both map to fields that say what they
    # are. max_permissible_mass_kg stays absent because this source has no such
    # column, and own_weight_kg stays absent because deriving it by subtracting
    # a driver mass would fabricate a statutory motor-tax input. The readiness
    # gate rejects on those gaps by design; owner decision 2026-11-30.
    dimensions: dict[str, Any] = {}
    if mass_in_running_order_kg is not None:
        dimensions["mass_in_running_order_kg"] = mass_in_running_order_kg
    if test_mass_kg is not None:
        dimensions["test_mass_kg"] = test_mass_kg
    if dimensions:
        result["dimensions"] = dimensions

    performance: dict[str, Any] = {}
    if power_kw is not None and powertrain and powertrain != "bev":
        performance["combustion_engine_power_w"] = power_kw * 1000
    if power_kw is not None and powertrain == "bev":
        performance["electric_motor_continuous_power_w"] = power_kw * 1000
    if performance:
        result["performance"] = performance

    # Never relabel legacy NEDC values as WLTP, and never store a plug-in
    # hybrid's weighted value as a plain combined value.
    emissions = co2_fields(row, dataset_year)
    if emissions:
        result["emissions"] = emissions
    if electric_wh_km is not None:
        result["energy"] = {"consumption_wh_km": {"wltp_combined": electric_wh_km}}
    extensions = engine_extensions(row, dataset_year)
    if extensions:
        result["extensions"] = extensions
    if variant:
        result["variant_name"] = variant
    return result


def _present(record: dict[str, Any], path: str) -> bool:
    value: Any = record
    for part in path.split("."):
        if not isinstance(value, dict) or part not in value:
            return False
        value = value[part]
    return value is not None and value != ""


def validate_sample(sample_path: Path, *, with_taxes: bool = True) -> dict[str, Any]:
    rows = read_sample(sample_path)
    taxes = None
    if with_taxes:
        manifest = yaml.safe_load((ROOT / "country-packs" / "AT" / "manifest.yaml").read_text(encoding="utf-8"))
        taxes = manifest.get("taxes", manifest)
    records = [map_record(row) for row in rows]

    passed, rejected = 0, []
    for record in records:
        findings = validate_variant_readiness(record, taxes)
        if findings:
            rejected.append({"variant_id": record["variant_id"], "findings": findings})
        else:
            passed += 1

    coverage = {
        field: round(100 * sum(_present(record, field) for record in records) / len(records), 1)
        if records else 0.0
        for field in REQUIRED_FIELDS
    }
    reasons = Counter(
        finding
        for item in rejected
        for finding in item["findings"]
    )
    return {
        "source": "EEA CO2 passenger cars (public type-approval microdata)",
        "sample_file": str(sample_path.relative_to(ROOT)),
        "dataset_year": MODEL_YEAR,
        "sampled": len(rows),
        "passed": passed,
        "rejected": len(rejected),
        "statutory_rules_applied": with_taxes,
        "field_coverage_percent": coverage,
        "rejection_reasons": dict(sorted(reasons.items())),
        "rejected_records": rejected[:5],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--sample",
        default=str(ROOT / "docs" / "data-sources" / "sample" / "eea_at_2017_sample.tsv"),
        help="UTF-8 TSV sample of EEA microdata",
    )
    parser.add_argument("--no-taxes", action="store_true", help="run structural gate only")
    parser.add_argument("--json", action="store_true", help="emit JSON instead of a summary")
    args = parser.parse_args()

    report = validate_sample(Path(args.sample), with_taxes=not args.no_taxes)
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        print(f"source: {report['source']}")
        print(f"sampled: {report['sampled']} passed: {report['passed']} rejected: {report['rejected']}")
        print("field coverage %:")
        for field, value in report["field_coverage_percent"].items():
            print(f"  {field}: {value}")
        print("rejection reasons:")
        for reason, count in report["rejection_reasons"].items():
            print(f"  {count}x {reason}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
