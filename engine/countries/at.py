"""Austria (AT) country adapter: NoVA and motorbezogene Versicherungssteuer.

Moved from ``scripts/tco_engine.py``; refusal messages are identical. Motor tax
rounds fractional kW, kg and g/km up (VersStG § 6 Abs. 10). Rates live in ``country-packs/AT/taxes.yaml``.
"""
import math
from calendar import monthrange
from collections.abc import Mapping
from datetime import date, datetime, timedelta
from decimal import Decimal
import re
from urllib.parse import parse_qs, urlsplit

from engine import provenance as prov

from . import _statutory as s
from ._statutory import anniversary  # noqa: F401  (re-exported for tests)
from .base import CountryAdapter

_PREFIX = "Cannot calculate Austrian tax"
_BEV_MOTOR_TAX_START = date(2025, 4, 1)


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


#: Cost fields in ``defaults.yaml`` that must carry a provenance entry (#209).
#: ``horizon_years_default`` and ``annual_km_default`` are scenario parameters,
#: not cost assumptions, and are deliberately excluded.
DEFAULTS_PROVENANCE_PATHS = (
    "tyres.replacement_interval_km", "tyres.average_cost_eur",
    "maintenance.bev_annual_eur", "maintenance.ice_annual_eur",
    "insurance_proxy.bev_annual_eur", "insurance_proxy.ice_annual_eur",
    "electricity.default_tariff_eur_kwh", "fuel.petrol_eur_l", "fuel.diesel_eur_l",
)
INSPECTIONS_PROVENANCE_PATHS = (
    "rules.intervals_years", "defaults.average_cost_eur", "defaults.average_cost_min_eur",
    "defaults.average_cost_max_eur", "defaults.reinspection_cost_eur",
)


#: KFG 1967 § 57a Abs. 3 Z 3 lit. a sublit. bb (M1): 3 years, then 2, then
#: yearly. A STATUTORY ``rules.intervals_years`` must encode exactly this.
SECTION_57A_M1_INTERVALS = (3, 2, 1)
#: The only source a STATUTORY § 57a schedule may cite: the retained KFG text.
SECTION_57A_SOURCE_ID = "at-kfg-57a"
#: ...and it must point at the official RIS law text of KFG 1967 § 57a, either
#: as the NormDokument query (Gesetzesnummer 10011384, Paragraf 57a) or as the
#: ELI printed in the retained text (/eli/bgbl/1967/267/P57a[/NOR...]).
SECTION_57A_SOURCE_HOST = "www.ris.bka.gv.at"
SECTION_57A_SOURCE_HOSTS = frozenset({"www.ris.bka.gv.at", "ris.bka.gv.at"})
KFG_GESETZESNUMMER = "10011384"
_SECTION_57A_ELI = re.compile(r"/eli/bgbl/1967/267/P57a(?:/NOR\d+)?/?")
#: DNS hostname: dot-separated LDH labels (letters, digits, inner hyphens).
_HOST_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")


def _is_dns_hostname(host):
    labels = host.split(".")
    return (len(labels) >= 2 and all(_HOST_LABEL.fullmatch(label) for label in labels)
            and not labels[-1].isdigit())  # an all-digit last label is an IPv4 literal, not DNS


def _is_section_57a_ris_url(url):
    """True only for an https RIS URL that identifies KFG 1967 § 57a itself."""
    if not isinstance(url, str):
        return False
    parsed = urlsplit(url)
    if parsed.scheme != "https" or parsed.hostname not in SECTION_57A_SOURCE_HOSTS:
        return False
    if parsed.port is not None or parsed.username is not None or parsed.fragment:
        return False
    if parsed.path == "/NormDokument.wxe":
        q = parse_qs(parsed.query, keep_blank_values=True)
        return (q.get("Gesetzesnummer") == [KFG_GESETZESNUMMER] and q.get("Paragraf") == ["57a"]
                and q.get("Abfrage") == ["Bundesnormen"])
    return not parsed.query and bool(_SECTION_57A_ELI.fullmatch(parsed.path))


