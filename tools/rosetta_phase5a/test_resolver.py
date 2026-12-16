"""Executable tests for the isolated Phase 5a resolver contracts.

The R-A to R-D tests are adversarial: they assert fail-closed behaviour and
expected outcomes that were derived independently of the implementation.
"""
from __future__ import annotations

import copy
import itertools
import sys
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(ROOT / "apps" / "api"))

from resolver import (  # noqa: E402
    ENGINE_REQUIRED_SCENARIO_INPUTS,
    AcquisitionMode,
    Applicability,
    Assertion,
    CalculationScope,
    CanonicalSelection,
    CommercialVisibility,
    EndpointState,
    EvaluationContext,
    FIXTURE_OFFER_AS_OF,
    FIXTURE_OFFER_INTERVAL,
    FinancialReadiness,
    HistoricalPriceGap,
    IDENTITY_CONFIDENCE_TIERS,
    LegacyScenarioRecord,
    MassEvidence,
    MotorRating,
    OfferEvidence,
    PublicProjection,
    ResolutionScope,
    ReplayReceipt,
    ScenarioBinding,
    SupersessionEvent,
    SyntheticUpdateEvent,
    TechnicalIdentityConfidence,
    TechnicalReferenceRow,
    TemporalDomain,
    TemporalInterval,
    TemporalOverlap,
    TemporalPrecision,
    TemporalState,
    UserDisambiguation,
    VehicleStatus,
    aggregate_continuous_power,
    all_registries_digest,
    append_supersession,
    canonical_json_digest,
    derive_austrian_statutory_mass,
    derive_commercial_visibility,
    financial_handoff,
    incremental_equivalence,
    policy_digest,
    live_freshness_expired,
    load_oracle_manifest,
    preserve_legacy_scenario,
    preserve_reference_rows,
    project_historical_price,
    project_public,
    reconcile_and_digest,
    reconcile_assertions,
    record_replay,
    registration_document_default,
    replay_matches,
    scenario_parity_receipt,
    select_canonical,
    temporal_overlap,
    tolerance_for_field,
    verify_oracle_manifest,
    verify_registries,
    verify_scenario_parity,
    resolve_user_disambiguation,
)

EFFECTIVE = date(2026, 6, 1)
KNOWLEDGE = date(2026, 6, 1)
CONTEXT = EvaluationContext(
    effective_date=EFFECTIVE,
    knowledge_as_of=KNOWLEDGE,
    assessment_mode="live",
    trusted_today=KNOWLEDGE,
)
REPLAY_CONTEXT = EvaluationContext(
    effective_date=date(2025, 6, 1),
    knowledge_as_of=date(2025, 6, 1),
    assessment_mode="historical_replay",
    trusted_today=date(2026, 6, 1),
)
COMMON_INTERVAL = TemporalInterval(
    domain=TemporalDomain.TECHNICAL_APPLICABILITY,
    start=date(2026, 1, 1),
    end=date(2026, 12, 31),
    start_status=EndpointState.CLOSED,
    end_status=EndpointState.CLOSED,
    precision=TemporalPrecision.DAY,
    observed_at=date(2026, 1, 1),
    freshness_policy_version="freshness-v1",
)


def scope_for(field_name: str = "range_km", **overrides) -> ResolutionScope:
    values = dict(
        subject_id="subject",
        field=field_name,
        technical_identity="cfg",
        revision="r1",
        market="AT",
        equipment="base",
        context=CONTEXT,
    )
    values.update(overrides)
    return ResolutionScope(**values)


SCOPE = scope_for()


def A(*args, **kwargs):
    """Assertion helper with an explicit, complete scope by default."""
    kwargs.setdefault("technical_identity", "cfg")
    kwargs.setdefault("revision", "r1")
    kwargs.setdefault("market", "AT")
    kwargs.setdefault("equipment", "base")
    kwargs.setdefault("temporal", COMMON_INTERVAL)
    kwargs.setdefault("evidence_review_status", "reviewed")
    kwargs.setdefault("permitted_use", "calculation")
    field_name = kwargs.get("field") or (args[2] if len(args) > 2 else None)
    unit = kwargs.get("unit") or (args[4] if len(args) > 4 else None)
    kwargs.setdefault("tolerance_policy", tolerance_for_field(field_name, unit).version)
    return Assertion(*args, **kwargs)


def tesla_scenario(subject_id: str = "tesla-model-y") -> dict:
    return {
        "subject_id": subject_id,
        "identity": {"make": "Tesla", "model": "Model Y", "variant_name": "Standard RWD"},
        "country": "AT",
        "gross_price_eur": 41970,
        "own_weight_kg": 1906,
        "maximum_mass_kg": 2416,
        "continuous_power_kw": 110,
        "consumption_kwh_100km": 14.0,
        "registration_date": "2027-01-01",
        "ownership_start": "2027-01-01",
        "annual_km": 15000,
        "years": 5,
        "electricity_tariff": 0.30,
        "finance": {"type": "cash", "acquisition_basis": "gross",
                    "resale_cents": 1800000, "fees_cents": 0},
    }


TESLA_BINDING = ScenarioBinding(
    subject_id="tesla-model-y",
    acquisition_mode=AcquisitionMode.NEW,
    registration_date=date(2027, 1, 1),
    ownership_start=date(2027, 1, 1),
)
USED_BINDING = ScenarioBinding(
    subject_id="tesla-model-y",
    acquisition_mode=AcquisitionMode.USED,
    registration_date=date(2023, 6, 1),
    ownership_start=date(2026, 12, 9),
)


def make_status(**overrides) -> VehicleStatus:
    values = dict(
        subject_id="tesla-model-y",
        market="AT",
        commercial_visibility=CommercialVisibility.VISIBLE,
        technical_identity_confidence=TechnicalIdentityConfidence.PROVISIONAL,
        acquisition_mode=AcquisitionMode.NEW,
        calculation_scope=CalculationScope.FULL_OWNERSHIP,
        optional_inputs_missing=frozenset(),
        rights_ok=True,
        user_assumptions_available=True,
    )
    values.update(overrides)
    if "offer_evidence" not in values:
        values["offer_evidence"] = (OfferEvidence(
            values.get("subject_id", "tesla-model-y"),
            "AT",
            FIXTURE_OFFER_AS_OF,
            "public",
            FIXTURE_OFFER_INTERVAL,
            "fixture-visibility-offer",
        ),)
    return VehicleStatus(**values)


class SpyEngine:
    def __init__(self, response=None):
        self.calls: list[dict] = []
        self.response = response

    def __call__(self, payload):
        self.calls.append(dict(payload))
        if self.response is not None:
            return self.response
        import engine_service
        return engine_service._estimate_bev(payload)


def valid_engine_response() -> dict:
    return {
        "estimate": True,
        "tco": {
            "variant_id": None,
            "data_confidence": "USER_ASSUMPTION",
            "first_registration_date_source": "scenario",
            "scenario_registration_date": "2027-01-01",
            "first_registration_date": "2027-01-01",
            "ownership_start": "2027-01-01",
            "inputs": {"years": 5, "annual_km": 15000},
            "total_5y_eur": 13039.8,
        },
        "finance": {
            "horizon_months": 60,
            "totals": {"economic_cost_cents": 3700980, "cash_flow_cents": 3700980},
            "components": {"operating": 1303980},
        },
        "assumptions": {"registration_date": "2027-01-01"},
    }


_MISSING = object()


def response_with(path: str, value=_MISSING) -> dict:
    result = valid_engine_response()
    node = result
    keys = path.split(".")
    for key in keys[:-1]:
        node = node[key]
    if value is _MISSING:
        del node[keys[-1]]
    else:
        node[keys[-1]] = value
    return result


class TemporalApplicabilityTests(unittest.TestCase):
    def test_t1_unknown_interval_is_not_infinite(self):
        interval = TemporalInterval(
            domain=TemporalDomain.PRODUCTION,
            start=None, end=None,
            start_status="unknown", end_status="unknown",
            precision=TemporalPrecision.UNKNOWN,
        )
        self.assertEqual(interval.classify(date(2026, 1, 1)), Applicability.POSSIBLE)
        self.assertNotEqual(interval.classify(date(2026, 1, 1)), Applicability.CERTAIN)
        self.assertEqual(interval.state, TemporalState.UNKNOWN)

    def test_t1_current_commercial_offer_separate_from_production(self):
        as_of = date(2026, 6, 1)
        commercial = TemporalInterval(
            domain=TemporalDomain.COMMERCIAL_OFFER,
            start=date(2026, 1, 1), end=date(2026, 12, 31),
            start_status="known", end_status="known",
            precision=TemporalPrecision.DAY,
        )
        production = TemporalInterval(
            domain=TemporalDomain.PRODUCTION,
            start=date(2023, 1, 1), end=date(2023, 12, 31),
            start_status="known", end_status="known",
            precision=TemporalPrecision.DAY,
        )
        self.assertEqual(commercial.commercially_available_on(as_of), Applicability.CERTAIN)
        self.assertEqual(production.commercially_available_on(as_of), Applicability.NONE)

    def test_t1_certain_possible_none_applicability(self):
        certain = TemporalInterval(
            domain=TemporalDomain.TECHNICAL_APPLICABILITY,
            start=date(2026, 1, 1), end=date(2026, 12, 31),
            start_status="known", end_status="known",
            precision=TemporalPrecision.DAY,
        )
        possible = TemporalInterval(
            domain=TemporalDomain.TECHNICAL_APPLICABILITY,
            start=date(2026, 1, 1), end=None,
            start_status="known", end_status="unknown",
            precision=TemporalPrecision.DAY,
        )
        none_interval = TemporalInterval(
            domain=TemporalDomain.TECHNICAL_APPLICABILITY,
            start=date(2025, 1, 1), end=date(2025, 12, 31),
            start_status="known", end_status="known",
            precision=TemporalPrecision.DAY,
        )
        self.assertEqual(certain.classify(date(2026, 6, 1)), Applicability.CERTAIN)
        self.assertEqual(possible.classify(date(2026, 6, 1)), Applicability.POSSIBLE)
        self.assertEqual(none_interval.classify(date(2026, 6, 1)), Applicability.NONE)

    def test_r_a_endpoint_states_are_genuine_not_applicability_aliases(self):
        bounded = TemporalInterval(
            domain=TemporalDomain.TECHNICAL_APPLICABILITY,
            start=date(2026, 1, 1), end=date(2026, 12, 31),
            start_status=EndpointState.CLOSED, end_status=EndpointState.CLOSED,
            precision=TemporalPrecision.DAY,
        )
        open_confirmed = TemporalInterval(
            domain=TemporalDomain.TECHNICAL_APPLICABILITY,
            start=date(2026, 1, 1), end=None,
            start_status=EndpointState.CLOSED, end_status=EndpointState.OPEN_CONFIRMED,
            precision=TemporalPrecision.DAY, observed_at=date(2026, 6, 1),
        )
        unknown = TemporalInterval(
            domain=TemporalDomain.TECHNICAL_APPLICABILITY,
            start=None, end=None,
            start_status=EndpointState.UNKNOWN, end_status=EndpointState.UNKNOWN,
            precision=TemporalPrecision.UNKNOWN,
        )
        self.assertEqual(bounded.state, TemporalState.CLOSED)
        self.assertEqual(open_confirmed.state, TemporalState.OPEN_CONFIRMED)
        self.assertEqual(unknown.state, TemporalState.UNKNOWN)
        self.assertEqual(
            set(Applicability.__members__),
            {"CERTAIN", "POSSIBLE", "NONE"},
            "applicability must not carry endpoint-state aliases",
        )
        self.assertEqual(bounded.classify(date(2026, 6, 1)), Applicability.CERTAIN)
        self.assertEqual(open_confirmed.classify(date(2026, 3, 1)), Applicability.CERTAIN)
        self.assertEqual(open_confirmed.classify(date(2026, 12, 1)), Applicability.POSSIBLE)
        self.assertEqual(unknown.classify(date(2030, 1, 1)), Applicability.POSSIBLE)

    def test_r_a_closed_historical_interval_applies_on_historical_effective_date(self):
        interval = TemporalInterval(
            domain=TemporalDomain.TECHNICAL_APPLICABILITY,
            start=date(2023, 1, 1), end=date(2023, 12, 31),
            start_status=EndpointState.CLOSED, end_status=EndpointState.CLOSED,
            precision=TemporalPrecision.DAY,
        )
        self.assertEqual(interval.classify(date(2023, 6, 1)), Applicability.CERTAIN)

    def test_r_a_imprecise_month_does_not_false_exclude(self):
        interval = TemporalInterval(
            domain=TemporalDomain.TECHNICAL_APPLICABILITY,
            start=date(2026, 3, 1), end=date(2026, 3, 31),
            start_status="known", end_status="known",
            precision=TemporalPrecision.MONTH,
        )
        self.assertNotEqual(interval.classify(date(2026, 3, 15)), Applicability.NONE)
        self.assertEqual(interval.classify(date(2026, 3, 15)), Applicability.POSSIBLE)

    def test_r_a_temporal_domain_isolation(self):
        technical = TemporalInterval(
            domain=TemporalDomain.TECHNICAL_APPLICABILITY,
            start=date(2026, 1, 1), end=date(2026, 12, 31),
            start_status="known", end_status="known",
            precision=TemporalPrecision.DAY,
        )
        commercial = TemporalInterval(
            domain=TemporalDomain.COMMERCIAL_OFFER,
            start=date(2026, 1, 1), end=date(2026, 12, 31),
            start_status="known", end_status="known",
            precision=TemporalPrecision.DAY,
        )
        self.assertEqual(temporal_overlap(technical, commercial), TemporalOverlap.NONE)

    def test_r_a_overlap_distinguishes_missing_possible_none_and_certain(self):
        exact = TemporalInterval(
            domain=TemporalDomain.TECHNICAL_APPLICABILITY,
            start=date(2026, 1, 1), end=date(2026, 12, 31),
            start_status="known", end_status="known",
            precision=TemporalPrecision.DAY,
        )
        disjoint = TemporalInterval(
            domain=TemporalDomain.TECHNICAL_APPLICABILITY,
            start=date(2030, 1, 1), end=date(2030, 12, 31),
            start_status="known", end_status="known",
            precision=TemporalPrecision.DAY,
        )
        open_ended = TemporalInterval(
            domain=TemporalDomain.TECHNICAL_APPLICABILITY,
            start=date(2026, 1, 1), end=None,
            start_status="known", end_status="unknown",
            precision=TemporalPrecision.DAY,
        )
        self.assertEqual(temporal_overlap(None, exact), TemporalOverlap.UNKNOWN)
        self.assertEqual(temporal_overlap(exact, disjoint), TemporalOverlap.NONE)
        self.assertEqual(temporal_overlap(open_ended, disjoint), TemporalOverlap.POSSIBLE)
        self.assertEqual(temporal_overlap(exact, copy.deepcopy(exact)), TemporalOverlap.CERTAIN)

    def test_r_a_negative_uncertainty_rejected(self):
        with self.assertRaises(ValueError):
            TemporalInterval(
                domain=TemporalDomain.TECHNICAL_APPLICABILITY,
                start=date(2026, 1, 1), end=date(2026, 12, 31),
                start_status="known", end_status="known",
                precision=TemporalPrecision.DAY, start_uncertainty_days=-1,
            )

    def test_r_a_unknown_endpoint_state_rejected(self):
        with self.assertRaises(ValueError):
            TemporalInterval(
                domain=TemporalDomain.TECHNICAL_APPLICABILITY,
                start=date(2026, 1, 1), end=None,
                start_status="bogus", end_status="unknown",
                precision=TemporalPrecision.DAY,
            )

    def test_r_a_non_closed_endpoint_cannot_carry_date(self):
        with self.assertRaises(ValueError):
            TemporalInterval(
                domain=TemporalDomain.TECHNICAL_APPLICABILITY,
                start=date(2026, 1, 1), end=date(2026, 12, 31),
                start_status="known", end_status="unknown",
                precision=TemporalPrecision.DAY,
            )


