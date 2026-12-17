"""Estimation Layer & Statutory Firewall (Issue #536).

Implements the Two-Track Truth model from docs/protocols/estimation-and-handbook-protocol.md:
- Separate logical layer for ESTIMATED values (never promotes to TCO_READY_AT_AND_DE).
- Standalone status guard. Export and readiness integration is tracked in #536.
- Atomic replacement with immutable SUPERSEDED history on VERIFIED ingest.
"""

from __future__ import annotations

from dataclasses import dataclass, asdict, replace
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from enum import Enum
import json
import logging
import math
from numbers import Real
from types import MappingProxyType
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional


class ValueStatus(str, Enum):
    VERIFIED = "VERIFIED"
    ESTIMATED = "ESTIMATED"


class EstimationTier(str, Enum):
    E1_CROSS_MARKET = "E1_CROSS_MARKET"
    E2_TRIM_INTERPOLATION = "E2_TRIM_INTERPOLATION"
    E3_PRESS_OR_DEALER = "E3_PRESS_OR_DEALER"


class EstimateStatus(str, Enum):
    ACTIVE = "ACTIVE"
    SUPERSEDED = "SUPERSEDED"
    EXPIRED = "EXPIRED"


class EvidenceClass(str, Enum):
    PRIORITY_1 = "PRIORITY_1"
    PRIORITY_2 = "PRIORITY_2"
    PRIORITY_3 = "PRIORITY_3"


# Allowlist: only price fields (and consumption_kwh_100km for E3 only) may be estimated.
ESTIMABLE_PRICE_FIELDS = frozenset({"at_eur_price", "de_eur_price"})
ESTIMABLE_E3_ONLY_FIELDS = frozenset({"consumption_kwh_100km"})
NEVER_ESTIMABLE_FIELDS = frozenset({"at_own_weight_kg", "electric_continuous_power_kw"})
# Preserve only documented historical combinations when active policy narrows.
ARCHIVED_ESTIMABLE_FIELDS = {
    EstimationTier.E1_CROSS_MARKET: frozenset({"at_eur_price", "de_eur_price"}),
    EstimationTier.E2_TRIM_INTERPOLATION: frozenset({"at_eur_price", "de_eur_price"}),
    EstimationTier.E3_PRESS_OR_DEALER: frozenset({
        "at_eur_price", "de_eur_price", "consumption_kwh_100km",
    }),
}
ALLOWED_VERIFIED_EVIDENCE_CLASSES = frozenset({EvidenceClass.PRIORITY_1, EvidenceClass.PRIORITY_2})

STATUTORY_REQUIRED_FIELDS = frozenset({
    "at_eur_price",
    "de_eur_price",
    "at_own_weight_kg",
    "electric_continuous_power_kw",
    "consumption_kwh_100km",
})


class EstimateQualifierMismatch(Exception):
    """Live estimates exist for this vehicle, field and market, but none match exactly."""

    def __init__(self, requested_key: tuple, candidate_keys: tuple[tuple, ...]) -> None:
        self.requested_key = requested_key
        self.candidate_keys = candidate_keys
        super().__init__(
            f"Estimate qualifier mismatch: requested={requested_key!r} "
            f"active_candidates={candidate_keys!r}"
        )


class StatutoryFirewallError(ValueError):
    """Raised when an ESTIMATED or missing input is passed to a statutory/verified-TCO surface."""


def compute_e1_de_to_at(de_gross_eur: float) -> int:
    """E1_CROSS_MARKET VAT-adjusted proxy (DE -> AT): DE_gross * (1.20 / 1.19) rounded to nearest €10."""
    raw = _positive_number(de_gross_eur) * (1.20 / 1.19)
    return int(round(raw / 10.0) * 10)


def compute_e1_at_to_de(at_gross_eur: float) -> int:
    """E1_CROSS_MARKET VAT-adjusted proxy (AT -> DE): AT_gross * (1.19 / 1.20) rounded to nearest €10."""
    raw = _positive_number(at_gross_eur) * (1.19 / 1.20)
    return int(round(raw / 10.0) * 10)