def _is_declared_source(src):
    """A source needs an id, an http(s) url and an ISO ``retrieved`` date."""
    if not isinstance(src, dict):
        return False
    sid, url, retrieved = src.get("id"), src.get("url"), src.get("retrieved")
    if not (isinstance(sid, str) and sid.strip()):
        return False
    if not isinstance(url, str):
        return False
    parsed = urlsplit(url)
    try:
        host, port = parsed.hostname, parsed.port  # .port raises on '443x' / out of range
    except ValueError:
        return False
    if port == 0 or parsed.netloc.endswith(":"):
        return False
    if parsed.scheme not in ("https", "http") or not host or not _is_dns_hostname(host):
        return False
    if not (isinstance(retrieved, str) and len(retrieved) == 10):
        return False
    try:
        date.fromisoformat(retrieved)
    except ValueError:
        return False
    return True


def _source_ids(doc):
    """Ids of declared sources; stubs without an http(s) url and ISO date are not sources."""
    return [src["id"] for src in doc.get("sources") or [] if _is_declared_source(src)]


def _is_statutory_57a_m1(intervals):
    head = list(SECTION_57A_M1_INTERVALS)
    return (len(intervals) >= len(head) and intervals[:len(head)] == head
            and all(n == 1 for n in intervals[len(head):]))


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
        if (not isinstance(value, (int, float)) or isinstance(value, bool)
                or not s.is_finite_number(value) or value < 0):
            raise ValueError(f"Invalid or missing Austria TCO config: {path}")
    for path in ("horizon_years_default", "annual_km_default", "tyres.replacement_interval_km"):
        value = d
        for key in path.split("."):
            value = value[key]
        if value <= 0:
            raise ValueError(f"Austria TCO config must be greater than zero: {path}")
    if not float(d["horizon_years_default"]).is_integer():
        raise ValueError("Austria TCO config must be a whole number of years: horizon_years_default")
    for key in ("average_cost_eur", "average_cost_min_eur", "average_cost_max_eur", "reinspection_cost_eur"):
        cost = (i.get("defaults") or {}).get(key)
        if (not isinstance(cost, (int, float)) or isinstance(cost, bool)
                or not s.is_finite_number(cost) or cost < 0):
            raise ValueError(f"Invalid or missing Austria inspection config: defaults.{key}")
    dflt = i["defaults"]
    if not dflt["average_cost_min_eur"] <= dflt["average_cost_eur"] <= dflt["average_cost_max_eur"]:
        raise ValueError("Austria inspection config must satisfy average_cost_min_eur <= average_cost_eur <= average_cost_max_eur")
    intervals = (i.get("rules") or {}).get("intervals_years")
    if (not isinstance(intervals, list) or not intervals
            or any(isinstance(n, bool) or not isinstance(n, int) or n <= 0 for n in intervals)):
        raise ValueError("Invalid or missing Austria inspection config: rules.intervals_years")
    prov.validate_entries(d, DEFAULTS_PROVENANCE_PATHS, "Austria defaults", _source_ids(d))
    prov.validate_entries(i, INSPECTIONS_PROVENANCE_PATHS, "Austria inspections", _source_ids(i))
    if prov.class_of(i, "rules.intervals_years") != prov.STATUTORY:
        raise ValueError("Austria § 57a intervals must be STATUTORY with a retained source")
    if i["provenance"]["rules.intervals_years"].get("source_id") != SECTION_57A_SOURCE_ID:
        raise ValueError(f"Austria § 57a intervals must cite the retained KFG source {SECTION_57A_SOURCE_ID!r}")
    kfg = [src for src in i.get("sources") or [] if isinstance(src, dict) and src.get("id") == SECTION_57A_SOURCE_ID]
    if len(kfg) != 1 or not _is_section_57a_ris_url(kfg[0].get("url")):
        raise ValueError(f"Austria § 57a source {SECTION_57A_SOURCE_ID!r} must point at the RIS law text "
                         f"of KFG 1967 § 57a ({SECTION_57A_SOURCE_HOST} NormDokument Gesetzesnummer="
                         f"{KFG_GESETZESNUMMER}&Paragraf=57a, or ELI /eli/bgbl/1967/267/P57a)")
    if not _is_statutory_57a_m1(intervals):
        raise ValueError("Austria § 57a intervals contradict KFG § 57a Abs. 3 Z 3 (M1 requires [3, 2, 1, ...])")
    for doc, paths, label in ((d, DEFAULTS_PROVENANCE_PATHS, "defaults"),
                              (i, INSPECTIONS_PROVENANCE_PATHS[1:], "inspections")):
        for path in paths:
            if prov.class_of(doc, path) == prov.STATUTORY:
                raise ValueError(f"Austria {label} cost {path} is a market or placeholder value and may not be STATUTORY")


