"""Country-adapter contract for the TCO engine.

The engine core (``scripts/tco_engine.py``) owns everything that is the same in
every country: the horizon loop, energy, maintenance, insurance, tyres and the
result shape. A country adapter owns only what statute makes country-specific:
where its pack lives, how the pack is validated, the one-off registration taxes,
the recurring vehicle tax and the publication preconditions.

Adapters hold formulas only. Rates, thresholds and sources stay in
``country-packs/<CODE>/*.yaml`` so they can be evidenced and reviewed as data.
Every adapter must fail closed: an unsupported vehicle, year or missing input
raises ``ValueError`` and never falls back to a zero tax.
"""
from abc import ABC, abstractmethod
from pathlib import Path
from typing import NamedTuple

import yaml

from . import _statutory


class CountryConfig(NamedTuple):
    """The three pack documents the engine core consumes."""

    taxes: dict
    defaults: dict
    inspections: dict


class CountryAdapter(ABC):
    #: ISO 3166-1 alpha-2 code; also the ``country-packs/<code>`` folder name.
    code: str = ""
    #: Name used in refusal messages, for example "Austria".
    name: str = ""
    currency: str = "EUR"

    def pack_dir(self, root):
        return Path(root) / "country-packs" / self.code

    def read_pack_file(self, root, name):
        with (self.pack_dir(root) / f"{name}.yaml").open(encoding="utf-8") as f:
            return yaml.safe_load(f)

    def load(self, root):
        """Read and validate the pack; return ``CountryConfig``."""
        taxes = self.read_pack_file(root, "taxes")
        defaults = self.read_pack_file(root, "defaults")
        inspections = self.read_pack_file(root, "inspections")
        self.validate_market_config(taxes, defaults, inspections)
        self.validate_config(defaults, inspections)
        return CountryConfig(taxes, defaults, inspections)

    def pack_label(self, version):
        return f"{self.code}@{version}"

    def validate_market_config(self, *documents):
        _statutory.validate_market_config(self.code, self.currency, *documents)

    def _country_offers(self, vehicle):
        """Offers tagged with this adapter's country/market, in record order."""
        offers = vehicle.get("offers") if isinstance(vehicle, dict) else None
        if not isinstance(offers, list):
            return []
        return [offer for offer in offers
                if isinstance(offer, dict)
                and str(offer.get("country") or offer.get("market") or "").upper() == self.code]

    def purchase_costs(self, vehicle, taxes):
        """Return the one-off tax and the list price in minor currency units.

        The list price comes from an offer tagged with this adapter's country
        when one exists, so a foreign-market offer never prices this market's
        result (PR #321 re-audit finding 8: DE offer selection). Records
        without any country-tagged offer keep the historical first-offer
        behaviour.
        """
        one_off = self.one_off_taxes(vehicle, taxes)
        offers = vehicle.get("offers") or []
        if not isinstance(offers, list):
            offers = []
        matches = self._country_offers(vehicle)
        chosen = (matches[:1] or offers[:1] or [None])[0]
        list_price_minor = (chosen.get("list_price_minor") or 0) if chosen else None
        return one_off, list_price_minor

    def purchase_cost_components(self, vehicle, taxes):
        """One-off tax amounts already inside the purchase price (informational).

        The engine core adds ``purchase_costs``' one-off on top of the running
        costs. A market whose purchase price already contains a one-off tax
        must not have it added again: such an adapter reports the included
        amount here and the core surfaces it in the result without adding it
        to the total. The default is empty, i.e. nothing is included and the
        one-off tax is added on top (Austria, Germany).
        """
        return {}

    @abstractmethod
    def validate_config(self, defaults, inspections):
        """Refuse a pack whose non-statutory defaults are missing or invalid."""

    @abstractmethod
    def one_off_taxes(self, vehicle, taxes):
        """One-time taxes due at first registration, in pack currency."""

    @abstractmethod
    def recurring_tax_monthly(self, vehicle, taxes):
        """Recurring vehicle tax per month, in pack currency."""

    @abstractmethod
    def assert_publishable(self, taxes):
        """Raise unless the tax pack may back a production publication."""

    def inspection_due_dates(self, vehicle, inspections, start, end):
        """Modelled periodic-inspection due dates in ``[start, end)``.

        ``start`` of ``None`` means the first-registration date. Adapters
        without a retained inspection statute refuse instead of guessing.
        """
        raise ValueError(f"{self.name or self.code}: periodic-inspection schedule is not implemented")

    def first_registration(self, vehicle):
        raise ValueError(f"{self.name or self.code}: first-registration date is not implemented")

    def recurring_tax_for_period(self, vehicle, taxes, start, end):
        """Recurring tax due in ``[start, end)``; ``None`` means monthly x months.

        Override when the tax varies inside the period (for example a time-limited
        exemption); the core then uses this amount instead of the monthly rate.
        """
        return None

    def tax_provenance(self, taxes):
        """Provenance class of the one-off and the recurring tax lines."""
        from engine import provenance as prov
        return {"nova": prov.STATUTORY, "motor_tax": prov.STATUTORY}

