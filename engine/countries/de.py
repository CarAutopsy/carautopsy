"""Germany (DE) country adapter: Kraftfahrzeugsteuer for Pkw and the HU schedule.

Statute text is retained under ``docs/evidence/de-tax-pack/retained-20261203/``;
rates live in ``country-packs/DE/taxes.yaml``. The pack is a draft, so
publication stays refused. Every unsupported case refuses; there is no
zero-tax fallback.

Supported: class M1 Pkw with a combustion engine (petrol: spark ignition;
diesel: compression ignition; hybrids hev/phev whose record states the ignition
type of the combustion engine) first registered from 2021-01-01 (§ 9 Abs. 1
Nr. 2 lit. c) or from 2010-06-04 to 2020-12-31 (lit. b, NEDC before 2018-09-01
and WLTP from then, § 18 Abs. 5), with the § 10b relief over a period; and
battery-electric (§ 9 Abs. 2) of any registration date up to 3,500 kg
permissible total weight. Refused: hybrids without an ignition type, first
registration before 2009-07-01, the § 18 Abs. 11 election window (2009-07-01 to
2010-06-03), a CO2 value of the wrong or an unstated measurement basis,
fractional CO2 values, missing displacement, other classes.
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
IGNITION_RATE_KEYS = {"spark": "rate_spark_ignition_eur", "compression": "rate_compression_ignition_eur"}
ICE_IGNITION = {"ice_petrol": "spark", "ice_diesel": "compression"}


def _required(mapping, path):
    return s.required(mapping, path, path, _PREFIX)


def _required_number(mapping, path):
    return s.required_number(mapping, path, path, _PREFIX)


def _first_registration(v):
    return s.first_registration_date(v, _PREFIX)[1]


def _optional(mapping, path):
    value = mapping
    for key in path.split("."):
        if not isinstance(value, dict) or key not in value:
            return None
        value = value[key]
    return value


def _ignition(v, t, pt):
    """Ignition type of a combustion-engined Pkw (§ 8 Nr. 1 lit. b)."""
    if pt in ICE_IGNITION:
        ignition = ICE_IGNITION[pt]
        stated = _optional(v, "extensions.ignition_type")
        if stated is not None and stated != ignition:
            raise ValueError(f"{_PREFIX}: extensions.ignition_type {stated!r} contradicts powertrain {pt!r}")
        return ignition
    hybrids = _rules(t).get("hybrids") or {}
    if pt not in (hybrids.get("powertrains") or []):
        raise ValueError(f"{_PREFIX}: powertrain {pt!r} unsupported")
    ignition = _required(v, hybrids["ignition_path"])
    if ignition not in IGNITION_RATE_KEYS:
        raise ValueError(f"{_PREFIX}: unsupported ignition type {ignition!r}")
    return ignition


def co2_for_basis(v, t, pt, basis):
    """CO2 g/km on ``basis`` ("nedc" or "wltp"); never another basis.

    The registration certificate value (field V.7) wins when present, but only
    with an explicitly stated basis equal to the required one. Otherwise the
    type-level value for the powertrain is used (weighted combined for phev).
    """
    rules = _rules(t)
    cert = rules["certificate_co2"]
    if _optional(v, cert["value_path"]) is not None:
        stated = _optional(v, cert["basis_path"])
        if stated not in ("nedc", "wltp"):
            raise ValueError(f"{_PREFIX}: {cert['value_path']} has no unambiguous measurement basis ({stated!r})")
        if stated != basis:
            raise ValueError(f"{_PREFIX}: {cert['value_path']} is {stated}, but this cohort requires {basis}")
        path = cert["value_path"]
    else:
        path = rules["co2_paths"][basis].get(pt)
        if path is None:
            raise ValueError(f"{_PREFIX}: no {basis} CO2 field for powertrain {pt!r}")
    co2 = _required_number(v, path)
    if co2 != int(co2):
        # No rounding rule for fractional g/km was found in §§ 9 or 11; refuse.
        raise ValueError(f"{_PREFIX}: fractional CO2 {co2} g/km has no retained rounding rule")
    return co2


def _displacement_tax(v, spec, ignition):
    displacement = _required_number(v, DISPLACEMENT_PATH)
    if displacement <= 0:
        raise ValueError(f"{_PREFIX}: {DISPLACEMENT_PATH} must be positive")
    units = math.ceil(displacement / spec["displacement_unit_cm3"])  # "oder einem Teil davon"
    return units * float(spec[IGNITION_RATE_KEYS[ignition]])


def _latest_from(entries, first, key):
    """Value of the last entry whose ``registered_from`` is on or before ``first``."""
    chosen = None
    for entry in entries:
        if date.fromisoformat(entry["registered_from"]) <= first:
            chosen = entry[key]
    return chosen


def measurement_basis(t, first):
    """CO2 measurement basis the statute applies to a first-registration date."""
    if first >= date.fromisoformat(_rules(t)["pkw_from_2021"]["registered_from"]):
        return "wltp"  # lit. c Satz 2: 715/2007 and 2017/1151
    spec = _rules(t)["pkw_2009_to_2020"]
    basis = _latest_from(spec["measurement_basis"], first, "basis")
    if basis is None:
        raise ValueError(f"{_PREFIX}: first registration {first} before 2009-07-01 is unsupported")
    return basis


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


def _lit_c_tax(v, t, ignition, co2):
    """§ 9 Abs. 1 Nr. 2 lit. c amount (stepwise CO2 bands above 95 g/km), unrounded."""
    spec = _rules(t)["pkw_from_2021"]
    tax = _displacement_tax(v, spec, ignition)
    lower = float(spec["co2_threshold_gkm"])  # charged only for grams "über 95"
    for band in spec["co2_bands"]:
        upper = band["up_to_gkm"]
        top = co2 if upper is None else min(co2, float(upper))
        if top > lower:
            tax += (top - lower) * float(band["rate_eur_per_gkm"])
        if upper is None or co2 <= upper:
            break
        lower = float(upper)
    return tax


def _lit_b_tax(v, t, ignition, co2, first):
    """§ 9 Abs. 1 Nr. 2 lit. b amount (flat EUR 2 per gram above the cohort threshold), unrounded."""
    spec = _rules(t)["pkw_2009_to_2020"]
    threshold = float(_latest_from(spec["co2_thresholds"], first, "gkm"))
    excess = max(0.0, co2 - threshold)
    return _displacement_tax(v, spec, ignition) + excess * float(spec["co2_rate_eur_per_gkm"])


def _combustion_cohort(t, first):
    """``"lit_c"`` or ``"lit_b"`` for a first-registration date; refuses other dates."""
    rules = _rules(t)
    if first >= date.fromisoformat(rules["pkw_from_2021"]["registered_from"]):
        return "lit_c"
    spec = rules["pkw_2009_to_2020"]
    if first < date.fromisoformat(spec["registered_from"]):
        raise ValueError(f"{_PREFIX}: first registration {first} before 2009-07-01 is unsupported")
    window = spec["holder_election_window"]
    if date.fromisoformat(window["from"]) <= first <= date.fromisoformat(window["to"]):
        raise ValueError(f"{_PREFIX}: first registration {first} is in the § 18 Abs. 11 window "
                         f"({window['from']} to {window['to']}); the holder's old § 3b election is unknown")
    return "lit_b"


def ice_annual_tax(v, t, exact=False):
    """§ 9 Abs. 1 Nr. 2 lit. b or c: Pkw with a piston engine (also hybrids), from 2010-06-04.

    Returns the Abs. 5 payable annual amount; ``exact=True`` returns the unrounded
    Jahressteuer that § 11 Abs. 4 prorates.
    """
    _require_m1(v)
    pt = _required(v, "identity.powertrain")
    first = _first_registration(v)
    cohort = _combustion_cohort(t, first)
    ignition = _ignition(v, t, pt)
    co2 = co2_for_basis(v, t, pt, measurement_basis(t, first))
    tax = _lit_c_tax(v, t, ignition, co2) if cohort == "lit_c" else _lit_b_tax(v, t, ignition, co2, first)
    return tax if exact else _floor_euro(tax)


def low_emission_relief(v, t):
    """``(annual_relief_eur, start, exclusive_end)`` under § 10b, or ``None``."""
    spec = _rules(t)["low_emission_relief"]
    pt = _required(v, "identity.powertrain")
    if pt == "bev":
        return None
    first = _first_registration(v)
    if not (date.fromisoformat(spec["registered_from"]) <= first <= date.fromisoformat(spec["registered_to"])):
        return None
    ignition = _ignition(v, t, pt)
    co2 = co2_for_basis(v, t, pt, "wltp")  # § 10b Abs. 2: determined per lit. c Satz 2
    if co2 > spec["max_co2_gkm"]:
        return None
    # Abs. 3: capped at the annual tax under lit. c (for CO2 <= 95 g/km that is the
    # displacement part, equal to the lit. b amount for 2020 registrations).
    cap = _floor_euro(_lit_c_tax(v, t, ignition, co2))
    relief = min(float(spec["annual_relief_eur"]), cap)
    latest = date.fromisoformat(spec["ends_at_latest"])
    end = min(s.anniversary(first, int(spec["years"])), date(latest.year + 1, 1, 1))
    return relief, first, end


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
    """Motor tax payable over ``[start, end)``, less § 3d exemption days and § 10b relief.

    The period is split into anniversary years (§ 11 Abs. 1: the tax is paid for one
    year). A fully taxed anniversary year costs the annual amount rounded down to whole
    euros (Abs. 5). A shorter taxed span is a period "nach Tagen berechnet" (Abs. 4):
    each day is 1/365 of the unrounded Jahressteuer, or 1/366 when any day of the span
    falls in a leap year (Abs. 4 Satz 2), and the payable amount is rounded down to whole
    euros (Abs. 5). The end day is not counted (half-open interval, § 9 Abs. 5). Each
    span is rounded on its own, as a separate payment would be. Splitting a long
    horizon into anniversary-year payments is a modelling convention; the amount for
    each span follows the statute. The § 10b relief (annual amount, capped under Abs. 3)
    reduces the Jahressteuer for the days it applies, so it is prorated and rounded
    together with the tax of the same span.
    """
    exact = annual_tax(v, t, exact=True)
    exempt_until = exemption_end(v, t) if _required(v, "identity.powertrain") == "bev" else None
    relief = low_emission_relief(v, t)
    total, year_start, k = 0.0, start, 0
    while year_start < end:
        k += 1
        year_end = min(s.anniversary(start, k), end)
        taxed_from = max(year_start, exempt_until) if exempt_until else year_start
        taxed_days = max(0, (year_end - taxed_from).days)
        if taxed_days:
            relief_days = 0
            if relief:
                amount, relief_from, relief_to = relief
                relief_days = max(0, (min(year_end, relief_to) - max(taxed_from, relief_from)).days)
            if taxed_from == s.anniversary(start, k - 1) and year_end == s.anniversary(start, k):
                days_in_year = (year_end - taxed_from).days  # a whole anniversary year: Abs. 1
            else:
                days_in_year = 366 if _spans_leap_year(taxed_from, year_end) else 365
            net = exact * taxed_days - (relief[0] * relief_days if relief else 0.0)
            total += _floor_euro(net / days_in_year)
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
