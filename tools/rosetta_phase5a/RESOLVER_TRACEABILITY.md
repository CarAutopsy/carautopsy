# Phase 5a resolver requirement-to-test traceability

The resolver is an isolated synthetic prototype. No production catalogue,
database, engine, migration or publication path is modified. The tests are
executable and use synthetic fixtures only.

## T1 - Temporal applicability
- Explicit independent endpoint states (CLOSED / OPEN_CONFIRMED / UNKNOWN), not applicability aliases: `EndpointState`, `TemporalInterval.state`, `TemporalApplicabilityTests.test_r_a_endpoint_states_are_genuine_not_applicability_aliases`
- Certain / possible / none applicability: `TemporalInterval.classify`, `TemporalApplicabilityTests.test_t1_certain_possible_none_applicability`
- UNKNOWN is never an infinite interval: `TemporalInterval.classify`, `test_t1_unknown_interval_is_not_infinite`, `test_r_a_overlap_distinguishes_missing_possible_none_and_certain`
- Domain isolation (commercial offer vs production vs technical): `TemporalDomain`, `commercially_available_on`, `test_t1_current_commercial_offer_separate_from_production`, `test_r_a_temporal_domain_isolation`
- Imprecise endpoints do not falsely exclude: `TemporalInterval.classify`, `test_r_a_imprecise_month_does_not_false_exclude`
- Definite exclusion is conservative; missing evidence is UNKNOWN; possible overlap is distinct from no overlap and certain overlap: `temporal_overlap`, `test_r_a_overlap_distinguishes_missing_possible_none_and_certain`
- Negative uncertainty, non-closed endpoints carrying dates and unsupported open starts are rejected: `TemporalInterval.__post_init__`, `test_r_a_negative_uncertainty_rejected`, `test_r_a_unknown_endpoint_state_rejected`, `test_r_a_non_closed_endpoint_cannot_carry_date`, `ResidualCorrectionTests.test_unsupported_open_start_boundary_rejected`
- Historical effective dates remain applicable for a closed interval: `test_r_a_closed_historical_interval_applies_on_historical_effective_date`
- OPEN_CONFIRMED with coarse start remains POSSIBLE; exact start is certain only through observation: `classify`, `test_open_confirmed_coarse_start_is_not_certain`, `test_open_confirmed_exact_start_remains_certain_through_observation`
- Freshness uses observed_at + trusted evaluation date + pinned policy; replay is not always fresh; no end is not automatically fresh: `TemporalInterval.is_fresh`, `EvaluationContext`, `FreshnessTests`
- Replay cutoff cannot be caller-invented; trusted date required in every mode: `test_r_a_replay_cannot_invent_future_or_equal_trusted_cutoff`, `test_r_a_replay_with_stale_observed_evidence_is_not_fresh`, `test_r_a_observed_after_trusted_date_is_not_fresh`

## T2 - Assertion reconciliation
- Exact decimal and semantic comparison: `_pair_status`, `test_t2_exact_decimal_contradiction_model_y_110_vs_114`, `test_t2_exact_decimal_contradiction_model_3_88_vs_90`, `test_t2_semantic_mismatch_mro_vs_statutory_weight`
- No agreement from unknown semantics: `test_p0_3_unknown_measurement_semantics_no_agreement`, `test_r_b_textual_codes_keep_leading_zeros`
- Pinned, immutable, field/unit-bound tolerance policies: `TolerancePolicy`, `FIELD_TOLERANCE_POLICIES`, `tolerance_for_field`, `test_r_b_tolerance_tables_are_immutable`, `test_r_b_unit_is_bound_to_tolerance_policy`
- Numeric fields reject nonnumeric strings and containers; textual codes keep leading zeros: `Assertion.__post_init__`, `_normalize_external_value`, `test_r_b_nonnumeric_string_rejected_for_numeric_field`, `test_r_b_container_value_rejected`
- Duplicate IDs and invalid values are rejected: `test_p0_3_invalid_assertion_values_rejected`, `test_p0_3_duplicate_assertion_ids_rejected`
- Non-transitive tolerance chains do not auto-resolve: `test_p1_2_permutation_nontransitive_does_not_auto_resolve`, `test_r_b_permutations_are_deterministic`
- Mixed eligible review/use tiers still compare; attempted canonical promotion is blocked: `_allowed_uses`, `_pair_status`, `_validate_canonical`, `test_mixed_eligible_review_and_use_still_contradict`, `test_mixed_eligible_review_and_use_block_canonical`, `test_mixed_review_identical_positive_control`

