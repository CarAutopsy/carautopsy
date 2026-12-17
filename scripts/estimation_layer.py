"""Estimation Layer & Statutory Firewall (Issue #536).

Implements the Two-Track Truth model from docs/protocols/estimation-and-handbook-protocol.md:
- Separate logical layer for ESTIMATED values (never promotes to TCO_READY_AT_AND_DE).
- Unconditional rejection of ESTIMATED/missing inputs in statutory/tax-pack/verified-TCO exports.
- Atomic replacement with immutable SUPERSEDED history on VERIFIED ingest.
"""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

PROHIBITED_ESTIMATION_FIELDS = frozenset({
    "at_own_weight_kg",
    "electric_continuous_power_kw",
})

STATUTORY_REQUIRED_FIELDS = frozenset({
    "at_eur_price",
    "de_eur_price",
    "at_own_weight_kg",
    "electric_continuous_power_kw",
    "consumption_kwh_100km",
})


class StatutoryFirewallError(ValueError):
    """Raised when an ESTIMATED or missing input is passed to a statutory/verified-TCO surface."""


def compute_e1_vat_proxy(de_gross_eur: float) -> int:
    """E1_CROSS_MARKET VAT-adjusted proxy: DE_gross * (1.20 / 1.19) rounded to nearest €10."""
    raw = de_gross_eur * (1.20 / 1.19)
    return int(round(raw / 10.0) * 10)


@dataclass
class EstimateRecord:
    estimate_id: str
    config_id: str
    field: str
    value: float
    estimation_tier: str  # E1_CROSS_MARKET | E2_TRIM_INTERPOLATION | E3_PRESS_OR_DEALER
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
    value_status: str = "ESTIMATED"
    status: str = "ACTIVE"  # ACTIVE | SUPERSEDED | EXPIRED
    superseding_observation_id: Optional[str] = None
    signed_error_pct: Optional[float] = None
    calibration_sample_size: Optional[int] = None
    lower_bound: Optional[float] = None
    upper_bound: Optional[float] = None

    def __post_init__(self) -> None:
        if self.field in PROHIBITED_ESTIMATION_FIELDS:
            raise ValueError(
                f"Field '{self.field}' is prohibited from E1/E2/E3 estimation; must remain null until verified."
            )
        if self.estimation_tier == "E3_PRESS_OR_DEALER" and self.expires_at is None:
            dt = datetime.fromisoformat(self.estimated_at.replace("Z", "+00:00"))
            self.expires_at = (dt + timedelta(days=90)).isoformat()


class EstimationStore:
    """In-memory / JSON-serializable store for active estimates and immutable SUPERSEDED history."""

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

    def ingest_verified(
        self,
        config_id: str,
        field_name: str,
        target_market: str,
        verified_value: float,
        observation_id: str,
        model_year: Optional[str] = None,
        effective_period: Optional[str] = None,
        price_basis: Optional[str] = "gross_list_eur",
    ) -> Optional[EstimateRecord]:
        """Atomically supersede any matching active estimate and record signed_error_pct."""
        k = (config_id, field_name, target_market, model_year, effective_period, price_basis)
        existing = self.active.pop(k, None)
        if existing is None:
            return None
        existing.status = "SUPERSEDED"
        existing.superseding_observation_id = observation_id
        if verified_value:
            existing.signed_error_pct = round(
                ((existing.value - verified_value) / verified_value) * 100.0, 2
            )
        self.history.append(existing)
        return existing


def assert_statutory_ready(
    field_statuses: Dict[str, str],
    required_fields: Optional[frozenset[str]] = None,
    include_estimated: Optional[bool] = None,
) -> None:
    """Unconditionally reject missing or ESTIMATED inputs for statutory/verified-TCO surfaces.

    The `include_estimated` parameter is accepted only to verify that passing True/False/None
    never bypasses the statutory firewall.
    """
    _ = include_estimated  # intentionally ignored — unconditional rejection
    req = required_fields or STATUTORY_REQUIRED_FIELDS
    bad = [
        f for f in sorted(req)
        if field_statuses.get(f) != "VERIFIED"
    ]
    if bad:
        raise StatutoryFirewallError(
            f"Statutory/verified-TCO refusal: fields not VERIFIED: {', '.join(bad)}"
        )


def compute_preview_tco_status(field_statuses: Dict[str, str]) -> Dict[str, Any]:
    """Propagate ESTIMATED taint to derived preview TCO outputs."""
    tainted = [f for f, st in sorted(field_statuses.items()) if st == "ESTIMATED"]
    return {
        "tco_status": "ESTIMATED" if tainted else "VERIFIED",
        "tainted_fields": tainted,
    }