class FreshnessTests(unittest.TestCase):
    def interval(self, **overrides) -> TemporalInterval:
        values = dict(
            domain=TemporalDomain.TECHNICAL_APPLICABILITY,
            start=date(2026, 1, 1), end=date(2026, 12, 31),
            start_status="known", end_status="known",
            precision=TemporalPrecision.DAY,
            observed_at=date(2026, 1, 1),
            freshness_policy_version="freshness-v1",
        )
        values.update(overrides)
        return TemporalInterval(**values)

    def test_r_a_missing_observed_at_is_not_fresh(self):
        self.assertFalse(self.interval(observed_at=None).is_fresh(CONTEXT))

    def test_r_a_missing_policy_is_not_fresh(self):
        self.assertFalse(self.interval(freshness_policy_version=None).is_fresh(CONTEXT))

    def test_r_a_unknown_policy_rejected(self):
        with self.assertRaises(ValueError):
            self.interval(freshness_policy_version="freshness-unknown")

    def test_r_a_stale_evidence_is_not_fresh(self):
        self.assertFalse(self.interval(observed_at=date(2024, 1, 1)).is_fresh(CONTEXT))

    def test_r_a_fresh_evidence_is_fresh(self):
        self.assertTrue(self.interval(observed_at=date(2026, 1, 1)).is_fresh(CONTEXT))

    def test_r_a_observed_after_knowledge_is_not_fresh(self):
        self.assertFalse(self.interval(observed_at=date(2026, 7, 1)).is_fresh(CONTEXT))

    def test_r_a_replay_is_not_always_fresh(self):
        self.assertFalse(self.interval(observed_at=date(2023, 1, 1)).is_fresh(REPLAY_CONTEXT))
        self.assertTrue(self.interval(observed_at=date(2025, 1, 1)).is_fresh(REPLAY_CONTEXT))

    def test_r_a_no_end_is_not_automatically_fresh(self):
        open_ended = self.interval(
            end=None, end_status="open_confirmed", observed_at=date(2024, 1, 1)
        )
        self.assertFalse(open_ended.is_fresh(CONTEXT))
        fresh_open = self.interval(
            end=None, end_status="open_confirmed", observed_at=date(2026, 1, 1)
        )
        self.assertTrue(fresh_open.is_fresh(CONTEXT))

    def test_r_a_live_context_requires_trusted_clock(self):
        with self.assertRaises(ValueError):
            EvaluationContext(
                effective_date=EFFECTIVE,
                knowledge_as_of=KNOWLEDGE,
                assessment_mode="live",
            )
        with self.assertRaises(ValueError):
            EvaluationContext(
                effective_date=EFFECTIVE,
                knowledge_as_of=date(2026, 5, 1),
                assessment_mode="live",
                trusted_today=KNOWLEDGE,
            )

    def test_r_a_replay_cannot_invent_future_or_equal_trusted_cutoff(self):
        with self.assertRaises(ValueError):
            EvaluationContext(
                effective_date=EFFECTIVE,
                knowledge_as_of=date(2030, 1, 1),
                assessment_mode="historical_replay",
                trusted_today=KNOWLEDGE,
            )
        with self.assertRaises(ValueError):
            EvaluationContext(
                effective_date=EFFECTIVE,
                knowledge_as_of=KNOWLEDGE,
                assessment_mode="historical_replay",
                trusted_today=KNOWLEDGE,
            )
        with self.assertRaises(ValueError):
            EvaluationContext(
                effective_date=EFFECTIVE,
                knowledge_as_of=KNOWLEDGE,
                assessment_mode="historical_replay",
            )

    def test_r_a_replay_with_stale_observed_evidence_is_not_fresh(self):
        stale = self.interval(observed_at=date(2024, 1, 1))
        self.assertFalse(stale.is_fresh(REPLAY_CONTEXT))
        self.assertFalse(self.interval(observed_at=date(2022, 1, 1)).is_fresh(
            EvaluationContext(
                effective_date=date(2024, 6, 1),
                knowledge_as_of=date(2024, 6, 1),
                assessment_mode="historical_replay",
                trusted_today=KNOWLEDGE,
            )
        ))

    def test_r_a_observed_after_trusted_date_is_not_fresh(self):
        context = EvaluationContext(
            effective_date=KNOWLEDGE,
            knowledge_as_of=KNOWLEDGE,
            assessment_mode="live",
            trusted_today=KNOWLEDGE,
        )
        self.assertFalse(self.interval(observed_at=date(2026, 7, 1)).is_fresh(context))


