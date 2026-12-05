"""Tariff contract: validity, geography binding, fee separation, DST helpers."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Iterable, Mapping, Optional, Sequence
from zoneinfo import ZoneInfo

from .observation import Observation, ObservationError, retail_price, to_decimal

FEE_KINDS = ("FIXED_MONTHLY", "SESSION", "SUBSCRIPTION_MONTHLY", "DEMAND_PER_KW_MONTH", "IDLE_PER_MINUTE")


@dataclass(frozen=True)
class Fee:
    fee_id: str  # a fixed/subscription fee_id shared by tariffs is charged once per month; amounts must agree
    kind: str
    amount: Decimal  # currency units per `kind` basis
    currency: str


@dataclass(frozen=True)
class Tariff:
    tariff_id: str
    country: str
    region: Optional[str]
    currency: str
    tax_basis: str
    valid_from: date
    valid_to: date  # inclusive
    energy_price: Decimal  # retail per-kWh
    fees: tuple = ()
    observation_ids: tuple = ()
    product_scope: str = "DEFAULT"  # e.g. HOME, PUBLIC_DC: tariffs of different scopes coexist

    def covers(self, day: date) -> bool:
        return self.valid_from <= day <= self.valid_to


def build_tariff(tariff_id: str, energy: Observation, fees: Iterable[Mapping] = (), *, valid_from: date,
                 valid_to: date, region: Optional[str] = None, product_scope: str = "DEFAULT") -> Tariff:
    """Create a tariff from a retail observation; wholesale/average layers are refused."""
    price = retail_price(energy)
    if valid_to < valid_from:
        raise ObservationError("INVALID_INTERVAL", "tariff valid_to before valid_from")
    if region is not None and energy.region not in (None, region):
        raise ObservationError("GEOGRAPHY_MISMATCH", f"observation {energy.region} vs tariff {region}")
    out = []
    for f in fees:
        if f["kind"] not in FEE_KINDS:
            raise ObservationError("FEE_KIND_INVALID", str(f["kind"]))
        amt = to_decimal(f["amount"], "fee.amount")
        if amt < 0:
            raise ObservationError("NEGATIVE_FEE", f["fee_id"])
        if f.get("currency", energy.currency) != energy.currency:
            raise ObservationError("CURRENCY_MISMATCH", f"fee {f['fee_id']}")
        out.append(Fee(f["fee_id"], f["kind"], amt, energy.currency))
    return Tariff(tariff_id, energy.country, region if region is not None else energy.region, energy.currency,
                  energy.tax_basis, valid_from, valid_to, price, tuple(out), (f"{energy.dataset_id}@{energy.artifact_sha256}",), product_scope)


def _fee_set(t: Tariff) -> frozenset:
    """Order-independent fee identity used for overlap comparison."""
    return frozenset((f.fee_id, f.kind, f.amount, f.currency) for f in t.fees)


def validate_tariff_set(tariffs: Sequence[Tariff]) -> None:
    """Reject mixed VAT basis / currency and overlapping conflicting validity in one scope."""
    if len({t.tax_basis for t in tariffs}) > 1:
        raise ObservationError("MIXED_VAT_BASIS", "tariffs mix GROSS and NET")
    if len({t.currency for t in tariffs}) > 1:
        raise ObservationError("CURRENCY_MISMATCH", "tariffs mix currencies")
    for i, a in enumerate(tariffs):
        for b in tariffs[i + 1:]:
            same_scope = a.country == b.country and a.region == b.region and a.product_scope == b.product_scope
            if same_scope and a.valid_from <= b.valid_to and b.valid_from <= a.valid_to \
                    and (a.energy_price != b.energy_price or _fee_set(a) != _fee_set(b)):
                raise ObservationError("OVERLAPPING_TARIFF", f"{a.tariff_id} conflicts with {b.tariff_id}")


def select_tariff(tariffs: Sequence[Tariff], *, day: date, country: str, region: Optional[str],
                  product_scope: Optional[str] = None) -> Tariff:
    """Return the single tariff valid on ``day`` for the exact geography. Never falls back silently."""
    validate_tariff_set(tariffs)
    hits = [t for t in tariffs if t.covers(day) and t.country == country and t.region == region
            and (product_scope is None or t.product_scope == product_scope)]
    if not hits:
        raise ObservationError("NO_VALID_TARIFF", f"{country}/{region} on {day}")
    if len(hits) > 1:
        raise ObservationError("OVERLAPPING_TARIFF", ",".join(t.tariff_id for t in hits))
    return hits[0]


def local_day_hours(day: date, tz_name: str) -> int:
    """Number of real hours in a local calendar day (23, 24 or 25 across DST)."""
    tz = ZoneInfo(tz_name)
    start = datetime(day.year, day.month, day.day, tzinfo=tz)
    nxt = day + timedelta(days=1)
    end = datetime(nxt.year, nxt.month, nxt.day, tzinfo=tz)
    secs = (end.astimezone(ZoneInfo("UTC")) - start.astimezone(ZoneInfo("UTC"))).total_seconds()
    return int(secs // 3600)


def validate_hourly_profile(values: Sequence[Decimal], day: date, tz_name: str) -> None:
    """A per-local-hour profile must have exactly 23/24/25 entries on DST days."""
    expected = local_day_hours(day, tz_name)
    if len(values) != expected:
        raise ObservationError("DST_HOUR_COUNT", f"{day} {tz_name} has {expected} hours, got {len(values)}")
    if any(v < 0 for v in values):
        raise ObservationError("NEGATIVE_DEMAND", "hourly demand must be >= 0")
