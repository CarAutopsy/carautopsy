"""Austria (AT) country adapter: NoVA and motorbezogene Versicherungssteuer.

Moved from ``scripts/tco_engine.py``; refusal messages are identical. Motor tax
rounds fractional kW, kg and g/km up (VersStG § 6 Abs. 10). Rates live in ``country-packs/AT/taxes.yaml``.
"""
import math
from datetime import date

from . import _statutory as s
from .base import CountryAdapter

_PREFIX = "Cannot calculate Austrian tax"


def _round_up_units(value):
    """VersStG 1953 § 6 Abs. 10: fractions of kg, kW and g/km are rounded up to whole units.

    The value is first rounded to 9 decimals so float noise from the W -> kW
    division (for example 110000 / 1000) cannot push a whole number up by one.
    """
    return float(math.ceil(round(value, 9)))


def _required(mapping, path, label):
    return s.required(mapping, path, label, _PREFIX)


def _required_number(mapping, path, label):
    return s.required_number(mapping, path, label, _PREFIX)


def _first_registration_year(v):
    return s.first_registration_date(v, _PREFIX)


def validate_config(d, i):
    paths = (
        "horizon_years_default", "annual_km_default", "tyres.replacement_interval_km",
        "tyres.average_cost_eur", "maintenance.bev_annual_eur", "maintenance.ice_annual_eur",
        "insurance_proxy.bev_annual_eur", "insurance_proxy.ice_annual_eur",
        "electricity.default_tariff_eur_kwh", "fuel.petrol_eur_l", "fuel.diesel_eur_l",
    )
    for path in paths:
        value = d
        for key in path.split("."):
            value = value.get(key) if isinstance(value, dict) else None
        if not isinstance(value, (int, float)) or isinstance(value, bool) or value < 0:
            raise ValueError(f"Invalid or missing Austria TCO config: {path}")
    for path in ("horizon_years_default", "annual_km_default", "tyres.replacement_interval_km"):
        value = d
        for key in path.split("."):
            value = value[key]
        if value <= 0:
            raise ValueError(f"Austria TCO config must be greater than zero: {path}")
    cost = (i.get("defaults") or {}).get("average_cost_eur")
    if not isinstance(cost, (int, float)) or isinstance(cost, bool) or cost < 0:
        raise ValueError("Invalid or missing Austria inspection config: defaults.average_cost_eur")


def nova(v, t):
    """One-time M1 NoVA; price must be explicitly VAT-exclusive and NoVA-exclusive."""
    pt = _required(v, "identity.powertrain", "identity.powertrain")
    rules = t.get("nova", {})
    if pt in rules.get("exemptions", []):
        return 0.0
    vehicle_class = _required(v, "identity.vehicle_class", "identity.vehicle_class")
    if vehicle_class != "M1":
        raise ValueError(f"NoVA calculation unsupported for vehicle class {vehicle_class}")
    year, _ = _first_registration_year(v)
    if year == 2025 and _first_registration_year(v)[1] < date(2025, 7, 1):
        raise ValueError("NoVA rules unavailable before 2025-07-01")
    schedule = rules.get("annual_rules", {}).get(year)
    if not schedule:
        raise ValueError(f"NoVA rules unavailable for first-registration year {year}")
    co2_path = "emissions.co2_wltp_weighted_combined_gpkm" if pt == "phev" else "emissions.co2_wltp_gpkm"
    co2 = _required_number(v, co2_path, co2_path)
    base = _required_number(v, "offers.0.purchase_price_excl_vat_eur", "offers[0].purchase_price_excl_vat_eur")
    if base <= 0 or co2 < 0:
        raise ValueError("Cannot calculate NoVA: price and CO2 must be positive/non-negative")
    rate = s.round_half_up((co2 - float(schedule["co2_deduction_gkm"])) / float(schedule["divisor"]))
    rate = max(int(schedule.get("min_percentage", 0)), min(int(schedule["max_percentage"]), rate))
    malus = max(0.0, co2 - float(schedule["malus_threshold_gkm"])) * float(schedule["malus_eur_per_gkm"])
    return round(max(0.0, base * rate / 100.0 + malus - float(schedule["fixed_deduction_eur"])), 2)


