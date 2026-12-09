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
            Assertion("p1", "subject", "continuous_power_kw", 110, "kW", "statutory", "src1",
                      tolerance_policy="power-tol-v1"),
            Assertion("p2", "subject", "continuous_power_kw", 111, "kW", "statutory", "src2",
                      tolerance_policy="power-tol-v1"),
        ]
        result = reconcile_assertions(assertions)
        self.assertEqual(result["status"], "unresolved_within_tolerance")

    def test_t2_canonical_selection_resolves_within_tolerance(self):
        from resolver import TolerancePolicy, TOLERANCE_POLICIES

        TOLERANCE_POLICIES["power-tol-v2"] = TolerancePolicy("power-tol-v2", Decimal("2"))
        assertions = [
            Assertion("q1", "subject", "continuous_power_kw", 110, "kW", "statutory", "src1",
                      tolerance_policy="power-tol-v2"),
            Assertion("q2", "subject", "continuous_power_kw", 111, "kW", "statutory", "src2",
                      tolerance_policy="power-tol-v2"),
        ]
        canonical = CanonicalSelection(
            selection_id="canon-1", subject_id="subject", field="continuous_power_kw",
            selected_assertion_ids=("q1",), policy_version="power-tol-v2",
            reviewer="independent-reviewer", reviewed_at=date(2026, 1, 1),
        )
        result = reconcile_assertions(assertions, canonical=canonical)
        self.assertEqual(result["status"], "resolved_by_canonical")
        self.assertTrue(result["canonical_valid"])

    def test_t2_canonical_invalidated_by_new_contradictory_evidence(self):
        from resolver import TolerancePolicy, TOLERANCE_POLICIES

        TOLERANCE_POLICIES["power-tol-v3"] = TolerancePolicy("power-tol-v3", Decimal("2"))
        assertions = [
            Assertion("r1", "subject", "continuous_power_kw", 110, "kW", "statutory", "src1",
                      tolerance_policy="power-tol-v3"),
            Assertion("r2", "subject", "continuous_power_kw", 111, "kW", "statutory", "src2",
                      tolerance_policy="power-tol-v3"),
            Assertion("r3", "subject", "continuous_power_kw", 130, "kW", "statutory", "src3",
                      tolerance_policy="power-tol-v3"),
        ]
        canonical = CanonicalSelection(
            selection_id="canon-2", subject_id="subject", field="continuous_power_kw",
            selected_assertion_ids=("r1",), policy_version="power-tol-v3",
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
            technical_identity_confidence=TechnicalIdentityConfidence.UNRESOLVED,
            acquisition_mode=AcquisitionMode.NEW,
            calculation_scope=CalculationScope.FULL_OWNERSHIP,
            required_inputs_present=frozenset(),
            required_inputs_missing=frozenset(),
            optional_inputs_missing=frozenset(),
            rights_ok=True,
            verified_inputs=False,
            user_assumptions_available=False,
        )
        defaults.update(overrides)
        return VehicleStatus(**defaults)

    def test_t3_commercial_visibility_independent_of_financial_readiness(self):
        status = self.make_status(
            commercial_visibility=CommercialVisibility.VISIBLE,
            technical_identity_confidence=TechnicalIdentityConfidence.UNRESOLVED,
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
            technical_identity_confidence=TechnicalIdentityConfidence.VERIFIED,
            verified_inputs=True,
            optional_inputs_missing=frozenset({"battery_capacity_kwh"}),
            required_inputs_missing=frozenset(),
        )
        self.assertEqual(status.financial_readiness, FinancialReadiness.READY)
        self.assertIn("battery_capacity_kwh", status.optional_inputs_missing)

    def test_t3_missing_required_statutory_inputs_blocks(self):
        status = self.make_status(
            technical_identity_confidence=TechnicalIdentityConfidence.VERIFIED,
            verified_inputs=True,
            required_inputs_missing=frozenset({"maximum_mass_kg"}),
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
            technical_identity_confidence=TechnicalIdentityConfidence.VERIFIED,
            verified_inputs=False,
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
            technical_identity_confidence=TechnicalIdentityConfidence.UNRESOLVED,
            acquisition_mode=AcquisitionMode.NEW,
            calculation_scope=CalculationScope.FULL_OWNERSHIP,
            required_inputs_missing=frozenset(),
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


if __name__ == "__main__":
    unittest.main(verbosity=2)