class AssertionReconciliationTests(unittest.TestCase):
    def test_t2_exact_decimal_contradiction_model_y_110_vs_114(self):
        assertions = [
            A("a1", "subject", "continuous_power_kw", 110, "kW", "statutory", "src1"),
            A("a2", "subject", "continuous_power_kw", 114, "kW", "statutory", "src2"),
        ]
        result = reconcile_assertions(assertions, scope=scope_for("continuous_power_kw"))
        self.assertEqual(result["status"], "contradictory")
        self.assertEqual(len(result["contradictory_pairs"]), 1)

    def test_t2_exact_decimal_contradiction_model_3_88_vs_90(self):
        assertions = [
            A("b1", "subject", "continuous_power_kw", 88, "kW", "statutory", "src1"),
            A("b2", "subject", "continuous_power_kw", 90, "kW", "statutory", "src2"),
        ]
        result = reconcile_assertions(assertions, scope=scope_for("continuous_power_kw"))
        self.assertEqual(result["status"], "contradictory")

    def test_t2_semantic_mismatch_mro_vs_statutory_weight(self):
        assertions = [
            A("w1", "subject", "own_weight_kg", 1906, "kg", "mro", "src1"),
            A("w2", "subject", "own_weight_kg", 1906, "kg", "statutory", "src2"),
        ]
        result = reconcile_assertions(assertions, scope=scope_for("own_weight_kg"))
        self.assertEqual(result["status"], "semantic_mismatch")

    def test_t2_within_tolerance_remains_unresolved_without_canonical(self):
        assertions = [
            A("p1", "subject", "range_km", 100, "km", "statutory", "src1"),
            A("p2", "subject", "range_km", 104, "km", "statutory", "src2"),
        ]
        result = reconcile_assertions(assertions, scope=scope_for("range_km"))
        self.assertEqual(result["status"], "unresolved_within_tolerance")
        self.assertIsNone(result["resolved_value"])

    def test_t2_canonical_selection_resolves_within_tolerance(self):
        assertions = [
            A("q1", "subject", "range_km", 100, "km", "statutory", "src1"),
            A("q2", "subject", "range_km", 104, "km", "statutory", "src2"),
        ]
        canonical = CanonicalSelection(
            selection_id="canon-1", subject_id="subject", field="range_km",
            selected_assertion_ids=("q1",), policy_version="range_km-v1",
            reviewer="independent-reviewer", reviewed_at=date(2026, 1, 1),
            selected_value=100, supporting_evidence_ids=("q1", "src1"),
            rationale="reviewed range measurement",
            policy_digest=policy_digest(tolerance_for_field("range_km")),
        )
        result = reconcile_assertions(assertions, canonical=canonical, scope=scope_for("range_km"))
        self.assertEqual(result["status"], "resolved_by_canonical")
        self.assertTrue(result["canonical_valid"])
        self.assertEqual(result["resolved_value"], Decimal("100"))

    def test_t2_canonical_invalidated_by_new_contradictory_evidence(self):
        assertions = [
            A("r1", "subject", "range_km", 100, "km", "statutory", "src1"),
            A("r2", "subject", "range_km", 104, "km", "statutory", "src2"),
            A("r3", "subject", "range_km", 200, "km", "statutory", "src3"),
        ]
        canonical = CanonicalSelection(
            selection_id="canon-2", subject_id="subject", field="range_km",
            selected_assertion_ids=("r1",), policy_version="range_km-v1",
            reviewer="independent-reviewer", reviewed_at=date(2026, 1, 1),
            supporting_evidence_ids=("r1", "src1"),
            rationale="reviewed range measurement",
        )
        result = reconcile_assertions(assertions, canonical=canonical, scope=scope_for("range_km"))
        self.assertEqual(result["status"], "canonical_invalidated")
        self.assertFalse(result["canonical_valid"])
        self.assertIsNone(result["resolved_value"])

    def test_t2_no_selection_by_source_rank_or_id(self):
        assertions = [
            A("z9", "subject", "continuous_power_kw", 110, "kW", "statutory", "src1"),
            A("a1", "subject", "continuous_power_kw", 114, "kW", "statutory", "src2"),
        ]
        result = reconcile_assertions(assertions, scope=scope_for("continuous_power_kw"))
        self.assertEqual(result["status"], "contradictory")
        self.assertIsNone(result["canonical_selection"])

    def test_p0_3_invalid_assertion_values_rejected(self):
        for value in (None, True, False, float("nan"), float("inf")):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    A("x", "subject", "range_km", value, "km", "statutory", "src")

    def test_p0_3_unknown_measurement_semantics_no_agreement(self):
        assertions = [
            A("u1", "subject", "range_km", 1, "km", None, "src1"),
            A("u2", "subject", "range_km", 1, "km", None, "src2"),
        ]
        result = reconcile_assertions(assertions, scope=scope_for("range_km"))
        self.assertNotEqual(result["status"], "identical")
        self.assertEqual(result["status"], "not_comparable")

    def test_p0_3_applicability_filters_different_configurations(self):
        interval_b = TemporalInterval(
            domain=TemporalDomain.TECHNICAL_APPLICABILITY,
            start=date(2027, 1, 1), end=date(2027, 12, 31),
            start_status="known", end_status="known",
            precision=TemporalPrecision.DAY,
            observed_at=date(2026, 1, 1), freshness_policy_version="freshness-v1",
        )
        assertions = [
            A("a", "subject", "range_km", 1, "km", "statutory", "src1"),
            A("b", "subject", "range_km", 1, "km", "statutory", "src2",
              technical_identity="cfg-b", revision="r2", market="DE",
              equipment="sport", temporal=interval_b, permitted_use="analysis"),
        ]
        result = reconcile_assertions(assertions, scope=scope_for("range_km"))
        self.assertNotIn("identical", {pair["status"] for pair in result["pairwise"]})
        self.assertEqual(result["eligible_assertion_ids"], ["a"])
        self.assertEqual(
            [item["assertion_id"] for item in result["ineligible_assertions"]], ["b"]
        )

    def test_p0_3_duplicate_assertion_ids_rejected(self):
        with self.assertRaises(ValueError):
            reconcile_assertions([
                A("same", "subject", "range_km", 1, "km", "statutory", "src1"),
                A("same", "subject", "range_km", 2, "km", "statutory", "src2"),
            ], scope=scope_for("range_km"))

    def test_p1_2_pinned_power_and_weight_are_exact(self):
        self.assertEqual(tolerance_for_field("continuous_power_kw").tolerance, Decimal("0"))
        self.assertEqual(tolerance_for_field("own_weight_kg").tolerance, Decimal("0"))

    def test_p1_2_canonical_retains_selected_value_and_evidence(self):
        assertions = [
            A("e1", "subject", "range_km", 100, "km", "statutory", "src1"),
        ]
        canonical = CanonicalSelection(
            selection_id="canon", subject_id="subject", field="range_km",
            selected_assertion_ids=("e1",), policy_version="range_km-v1",
            reviewer="reviewer", reviewed_at=date(2026, 1, 1),
            selected_value=100, supporting_evidence_ids=("e1", "src1"),
            rationale="reviewed range measurement",
            policy_digest=policy_digest(tolerance_for_field("range_km")),
        )
        result = reconcile_assertions(assertions, canonical=canonical, scope=scope_for("range_km"))
        self.assertEqual(result["canonical_value"], Decimal("100"))
        self.assertEqual(result["supporting_evidence_ids"], ("e1", "src1"))

    def test_p1_2_canonical_cannot_override_contradiction(self):
        assertions = [
            A("a", "subject", "range_km", 100, "km", "statutory", "src1"),
            A("b", "subject", "range_km", 200, "km", "statutory", "src2"),
        ]
        canonical = CanonicalSelection(
            selection_id="canon", subject_id="subject", field="range_km",
            selected_assertion_ids=("a",), policy_version="range_km-v1",
            reviewer="reviewer", reviewed_at=date(2026, 1, 1),
            supporting_evidence_ids=("a", "src1"),
            rationale="reviewed range measurement",
        )
        result = reconcile_assertions(assertions, canonical=canonical, scope=scope_for("range_km"))
        self.assertEqual(result["status"], "canonical_invalidated")
        self.assertIsNone(result["resolved_value"])

    def test_p1_2_permutation_nontransitive_does_not_auto_resolve(self):
        assertions = [
            A("n1", "subject", "range_km", 100, "km", "statutory", "src1"),
            A("n2", "subject", "range_km", 104, "km", "statutory", "src2"),
            A("n3", "subject", "range_km", 108, "km", "statutory", "src3"),
        ]
        result = reconcile_assertions(assertions, scope=scope_for("range_km"))
        self.assertNotEqual(result["status"], "identical")


class ExplicitResolutionScopeTests(unittest.TestCase):
    def test_r_a_missing_scope_component_never_establishes_agreement(self):
        missing_cases = {
            "technical_identity": {"technical_identity": None},
            "revision": {"revision": None},
            "market": {"market": None},
            "equipment": {"equipment": None},
            "temporal": {"temporal": None},
            "evidence_review": {"evidence_review_status": "unreviewed"},
        }
        for label, override in missing_cases.items():
            with self.subTest(component=label):
                left = A("left", "subject", "range_km", 100, "km", "statutory", "src1")
                right = A("right", "subject", "range_km", 100, "km", "statutory", "src2",
                          **override)
                result = reconcile_assertions([left, right], scope=scope_for("range_km"))
                self.assertNotEqual(result["status"], "identical")
                self.assertEqual(result["identical_pairs"], [])
                self.assertIsNone(result["resolved_value"])

    def test_r_a_missing_identity_on_both_sides_is_not_shared_scope(self):
        assertions = [
            A("m1", "subject", "range_km", 100, "km", "statutory", "src1",
              technical_identity=None, revision=None, market=None, equipment=None),
            A("m2", "subject", "range_km", 100, "km", "statutory", "src2",
              technical_identity=None, revision=None, market=None, equipment=None),
        ]
        result = reconcile_assertions(assertions, scope=scope_for("range_km"))
        self.assertNotEqual(result["status"], "identical")
        reasons = {
            reason
            for item in result["ineligible_assertions"]
            for reason in item["reasons"]
        }
        self.assertTrue({"technical_identity_missing", "revision_missing",
                         "market_missing", "equipment_missing"} <= reasons)

    def test_r_a_no_scope_is_not_comparable(self):
        assertions = [
            A("s1", "subject", "range_km", 100, "km", "statutory", "src1"),
            A("s2", "subject", "range_km", 100, "km", "statutory", "src2"),
        ]
        result = reconcile_assertions(assertions)
        self.assertEqual(result["status"], "not_comparable")
        self.assertIsNone(result["resolved_value"])
        self.assertEqual(result["supporting_evidence_ids"], ())

    def test_r_a_possible_temporal_is_not_exact_agreement(self):
        possible = TemporalInterval(
            domain=TemporalDomain.TECHNICAL_APPLICABILITY,
            start=date(2026, 1, 1), end=None,
            start_status="known", end_status="unknown",
            precision=TemporalPrecision.DAY,
            observed_at=date(2026, 1, 1), freshness_policy_version="freshness-v1",
        )
        assertions = [
            A("x1", "subject", "range_km", 100, "km", "statutory", "src1", temporal=possible),
            A("x2", "subject", "range_km", 100, "km", "statutory", "src2"),
        ]
        result = reconcile_assertions(assertions, scope=scope_for("range_km"))
        self.assertNotEqual(result["status"], "identical")
        reasons = {reason for item in result["ineligible_assertions"] for reason in item["reasons"]}
        self.assertIn("temporal_possible_not_certain", reasons)

    def test_r_a_effective_date_outside_interval_is_ineligible(self):
        old = TemporalInterval(
            domain=TemporalDomain.TECHNICAL_APPLICABILITY,
            start=date(2023, 1, 1), end=date(2023, 12, 31),
            start_status="known", end_status="known",
            precision=TemporalPrecision.DAY,
            observed_at=date(2023, 1, 1), freshness_policy_version="freshness-v1",
        )
        result = reconcile_assertions(
            [A("o1", "subject", "range_km", 100, "km", "statutory", "src1", temporal=old)],
            scope=scope_for("range_km"),
        )
        reasons = {reason for item in result["ineligible_assertions"] for reason in item["reasons"]}
        self.assertIn("temporal_not_applicable", reasons)

    def test_r_a_stale_assertion_is_ineligible(self):
        stale = TemporalInterval(
            domain=TemporalDomain.TECHNICAL_APPLICABILITY,
            start=date(2026, 1, 1), end=date(2026, 12, 31),
            start_status="known", end_status="known",
            precision=TemporalPrecision.DAY,
            observed_at=date(2024, 1, 1), freshness_policy_version="freshness-v1",
        )
        result = reconcile_assertions(
            [A("st1", "subject", "range_km", 100, "km", "statutory", "src1", temporal=stale)],
            scope=scope_for("range_km"),
        )
        reasons = {reason for item in result["ineligible_assertions"] for reason in item["reasons"]}
        self.assertIn("temporal_not_fresh", reasons)

    def test_r_a_temporal_domain_mismatch_is_ineligible(self):
        commercial = TemporalInterval(
            domain=TemporalDomain.COMMERCIAL_OFFER,
            start=date(2026, 1, 1), end=date(2026, 12, 31),
            start_status="known", end_status="known",
            precision=TemporalPrecision.DAY,
            observed_at=date(2026, 1, 1), freshness_policy_version="freshness-v1",
        )
        result = reconcile_assertions(
            [A("d1", "subject", "range_km", 100, "km", "statutory", "src1",
               temporal=commercial)],
            scope=scope_for("range_km"),
        )
        reasons = {reason for item in result["ineligible_assertions"] for reason in item["reasons"]}
        self.assertIn("temporal_domain_mismatch", reasons)