def motor_monthly(v, t):
    """M1 monthly motorbezogene Versicherungssteuer, selected by first-registration date."""
    pt = _required(v, "identity.powertrain", "identity.powertrain")
    vehicle_class = _required(v, "identity.vehicle_class", "identity.vehicle_class")
    if vehicle_class != "M1":
        raise ValueError(f"Motorbezogene Versicherungssteuer unsupported for vehicle class {vehicle_class}")
    year, first_date = _first_registration_year(v)
    max_mass = _required_number(v, "dimensions.max_permissible_mass_kg", "dimensions.max_permissible_mass_kg")
    if max_mass > 3500:
        raise ValueError("Motorbezogene Versicherungssteuer M1 calculation supports only vehicles up to 3,500 kg")
    rules = t.get("motorbezogene_versicherungssteuer", {})
    if pt == "bev":
        spec = rules["bev_m1"]
        power_kw = _required_number(v, "performance.electric_motor_continuous_power_w", "performance.electric_motor_continuous_power_w") / 1000
        weight_kg = _required_number(v, "dimensions.own_weight_kg", "dimensions.own_weight_kg")
        if power_kw < 0 or weight_kg < 0:
            raise ValueError("BEV tax inputs must be non-negative")
        power_kw, weight_kg = _round_up_units(power_kw), _round_up_units(weight_kg)
        power_taxable = max(float(spec["power"]["minimum_taxable_kw"]), power_kw - float(spec["power"]["deduction_kw"]))
        weight_taxable = max(float(spec["weight"]["minimum_taxable_kg"]), weight_kg - float(spec["weight"]["deduction_kg"]))
        return round(
            s.tiered(power_taxable, spec["power"]["tiers"], "up_to_kw", "rate_eur_per_kw") +
            s.tiered(weight_taxable, spec["weight"]["tiers"], "up_to_kg", "rate_eur_per_kg"), 2
        )
    if pt in ("ice_petrol", "ice_diesel", "hev", "phev"):
        kind = "phev" if pt == "phev" else "ice"
        schedule = rules.get("annual_rules", {}).get(year, {}).get(kind)
        if not schedule:
            raise ValueError(f"Motor-tax {kind.upper()} rules unavailable for first-registration year {year}")
        power_kw = _required_number(v, "performance.combustion_engine_power_w", "performance.combustion_engine_power_w") / 1000
        co2_path = "emissions.co2_wltp_weighted_combined_gpkm" if kind == "phev" else "emissions.co2_wltp_gpkm"
        co2 = _required_number(v, co2_path, co2_path)
        power_kw, co2 = _round_up_units(power_kw), _round_up_units(co2)
        taxable_kw = max(float(schedule["minimum_taxable_kw"]), power_kw - float(schedule["power_deduction_kw"]))
        taxable_co2 = max(float(schedule["minimum_taxable_gpkm"]), co2 - float(schedule["co2_deduction_gpkm"]))
        return round((taxable_kw + taxable_co2) * float(schedule["rate_eur"]), 2)
    raise ValueError(f"Motor-tax rules unsupported for powertrain {pt!r}; refusing zero-tax fallback")


def assert_tax_pack_publishable(taxes):
    """Require explicit statutory verification before any production publication."""
    status = taxes.get("status")
    if status != "verified":
        raise ValueError(f"Austria tax pack status is {status!r}; publication requires status 'verified'")
    if not taxes.get("nova", {}).get("annual_rules"):
        raise ValueError("Austria NoVA annual_rules are missing; publication refused")
    motor = taxes.get("motorbezogene_versicherungssteuer", {})
    if not motor.get("bev_m1") or not motor.get("annual_rules"):
        raise ValueError("Austria motor-tax schedules are incomplete; publication refused")


class AustriaAdapter(CountryAdapter):
    code = "AT"
    name = "Austria"

    def validate_config(self, defaults, inspections):
        validate_config(defaults, inspections)

    def one_off_taxes(self, vehicle, taxes):
        return nova(vehicle, taxes)

    def recurring_tax_monthly(self, vehicle, taxes):
        return motor_monthly(vehicle, taxes)

    def assert_publishable(self, taxes):
        assert_tax_pack_publishable(taxes)
