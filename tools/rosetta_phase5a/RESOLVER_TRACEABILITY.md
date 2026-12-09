# Phase 5a resolver requirement-to-test traceability

The resolver is an isolated prototype. These tests are executable and use
synthetic fixtures only. No production catalogue, database or publication path
is modified.

## T1 - Temporal applicability
- Explicit independent endpoint states (CLOSED / OPEN_CONFIRMED / UNKNOWN), not applicability aliases: `EndpointState`, `TemporalInterval.state`, `TemporalApplicabilityTests.test_r_a_endpoint_states_are_genuine_not_applicability_aliases`
- Certain / possible / none applicability: `TemporalInterval.classify`, `TemporalApplicabilityTests.test_t1_certain_possible_none_applicability`
- UNKNOWN is never an infinite interval: `TemporalInterval.classify`, `test_t1_unknown_interval_is_not_infinite`, `test_r_a_overlap_distinguishes_missing_possible_none_and_certain`
- Domain isolation (commercial offer vs production vs technical): `TemporalDomain`, `commercially_available_on`, `test_t1_current_commercial_offer_separate_from_production`, `test_r_a_temporal_domain_isolation`
- Imprecise (month/year/uncertainty) endpoints do not falsely exclude: `TemporalInterval.classify`, `test_r_a_imprecise_month_does_not_false_exclude`
- Definite exclusion is conservative; missing evidence is UNKNOWN, possible overlap is distinct from no overlap and from certain overlap: `temporal_overlap`, `test_r_a_overlap_distinguishes_missing_possible_none_and_certain`
- Negative uncertainty and non-closed endpoints carrying dates are rejected: `TemporalInterval.__post_init__`, `test_r_a_negative_uncertainty_rejected`, `test_r_a_unknown_endpoint_state_rejected`, `test_r_a_non_closed_endpoint_cannot_carry_date`
- Historical effective dates remain applicable for a closed historical interval: `test_r_a_closed_historical_interval_applies_on_historical_effective_date`

## T2 - Assertion reconciliation
- Exact decimal comparison: `_pair_status`, `test_t2_exact_decimal_contradiction_model_y_110_vs_114`, `test_t2_exact_decimal_contradiction_model_3_88_vs_90`
- Semantic comparison (measurement basis): `_pair_status`, `test_t2_semantic_mismatch_mro_vs_statutory_weight`
- No agreement from unknown semantics: `test_p0_3_unknown_measurement_semantics_no_agreement`, `test_r_b_textual_codes_keep_leading_zeros`
- Pairwise contradiction detection: `reconcile_assertions`, contradiction tests above
- Pinned, immutable, field/unit-bound tolerance policies: `TolerancePolicy`, `FIELD_TOLERANCE_POLICIES`, `TOLERANCE_POLICIES`, `tolerance_for_field`, `test_p1_2_pinned_power_and_weight_are_exact`, `test_r_b_unit_is_bound_to_tolerance_policy`
- Numeric fields reject nonnumeric strings and containers; textual codes are not coerced to numbers: `Assertion.__post_init__`, `_normalize_external_value`, `test_r_b_nonnumeric_string_rejected_for_numeric_field`, `test_r_b_container_value_rejected`, `test_r_b_textual_codes_keep_leading_zeros`
- Nonidentical within-tolerance remains unresolved unless a reviewed canonical selection exists: `test_t2_within_tolerance_remains_unresolved_without_canonical`, `test_t2_canonical_selection_resolves_within_tolerance`
- New contradictory evidence invalidates a prior canonical selection: `test_t2_canonical_invalidated_by_new_contradictory_evidence`, `test_p1_2_canonical_cannot_override_contradiction`
- No selection by source rank or assertion id: `test_t2_no_selection_by_source_rank_or_id`
- Duplicate assertion ids are rejected: `reconcile_assertions`, `test_p0_3_duplicate_assertion_ids_rejected`
- Non-transitive tolerance chains do not auto-resolve: `test_p1_2_permutation_nontransitive_does_not_auto_resolve`, `test_r_b_permutations_are_deterministic`