## R-A / R-B - Explicit scope and eligible canonical selection
- Missing identity/revision/market/equipment/temporal/evidence review never establishes agreement: `_scope_reasons`, `ExplicitResolutionScopeTests`
- `_temporal_overlap(None, …)` is UNKNOWN: `temporal_overlap`, `test_r_a_overlap_distinguishes_missing_possible_none_and_certain`
- Eligible set built before reconciliation; canonical references only eligible assertions in scope: `_scope_reasons`, `reconcile_assertions`, `_validate_canonical`
- Regression A=100 / B=104 / C=999 (restricted or different configuration) across all permutations: `test_r_b_canonical_cannot_select_restricted_assertion_in_any_permutation`, `test_r_b_canonical_cannot_select_different_configuration_in_any_permutation`
- Selected normalized value and actual supporting evidence IDs only on success: `resolved_value`, `supporting_evidence_ids`, `test_r_b_canonical_returns_selected_value_and_actual_support`, `test_r_b_canonical_support_must_be_actual_evidence`, `test_r_b_canonical_must_cite_explicit_support`
- Canonical reviewer, rationale, policy and unique value required: `test_r_b_canonical_policy_must_be_pinned`, `test_r_b_canonical_requires_reviewer_and_rationale`, `test_r_b_canonical_nonunique_selected_values_rejected`, `test_r_b_canonical_selected_value_is_normalized`

## R-C / R-D / Mission D - Financial status and handoff
- No caller-overridable required-input profile; requirements derived from engine contract and validated payload: `ENGINE_REQUIRED_SCENARIO_INPUTS`, `_validate_scenario_payload`, `test_r_c_no_caller_required_input_profile`, `test_r_c_empty_payload_blocks_even_with_assumptions`, `test_r_c_each_missing_required_input_blocks`, `test_r_c_payload_contents_are_validated`
- Subject, acquisition mode and ownership dates bound to the handoff: `ScenarioBinding`, `test_r_c_cross_subject_payload_rejected`, `test_r_c_binding_must_match_status`, `test_r_c_used_requires_ownership_and_rejects_impossible_order`, `test_r_c_new_rejects_historical_ownership`
- Explicit manual consent and availability required; blocked modes never invoke engine: `test_r_c_assumption_requires_explicit_consent`, `test_r_c_assumption_requires_status_availability`, `test_p0_1_spy_engine_not_invoked_for_blocked_mode`
- Verified execution disabled; operating-only explicitly unsupported: `VehicleStatus.can_calculate_verified`, `test_r_c_operating_only_explicitly_blocked`, `test_p0_2_manual_estimate_promotion_blocked`
- Engine response validation: provenance, receipt, totals, exact int cents, sanitized exceptions, validated-cost capture: `_validate_engine_response`, `EngineResponseValidationTests`
- Commercial visibility derived from scoped offers (`OfferEvidence`, `derive_commercial_visibility`, `VehicleStatus.effective_commercial_visibility`), including hidden/restricted blocking without engine call: `test_t6_commercial_visibility_derived_from_scoped_offers`, `test_rights_and_visibility_block_handoff_without_engine_call`
- No synthetic offer is generated by `VehicleStatus`; used/manual scenarios can proceed without current commercial offers: `test_no_synthetic_offer_leaves_visibility_hidden_but_financial_path_independent`
- Empty market does not bypass scoping: `VehicleStatus.effective_commercial_visibility`, `derive_commercial_visibility`
- Offers must match subject, market and commercial domain: `test_offers_must_match_subject_market_and_commercial_domain`
- Identity resolution remains separate from financial readability: `test_identity_resolution_remains_separate_from_financial_readiness`, `test_unsupported_modes_remain_explicitly_blocked`
- Tesla regression EUR 37,009.80, `verified_calculation=false`, no promotion: `test_stage_c_financial_handoff_assumption_scenario_37009_80`, `test_r_d_actual_engine_tesla_regression`