class EligibleCanonicalSelectionTests(unittest.TestCase):
    def canonical(self, selected, **overrides) -> CanonicalSelection:
        values = dict(
            selection_id="canonical",
            subject_id="subject",
            field="range_km",
            selected_assertion_ids=(selected,),
            policy_version="range_km-v1",
            policy_digest=policy_digest(tolerance_for_field("range_km")),
            reviewer="independent-reviewer",
            reviewed_at=date(2026, 1, 1),
            supporting_evidence_ids=(selected,),
            rationale="reviewed range measurement",
        )
        values.update(overrides)
        return CanonicalSelection(**values)

    def test_r_b_canonical_cannot_select_restricted_assertion_in_any_permutation(self):
        a = A("a", "subject", "range_km", 100, "km", "statutory", "src1")
        b = A("b", "subject", "range_km", 104, "km", "statutory", "src2")
        c = A("c", "subject", "range_km", 999, "km", "statutory", "src3",
              permitted_use="analysis")
        canonical = self.canonical("c", supporting_evidence_ids=("c", "src3"))
        for permutation in itertools.permutations([a, b, c]):
            with self.subTest(order=[item.assertion_id for item in permutation]):
                result = reconcile_assertions(
                    list(permutation), canonical=canonical, scope=scope_for("range_km")
                )
                self.assertNotIn("c", result["eligible_assertion_ids"])
                self.assertFalse(result["canonical_valid"])
                self.assertIsNone(result["canonical_value"])
                self.assertIsNone(result["resolved_value"])
                self.assertEqual(result["supporting_evidence_ids"], ())
                self.assertNotEqual(result["status"], "resolved_by_canonical")

    def test_r_b_canonical_cannot_select_different_configuration_in_any_permutation(self):
        a = A("a", "subject", "range_km", 100, "km", "statutory", "src1")
        b = A("b", "subject", "range_km", 104, "km", "statutory", "src2")
        c = A("c", "subject", "range_km", 999, "km", "statutory", "src3", market="DE")
        canonical = self.canonical("c", supporting_evidence_ids=("c", "src3"))
        for permutation in itertools.permutations([a, b, c]):
            with self.subTest(order=[item.assertion_id for item in permutation]):
                result = reconcile_assertions(
                    list(permutation), canonical=canonical, scope=scope_for("range_km")
                )
                self.assertNotIn("c", result["eligible_assertion_ids"])
                self.assertIsNone(result["resolved_value"])
                self.assertNotEqual(result["status"], "resolved_by_canonical")

    def test_r_b_ineligible_candidate_does_not_create_contradiction(self):
        assertions = [
            A("a", "subject", "range_km", 100, "km", "statutory", "src1"),
            A("b", "subject", "range_km", 104, "km", "statutory", "src2"),
            A("c", "subject", "range_km", 999, "km", "statutory", "src3", market="DE"),
        ]
        result = reconcile_assertions(assertions, scope=scope_for("range_km"))
        self.assertEqual(result["status"], "unresolved_within_tolerance")
        self.assertEqual(result["contradictory_pairs"], [])

    def test_r_b_canonical_returns_selected_value_and_actual_support(self):
        assertions = [
            A("a", "subject", "range_km", 100, "km", "statutory", "src1"),
            A("b", "subject", "range_km", 104, "km", "statutory", "src2"),
        ]
        canonical = self.canonical("a", supporting_evidence_ids=("a", "src1"))
        canonical = CanonicalSelection(
            selection_id=canonical.selection_id, subject_id=canonical.subject_id,
            field=canonical.field, selected_assertion_ids=canonical.selected_assertion_ids,
            policy_version=canonical.policy_version,
            policy_digest=policy_digest(tolerance_for_field("range_km")),
            reviewer=canonical.reviewer, reviewed_at=canonical.reviewed_at,
            supporting_evidence_ids=canonical.supporting_evidence_ids,
            selected_value=canonical.selected_value, rationale=canonical.rationale,
        )
        result = reconcile_assertions(assertions, canonical=canonical, scope=scope_for("range_km"))
        self.assertEqual(result["status"], "resolved_by_canonical")
        self.assertEqual(result["resolved_value"], Decimal("100"))
        self.assertEqual(result["supporting_evidence_ids"], ("a", "src1"))

    def test_r_b_canonical_support_must_be_actual_evidence(self):
        assertions = [A("a", "subject", "range_km", 100, "km", "statutory", "src1")]
        canonical = self.canonical("a", supporting_evidence_ids=("a", "invented"))
        result = reconcile_assertions(assertions, canonical=canonical, scope=scope_for("range_km"))
        self.assertFalse(result["canonical_valid"])
        self.assertTrue(any(reason.startswith("unsupported_evidence")
                            for reason in result["canonical_reasons"]))
        self.assertIsNone(result["resolved_value"])

    def test_r_b_canonical_selected_assertion_must_be_eligible(self):
        assertions = [
            A("a", "subject", "range_km", 100, "km", "statutory", "src1"),
            A("c", "subject", "range_km", 999, "km", "statutory", "src3",
              permitted_use="analysis"),
        ]
        canonical = self.canonical("c", supporting_evidence_ids=("c", "src3"))
        result = reconcile_assertions(assertions, canonical=canonical, scope=scope_for("range_km"))
        self.assertFalse(result["canonical_valid"])
        self.assertTrue(any(reason.startswith("ineligible_selected_assertion")
                            for reason in result["canonical_reasons"]))

    def test_r_b_canonical_policy_must_be_pinned(self):
        assertions = [A("a", "subject", "range_km", 100, "km", "statutory", "src1")]
        canonical = self.canonical("a", policy_version="exact-v1",
                                   supporting_evidence_ids=("a", "src1"))
        result = reconcile_assertions(assertions, canonical=canonical, scope=scope_for("range_km"))
        self.assertFalse(result["canonical_valid"])
        self.assertIn("wrong_tolerance_policy", result["canonical_reasons"])

    def test_r_b_canonical_requires_reviewer_and_rationale(self):
        assertions = [A("a", "subject", "range_km", 100, "km", "statutory", "src1")]
        canonical = self.canonical("a", reviewer="", rationale="")
        result = reconcile_assertions(assertions, canonical=canonical, scope=scope_for("range_km"))
        self.assertFalse(result["canonical_valid"])
        self.assertIn("missing_reviewer", result["canonical_reasons"])
        self.assertIn("missing_rationale", result["canonical_reasons"])

    def test_r_b_canonical_selected_value_is_normalized(self):
        assertions = [A("a", "subject", "range_km", 100, "km", "statutory", "src1")]
        canonical = self.canonical("a", selected_value=100)
        canonical = CanonicalSelection(
            selection_id=canonical.selection_id, subject_id=canonical.subject_id,
            field=canonical.field, selected_assertion_ids=canonical.selected_assertion_ids,
            policy_version=canonical.policy_version,
            policy_digest=policy_digest(tolerance_for_field("range_km")),
            reviewer=canonical.reviewer, reviewed_at=canonical.reviewed_at,
            supporting_evidence_ids=canonical.supporting_evidence_ids,
            selected_value=canonical.selected_value, rationale=canonical.rationale,
        )
        result = reconcile_assertions(assertions, canonical=canonical, scope=scope_for("range_km"))
        self.assertTrue(result["canonical_valid"])
        self.assertEqual(result["resolved_value"], Decimal("100"))
        self.assertIsInstance(result["resolved_value"], Decimal)

    def test_r_b_canonical_nonunique_selected_values_rejected(self):
        assertions = [
            A("a", "subject", "range_km", 100, "km", "statutory", "src1"),
            A("b", "subject", "range_km", 104, "km", "statutory", "src2"),
        ]
        canonical = CanonicalSelection(
            selection_id="canonical", subject_id="subject", field="range_km",
            selected_assertion_ids=("a", "b"), policy_version="range_km-v1",
            reviewer="independent-reviewer", reviewed_at=date(2026, 1, 1),
            supporting_evidence_ids=("a", "b"),
            rationale="reviewed range measurement",
        )
        result = reconcile_assertions(assertions, canonical=canonical, scope=scope_for("range_km"))
        self.assertFalse(result["canonical_valid"])
        self.assertIn("non_unique_selected_value", result["canonical_reasons"])

    def test_r_b_permutations_are_deterministic(self):
        assertions = [
            A("n1", "subject", "range_km", 100, "km", "statutory", "src1"),
            A("n2", "subject", "range_km", 104, "km", "statutory", "src2"),
            A("n3", "subject", "range_km", 108, "km", "statutory", "src3"),
        ]
        observed = set()
        for permutation in itertools.permutations(assertions):
            result = reconcile_assertions(list(permutation), scope=scope_for("range_km"))
            observed.add(tuple(
                (pair["left_id"], pair["right_id"], pair["status"])
                for pair in result["pairwise"]
            ))
        self.assertEqual(len(observed), 1)

    def test_r_b_tolerance_tables_are_immutable(self):
        import resolver

        with self.assertRaises(TypeError):
            resolver._FIELD_POLICIES["range_km"] = None
        with self.assertRaises(TypeError):
            resolver.FIELD_TOLERANCE_POLICIES["range_km"] = None
        with self.assertRaises(TypeError):
            resolver.TOLERANCE_POLICIES["range_km-v1"] = None
        self.assertEqual(tolerance_for_field("range_km", "km").tolerance, Decimal("5"))

    def test_r_b_canonical_must_cite_explicit_support(self):
        assertions = [A("a", "subject", "range_km", 100, "km", "statutory", "src1")]
        canonical = CanonicalSelection(
            selection_id="canonical", subject_id="subject", field="range_km",
            selected_assertion_ids=("a",), policy_version="range_km-v1",
            reviewer="independent-reviewer", reviewed_at=date(2026, 1, 1),
            rationale="reviewed range measurement",
        )
        result = reconcile_assertions(assertions, canonical=canonical, scope=scope_for("range_km"))
        self.assertFalse(result["canonical_valid"])
        self.assertIn("missing_supporting_evidence", result["canonical_reasons"])

    def test_r_b_unit_is_bound_to_tolerance_policy(self):
        self.assertEqual(tolerance_for_field("range_km", "kg").tolerance, Decimal("0"))
        assertions = [
            A("u1", "subject", "range_km", 100, "kg", "statutory", "src1"),
            A("u2", "subject", "range_km", 104, "kg", "statutory", "src2"),
        ]
        result = reconcile_assertions(assertions, scope=scope_for("range_km"))
        self.assertNotIn("within_tolerance", {pair["status"] for pair in result["pairwise"]})

    def test_r_b_textual_codes_keep_leading_zeros(self):
        assertions = [
            A("t1", "subject", "variant_code", "0012", "code", "oem", "src1"),
            A("t2", "subject", "variant_code", "12", "code", "oem", "src2"),
        ]
        self.assertEqual(assertions[0].normalized_value(), "0012")
        self.assertEqual(assertions[1].normalized_value(), "12")
        result = reconcile_assertions(assertions, scope=scope_for("variant_code"))
        self.assertEqual(result["status"], "contradictory")

    def test_r_b_nonnumeric_string_rejected_for_numeric_field(self):
        with self.assertRaises(ValueError):
            A("bad", "subject", "range_km", "not-a-number", "km", "statutory", "src")

    def test_r_b_container_value_rejected(self):
        for value in ([1], {"value": 1}, (1,), {1}):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    A("bad", "subject", "range_km", value, "km", "statutory", "src")


class IndependentStatusDomainTests(unittest.TestCase):
    def test_t3_commercial_visibility_independent_of_financial_readiness(self):
        status = make_status(
            technical_identity_confidence=TechnicalIdentityConfidence.PROVISIONAL,
            user_assumptions_available=False,
        )
        self.assertEqual(status.commercial_visibility, CommercialVisibility.VISIBLE)
        self.assertEqual(status.financial_readiness, FinancialReadiness.BLOCKED_UNRESOLVED_IDENTITY)

    def test_t3_acquisition_mode_independent_of_calculation_scope(self):
        for acquisition in (AcquisitionMode.NEW, AcquisitionMode.USED):
            for scope in (CalculationScope.OPERATING_ONLY, CalculationScope.FULL_OWNERSHIP):
                status = make_status(acquisition_mode=acquisition, calculation_scope=scope)
                self.assertEqual(status.acquisition_mode, acquisition)
                self.assertEqual(status.calculation_scope, scope)

    def test_t3_missing_optional_battery_capacity(self):
        status = make_status(
            optional_inputs_missing=frozenset({"battery_capacity_kwh"}),
        )
        self.assertEqual(status.financial_readiness, FinancialReadiness.READY)
        self.assertIn("battery_capacity_kwh", status.optional_inputs_missing)

    def test_t3_restricted_rights_block_financial_calculation(self):
        status = make_status(rights_ok=False)
        self.assertEqual(status.financial_readiness, FinancialReadiness.BLOCKED_RIGHTS)
        self.assertEqual(status.commercial_visibility, CommercialVisibility.VISIBLE)

    def test_t3_multiple_same_name_technical_configurations_unresolved(self):
        assertions = [
            A("c1", "subject", "continuous_power_kw", 110, "kW", "statutory", "src1"),
            A("c2", "subject", "continuous_power_kw", 114, "kW", "statutory", "src2"),
        ]
        result = reconcile_assertions(assertions, scope=scope_for("continuous_power_kw"))
        status = make_status(
            technical_identity_confidence=TechnicalIdentityConfidence.PROVISIONAL,
            user_assumptions_available=False,
        )
        self.assertEqual(result["status"], "contradictory")
        self.assertEqual(status.financial_readiness, FinancialReadiness.BLOCKED_UNRESOLVED_IDENTITY)

    def test_t3_used_2023_vehicle_purchased_2026(self):
        interval = TemporalInterval(
            domain=TemporalDomain.PRODUCTION,
            start=date(2023, 1, 1), end=date(2023, 12, 31),
            start_status="known", end_status="known",
            precision=TemporalPrecision.DAY,
        )
        status = make_status(
            acquisition_mode=AcquisitionMode.USED,
            calculation_scope=CalculationScope.FULL_OWNERSHIP,
            technical_identity_confidence=TechnicalIdentityConfidence.VERIFIED_EXACT,
            user_assumptions_available=True,
        )
        self.assertEqual(interval.classify(date(2026, 1, 1)), Applicability.NONE)
        self.assertEqual(status.acquisition_mode, AcquisitionMode.USED)
        self.assertEqual(status.calculation_scope, CalculationScope.FULL_OWNERSHIP)
        self.assertTrue(status.can_calculate_assumption())


