"""Isolated Phase 5a universal vehicle identity resolver contracts.

This module is intentionally isolated from production catalogue, database and
publication paths. It implements T1-T3 foundational contracts plus the
corrective requirements R-A to R-D. It never performs production promotion.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from enum import Enum
from pathlib import Path
from types import MappingProxyType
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


class EndpointState(str, Enum):
    """State of one interval endpoint.

    CLOSED is a definite boundary. OPEN_CONFIRMED means the interval is
    confirmed to continue with no known boundary. UNKNOWN means the boundary
    is simply not known. These are endpoint facts, not applicability results.
    """

    CLOSED = "closed"
    OPEN_CONFIRMED = "open_confirmed"
    UNKNOWN = "unknown"


class TemporalState(str, Enum):
    CLOSED = "closed"
    OPEN_CONFIRMED = "open_confirmed"
    UNKNOWN = "unknown"


class Applicability(str, Enum):
    CERTAIN = "certain"
    POSSIBLE = "possible"
    NONE = "none"


class TemporalOverlap(str, Enum):
    CERTAIN = "certain"
    POSSIBLE = "possible"
    NONE = "none"
    UNKNOWN = "unknown"


FRESHNESS_POLICIES: Mapping[str, timedelta] = MappingProxyType({
    "freshness-v1": timedelta(days=365),
})

_ENDPOINT_ALIASES: Mapping[str, EndpointState] = MappingProxyType({
    "known": EndpointState.CLOSED,
    "closed": EndpointState.CLOSED,
    "open": EndpointState.OPEN_CONFIRMED,
    "open_confirmed": EndpointState.OPEN_CONFIRMED,
    "unknown": EndpointState.UNKNOWN,
})


def _is_date(value: Any) -> bool:
    return type(value) is date


def _require_date(value: Any, label: str) -> date:
    if not _is_date(value):
        raise ValueError(f"{label} must be a date")
    return value


def _endpoint_state(value: EndpointState | str) -> EndpointState:
    if isinstance(value, EndpointState):
        return value
    try:
        return _ENDPOINT_ALIASES[str(value)]
    except (KeyError, TypeError) as exc:
        raise ValueError("endpoint state must be closed, open_confirmed or unknown") from exc


@dataclass(frozen=True)
class EvaluationContext:
    """Trusted evaluation inputs.

    effective_date is the date applicability is requested for. knowledge_as_of
    is the trusted date at which evidence is judged (the replay cutoff for a
    historical replay). In live mode knowledge_as_of must be the server-trusted
    current date; callers cannot invent a different one.
    """

    effective_date: date
    knowledge_as_of: date
    assessment_mode: str = "live"
    trusted_today: date | None = None

    def __post_init__(self) -> None:
        _require_date(self.effective_date, "effective_date")
        _require_date(self.knowledge_as_of, "knowledge_as_of")
        if self.assessment_mode not in {"live", "historical_replay"}:
            raise ValueError("assessment_mode must be 'live' or 'historical_replay'")
        if self.trusted_today is None:
            raise ValueError("a trusted evaluation date is required in every assessment mode")
        _require_date(self.trusted_today, "trusted_today")
        if self.knowledge_as_of > self.trusted_today:
            raise ValueError("knowledge_as_of cannot be after the trusted evaluation date")
        if (self.assessment_mode == "live"
                and self.knowledge_as_of != self.trusted_today):
            raise ValueError("knowledge_as_of must equal the trusted current date in live mode")
        if (self.assessment_mode == "historical_replay"
                and self.knowledge_as_of == self.trusted_today):
            raise ValueError("historical_replay requires a cutoff before the trusted current date")


@dataclass(frozen=True)
class TemporalInterval:
    """Explicit temporal interval with independent endpoint states.

    Unknown endpoints are never expanded to infinity. Endpoint precision and
    uncertainty are explicit; historical replay is separated from live
    assessment; freshness is bound to observed_at, the trusted evaluation date
    and a pinned policy.
    """

    domain: TemporalDomain
    start: date | None
    end: date | None
    start_status: EndpointState | str
    end_status: EndpointState | str
    precision: TemporalPrecision
    start_precision: TemporalPrecision | None = None
    end_precision: TemporalPrecision | None = None
    start_uncertainty_days: int = 0
    end_uncertainty_days: int = 0
    observed_at: date | None = None
    freshness_policy_version: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "start_status", _endpoint_state(self.start_status))
        object.__setattr__(self, "end_status", _endpoint_state(self.end_status))
        for label in ("start_uncertainty_days", "end_uncertainty_days"):
            value = getattr(self, label)
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise ValueError(f"{label} must be a non-negative integer")
        if self.start_status is EndpointState.OPEN_CONFIRMED:
            raise ValueError("open start boundary is unsupported")
        if self.start_status is EndpointState.CLOSED:
            _require_date(self.start, "start")
        elif self.start is not None:
            raise ValueError("a non-closed start endpoint cannot carry a date")
        if self.end_status is EndpointState.CLOSED:
            _require_date(self.end, "end")
        elif self.end is not None:
            raise ValueError("a non-closed end endpoint cannot carry a date")
        if (self.start_status is EndpointState.CLOSED
                and self.end_status is EndpointState.CLOSED
                and self.start is not None and self.end is not None
                and self.start > self.end):
            raise ValueError("start cannot be after end")
        if self.observed_at is not None:
            _require_date(self.observed_at, "observed_at")
        if self.freshness_policy_version is not None:
            if self.freshness_policy_version not in FRESHNESS_POLICIES:
                raise ValueError("unknown freshness policy version")
        if self.start_precision is None:
            object.__setattr__(self, "start_precision", self.precision)
        if self.end_precision is None:
            object.__setattr__(self, "end_precision", self.precision)

    @property
    def state(self) -> TemporalState:
        states = (self.start_status, self.end_status)
        if EndpointState.UNKNOWN in states:
            return TemporalState.UNKNOWN
        if EndpointState.OPEN_CONFIRMED in states:
            return TemporalState.OPEN_CONFIRMED
        return TemporalState.CLOSED

    def _lower_bound(self) -> date | None:
        if self.start_status is not EndpointState.CLOSED or self.start is None:
            return None
        precision = self.start_precision or self.precision
        if precision is TemporalPrecision.MONTH:
            return self.start.replace(day=1)
        if precision is TemporalPrecision.YEAR:
            return date(self.start.year, 1, 1)
        return self.start - timedelta(days=self.start_uncertainty_days)

    def _upper_bound(self) -> date | None:
        if self.end_status is not EndpointState.CLOSED or self.end is None:
            return None
        precision = self.end_precision or self.precision
        if precision is TemporalPrecision.MONTH:
            if self.end.month == 12:
                return date(self.end.year, 12, 31)
            return date(self.end.year, self.end.month + 1, 1) - timedelta(days=1)
        if precision is TemporalPrecision.YEAR:
            return date(self.end.year, 12, 31)
        return self.end + timedelta(days=self.end_uncertainty_days)

    def _certain_start(self) -> date | None:
        if self.start_status is not EndpointState.CLOSED or self.start is None:
            return None
        if (self.start_precision or self.precision) is not TemporalPrecision.DAY:
            return None
        if self.start_uncertainty_days:
            return None
        return self.start

    def _certain_end(self) -> date | None:
        if self.end_status is not EndpointState.CLOSED or self.end is None:
            return None
        if (self.end_precision or self.precision) is not TemporalPrecision.DAY:
            return None
        if self.end_uncertainty_days:
            return None
        return self.end

    def classify(self, as_of: date) -> Applicability:
        _require_date(as_of, "as_of")
        lower = self._lower_bound()
        upper = self._upper_bound()
        if lower is not None and as_of < lower:
            return Applicability.NONE
        if upper is not None and as_of > upper:
            return Applicability.NONE

        if self.start_status is EndpointState.UNKNOWN or self.end_status is EndpointState.UNKNOWN:
            return Applicability.POSSIBLE
        if self.start_status is EndpointState.OPEN_CONFIRMED or self.end_status is EndpointState.OPEN_CONFIRMED:
            # An open-confirmed endpoint is certain only through an exact,
            # certain lower bound and the observation that confirmed it. A
            # coarse start cannot supply an exact boundary, and an entirely
            # open start is rejected at construction.
            if self.start_status is not EndpointState.CLOSED:
                return Applicability.POSSIBLE
            if (self.start_precision or self.precision) is not TemporalPrecision.DAY:
                return Applicability.POSSIBLE
            if self.start_uncertainty_days:
                return Applicability.POSSIBLE
            if (self.observed_at is not None
                    and as_of <= self.observed_at
                    and lower is not None
                    and as_of >= lower):
                return Applicability.CERTAIN
            return Applicability.POSSIBLE
        if (self.start_precision or self.precision) is not TemporalPrecision.DAY:
            return Applicability.POSSIBLE
        if (self.end_precision or self.precision) is not TemporalPrecision.DAY:
            return Applicability.POSSIBLE
        if self.start_uncertainty_days or self.end_uncertainty_days:
            return Applicability.POSSIBLE
        return Applicability.CERTAIN

    def commercially_available_on(self, as_of: date) -> Applicability:
        if self.domain is not TemporalDomain.COMMERCIAL_OFFER:
            return Applicability.NONE
        return self.classify(as_of)

    def is_fresh(self, context: EvaluationContext) -> bool:
        """Freshness from observed_at, trusted evaluation date and pinned policy.

        Historical replay uses its knowledge cutoff exactly like live
        assessment uses the trusted current date. There is no replay exemption,
        no default policy and no "no end means fresh" shortcut.
        """
        if not isinstance(context, EvaluationContext):
            raise TypeError("context must be an EvaluationContext")
        if self.observed_at is None:
            return False
        if self.freshness_policy_version is None:
            return False
        delta = FRESHNESS_POLICIES.get(self.freshness_policy_version)
        if delta is None:
            return False
        if self.observed_at > context.knowledge_as_of:
            return False
        if self.observed_at > context.trusted_today:
            return False
        return (context.knowledge_as_of - self.observed_at) <= delta


def temporal_overlap(
    left: TemporalInterval | None,
    right: TemporalInterval | None,
) -> TemporalOverlap:
    """Domain-aware overlap. Missing evidence is UNKNOWN, never agreement."""
    if not isinstance(left, TemporalInterval) or not isinstance(right, TemporalInterval):
        return TemporalOverlap.UNKNOWN
    if left.domain is not right.domain:
        return TemporalOverlap.NONE
    left_start, left_end = left._lower_bound(), left._upper_bound()
    right_start, right_end = right._lower_bound(), right._upper_bound()
    # A definite exclusion only when both relevant bounds are known.
    if left_end is not None and right_start is not None and left_end < right_start:
        return TemporalOverlap.NONE
    if right_end is not None and left_start is not None and right_end < left_start:
        return TemporalOverlap.NONE
    certain_left = left._certain_start(), left._certain_end()
    certain_right = right._certain_start(), right._certain_end()
    if None not in (*certain_left, *certain_right):
        if max(certain_left[0], certain_right[0]) <= min(certain_left[1], certain_right[1]):
            return TemporalOverlap.CERTAIN
    return TemporalOverlap.POSSIBLE


def _temporal_overlap(
    left: TemporalInterval | None,
    right: TemporalInterval | None,
) -> TemporalOverlap:
    return temporal_overlap(left, right)


@dataclass(frozen=True)
class TolerancePolicy:
    version: str
    tolerance: Decimal
    unit: str | None = None
    field: str | None = None
    semantic_type: str | None = None
    rationale: str = ""

    def __post_init__(self) -> None:
        if not str(self.version).strip():
            raise ValueError("tolerance policy version is required")
        if isinstance(self.tolerance, bool) or not isinstance(self.tolerance, Decimal):
            raise ValueError("tolerance must be a Decimal")
        if not self.tolerance.is_finite() or self.tolerance < 0:
            raise ValueError("tolerance must be finite and non-negative")


# Pinned, field-specific tolerance policies. Statutory dimensions are exact.
_FIELD_POLICIES = MappingProxyType({
    "continuous_power_kw": TolerancePolicy(
        "continuous_power_kw-exact-v1", Decimal("0"), "kW", "continuous_power_kw", "numeric",
        "statutory power is exact"),
    "own_weight_kg": TolerancePolicy(
        "own_weight_kg-exact-v1", Decimal("0"), "kg", "own_weight_kg", "numeric",
        "statutory own weight is exact"),
    "maximum_mass_kg": TolerancePolicy(
        "maximum_mass_kg-exact-v1", Decimal("0"), "kg", "maximum_mass_kg", "numeric",
        "statutory maximum mass is exact"),
    "battery_capacity_kwh": TolerancePolicy(
        "battery_capacity_kwh-exact-v1", Decimal("0"), "kWh", "battery_capacity_kwh", "numeric",
        "capacity is exact for the declared measurement"),
    "range_km": TolerancePolicy(
        "range_km-v1", Decimal("5"), "km", "range_km", "numeric",
        "reviewed range measurement tolerance"),
})
FIELD_TOLERANCE_POLICIES: Mapping[str, TolerancePolicy] = _FIELD_POLICIES
TOLERANCE_POLICIES: Mapping[str, TolerancePolicy] = MappingProxyType({
    **{policy.version: policy for policy in _FIELD_POLICIES.values()},
    "exact-v1": TolerancePolicy("exact-v1", Decimal("0"), semantic_type="exact",
                                rationale="no tolerance beyond exact equality"),
})

NUMERIC_FIELDS = frozenset({
    *_FIELD_POLICIES,
    "gross_price_eur",
    "consumption_kwh_100km",
    "annual_km",
    "years",
})


def tolerance_for_field(field_name: str, unit: str | None = None) -> TolerancePolicy:
    policy = FIELD_TOLERANCE_POLICIES.get(field_name)
    if policy is None:
        return TolerancePolicy("exact-v1", Decimal("0"), unit=unit, field=field_name,
                               semantic_type="exact", rationale="unknown field is exact")
    if policy.unit is not None and unit is not None and policy.unit != unit:
        # Never lend a field's tolerance to a different unit.
        return TolerancePolicy(f"{field_name}-unit-mismatch-exact-v1", Decimal("0"),
                               unit=unit, field=field_name, semantic_type="exact",
                               rationale="unit does not match the pinned field policy")
    return policy


def tolerance_policy(version: str) -> TolerancePolicy:
    try:
        return TOLERANCE_POLICIES[version]
    except KeyError as exc:
        raise ValueError(f"unknown tolerance policy version: {version}") from exc


def policy_digest(policy: TolerancePolicy) -> str:
    material = "|".join((
        policy.version, str(policy.tolerance), str(policy.unit), str(policy.field),
        str(policy.semantic_type), policy.rationale,
    ))
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def _is_explicit(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip()) and value.strip().lower() != "unknown"


def _normalize_external_value(value: Any, field_name: str) -> Any:
    if value is None or isinstance(value, bool):
        raise ValueError("value must not be null or boolean")
    if isinstance(value, (int, float, Decimal)):
        if isinstance(value, float) and not math.isfinite(value):
            raise ValueError("value must be finite")
        number = Decimal(str(value))
        if not number.is_finite():
            raise ValueError("value must be finite")
        return number
    if isinstance(value, str):
        if field_name in NUMERIC_FIELDS:
            try:
                number = Decimal(value)
            except (InvalidOperation, ValueError) as exc:
                raise ValueError("numeric field requires a numeric value") from exc
            if not number.is_finite():
                raise ValueError("value must be finite")
            return number
        return value.strip()
    raise ValueError("unsupported value type")


@dataclass(frozen=True)
class ResolutionScope:
    """The one exact resolution scope for a reconciliation."""

    subject_id: str
    field: str
    technical_identity: str
    revision: str
    market: str
    equipment: str
    context: EvaluationContext
    temporal_domain: TemporalDomain = TemporalDomain.TECHNICAL_APPLICABILITY

    def __post_init__(self) -> None:
        for label in ("subject_id", "field", "technical_identity", "revision", "market", "equipment"):
            if not _is_explicit(getattr(self, label)):
                raise ValueError(f"{label} is required for an exact resolution scope")
        if not isinstance(self.context, EvaluationContext):
            raise ValueError("context must be an EvaluationContext")
        if not isinstance(self.temporal_domain, TemporalDomain):
            raise ValueError("temporal_domain must be a TemporalDomain")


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
    evidence_review_status: str = "unreviewed"
    permitted_use: str = "none"
    rights_label: str = "public"
    depends_on: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.value is None:
            raise ValueError("assertion value must not be null")
        if isinstance(self.value, bool):
            raise ValueError("assertion value must not be boolean")
        if isinstance(self.value, (Mapping, list, tuple, set, frozenset)):
            raise ValueError("assertion value must be a scalar")
        if isinstance(self.value, (int, float)):
            if not math.isfinite(self.value):
                raise ValueError("assertion value must be finite")
        if isinstance(self.value, Decimal):
            if not self.value.is_finite():
                raise ValueError("assertion value must be finite")
        if isinstance(self.value, str):
            if self.field in NUMERIC_FIELDS:
                try:
                    parsed = Decimal(self.value)
                except (InvalidOperation, ValueError) as exc:
                    raise ValueError("numeric field requires a numeric value") from exc
                if not parsed.is_finite():
                    raise ValueError("assertion value must be finite")
            elif self.value.strip() == "":
                raise ValueError("assertion value must not be blank")
        if not _is_explicit(self.assertion_id):
            raise ValueError("assertion_id is required")
        if not _is_explicit(self.subject_id):
            raise ValueError("subject_id is required")
        if not _is_explicit(self.field):
            raise ValueError("field is required")
        if self.unit is not None and not isinstance(self.unit, str):
            raise ValueError("unit must be a string")
        for label in ("technical_identity", "revision", "market", "equipment",
                      "measurement_basis"):
            value = getattr(self, label)
            if value is not None and not isinstance(value, str):
                raise ValueError(f"{label} must be a string")
        if self.temporal is not None and not isinstance(self.temporal, TemporalInterval):
            raise ValueError("temporal must be a TemporalInterval")

    def normalized_value(self) -> Any:
        return _normalize_external_value(self.value, self.field)

    def pinned_policy(self) -> TolerancePolicy:
        return tolerance_for_field(self.field, self.unit)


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
    rationale: str = ""
    policy_digest: str = ""

    def __post_init__(self) -> None:
        object.__setattr__(self, "selected_assertion_ids", tuple(self.selected_assertion_ids))
        # Supporting evidence must be cited explicitly. It is never inferred
        # from selected assertion ids, so the validation guard is reachable.
        object.__setattr__(self, "supporting_evidence_ids", tuple(self.supporting_evidence_ids))


def _scope_reasons(assertion: Assertion, scope: ResolutionScope | None) -> list[str]:
    if scope is None:
        return ["resolution_scope_required"]
    reasons: list[str] = []
    expected = {
        "subject_id": scope.subject_id,
        "field": scope.field,
        "technical_identity": scope.technical_identity,
        "revision": scope.revision,
        "market": scope.market,
        "equipment": scope.equipment,
    }
    for label, wanted in expected.items():
        actual = getattr(assertion, label)
        if not _is_explicit(actual):
            reasons.append(f"{label}_missing")
        elif actual != wanted:
            reasons.append(f"{label}_mismatch")
    if not _is_explicit(assertion.measurement_basis):
        reasons.append("measurement_basis_missing")
    if not _is_explicit(assertion.unit):
        reasons.append("unit_missing")
    if assertion.evidence_review_status not in {"reviewed", "approved", "verified"}:
        reasons.append("evidence_not_reviewed")
    if assertion.permitted_use not in {"calculation", "all"}:
        reasons.append("permitted_use_not_calculation")
    if assertion.temporal is None:
        reasons.append("temporal_missing")
    else:
        if assertion.temporal.domain is not scope.temporal_domain:
            reasons.append("temporal_domain_mismatch")
        applicability = assertion.temporal.classify(scope.context.effective_date)
        if applicability is Applicability.NONE:
            reasons.append("temporal_not_applicable")
        elif applicability is Applicability.POSSIBLE:
            reasons.append("temporal_possible_not_certain")
        if not assertion.temporal.is_fresh(scope.context):
            reasons.append("temporal_not_fresh")
    pinned = assertion.pinned_policy()
    if assertion.tolerance_policy != pinned.version:
        reasons.append("tolerance_policy_not_pinned")
    return reasons


def _allowed_uses(permitted_use: str) -> tuple[str, ...]:
    if permitted_use == "calculation":
        return ("calculation",)
    if permitted_use == "all":
        return ("calculation", "all")
    return ()


def _pair_status(left: Assertion, right: Assertion) -> str:
    # Scope must be explicit on both sides; two missing values are not "equal".
    if left.field != right.field:
        return "not_applicable"
    if left.subject_id != right.subject_id:
        return "not_applicable"
    if not _is_explicit(left.technical_identity) or not _is_explicit(right.technical_identity):
        return "not_applicable"
    if left.technical_identity != right.technical_identity:
        return "not_applicable"
    if not _is_explicit(left.revision) or not _is_explicit(right.revision):
        return "not_applicable"
    if left.revision != right.revision:
        return "not_applicable"
    if not _is_explicit(left.market) or not _is_explicit(right.market):
        return "not_applicable"
    if left.market != right.market:
        return "not_applicable"
    if not _is_explicit(left.equipment) or not _is_explicit(right.equipment):
        return "not_applicable"
    if left.equipment != right.equipment:
        return "not_applicable"
    if not _is_explicit(left.measurement_basis) or not _is_explicit(right.measurement_basis):
        return "not_applicable"
    if left.measurement_basis != right.measurement_basis:
        return "semantic_mismatch"
    if not _is_explicit(left.unit) or not _is_explicit(right.unit):
        return "not_applicable"
    if left.unit != right.unit:
        return "incompatible_units"
    eligible_review = {"reviewed", "approved", "verified"}
    if (left.evidence_review_status not in eligible_review
            or right.evidence_review_status not in eligible_review):
        return "not_applicable"
    # Eligible review tiers do not partition a physical metric: reviewed and
    # approved assertions from the same exact scope must be compared.
    left_uses = {"calculation", "all"} & set(_allowed_uses(left.permitted_use))
    right_uses = {"calculation", "all"} & set(_allowed_uses(right.permitted_use))
    if not left_uses or not right_uses or not (left_uses & right_uses):
        return "not_applicable"

    overlap = _temporal_overlap(left.temporal, right.temporal)
    if overlap is TemporalOverlap.UNKNOWN:
        return "temporal_unknown"
    if overlap is TemporalOverlap.NONE:
        return "not_applicable"
    if overlap is TemporalOverlap.POSSIBLE:
        return "possible_overlap"

    left_value = left.normalized_value()
    right_value = right.normalized_value()
    if type(left_value) is not type(right_value):
        return "semantic_mismatch"
    if left_value == right_value:
        return "identical"
    left_policy = left.pinned_policy()
    right_policy = right.pinned_policy()
    if left_policy.version != right_policy.version:
        return "incompatible_tolerance_policy"
    if left.tolerance_policy != left_policy.version or right.tolerance_policy != right_policy.version:
        return "incompatible_tolerance_policy"
    if isinstance(left_value, Decimal) and isinstance(right_value, Decimal):
        if abs(left_value - right_value) <= left_policy.tolerance:
            return "within_tolerance"
        return "contradictory"
    return "contradictory"


def _validate_canonical(
    canonical: CanonicalSelection | None,
    eligible: list[Assertion],
    contradictory_pairs: list[PairComparison],
    semantic_pairs: list[PairComparison],
    scope: ResolutionScope,
    unresolved_pairs: tuple[PairComparison, ...] = (),
) -> tuple[bool, list[str], tuple[str, ...]]:
    if canonical is None:
        return False, ["no_canonical_selection"], ()
    reasons: list[str] = []
    if not _is_explicit(canonical.selection_id):
        reasons.append("missing_selection_id")
    if canonical.subject_id != scope.subject_id:
        reasons.append("subject_mismatch")
    if canonical.field != scope.field:
        reasons.append("field_mismatch")
    if not _is_explicit(canonical.reviewer):
        reasons.append("missing_reviewer")
    if not _is_explicit(canonical.rationale):
        reasons.append("missing_rationale")
    if not _is_date(canonical.reviewed_at):
        reasons.append("invalid_reviewed_at")
    elif canonical.reviewed_at > scope.context.knowledge_as_of:
        reasons.append("review_after_knowledge_cutoff")
    selected_ids = tuple(canonical.selected_assertion_ids)
    if not selected_ids:
        reasons.append("empty_selection")
    if len(set(selected_ids)) != len(selected_ids):
        reasons.append("duplicate_selected_assertion")

    by_id = {item.assertion_id: item for item in eligible}
    unknown = [item for item in selected_ids if item not in by_id]
    if unknown:
        reasons.append("ineligible_selected_assertion: " + ", ".join(sorted(unknown)))
    selected = [by_id[item] for item in selected_ids if item in by_id]
    if selected:
        if any(item.subject_id != canonical.subject_id for item in selected):
            reasons.append("selected_subject_mismatch")
        if any(item.field != canonical.field for item in selected):
            reasons.append("selected_field_mismatch")
        values = {item.normalized_value() for item in selected}
        if len(values) != 1:
            reasons.append("non_unique_selected_value")
        policy = tolerance_for_field(canonical.field, selected[0].unit)
        if canonical.policy_version != policy.version:
            reasons.append("wrong_tolerance_policy")
        if (not canonical.policy_digest
                or canonical.policy_digest != policy_digest(policy)):
            reasons.append("wrong_tolerance_policy_digest")
        if any(item.tolerance_policy != policy.version for item in selected):
            reasons.append("selected_assertion_policy_mismatch")
        if len(values) == 1 and canonical.selected_value is not None:
            try:
                normalized = _normalize_external_value(canonical.selected_value, canonical.field)
            except ValueError:
                reasons.append("invalid_selected_value")
            else:
                if normalized != next(iter(values)):
                    reasons.append("selected_value_mismatch")

    valid_evidence = {item.assertion_id for item in eligible}
    valid_evidence.update(item.source_id for item in eligible if _is_explicit(item.source_id))
    support = tuple(canonical.supporting_evidence_ids)
    if not support:
        reasons.append("missing_supporting_evidence")
    if len(set(support)) != len(support):
        reasons.append("duplicate_supporting_evidence")
    unsupported = [item for item in support if item not in valid_evidence]
    if unsupported:
        reasons.append("unsupported_evidence: " + ", ".join(sorted(unsupported)))
    if not set(selected_ids).issubset(set(support)):
        reasons.append("selected_assertion_not_in_support")
    if contradictory_pairs or semantic_pairs:
        reasons.append("new_contradictory_evidence")
    if unresolved_pairs:
        reasons.append("unresolved_comparability_blocks_canonical")
    if reasons:
        return False, reasons, ()
    return True, [], support


def reconcile_assertions(
    assertions: Iterable[Assertion],
    canonical: CanonicalSelection | None = None,
    *,
    scope: ResolutionScope | None = None,
) -> dict[str, Any]:
    items = sorted(list(assertions), key=lambda item: item.assertion_id)
    by_id: dict[str, Assertion] = {}
    for item in items:
        if not isinstance(item, Assertion):
            raise ValueError("assertions must be Assertion instances")
        if item.assertion_id in by_id:
            raise ValueError("duplicate assertion_id")
        by_id[item.assertion_id] = item

    if scope is None:
        return {
            "status": "not_comparable",
            "reason": "resolution_scope_required",
            "eligible_assertion_ids": [],
            "ineligible_assertions": [
                {"assertion_id": item.assertion_id, "reasons": ["resolution_scope_required"]}
                for item in items
            ],
            "pairwise": [],
            "contradictory_pairs": [],
            "semantic_mismatch_pairs": [],
            "within_tolerance_pairs": [],
            "identical_pairs": [],
            "possible_overlap_pairs": [],
            "not_applicable_pairs": [],
            "canonical_valid": False,
            "canonical_reasons": ["resolution_scope_required"],
            "canonical_selection": canonical.selection_id if canonical is not None else None,
            "canonical_value": None,
            "resolved_value": None,
            "supporting_evidence_ids": (),
            "policy_version": None,
            "policy_digest": None,
        }

    eligible: list[Assertion] = []
    ineligible: list[dict[str, Any]] = []
    for item in items:
        reasons = _scope_reasons(item, scope)
        if reasons:
            ineligible.append({"assertion_id": item.assertion_id, "reasons": reasons})
        else:
            eligible.append(item)

    pairs: list[PairComparison] = []
    contradictory_pairs: list[PairComparison] = []
    semantic_pairs: list[PairComparison] = []
    within_tolerance_pairs: list[PairComparison] = []
    identical_pairs: list[PairComparison] = []
    possible_overlap_pairs: list[PairComparison] = []
    not_applicable_pairs: list[PairComparison] = []

    for index, left in enumerate(eligible):
        for right in eligible[index + 1:]:
            status = _pair_status(left, right)
            pair = PairComparison(left.assertion_id, right.assertion_id, left.field, status)
            pairs.append(pair)
            if status == "contradictory":
                contradictory_pairs.append(pair)
            elif status == "semantic_mismatch":
                semantic_pairs.append(pair)
            elif status == "within_tolerance":
                within_tolerance_pairs.append(pair)
            elif status == "identical":
                identical_pairs.append(pair)
            elif status == "possible_overlap":
                possible_overlap_pairs.append(pair)
            elif status == "not_applicable":
                not_applicable_pairs.append(pair)
            else:
                semantic_pairs.append(pair)

    unresolved_pairs = tuple(
        pair for pair in not_applicable_pairs + possible_overlap_pairs
        if pair.left_id in {item.assertion_id for item in eligible}
        and pair.right_id in {item.assertion_id for item in eligible}
    )
    canonical_valid, canonical_reasons, support = _validate_canonical(
        canonical, eligible, contradictory_pairs, semantic_pairs, scope, unresolved_pairs
    )

    if contradictory_pairs:
        status = "contradictory"
    elif semantic_pairs:
        status = "semantic_mismatch"
    elif possible_overlap_pairs:
        status = "temporal_uncertain"
    elif canonical is not None:
        status = "resolved_by_canonical" if canonical_valid else "canonical_invalidated"
    elif len(eligible) == 1:
        status = "single_assertion"
    elif within_tolerance_pairs:
        status = "unresolved_within_tolerance"
    elif eligible and len(identical_pairs) == len(eligible) * (len(eligible) - 1) // 2:
        status = "identical"
    elif eligible:
        status = "unresolved"
    else:
        status = "not_comparable"

    if (canonical is not None and not canonical_valid
            and (contradictory_pairs or semantic_pairs or unresolved_pairs)):
        status = "canonical_invalidated"

    resolved_value: Any = None
    supporting_evidence_ids: tuple[str, ...] = ()
    if status == "resolved_by_canonical" and canonical is not None:
        selected = [by_id[item] for item in canonical.selected_assertion_ids]
        resolved_value = selected[0].normalized_value()
        supporting_evidence_ids = support
    elif status == "identical" and eligible:
        resolved_value = eligible[0].normalized_value()
        supporting_evidence_ids = tuple(sorted(
            {item.assertion_id for item in eligible}
            | {item.source_id for item in eligible if _is_explicit(item.source_id)}
        ))

    policy = tolerance_for_field(scope.field, eligible[0].unit if eligible else None)
    return {
        "status": status,
        "eligible_assertion_ids": [item.assertion_id for item in eligible],
        "ineligible_assertions": ineligible,
        "pairwise": [pair.__dict__ for pair in pairs],
        "contradictory_pairs": [pair.__dict__ for pair in contradictory_pairs],
        "semantic_mismatch_pairs": [pair.__dict__ for pair in semantic_pairs],
        "within_tolerance_pairs": [pair.__dict__ for pair in within_tolerance_pairs],
        "identical_pairs": [pair.__dict__ for pair in identical_pairs],
        "possible_overlap_pairs": [pair.__dict__ for pair in possible_overlap_pairs],
        "not_applicable_pairs": [pair.__dict__ for pair in not_applicable_pairs],
        "canonical_valid": canonical_valid,
        "canonical_reasons": canonical_reasons,
        "canonical_selection": canonical.selection_id if canonical is not None else None,
        "canonical_value": resolved_value if status == "resolved_by_canonical" else None,
        "resolved_value": resolved_value,
        "supporting_evidence_ids": supporting_evidence_ids,
        "policy_version": policy.version,
        "policy_digest": policy_digest(policy),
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
    # T4 audit label only. It never authorizes a verified calculation.
    LEGACY_PRESUMED = "legacy_presumed"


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


# Mirrors the authoritative engine contract in apps/api/engine_service.py.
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

_SCENARIO_NUMERIC_LIMITS: Mapping[str, float] = MappingProxyType({
    "gross_price_eur": 1_000_000,
    "own_weight_kg": 3_500,
    "maximum_mass_kg": 3_500,
    "continuous_power_kw": 1_000,
    "consumption_kwh_100km": 100,
})
_MIN_ANNUAL_KM, _MAX_ANNUAL_KM = 1, 1_000_000
_MIN_YEARS, _MAX_YEARS = 1, 50


# Fixture-only compatibility offer. Legacy isolated tests supplied a
# commercial_visibility label directly; it is converted into a scoped offer
# record so the handoff still passes through one derived visibility path.
FIXTURE_OFFER_INTERVAL = TemporalInterval(
    domain=TemporalDomain.COMMERCIAL_OFFER,
    start=date(2026, 1, 1), end=date(2026, 12, 31),
    start_status=EndpointState.CLOSED, end_status=EndpointState.CLOSED,
    precision=TemporalPrecision.DAY,
    observed_at=date(2026, 1, 1),
    freshness_policy_version="freshness-v1",
)
FIXTURE_OFFER_AS_OF = date(2026, 6, 1)


@dataclass(frozen=True)
class VehicleStatus:
    subject_id: str
    commercial_visibility: CommercialVisibility
    technical_identity_confidence: TechnicalIdentityConfidence
    acquisition_mode: AcquisitionMode
    calculation_scope: CalculationScope
    optional_inputs_missing: frozenset[str] = field(default_factory=frozenset)
    rights_ok: bool = True
    user_assumptions_available: bool = False
    market: str = ""
    # T6/Mission D: visibility is always derived from scoped offers. A legacy
    # label is converted to one synthetic fixture offer so the pre-existing
    # isolated tests keep exercising the same behaviour.
    offer_evidence: tuple["OfferEvidence", ...] = ()

    def __post_init__(self) -> None:
        if not _is_explicit(self.subject_id):
            raise ValueError("subject_id is required")
        for offer in self.offer_evidence:
            if not isinstance(offer, OfferEvidence):
                raise ValueError("offer_evidence must contain OfferEvidence records")

    @property
    def visibility_source(self) -> str:
        return "scoped_offers" if self.offer_evidence else "no_offer_evidence"

    @property
    def effective_commercial_visibility(self) -> CommercialVisibility:
        if not self.offer_evidence:
            return CommercialVisibility.HIDDEN
        return derive_commercial_visibility(
            self.offer_evidence, subject_id=self.subject_id,
            market=self.market,
        )

    @property
    def financial_calculation_mode(self) -> str:
        if self.calculation_scope is CalculationScope.OPERATING_ONLY:
            return "blocked"
        if not self.rights_ok:
            return "blocked"
        if self.user_assumptions_available:
            return "assumption"
        return "blocked"

    @property
    def financial_readiness(self) -> FinancialReadiness:
        if not self.rights_ok:
            return FinancialReadiness.BLOCKED_RIGHTS
        if (self.technical_identity_confidence
                is TechnicalIdentityConfidence.LEGACY_PRESUMED):
            # T4: a legacy label is an audit disposition, never an authority.
            return FinancialReadiness.BLOCKED_UNRESOLVED_IDENTITY
        if self.calculation_scope is CalculationScope.OPERATING_ONLY:
            return FinancialReadiness.BLOCKED_UNSUPPORTED_MODE
        if self.user_assumptions_available:
            return FinancialReadiness.READY
        if self.technical_identity_confidence not in {
            TechnicalIdentityConfidence.VERIFIED_EXACT,
            TechnicalIdentityConfidence.USER_CONFIRMED_DOCUMENTED,
        }:
            return FinancialReadiness.BLOCKED_UNRESOLVED_IDENTITY
        return FinancialReadiness.BLOCKED_UNSUPPORTED_MODE

    def can_calculate_verified(self) -> bool:
        # Verified catalogue execution is disabled in this isolated prototype.
        return False

    def can_calculate_assumption(self) -> bool:
        return (self.financial_calculation_mode == "assumption"
                and self.calculation_scope is CalculationScope.FULL_OWNERSHIP)


@dataclass(frozen=True)
class ScenarioBinding:
    """Identity, acquisition mode and dates bound to one handoff."""

    subject_id: str
    acquisition_mode: AcquisitionMode
    registration_date: date
    ownership_start: date

    def __post_init__(self) -> None:
        if not _is_explicit(self.subject_id):
            raise ValueError("subject_id is required")
        if not isinstance(self.acquisition_mode, AcquisitionMode):
            raise ValueError("acquisition_mode must be an AcquisitionMode")
        _require_date(self.registration_date, "registration_date")
        _require_date(self.ownership_start, "ownership_start")
        if self.ownership_start < self.registration_date:
            raise ValueError("ownership_start cannot be before registration_date")
        if (self.acquisition_mode is AcquisitionMode.NEW
                and self.ownership_start != self.registration_date):
            raise ValueError("a new acquisition cannot carry a separate historical ownership date")


def _parse_iso_date(value: Any, label: str) -> date:
    if not isinstance(value, str):
        raise ValueError(f"{label} must be an ISO date string")
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f"{label} must be an ISO date string") from exc


def _scenario_number(payload: Mapping[str, Any], name: str) -> float:
    value = payload.get(name)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be numeric")
    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite")
    limit = _SCENARIO_NUMERIC_LIMITS[name]
    if not 0 < value <= limit:
        raise ValueError(f"{name} must be positive and within the engine contract")
    return value


def _scenario_integer(payload: Mapping[str, Any], name: str, low: int, high: int) -> int:
    value = payload.get(name)
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} must be a whole number")
    if not low <= value <= high:
        raise ValueError(f"{name} must be within the engine contract")
    return value


def _validate_scenario_payload(
    payload: Mapping[str, Any] | None,
    status: VehicleStatus,
    binding: ScenarioBinding,
) -> tuple[dict[str, Any] | None, list[str]]:
    if not isinstance(payload, Mapping):
        return None, ["missing_scenario_payload"]
    reasons: list[str] = []
    missing = sorted(ENGINE_REQUIRED_SCENARIO_INPUTS - set(payload))
    if missing:
        reasons.append("missing_scenario_inputs: " + ", ".join(missing))

    identity = payload.get("identity")
    if not isinstance(identity, Mapping) or not identity:
        reasons.append("invalid_scenario_identity")
    top_subject = payload.get("subject_id")
    identity_subject = identity.get("subject_id") if isinstance(identity, Mapping) else None
    for subject in (top_subject, identity_subject):
        if subject is None:
            continue
        if not _is_explicit(subject):
            reasons.append("scenario_subject_unbound")
        elif subject != status.subject_id or subject != binding.subject_id:
            reasons.append("scenario_subject_mismatch")
    if top_subject is None and identity_subject is None:
        reasons.append("scenario_subject_unbound")
    if (top_subject is not None and identity_subject is not None
            and top_subject != identity_subject):
        reasons.append("scenario_subject_conflict")

    country = payload.get("country")
    if country not in {"AT", "DE"}:
        reasons.append("unsupported_scenario_country")

    for name in _SCENARIO_NUMERIC_LIMITS:
        try:
            _scenario_number(payload, name)
        except ValueError as exc:
            reasons.append(str(exc))
    try:
        weight = _scenario_number(payload, "own_weight_kg")
        mass = _scenario_number(payload, "maximum_mass_kg")
        if weight > mass:
            reasons.append("own_weight_exceeds_maximum_mass")
    except ValueError:
        pass
    try:
        _scenario_integer(payload, "annual_km", _MIN_ANNUAL_KM, _MAX_ANNUAL_KM)
    except ValueError as exc:
        reasons.append(str(exc))
    try:
        _scenario_integer(payload, "years", _MIN_YEARS, _MAX_YEARS)
    except ValueError as exc:
        reasons.append(str(exc))

    registration = ownership = None
    try:
        registration = _parse_iso_date(payload.get("registration_date"), "registration_date")
    except ValueError as exc:
        reasons.append(str(exc))
    raw_ownership = payload.get("ownership_start")
    if raw_ownership in (None, ""):
        ownership = registration
        if status.acquisition_mode is AcquisitionMode.USED:
            reasons.append("missing_ownership_start_for_used_acquisition")
    else:
        try:
            ownership = _parse_iso_date(raw_ownership, "ownership_start")
        except ValueError as exc:
            reasons.append(str(exc))
    if registration is not None and ownership is not None:
        if ownership < registration:
            reasons.append("ownership_before_registration")
        if (status.acquisition_mode is AcquisitionMode.NEW
                and ownership != registration):
            reasons.append("new_acquisition_ownership_mismatch")
    if registration is not None and registration != binding.registration_date:
        reasons.append("scenario_registration_mismatch")
    if ownership is not None and ownership != binding.ownership_start:
        reasons.append("scenario_ownership_mismatch")

    tariff = payload.get("electricity_tariff")
    if tariff is not None:
        if (isinstance(tariff, bool) or not isinstance(tariff, (int, float))
                or not math.isfinite(tariff) or not 0 <= tariff <= 10):
            reasons.append("invalid_electricity_tariff")
    finance = payload.get("finance")
    if finance is not None and not isinstance(finance, Mapping):
        reasons.append("invalid_finance_block")

    if reasons:
        return None, reasons
    # Deep-copy so an engine call cannot mutate the validated baseline. An
    # uncopyable extra value is rejected, never raised to the caller.
    try:
        validated = copy.deepcopy(dict(payload))
    except Exception:
        return None, ["uncopyable_scenario_payload"]
    return validated, []


def _blocked(
    mode: AcquisitionMode,
    scope: CalculationScope,
    reasons: list[str],
) -> dict[str, Any]:
    return {
        "status": "blocked",
        "calculation_mode": "blocked",
        "verified_calculation": False,
        "input_provenance": "unavailable",
        "acquisition_mode": mode.value,
        "calculation_scope": scope.value,
        "ownership_cost_eur": None,
        "engine_result": None,
        "blocked_reasons": reasons,
        "global_promotion": False,
    }


def _finite_cents(value: Any) -> bool:
    # Exact int only: an int subclass can override comparisons and lie about
    # sign/equality during receipt validation.
    return type(value) is int


def _validate_engine_response(
    result: Any,
    binding: ScenarioBinding,
    years: int,
    annual_km: int,
    economic_out: dict[str, int] | None = None,
) -> str | None:
    try:
        if not isinstance(result, Mapping):
            return "invalid_engine_response"
        if result.get("estimate") is not True:
            return "invalid_engine_response"
        tco = result.get("tco")
        finance = result.get("finance")
        if not isinstance(tco, Mapping) or not isinstance(finance, Mapping):
            return "invalid_engine_response"
        if "variant_id" not in tco or tco["variant_id"] is not None:
            return "invalid_engine_provenance"
        if tco.get("data_confidence") != "USER_ASSUMPTION":
            return "invalid_engine_provenance"
        if tco.get("first_registration_date_source") != "scenario":
            return "invalid_engine_provenance"
        if tco.get("scenario_registration_date") != binding.registration_date.isoformat():
            return "invalid_engine_receipt"
        if tco.get("first_registration_date") != binding.registration_date.isoformat():
            return "invalid_engine_receipt"
        if tco.get("ownership_start") != binding.ownership_start.isoformat():
            return "invalid_engine_receipt"
        inputs = tco.get("inputs")
        if not isinstance(inputs, Mapping):
            return "invalid_engine_response"
        receipt_years, receipt_km = inputs.get("years"), inputs.get("annual_km")
        if (isinstance(receipt_years, bool) or not isinstance(receipt_years, int)
                or isinstance(receipt_km, bool) or not isinstance(receipt_km, int)):
            return "invalid_engine_response"
        if receipt_years != years or receipt_km != annual_km:
            return "invalid_engine_receipt"
        assumptions = result.get("assumptions")
        if not isinstance(assumptions, Mapping):
            return "invalid_engine_response"
        if assumptions.get("registration_date") != binding.registration_date.isoformat():
            return "invalid_engine_receipt"

        operating = tco.get("total_5y_eur")
        if isinstance(operating, bool) or not isinstance(operating, (int, float, Decimal)):
            return "invalid_engine_response"
        operating_decimal = Decimal(str(operating))
        if not operating_decimal.is_finite() or operating_decimal < 0:
            return "invalid_engine_response"

        horizon = finance.get("horizon_months")
        if isinstance(horizon, bool) or horizon != years * 12:
            return "invalid_engine_receipt"
        totals = finance.get("totals")
        components = finance.get("components")
        if not isinstance(totals, Mapping) or not isinstance(components, Mapping):
            return "invalid_engine_response"
        economic = totals.get("economic_cost_cents")
        cash_flow = totals.get("cash_flow_cents")
        operating_cents = components.get("operating")
        if not _finite_cents(economic) or not _finite_cents(cash_flow):
            return "invalid_engine_response"
        if not _finite_cents(operating_cents) or operating_cents < 0:
            return "invalid_engine_response"
        if operating_cents != round(operating_decimal * 100):
            return "invalid_engine_receipt"
        if economic < 0 or cash_flow < 0:
            return "invalid_engine_response"
        # An ownership cost cannot be lower than the operating cost it contains.
        if economic < operating_cents:
            return "invalid_engine_receipt"
        # Both totals are the same convergence figure for a cash scenario.
        if cash_flow != economic:
            return "invalid_engine_receipt"
        if economic_out is not None:
            economic_out["cents"] = int(economic)
        return None
    except Exception:
        return "invalid_engine_response"


def financial_handoff(
    status: VehicleStatus,
    *,
    scenario_payload: Mapping[str, Any] | None = None,
    binding: ScenarioBinding | None = None,
    assumption: bool = False,
    engine: Callable[[Mapping[str, Any]], Mapping[str, Any]] | None = None,
) -> dict[str, Any]:
    mode = status.acquisition_mode
    scope = status.calculation_scope
    blocked_reasons: list[str] = []

    if not status.rights_ok:
        blocked_reasons.append("financial_readiness=blocked_rights")
    if (status.technical_identity_confidence
            is TechnicalIdentityConfidence.LEGACY_PRESUMED):
        blocked_reasons.append("financial_readiness=blocked_unresolved_identity")
    if scope is CalculationScope.OPERATING_ONLY:
        blocked_reasons.append("operating_only_execution_unsupported")
    if not assumption:
        blocked_reasons.append("verified_execution_disabled_in_phase5a_prototype")
    elif not status.user_assumptions_available:
        blocked_reasons.append("user_assumptions_not_available")

    if binding is None:
        blocked_reasons.append("missing_scenario_binding")
    else:
        if binding.subject_id != status.subject_id:
            blocked_reasons.append("scenario_binding_subject_mismatch")
        if binding.acquisition_mode is not mode:
            blocked_reasons.append("scenario_binding_acquisition_mode_mismatch")

    validated_payload: dict[str, Any] | None = None
    if binding is not None:
        validated_payload, payload_reasons = _validate_scenario_payload(
            scenario_payload, status, binding
        )
        blocked_reasons.extend(payload_reasons)

    # Blocked modes are rejected before the engine is ever invoked.
    if blocked_reasons or validated_payload is None:
        return _blocked(mode, scope, blocked_reasons or ["invalid_scenario_payload"])

    if engine is None:
        import sys
        from pathlib import Path

        root = Path(__file__).resolve().parents[2]
        api_dir = root / "apps" / "api"
        if str(api_dir) not in sys.path:
            sys.path.insert(0, str(api_dir))
        import engine_service as engine_module  # noqa: WPS433

        engine = engine_module._estimate_bev

    # Capture the validated baseline before the engine can mutate its argument.
    years = int(validated_payload["years"])
    annual_km = int(validated_payload["annual_km"])

    try:
        engine_result = engine(validated_payload)
    except Exception:
        return _blocked(mode, scope, ["engine_rejected_request"])

    validated_cents: dict[str, int] = {}
    validation_error = _validate_engine_response(
        engine_result, binding, years, annual_km, economic_out=validated_cents
    )
    if validation_error is not None:
        return _blocked(mode, scope, [validation_error])

    # Report the exact cents value captured during validation. No mapping is
    # re-read here: a stateful .get()/__getitem__ cannot change the result.
    ownership_cost = Decimal(validated_cents["cents"]) / Decimal(100)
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


# =========================================================================
# T4-T9 and T10-T17: isolated contract extensions. No engine, database,
# catalogue or publication path is used here.
# =========================================================================

def _json_safe(value: Any) -> Any:
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("non-finite float is not canonical")
        return value
    if isinstance(value, Decimal):
        if not value.is_finite():
            raise ValueError("non-finite Decimal is not canonical")
        return str(value)
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, Mapping):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set, frozenset)):
        return [_json_safe(item) for item in value]
    raise ValueError("unsupported canonical value type")


def _canonical_json(value: Any) -> str:
    return json.dumps(_json_safe(value), sort_keys=True, separators=(",", ":"))


def canonical_json_digest(value: Any) -> str:
    return hashlib.sha256(_canonical_json(value).encode("utf-8")).hexdigest()


# --- T5: pinned registries -------------------------------------------------

EVIDENCE_CLASSES: Mapping[str, str] = MappingProxyType({
    "statutory": "evidence-statutory-v1",
    "oem_primary": "evidence-oem-primary-v1",
    "oem_secondary": "evidence-oem-secondary-v1",
    "third_party": "evidence-third-party-v1",
    "user_supplied": "evidence-user-supplied-v1",
    "legacy": "evidence-legacy-v1",
})

SEMANTIC_TYPES: Mapping[str, str] = MappingProxyType({
    "statutory_continuous_power": "semantic-statutory-power-v1",
    "statutory_mass": "semantic-statutory-mass-v1",
    "actual_mass": "semantic-actual-mass-v1",
    "registered_aggregate_power": "semantic-registered-aggregate-power-v1",
    "per_motor_power": "semantic-per-motor-power-v1",
    "wltp_consumption": "semantic-wltp-consumption-v1",
    "price": "semantic-price-v1",
    "identifier": "semantic-identifier-v1",
})

RIGHTS_CLASSES: Mapping[str, str] = MappingProxyType({
    "public": "rights-public-v1",
    "user_supplied": "rights-user-supplied-v1",
    "restricted": "rights-restricted-v1",
    "hidden": "rights-hidden-v1",
})

REGISTRIES: Mapping[str, Mapping[str, str]] = MappingProxyType({
    "evidence": EVIDENCE_CLASSES,
    "semantics": SEMANTIC_TYPES,
    "rights": RIGHTS_CLASSES,
    "tolerance": TOLERANCE_POLICIES,
    "freshness": FRESHNESS_POLICIES,
})


def registry_digest(name: str) -> str:
    try:
        registry = REGISTRIES[name]
    except KeyError as exc:
        raise ValueError(f"unknown registry: {name}") from exc
    return canonical_json_digest({
        "name": name,
        "entries": sorted((key, str(value)) for key, value in registry.items()),
    })


def all_registries_digest() -> str:
    return canonical_json_digest({
        name: registry_digest(name) for name in sorted(REGISTRIES)
    })


def verify_registries(reference_digest: str) -> None:
    """Reject an unauthorized registry change (immutable proxies + digest)."""
    if not _is_explicit(reference_digest):
        raise ValueError("registry reference digest is required")
    if reference_digest != all_registries_digest():
        raise ValueError("registry digest mismatch")


# --- T4: legacy preservation ----------------------------------------------

@dataclass(frozen=True)
class LegacyScenarioRecord:
    source_id: str
    input_digest: str
    output_digest: str
    classification: TechnicalIdentityConfidence = TechnicalIdentityConfidence.LEGACY_PRESUMED
    verified_authorized: bool = False

    def __post_init__(self) -> None:
        if not _is_explicit(self.source_id):
            raise ValueError("legacy source_id is required")
        if self.verified_authorized:
            raise ValueError("LEGACY_PRESUMED cannot authorize verified calculation")


def preserve_legacy_scenario(
    source_id: str, inputs: Mapping[str, Any], outputs: Mapping[str, Any]
) -> LegacyScenarioRecord:
    """Preserve an accepted legacy pair byte-for-byte by digest, without promotion."""
    return LegacyScenarioRecord(
        source_id=source_id,
        input_digest=canonical_json_digest(inputs),
        output_digest=canonical_json_digest(outputs),
    )


# --- T6: public rights projection and Mission D offer visibility ---------

@dataclass(frozen=True)
class OfferEvidence:
    subject_id: str
    market: str
    as_of: date
    rights_label: str
    interval: TemporalInterval | None = None
    source_id: str = ""
    price_eur: Decimal | None = None

    def __post_init__(self) -> None:
        if not _is_explicit(self.subject_id) or not _is_explicit(self.market):
            raise ValueError("offer subject and market are required")
        _require_date(self.as_of, "as_of")
        if self.rights_label not in RIGHTS_CLASSES:
            raise ValueError("unknown offer rights class")

    def is_publicly_visible(self, subject_id: str | None = None,
                            market: str | None = None) -> bool:
        if self.rights_label != "public":
            return False
        if subject_id is not None and self.subject_id != subject_id:
            return False
        if market is not None and self.market != market:
            return False
        if self.interval is None or self.interval.domain is not TemporalDomain.COMMERCIAL_OFFER:
            return False
        return self.interval.commercially_available_on(self.as_of) is Applicability.CERTAIN


def derive_commercial_visibility(
    offers: Iterable[OfferEvidence],
    *,
    subject_id: str | None = None,
    market: str | None = None,
) -> CommercialVisibility:
    items = tuple(offers)
    scoped = tuple(
        item for item in items
        if (subject_id is None or item.subject_id == subject_id)
        and (market is None or item.market == market)
    )
    if not scoped:
        return CommercialVisibility.HIDDEN
    if any(item.is_publicly_visible(subject_id, market) for item in scoped):
        return CommercialVisibility.VISIBLE
    if any(item.rights_label in {"restricted", "hidden"} for item in scoped):
        return CommercialVisibility.RESTRICTED
    return CommercialVisibility.HIDDEN


@dataclass(frozen=True)
class PublicProjection:
    values: tuple[tuple[str, str], ...]
    labels: tuple[str, ...]
    source_ids: tuple[str, ...]
    assertion_ids: tuple[str, ...]
    diagnostics: tuple[str, ...]
    digest: str


_PUBLIC_ALLOWED_FIELDS = frozenset({
    "continuous_power_kw", "own_weight_kg", "maximum_mass_kg", "battery_capacity_kwh",
    "range_km", "consumption_kwh_100km", "commercial_name", "market",
})

# Diagnostics are allow-listed codes, never free text. This prevents a
# restricted identifier from leaking through an error string.
PUBLIC_DIAGNOSTIC_CODES: frozenset[str] = frozenset({
    "public_inputs_complete",
    "manual_assumption_scenario",
    "operating_only_unsupported",
    "verified_execution_disabled",
})


def project_public(
    assertions: Iterable[Assertion],
    rights_by_source: Mapping[str, str] | None = None,
    blockers: Iterable[str] = (),
    *,
    publication_authorized: bool = False,
) -> PublicProjection:
    """Project only explicitly authorized, rights-cleared data."""
    if not publication_authorized:
        return PublicProjection((), (), (), (), (), canonical_json_digest({}))
    rights = dict(rights_by_source or {})
    values: list[tuple[str, str]] = []
    labels: list[str] = []
    sources: list[str] = []
    ids: list[str] = []
    allowed_rights = {"public"}
    for assertion in sorted(assertions, key=lambda item: item.assertion_id):
        source_rights = rights.get(assertion.source_id)
        # Missing source rights are not permission.
        if source_rights is None:
            continue
        if (assertion.rights_label not in allowed_rights
                or source_rights not in allowed_rights):
            continue
        if any(rights.get(dep) != "public" for dep in assertion.depends_on):
            continue
        if assertion.field not in _PUBLIC_ALLOWED_FIELDS:
            continue
        values.append((assertion.field, str(assertion.normalized_value())))
        labels.append(assertion.measurement_basis or "")
        if _is_explicit(assertion.source_id):
            sources.append(assertion.source_id)
        ids.append(assertion.assertion_id)
    diagnostics = tuple(sorted(
        blocker for blocker in blockers
        if isinstance(blocker, str) and blocker in PUBLIC_DIAGNOSTIC_CODES
    ))
    values_tuple = tuple(sorted(values))
    return PublicProjection(
        values=values_tuple,
        labels=tuple(sorted(labels)),
        source_ids=tuple(sorted(sources)),
        assertion_ids=tuple(sorted(ids)),
        diagnostics=diagnostics,
        digest=canonical_json_digest({
            "values": values_tuple,
            "labels": sorted(labels),
            "sources": sorted(sources),
            "ids": sorted(ids),
            "diagnostics": diagnostics,
        }),
    )


# --- T7: user disambiguation ----------------------------------------------

@dataclass(frozen=True)
class UserDisambiguation:
    subject_id: str
    option_ids: tuple[str, ...]
    selected_option_id: str | None
    documented: bool
    receipt_id: str

    def __post_init__(self) -> None:
        object.__setattr__(self, "option_ids", tuple(self.option_ids))
        if not _is_explicit(self.subject_id) or not _is_explicit(self.receipt_id):
            raise ValueError("disambiguation subject and receipt are required")
        if len(self.option_ids) < 1 or len(set(self.option_ids)) != len(self.option_ids):
            raise ValueError("disambiguation options must be unique and non-empty")
        if (self.selected_option_id is not None
                and self.selected_option_id not in self.option_ids):
            raise ValueError("selected option is not in the offered options")


def resolve_user_disambiguation(
    record: UserDisambiguation,
) -> tuple[TechnicalIdentityConfidence, str | None]:
    """User input is scenario-local; it never becomes VERIFIED_EXACT."""
    if record.selected_option_id is None:
        return TechnicalIdentityConfidence.PROVISIONAL, None
    confidence = (
        TechnicalIdentityConfidence.USER_CONFIRMED_DOCUMENTED if record.documented
        else TechnicalIdentityConfidence.USER_CONFIRMED_UNDOCUMENTED
    )
    return confidence, record.selected_option_id


IDENTITY_CONFIDENCE_TIERS: tuple[TechnicalIdentityConfidence, ...] = (
    TechnicalIdentityConfidence.VERIFIED_EXACT,
    TechnicalIdentityConfidence.USER_CONFIRMED_DOCUMENTED,
    TechnicalIdentityConfidence.USER_CONFIRMED_UNDOCUMENTED,
    TechnicalIdentityConfidence.PROVISIONAL,
)


# --- T8: historical price gaps and supersession ---------------------------

@dataclass(frozen=True)
class HistoricalPriceGap:
    subject_id: str
    market: str
    as_of: date
    price_eur: Decimal | None = None
    source_id: str = ""

    @property
    def price_is_unknown(self) -> bool:
        return self.price_eur is None

    def __post_init__(self) -> None:
        if not _is_explicit(self.subject_id) or not _is_explicit(self.market):
            raise ValueError("price gap subject and market are required")
        _require_date(self.as_of, "as_of")
        if self.price_eur is not None and self.price_eur < 0:
            raise ValueError("price cannot be negative")


@dataclass(frozen=True)
class SupersessionEvent:
    event_id: str
    subject_id: str
    replaces_assertion_id: str
    effective_date: date
    reason: str

    def __post_init__(self) -> None:
        for label in ("event_id", "subject_id", "replaces_assertion_id", "reason"):
            if not _is_explicit(getattr(self, label)):
                raise ValueError(f"{label} is required")
        _require_date(self.effective_date, "effective_date")


def append_supersession(
    events: Iterable[SupersessionEvent], event: SupersessionEvent
) -> tuple[SupersessionEvent, ...]:
    result = tuple(events) + (event,)
    if len({item.event_id for item in result}) != len(result):
        raise ValueError("duplicate supersession event_id")
    return result


def project_historical_price(
    gap: HistoricalPriceGap,
    visibility: CommercialVisibility,
    events: tuple[SupersessionEvent, ...] = (),
) -> dict[str, Any]:
    """An unknown price stays unknown; commercial visibility is unchanged."""
    return {
        "subject_id": gap.subject_id,
        "market": gap.market,
        "as_of": gap.as_of.isoformat(),
        "price_eur": None if gap.price_is_unknown else gap.price_eur,
        "price_known": not gap.price_is_unknown,
        "commercial_visibility": visibility.value,
        "supersession_events": tuple(
            event.event_id for event in sorted(events, key=lambda item: item.event_id)
        ),
    }


# --- T9 / T12: oracle manifest, receipts and parity -----------------------

ORACLE_MANIFEST_PATH = Path(__file__).with_name("oracle_manifest.json")


def load_oracle_manifest() -> dict[str, Any]:
    return json.loads(ORACLE_MANIFEST_PATH.read_text(encoding="utf-8"))


def verify_oracle_manifest() -> dict[str, Any]:
    manifest = load_oracle_manifest()
    if not manifest.get("cases"):
        raise ValueError("oracle manifest has no cases")
    expected_case_ids = tuple(manifest.get("expected_case_ids", ()))
    actual_case_ids = tuple(
        case["case_id"] for case in sorted(manifest["cases"], key=lambda item: item["case_id"])
    )
    if not expected_case_ids or set(actual_case_ids) != set(expected_case_ids):
        raise ValueError("oracle manifest case coverage is incomplete")
    if len(actual_case_ids) != len(set(actual_case_ids)):
        raise ValueError("duplicate oracle case_id")
    if not manifest.get("reviewer_receipts"):
        raise ValueError("oracle manifest has no reviewer receipts")
    expected_head = manifest.get("expected_head")
    if not _is_explicit(expected_head):
        raise ValueError("oracle manifest expected_head is required")
    if not manifest.get("fixture_hashes"):
        raise ValueError("oracle manifest has no fixture hashes")
    for receipt in manifest["reviewer_receipts"]:
        if receipt.get("verdict") != "PASS":
            raise ValueError("oracle reviewer receipt is not PASS")
        if receipt.get("head") != expected_head:
            raise ValueError("oracle reviewer receipt is not bound to the reviewed head")
        if "T4-T17" not in str(receipt.get("scope", "")):
            raise ValueError("oracle reviewer receipt does not cover T4-T17")
        if receipt.get("reviewer") not in {"DeepSeek"}:
            raise ValueError("oracle reviewer is not an independent reviewer")
    for name, expected in sorted(manifest["fixture_hashes"].items()):
        path = Path(__file__).with_name(name)
        actual = hashlib.sha256(path.read_bytes()).hexdigest()
        if actual != expected:
            raise ValueError(f"fixture hash mismatch: {name}")
    implementation_hashes = manifest.get("implementation_hashes", {})
    for name, expected in sorted(implementation_hashes.items()):
        path = Path(__file__).with_name(name)
        actual = hashlib.sha256(path.read_bytes()).hexdigest()
        if actual != expected:
            raise ValueError(f"implementation hash mismatch: {name}")
    return {
        "manifest_digest": canonical_json_digest(manifest),
        "case_ids": actual_case_ids,
        "reviewers": tuple(
            str(item.get("reviewer", "")) for item in manifest["reviewer_receipts"]
        ),
    }


def scenario_parity_receipt(
    status: VehicleStatus,
    payload: Mapping[str, Any],
    binding: ScenarioBinding,
    handoff_result: Mapping[str, Any],
    *,
    assertions: Iterable[Assertion] = (),
    source_artifacts: Mapping[str, Any] | None = None,
    engine_version: str | None = None,
    country_pack: str | None = None,
    evidence_ids: Iterable[str] = (),
    canonical: CanonicalSelection | None = None,
) -> dict[str, Any]:
    evidence = tuple(sorted(set(evidence_ids)))
    assertion_records = tuple(sorted(
        {
            "assertion_id": item.assertion_id,
            "subject_id": item.subject_id,
            "field": item.field,
            "value": item.normalized_value(),
            "unit": item.unit,
            "measurement_basis": item.measurement_basis,
            "source_id": item.source_id,
            "rights_label": item.rights_label,
            "evidence_review_status": item.evidence_review_status,
            "permitted_use": item.permitted_use,
            "tolerance_policy": item.tolerance_policy,
            "technical_identity": item.technical_identity,
            "revision": item.revision,
            "market": item.market,
            "equipment": item.equipment,
            "depends_on": item.depends_on,
            "temporal": None if item.temporal is None else {
                "domain": item.temporal.domain.value,
                "start": None if item.temporal.start is None else item.temporal.start.isoformat(),
                "end": None if item.temporal.end is None else item.temporal.end.isoformat(),
                "start_status": item.temporal.start_status.value,
                "end_status": item.temporal.end_status.value,
            },
        }
        for item in assertions
    ))
    pack = (country_pack or handoff_result.get("country_pack")
            or handoff_result.get("engine_result", {}).get("country_pack"))
    engine = engine_version or handoff_result.get("engine_result", {}).get("engine_version")
    if not _is_explicit(pack) or not _is_explicit(engine):
        raise ValueError("engine version and country pack are required for parity")
    return {
        "input_digest": canonical_json_digest({
            "subject_id": status.subject_id,
            "payload": payload,
            "binding": {
                "subject_id": binding.subject_id,
                "acquisition_mode": binding.acquisition_mode.value,
                "registration_date": binding.registration_date.isoformat(),
                "ownership_start": binding.ownership_start.isoformat(),
            },
        }),
        "assertion_digest": canonical_json_digest(assertion_records),
        "source_artifact_digest": canonical_json_digest(source_artifacts or {}),
        "output_digest": canonical_json_digest(handoff_result),
        "evidence_digest": canonical_json_digest(evidence),
        "evidence_ids": evidence,
        "engine_version": engine,
        "country_pack": pack,
        "policy_version": canonical.policy_version if canonical is not None else "",
        "policy_digest": (
            canonical.policy_digest
            if canonical is not None and canonical.policy_digest
            else policy_digest(tolerance_for_field(canonical.field))
            if canonical is not None
            else all_registries_digest()
        ),
    }


def verify_scenario_parity(left: Mapping[str, Any], right: Mapping[str, Any]) -> bool:
    required = {
        "input_digest", "assertion_digest", "source_artifact_digest",
        "output_digest", "evidence_digest", "engine_version", "country_pack",
        "policy_digest",
    }
    if not required.issubset(left.keys()) or not required.issubset(right.keys()):
        return False
    if any(not left.get(key) or not right.get(key) for key in required):
        return False
    return all(left.get(key) == right.get(key) for key in required)


# --- T10: deterministic canonical selection -------------------------------

def select_canonical(
    assertions: Iterable[Assertion],
    scope: ResolutionScope,
    *,
    selected_assertion_id: str,
    selection_id: str,
    reviewer: str,
    rationale: str,
) -> CanonicalSelection | None:
    """Validate an independently reviewed explicit canonical decision.

    There is no automatic first-ID or lowest-value selection. A reviewed
    decision is required whenever values are not already identical.
    """
    assertions = tuple(assertions)
    result = reconcile_assertions(assertions, scope=scope)
    if result["contradictory_pairs"] or result["semantic_mismatch_pairs"]:
        return None
    if result["possible_overlap_pairs"]:
        return None
    eligible = sorted(
        (item for item in assertions if item.assertion_id in result["eligible_assertion_ids"]),
        key=lambda item: item.assertion_id,
    )
    by_id = {item.assertion_id: item for item in eligible}
    if selected_assertion_id not in by_id:
        return None
    selected = by_id[selected_assertion_id]
    # Nonidentical values within tolerance cannot be resolved without the
    # externally reviewed decision supplied by selected_assertion_id.
    values = {item.normalized_value() for item in eligible}
    if len(values) > 1 and result["status"] not in {"within_tolerance", "unresolved_within_tolerance"}:
        return None
    policy = tolerance_for_field(scope.field, selected.unit)
    if selected.tolerance_policy != policy.version:
        return None
    support = sorted({
        item.assertion_id for item in eligible
    } | {
        item.source_id for item in eligible if _is_explicit(item.source_id)
    })
    return CanonicalSelection(
        selection_id=selection_id,
        subject_id=scope.subject_id,
        field=scope.field,
        selected_assertion_ids=(selected.assertion_id,),
        policy_version=policy.version,
        reviewer=reviewer,
        reviewed_at=scope.context.knowledge_as_of,
        supporting_evidence_ids=tuple(support),
        selected_value=selected.normalized_value(),
        rationale=rationale,
        policy_digest=policy_digest(policy),
    )


# --- T11: replay and live freshness expiry --------------------------------

@dataclass(frozen=True)
class ReplayReceipt:
    scope: ResolutionScope
    result_digest: str
    case_id: str


def reconcile_and_digest(
    assertions: Iterable[Assertion],
    scope: ResolutionScope,
    canonical: CanonicalSelection | None = None,
) -> str:
    return canonical_json_digest(reconcile_assertions(assertions, canonical, scope=scope))


def record_replay(
    assertions: Iterable[Assertion],
    scope: ResolutionScope,
    case_id: str,
    canonical: CanonicalSelection | None = None,
) -> ReplayReceipt:
    return ReplayReceipt(scope, reconcile_and_digest(assertions, scope, canonical), case_id)


def replay_matches(
    receipt: ReplayReceipt,
    assertions: Iterable[Assertion],
    canonical: CanonicalSelection | None = None,
) -> bool:
    return receipt.result_digest == reconcile_and_digest(assertions, receipt.scope, canonical)


def live_freshness_expired(interval: TemporalInterval, context: EvaluationContext) -> bool:
    """Live evidence expires against the trusted evaluation date."""
    return not interval.is_fresh(context)


# --- T13: synthetic regeneration and incremental equivalence --------------

@dataclass(frozen=True)
class SyntheticUpdateEvent:
    event_id: str
    assertion_id: str
    action: str
    effective_date: date

    def __post_init__(self) -> None:
        if not _is_explicit(self.event_id) or not _is_explicit(self.assertion_id):
            raise ValueError("event id and assertion id are required")
        if self.action not in {"add", "remove"}:
            raise ValueError("update action must be add or remove")
        _require_date(self.effective_date, "effective_date")


def regenerate_synthetic(
    initial: Iterable[Assertion], events: Iterable[SyntheticUpdateEvent]
) -> tuple[str, ...]:
    state = {item.assertion_id for item in initial}
    for event in sorted(events, key=lambda item: (item.effective_date, item.event_id)):
        if event.action == "add":
            state.add(event.assertion_id)
        else:
            state.discard(event.assertion_id)
    return tuple(sorted(state))


def incremental_update(
    current_ids: Iterable[str], event: SyntheticUpdateEvent
) -> tuple[str, ...]:
    state = set(current_ids)
    if event.action == "add":
        state.add(event.assertion_id)
    else:
        state.discard(event.assertion_id)
    return tuple(sorted(state))


def incremental_equivalence(
    initial: Iterable[Assertion], events: Iterable[SyntheticUpdateEvent]
) -> bool:
    initial = tuple(initial)
    ordered = sorted(events, key=lambda item: (item.effective_date, item.event_id))
    state = tuple(sorted(item.assertion_id for item in initial))
    for event in ordered:
        state = incremental_update(state, event)
    return state == regenerate_synthetic(initial, ordered)


def regenerate_synthetic_records(
    initial: Iterable[Assertion], events: Iterable[SyntheticUpdateEvent]
) -> tuple[tuple[str, str], ...]:
    state = {
        (item.assertion_id, str(item.normalized_value())) for item in initial
    }
    for event in sorted(events, key=lambda item: (item.effective_date, item.event_id)):
        if event.action == "add":
            state.add((event.assertion_id, "added"))
        else:
            state = {row for row in state if row[0] != event.assertion_id}
    return tuple(sorted(state))


def incremental_update_records(
    current: Iterable[tuple[str, str]], event: SyntheticUpdateEvent
) -> tuple[tuple[str, str], ...]:
    state = set(current)
    if event.action == "add":
        state.add((event.assertion_id, "added"))
    else:
        state = {row for row in state if row[0] != event.assertion_id}
    return tuple(sorted(state))


# --- T14: conditional Austrian statutory mass derivation ------------------

@dataclass(frozen=True)
class MassEvidence:
    country: str
    mro_kg: Decimal
    measurement_basis: str
    source_id: str
    registration_document_complete: bool = False
    documented_adjustment_kg: Decimal | None = None

    def __post_init__(self) -> None:
        if not self.mro_kg.is_finite() or self.mro_kg <= 0:
            raise ValueError("MRO must be positive and finite")
        if (self.documented_adjustment_kg is not None
                and not self.documented_adjustment_kg.is_finite()):
            raise ValueError("documented adjustment must be finite")


def derive_austrian_statutory_mass(evidence: MassEvidence) -> Decimal | None:
    """Never subtract 75 kg from a generic MRO value.

    A conditional adjustment is permitted only from a complete Austrian
    registration-document entry that documents the adjustment itself.
    """
    if evidence.country.upper() != "AT":
        return None
    if evidence.measurement_basis != "registration_document":
        return None
    if not evidence.registration_document_complete:
        return None
    adjustment = evidence.documented_adjustment_kg
    # Only the reviewed conditional 75 kg rule is authorized.
    if adjustment != Decimal("75") or adjustment >= evidence.mro_kg:
        return None
    if not _is_explicit(evidence.source_id):
        return None
    return evidence.mro_kg - adjustment


# --- T15: per-motor ratings are not registered aggregate power ------------

@dataclass(frozen=True)
class MotorRating:
    motor_id: str
    continuous_power_kw: Decimal
    measurement_basis: str = "per_motor"

    def __post_init__(self) -> None:
        if not _is_explicit(self.motor_id):
            raise ValueError("motor_id is required")
        if not self.continuous_power_kw.is_finite() or self.continuous_power_kw <= 0:
            raise ValueError("motor power must be positive and finite")


def aggregate_continuous_power(
    motors: Iterable[MotorRating],
    registered_aggregate: Assertion | None = None,
    *,
    applicable: bool = True,
    rights_ok: bool = True,
) -> Decimal | None:
    """Per-motor ratings never become a verified registered aggregate."""
    if not applicable or not rights_ok:
        return None
    if registered_aggregate is None:
        return None
    if registered_aggregate.field != "continuous_power_kw":
        return None
    if registered_aggregate.measurement_basis != "registered_aggregate":
        return None
    if registered_aggregate.rights_label != "public":
        return None
    if registered_aggregate.evidence_review_status not in {"reviewed", "approved", "verified"}:
        return None
    if registered_aggregate.permitted_use not in {"calculation", "all"}:
        return None
    return registered_aggregate.normalized_value()


# --- T16: distinct technical rows with identical commercial names ---------

@dataclass(frozen=True)
class TechnicalReferenceRow:
    reference_id: str
    commercial_name: str
    wltp_kwh_100km: Decimal
    source_id: str

    def __post_init__(self) -> None:
        if not _is_explicit(self.reference_id) or not _is_explicit(self.commercial_name):
            raise ValueError("reference id and commercial name are required")
        if not self.wltp_kwh_100km.is_finite() or self.wltp_kwh_100km <= 0:
            raise ValueError("WLTP consumption must be positive and finite")


def preserve_reference_rows(rows: Iterable[TechnicalReferenceRow]) -> tuple[TechnicalReferenceRow, ...]:
    items = tuple(sorted(rows, key=lambda item: item.reference_id))
    if len({item.reference_id for item in items}) != len(items):
        raise ValueError("duplicate technical reference_id")
    return items


# --- T17: no statutory default from missing catalogue evidence ------------

def registration_document_default(
    field_name: str,
    evidence_source: str,
    value: Any,
    registration_document_complete: bool = False,
    *,
    country_pack_rule_id: str | None = None,
    missing_entry_proof: str | None = None,
) -> Any:
    """Statutory defaults apply only to missing registration-document fields.

    Missing catalogue evidence is unknown and must never be filled here.
    """
    if evidence_source != "registration_document":
        return None
    if not registration_document_complete:
        return None
    if not _is_explicit(field_name):
        return None
    if not _is_explicit(country_pack_rule_id) or not _is_explicit(missing_entry_proof):
        return None
    return value