## T4 - Legacy preservation
- Accepted legacy input/output pairs preserved by digest: `preserve_legacy_scenario`, `LegacyScenarioRecord`, `test_t4_legacy_presumed_never_authorizes_verified_calculation`
- `LEGACY_PRESUMED` is an audit label and never authorizes verified calculation: `TechnicalIdentityConfidence.LEGACY_PRESUMED`, `VehicleStatus.financial_readiness`, `financial_handoff`

## T5 - Pinned registries
- Evidence, semantic, rights, tolerance and freshness registries are immutable proxies: `REGISTRIES`, `test_t5_registries_are_pinned_and_immutable`
- Unauthorized registry revision is rejected by digest: `registry_digest`, `all_registries_digest`, `verify_registries`, same test

## T6 - Public rights projection
- Restricted values, labels, source names, identifiers and diagnostics are absent from public projection: `project_public`, `test_t6_restricted_evidence_never_reaches_public_projection`
- Publication requires explicit authorization; missing source rights are not permission; user-supplied data is not public by default; restricted dependencies are excluded: `project_public`, `test_t6_missing_publication_authorization_returns_empty_projection`, `test_t6_missing_source_rights_are_not_permission`, `test_t6_user_supplied_scenario_data_is_not_public`
- Unhashable blockers are filtered instead of crashing: `project_public`, `test_t6_unhashable_blockers_are_filtered`
- Diagnostics are allow-listed codes, not free text: `PUBLIC_DIAGNOSTIC_CODES`, same test
- A permissive source map cannot override a restrictive assertion label: `test_t6_permissive_source_map_cannot_override_restrictive_assertion`
- Derived outputs only digest rights-cleared material: `PublicProjection.digest`, same tests

## T7 - User disambiguation
- Documented, undocumented and provisional choices map to the four approved tiers: `resolve_user_disambiguation`, `IDENTITY_CONFIDENCE_TIERS`, `test_t7_all_identity_tiers_and_scenario_local_user_input`
- User input remains scenario-local; verified exact is never inferred: same test

## T8 - Historical price gaps
- Unknown price remains unknown and commercial visibility is preserved: `HistoricalPriceGap`, `project_historical_price`, `test_t8_unknown_historical_price_stays_unknown_and_visibility_preserved`
- Supersession events are append-only and duplicate event IDs are rejected: `SupersessionEvent`, `append_supersession`, same test

## T9 - Oracle manifest
- Reviewed oracle manifest with fixture hashes, implementation hashes, complete case coverage and independent reviewer receipts: `oracle_manifest.json`, `oracle_fixtures.json`, `load_oracle_manifest`, `verify_oracle_manifest`, `test_t9_oracle_manifest_has_reviewer_receipts_and_fixture_hashes`
- Empty, incomplete, failed or mismatched review manifests are rejected: `verify_oracle_manifest`, same test

## T10 - Deterministic canonical selection
- Deterministic selection validates an explicit reviewed decision; no automatic first-ID/value choice: `select_canonical`, `test_t10_canonical_selection_is_permutation_deterministic`
- One-shot iterables are materialized before repeated use: `select_canonical`, `incremental_equivalence`, `test_t10_canonical_selection_is_permutation_deterministic`, `test_t13_synthetic_regeneration_matches_incremental_updates`
- Ineligible assertion cannot be forced as canonical: `test_t10_canonical_never_selected_from_ineligible_assertion`

