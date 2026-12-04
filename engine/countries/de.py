"""Germany (DE) country adapter: Kraftfahrzeugsteuer for Pkw and the HU schedule.

Statute text is retained under ``docs/evidence/de-tax-pack/retained-20261203/``;
rates live in ``country-packs/DE/taxes.yaml``. The pack is a draft, so
publication stays refused. Every unsupported case refuses; there is no
zero-tax fallback.

Supported: class M1 Pkw; petrol (spark ignition) and diesel (compression
ignition) first registered from 2021-01-01; battery-electric (§ 9 Abs. 2) of any
registration date up to 3,500 kg permissible total weight. Refused: hybrids
(engine type not in the record), earlier ICE cohorts, fractional CO2 values,
missing displacement, other classes.
"""
import calendar
from datetime import date, timedelta
import math

from engine import provenance as prov

from . import _statutory as s
from .base import CountryAdapter

_PREFIX = "Cannot calculate German vehicle tax"
_HU_PREFIX = "Cannot schedule German HU inspections"

DEFAULTS_PROVENANCE_PATHS = (
    "tyres.replacement_interval_km", "tyres.average_cost_eur",
    "maintenance.bev_annual_eur", "maintenance.ice_annual_eur",
    "insurance_proxy.bev_annual_eur", "insurance_proxy.ice_annual_eur",
    "electricity.default_tariff_eur_kwh", "fuel.petrol_eur_l", "fuel.diesel_eur_l",
)
INSPECTIONS_PROVENANCE_PATHS = (
    "rules.intervals_months", "defaults.average_cost_eur", "defaults.reinspection_cost_eur",
)
DISPLACEMENT_PATH = "extensions.engine_displacement_cm3"


def _required(mapping, path):
    return s.required(mapping, path, path, _PREFIX)


def _required_number(mapping, path):
    return s.required_number(mapping, path, path, _PREFIX)


def _first_registration(v):
    return s.first_registration_date(v, _PREFIX)[1]


def _require_m1(v):
    vehicle_class = _required(v, "identity.vehicle_class")
    if vehicle_class != "M1":
        raise ValueError(f"{_PREFIX}: unsupported vehicle class {vehicle_class}")


def validate_config(d, i):
    for path in ("horizon_years_default", "annual_km_default") + DEFAULTS_PROVENANCE_PATHS:
        value = d
        for key in path.split("."):
            value = value.get(key) if isinstance(value, dict) else None
        if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value) or value < 0:
            raise ValueError(f"Invalid or missing Germany TCO config: {path}")
    for path in ("horizon_years_default", "annual_km_default", "tyres.replacement_interval_km"):
        value = d
        for key in path.split("."):
            value = value[key]
        if value <= 0:
            raise ValueError(f"Germany TCO config must be greater than zero: {path}")
    if not float(d["horizon_years_default"]).is_integer():
        raise ValueError("Germany TCO config must be a whole number of years: horizon_years_default")
    for field in ("average_cost_eur", "reinspection_cost_eur"):
        cost = (i.get("defaults") or {}).get(field)
        if not isinstance(cost, (int, float)) or isinstance(cost, bool) or not math.isfinite(cost) or cost < 0:
            raise ValueError(f"Invalid or missing Germany inspection config: defaults.{field}")
    intervals = (i.get("rules") or {}).get("intervals_months")
    if (not isinstance(intervals, list) or not intervals
            or any(isinstance(n, bool) or not isinstance(n, int) or n <= 0 for n in intervals)):
        raise ValueError("Invalid or missing Germany inspection config: rules.intervals_months")
    source_ids = lambda doc: [src.get("id") for src in doc.get("sources") or [] if isinstance(src, dict)]  # noqa: E731
    prov.validate_entries(d, DEFAULTS_PROVENANCE_PATHS, "Germany defaults", source_ids(d))
    prov.validate_entries(i, INSPECTIONS_PROVENANCE_PATHS, "Germany inspections", source_ids(i))
    if prov.class_of(i, "rules.intervals_months") != prov.STATUTORY:
        raise ValueError("Germany HU intervals must be STATUTORY with a retained source")


