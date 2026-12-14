"""Switzerland (CH) country adapter: Automobilsteuer and Zürich Verkehrsabgabe.

DRAFT (R-CH-001): every rule in ``country-packs/CH/taxes.yaml`` is
draft_unverified and publication stays refused while the pack status is draft.
Canton default is Zürich (the user may change it); no other canton is modelled.

Supported: class M1, first registration from the pack's effective_from
(2024-01-01, the date BEVs became subject to the Automobilsteuer). BEV/FCEV
pay the 4% Automobilsteuer but are exempt from the Zürich Verkehrsabgabe;
combustion vehicles and hybrids pay the displacement + total-weight table
amounts, with the CO2/energy-label bonus for the first four registration years
when an explicit energy category is stated. Refused: other classes, earlier
registrations, missing displacement or price, total weight above 3,500 kg,
unknown powertrains. There is no zero-tax fallback except the published
BEV/FCEV exemption.

Automobilsteuer and the purchase price (``included_in_list_prices``): Swiss
gross list prices already contain the 4% Automobilsteuer (paid by the importer
at import) and the MWST. The purchase cost is therefore the list price only;
the Automobilsteuer is never added on top of it. It is reported informationally
as ``automobilsteuer_included_chf`` (see ``purchase_cost_components``). Only an
explicit net import value without taxes (``purchase_price_excl_vat_chf``, e.g.
a private import) makes the Automobilsteuer an added one-off, on top of that
net price. See ``automobilsteuer.included_in_list_prices`` in taxes.yaml.

Cost keys: keys the engine core reads by exact name keep its legacy ``_eur``
suffix (``scripts/tco_engine.py``); every mapping holding them declares an
explicit ``currency: CHF`` next to them, asserted by ``validate_config``. Keys
the core does not read carry the true suffix (``reinspection_cost_chf``).
"""
from datetime import date
import math

from engine import provenance as prov

from . import _statutory as s
from .base import CountryAdapter

_PREFIX = "Cannot calculate Swiss tax"
_MFK_PREFIX = "Cannot schedule Swiss MFK inspections"

DEFAULTS_PROVENANCE_PATHS = (
    "tyres.replacement_interval_km", "tyres.average_cost_eur",
    "maintenance.bev_annual_eur", "maintenance.ice_annual_eur",
    "insurance_proxy.bev_annual_eur", "insurance_proxy.ice_annual_eur",
    "electricity.default_tariff_eur_kwh", "fuel.petrol_eur_l", "fuel.diesel_eur_l",
)
INSPECTIONS_PROVENANCE_PATHS = (
    "rules.intervals_years", "defaults.average_cost_eur", "defaults.reinspection_cost_chf",
)
_TAXED_POWERTRAINS = ("ice_petrol", "ice_diesel", "hev", "phev")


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


def _require_m1(v):
    vehicle_class = _required(v, "identity.vehicle_class")
    if vehicle_class != "M1":
        raise ValueError(f"{_PREFIX}: unsupported vehicle class {vehicle_class}")


def _rules(t):
    rules = t.get("verkehrsabgabe")
    if not isinstance(rules, dict):
        raise ValueError(f"{_PREFIX}: verkehrsabgabe rules are missing from the pack")
    return rules