## T11 - Replay and live freshness
- Historical replay reproducible by digest; live freshness expires against trusted date: `ReplayReceipt`, `record_replay`, `replay_matches`, `live_freshness_expired`, `test_t11_replay_reproducibility_and_live_expiry`

## T12 - Canonical engine parity
- Input, output, evidence and policy revision digests: `scenario_parity_receipt`, `verify_scenario_parity`, `test_t12_scenario_parity_includes_evidence_and_policy`
- Parity hashes actual assertion contents, source artifacts, engine revision and country pack; incomplete receipts are rejected; changed content under the same ID invalidates parity: `scenario_parity_receipt`, `verify_scenario_parity`, `test_t12_changed_assertion_content_invalidates_parity`, `test_t12_scenario_parity_requires_complete_receipt`
- Forged canonical policy digest is rejected and never carried into parity receipts: `_validate_canonical`, `test_t12_forged_policy_digest_is_rejected`
- Empty policy digest and incomplete parity receipts are rejected; assertion digest includes rights, review, permits, dependencies and temporal content: `_validate_canonical`, `verify_scenario_parity`, `scenario_parity_receipt`, `test_t12_scenario_parity_requires_complete_receipt`, `test_t12_changed_assertion_content_invalidates_parity`
- Synthetic regeneration compares complete logical records: `regenerate_synthetic_records`, `incremental_update_records`, `test_t13_synthetic_regeneration_matches_incremental_updates` extended coverage

## T13 - Synthetic regeneration equivalence
- Synthetic regeneration equals incremental update: `SyntheticUpdateEvent`, `regenerate_synthetic`, `incremental_update`, `incremental_equivalence`, `test_t13_synthetic_regeneration_matches_incremental_updates`

## T14 - Conditional Austrian statutory mass
- 75 kg subtraction only from complete documented Austrian registration evidence; never generic MRO: `MassEvidence`, `derive_austrian_statutory_mass`, `test_t14_conditional_austrian_mass_derivation`
- The 75 kg adjustment is pinned, requires a source identifier and rejects arbitrary adjustments: `test_t14_conditional_austrian_mass_derivation` extended cases
- Registered aggregate power requires applicable, eligible evidence: `aggregate_continuous_power`, `test_t15_per_motor_power_never_becomes_aggregate`
- Statutory defaults require an authorized country-pack rule and proof of the missing registration entry: `registration_document_default`, `test_t17_missing_catalogue_evidence_never_triggers_default`

## T15 - Per-motor ratings
- Per-motor ratings never become registered aggregate continuous power: `MotorRating`, `aggregate_continuous_power`, `test_t15_per_motor_power_never_becomes_aggregate`

## T16 - Distinct technical reference rows
- Identical commercial names with differing WLTP remain distinct rows: `TechnicalReferenceRow`, `preserve_reference_rows`, `test_t16_distinct_reference_rows_with_identical_commercial_names`

## T17 - Statutory defaults
- Missing catalogue evidence never triggers a registration-document default: `registration_document_default`, `test_t17_missing_catalogue_evidence_never_triggers_default`

## Changed expectations (documented)
- `test_p1_1_temporal_aliases` was removed because applicability aliases were rejected by the foundational audit; replaced by `test_r_a_endpoint_states_are_genuine_not_applicability_aliases`.
- `provided_inputs`, `required_inputs` and `required_inputs_missing` were removed from `VehicleStatus`; readiness is computed from actual payloads.
- `test_p0_3_applicability_filters_different_configurations` asserts pre-pair ineligibility rather than a `not_comparable` pair.
- Preserved behavioral coverage: the original 8 probe tests and the earlier 106 resolver tests remain executable with their original expectations.