def section_57a_due_dates(first_registration, start, end, intervals_years):
    """Modelled § 57a due dates in the half-open period ``[start, end)``.

    KFG 1967 § 57a Abs. 3 Z 3 lit. a sublit. bb (M1): due three years after
    first registration, two years after the first inspection, then yearly.
    ``intervals_years`` comes from the pack (``[3, 2, 1, ...]``); its last
    value repeats. Due points are anchored on first-registration anniversaries.

    Half-open counting is a modelling convention that attributes each modelled
    due date to exactly one ownership period. It is not a statement about who
    is legally obliged to have the inspection done, or when it is actually
    carried out (the Z 3 window runs from the start of the preceding month to
    the end of the fourth month after the due date).
    """
    return s.periodic_due_dates(first_registration, start, end, intervals_years, anniversary,
                                "Cannot schedule § 57a inspections")


def select_at_offer(v, *, required=False):
    """Return the unique Austrian euro offer, if one is available."""
    offers = v.get("offers")
    matches = [
        offer for offer in offers
        if isinstance(offer, dict) and offer.get("currency") == "EUR"
        and offer.get("country", offer.get("market")) == "AT"
        and offer.get("market", "AT") == "AT"
    ] if isinstance(offers, list) else []
    if len(matches) > 1 or (required and not matches):
        raise ValueError(f"{_PREFIX}: expected exactly one AT/EUR offer, found {len(matches)}")
    if not matches:
        return None
    offer = matches[0]
    if offer.get("list_price_minor") is not None:
        _required_number(offer, "list_price_minor", "AT/EUR offer list_price_minor")
    return offer


def nova_price_base(v):
    return _nova_price_base(select_at_offer(v, required=True))


def _nova_price_base(offer):
    base = _required_number(offer, "purchase_price_excl_vat_eur", "AT/EUR offer purchase_price_excl_vat_eur")
    if base <= 0:
        raise ValueError("Cannot calculate NoVA: price and CO2 must be positive/non-negative")
    return base


def nova(v, t):
    """One-time M1 NoVA; price must be explicitly VAT-exclusive and NoVA-exclusive."""
    return _nova_and_offer(v, t)[0]


def _nova_tariff_date(offer, registration_date):
    """Return the tariff date and whether it was selected by the midyear election."""
    if "nova_transaction" not in offer:
        return registration_date, False
    transaction = offer["nova_transaction"]
    if not isinstance(transaction, Mapping):
        raise ValueError("nova_transaction must be a mapping")

    kind = transaction.get("kind")
    if not isinstance(kind, str) or kind not in {
        "domestic_delivery",
        "intra_eu_acquisition",
    }:
        raise ValueError("Invalid NoVA transaction kind")

    event_date = s.parse_iso_date(transaction.get("taxable_event_date"))
    if event_date is None:
        raise ValueError("nova_transaction requires a valid taxable_event_date")

    elect_prior_year = transaction.get("elect_prior_year", False)
    elect_midyear_2025 = transaction.get("elect_midyear_2025", False)
    if not isinstance(elect_prior_year, bool):
        raise ValueError("elect_prior_year must be a bool")
    if not isinstance(elect_midyear_2025, bool):
        raise ValueError("elect_midyear_2025 must be a bool")
    if elect_prior_year and elect_midyear_2025:
        raise ValueError("NoVA elections are mutually exclusive")
    if not (elect_prior_year or elect_midyear_2025):
        return event_date, False

    contract_date = s.parse_iso_date(transaction.get("contract_date"))
    qualifying_contract = (
        contract_date is not None
        and transaction.get("contract_written") is True
        and transaction.get("contract_irrevocable") is True
    )
    if elect_midyear_2025:
        if (
            not qualifying_contract
            or contract_date >= date(2025, 7, 1)
            or not date(2025, 7, 1) <= event_date < date(2025, 12, 31)
        ):
            raise ValueError(
                "Midyear 2025 NoVA election requires an irrevocable written contract "
                "before July 1, 2025 and a qualifying taxable event from July 1 "
                "through December 30, 2025"
            )
        return date(2025, 6, 30), True

    prior_year = event_date.year - 1
    if (
        not qualifying_contract
        or contract_date.year != prior_year
        or contract_date >= date(prior_year, 12, 1)
        or event_date >= date(event_date.year, 4, 1)
    ):
        raise ValueError("Prior-year NoVA election requires an irrevocable written contract before December 1 "
                         "of the prior year and a taxable event before April 1")
    return date(prior_year, 12, 31), False


