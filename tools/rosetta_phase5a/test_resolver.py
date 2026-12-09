"""Executable tests for the isolated Phase 5a resolver contracts."""
from __future__ import annotations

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
    FinancialReadiness,
    TemporalDomain,
    TemporalInterval,
    TemporalPrecision,
    TechnicalIdentityConfidence,
    TOLERANCE_POLICIES,
    VehicleStatus,
    financial_handoff,
    reconcile_assertions,
    tolerance_policy,
    tolerance_for_field,
)


def tesla_scenario() -> dict:
    return {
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


class AssertionReconciliationTests(unittest.TestCase):
    def test_t2_exact_decimal_contradiction_model_y_110_vs_114(self):
        assertions = [
            Assertion("a1", "subject", "continuous_power_kw", 110, "kW", "statutory", "src1"),
            Assertion("a2", "subject", "continuous_power_kw", 114, "kW", "statutory", "src2"),
        ]
        result = reconcile_assertions(assertions)
        self.assertEqual(result["status"], "contradictory")
        self.assertEqual(len(result["contradictory_pairs"]), 1)

    def test_t2_exact_decimal_contradiction_model_3_88_vs_90(self):
        assertions = [
            Assertion("b1", "subject", "continuous_power_kw", 88, "kW", "statutory", "src1"),
            Assertion("b2", "subject", "continuous_power_kw", 90, "kW", "statutory", "src2"),
        ]
        result = reconcile_assertions(assertions)
        self.assertEqual(result["status"], "contradictory")

    def test_t2_semantic_mismatch_mro_vs_statutory_weight(self):
        assertions = [
            Assertion("w1", "subject", "own_weight_kg", 1906, "kg", "mro", "src1"),
            Assertion("w2", "subject", "own_weight_kg", 1906, "kg", "statutory", "src2"),
        ]
        result = reconcile_assertions(assertions)
        self.assertEqual(result["status"], "semantic_mismatch")

    def test_t2_within_tolerance_remains_unresolved_without_canonical(self):
        from resolver import TolerancePolicy, TOLERANCE_POLICIES

        TOLERANCE_POLICIES["power-tol-v1"] = TolerancePolicy("power-tol-v1", Decimal("2"))
        assertions = [
            Assertion("p1", "subject", "range_km", 100, "km", "statutory", "src1",
                      tolerance_policy="range_km-v1"),
            Assertion("p2", "subject", "range_km", 104, "km", "statutory", "src2",
                      tolerance_policy="range_km-v1"),
        ]
        result = reconcile_assertions(assertions)
        self.assertEqual(result["status"], "unresolved_within_tolerance")

    def test_t2_canonical_selection_resolves_within_tolerance(self):
        from resolver import TolerancePolicy, TOLERANCE_POLICIES

        TOLERANCE_POLICIES["power-tol-v2"] = TolerancePolicy("power-tol-v2", Decimal("2"))
        assertions = [
            Assertion("q1", "subject", "range_km", 100, "km", "statutory", "src1",
                      tolerance_policy="range_km-v1"),
            Assertion("q2", "subject", "range_km", 104, "km", "statutory", "src2",
                      tolerance_policy="range_km-v1"),
        ]
        canonical = CanonicalSelection(
            selection_id="canon-1", subject_id="subject", field="range_km",
            selected_assertion_ids=("q1",), policy_version="range_km-v1",
            reviewer="independent-reviewer", reviewed_at=date(2026, 1, 1),
            selected_value=100, supporting_evidence_ids=("q1", "src1"),
        )
        result = reconcile_assertions(assertions, canonical=canonical)
        self.assertEqual(result["status"], "resolved_by_canonical")
        self.assertTrue(result["canonical_valid"])

    def test_t2_canonical_invalidated_by_new_contradictory_evidence(self):
        from resolver import TolerancePolicy, TOLERANCE_POLICIES

        TOLERANCE_POLICIES["power-tol-v3"] = TolerancePolicy("power-tol-v3", Decimal("2"))
        assertions = [
            Assertion("r1", "subject", "range_km", 100, "km", "statutory", "src1",
                      tolerance_policy="range_km-v1"),
            Assertion("r2", "subject", "range_km", 104, "km", "statutory", "src2",
                      tolerance_policy="range_km-v1"),
            Assertion("r3", "subject", "range_km", 200, "km", "statutory", "src3",
                      tolerance_policy="range_km-v1"),
        ]
        canonical = CanonicalSelection(
            selection_id="canon-2", subject_id="subject", field="range_km",
            selected_assertion_ids=("r1",), policy_version="range_km-v1",
            reviewer="independent-reviewer", reviewed_at=date(2026, 1, 1),
        )
        result = reconcile_assertions(assertions, canonical=canonical)
        self.assertEqual(result["status"], "canonical_invalidated")
        self.assertFalse(result["canonical_valid"])

    def test_t2_no_selection_by_source_rank_or_id(self):
        assertions = [
            Assertion("z9", "subject", "continuous_power_kw", 110, "kW", "statutory", "src1"),
            Assertion("a1", "subject", "continuous_power_kw", 114, "kW", "statutory", "src2"),
        ]
        result = reconcile_assertions(assertions)
        self.assertEqual(result["status"], "contradictory")
        self.assertIsNone(result["canonical_selection"])


class IndependentStatusDomainTests(unittest.TestCase):
    def make_status(self, **overrides):
        defaults = dict(
            subject_id="subject",
            commercial_visibility=CommercialVisibility.VISIBLE,
            technical_identity_confidence=TechnicalIdentityConfidence.PROVISIONAL,
            acquisition_mode=AcquisitionMode.NEW,
            calculation_scope=CalculationScope.FULL_OWNERSHIP,
            provided_inputs=frozenset(),
            optional_inputs_missing=frozenset(),
            rights_ok=True,
            user_assumptions_available=False,
        )
        defaults.update(overrides)
        return VehicleStatus(**defaults)

    def test_t3_commercial_visibility_independent_of_financial_readiness(self):
        status = self.make_status(
            commercial_visibility=CommercialVisibility.VISIBLE,
            technical_identity_confidence=TechnicalIdentityConfidence.UNRESOLVED,
            provided_inputs=frozenset(ENGINE_REQUIRED_SCENARIO_INPUTS),
        )
        self.assertEqual(status.commercial_visibility, CommercialVisibility.VISIBLE)
        self.assertEqual(status.financial_readiness, FinancialReadiness.BLOCKED_UNRESOLVED_IDENTITY)

    def test_t3_acquisition_mode_independent_of_calculation_scope(self):
        for acquisition in (AcquisitionMode.NEW, AcquisitionMode.USED):
            for scope in (CalculationScope.OPERATING_ONLY, CalculationScope.FULL_OWNERSHIP):
                status = self.make_status(acquisition_mode=acquisition, calculation_scope=scope)
                self.assertEqual(status.acquisition_mode, acquisition)
                self.assertEqual(status.calculation_scope, scope)

    def test_t3_missing_optional_battery_capacity(self):
        status = self.make_status(
            technical_identity_confidence=TechnicalIdentityConfidence.VERIFIED_EXACT,
            provided_inputs=frozenset(ENGINE_REQUIRED_SCENARIO_INPUTS),
            optional_inputs_missing=frozenset({"battery_capacity_kwh"}),
            user_assumptions_available=True,
        )
        self.assertEqual(status.financial_readiness, FinancialReadiness.READY)
        self.assertIn("battery_capacity_kwh", status.optional_inputs_missing)

    def test_t3_missing_required_statutory_inputs_blocks(self):
        status = self.make_status(
            technical_identity_confidence=TechnicalIdentityConfidence.VERIFIED_EXACT,
            provided_inputs=frozenset(ENGINE_REQUIRED_SCENARIO_INPUTS - {"maximum_mass_kg"}),
            user_assumptions_available=True,
        )
        self.assertEqual(status.financial_readiness, FinancialReadiness.BLOCKED_MISSING_REQUIRED_INPUT)

    def test_t3_restricted_rights_block_financial_calculation(self):
        status = self.make_status(rights_ok=False)
        self.assertEqual(status.financial_readiness, FinancialReadiness.BLOCKED_RIGHTS)
        self.assertEqual(status.commercial_visibility, CommercialVisibility.VISIBLE)

    def test_t3_multiple_same_name_technical_configurations_unresolved(self):
        assertions = [
            Assertion("c1", "subject", "continuous_power_kw", 110, "kW", "statutory", "src1"),
            Assertion("c2", "subject", "continuous_power_kw", 114, "kW", "statutory", "src2"),
        ]
        result = reconcile_assertions(assertions)
        status = self.make_status(
            technical_identity_confidence=TechnicalIdentityConfidence.UNRESOLVED,
            provided_inputs=frozenset(ENGINE_REQUIRED_SCENARIO_INPUTS),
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
        status = self.make_status(
            acquisition_mode=AcquisitionMode.USED,
            calculation_scope=CalculationScope.FULL_OWNERSHIP,
            technical_identity_confidence=TechnicalIdentityConfidence.VERIFIED_EXACT,
            provided_inputs=frozenset(ENGINE_REQUIRED_SCENARIO_INPUTS),
            user_assumptions_available=True,
        )
        self.assertEqual(interval.classify(date(2026, 1, 1)), Applicability.NONE)
        self.assertEqual(status.acquisition_mode, AcquisitionMode.USED)
        self.assertEqual(status.calculation_scope, CalculationScope.FULL_OWNERSHIP)
        self.assertTrue(status.can_calculate_assumption())


class FinancialHandoffTests(unittest.TestCase):
    def test_stage_c_financial_handoff_assumption_scenario_37009_80(self):
        status = VehicleStatus(
            subject_id="tesla-model-y",
            commercial_visibility=CommercialVisibility.VISIBLE,
            technical_identity_confidence=TechnicalIdentityConfidence.PROVISIONAL,
            acquisition_mode=AcquisitionMode.NEW,
            calculation_scope=CalculationScope.FULL_OWNERSHIP,
            provided_inputs=frozenset(ENGINE_REQUIRED_SCENARIO_INPUTS),
            user_assumptions_available=True,
        )
        result = financial_handoff(
            status,
            scenario_payload=tesla_scenario(),
            assumption=True,
        )
        self.assertEqual(result["status"], "ready")
        self.assertEqual(result["calculation_mode"], "assumption_scenario")
        self.assertFalse(result["verified_calculation"])
        self.assertEqual(result["input_provenance"], "user_assumption")
        self.assertEqual(result["ownership_cost_eur"], Decimal("37009.80"))

    def test_stage_c_unresolved_vehicle_not_verified_calculation(self):
        status = VehicleStatus(
            subject_id="unresolved",
            commercial_visibility=CommercialVisibility.VISIBLE,
            technical_identity_confidence=TechnicalIdentityConfidence.UNRESOLVED,
            acquisition_mode=AcquisitionMode.NEW,
            calculation_scope=CalculationScope.FULL_OWNERSHIP,
            user_assumptions_available=False,
        )
        result = financial_handoff(status)
        self.assertEqual(result["status"], "blocked")
        self.assertFalse(result["verified_calculation"])


class AdversarialRegressionTests(unittest.TestCase):
    def test_p0_1_spy_engine_not_invoked_for_blocked_mode(self):
        class SpyEngine:
            def __init__(self):
                self.called = False
            def __call__(self, payload):
                self.called = True
                return {"finance": {"totals": {"economic_cost_cents": 1}}}

        spy = SpyEngine()
        status = VehicleStatus(
            subject_id="unresolved",
            commercial_visibility=CommercialVisibility.VISIBLE,
            technical_identity_confidence=TechnicalIdentityConfidence.PROVISIONAL,
            acquisition_mode=AcquisitionMode.NEW,
            calculation_scope=CalculationScope.FULL_OWNERSHIP,
            provided_inputs=frozenset(ENGINE_REQUIRED_SCENARIO_INPUTS),
            user_assumptions_available=False,
        )
        result = financial_handoff(status, scenario_payload=tesla_scenario(), engine=spy)
        self.assertEqual(result["status"], "blocked")
        self.assertFalse(spy.called)

    def test_p0_2_cross_vehicle_payload_does_not_verify(self):
        status = VehicleStatus(
            subject_id="vehicle-a",
            commercial_visibility=CommercialVisibility.VISIBLE,
            technical_identity_confidence=TechnicalIdentityConfidence.PROVISIONAL,
            acquisition_mode=AcquisitionMode.NEW,
            calculation_scope=CalculationScope.FULL_OWNERSHIP,
            provided_inputs=frozenset(ENGINE_REQUIRED_SCENARIO_INPUTS),
            user_assumptions_available=True,
        )
        result = financial_handoff(status, scenario_payload=tesla_scenario(), assumption=True)
        self.assertFalse(result["verified_calculation"])
        self.assertEqual(result["input_provenance"], "user_assumption")

    def test_p0_2_empty_required_input_set_blocks(self):
        status = VehicleStatus(
            subject_id="empty",
            commercial_visibility=CommercialVisibility.VISIBLE,
            technical_identity_confidence=TechnicalIdentityConfidence.PROVISIONAL,
            acquisition_mode=AcquisitionMode.NEW,
            calculation_scope=CalculationScope.FULL_OWNERSHIP,
            provided_inputs=frozenset(),
            user_assumptions_available=True,
        )
        result = financial_handoff(status, scenario_payload=tesla_scenario())
        self.assertEqual(result["status"], "blocked")
        self.assertIn("blocked_missing_required_input", result["blocked_reasons"][0])

    def test_p0_2_manual_estimate_promotion_blocked(self):
        payload = tesla_scenario()
        payload["identity"] = {"make": "Tesla", "model": "Model Y", "variant_name": "Standard RWD"}
        payload["provenance"] = {"confidence": "VERIFIED"}
        status = VehicleStatus(
            subject_id="manual",
            commercial_visibility=CommercialVisibility.VISIBLE,
            technical_identity_confidence=TechnicalIdentityConfidence.PROVISIONAL,
            acquisition_mode=AcquisitionMode.NEW,
            calculation_scope=CalculationScope.FULL_OWNERSHIP,
            provided_inputs=frozenset(ENGINE_REQUIRED_SCENARIO_INPUTS),
            user_assumptions_available=True,
        )
        result = financial_handoff(status, scenario_payload=payload, assumption=True)
        self.assertFalse(result["verified_calculation"])

    def test_p0_3_invalid_assertion_values_rejected(self):
        for value in (None, True, False, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                Assertion("x", "subject", "field", value, "unit", "statutory", "src")

    def test_p0_3_unknown_measurement_semantics_no_agreement(self):
        assertions = [
            Assertion("u1", "subject", "field", 1, "unit", None, "src1"),
            Assertion("u2", "subject", "field", 1, "unit", None, "src2"),
        ]
        result = reconcile_assertions(assertions)
        self.assertNotEqual(result["status"], "identical")

    def test_p0_3_applicability_filters_different_configurations(self):
        interval_a = TemporalInterval(
            domain=TemporalDomain.TECHNICAL_APPLICABILITY,
            start=date(2026, 1, 1), end=date(2026, 12, 31),
            start_status="known", end_status="known",
            precision=TemporalPrecision.DAY,
        )
        interval_b = TemporalInterval(
            domain=TemporalDomain.TECHNICAL_APPLICABILITY,
            start=date(2027, 1, 1), end=date(2027, 12, 31),
            start_status="known", end_status="known",
            precision=TemporalPrecision.DAY,
        )
        assertions = [
            Assertion("a", "subject", "field", 1, "unit", "statutory", "src1",
                      technical_identity="cfg-a", revision="r1", market="AT",
                      equipment="base", temporal=interval_a, permitted_use="calculation"),
            Assertion("b", "subject", "field", 1, "unit", "statutory", "src2",
                      technical_identity="cfg-b", revision="r2", market="DE",
                      equipment="sport", temporal=interval_b, permitted_use="analysis"),
        ]
        result = reconcile_assertions(assertions)
        self.assertEqual(result["status"], "not_comparable")
        self.assertEqual(len(result["not_applicable_pairs"]), 1)

    def test_p0_3_duplicate_assertion_ids_rejected(self):
        with self.assertRaises(ValueError):
            reconcile_assertions([
                Assertion("same", "subject", "field", 1, "unit", "statutory", "src1"),
                Assertion("same", "subject", "field", 2, "unit", "statutory", "src2"),
            ])

    def test_p0_4_operating_only_explicitly_blocked(self):
        status = VehicleStatus(
            subject_id="op",
            commercial_visibility=CommercialVisibility.VISIBLE,
            technical_identity_confidence=TechnicalIdentityConfidence.PROVISIONAL,
            acquisition_mode=AcquisitionMode.NEW,
            calculation_scope=CalculationScope.OPERATING_ONLY,
            provided_inputs=frozenset(ENGINE_REQUIRED_SCENARIO_INPUTS),
            user_assumptions_available=True,
        )
        result = financial_handoff(status, scenario_payload=tesla_scenario())
        self.assertEqual(result["status"], "blocked")
        self.assertIn("operating_only_execution_unsupported", result["blocked_reasons"])

    def test_p1_1_imprecise_month_does_not_false_exclude(self):
        interval = TemporalInterval(
            domain=TemporalDomain.TECHNICAL_APPLICABILITY,
            start=date(2026, 3, 1), end=date(2026, 3, 31),
            start_status="known", end_status="known",
            precision=TemporalPrecision.MONTH,
        )
        self.assertNotEqual(interval.classify(date(2026, 3, 15)), Applicability.NONE)

    def test_p1_1_temporal_aliases(self):
        self.assertEqual(Applicability.CLOSED, Applicability.NONE)
        self.assertEqual(Applicability.OPEN_CONFIRMED, Applicability.CERTAIN)
        self.assertEqual(Applicability.UNKNOWN, Applicability.POSSIBLE)

    def test_p1_2_pinned_power_and_weight_are_exact(self):
        self.assertEqual(tolerance_for_field("continuous_power_kw").tolerance, Decimal("0"))
        self.assertEqual(tolerance_for_field("own_weight_kg").tolerance, Decimal("0"))

    def test_p1_2_canonical_retains_selected_value_and_evidence(self):
        assertions = [
            Assertion("e1", "subject", "range_km", 100, "km", "statutory", "src1",
                      tolerance_policy="range_km-v1"),
        ]
        canonical = CanonicalSelection(
            selection_id="canon", subject_id="subject", field="range_km",
            selected_assertion_ids=("e1",), policy_version="range_km-v1",
            reviewer="reviewer", reviewed_at=date(2026, 1, 1),
            selected_value=100, supporting_evidence_ids=("e1", "source-ref"),
        )
        result = reconcile_assertions(assertions, canonical=canonical)
        self.assertEqual(result["canonical_value"], 100)
        self.assertEqual(canonical.supporting_evidence_ids, ("e1", "source-ref"))

    def test_p1_2_canonical_cannot_override_contradiction(self):
        assertions = [
            Assertion("a", "subject", "range_km", 100, "km", "statutory", "src1",
                      tolerance_policy="range_km-v1"),
            Assertion("b", "subject", "range_km", 200, "km", "statutory", "src2",
                      tolerance_policy="range_km-v1"),
        ]
        canonical = CanonicalSelection(
            selection_id="canon", subject_id="subject", field="range_km",
            selected_assertion_ids=("a",), policy_version="range_km-v1",
            reviewer="reviewer", reviewed_at=date(2026, 1, 1),
        )
        result = reconcile_assertions(assertions, canonical=canonical)
        self.assertEqual(result["status"], "canonical_invalidated")

    def test_p1_2_permutation_nontransitive_does_not_auto_resolve(self):
        assertions = [
            Assertion("n1", "subject", "range_km", 100, "km", "statutory", "src1",
                      tolerance_policy="range_km-v1"),
            Assertion("n2", "subject", "range_km", 104, "km", "statutory", "src2",
                      tolerance_policy="range_km-v1"),
            Assertion("n3", "subject", "range_km", 108, "km", "statutory", "src3",
                      tolerance_policy="range_km-v1"),
        ]
        result = reconcile_assertions(assertions)
        self.assertNotEqual(result["status"], "identical")

if __name__ == "__main__":
    unittest.main(verbosity=2)