def validate_config(d, i):
    for path in ("horizon_years_default", "annual_km_default") + DEFAULTS_PROVENANCE_PATHS:
        value = d
        for key in path.split("."):
            value = value.get(key) if isinstance(value, dict) else None
        if not isinstance(value, (int, float)) or isinstance(value, bool) or not s.is_finite_number(value) or value < 0:
            raise ValueError(f"Invalid or missing Switzerland TCO config: {path}")
    for path in ("horizon_years_default", "annual_km_default", "tyres.replacement_interval_km"):
        value = d
        for key in path.split("."):
            value = value[key]
        if value <= 0:
            raise ValueError(f"Switzerland TCO config must be greater than zero: {path}")
    if not float(d["horizon_years_default"]).is_integer():
        raise ValueError("Switzerland TCO config must be a whole number of years: horizon_years_default")
    for field in ("average_cost_eur", "reinspection_cost_chf"):
        cost = (i.get("defaults") or {}).get(field)
        if not isinstance(cost, (int, float)) or isinstance(cost, bool) or not s.is_finite_number(cost) or cost < 0:
            raise ValueError(f"Invalid or missing Switzerland inspection config: defaults.{field}")
    intervals = (i.get("rules") or {}).get("intervals_years")
    if (not isinstance(intervals, list) or not intervals
            or any(isinstance(n, bool) or not isinstance(n, int) or n <= 0 for n in intervals)):
        raise ValueError("Invalid or missing Switzerland inspection config: rules.intervals_years")
    # Currency markers (R-CH-001 review fix 2): keys the engine core reads by
    # its legacy "_eur" name hold CHF, so every mapping carrying them must
    # declare "currency: CHF" next to them; the adapter refuses a pack that
    # loses the declaration. Keys the core does not read are renamed (_chf).
    for section in ("tyres", "maintenance", "insurance_proxy", "electricity", "fuel"):
        if (d.get(section) or {}).get("currency") != "CHF":
            raise ValueError(f"Switzerland TCO config: {section}.currency must be CHF (legacy _eur key names hold CHF)")
    if (i.get("defaults") or {}).get("currency") != "CHF":
        raise ValueError("Switzerland inspection config: defaults.currency must be CHF (legacy _eur key names hold CHF)")
    source_ids = lambda doc: [src.get("id") for src in doc.get("sources") or [] if isinstance(src, dict)]  # noqa: E731
    prov.validate_entries(d, DEFAULTS_PROVENANCE_PATHS, "Switzerland defaults", source_ids(d))
    prov.validate_entries(i, INSPECTIONS_PROVENANCE_PATHS, "Switzerland inspections", source_ids(i))
    if prov.class_of(i, "rules.intervals_years") != prov.STATUTORY:
        raise ValueError("Switzerland MFK intervals must be STATUTORY with a declared source")


def select_ch_offer(v, *, required=False):
    """Return the unique Swiss CHF offer, if one is available."""
    offers = v.get("offers")
    matches = [
        offer for offer in offers
        if isinstance(offer, dict) and offer.get("currency") == "CHF"
        and str(offer.get("country") or offer.get("market") or "").upper() == "CH"
    ] if isinstance(offers, list) else []
    if len(matches) > 1 or (required and not matches):
        raise ValueError(f"{_PREFIX}: expected exactly one CH/CHF offer, found {len(matches)}")
    return matches[0] if matches else None


def automobilsteuer_added_on_top(offer):
    """True only for an explicit net import value without taxes (private import).

    Swiss gross CHF list prices already include the Automobilsteuer (the
    importer paid it) and the MWST, so the tax is never added on top of them.
    An explicit ``purchase_price_excl_vat_chf`` is a net import value without
    taxes, so the Automobilsteuer is added on top of it.
    """
    return _optional(offer, "purchase_price_excl_vat_chf") is not None


def _automobilsteuer_base(v, t):
    """Validate the vehicle/offer and return ``(rules, offer, net_value_chf)``.

    The net import value is the explicit ``purchase_price_excl_vat_chf`` offer
    value when present; otherwise it is derived from the gross CHF list price
    by removing the pack's MWST rate (labelled draft assumption in taxes.yaml).
    Fail closed without a CH/CHF offer or a positive price.
    """
    rules = t.get("automobilsteuer")
    if not isinstance(rules, dict):
        raise ValueError(f"{_PREFIX}: automobilsteuer rules are missing from the pack")
    _require_m1(v)
    pt = _required(v, "identity.powertrain")
    if pt not in ("bev", "fcev") + _TAXED_POWERTRAINS:
        raise ValueError(f"{_PREFIX}: powertrain {pt!r} unsupported")
    first = _first_registration(v)
    effective_from = date.fromisoformat(t["effective_from"])
    if first < effective_from:
        raise ValueError(f"{_PREFIX}: first registration {first} before the pack effective_from {t['effective_from']} is not modelled")
    if pt in ("bev", "fcev") and first < date.fromisoformat(rules["bev_included_since"]):
        raise ValueError(f"{_PREFIX}: BEV/FCEV registrations before {rules['bev_included_since']} (exemption era) are not modelled")
    offer = select_ch_offer(v, required=True)
    net = _optional(offer, "purchase_price_excl_vat_chf")
    if net is not None:
        net = _required_number(offer, "purchase_price_excl_vat_chf")
        if net <= 0:
            raise ValueError(f"{_PREFIX}: purchase_price_excl_vat_chf must be positive")
    else:
        gross_minor = _required_number(offer, "list_price_minor")
        if gross_minor <= 0:
            raise ValueError(f"{_PREFIX}: list_price_minor must be positive")
        mwst = t.get("mwst") or {}
        rate = float(mwst["rate_percent"]) / 100.0
        net = gross_minor / 100.0 / (1.0 + rate)
    return rules, offer, net