def _nova_and_offer(v, t):
    pt = _required(v, "identity.powertrain", "identity.powertrain")
    rules = t.get("nova", {})
    if pt in rules.get("exemptions", []):
        return 0.0, None
    vehicle_class = _required(v, "identity.vehicle_class", "identity.vehicle_class")
    if vehicle_class != "M1":
        raise ValueError(f"NoVA calculation unsupported for vehicle class {vehicle_class}")
    _, registration_date = _first_registration_year(v)
    offer = select_at_offer(v, required=True)
    tariff_date, is_midyear_election = _nova_tariff_date(offer, registration_date)
    year = tariff_date.year
    if is_midyear_election:
        schedule = rules.get("midyear_2025_prior_rules")
        if not schedule:
            raise ValueError("Midyear 2025 NoVA rules unavailable")
    else:
        if year == 2025 and tariff_date < date(2025, 7, 1):
            raise ValueError("NoVA rules unavailable before 2025-07-01")
        schedule = rules.get("annual_rules", {}).get(year)
        if not schedule:
            if "nova_transaction" in offer:
                raise ValueError(f"NoVA rules unavailable for tariff year {year}")
            raise ValueError(f"NoVA rules unavailable for first-registration year {year}")
    co2_path = "emissions.co2_wltp_weighted_combined_gpkm" if pt == "phev" else "emissions.co2_wltp_gpkm"
    co2 = _required_number(v, co2_path, co2_path)
    base = _nova_price_base(offer)
    rate = s.round_half_up((co2 - float(schedule["co2_deduction_gkm"])) / float(schedule["divisor"]))
    rate = max(int(schedule.get("min_percentage", 0)), min(int(schedule["max_percentage"]), rate))
    malus = max(0.0, co2 - float(schedule["malus_threshold_gkm"])) * float(schedule["malus_eur_per_gkm"])
    tax = round(max(0.0, base * rate / 100.0 + malus - float(schedule["fixed_deduction_eur"])), 2)
    return tax, offer


def motor_monthly(v, t, *, as_of=None):
    """Monthly rate on the coverage date, or the tariff rate if undated."""
    if as_of is not None and (not isinstance(as_of, date) or isinstance(as_of, datetime)):
        raise ValueError("Motor-tax coverage requires a date")
    return s.round_half_up(_motor_monthly_rate(v, t, as_of) * 100) / 100