def _positive_number(value: Real | Decimal) -> float:
    """Normalize preview values to JSON numbers. Verified ledger values stay upstream."""
    if isinstance(value, bool) or not isinstance(value, (Real, Decimal)):
        raise ValueError("Expected a finite positive number")
    try:
        normalized = float(value)
    except (ValueError, OverflowError) as exc:
        raise ValueError("Expected a finite positive number") from exc
    if not math.isfinite(normalized) or normalized <= 0:
        raise ValueError("Expected a finite positive number")
    return normalized


def _utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


@dataclass(frozen=True, slots=True)
class EstimateRecord:
    estimate_id: str
    config_id: str
    field: str
    value: float
    estimation_tier: EstimationTier
    estimation_basis: str
    estimation_model_version: str
    target_market: str
    source_market: str
    source_observation_ids: list[str] | tuple[str, ...]
    source_effective_date: str
    evidence_ref: str
    estimated_at: str
    expires_at: Optional[str] = None
    model_year: Optional[str] = None
    effective_period: Optional[str] = None
    price_basis: Optional[str] = "gross_list_eur"
    value_status: ValueStatus = ValueStatus.ESTIMATED
    status: EstimateStatus = EstimateStatus.ACTIVE
    superseding_observation_id: Optional[str] = None
    signed_error_pct: Optional[float] = None
    calibration_sample_size: Optional[int] = None
    lower_bound: Optional[float] = None
    upper_bound: Optional[float] = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "value", _positive_number(self.value))
        if ValueStatus(self.value_status) != ValueStatus.ESTIMATED:
            raise ValueError("Estimate records must remain ESTIMATED")
        if not isinstance(self.source_observation_ids, (list, tuple)) or not all(
            isinstance(item, str) for item in self.source_observation_ids
        ):
            raise ValueError("Expected a sequence of source observation IDs")
        object.__setattr__(self, "source_observation_ids", tuple(self.source_observation_ids))
        object.__setattr__(self, "estimation_tier", EstimationTier(self.estimation_tier))
        object.__setattr__(self, "value_status", ValueStatus.ESTIMATED)
        object.__setattr__(self, "status", EstimateStatus(self.status))

        if self.field in NEVER_ESTIMABLE_FIELDS:
            raise ValueError(f"Field '{self.field}' must never be estimated")
        if self.status == EstimateStatus.ACTIVE:
            allowed = self.field in ESTIMABLE_PRICE_FIELDS or (
                self.field in ESTIMABLE_E3_ONLY_FIELDS
                and self.estimation_tier == EstimationTier.E3_PRESS_OR_DEALER
            )
        else:
            allowed = self.field in ARCHIVED_ESTIMABLE_FIELDS[self.estimation_tier]
        if not allowed:
            raise ValueError(
                f"Field '{self.field}' is not allowlisted for tier '{self.estimation_tier.value}'."
            )

        if self.status == EstimateStatus.SUPERSEDED and (
            not isinstance(self.superseding_observation_id, str)
            or not self.superseding_observation_id.strip()
        ):
            raise ValueError("Superseded history requires superseding_observation_id")
        if self.status == EstimateStatus.EXPIRED and not self.expires_at:
            raise ValueError("Expired history requires expires_at")

        est_dt = _utc(datetime.fromisoformat(self.estimated_at.replace("Z", "+00:00")))
        object.__setattr__(self, "estimated_at", est_dt.isoformat())
        expiry = None
        if self.expires_at is not None:
            expiry = _utc(datetime.fromisoformat(self.expires_at.replace("Z", "+00:00")))
        if self.estimation_tier == EstimationTier.E3_PRESS_OR_DEALER:
            limit = est_dt + timedelta(days=90)
            expiry = min(expiry, limit) if expiry else limit
        if expiry is not None:
            object.__setattr__(self, "expires_at", expiry.isoformat())

    def is_expired(self, now: datetime) -> bool:
        return self.expires_at is not None and datetime.fromisoformat(self.expires_at) <= _utc(now)