class FinancialHandoffTests(unittest.TestCase):
    def run_handoff(self, payload=None, status=None, binding=None, assumption=True, engine=None):
        return financial_handoff(
            status or make_status(),
            scenario_payload=tesla_scenario() if payload is None else payload,
            binding=TESLA_BINDING if binding is None else binding,
            assumption=assumption,
            engine=engine,
        )

    def test_stage_c_financial_handoff_assumption_scenario_37009_80(self):
        result = self.run_handoff(engine=SpyEngine())
        self.assertEqual(result["status"], "ready")
        self.assertEqual(result["calculation_mode"], "assumption_scenario")
        self.assertFalse(result["verified_calculation"])
        self.assertEqual(result["input_provenance"], "user_assumption")
        self.assertEqual(result["ownership_cost_eur"], Decimal("37009.80"))
        self.assertFalse(result["global_promotion"])
        self.assertFalse(make_status().can_calculate_verified())

    def test_stage_c_unresolved_vehicle_not_verified_calculation(self):
        status = make_status(
            subject_id="unresolved",
            technical_identity_confidence=TechnicalIdentityConfidence.PROVISIONAL,
            user_assumptions_available=False,
        )
        result = financial_handoff(status)
        self.assertEqual(result["status"], "blocked")
        self.assertFalse(result["verified_calculation"])

    def test_p0_1_spy_engine_not_invoked_for_blocked_mode(self):
        spy = SpyEngine(valid_engine_response())
        status = make_status(user_assumptions_available=False)
        result = self.run_handoff(status=status, assumption=False, engine=spy)
        self.assertEqual(result["status"], "blocked")
        self.assertEqual(spy.calls, [])

    def test_p0_2_cross_vehicle_payload_does_not_verify(self):
        status = make_status(subject_id="vehicle-a")
        binding = ScenarioBinding("vehicle-a", AcquisitionMode.NEW,
                                  date(2027, 1, 1), date(2027, 1, 1))
        result = self.run_handoff(status=status, binding=binding, engine=SpyEngine())
        self.assertEqual(result["status"], "blocked")
        self.assertFalse(result["verified_calculation"])
        self.assertIsNone(result["ownership_cost_eur"])

    def test_p0_2_manual_estimate_promotion_blocked(self):
        payload = tesla_scenario()
        payload["provenance"] = {"confidence": "VERIFIED"}
        result = self.run_handoff(payload=payload, engine=SpyEngine())
        self.assertFalse(result["verified_calculation"])
        self.assertFalse(result["global_promotion"])

    def test_r_c_subject_must_not_conflict_between_payload_locations(self):
        payload = tesla_scenario()
        payload["identity"]["subject_id"] = "other-vehicle"
        spy = SpyEngine(valid_engine_response())
        result = self.run_handoff(payload=payload, engine=spy)
        self.assertEqual(result["status"], "blocked")
        self.assertIn("scenario_subject_conflict", result["blocked_reasons"])
        self.assertEqual(spy.calls, [])

    def test_r_c_no_caller_required_input_profile(self):
        status = make_status()
        self.assertFalse(hasattr(status, "required_inputs"))
        self.assertFalse(hasattr(status, "provided_inputs"))
        with self.assertRaises(TypeError):
            VehicleStatus(
                subject_id="tesla-model-y",
                commercial_visibility=CommercialVisibility.VISIBLE,
                technical_identity_confidence=TechnicalIdentityConfidence.PROVISIONAL,
                acquisition_mode=AcquisitionMode.NEW,
                calculation_scope=CalculationScope.FULL_OWNERSHIP,
                required_inputs=frozenset(),
                user_assumptions_available=True,
            )

    def test_r_c_empty_payload_blocks_even_with_assumptions(self):
        spy = SpyEngine(valid_engine_response())
        result = self.run_handoff(payload={}, engine=spy)
        self.assertEqual(result["status"], "blocked")
        self.assertEqual(spy.calls, [])
        self.assertTrue(any(reason.startswith("missing_scenario_inputs")
                            for reason in result["blocked_reasons"]))

    def test_r_c_each_missing_required_input_blocks(self):
        for name in sorted(ENGINE_REQUIRED_SCENARIO_INPUTS):
            with self.subTest(input=name):
                payload = tesla_scenario()
                del payload[name]
                spy = SpyEngine(valid_engine_response())
                result = self.run_handoff(payload=payload, engine=spy)
                self.assertEqual(result["status"], "blocked")
                self.assertEqual(spy.calls, [])

    def test_r_c_payload_contents_are_validated(self):
        cases = {
            "gross_price_eur": True,
            "own_weight_kg": float("nan"),
            "maximum_mass_kg": 0,
            "continuous_power_kw": "110",
            "consumption_kwh_100km": float("inf"),
            "country": "ZZ",
            "registration_date": "not-a-date",
            "annual_km": "15000",
            "years": True,
            "identity": [],
            "electricity_tariff": float("nan"),
            "finance": "cash",
        }
        for name, value in cases.items():
            with self.subTest(input=name, value=value):
                payload = tesla_scenario()
                payload[name] = value
                spy = SpyEngine(valid_engine_response())
                result = self.run_handoff(payload=payload, engine=spy)
                self.assertEqual(result["status"], "blocked")
                self.assertEqual(spy.calls, [])

    def test_r_c_cross_subject_payload_rejected(self):
        status = make_status(subject_id="vehicle-a")
        binding = ScenarioBinding("vehicle-a", AcquisitionMode.NEW,
                                  date(2027, 1, 1), date(2027, 1, 1))
        spy = SpyEngine(valid_engine_response())
        result = self.run_handoff(status=status, binding=binding, engine=spy)
        self.assertEqual(result["status"], "blocked")
        self.assertIn("scenario_subject_mismatch", result["blocked_reasons"])
        self.assertEqual(spy.calls, [])

    def test_r_c_binding_must_match_status(self):
        wrong_subject = ScenarioBinding("other-subject", AcquisitionMode.NEW,
                                        date(2027, 1, 1), date(2027, 1, 1))
        spy = SpyEngine(valid_engine_response())
        result = self.run_handoff(binding=wrong_subject, engine=spy)
        self.assertEqual(result["status"], "blocked")
        self.assertIn("scenario_binding_subject_mismatch", result["blocked_reasons"])
        self.assertEqual(spy.calls, [])

        used_status = make_status(acquisition_mode=AcquisitionMode.USED)
        spy = SpyEngine(valid_engine_response())
        result = self.run_handoff(status=used_status, binding=TESLA_BINDING, engine=spy)
        self.assertEqual(result["status"], "blocked")
        self.assertIn("scenario_binding_acquisition_mode_mismatch", result["blocked_reasons"])
        self.assertEqual(spy.calls, [])

    def test_r_c_used_requires_ownership_and_rejects_impossible_order(self):
        used_status = make_status(acquisition_mode=AcquisitionMode.USED)
        payload = tesla_scenario()
        payload.update(registration_date="2023-06-01", ownership_start="2026-12-09")
        del payload["ownership_start"]
        spy = SpyEngine(valid_engine_response())
        result = self.run_handoff(status=used_status, payload=payload,
                                  binding=USED_BINDING, engine=spy)
        self.assertEqual(result["status"], "blocked")
        self.assertIn("missing_ownership_start_for_used_acquisition",
                      result["blocked_reasons"])
        self.assertEqual(spy.calls, [])

        payload = tesla_scenario()
        payload.update(registration_date="2023-06-01", ownership_start="2022-01-01")
        spy = SpyEngine(valid_engine_response())
        result = self.run_handoff(status=used_status, payload=payload,
                                  binding=USED_BINDING, engine=spy)
        self.assertEqual(result["status"], "blocked")
        self.assertIn("ownership_before_registration", result["blocked_reasons"])
        self.assertEqual(spy.calls, [])

    def test_r_c_new_rejects_historical_ownership(self):
        payload = tesla_scenario()
        payload["ownership_start"] = "2025-01-01"
        spy = SpyEngine(valid_engine_response())
        result = self.run_handoff(payload=payload, engine=spy)
        self.assertEqual(result["status"], "blocked")
        self.assertIn("new_acquisition_ownership_mismatch", result["blocked_reasons"])
        self.assertEqual(spy.calls, [])
        with self.assertRaises(ValueError):
            ScenarioBinding("tesla-model-y", AcquisitionMode.NEW,
                            date(2027, 1, 1), date(2026, 1, 1))

    def test_r_c_assumption_requires_explicit_consent(self):
        spy = SpyEngine(valid_engine_response())
        result = self.run_handoff(assumption=False, engine=spy)
        self.assertEqual(result["status"], "blocked")
        self.assertIn("verified_execution_disabled_in_phase5a_prototype",
                      result["blocked_reasons"])
        self.assertEqual(spy.calls, [])

    def test_r_c_assumption_requires_status_availability(self):
        status = make_status(user_assumptions_available=False)
        spy = SpyEngine(valid_engine_response())
        result = self.run_handoff(status=status, assumption=True, engine=spy)
        self.assertEqual(result["status"], "blocked")
        self.assertIn("user_assumptions_not_available", result["blocked_reasons"])
        self.assertEqual(spy.calls, [])

    def test_r_c_operating_only_explicitly_blocked(self):
        status = make_status(calculation_scope=CalculationScope.OPERATING_ONLY)
        spy = SpyEngine(valid_engine_response())
        result = self.run_handoff(status=status, engine=spy)
        self.assertEqual(result["status"], "blocked")
        self.assertIn("operating_only_execution_unsupported", result["blocked_reasons"])
        self.assertEqual(spy.calls, [])

    def test_r_c_restricted_rights_blocked(self):
        status = make_status(rights_ok=False)
        spy = SpyEngine(valid_engine_response())
        result = self.run_handoff(status=status, engine=spy)
        self.assertEqual(result["status"], "blocked")
        self.assertIn("financial_readiness=blocked_rights", result["blocked_reasons"])
        self.assertEqual(spy.calls, [])

    def test_r_c_no_acquisition_or_scope_override_parameters(self):
        with self.assertRaises(TypeError):
            financial_handoff(
                make_status(),
                scenario_payload=tesla_scenario(),
                binding=TESLA_BINDING,
                assumption=True,
                acquisition_mode=AcquisitionMode.NEW,
            )

    def test_r_c_used_scenario_forwards_ownership_start(self):
        used_status = make_status(acquisition_mode=AcquisitionMode.USED)
        payload = tesla_scenario()
        payload.update(registration_date="2023-06-01", ownership_start="2026-12-09")
        result = self.run_handoff(status=used_status, payload=payload,
                                  binding=USED_BINDING, engine=SpyEngine())
        self.assertEqual(result["status"], "ready")
        self.assertEqual(result["engine_result"]["tco"]["ownership_start"], "2026-12-09")
        self.assertEqual(result["engine_result"]["tco"]["first_registration_date"], "2023-06-01")
        self.assertFalse(result["verified_calculation"])

    def test_r_c_optional_input_missing_does_not_block(self):
        status = make_status(optional_inputs_missing=frozenset({"battery_capacity_kwh"}))
        spy = SpyEngine()
        result = self.run_handoff(status=status, engine=spy)
        self.assertEqual(result["status"], "ready")
        self.assertEqual(len(spy.calls), 1)


