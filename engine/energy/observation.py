"""ENERGY SENTINEL: offline normalized energy observation contract (PR #287).

Pure parsing/validation. No network, no transport, no live providers. All
inputs are plain dicts (synthetic fixtures in tests). Unknown is ``None``;
nothing is defaulted silently. Money and energy values are ``Decimal``.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any, Mapping, Optional

SCHEMA_VERSION = 1

PRICE_LAYERS = ("WHOLESALE", "RETAIL_OFFER", "STATISTICAL_AVERAGE", "CUSTOMER_INPUT")
PERMITTED_PURPOSES = ("COMMERCIAL_REPORT", "INTERNAL_ANALYSIS", "RESEARCH_ONLY")
DATA_KINDS = ("OBSERVATION", "FORECAST", "SYNTHETIC")
TAX_BASES = ("GROSS", "NET")
SUPPORTED_CURRENCIES = ("EUR", "CHF")
# original unit -> (currency, divisor to reach per-kWh, normalized unit)
_UNIT_RE = re.compile(r"^([A-Z]{3})/(MWh|kWh)$")
_REQUIRED = (
    "provider_id", "dataset_id", "source_uri", "artifact_sha256", "retrieved_utc",
    "interval_start_utc", "interval_end_utc", "original_timezone", "geography",
    "currency", "original_unit", "value", "tax_basis", "price_layer",
    "license_evidence_id", "allowed_purpose", "attribution", "freshness_max_age_days",
    "data_kind",
)


class ObservationError(ValueError):
    """Rejection with a stable machine-readable ``code``."""

    def __init__(self, code: str, message: str):
        super().__init__(f"{code}: {message}")
        self.code = code


@dataclass(frozen=True)
class Observation:
    provider_id: str
    dataset_id: str
    source_uri: str
    artifact_sha256: str
    retrieved_utc: datetime
    interval_start_utc: datetime
    interval_end_utc: datetime
    original_timezone: str
    effective_from: Optional[date]
    effective_to: Optional[date]
    country: str
    region: Optional[str]
    granularity: str
    currency: str
    original_unit: str
    normalized_unit: str  # always "<CCY>/kWh"
    value: Decimal        # exact, normalized to per-kWh
    original_value: Decimal
    tax_basis: str
    price_layer: str
    license_evidence_id: str
    license_valid_until: Optional[date]
    allowed_purpose: str
    attribution: str
    freshness_max_age_days: int
    data_kind: str

    def as_dict(self) -> dict:
        return {
            "provider_id": self.provider_id, "dataset_id": self.dataset_id,
            "source_uri": self.source_uri, "artifact_sha256": self.artifact_sha256,
            "retrieved_utc": self.retrieved_utc.isoformat(),
            "interval_start_utc": self.interval_start_utc.isoformat(),
            "interval_end_utc": self.interval_end_utc.isoformat(),
            "original_timezone": self.original_timezone,
            "effective_from": self.effective_from.isoformat() if self.effective_from else None,
            "effective_to": self.effective_to.isoformat() if self.effective_to else None,
            "geography": {"country": self.country, "region": self.region,
                          "granularity": self.granularity},
            "currency": self.currency, "original_unit": self.original_unit,
            "normalized_unit": self.normalized_unit, "value": str(self.value),
            "original_value": str(self.original_value), "tax_basis": self.tax_basis,
            "price_layer": self.price_layer, "license_evidence_id": self.license_evidence_id,
            "license_valid_until": self.license_valid_until.isoformat() if self.license_valid_until else None,
            "allowed_purpose": self.allowed_purpose, "attribution": self.attribution,
            "freshness_max_age_days": self.freshness_max_age_days, "data_kind": self.data_kind,
        }


def to_decimal(value: Any, field: str) -> Decimal:
    if isinstance(value, float):
        raise ObservationError("FLOAT_VALUE", f"{field}: floats are not accepted, use string/int")
    if isinstance(value, bool) or value is None:
        raise ObservationError("INVALID_NUMBER", f"{field}: {value!r}")
    try:
        d = Decimal(str(value))
    except InvalidOperation:
        raise ObservationError("INVALID_NUMBER", f"{field}: {value!r}") from None
    if not d.is_finite():
        raise ObservationError("INVALID_NUMBER", f"{field}: {value!r}")
    return d


def _utc(value: Any, field: str) -> datetime:
    if not isinstance(value, str):
        raise ObservationError("INVALID_INTERVAL", f"{field}: not an ISO string")
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise ObservationError("INVALID_INTERVAL", f"{field}: {value!r}") from None
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ObservationError("INVALID_INTERVAL", f"{field}: timezone offset required")
    return dt.astimezone(timezone.utc)


def _date(value: Any, field: str) -> Optional[date]:
    if value is None:
        return None
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        raise ObservationError("INVALID_DATE", f"{field}: {value!r}") from None


def normalize_unit(currency: str, original_unit: str, value: Decimal,
                   fx: Optional[Mapping[str, Any]] = None) -> tuple[Decimal, str]:
    """Return (per-kWh value, normalized unit). EUR/MWh -> EUR/kWh divides by 1000.

    The currency never changes: CHF stays CHF unless a dated FX rate is supplied,
    and this offline contract does not accept FX, so CHF->EUR is rejected.
    """
    m = _UNIT_RE.match(original_unit or "")
    if not m:
        raise ObservationError("MISSING_UNIT", f"unsupported unit {original_unit!r}")
    unit_ccy, per = m.groups()
    if unit_ccy != currency:
        raise ObservationError("CURRENCY_UNIT_MISMATCH", f"{currency} vs unit {original_unit}")
    if fx is not None:
        raise ObservationError("UNSUPPORTED_FX", "dated FX conversion is not implemented offline")
    out = value / Decimal(1000) if per == "MWh" else value
    return out, f"{currency}/kWh"


def convert_currency(value: Decimal, from_ccy: str, to_ccy: str, fx: Optional[Mapping[str, Any]] = None):
    if from_ccy == to_ccy:
        return value
    raise ObservationError("UNSUPPORTED_FX", f"{from_ccy}->{to_ccy} needs a dated FX source")


def normalize_observation(raw: Mapping[str, Any], *, as_of: date) -> Observation:
    """Validate one raw observation and return the normalized, immutable form."""
    for k in _REQUIRED:
        if raw.get(k) in (None, ""):
            code = {
                "license_evidence_id": "LICENSE_MISSING", "allowed_purpose": "LICENSE_MISSING",
                "attribution": "ATTRIBUTION_MISSING", "geography": "GEOGRAPHY_MISSING",
                "currency": "CURRENCY_MISSING", "original_unit": "MISSING_UNIT",
                "tax_basis": "TAX_BASIS_MISSING",
            }.get(k, "MISSING_FIELD")
            raise ObservationError(code, f"missing {k}")
    geo = raw["geography"]
    if not isinstance(geo, Mapping) or not geo.get("country") or not geo.get("granularity"):
        raise ObservationError("GEOGRAPHY_MISSING", "geography.country and granularity are required")
    country = str(geo["country"])
    if not re.fullmatch(r"[A-Z]{2}", country):
        raise ObservationError("GEOGRAPHY_INVALID", f"country {country!r}")

    currency = raw["currency"]
    if currency not in SUPPORTED_CURRENCIES:
        raise ObservationError("CURRENCY_INVALID", f"{currency!r}")
    if raw["price_layer"] not in PRICE_LAYERS:
        raise ObservationError("PRICE_LAYER_INVALID", f"{raw['price_layer']!r}")
    if raw["tax_basis"] not in TAX_BASES:
        raise ObservationError("TAX_BASIS_INVALID", f"{raw['tax_basis']!r}")
    if raw["allowed_purpose"] not in PERMITTED_PURPOSES:
        raise ObservationError("PURPOSE_INVALID", f"{raw['allowed_purpose']!r}")
    if raw["data_kind"] not in DATA_KINDS:
        raise ObservationError("DATA_KIND_INVALID", f"{raw['data_kind']!r}")
    if not re.fullmatch(r"[0-9a-f]{64}", str(raw["artifact_sha256"])):
        raise ObservationError("ARTIFACT_HASH_INVALID", "artifact_sha256 must be 64 lowercase hex")

    # licence: evidence id + expiry; provider discovery is not licence approval
    valid_until = _date(raw.get("license_valid_until"), "license_valid_until")
    if valid_until is None:
        raise ObservationError("LICENSE_MISSING", "license_valid_until missing")
    if valid_until < as_of:
        raise ObservationError("LICENSE_EXPIRED", f"expired {valid_until}")
    if raw.get("license_approved") is not True:
        raise ObservationError("LICENSE_NOT_APPROVED", "provider discovery is not licence approval")

    start, end = _utc(raw["interval_start_utc"], "interval_start_utc"), _utc(raw["interval_end_utc"], "interval_end_utc")
    if not start < end:
        raise ObservationError("INVALID_INTERVAL", "start must be before end")
    retrieved = _utc(raw["retrieved_utc"], "retrieved_utc")
    age_days = (as_of - retrieved.astimezone(timezone.utc).date()).days  # calendar days; same UTC day = 0
    max_age = raw["freshness_max_age_days"]
    if not isinstance(max_age, int) or isinstance(max_age, bool) or max_age < 0:
        raise ObservationError("FRESHNESS_INVALID", f"{max_age!r}")
    if age_days < 0:
        raise ObservationError("FUTURE_RETRIEVAL", f"retrieved_utc is {-age_days} d after as_of")
    if age_days > max_age:
        raise ObservationError("STALE_PRICE", f"retrieved {age_days} d before as_of, max {max_age}")

    eff_from, eff_to = _date(raw.get("effective_from"), "effective_from"), _date(raw.get("effective_to"), "effective_to")
    if eff_from and eff_to and eff_to < eff_from:
        raise ObservationError("INVALID_INTERVAL", "effective_to before effective_from")

    original = to_decimal(raw["value"], "value")
    if original < 0 and raw["price_layer"] != "WHOLESALE":
        raise ObservationError("NEGATIVE_PRICE", "negative price only allowed for WHOLESALE layer")
    value, norm_unit = normalize_unit(currency, raw["original_unit"], original, raw.get("fx"))
    return Observation(
        provider_id=raw["provider_id"], dataset_id=raw["dataset_id"], source_uri=raw["source_uri"],
        artifact_sha256=raw["artifact_sha256"], retrieved_utc=retrieved,
        interval_start_utc=start, interval_end_utc=end, original_timezone=raw["original_timezone"],
        effective_from=eff_from, effective_to=eff_to, country=country, region=geo.get("region"),
        granularity=geo["granularity"], currency=currency, original_unit=raw["original_unit"],
        normalized_unit=norm_unit, value=value, original_value=original, tax_basis=raw["tax_basis"],
        price_layer=raw["price_layer"], license_evidence_id=raw["license_evidence_id"],
        license_valid_until=valid_until, allowed_purpose=raw["allowed_purpose"],
        attribution=raw["attribution"], freshness_max_age_days=max_age, data_kind=raw["data_kind"],
    )


def retail_price(obs: Observation) -> Decimal:
    """Per-kWh price usable as a customer retail price. Wholesale is refused."""
    if obs.price_layer == "WHOLESALE":
        raise ObservationError("WHOLESALE_AS_RETAIL", f"{obs.dataset_id} is a wholesale reference")
    if obs.price_layer == "STATISTICAL_AVERAGE":
        raise ObservationError("AVERAGE_AS_LOCAL_QUOTE", "national/statistical averages are not local quotes")
    return obs.value