def _rules(t):
    rules = t.get("kraftstg")
    if not isinstance(rules, dict):
        raise ValueError(f"{_PREFIX}: kraftstg rules are missing from the pack")
    return rules


def _floor_euro(amount):
    """§ 11 Abs. 5: round the tax due down to whole euros (tolerating float noise)."""
    return float(math.floor(round(amount, 6)))


def ice_annual_tax(v, t, exact=False):
    """§ 9 Abs. 1 Nr. 2 lit. c: Pkw with piston engine, first registered from 2021-01-01.

    Returns the Abs. 5 payable annual amount; ``exact=True`` returns the unrounded
    Jahressteuer that § 11 Abs. 4 prorates.
    """
    _require_m1(v)
    pt = _required(v, "identity.powertrain")
    spec = _rules(t)["pkw_from_2021"]
    first = _first_registration(v)
    if first < date.fromisoformat(spec["registered_from"]):
        raise ValueError(f"{_PREFIX}: first registration {first} before 2021-01-01 is unsupported")
    if pt == "ice_petrol":
        rate = float(spec["rate_spark_ignition_eur"])
    elif pt == "ice_diesel":
        rate = float(spec["rate_compression_ignition_eur"])
    else:
        raise ValueError(f"{_PREFIX}: powertrain {pt!r} unsupported (engine type not in the record)")
    displacement = _required_number(v, DISPLACEMENT_PATH)
    co2 = _required_number(v, "emissions.co2_wltp_gpkm")
    if displacement <= 0:
        raise ValueError(f"{_PREFIX}: {DISPLACEMENT_PATH} must be positive")
    if co2 != int(co2):
        # No rounding rule for fractional g/km was found in §§ 9 or 11; refuse.
        raise ValueError(f"{_PREFIX}: fractional CO2 {co2} g/km has no retained rounding rule")
    units = math.ceil(displacement / spec["displacement_unit_cm3"])  # "oder einem Teil davon"
    tax = units * rate
    lower = float(spec["co2_threshold_gkm"])  # charged only for grams "über 95"
    for band in spec["co2_bands"]:
        upper = band["up_to_gkm"]
        top = co2 if upper is None else min(co2, float(upper))
        if top > lower:
            tax += (top - lower) * float(band["rate_eur_per_gkm"])
        if upper is None or co2 <= upper:
            break
        lower = float(upper)
    return tax if exact else _floor_euro(tax)


def electric_annual_tax(v, t, exact=False):
    """§ 9 Abs. 1 Nr. 3 with the 50 % reduction of Abs. 2, before any § 3d exemption.

    ``exact=True`` returns the unrounded Jahressteuer (see ``ice_annual_tax``).
    """
    _require_m1(v)
    spec = _rules(t)["electric_weight"]
    weight = _required_number(v, "dimensions.max_permissible_mass_kg")
    if weight <= 0 or weight > spec["max_total_weight_kg"]:
        raise ValueError(f"{_PREFIX}: permissible total weight {weight} kg outside 0-3,500 kg")
    unit = spec["weight_unit_kg"]
    tax = 0.0
    for k in range(math.ceil(weight / unit)):
        lower = k * unit  # a started unit takes the tier its lower bound falls in ("über 2 000 kg")
        tier = next(tr for tr in spec["tiers"] if lower < tr["up_to_kg"])
        tax += float(tier["rate_eur_per_unit"])
    tax *= 1 - float(spec["reduction_percent"]) / 100
    return tax if exact else _floor_euro(tax)


def exemption_end(v, t):
    """Exclusive end of the § 3d exemption, or ``None`` when none applies."""
    spec = _rules(t)["electric_exemption"]
    first = _first_registration(v)
    if not (date.fromisoformat(spec["registered_from"]) <= first <= date.fromisoformat(spec["registered_to"])):
        return None
    latest = date.fromisoformat(spec["ends_at_latest"])
    return min(s.anniversary(first, int(spec["years"])), date(latest.year + 1, 1, 1))