def automobilsteuer(v, t):
    """Amount of the one-off 4% Automobilsteuer in CHF (draft base model).

    The amount exists in both pricing cases; whether it is added on top of the
    purchase price or already included in it depends on the offer (see
    ``purchase_costs`` and ``automobilsteuer.included_in_list_prices`` in
    taxes.yaml). Fail closed without a CH/CHF offer or a positive price.
    """
    rules, _offer, net = _automobilsteuer_base(v, t)
    return round(net * float(rules["rate_percent"]) / 100.0, 2)


def _band_amount(value, spec, upper_key, unit_key):
    """Step-band table amount; above the last band, the surcharge per started unit."""
    tiers = spec["tiers"]
    for tier in tiers:
        if value <= float(tier[upper_key]):
            return float(tier["amount_chf"])
    surcharge = spec["surcharge"]
    extra = math.ceil((value - float(tiers[-1][upper_key])) / float(surcharge[unit_key]))
    return float(tiers[-1]["amount_chf"]) + extra * float(surcharge["amount_chf"])


def annual_verkehrsabgabe(v, t):
    """Zürich annual Verkehrsabgabe before any CO2 bonus; BEV/FCEV exempt (0)."""
    _require_m1(v)
    pt = _required(v, "identity.powertrain")
    rules = _rules(t)
    if pt in rules["exempt_powertrains"]:
        return 0.0
    if pt not in _TAXED_POWERTRAINS:
        raise ValueError(f"{_PREFIX}: powertrain {pt!r} unsupported for the Zürich Verkehrsabgabe")
    weight = _required_number(v, "dimensions.max_permissible_mass_kg")
    if weight <= 0 or weight > float(rules["max_total_weight_kg"]):
        raise ValueError(f"{_PREFIX}: total weight {weight} kg outside 0-{rules['max_total_weight_kg']} kg (leichte Motorwagen)")
    displacement = _required_number(v, "extensions.engine_displacement_cm3")
    if displacement <= 0:
        raise ValueError(f"{_PREFIX}: extensions.engine_displacement_cm3 must be positive")
    # Draft unit-rounding convention: started units round up before the lookup.
    displacement, weight = math.ceil(displacement), math.ceil(weight)
    return (_band_amount(displacement, rules["displacement"], "up_to_cm3", "unit_cm3")
            + _band_amount(weight, rules["weight"], "up_to_kg", "unit_kg"))


def bonus_rate(v, t):
    """CO2/energy-label discount fraction (0.0, 0.5 or 0.8); never guessed.

    Requires an explicit energy category (A/B) at the pack's category_path and
    a CO2 value at or below the pack threshold. A stated category without a
    CO2 value refuses rather than assuming the bonus.
    """
    rules = _rules(t)
    pt = _required(v, "identity.powertrain")
    if pt in rules["exempt_powertrains"]:
        return 0.0
    spec = rules["co2_bonus"]
    category = _optional(v, spec["category_path"])
    if category not in spec["discount_percent"]:
        return 0.0
    co2_path = "emissions.co2_wltp_weighted_combined_gpkm" if pt == "phev" else "emissions.co2_wltp_gpkm"
    co2 = _required_number(v, co2_path)
    if co2 > float(spec["max_co2_gkm"]):
        return 0.0
    return float(spec["discount_percent"][category]) / 100.0