def _motor_monthly_rate(v, t, as_of):
    pt = _required(v, "identity.powertrain", "identity.powertrain")
    vehicle_class = _required(v, "identity.vehicle_class", "identity.vehicle_class")
    if vehicle_class != "M1":
        raise ValueError(f"Motorbezogene Versicherungssteuer unsupported for vehicle class {vehicle_class}")
    year, _ = _first_registration_year(v)
    max_mass = _required_number(v, "dimensions.max_permissible_mass_kg", "dimensions.max_permissible_mass_kg")
    if max_mass > 3500:
        raise ValueError("Motorbezogene Versicherungssteuer M1 calculation supports only vehicles up to 3,500 kg")
    rules = t.get("motorbezogene_versicherungssteuer", {})
    if pt == "bev":
        if as_of is not None and as_of < _BEV_MOTOR_TAX_START:
            return Decimal(0)
        spec = rules["bev_m1"]
        power_kw = _required_number(v, "performance.electric_motor_continuous_power_w", "performance.electric_motor_continuous_power_w") / 1000
        weight_kg = _required_number(v, "dimensions.own_weight_kg", "dimensions.own_weight_kg")
        if power_kw < 0 or weight_kg < 0:
            raise ValueError("BEV tax inputs must be non-negative")
        power_kw, weight_kg = _round_up_units(power_kw), _round_up_units(weight_kg)
        power_taxable = max(float(spec["power"]["minimum_taxable_kw"]), power_kw - float(spec["power"]["deduction_kw"]))
        weight_taxable = max(float(spec["weight"]["minimum_taxable_kg"]), weight_kg - float(spec["weight"]["deduction_kg"]))
        return (
            s.tiered(power_taxable, spec["power"]["tiers"], "up_to_kw", "rate_eur_per_kw") +
            s.tiered(weight_taxable, spec["weight"]["tiers"], "up_to_kg", "rate_eur_per_kg")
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
        return Decimal(str(taxable_kw + taxable_co2)) * Decimal(str(schedule["rate_eur"]))
    raise ValueError(f"Motor-tax rules unsupported for powertrain {pt!r}; refusing zero-tax fallback")


def motor_tax_for_period(v, taxes, start, end):
    """Assess motor tax for continuous coverage in [start, end).

    The last covered day is inclusive. Full calendar months are 30 units,
    and boundary months use the BMF registration/deregistration convention.
    """
    if any(not isinstance(day, date) or isinstance(day, datetime) for day in (start, end)):
        raise ValueError("Motor-tax coverage requires date boundaries")
    _, registered = _first_registration_year(v)
    if end <= start or start < registered:
        raise ValueError("Invalid motor-tax coverage period")
    if _required(v, "identity.powertrain", "identity.powertrain") == "bev":
        if end <= _BEV_MOTOR_TAX_START:
            return motor_monthly(v, taxes, as_of=start)
        start = max(start, _BEV_MOTOR_TAX_START)
    rate = _motor_monthly_rate(v, taxes, start)
    last = end - timedelta(days=1)
    first_day = min(start.day, 30)
    last_day = min(last.day, 30)
    months = (last.year - start.year) * 12 + last.month - start.month
    if months == 0:
        covered = (30 if last.day == monthrange(last.year, last.month)[1] else last_day) - first_day + 1
    else:
        covered = (31 - first_day) + 30 * (months - 1)
        covered += 30 if last.day == monthrange(last.year, last.month)[1] else last_day
    cents = s.round_half_up(rate * covered * 100 / 30)
    return cents / 100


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

    def purchase_costs(self, vehicle, taxes):
        tax, offer = _nova_and_offer(vehicle, taxes)
        if offer is None:
            offer = select_at_offer(vehicle)  # NoVA-exempt vehicles can lack an AT/EUR offer.
        return tax, offer.get("list_price_minor") if offer is not None else None

    def recurring_tax_monthly(self, vehicle, taxes):
        return motor_monthly(vehicle, taxes)

    def recurring_tax_at(self, vehicle, taxes, start):
        return motor_monthly(vehicle, taxes, as_of=start)

    def recurring_tax_for_period(self, vehicle, taxes, start, end):
        return motor_tax_for_period(vehicle, taxes, start, end)

    def assert_publishable(self, taxes):
        assert_tax_pack_publishable(taxes)

    def inspection_due_dates(self, vehicle, inspections, start, end):
        vehicle_class = _required(vehicle, "identity.vehicle_class", "identity.vehicle_class")
        if vehicle_class != "M1":
            raise ValueError(f"§ 57a schedule unsupported for vehicle class {vehicle_class}")
        _, first_date = _first_registration_year(vehicle)
        return section_57a_due_dates(first_date, start or first_date, end,
                                     inspections["rules"]["intervals_years"])

    def first_registration(self, vehicle):
        return _first_registration_year(vehicle)[1]