class EstimationStore:
    """Single-writer store with read-only views of immutable records."""

    def __init__(self) -> None:
        self._active: Dict[tuple, EstimateRecord] = {}
        self._history: List[EstimateRecord] = []

    @property
    def active(self):
        return MappingProxyType(self._active)

    @property
    def history(self) -> tuple[EstimateRecord, ...]:
        return tuple(self._history)

    @staticmethod
    def _key(rec: EstimateRecord) -> tuple:
        return (
            rec.config_id,
            rec.field,
            rec.target_market,
            rec.model_year,
            rec.effective_period,
            rec.price_basis,
        )

    def add_estimate(self, rec: EstimateRecord) -> None:
        rec = replace(rec)
        if (rec.status != EstimateStatus.ACTIVE or rec.superseding_observation_id is not None
                or rec.signed_error_pct is not None):
            raise ValueError("Only active estimates without supersession metadata may be added")
        k = self._key(rec)
        if k in self.active:
            raise ValueError(f"Ambiguous overlapping active estimate for key {k}")
        self._active[k] = rec

    def get_active(self, now: Optional[datetime] = None) -> List[EstimateRecord]:
        """Return non-expired active estimates."""
        instant = now or datetime.now(timezone.utc)
        return [r for r in self._active.values() if not r.is_expired(instant)]

    def _archive(self, key: tuple, snapshot: EstimateRecord) -> EstimateRecord:
        # All validation and arithmetic must finish before either collection changes.
        self._history.append(snapshot)
        del self._active[key]
        return snapshot

    def sweep_expired(self, now: Optional[datetime] = None) -> List[EstimateRecord]:
        instant = now or datetime.now(timezone.utc)
        return [
            self._archive(key, replace(rec, status=EstimateStatus.EXPIRED))
            for key, rec in list(self._active.items()) if rec.is_expired(instant)
        ]

    def ingest_verified(
        self,
        config_id: str,
        field_name: str,
        target_market: str,
        verified_value: float,
        observation_id: str,
        evidence_class: EvidenceClass | str,
        model_year: Optional[str] = None,
        effective_period: Optional[str] = None,
        price_basis: Optional[str] = "gross_list_eur",
        *,
        now: Optional[datetime] = None,
    ) -> Optional[EstimateRecord]:
        """Supersede an exact live match, returning None for absent or expired entries.

        Catch EstimateQualifierMismatch to reconcile other live candidate keys.
        A mismatch leaves both collections untouched.
        """
        ev_cls = EvidenceClass(evidence_class)
        if ev_cls not in ALLOWED_VERIFIED_EVIDENCE_CLASSES:
            raise ValueError(
                f"Evidence class '{ev_cls.value}' is not Priority 1 or 2; cannot supersede estimate."
            )

        exact_k = (config_id, field_name, target_market, model_year, effective_period, price_basis)
        verified_value = _positive_number(verified_value)
        if not isinstance(observation_id, str) or not observation_id.strip():
            raise ValueError("Missing verified observation ID")
        existing = self._active.get(exact_k)
        instant = now or datetime.now(timezone.utc)
        if existing is None:
            candidates = [
                key for key, rec in self._active.items()
                if key[:3] == exact_k[:3] and not rec.is_expired(instant)
            ]
            if candidates:
                mismatch = EstimateQualifierMismatch(exact_k, tuple(candidates))
                logging.getLogger(__name__).warning("%s", mismatch)
                raise mismatch
            return None
        if existing.is_expired(instant):
            self._archive(exact_k, replace(existing, status=EstimateStatus.EXPIRED))
            return None

        # Unknown qualifiers can match identical unknowns for retirement only.
        error = None
        if model_year and effective_period and price_basis:
            error = round(((existing.value - verified_value) / verified_value) * 100.0, 2)
            if not math.isfinite(error):
                raise ValueError("Non-finite calibration error")
        snapshot = replace(
            existing, status=EstimateStatus.SUPERSEDED,
            superseding_observation_id=observation_id, signed_error_pct=error,
        )
        return self._archive(exact_k, snapshot)

    def ingest_verified_batch(
        self, observations: Iterable[dict[str, Any]], *, now: Optional[datetime] = None,
    ) -> dict[str, Any]:
        """Process trusted ingest arguments independently, preserving input order.

        Qualifier conflicts require reconciliation. Invalid values are reported
        separately. Programming errors (e.g. unknown argument names) propagate.
        """
        instant = now or datetime.now(timezone.utc)
        results = []
        for index, observation in enumerate(observations):
            row = {"index": index, "observation_id": observation.get("observation_id")}
            try:
                record = self.ingest_verified(**observation, now=instant)
            except EstimateQualifierMismatch as exc:
                row.update(status="QUALIFIER_MISMATCH", requested_key=exc.requested_key,
                           candidate_keys=exc.candidate_keys)
            except ValueError as exc:
                row.update(status="INVALID_INPUT", reason=str(exc))
            else:
                if record is None:
                    row.update(status="NO_LIVE_MATCH")
                else:
                    row.update(status="SUPERSEDED", estimate_id=record.estimate_id)
            results.append(row)
        return {"results": results}

    def to_dict(self) -> Dict[str, Any]:
        return {
            "active": [asdict(r) for r in self.active.values()],
            "history": [asdict(r) for r in self.history],
        }

    def save(self, path: Path) -> None:
        path.write_text(json.dumps(self.to_dict(), indent=2) + "\n", encoding="utf-8")

    @classmethod
    def load(cls, path: Path) -> "EstimationStore":
        data = json.loads(path.read_text(encoding="utf-8"))
        store = cls()
        for item in data.get("active", []):
            store.add_estimate(EstimateRecord(**item))
        for item in data.get("history", []):
            rec = EstimateRecord(**item)
            if rec.status == EstimateStatus.ACTIVE:
                raise ValueError("Active record in estimate history")
            store._history.append(rec)
        return store