def annual_tax(v, t, exact=False):
    pt = _required(v, "identity.powertrain")
    return electric_annual_tax(v, t, exact) if pt == "bev" else ice_annual_tax(v, t, exact)


def _spans_leap_year(first, end):
    """True when a day of ``[first, end)`` falls in a leap year (§ 11 Abs. 4 Satz 2)."""
    return any(calendar.isleap(year) for year in range(first.year, (end - timedelta(days=1)).year + 1))


def tax_for_period(v, t, start, end):
    """Motor tax payable over ``[start, end)``, excluding § 3d exemption days.

    The period is split into anniversary years (§ 11 Abs. 1: the tax is paid for one
    year). A fully taxed anniversary year costs the annual amount rounded down to whole
    euros (Abs. 5). A shorter taxed span is a period "nach Tagen berechnet" (Abs. 4):
    each day is 1/365 of the unrounded Jahressteuer, or 1/366 when any day of the span
    falls in a leap year (Abs. 4 Satz 2), and the payable amount is rounded down to whole
    euros (Abs. 5). The end day is not counted (half-open interval, § 9 Abs. 5). Each
    span is rounded on its own, as a separate payment would be. Splitting a long
    horizon into anniversary-year payments is a modelling convention; the amount for
    each span follows the statute.
    """
    annual = annual_tax(v, t)
    exact = annual_tax(v, t, exact=True)
    exempt_until = exemption_end(v, t) if _required(v, "identity.powertrain") == "bev" else None
    total, year_start, k = 0.0, start, 0
    while year_start < end:
        k += 1
        year_end = min(s.anniversary(start, k), end)
        taxed_from = max(year_start, exempt_until) if exempt_until else year_start
        taxed_days = max(0, (year_end - taxed_from).days)
        if taxed_days:
            if taxed_from == s.anniversary(start, k - 1) and year_end == s.anniversary(start, k):
                total += annual
            else:
                days_in_year = 366 if _spans_leap_year(taxed_from, year_end) else 365
                total += _floor_euro(exact * taxed_days / days_in_year)
        year_start = year_end
    return round(total, 2)


def assert_tax_pack_publishable(taxes):
    status = taxes.get("status")
    if status != "verified":
        raise ValueError(f"Germany tax pack status is {status!r}; publication requires status 'verified'")
    if (taxes.get("one_off") or {}).get("status") != "VERIFIED":
        raise ValueError("Germany one-off charges are unverified; publication refused")


class GermanyAdapter(CountryAdapter):
    code = "DE"
    name = "Germany"

    def validate_config(self, defaults, inspections):
        validate_config(defaults, inspections)

    def one_off_taxes(self, vehicle, taxes):
        one_off = taxes.get("one_off") or {}
        amount = one_off.get("registration_tax_eur")
        if isinstance(amount, bool) or not isinstance(amount, (int, float)) or amount != 0:
            raise ValueError(f"{_PREFIX}: one_off.registration_tax_eur must be explicitly 0")
        return 0.0

    def recurring_tax_monthly(self, vehicle, taxes):
        """Steady-state monthly tax, i.e. after any § 3d exemption has ended."""
        return round(annual_tax(vehicle, taxes) / 12, 2)

    def recurring_tax_for_period(self, vehicle, taxes, start, end):
        return tax_for_period(vehicle, taxes, start, end)

    def tax_provenance(self, taxes):
        one_off = prov.STATUTORY if (taxes.get("one_off") or {}).get("status") == "VERIFIED" else prov.UNSOURCED_DEFAULT
        return {"nova": one_off, "motor_tax": prov.STATUTORY}

    def assert_publishable(self, taxes):
        assert_tax_pack_publishable(taxes)

    def first_registration(self, vehicle):
        return _first_registration(vehicle)

    def inspection_due_dates(self, vehicle, inspections, start, end):
        _require_m1(vehicle)
        first = _first_registration(vehicle)
        return s.periodic_due_dates(first, start or first, end, inspections["rules"]["intervals_months"],
                                    s.add_months, _HU_PREFIX)