class EngineResponseValidationTests(unittest.TestCase):
    def run_response(self, response, engine=None):
        return financial_handoff(
            make_status(),
            scenario_payload=tesla_scenario(),
            binding=TESLA_BINDING,
            assumption=True,
            engine=engine or (lambda payload: response),
        )

    def assert_blocked_invalid(self, response, prefix="invalid_engine"):
        result = self.run_response(response)
        self.assertEqual(result["status"], "blocked")
        self.assertIsNone(result["ownership_cost_eur"])
        self.assertIsNone(result["engine_result"])
        self.assertTrue(any(reason.startswith(prefix)
                            for reason in result["blocked_reasons"]),
                        result["blocked_reasons"])
        return result

    def test_r_d_malformed_structures_rejected(self):
        responses = [
            {},
            {"estimate": True},
            response_with("tco"),
            response_with("finance"),
            response_with("tco.inputs"),
            response_with("finance.totals"),
            response_with("finance.components"),
            response_with("assumptions"),
            response_with("tco", []),
            response_with("finance", []),
        ]
        for response in responses:
            with self.subTest(response=response):
                self.assert_blocked_invalid(response)

    def test_r_d_incorrect_estimate_label_rejected(self):
        for value in (False, 1, "true", None):
            with self.subTest(value=value):
                self.assert_blocked_invalid(response_with("estimate", value))

    def test_r_d_incorrect_provenance_rejected(self):
        for path, value in (
            ("tco.variant_id", "catalogue-variant"),
            ("tco.data_confidence", "VERIFIED"),
            ("tco.first_registration_date_source", "catalogue"),
        ):
            with self.subTest(path=path):
                self.assert_blocked_invalid(
                    response_with(path, value), prefix="invalid_engine_provenance"
                )

    def test_r_d_scenario_receipt_must_match_handoff(self):
        for path, value in (
            ("tco.scenario_registration_date", "2027-01-02"),
            ("tco.first_registration_date", "2027-01-02"),
            ("tco.ownership_start", "2027-01-02"),
            ("tco.inputs.years", 4),
            ("tco.inputs.annual_km", 1000),
            ("assumptions.registration_date", "2027-01-02"),
            ("finance.horizon_months", 12),
        ):
            with self.subTest(path=path):
                self.assert_blocked_invalid(
                    response_with(path, value), prefix="invalid_engine_receipt"
                )

    def test_r_d_nonfinite_or_mislabelled_numeric_cents_rejected(self):
        for path, value in (
            ("tco.total_5y_eur", float("nan")),
            ("tco.total_5y_eur", float("inf")),
            ("tco.total_5y_eur", True),
            ("tco.total_5y_eur", "13039.8"),
            ("finance.totals.economic_cost_cents", float("nan")),
            ("finance.totals.economic_cost_cents", float("inf")),
            ("finance.totals.economic_cost_cents", 3700980.0),
            ("finance.totals.economic_cost_cents", True),
            ("finance.totals.economic_cost_cents", "3700980"),
            ("finance.totals.economic_cost_cents", -1),
            ("finance.totals.cash_flow_cents", float("nan")),
            ("finance.components.operating", float("nan")),
            ("finance.components.operating", True),
            ("finance.components.operating", 1),
        ):
            with self.subTest(path=path, value=value):
                self.assert_blocked_invalid(response_with(path, value))

    def test_r_d_missing_variant_id_field_rejected(self):
        response = valid_engine_response()
        del response["tco"]["variant_id"]
        self.assert_blocked_invalid(response, prefix="invalid_engine_provenance")

    def test_r_d_inconsistent_and_negative_totals_rejected(self):
        cases = (
            (response_with("finance.totals.economic_cost_cents", 0), "invalid_engine_receipt"),
            (response_with("finance.totals.economic_cost_cents", 1), "invalid_engine_receipt"),
            (response_with("finance.totals.cash_flow_cents", -999999999), "invalid_engine_response"),
            (response_with("finance.totals.cash_flow_cents", 0), "invalid_engine_receipt"),
        )
        for response, prefix in cases:
            with self.subTest(response=response):
                self.assert_blocked_invalid(response, prefix=prefix)

    def test_r_d_boolean_receipt_fields_rejected(self):
        def one_response(response):
            return response

        payload = tesla_scenario()
        payload["years"] = 1
        payload["annual_km"] = 1
        response = valid_engine_response()
        response["tco"]["inputs"] = {"years": True, "annual_km": True}
        response["finance"]["horizon_months"] = 12
        result = financial_handoff(
            make_status(),
            scenario_payload=payload,
            binding=ScenarioBinding("tesla-model-y", AcquisitionMode.NEW,
                                    date(2027, 1, 1), date(2027, 1, 1)),
            assumption=True,
            engine=lambda p: response,
        )
        self.assertEqual(result["status"], "blocked")
        self.assertIn("invalid_engine_response", result["blocked_reasons"])

    def test_r_d_validated_cost_is_reported_not_reread(self):
        class TrickyMapping(dict):
            def __getitem__(self, key):
                if key == "economic_cost_cents":
                    return -100
                return super().__getitem__(key)

        response = valid_engine_response()
        response["finance"]["totals"] = TrickyMapping(response["finance"]["totals"])
        result = self.run_response(response)
        self.assertEqual(result["status"], "ready")
        self.assertEqual(result["ownership_cost_eur"], Decimal("37009.80"))

    def test_r_d_int_subclass_cents_cannot_lie_about_sign(self):
        class Evil(int):
            def __lt__(self, other):
                return False

            def __ge__(self, other):
                return True

            def __ne__(self, other):
                return False

        response = valid_engine_response()
        response["finance"]["totals"] = {
            "economic_cost_cents": Evil(-100),
            "cash_flow_cents": Evil(-100),
        }
        self.assert_blocked_invalid(response)

    def test_r_d_stateful_get_cannot_change_reported_cost(self):
        class StatefulTotals(dict):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, **kwargs)
                self.reads = 0

            def get(self, key, default=None):
                if key == "economic_cost_cents":
                    self.reads += 1
                    return 3700980 if self.reads == 1 else -100
                return super().get(key, default)

        response = valid_engine_response()
        response["finance"]["totals"] = StatefulTotals(response["finance"]["totals"])
        result = self.run_response(response)
        self.assertEqual(result["status"], "ready")
        self.assertEqual(result["ownership_cost_eur"], Decimal("37009.80"))

    def test_r_d_uncopyable_payload_is_blocked(self):
        import threading

        payload = tesla_scenario()
        payload["note"] = threading.Lock()
        spy = SpyEngine(valid_engine_response())
        result = financial_handoff(
            make_status(),
            scenario_payload=payload,
            binding=TESLA_BINDING,
            assumption=True,
            engine=spy,
        )
        self.assertEqual(result["status"], "blocked")
        self.assertEqual(spy.calls, [])
        self.assertIn("uncopyable_scenario_payload", result["blocked_reasons"])

    def test_r_d_engine_cannot_mutate_validated_baseline(self):
        def mutating_engine(payload):
            payload["finance"]["resale_cents"] = 1
            payload["years"] = 99
            return valid_engine_response()

        result = self.run_response({}, engine=mutating_engine)
        self.assertEqual(result["status"], "ready")
        self.assertEqual(result["ownership_cost_eur"], Decimal("37009.80"))

    def test_r_d_engine_exception_is_sanitized(self):
        def failing_engine(payload):
            raise ValueError("secret internal detail")

        result = self.run_response({}, engine=failing_engine)
        self.assertEqual(result["status"], "blocked")
        self.assertEqual(result["blocked_reasons"], ["engine_rejected_request"])
        self.assertNotIn("secret", str(result))

    def test_r_d_unlabelled_callback_result_rejected(self):
        self.assert_blocked_invalid(object())

    def test_r_d_valid_response_accepted_without_promotion(self):
        result = self.run_response(valid_engine_response())
        self.assertEqual(result["status"], "ready")
        self.assertFalse(result["verified_calculation"])
        self.assertFalse(result["global_promotion"])
        self.assertEqual(result["engine_result"]["tco"]["variant_id"], None)
        self.assertEqual(result["ownership_cost_eur"], Decimal("37009.80"))

    def test_r_d_actual_engine_tesla_regression(self):
        result = self.run_response({}, engine=SpyEngine())
        self.assertEqual(result["status"], "ready")
        self.assertEqual(result["ownership_cost_eur"], Decimal("37009.80"))
        self.assertFalse(result["verified_calculation"])
        self.assertFalse(result["global_promotion"])
        self.assertIsNone(result["engine_result"]["tco"]["variant_id"])


class ResidualCorrectionTests(unittest.TestCase):
    def mixed_assertions(self):
        return [
            A("m1", "subject", "continuous_power_kw", 110, "kW", "statutory", "src1",
              evidence_review_status="reviewed", permitted_use="calculation"),
            A("m2", "subject", "continuous_power_kw", 114, "kW", "statutory", "src2",
              evidence_review_status="approved", permitted_use="all"),
        ]

    def canonical(self):
        return CanonicalSelection(
            selection_id="mixed-canonical",
            subject_id="subject",
            field="continuous_power_kw",
            selected_assertion_ids=("m1",),
            policy_version="continuous_power_kw-exact-v1",
            reviewer="independent-reviewer",
            reviewed_at=date(2026, 1, 1),
            supporting_evidence_ids=("m1", "src1"),
            rationale="attempted promotion of one mixed-status assertion",
        )

    def test_mixed_eligible_review_and_use_still_contradict(self):
        for permutation in itertools.permutations(self.mixed_assertions()):
            with self.subTest(order=[item.assertion_id for item in permutation]):
                result = reconcile_assertions(
                    list(permutation), scope=scope_for("continuous_power_kw")
                )
                self.assertEqual(result["status"], "contradictory")
                self.assertEqual(len(result["contradictory_pairs"]), 1)
                self.assertEqual(result["not_applicable_pairs"], [])
                self.assertEqual(result["eligible_assertion_ids"], ["m1", "m2"])

    def test_mixed_eligible_review_and_use_block_canonical(self):
        for permutation in itertools.permutations(self.mixed_assertions()):
            with self.subTest(order=[item.assertion_id for item in permutation]):
                result = reconcile_assertions(
                    list(permutation), canonical=self.canonical(),
                    scope=scope_for("continuous_power_kw"),
                )
                self.assertEqual(result["status"], "canonical_invalidated")
                self.assertFalse(result["canonical_valid"])
                self.assertIsNone(result["resolved_value"])

    def test_mixed_review_identical_positive_control(self):
        assertions = [
            A("i1", "subject", "continuous_power_kw", 110, "kW", "statutory", "src1",
              evidence_review_status="reviewed", permitted_use="calculation"),
            A("i2", "subject", "continuous_power_kw", 110, "kW", "statutory", "src2",
              evidence_review_status="verified", permitted_use="all"),
        ]
        result = reconcile_assertions(assertions, scope=scope_for("continuous_power_kw"))
        self.assertEqual(result["status"], "identical")
        self.assertEqual(result["resolved_value"], Decimal("110"))
        self.assertEqual(result["supporting_evidence_ids"], ("i1", "i2", "src1", "src2"))

    def test_open_confirmed_coarse_start_is_not_certain(self):
        interval = TemporalInterval(
            domain=TemporalDomain.TECHNICAL_APPLICABILITY,
            start=date(2026, 3, 1), end=None,
            start_status=EndpointState.CLOSED,
            end_status=EndpointState.OPEN_CONFIRMED,
            precision=TemporalPrecision.MONTH,
            observed_at=date(2026, 6, 1),
            freshness_policy_version="freshness-v1",
        )
        self.assertEqual(interval.classify(date(2026, 3, 15)), Applicability.POSSIBLE)
        self.assertEqual(interval.classify(date(2026, 6, 1)), Applicability.POSSIBLE)

    def test_open_confirmed_exact_start_remains_certain_through_observation(self):
        interval = TemporalInterval(
            domain=TemporalDomain.TECHNICAL_APPLICABILITY,
            start=date(2026, 3, 1), end=None,
            start_status=EndpointState.CLOSED,
            end_status=EndpointState.OPEN_CONFIRMED,
            precision=TemporalPrecision.DAY,
            observed_at=date(2026, 6, 1),
            freshness_policy_version="freshness-v1",
        )
        self.assertEqual(interval.classify(date(2026, 4, 1)), Applicability.CERTAIN)
        self.assertEqual(interval.classify(date(2026, 7, 1)), Applicability.POSSIBLE)

    def test_unsupported_open_start_boundary_rejected(self):
        with self.assertRaises(ValueError):
            TemporalInterval(
                domain=TemporalDomain.TECHNICAL_APPLICABILITY,
                start=None, end=date(2026, 12, 31),
                start_status=EndpointState.OPEN_CONFIRMED,
                end_status=EndpointState.CLOSED,
                precision=TemporalPrecision.DAY,
            )