def assert_statutory_ready(
    field_statuses: Dict[str, ValueStatus | str],
    required_fields: Optional[frozenset[str]] = None,
    include_estimated: Optional[bool] = None,
) -> None:
    """Check trusted, internally resolved statuses only.

    This helper does not authenticate provenance. Integrations must resolve each
    status from accepted evidence and never forward a client-supplied status map.
    """
    _ = include_estimated  # intentionally ignored — unconditional rejection
    if required_fields is not None:
        if not required_fields.issuperset(STATUTORY_REQUIRED_FIELDS):
            raise StatutoryFirewallError(
                "required_fields must be a superset of STATUTORY_REQUIRED_FIELDS"
            )
        req = required_fields
    else:
        req = STATUTORY_REQUIRED_FIELDS

    bad = []
    for f in sorted(req):
        st = field_statuses.get(f)
        if st != ValueStatus.VERIFIED and st != ValueStatus.VERIFIED.value:
            bad.append(f)
    if bad:
        raise StatutoryFirewallError(
            f"Statutory/verified-TCO refusal: fields not VERIFIED: {', '.join(bad)}"
        )


def compute_preview_tco_status(
    field_statuses: Dict[str, Optional[ValueStatus | str]],
    required_fields: Optional[frozenset[str]] = None,
) -> Dict[str, Any]:
    """Propagate ESTIMATED or INCOMPLETE taint to derived preview TCO outputs."""
    req = required_fields if required_fields is not None else STATUTORY_REQUIRED_FIELDS
    tainted: List[str] = []
    missing: List[str] = []
    for f in sorted(req):
        st = field_statuses.get(f)
        if st == ValueStatus.ESTIMATED or st == ValueStatus.ESTIMATED.value:
            tainted.append(f)
        elif st != ValueStatus.VERIFIED and st != ValueStatus.VERIFIED.value:
            missing.append(f)

    if tainted:
        status = "ESTIMATED"
    elif missing:
        status = "INCOMPLETE"
    else:
        status = "VERIFIED"

    return {
        "tco_status": status,
        "tainted_fields": tainted,
        "missing_fields": missing,
    }
