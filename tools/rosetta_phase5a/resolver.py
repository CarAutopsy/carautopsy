"""Isolated Phase 5a universal vehicle identity resolver contracts.

This module is intentionally isolated from production catalogue, database and
publication paths. It implements only T1-T3 foundational contracts:

* T1 temporal applicability
* T2 assertion reconciliation
* T3 independent commercial / technical / financial status domains

It reuses the existing financial engine only through an explicit handoff; it
never converts an unresolved vehicle into a verified calculation.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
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


@dataclass(frozen=True)
class TemporalInterval:
    """Explicit temporal interval.

    Unknown bounds are never expanded to infinity. A missing bound can only make
    applicability ``possible`` or ``none``; it can never make it ``certain``.
    """

    domain: TemporalDomain
    start: date | None
    end: date | None
    start_status: str
    end_status: str
    precision: TemporalPrecision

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

    def classify(self, as_of: date) -> Applicability:
        if self.start_status == "known" and self.start is not None and as_of < self.start:
            return Applicability.NONE
        if self.end_status == "known" and self.end is not None and as_of > self.end:
            return Applicability.NONE
        if self.start_status == "unknown" or self.end_status == "unknown":
            return Applicability.POSSIBLE
        if self.precision != TemporalPrecision.DAY:
            return Applicability.POSSIBLE
        return Applicability.CERTAIN

    def commercially_available_on(self, as_of: date) -> Applicability:
        if self.domain != TemporalDomain.COMMERCIAL_OFFER:
            return Applicability.NONE
        return self.classify(as_of)


@dataclass(frozen=True)
class TolerancePolicy:
    version: str
    tolerance: Decimal
    unit: str | None = None


TOLERANCE_POLICIES: dict[str, TolerancePolicy] = {
    "exact-v1": TolerancePolicy("exact-v1", Decimal("0")),
}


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

    def policy(self) -> TolerancePolicy:
        return tolerance_policy(self.tolerance_policy)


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

    def selected(self, assertions: Mapping[str, Assertion]) -> list[Assertion]:
        return [assertions[item] for item in self.selected_assertion_ids if item in assertions]


def _pair_status(left: Assertion, right: Assertion) -> str:
    if left.field != right.field:
        return "not_comparable"
    if left.unit != right.unit:
        return "incompatible_units"
    if left.measurement_basis != right.measurement_basis:
        return "semantic_mismatch"
    left_value = left.normalized_value()
    right_value = right.normalized_value()
    if left_value == right_value:
        return "identical"
    if isinstance(left_value, Decimal) and isinstance(right_value, Decimal):
        policy = tolerance_policy(left.tolerance_policy)
        other = tolerance_policy(right.tolerance_policy)
        effective_tolerance = min(policy.tolerance, other.tolerance)
        if abs(left_value - right_value) <= effective_tolerance:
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
    if canonical.policy_version not in TOLERANCE_POLICIES:
        return False, ["unknown_tolerance_policy"]
    if not canonical.reviewer:
        return False, ["missing_reviewer"]
    if not canonical.selected_assertion_ids:
        return False, ["empty_selection"]
    if any(item not in by_id for item in canonical.selected_assertion_ids):
        return False, ["unknown_selected_assertion"]
    selected_ids = set(canonical.selected_assertion_ids)
    if any(item.subject_id != canonical.subject_id for item in assertions):
        pass
    selected_subjects = {by_id[item].subject_id for item in selected_ids}
    if selected_subjects != {canonical.subject_id}:
        return False, ["subject_mismatch"]
    selected_fields = {by_id[item].field for item in selected_ids}
    if selected_fields != {canonical.field}:
        return False, ["field_mismatch"]
    # New contradictory or semantically incompatible evidence invalidates an
    # earlier canonical selection. Selection is never inferred from source rank,
    # confidence, recency or record id.
    for pair in contradictory_pairs + semantic_pairs:
        if pair.left_id not in selected_ids or pair.right_id not in selected_ids:
            return False, ["new_contradictory_evidence"]
    return True, []


def reconcile_assertions(
    assertions: Iterable[Assertion],
    canonical: CanonicalSelection | None = None,
) -> dict[str, Any]:
    items = list(assertions)
    by_id = {item.assertion_id: item for item in items}
    pairs: list[PairComparison] = []
    contradictory_pairs: list[PairComparison] = []
    semantic_pairs: list[PairComparison] = []
    within_tolerance_pairs: list[PairComparison] = []
    identical_pairs: list[PairComparison] = []

    for index, left in enumerate(items):
        for right in items[index + 1:]:
            status = _pair_status(left, right)
            pair = PairComparison(left.assertion_id, right.assertion_id, left.field, status)
            pairs.append(pair)
            if status == "contradictory":
                contradictory_pairs.append(pair)
            elif status in {"semantic_mismatch", "incompatible_units"}:
                semantic_pairs.append(pair)
            elif status == "within_tolerance":
                within_tolerance_pairs.append(pair)
            elif status == "identical":
                identical_pairs.append(pair)

    canonical_valid, canonical_reasons = _canonical_valid(
        canonical, items, contradictory_pairs, semantic_pairs
    )

    if contradictory_pairs:
        status = "contradictory"
    elif semantic_pairs:
        status = "semantic_mismatch"
    elif within_tolerance_pairs:
        if canonical is not None and canonical_valid:
            status = "resolved_by_canonical"
        else:
            status = "unresolved_within_tolerance"
    elif items and all(
        _pair_status(items[0], item) == "identical" for item in items[1:]
    ):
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
        "canonical_valid": canonical_valid,
        "canonical_reasons": canonical_reasons,
        "canonical_selection": canonical.selection_id if canonical is not None else None,
    }


class CommercialVisibility(str, Enum):
    VISIBLE = "visible"
    RESTRICTED = "restricted"
    HIDDEN = "hidden"


class TechnicalIdentityConfidence(str, Enum):
    VERIFIED = "verified"
    PROBABLE = "probable"
    UNRESOLVED = "unresolved"
    UNKNOWN = "unknown"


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


@dataclass(frozen=True)
class VehicleStatus:
    subject_id: str
    commercial_visibility: CommercialVisibility
    technical_identity_confidence: TechnicalIdentityConfidence
    acquisition_mode: AcquisitionMode
    calculation_scope: CalculationScope
    required_inputs_present: frozenset[str] = field(default_factory=frozenset)
    required_inputs_missing: frozenset[str] = field(default_factory=frozenset)
    optional_inputs_missing: frozenset[str] = field(default_factory=frozenset)
    rights_ok: bool = True
    verified_inputs: bool = False
    user_assumptions_available: bool = False

    @property
    def financial_calculation_mode(self) -> str:
        if (self.technical_identity_confidence == TechnicalIdentityConfidence.VERIFIED
                and self.rights_ok and not self.required_inputs_missing and self.verified_inputs):
            return "verified"
        if (self.rights_ok and not self.required_inputs_missing
                and self.user_assumptions_available):
            return "assumption"
        return "blocked"

    @property
    def financial_readiness(self) -> FinancialReadiness:
        if not self.rights_ok:
            return FinancialReadiness.BLOCKED_RIGHTS
        if self.required_inputs_missing:
            return FinancialReadiness.BLOCKED_MISSING_REQUIRED_INPUT
        if self.financial_calculation_mode == "blocked":
            if self.technical_identity_confidence != TechnicalIdentityConfidence.VERIFIED:
                return FinancialReadiness.BLOCKED_UNRESOLVED_IDENTITY
            return FinancialReadiness.BLOCKED_UNSUPPORTED_MODE
        return FinancialReadiness.READY

    def can_calculate_verified(self) -> bool:
        return self.financial_calculation_mode == "verified"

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
    """Explicit handoff to the existing engine.

    An unresolved vehicle is never silently upgraded to a verified calculation.
    Assumption scenarios are labelled as user assumptions and keep their own
    provenance.
    """
    mode = acquisition_mode or status.acquisition_mode
    scope = calculation_scope or status.calculation_scope
    blocked_reasons: list[str] = []
    if not status.rights_ok:
        blocked_reasons.append("rights")
    if status.required_inputs_missing:
        blocked_reasons.append("missing_required_inputs: " + ", ".join(sorted(status.required_inputs_missing)))
    if scenario_payload is None:
        blocked_reasons.append("missing_scenario_payload")

    is_assumption = bool(assumption or status.financial_calculation_mode != "verified")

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
        }

    ownership_cost = (Decimal(engine_result["finance"]["totals"]["economic_cost_cents"]) / Decimal(100))

    return {
        "status": "ready",
        "calculation_mode": "assumption_scenario" if is_assumption else "verified_calculation",
        "verified_calculation": not is_assumption,
        "input_provenance": "user_assumption" if is_assumption else "verified_catalogue",
        "acquisition_mode": mode.value,
        "calculation_scope": scope.value,
        "ownership_cost_eur": ownership_cost,
        "engine_result": engine_result,
        "blocked_reasons": [],
    }
