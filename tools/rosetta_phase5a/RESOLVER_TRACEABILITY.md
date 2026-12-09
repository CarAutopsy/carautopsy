# Phase 5a resolver requirement-to-test traceability

## T1 — Temporal applicability
- Explicit interval start/end statuses and precision: `TemporalInterval`, `test_t1_certain_possible_none_applicability`
- Certain / possible / none applicability: `TemporalInterval.classify`, `test_t1_certain_possible_none_applicability`
- UNKNOWN is never an infinite interval: `TemporalInterval.__post_init__` and `test_t1_unknown_interval_is_not_infinite`
- Current commercial offers separated from production and technical applicability: `TemporalDomain`, `commercially_available_on`, `test_t1_current_commercial_offer_separate_from_production`
- P1-1 CLOSED / OPEN_CONFIRMED / UNKNOWN aliases: `Applicability`, `test_p1_1_temporal_aliases`
- P1-1 imprecise endpoints do not falsely exclude: `TemporalInterval.classify`, `test_p1_1_imprecise_month_does_not_false_exclude`

## T2 — Assertion reconciliation
- Exact decimal comparison: `_pair_status`, `test_t2_exact_decimal_contradiction_model_y_110_vs_114`, `test_t2_exact_decimal_contradiction_model_3_88_vs_90`
- Semantic comparison: `_pair_status`, `test_t2_semantic_mismatch_mro_vs_statutory_weight`
- Pairwise contradiction detection: `reconcile_assertions`, contradiction tests above
- Versioned tolerance policies: `TolerancePolicy`, `FIELD_TOLERANCE_POLICIES`, `test_t2_within_tolerance_remains_unresolved_without_canonical`
- P1-2 pinned field-specific tolerances: `tolerance_for_field`, `test_p1_2_pinned_power_and_weight_are_exact`
- No arbitrary source/confidence/id selection: canonical selection requires reviewer and does not rank sources; `test_t2_no_selection_by_source_rank_or_id`
- Nonidentical within-tolerance remains unresolved unless reviewed canonical selection exists: `test_t2_within_tolerance_remains_unresolved_without_canonical`, `test_t2_canonical_selection_resolves_within_tolerance`
- New contradictory evidence invalidates prior canonical selection: `test_t2_canonical_invalidated_by_new_contradictory_evidence`, `test_p1_2_canonical_cannot_override_contradiction`
- P0-3 applicability filtering before comparison: `_applicable`, `test_p0_3_applicability_filters_different_configurations`
- P0-3 invalid values and duplicate IDs: `Assertion.__post_init__`, `reconcile_assertions`, `test_p0_3_invalid_assertion_values_rejected`, `test_p0_3_duplicate_assertion_ids_rejected`
- P0-3 unknown semantics no agreement: `test_p0_3_unknown_measurement_semantics_no_agreement`
- P1-2 canonical selected value and evidence IDs: `CanonicalSelection`, `test_p1_2_canonical_retains_selected_value_and_evidence`

## T3 — Independent status domains
- Commercial visibility: `CommercialVisibility`, `test_t3_commercial_visibility_independent_of_financial_readiness`
- Technical identity confidence: `TechnicalIdentityConfidence`, reconciliation tests
- Financial readiness: `FinancialReadiness`, `VehicleStatus.financial_readiness`
- Commercially visible but financially blocked: `test_t3_commercial_visibility_independent_of_financial_readiness`
- Acquisition mode independent of calculation scope: `test_t3_acquisition_mode_independent_of_calculation_scope`
- Missing optional input: `test_t3_missing_optional_battery_capacity`
- Missing required input: `test_t3_missing_required_statutory_inputs_blocks`
- Restricted rights: `test_t3_restricted_rights_block_financial_calculation`
- Multiple same-name configurations: `test_t3_multiple_same_name_technical_configurations_unresolved`
- Used 2023 vehicle purchased 2026: `test_t3_used_2023_vehicle_purchased_2026`

## P0 — Corrective requirements
- P0-1 blocked financial modes rejected before engine: `financial_handoff`, `test_p0_1_spy_engine_not_invoked_for_blocked_mode`
- P0-2 verified execution disabled in prototype: `VehicleStatus.can_calculate_verified`, `financial_handoff`, `test_p0_2_cross_vehicle_payload_does_not_verify`, `test_p0_2_manual_estimate_promotion_blocked`
- P0-2 empty required inputs block: `test_p0_2_empty_required_input_set_blocks`
- P0-4 engine-authoritative required inputs: `ENGINE_REQUIRED_SCENARIO_INPUTS`, `VehicleStatus.missing_required_inputs`
- P0-4 operating-only explicitly blocked: `test_p0_4_operating_only_explicitly_blocked`

## Stage C — Financial handoff
- Reuse existing engine and assumption scenario ownership cost EUR 37,009.80: `FinancialHandoffTests.test_stage_c_financial_handoff_assumption_scenario_37009_80`
- Unresolved vehicle not converted to verified calculation: `test_stage_c_unresolved_vehicle_not_verified_calculation`
- No global ledger promotion: `global_promotion=False` in handoff result
