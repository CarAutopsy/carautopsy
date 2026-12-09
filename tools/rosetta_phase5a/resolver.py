"""Isolated Phase 5a universal vehicle identity resolver contracts.

This module is intentionally isolated from production catalogue, database and
publication paths. It implements T1-T3 foundational contracts plus the P0/P1
corrective requirements. It never performs production promotion.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from enum import Enum
from typing import Any, Callable, Iterable, Mapping


class TemporalDomain(str, Enum):
    COMMERCIAL_OFFER = "commercial_offer"
    PRODUCTION = "production"
    TECHNICAL_APPLICABILITY = "technical_applicability"


class TemporalPrecision(str, Enum):
    DAY = "day"
    MONTH = "month"
    YEAR = "year"
    UNKNOWN = "unknown"


class Applicability(str, Enum):
    CERTAIN = "certain"
    POSSIBLE = "possible"
    NONE = "none"
    # Audit-facing aliases.
    OPEN_CONFIRMED = "certain"
    UNKNOWN = "possible"
    CLOSED = "none"


class TemporalState(str, Enum):
    CLOSED = "closed"
    OPEN_CONFIRMED = "open_confirmed"
    UNKNOWN = "unknown"


FRESHNESS_POLICIES: dict[str, timedelta] = {
    "freshness-v1": timedelta(days=365),
}


@dataclass(frozen=True)
class TemporalInterval:
    """Explicit temporal interval.

    Unknown endpoints are never expanded to infinity. Endpoint precision and
    uncertainty are explicit; historical replay is separated from live
    assessment.
    """

    domain: TemporalDomain
    start: date | None
    end: date | None
    start_status: str
    end_status: str
    precision: TemporalPrecision
    start_precision: TemporalPrecision | None = None
    end_precision: TemporalPrecision | None = None
    start_uncertainty_days: int = 0
    end_uncertainty_days: int = 0
    freshness_policy_version: str | None = None
    assessment_mode: str = "live"

    def __post_init__(self) -> None:
        if self.start_status not in {"known", "unknown"}:
            raise ValueError("start_status must be 'known' or 'unknown'")
        if self.end_status not in {"known", "unknown"}:
            raise ValueError("end_status must be 'known' or 'unknown'")
        if self.start_status == "known" and self.start is None:
            raise ValueError("a known start requires a date")
        if self.start_status == "unknown" and self.start is not None:
            raise ValueError("an unknown start cannot carry a date")
        if self.end_status == "known" and self.end is None:
            raise ValueError("a known end requires a date")
        if self.end_status == "unknown" and self.end is not None:
            raise ValueError("an unknown end cannot carry a date")
        if (self.start_status == "known" and self.end_status == "known"
                and self.start is not None and self.end is not None
                and self.start > self.end):
            raise ValueError("start cannot be after end")
        if self.start_precision is None:
            object.__setattr__(self, "start_precision", self.precision)
        if self.end_precision is None:
            object.__setattr__(self, "end_precision", self.precision)

    @property
    def state(self) -> TemporalState:
        if self.start_status == "unknown" or self.end_status == "unknown":
            return TemporalState.UNKNOWN
        if self.start_precision != TemporalPrecision.DAY or self.end_precision != TemporalPrecision.DAY:
            return TemporalState.UNKNOWN
        if self.start_uncertainty_days or self.end_uncertainty_days:
            return TemporalState.UNKNOWN
        return TemporalState.OPEN_CONFIRMED

    def _certain_start(self) -> date | None:
        if self.start_status != "known" or self.start is None:
            return None
        if self.start_precision != TemporalPrecision.DAY or self.start_uncertainty_days:
            return None
        return self.start

    def _certain_end(self) -> date | None:
        if self.end_status != "known" or self.end is None:
            return None
        if self.end_precision != TemporalPrecision.DAY or self.end_uncertainty_days:
            return None
        return self.end

    def classify(self, as_of: date) -> Applicability:
        start = self.start
        end = self.end
        start_precision = self.start_precision or self.precision
        end_precision = self.end_precision or self.precision

        # Definite exclusion uses conservative bounds so imprecise endpoints do
        # not falsely exclude a date inside their uncertainty/precision.
        if self.start_status == "known" and start is not None:
            if start_precision == TemporalPrecision.MONTH:
                lower = start.replace(day=1)
            elif start_precision == TemporalPrecision.YEAR:
                lower = date(start.year, 1, 1)
            else:
                lower = start - timedelta(days=self.start_uncertainty_days)
            if as_of < lower:
                return Applicability.NONE
        if self.end_status == "known" and end is not None:
            if end_precision == TemporalPrecision.MONTH:
                # Last day of end month.
                if end.month == 12:
                    upper = date(end.year, 12, 31)
                else:
                    upper = date(end.year, end.month + 1, 1) - timedelta(days=1)
            elif end_precision == TemporalPrecision.YEAR:
                upper = date(end.year, 12, 31)
            else:
                upper = end + timedelta(days=self.end_uncertainty_days)
            if as_of > upper:
                return Applicability.NONE

        if self.start_status == "unknown" or self.end_status == "unknown":
            return Applicability.POSSIBLE
        if start_precision != TemporalPrecision.DAY or end_precision != TemporalPrecision.DAY:
            return Applicability.POSSIBLE
        if self.start_uncertainty_days or self.end_uncertainty_days:
            return Applicability.POSSIBLE
        return Applicability.CERTAIN

    def commercially_available_on(self, as_of: date) -> Applicability:
        if self.domain != TemporalDomain.COMMERCIAL_OFFER:
            return Applicability.NONE
        return self.classify(as_of)

    def is_fresh(self, as_of: date) -> bool:
        if self.assessment_mode == "historical_replay":
            return True
        if self.freshness_policy_version is None:
            return True
        delta = FRESHNESS_POLICIES.get(self.freshness_policy_version)
        if delta is None:
            return False
        if self.end is None:
            return True
        return (as_of - self.end) <= delta


def _temporal_overlap(left: TemporalInterval | None, right: TemporalInterval | None) -> bool:
    if left is None or right is None:
        return True
    left_start = left._certain_start()
    left_end = left._certain_end()
    right_start = right._certain_start()
    right_end = right._certain_end()
    if None in (left_start, left_end, right_start, right_end):
        return False
    return max(left_start, right_start) <= min(left_end, right_end)


@dataclass(frozen=True)
class TolerancePolicy:
    version: str
    tolerance: Decimal
    unit: str | None = None


# Pinned, field-specific tolerance policies. Statutory power and weight are
# exact. Other fields may only receive an explicitly approved policy.
FIELD_TOLERANCE_POLICIES: dict[str, TolerancePolicy] = {
    "continuous_power_kw": TolerancePolicy("continuous_power_kw-exact-v1", Decimal("0"), "kW"),
    "own_weight_kg": TolerancePolicy("own_weight_kg-exact-v1", Decimal("0"), "kg"),
    "maximum_mass_kg": TolerancePolicy("maximum_mass_kg-exact-v1", Decimal("0"), "kg"),
    "battery_capacity_kwh": TolerancePolicy("battery_capacity_kwh-exact-v1", Decimal("0"), "kWh"),
    "range_km": TolerancePolicy("range_km-v1", Decimal("5"), "km"),
}

TOLERANCE_POLICIES: dict[str, TolerancePolicy] = {
    "exact-v1": TolerancePolicy("exact-v1", Decimal("0")),
}
TOLERANCE_POLICIES.update({policy.version: policy for policy in FIELD_TOLERANCE_POLICIES.values()})


def tolerance_for_field(field_name: str) -> TolerancePolicy:
    return FIELD_TOLERANCE_POLICIES.get(field_name, TolerancePolicy(f"{field_name}-exact-v1", Decimal("0")))


def tolerance_policy(version: str) -> TolerancePolicy:
    if version not in TOLERANCE_POLICIES:
        raise ValueError(f"unknown tolerance policy version: {version}")
    return TOLERANCE_POLICIES[version]


@dataclass(frozen=True)
class Assertion:
    assertion_id: str
    subject_id: str
    field: str
    value: Any
    unit: str | None = None
    measurement_basis: str | None = None
    source_id: str = ""
    tolerance_policy: str = "exact-v1"
    required: bool = True
    technical_identity: str | None = None
    revision: str | None = None
    market: str | None = None
    equipment: str | None = None
    temporal: TemporalInterval | None = None
    evidence_review_status: str = "reviewed"
    permitted_use: str = "calculation"

    def __post_init__(self) -> None:
        if self.value is None:
            raise ValueError("assertion value must not be null")
        if isinstance(self.value, bool):
            raise ValueError("assertion value must not be boolean")
        if isinstance(self.value, (int, float)):
            if not math.isfinite(self.value):
                raise ValueError("assertion value must be finite")
        if isinstance(self.value, Decimal):
            if not self.value.is_finite():
                raise ValueError("assertion value must be finite")
        if isinstance(self.value, str):
            try:
                parsed = Decimal(self.value)
            except (InvalidOperation, ValueError):
                parsed = None
            if parsed is not None and not parsed.is_finite():
                raise ValueError("assertion value must be finite")
        if self.assertion_id is None or str(self.assertion_id).strip() == "":
            raise ValueError("assertion_id is required")
        if self.subject_id is None or str(self.subject_id).strip() == "":
            raise ValueError("subject_id is required")
        if self.field is None or str(self.field).strip() == "":
            raise ValueError("field is required")

    def normalized_value(self) -> Any:
        value = self.value
        if isinstance(value, bool):
            return value
        if isinstance(value, (int, float)):
            return Decimal(str(value))
        if isinstance(value, str):
            try:
                return Decimal(value)
            except (InvalidOperation, ValueError):
                return value.strip().casefold()
        return value

    def pinned_policy(self) -> TolerancePolicy:
        return tolerance_for_field(self.field)


@dataclass(frozen=True)
class PairComparison:
    left_id: str
    right_id: str
    field: str
    status: str
    detail: str = ""


@dataclass(frozen=True)
class CanonicalSelection:
    selection_id: str
    subject_id: str
    field: str
    selected_assertion_ids: tuple[str, ...]
    policy_version: str
    reviewer: str
    reviewed_at: date
    supporting_evidence_ids: tuple[str, ...] = field(default_factory=tuple)
    selected_value: Any = None

    def __post_init__(self) -> None:
        if not self.supporting_evidence_ids:
            object.__setattr__(self, "supporting_evidence_ids", self.selected_assertion_ids)


def _applicable(left: Assertion, right: Assertion) -> bool:
    if left.subject_id != right.subject_id:
        return False
    if left.technical_identity != right.technical_identity:
        return False
    if left.revision != right.revision:
        return False
    if left.field != right.field:
        return False
    if left.measurement_basis in (None, "", "unknown"):
        return False
    if right.measurement_basis in (None, "", "unknown"):
        return False
    if left.unit != right.unit:
        return False
    if left.market != right.market:
        return False
    if left.equipment != right.equipment:
        return False
    if left.evidence_review_status != right.evidence_review_status:
        return False
    if left.evidence_review_status not in {"reviewed", "approved", "verified"}:
        return False
    if left.permitted_use != right.permitted_use:
        return False
    if left.permitted_use not in {"calculation", "analysis", "all"}:
        return False
    if not _temporal_overlap(left.temporal, right.temporal):
        return False
    return True


def _pair_status(left: Assertion, right: Assertion) -> str:
    if not _applicable(left, right):
        return "not_applicable"
    if left.measurement_basis != right.measurement_basis:
        return "semantic_mismatch"
    left_value = left.normalized_value()
    right_value = right.normalized_value()
    if left_value == right_value:
        return "identical"
    policy = tolerance_for_field(left.field)
    if left.pinned_policy().version != right.pinned_policy().version:
        return "incompatible_tolerance_policy"
    if isinstance(left_value, Decimal) and isinstance(right_value, Decimal):
        if abs(left_value - right_value) <= policy.tolerance:
            return "within_tolerance"
        return "contradictory"
    return "contradictory"


def _canonical_valid(
    canonical: CanonicalSelection | None,
    assertions: list[Assertion],
    contradictory_pairs: list[PairComparison],
    semantic_pairs: list[PairComparison],
) -> tuple[bool, list[str]]:
    if canonical is None:
        return False, ["no_canonical_selection"]
    by_id = {item.assertion_id: item for item in assertions}
    if canonical.policy_version != tolerance_for_field(canonical.field).version:
        return False, ["wrong_tolerance_policy"]
    if not canonical.reviewer:
        return False, ["missing_reviewer"]
    if not canonical.selected_assertion_ids:
        return False, ["empty_selection"]
    if any(item not in by_id for item in canonical.selected_assertion_ids):
        return False, ["unknown_selected_assertion"]
    selected = [by_id[item] for item in canonical.selected_assertion_ids]
    if any(item.subject_id != canonical.subject_id for item in selected):
        return False, ["subject_mismatch"]
    if any(item.field != canonical.field for item in selected):
        return False, ["field_mismatch"]
    values = {item.normalized_value() for item in selected}
    if len(values) != 1:
        return False, ["non_unique_selected_value"]
    if canonical.selected_value is not None and canonical.selected_value != next(iter(values)):
        return False, ["selected_value_mismatch"]
    # Canonical selection cannot override unresolved contradiction or semantic
    # incompatibility.
    if contradictory_pairs or semantic_pairs:
        return False, ["new_contradictory_evidence"]
    return True, []


def reconcile_assertions(
    assertions: Iterable[Assertion],
    canonical: CanonicalSelection | None = None,
) -> dict[str, Any]:
    items = list(assertions)
    by_id = {item.assertion_id: item for item in items}
    if len(by_id) != len(items):
        raise ValueError("duplicate assertion_id")

    pairs: list[PairComparison] = []
    contradictory_pairs: list[PairComparison] = []
    semantic_pairs: list[PairComparison] = []
    within_tolerance_pairs: list[PairComparison] = []
    identical_pairs: list[PairComparison] = []
    not_applicable_pairs: list[PairComparison] = []

    for index, left in enumerate(items):
        for right in items[index + 1:]:
            status = _pair_status(left, right)
            pair = PairComparison(left.assertion_id, right.assertion_id, left.field, status)
            pairs.append(pair)
            if status == "contradictory":
                contradictory_pairs.append(pair)
            elif status in {"not_applicable", "semantic_mismatch", "incompatible_units", "incompatible_tolerance_policy"}:
                if status == "not_applicable":
                    not_applicable_pairs.append(pair)
                else:
                    semantic_pairs.append(pair)
            elif status == "within_tolerance":
                within_tolerance_pairs.append(pair)
            elif status == "identical":
                identical_pairs.append(pair)

    canonical_valid, canonical_reasons = _canonical_valid(
        canonical, items, contradictory_pairs, semantic_pairs
    )

    comparable_pairs = [pair for pair in pairs if pair.status != "not_applicable"]
    if contradictory_pairs:
        status = "contradictory"
    elif semantic_pairs:
        status = "semantic_mismatch"
    elif not comparable_pairs and items:
        status = "not_comparable"
    elif within_tolerance_pairs:
        if canonical is not None and canonical_valid:
            status = "resolved_by_canonical"
        else:
            status = "unresolved_within_tolerance"
    elif items and all(
        _pair_status(items[0], item) == "identical" for item in items[1:]
        if _applicable(items[0], item)
    ) and any(_applicable(items[0], item) for item in items[1:]):
        status = "identical"
    else:
        status = "unresolved"

    if canonical is not None and not canonical_valid and (contradictory_pairs or semantic_pairs):
        status = "canonical_invalidated"

    return {
        "status": status,
        "pairwise": [pair.__dict__ for pair in pairs],
        "contradictory_pairs": [pair.__dict__ for pair in contradictory_pairs],
        "semantic_mismatch_pairs": [pair.__dict__ for pair in semantic_pairs],
        "within_tolerance_pairs": [pair.__dict__ for pair in within_tolerance_pairs],
        "identical_pairs": [pair.__dict__ for pair in identical_pairs],
        "not_applicable_pairs": [pair.__dict__ for pair in not_applicable_pairs],
        "canonical_valid": canonical_valid,
        "canonical_reasons": canonical_reasons,
        "canonical_selection": canonical.selection_id if canonical is not None else None,
        "canonical_value": canonical.selected_value if (canonical is not None and canonical_valid) else None,
    }


class CommercialVisibility(str, Enum):
    VISIBLE = "visible"
    RESTRICTED = "restricted"
    HIDDEN = "hidden"


class TechnicalIdentityConfidence(str, Enum):
    VERIFIED_EXACT = "verified_exact"
    USER_CONFIRMED_DOCUMENTED = "user_confirmed_documented"
    USER_CONFIRMED_UNDOCUMENTED = "user_confirmed_undocumented"
    PROVISIONAL = "provisional"
    # Compatibility aliases.
    VERIFIED = "verified_exact"
    PROBABLE = "provisional"
    UNRESOLVED = "provisional"
    UNKNOWN = "provisional"


class FinancialReadiness(str, Enum):
    READY = "ready"
    BLOCKED_MISSING_REQUIRED_INPUT = "blocked_missing_required_input"
    BLOCKED_UNRESOLVED_IDENTITY = "blocked_unresolved_identity"
    BLOCKED_RIGHTS = "blocked_rights"
    BLOCKED_UNSUPPORTED_MODE = "blocked_unsupported_mode"


class AcquisitionMode(str, Enum):
    NEW = "new"
    USED = "used"


class CalculationScope(str, Enum):
    OPERATING_ONLY = "operating_only"
    FULL_OWNERSHIP = "full_ownership"


ENGINE_REQUIRED_SCENARIO_INPUTS: frozenset[str] = frozenset({
    "identity",
    "country",
    "gross_price_eur",
    "own_weight_kg",
    "maximum_mass_kg",
    "continuous_power_kw",
    "consumption_kwh_100km",
    "registration_date",
    "annual_km",
    "years",
})


@dataclass(frozen=True)
class VehicleStatus:
    subject_id: str
    commercial_visibility: CommercialVisibility
    technical_identity_confidence: TechnicalIdentityConfidence
    acquisition_mode: AcquisitionMode
    calculation_scope: CalculationScope
    provided_inputs: frozenset[str] = field(default_factory=frozenset)
    required_inputs: frozenset[str] = field(default_factory=lambda: ENGINE_REQUIRED_SCENARIO_INPUTS)
    optional_inputs_missing: frozenset[str] = field(default_factory=frozenset)
    rights_ok: bool = True
    # Retained for compatibility; intentionally not used for readiness.
    required_inputs_missing: frozenset[str] = field(default_factory=frozenset)
    verified_inputs: bool = False
    user_assumptions_available: bool = False

    @property
    def missing_required_inputs(self) -> frozenset[str]:
        return self.required_inputs - set(self.provided_inputs)

    @property
    def financial_calculation_mode(self) -> str:
        if self.calculation_scope == CalculationScope.OPERATING_ONLY:
            return "blocked"
        if not self.rights_ok:
            return "blocked"
        if self.missing_required_inputs:
            return "blocked"
        if self.user_assumptions_available:
            return "assumption"
        return "blocked"

    @property
    def financial_readiness(self) -> FinancialReadiness:
        if not self.rights_ok:
            return FinancialReadiness.BLOCKED_RIGHTS
        if self.missing_required_inputs:
            return FinancialReadiness.BLOCKED_MISSING_REQUIRED_INPUT
        if self.calculation_scope == CalculationScope.OPERATING_ONLY:
            return FinancialReadiness.BLOCKED_UNSUPPORTED_MODE
        if self.financial_calculation_mode == "blocked":
            if self.technical_identity_confidence not in {
                TechnicalIdentityConfidence.VERIFIED_EXACT,
                TechnicalIdentityConfidence.USER_CONFIRMED_DOCUMENTED,
            }:
                return FinancialReadiness.BLOCKED_UNRESOLVED_IDENTITY
            return FinancialReadiness.BLOCKED_UNSUPPORTED_MODE
        return FinancialReadiness.READY

    def can_calculate_verified(self) -> bool:
        # Verified catalogue execution is disabled in this isolated prototype.
        return False

    def can_calculate_assumption(self) -> bool:
        return self.financial_calculation_mode == "assumption"


def financial_handoff(
    status: VehicleStatus,
    *,
    acquisition_mode: AcquisitionMode | None = None,
    calculation_scope: CalculationScope | None = None,
    scenario_payload: Mapping[str, Any] | None = None,
    assumption: bool = False,
    engine: Callable[[Mapping[str, Any]], Mapping[str, Any]] | None = None,
) -> dict[str, Any]:
    mode = acquisition_mode or status.acquisition_mode
    scope = calculation_scope or status.calculation_scope
    blocked_reasons: list[str] = []

    if status.financial_readiness != FinancialReadiness.READY:
        blocked_reasons.append(f"financial_readiness={status.financial_readiness.value}")
    if scope == CalculationScope.OPERATING_ONLY:
        blocked_reasons.append("operating_only_execution_unsupported")
    if not status.user_assumptions_available and not assumption:
        blocked_reasons.append("verified_execution_disabled_in_phase5a_prototype")
    if scenario_payload is None:
        blocked_reasons.append("missing_scenario_payload")

    # Blocked modes are rejected before the engine is ever invoked.
    if blocked_reasons:
        return {
            "status": "blocked",
            "calculation_mode": "blocked",
            "verified_calculation": False,
            "input_provenance": "unavailable",
            "acquisition_mode": mode.value,
            "calculation_scope": scope.value,
            "ownership_cost_eur": None,
            "engine_result": None,
            "blocked_reasons": blocked_reasons,
            "global_promotion": False,
        }

    if engine is None:
        import sys
        from pathlib import Path

        root = Path(__file__).resolve().parents[2]
        api_dir = root / "apps" / "api"
        if str(api_dir) not in sys.path:
            sys.path.insert(0, str(api_dir))
        import engine_service as engine_module  # noqa: WPS433

        engine = engine_module._estimate_bev

    try:
        engine_result = engine(dict(scenario_payload))
    except Exception as exc:  # pragma: no cover - defensive boundary
        return {
            "status": "blocked",
            "calculation_mode": "blocked",
            "verified_calculation": False,
            "input_provenance": "unavailable",
            "acquisition_mode": mode.value,
            "calculation_scope": scope.value,
            "ownership_cost_eur": None,
            "engine_result": None,
            "blocked_reasons": [f"engine_error: {type(exc).__name__}: {exc}"],
            "global_promotion": False,
        }

    ownership_cost = (Decimal(engine_result["finance"]["totals"]["economic_cost_cents"]) / Decimal(100))

    return {
        "status": "ready",
        "calculation_mode": "assumption_scenario",
        "verified_calculation": False,
        "input_provenance": "user_assumption",
        "acquisition_mode": mode.value,
        "calculation_scope": scope.value,
        "ownership_cost_eur": ownership_cost,
        "engine_result": engine_result,
        "blocked_reasons": [],
        "global_promotion": False,
    }
