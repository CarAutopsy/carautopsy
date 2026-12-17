"""Estimation Layer & Statutory Firewall (Issue #536).

Implements the Two-Track Truth model from docs/protocols/estimation-and-handbook-protocol.md:
- Separate logical layer for ESTIMATED values (never promotes to TCO_READY_AT_AND_DE).
- Unconditional rejection of ESTIMATED/missing inputs in statutory/tax-pack/verified-TCO exports.
- Atomic replacement with immutable SUPERSEDED history on VERIFIED ingest.
"""

from __future__ import annotations

from dataclasses import dataclass, asdict
from datetime import datetime, timedelta, timezone
from enum import Enum
import json
from pathlib import Path
from typing import Any, Dict, List, Optional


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
ALLOWED_VERIFIED_EVIDENCE_CLASSES = frozenset({EvidenceClass.PRIORITY_1, EvidenceClass.PRIORITY_2})

STATUTORY_REQUIRED_FIELDS = frozenset({
    "at_eur_price",
    "de_eur_price",
    "at_own_weight_kg",
    "electric_continuous_power_kw",
    "consumption_kwh_100km",
})


class StatutoryFirewallError(ValueError):
    """Raised when an ESTIMATED or missing input is passed to a statutory/verified-TCO surface."""


def compute_e1_de_to_at(de_gross_eur: float) -> int:
    """E1_CROSS_MARKET VAT-adjusted proxy (DE -> AT): DE_gross * (1.20 / 1.19) rounded to nearest €10."""
    raw = de_gross_eur * (1.20 / 1.19)
    return int(round(raw / 10.0) * 10)


def compute_e1_at_to_de(at_gross_eur: float) -> int:
    """E1_CROSS_MARKET VAT-adjusted proxy (AT -> DE): AT_gross * (1.19 / 1.20) rounded to nearest €10."""
    raw = at_gross_eur * (1.19 / 1.20)
    return int(round(raw / 10.0) * 10)


@dataclass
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
    source_observation_ids: List[str]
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
        self.estimation_tier = EstimationTier(self.estimation_tier)
        self.value_status = ValueStatus(self.value_status)
        self.status = EstimateStatus(self.status)

        if self.field in ESTIMABLE_PRICE_FIELDS:
            pass
        elif self.field in ESTIMABLE_E3_ONLY_FIELDS and self.estimation_tier == EstimationTier.E3_PRESS_OR_DEALER:
            pass
        else:
            raise ValueError(
                f"Field '{self.field}' is not allowlisted for tier '{self.estimation_tier.value}'."
            )

        est_dt = datetime.fromisoformat(self.estimated_at.replace("Z", "+00:00"))
        if est_dt.tzinfo is None:
            est_dt = est_dt.replace(tzinfo=timezone.utc)
        self.estimated_at = est_dt.astimezone(timezone.utc).isoformat()

        if self.expires_at is not None:
            exp_dt = datetime.fromisoformat(self.expires_at.replace("Z", "+00:00"))
            if exp_dt.tzinfo is None:
                exp_dt = exp_dt.replace(tzinfo=timezone.utc)
            self.expires_at = exp_dt.astimezone(timezone.utc).isoformat()
        elif self.estimation_tier == EstimationTier.E3_PRESS_OR_DEALER:
            self.expires_at = (est_dt + timedelta(days=90)).astimezone(timezone.utc).isoformat()


class EstimationStore:
    """JSON-serializable store for active estimates and immutable SUPERSEDED/EXPIRED history."""

    def __init__(self) -> None:
        self.active: Dict[tuple, EstimateRecord] = {}
        self.history: List[EstimateRecord] = []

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
        k = self._key(rec)
        if k in self.active:
            raise ValueError(f"Ambiguous overlapping active estimate for key {k}")
        self.active[k] = rec

    def get_active(self, now: Optional[datetime] = None) -> List[EstimateRecord]:
        """Return non-expired active estimates."""
        now_dt = now or datetime.now(timezone.utc)
        if now_dt.tzinfo is None:
            now_dt = now_dt.replace(tzinfo=timezone.utc)
        result: List[EstimateRecord] = []
        for rec in self.active.values():
            if rec.expires_at:
                exp_dt = datetime.fromisoformat(rec.expires_at.replace("Z", "+00:00"))
                if exp_dt <= now_dt:
                    continue
            result.append(rec)
        return result

    def sweep_expired(self, now: Optional[datetime] = None) -> List[EstimateRecord]:
        """Mark expired active estimates as EXPIRED and move them to immutable history."""
        now_dt = now or datetime.now(timezone.utc)
        if now_dt.tzinfo is None:
            now_dt = now_dt.replace(tzinfo=timezone.utc)
        expired_keys = []
        for k, rec in self.active.items():
            if rec.expires_at:
                exp_dt = datetime.fromisoformat(rec.expires_at.replace("Z", "+00:00"))
                if exp_dt <= now_dt:
                    expired_keys.append(k)
        moved: List[EstimateRecord] = []
        for k in expired_keys:
            rec = self.active.pop(k)
            rec.status = EstimateStatus.EXPIRED
            self.history.append(rec)
            moved.append(rec)
        return moved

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
    ) -> Optional[EstimateRecord]:
        """Atomically supersede any matching active estimate and record signed_error_pct."""
        ev_cls = EvidenceClass(evidence_class)
        if ev_cls not in ALLOWED_VERIFIED_EVIDENCE_CLASSES:
            raise ValueError(
                f"Evidence class '{ev_cls.value}' is not Priority 1 or 2; cannot supersede estimate."
            )

        exact_k = (config_id, field_name, target_market, model_year, effective_period, price_basis)
        existing = self.active.pop(exact_k, None)

        if existing is None and model_year is None and effective_period is None:
            # Fallback to (config_id, field_name, target_market) only when qualifiers are omitted
            matches = [
                k for k in self.active
                if k[0] == config_id and k[1] == field_name and k[2] == target_market
            ]
            if len(matches) > 1:
                raise ValueError(
                    f"Ambiguous active estimates for {(config_id, field_name, target_market)}: {matches}"
                )
            if len(matches) == 1:
                existing = self.active.pop(matches[0])

        if existing is None:
            return None

        existing.status = EstimateStatus.SUPERSEDED
        existing.superseding_observation_id = observation_id
        if verified_value:
            existing.signed_error_pct = round(
                ((existing.value - verified_value) / verified_value) * 100.0, 2
            )
        self.history.append(existing)
        return existing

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
            rec = object.__new__(EstimateRecord)
            for k, v in item.items():
                setattr(rec, k, v)
            rec.estimation_tier = EstimationTier(rec.estimation_tier)
            rec.value_status = ValueStatus(rec.value_status)
            rec.status = EstimateStatus(rec.status)
            store.history.append(rec)
        return store


def assert_statutory_ready(
    field_statuses: Dict[str, ValueStatus | str],
    required_fields: Optional[frozenset[str]] = None,
    include_estimated: Optional[bool] = None,
) -> None:
    """Unconditionally reject missing or ESTIMATED inputs for statutory/verified-TCO surfaces."""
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