## T3 - Independent status domains
- Commercial visibility is independent of financial readiness: `CommercialVisibility`, `test_t3_commercial_visibility_independent_of_financial_readiness`
- Technical identity confidence tiers: `TechnicalIdentityConfidence`
- Financial readiness: `FinancialReadiness`, `VehicleStatus.financial_readiness`
- Acquisition mode is independent of calculation scope: `test_t3_acquisition_mode_independent_of_calculation_scope`
- Missing optional input does not block: `test_t3_missing_optional_battery_capacity`, `test_r_c_optional_input_missing_does_not_block`
- Restricted rights block financial calculation: `test_t3_restricted_rights_block_financial_calculation`, `test_r_c_restricted_rights_blocked`
- Multiple same-name configurations remain unresolved: `test_t3_multiple_same_name_technical_configurations_unresolved`
- Used 2023 vehicle purchased in 2026: `test_t3_used_2023_vehicle_purchased_2026`

## R-A - Explicit resolution scope
- Missing identity, revision, market, equipment, temporal applicability or evidence review never establishes exact agreement: `_scope_reasons`, `_pair_status`, `test_r_a_missing_scope_component_never_establishes_agreement`, `test_r_a_missing_identity_on_both_sides_is_not_shared_scope`
- No resolution scope means no agreement: `reconcile_assertions`, `test_r_a_no_scope_is_not_comparable`
- `_temporal_overlap(None, anything)` is UNKNOWN, not True: `temporal_overlap`, `test_r_a_overlap_distinguishes_missing_possible_none_and_certain`
- Possible temporal overlap is not exact agreement: `test_r_a_possible_temporal_is_not_exact_agreement`
- Effective date outside the interval and domain mismatch are ineligible: `test_r_a_effective_date_outside_interval_is_ineligible`, `test_r_a_temporal_domain_mismatch_is_ineligible`
- Freshness uses observed_at + trusted evaluation date + pinned policy; replay is not always fresh; no end is not automatically fresh: `TemporalInterval.is_fresh`, `EvaluationContext`, `FreshnessTests` (`test_r_a_missing_observed_at_is_not_fresh`, `test_r_a_missing_policy_is_not_fresh`, `test_r_a_stale_evidence_is_not_fresh`, `test_r_a_observed_after_knowledge_is_not_fresh`, `test_r_a_replay_is_not_always_fresh`, `test_r_a_no_end_is_not_automatically_fresh`, `test_r_a_live_context_requires_trusted_clock`)
- Replay cutoff cannot be caller-invented; trusted evaluation date required in every mode; observed_at after the trusted date is never fresh: `test_r_a_replay_cannot_invent_future_or_equal_trusted_cutoff`, `test_r_a_replay_with_stale_observed_evidence_is_not_fresh`, `test_r_a_observed_after_trusted_date_is_not_fresh`

## R-B - Eligible canonical selection
- Eligible assertion set is constructed before reconciliation: `_scope_reasons`, `reconcile_assertions`, `eligible_assertion_ids` / `ineligible_assertions`
- Canonical selections may only reference eligible assertions: `_validate_canonical`, `test_r_b_canonical_selected_assertion_must_be_eligible`
- Regression A=100 eligible, B=104 eligible, C=999 restricted or different configuration, canonical references C, every permutation: `test_r_b_canonical_cannot_select_restricted_assertion_in_any_permutation`, `test_r_b_canonical_cannot_select_different_configuration_in_any_permutation`
- Ineligible candidates do not create contradictions: `test_r_b_ineligible_candidate_does_not_create_contradiction`
- Selected normalized value and actual supporting evidence IDs only on success: `resolved_value`, `supporting_evidence_ids`, `test_r_b_canonical_returns_selected_value_and_actual_support`, `test_r_b_canonical_support_must_be_actual_evidence`
- Canonical policy, reviewer, rationale and unique selected value are required: `test_r_b_canonical_policy_must_be_pinned`, `test_r_b_canonical_requires_reviewer_and_rationale`, `test_r_b_canonical_nonunique_selected_values_rejected`, `test_r_b_canonical_selected_value_is_normalized`
- Tolerance table is immutable (no mutable backing dict) and canonical supporting evidence must be cited explicitly: `test_r_b_tolerance_tables_are_immutable`, `test_r_b_canonical_must_cite_explicit_support`