def tax_for_period(v, t, start, end):
    """Verkehrsabgabe over ``[start, end)`` with the four-year CO2 bonus.

    Split into anniversary years of the ownership start (modelling convention,
    like the DE adapter). The bonus window is anchored on the first
    registration: the registration year and the three following years. Each
    span is prorated by days and rounded to cents on its own; no statutory
    rounding rule was retained (draft convention).
    """
    annual = annual_verkehrsabgabe(v, t)
    rate = bonus_rate(v, t)
    first = _first_registration(v)
    bonus_end = s.anniversary(first, int(_rules(t)["co2_bonus"]["years"])) if rate else None
    total, year_start, k = 0.0, start, 0
    while year_start < end:
        k += 1
        year_end = min(s.anniversary(start, k), end)
        days = (year_end - year_start).days
        year_len = (s.anniversary(start, k) - s.anniversary(start, k - 1)).days
        bonus_days = max(0, (min(year_end, bonus_end) - year_start).days) if bonus_end else 0
        net = annual * (days - bonus_days) + annual * (1.0 - rate) * bonus_days
        total += round(net / year_len, 2)
        year_start = year_end
    return round(total, 2)


def assert_tax_pack_publishable(taxes):
    status = taxes.get("status")
    if status != "verified":
        raise ValueError(f"Switzerland tax pack status is {status!r}; publication requires status 'verified'")
    if not taxes.get("automobilsteuer") or not taxes.get("verkehrsabgabe"):
        raise ValueError("Switzerland tax rules are incomplete; publication refused")


class SwitzerlandAdapter(CountryAdapter):
    code = "CH"
    name = "Switzerland"
    currency = "CHF"

    def validate_config(self, defaults, inspections):
        validate_config(defaults, inspections)

    def one_off_taxes(self, vehicle, taxes):
        """Amount of the Automobilsteuer in CHF.

        The statutory amount exists in both pricing cases. It is added on top
        of the purchase price only for an explicit net import value without
        taxes (``purchase_price_excl_vat_chf``); for a gross CHF list price it
        is already inside the price and ``purchase_costs`` adds nothing (the
        amount is reported by ``purchase_cost_components`` instead).
        """
        return automobilsteuer(vehicle, taxes)

    def purchase_costs(self, vehicle, taxes):
        """Return (one-off added on top, purchase price in minor units).

        The purchase cost is the list price only: Swiss gross list prices
        already include the 4% Automobilsteuer (paid by the importer at import)
        and the MWST, so the tax is never added on top of them; it is reported
        informationally by :meth:`purchase_cost_components` instead. Only an
        explicit net import value without taxes (``purchase_price_excl_vat_chf``,
        e.g. a private import) makes the Automobilsteuer an added one-off; the
        purchase price is then that net value.
        """
        rules, offer, net = _automobilsteuer_base(vehicle, taxes)
        if not automobilsteuer_added_on_top(offer):
            return 0.0, offer.get("list_price_minor")
        tax = round(net * float(rules["rate_percent"]) / 100.0, 2)
        return tax, round(net * 100)

    def purchase_cost_components(self, vehicle, taxes):
        """One-off amounts already inside the purchase price (informational).

        ``automobilsteuer_included_chf`` is the Automobilsteuer contained in a
        gross CHF list price; the engine core reports it but never adds it to
        the total. Empty when the offer states an explicit net import value:
        nothing is included there and the tax is added on top instead.
        """
        rules, offer, net = _automobilsteuer_base(vehicle, taxes)
        if not automobilsteuer_added_on_top(offer):
            included = round(net * float(rules["rate_percent"]) / 100.0, 2)
            return {"automobilsteuer_included_chf": included}
        return {}

    def recurring_tax_monthly(self, vehicle, taxes):
        """Steady-state monthly amount, i.e. after the four-year bonus window."""
        return round(annual_verkehrsabgabe(vehicle, taxes) / 12, 2)

    def recurring_tax_for_period(self, vehicle, taxes, start, end):
        return tax_for_period(vehicle, taxes, start, end)

    def assert_publishable(self, taxes):
        assert_tax_pack_publishable(taxes)

    def first_registration(self, vehicle):
        return _first_registration(vehicle)

    def inspection_due_dates(self, vehicle, inspections, start, end):
        _require_m1(vehicle)
        first = _first_registration(vehicle)
        return s.periodic_due_dates(first, start or first, end, inspections["rules"]["intervals_years"],
                                    s.anniversary, _MFK_PREFIX)