class T4ToT9ContractTests(unittest.TestCase):
    def test_t4_legacy_presumed_never_authorizes_verified_calculation(self):
        record = preserve_legacy_scenario(
            "legacy-fixture-001",
            {"identity": {"make": "Synthetic", "model": "Legacy"}, "gross_price_eur": 41000},
            {"economic_cost_cents": 3600000, "verified_calculation": False},
        )
        self.assertEqual(record.classification, TechnicalIdentityConfidence.LEGACY_PRESUMED)
        self.assertFalse(record.verified_authorized)
        self.assertEqual(len(record.input_digest), 64)
        self.assertEqual(len(record.output_digest), 64)
        status = make_status(technical_identity_confidence=record.classification,
                             user_assumptions_available=True)
        spy = SpyEngine(valid_engine_response())
        result = financial_handoff(
            status, scenario_payload=tesla_scenario(), binding=TESLA_BINDING,
            assumption=True, engine=spy,
        )
        self.assertEqual(result["status"], "blocked")
        self.assertIn("financial_readiness=blocked_unresolved_identity",
                      result["blocked_reasons"])
        self.assertEqual(spy.calls, [])

    def test_t5_registries_are_pinned_and_immutable(self):
        import resolver

        digest = all_registries_digest()
        verify_registries(digest)
        with self.assertRaises(ValueError):
            verify_registries("unauthorized-registry-revision")
        for registry in (resolver.EVIDENCE_CLASSES, resolver.SEMANTIC_TYPES,
                         resolver.RIGHTS_CLASSES, resolver.TOLERANCE_POLICIES,
                         resolver.FRESHNESS_POLICIES):
            with self.subTest(registry=registry):
                with self.assertRaises(TypeError):
                    registry["unauthorized"] = "evil"
        self.assertEqual(all_registries_digest(), digest)

    def test_t6_commercial_visibility_derived_from_scoped_offers(self):
        commercial_interval = TemporalInterval(
            domain=TemporalDomain.COMMERCIAL_OFFER,
            start=date(2026, 1, 1), end=date(2026, 12, 31),
            start_status="known", end_status="known",
            precision=TemporalPrecision.DAY,
        )
        visible = make_status(offer_evidence=(OfferEvidence(
            "tesla-model-y", "AT", date(2026, 6, 1), "public", commercial_interval, "offer-1"
        ),))
        self.assertEqual(visible.visibility_source, "scoped_offers")
        self.assertEqual(visible.effective_commercial_visibility,
                         CommercialVisibility.VISIBLE)
        restricted = make_status(offer_evidence=(OfferEvidence(
            "tesla-model-y", "AT", date(2026, 6, 1), "restricted", commercial_interval, "offer-2"
        ),))
        self.assertEqual(restricted.effective_commercial_visibility,
                         CommercialVisibility.RESTRICTED)
        expired = make_status(offer_evidence=(OfferEvidence(
            "tesla-model-y", "AT", date(2030, 6, 1), "public", commercial_interval, "offer-3"
        ),))
        self.assertEqual(expired.effective_commercial_visibility, CommercialVisibility.HIDDEN)

    def test_t6_restricted_evidence_never_reaches_public_projection(self):
        assertions = [
            A("pub-1", "subject", "continuous_power_kw", 110, "kW", "statutory", "public-src",
              rights_label="public"),
            A("priv-1", "subject", "own_weight_kg", 1906, "kg", "statutory", "secret-source",
              rights_label="restricted"),
        ]
        projection = project_public(
            assertions,
            {"public-src": "public", "secret-source": "restricted"},
            blockers=["public_inputs_complete", "secret-source-123 unavailable"],
            publication_authorized=True,
        )
        rendered = repr(projection)
        for secret in ("1906", "priv-1", "secret-source", "secret-source-123"):
            self.assertNotIn(secret, rendered)
        self.assertIn("110", rendered)
        self.assertIn("public_inputs_complete", rendered)

    def test_t6_permissive_source_map_cannot_override_restrictive_assertion(self):
        assertion = A("priv", "subject", "range_km", 1906, "km", "statutory", "secret-src",
                      rights_label="restricted")
        projection = project_public([assertion], {"secret-src": "public"},
                                    publication_authorized=True)
        rendered = repr(projection)
        for secret in ("1906", "priv", "secret-src"):
            self.assertNotIn(secret, rendered)

    def test_t6_missing_publication_authorization_returns_empty_projection(self):
        assertion = A("pub-1", "subject", "continuous_power_kw", 110, "kW", "statutory",
                      "public-src", rights_label="public")
        projection = project_public([assertion], {"public-src": "public"})
        self.assertEqual(projection.values, ())
        self.assertEqual(projection.assertion_ids, ())
        self.assertEqual(projection.digest, canonical_json_digest({}))

    def test_t6_unhashable_blockers_are_filtered(self):
        assertion = A("pub-1", "subject", "continuous_power_kw", 110, "kW", "statutory",
                      "public-src", rights_label="public")
        projection = project_public([assertion], {"public-src": "public"},
                                    blockers=[[1, 2], "public_inputs_complete"],
                                    publication_authorized=True)
        self.assertEqual(projection.diagnostics, ("public_inputs_complete",))

    def test_t6_missing_source_rights_are_not_permission(self):
        assertion = A("pub-1", "subject", "continuous_power_kw", 110, "kW", "statutory",
                      "public-src", rights_label="public")
        projection = project_public([assertion], {}, publication_authorized=True)
        self.assertEqual(projection.values, ())

    def test_t6_user_supplied_scenario_data_is_not_public(self):
        assertion = A("user-1", "subject", "continuous_power_kw", 110, "kW", "statutory",
                      "user-src", rights_label="user_supplied")
        projection = project_public([assertion], {"user-src": "user_supplied"},
                                    publication_authorized=True)
        self.assertEqual(projection.values, ())

    def test_t7_all_identity_tiers_and_scenario_local_user_input(self):
        documented = UserDisambiguation("subject", ("a", "b"), "a", True, "receipt-1")
        undocumented = UserDisambiguation("subject", ("a", "b"), "b", False, "receipt-2")
        unresolved = UserDisambiguation("subject", ("a", "b"), None, True, "receipt-3")
        self.assertEqual(resolve_user_disambiguation(documented),
                         (TechnicalIdentityConfidence.USER_CONFIRMED_DOCUMENTED, "a"))
        self.assertEqual(resolve_user_disambiguation(undocumented),
                         (TechnicalIdentityConfidence.USER_CONFIRMED_UNDOCUMENTED, "b"))
        self.assertEqual(resolve_user_disambiguation(unresolved),
                         (TechnicalIdentityConfidence.PROVISIONAL, None))
        self.assertEqual(len(IDENTITY_CONFIDENCE_TIERS), 4)
        self.assertNotIn(TechnicalIdentityConfidence.LEGACY_PRESUMED,
                         IDENTITY_CONFIDENCE_TIERS)
        status = make_status(
            technical_identity_confidence=TechnicalIdentityConfidence.USER_CONFIRMED_UNDOCUMENTED,
            user_assumptions_available=True,
        )
        self.assertEqual(status.financial_readiness, FinancialReadiness.READY)

    def test_t8_unknown_historical_price_stays_unknown_and_visibility_preserved(self):
        gap = HistoricalPriceGap("subject", "AT", date(2023, 6, 1), None, "")
        event = SupersessionEvent("ev-2", "subject", "old-1", date(2024, 1, 1), "superseded")
        older = SupersessionEvent("ev-1", "subject", "old-0", date(2023, 1, 1), "superseded")
        events = append_supersession((), event)
        events = append_supersession(events, older)
        projection = project_historical_price(gap, CommercialVisibility.VISIBLE, events)
        self.assertIsNone(projection["price_eur"])
        self.assertFalse(projection["price_known"])
        self.assertEqual(projection["commercial_visibility"], "visible")
        self.assertEqual(projection["supersession_events"], ("ev-1", "ev-2"))
        with self.assertRaises(ValueError):
            append_supersession(events, event)

    def test_t9_oracle_manifest_has_reviewer_receipts_and_fixture_hashes(self):
        manifest = load_oracle_manifest()
        self.assertIn("T4-LEGACY-PRESUMED",
                      [case["case_id"] for case in manifest["cases"]])
        verified = verify_oracle_manifest()
        self.assertEqual(len(verified["case_ids"]), len(set(verified["case_ids"])))
        self.assertTrue(any("DeepSeek" in reviewer for reviewer in verified["reviewers"]))
        self.assertEqual(len(verified["manifest_digest"]), 64)