## R-C - Authoritative financial readiness
- No caller-overridable required-input profile: `VehicleStatus` has no required/provided input fields, `test_r_c_no_caller_required_input_profile`
- Requirements derive from the engine contract and actual payload contents are validated: `ENGINE_REQUIRED_SCENARIO_INPUTS`, `_validate_scenario_payload`, `test_r_c_empty_payload_blocks_even_with_assumptions`, `test_r_c_each_missing_required_input_blocks`, `test_r_c_payload_contents_are_validated`
- Acquisition mode, ownership dates and scenario identity are bound to the handoff: `ScenarioBinding`, `_validate_scenario_payload`, `test_r_c_binding_must_match_status`, `test_r_c_cross_subject_payload_rejected`, `test_r_c_subject_must_not_conflict_between_payload_locations`, `test_r_c_used_requires_ownership_and_rejects_impossible_order`, `test_r_c_new_rejects_historical_ownership`, `test_r_c_used_scenario_forwards_ownership_start`
- Explicit manual consent and status availability are required: `test_r_c_assumption_requires_explicit_consent`, `test_r_c_assumption_requires_status_availability`
- Blocked modes never invoke the engine: `test_p0_1_spy_engine_not_invoked_for_blocked_mode`, `test_r_c_operating_only_explicitly_blocked`, `test_r_c_restricted_rights_blocked`
- Verified catalogue execution remains disabled: `VehicleStatus.can_calculate_verified`, `test_stage_c_financial_handoff_assumption_scenario_37009_80`, `test_p0_2_manual_estimate_promotion_blocked`
- Operating-only remains explicitly unsupported: `test_r_c_operating_only_explicitly_blocked`
- No acquisition/scope override parameters: `test_r_c_no_acquisition_or_scope_override_parameters`
- Cross-vehicle payload does not verify: `test_p0_2_cross_vehicle_payload_does_not_verify`

## R-D - Engine response validation
- Missing/malformed structures rejected: `_validate_engine_response`, `test_r_d_malformed_structures_rejected`, `test_r_d_unlabelled_callback_result_rejected`
- Incorrect estimate label rejected: `test_r_d_incorrect_estimate_label_rejected`
- Assumption-scenario provenance required (USER_ASSUMPTION, variant_id None, scenario registration source): `test_r_d_incorrect_provenance_rejected`
- Scenario receipt must match the handoff (identity, registration, ownership, horizon, inputs): `test_r_d_scenario_receipt_must_match_handoff`
- Nonfinite, boolean, float, int-subclass or malformed cents rejected: `test_r_d_nonfinite_or_mislabelled_numeric_cents_rejected`, `test_r_d_int_subclass_cents_cannot_lie_about_sign`
- Engine exceptions are sanitized, no internal exception text: `test_r_d_engine_exception_is_sanitized`
- Provenance field must be present and explicit; totals must reconcile (economic >= operating, cash flow = economic, no negative totals); boolean receipt fields rejected; the exact validated cents are captured during validation and reported, so neither `__getitem__` nor a stateful `.get()` can change the reported cost; engine cannot mutate the validated baseline; uncopyable payloads block instead of raising: `test_r_d_missing_variant_id_field_rejected`, `test_r_d_inconsistent_and_negative_totals_rejected`, `test_r_d_boolean_receipt_fields_rejected`, `test_r_d_validated_cost_is_reported_not_reread`, `test_r_d_stateful_get_cannot_change_reported_cost`, `test_r_d_uncopyable_payload_is_blocked`, `test_r_d_engine_cannot_mutate_validated_baseline`
- No catalogue promotion: `test_r_d_valid_response_accepted_without_promotion`, `test_r_d_actual_engine_tesla_regression`

## Stage C - Financial handoff
- Existing engine reused; Tesla assumption scenario ownership cost EUR 37,009.80: `FinancialHandoffTests.test_stage_c_financial_handoff_assumption_scenario_37009_80`, `EngineResponseValidationTests.test_r_d_actual_engine_tesla_regression`
- `verified_calculation=false` for the assumption scenario: same tests, `test_r_d_valid_response_accepted_without_promotion`
- No global ledger promotion: `global_promotion=False` in handoff results
- Unresolved vehicle is not converted to a verified calculation: `test_stage_c_unresolved_vehicle_not_verified_calculation`

## Changed expectations (documented)
- `test_p1_1_temporal_aliases` was removed because `Applicability` aliases were explicitly rejected by the R-A audit. It is replaced by `test_r_a_endpoint_states_are_genuine_not_applicability_aliases`, which exercises real endpoint-state behaviour.
- `provided_inputs` / `required_inputs` / `required_inputs_missing` were removed from `VehicleStatus` under R-C. Readiness is now computed from the actual payload in `financial_handoff`, and the old tests were rewritten to use real payloads.
- `test_p0_3_applicability_filters_different_configurations` now asserts the different configuration is ineligible before pairing, instead of asserting a `not_comparable` pair that can no longer exist.