class T10ToT17ContractTests(unittest.TestCase):
    def eligible_range_assertions(self):
        return [
            A("p1", "subject", "range_km", 100, "km", "statutory", "src1"),
            A("p2", "subject", "range_km", 104, "km", "statutory", "src2"),
            A("p3", "subject", "range_km", 999, "km", "statutory", "src3",
              permitted_use="analysis"),
        ]

    def test_t10_canonical_selection_is_permutation_deterministic(self):
        results = set()
        for permutation in itertools.permutations(self.eligible_range_assertions()):
            selection = select_canonical(
                iter(list(permutation)), scope_for("range_km"),
                selected_assertion_id="p1",
                selection_id="canon-det", reviewer="independent-reviewer",
                rationale="deterministic range selection",
            )
            self.assertIsNotNone(selection)
            self.assertEqual(selection.selected_assertion_ids, ("p1",))
            results.add((
                selection.selection_id, selection.selected_value,
                selection.supporting_evidence_ids, selection.policy_version,
            ))
            outcome = reconcile_assertions(
                list(permutation), canonical=selection, scope=scope_for("range_km")
            )
            self.assertEqual(outcome["status"], "resolved_by_canonical")
            self.assertEqual(outcome["resolved_value"], Decimal("100"))
            self.assertEqual(outcome["eligible_assertion_ids"], ["p1", "p2"])
        self.assertEqual(len(results), 1)

    def test_t12_forged_policy_digest_is_rejected(self):
        assertions = [
            A("f1", "subject", "continuous_power_kw", 110, "kW", "statutory", "src1"),
        ]
        canonical = CanonicalSelection(
            selection_id="forged", subject_id="subject", field="continuous_power_kw",
            selected_assertion_ids=("f1",),
            policy_version="continuous_power_kw-exact-v1",
            policy_digest="f" * 64,
            reviewer="independent-reviewer", reviewed_at=date(2026, 1, 1),
            supporting_evidence_ids=("f1", "src1"),
            rationale="forged policy revision",
        )
        result = reconcile_assertions(
            assertions, canonical=canonical, scope=scope_for("continuous_power_kw")
        )
        self.assertFalse(result["canonical_valid"])
        self.assertIn("wrong_tolerance_policy_digest", result["canonical_reasons"])
        self.assertIsNone(result["resolved_value"])

    def test_t10_canonical_never_selected_from_ineligible_assertion(self):
        for permutation in itertools.permutations(self.eligible_range_assertions()):
            forced = CanonicalSelection(
                selection_id="forced", subject_id="subject", field="range_km",
                selected_assertion_ids=("p3",), policy_version="range_km-v1",
                reviewer="independent-reviewer", reviewed_at=date(2026, 1, 1),
                supporting_evidence_ids=("p3", "src3"),
                rationale="attempted ineligible selection",
            )
            result = reconcile_assertions(
                list(permutation), canonical=forced, scope=scope_for("range_km")
            )
            self.assertFalse(result["canonical_valid"])
            self.assertIsNone(result["resolved_value"])

    def test_t11_replay_reproducibility_and_live_expiry(self):
        assertions = [A("x1", "subject", "range_km", 100, "km", "statutory", "src1")]
        receipt = record_replay(assertions, scope_for("range_km"), "replay-1")
        self.assertTrue(replay_matches(receipt, assertions))
        future_scope = scope_for(
            "range_km",
            context=EvaluationContext(
                effective_date=date(2027, 6, 1), knowledge_as_of=date(2027, 6, 1),
                assessment_mode="live", trusted_today=date(2027, 6, 1),
            ),
        )
        future_receipt = record_replay(assertions, future_scope, "replay-future")
        self.assertNotEqual(receipt.result_digest, future_receipt.result_digest)
        self.assertTrue(replay_matches(future_receipt, assertions))
        self.assertTrue(live_freshness_expired(
            COMMON_INTERVAL, future_scope.context
        ))
        self.assertFalse(live_freshness_expired(COMMON_INTERVAL, CONTEXT))

    def test_t12_changed_assertion_content_invalidates_parity(self):
        status = make_status()
        payload = tesla_scenario()
        result = financial_handoff(
            status, scenario_payload=payload, binding=TESLA_BINDING,
            assumption=True, engine=SpyEngine(),
        )
        assertions = (A("a", "subject", "range_km", 100, "km", "statutory", "src1"),)
        changed = (A("a", "subject", "range_km", 104, "km", "statutory", "src1"),)
        first = scenario_parity_receipt(
            status, payload, TESLA_BINDING, result, assertions=assertions,
            evidence_ids=("evidence-1",),
        )
        second = scenario_parity_receipt(
            status, payload, TESLA_BINDING, result, assertions=changed,
            evidence_ids=("evidence-1",),
        )
        self.assertFalse(verify_scenario_parity(first, second))

    def test_t12_scenario_parity_requires_complete_receipt(self):
        self.assertFalse(verify_scenario_parity({}, {}))

    def test_t12_scenario_parity_includes_evidence_and_policy(self):
        status = make_status()
        payload = tesla_scenario()
        result = financial_handoff(
            status, scenario_payload=payload, binding=TESLA_BINDING,
            assumption=True, engine=SpyEngine(),
        )
        self.assertEqual(result["status"], "ready")
        first = scenario_parity_receipt(
            status, payload, TESLA_BINDING, result, evidence_ids=("evidence-1",)
        )
        second = scenario_parity_receipt(
            status, payload, TESLA_BINDING, result, evidence_ids=("evidence-1",)
        )
        changed = scenario_parity_receipt(
            status, payload, TESLA_BINDING, result, evidence_ids=("evidence-2",)
        )
        self.assertTrue(verify_scenario_parity(first, second))
        self.assertFalse(verify_scenario_parity(first, changed))
        self.assertEqual(first["output_digest"], canonical_json_digest(result))
        self.assertEqual(len(first["policy_digest"]), 64)

    def test_t13_synthetic_regeneration_matches_incremental_updates(self):
        initial = [
            A("s1", "subject", "range_km", 100, "km", "statutory", "src1"),
            A("s2", "subject", "range_km", 104, "km", "statutory", "src2"),
        ]
        events = (
            SyntheticUpdateEvent("e1", "s3", "add", date(2026, 3, 1)),
            SyntheticUpdateEvent("e2", "s2", "remove", date(2026, 4, 1)),
        )
        self.assertTrue(incremental_equivalence(initial, events))
        self.assertTrue(incremental_equivalence(iter(initial), iter(events)))
        self.assertEqual(tuple(sorted(
            item.assertion_id for item in initial
        )), ("s1", "s2"))

    def test_t14_conditional_austrian_mass_derivation(self):
        generic = MassEvidence("AT", Decimal("1906"), "mro", "generic-source")
        self.assertIsNone(derive_austrian_statutory_mass(generic))
        registration = MassEvidence(
            "AT", Decimal("1906"), "registration_document", "reg-doc",
            registration_document_complete=True,
        )
        self.assertIsNone(derive_austrian_statutory_mass(registration))
        conditional = MassEvidence(
            "AT", Decimal("1906"), "registration_document", "reg-doc",
            registration_document_complete=True,
            documented_adjustment_kg=Decimal("75"),
        )
        self.assertEqual(derive_austrian_statutory_mass(conditional), Decimal("1831"))
        arbitrary = MassEvidence(
            "AT", Decimal("1906"), "registration_document", "reg-doc",
            registration_document_complete=True,
            documented_adjustment_kg=Decimal("100"),
        )
        self.assertIsNone(derive_austrian_statutory_mass(arbitrary))
        unsourced = MassEvidence(
            "AT", Decimal("1906"), "registration_document", "",
            registration_document_complete=True,
            documented_adjustment_kg=Decimal("75"),
        )
        self.assertIsNone(derive_austrian_statutory_mass(unsourced))

    def test_t15_per_motor_power_never_becomes_aggregate(self):
        motors = (
            MotorRating("front", Decimal("110")),
            MotorRating("rear", Decimal("110")),
        )
        self.assertIsNone(aggregate_continuous_power(motors))
        per_motor = A("m", "subject", "continuous_power_kw", 110, "kW", "per_motor", "src")
        self.assertIsNone(aggregate_continuous_power(motors, per_motor))
        registered = A("r", "subject", "continuous_power_kw", 110, "kW",
                       "registered_aggregate", "src")
        self.assertEqual(aggregate_continuous_power(motors, registered), Decimal("110"))

    def test_t16_distinct_reference_rows_with_identical_commercial_names(self):
        rows = (
            TechnicalReferenceRow("ref-a", "Standard RWD", Decimal("14.0"), "src-a"),
            TechnicalReferenceRow("ref-b", "Standard RWD", Decimal("14.5"), "src-b"),
        )
        preserved = preserve_reference_rows(rows)
        self.assertEqual(len(preserved), 2)
        self.assertEqual({item.reference_id for item in preserved}, {"ref-a", "ref-b"})
        with self.assertRaises(ValueError):
            preserve_reference_rows(rows + (rows[0],))

    def test_t17_missing_catalogue_evidence_never_triggers_default(self):
        self.assertIsNone(registration_document_default(
            "continuous_power_kw", "catalogue_missing", 110
        ))
        self.assertIsNone(registration_document_default(
            "continuous_power_kw", "registration_document", 110, False
        ))
        self.assertEqual(registration_document_default(
            "continuous_power_kw", "registration_document", 110, True,
            country_pack_rule_id="at-pack-v1", missing_entry_proof="entry-123"
        ), 110)


class MissionDStatusContractTests(unittest.TestCase):
    def test_offers_must_match_subject_market_and_commercial_domain(self):
        commercial_interval = TemporalInterval(
            domain=TemporalDomain.COMMERCIAL_OFFER,
            start=date(2026, 1, 1), end=date(2026, 12, 31),
            start_status="known", end_status="known",
            precision=TemporalPrecision.DAY,
        )
        cases = (
            OfferEvidence("other-vehicle", "AT", date(2026, 6, 1), "public",
                          commercial_interval, "offer-other"),
            OfferEvidence("tesla-model-y", "DE", date(2026, 6, 1), "public",
                          commercial_interval, "offer-de"),
            OfferEvidence("tesla-model-y", "AT", date(2026, 6, 1), "public",
                          TemporalInterval(
                              domain=TemporalDomain.PRODUCTION,
                              start=date(2026, 1, 1), end=date(2026, 12, 31),
                              start_status="known", end_status="known",
                              precision=TemporalPrecision.DAY,
                          ), "offer-production"),
            OfferEvidence("tesla-model-y", "AT", date(2026, 6, 1), "user_supplied",
                          commercial_interval, "offer-user"),
        )
        for offer in cases:
            with self.subTest(offer=offer):
                status = make_status(market="AT", offer_evidence=(offer,))
                self.assertNotEqual(status.effective_commercial_visibility,
                                    CommercialVisibility.VISIBLE)

    def test_no_synthetic_offer_leaves_visibility_hidden_but_financial_path_independent(self):
        status = VehicleStatus(
            subject_id="tesla-model-y",
            commercial_visibility=CommercialVisibility.VISIBLE,
            technical_identity_confidence=TechnicalIdentityConfidence.PROVISIONAL,
            acquisition_mode=AcquisitionMode.USED,
            calculation_scope=CalculationScope.FULL_OWNERSHIP,
            market="AT",
            user_assumptions_available=True,
        )
        self.assertEqual(status.visibility_source, "no_offer_evidence")
        self.assertEqual(status.effective_commercial_visibility, CommercialVisibility.HIDDEN)
        payload = tesla_scenario()
        payload.update(registration_date="2023-06-01", ownership_start="2026-12-09")
        spy = SpyEngine()
        result = financial_handoff(
            status, scenario_payload=payload, binding=USED_BINDING,
            assumption=True, engine=spy,
        )
        self.assertEqual(result["status"], "ready")
        self.assertEqual(len(spy.calls), 1)

    def test_rights_and_visibility_block_handoff_without_engine_call(self):
        status = make_status(rights_ok=False)
        spy = SpyEngine(valid_engine_response())
        result = financial_handoff(
            status, scenario_payload=tesla_scenario(), binding=TESLA_BINDING,
            assumption=True, engine=spy,
        )
        self.assertEqual(result["status"], "blocked")
        self.assertIn("financial_readiness=blocked_rights", result["blocked_reasons"])
        self.assertEqual(spy.calls, [])

    def test_identity_resolution_remains_separate_from_financial_readiness(self):
        status = make_status(
            technical_identity_confidence=TechnicalIdentityConfidence.PROVISIONAL,
            user_assumptions_available=True,
        )
        self.assertEqual(status.financial_readiness, FinancialReadiness.READY)
        self.assertEqual(status.effective_commercial_visibility, CommercialVisibility.VISIBLE)
        self.assertFalse(status.can_calculate_verified())

    def test_unsupported_modes_remain_explicitly_blocked(self):
        for status in (
            make_status(calculation_scope=CalculationScope.OPERATING_ONLY),
            make_status(technical_identity_confidence=TechnicalIdentityConfidence.LEGACY_PRESUMED),
        ):
            with self.subTest(status=status):
                spy = SpyEngine(valid_engine_response())
                result = financial_handoff(
                    status, scenario_payload=tesla_scenario(), binding=TESLA_BINDING,
                    assumption=True, engine=spy,
                )
                self.assertEqual(result["status"], "blocked")
                self.assertEqual(spy.calls, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
