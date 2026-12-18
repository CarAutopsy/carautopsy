# TERMINUS B017 — Evidence and Commercial Readiness Closure

- Operation: TERMINUS B017 — EVIDENCE AND COMMERCIAL READINESS CLOSURE
- Agent: FreeBUF
- Repository: https://github.com/CarAutopsy/carautopsy
- PR: https://github.com/CarAutopsy/carautopsy/pull/543
- Branch: `research/rosetta-europe-ii-terminus-b002`
- Start HEAD: `e1cd1f82721b0269c81b75c333f95f3076d7e88f` (tree `10b5005b82edbea39474c8652ae713a074826aaa`)
- Authoritative database reference: `2509e0d1a3cfb4868ae269d6069b2120a7ff02b4` (tree `8cd5d54c782688be2a23df39d327ec7e0e1fdd9e`)
- B015 checkpoint published during execution: `f3191626ed37d245d6d1619a6ad64e4a8ce21972` (tree `35a2d0619aaaa56801762911947a06acf6e75983`)
- Production database / inventory / admission rules / reviews: **not modified**
- Human approvals created: **0**
- Merge performed: **0**
- External contact sent: **0**

## Task 1 — All 89 matrix-ready market pairs

- Pairs reviewed: **89** (45 unique configurations: 44 dual-ready + 1 DE-only).
- Existing matrix calculation eligibility (`matrix_ready`): **89 pairs** by documented `evaluate_tco_readiness` flags.
- Production-admission technical completeness: **6 pairs** — 3 Tesla Model Y Juniper configurations (Long Range AWD, Long Range RWD, Performance), each AT and DE. They have all five M1 BEV technical inputs, a battery field, AT own weight where AT, and matching single assertions/provenance. Four further Model Y Standard RWD pairs were not complete because of duplicate assertions and an active WLTP conflict.
- Price evidence eligible under admission rules: **0 pairs**. No pair has exactly one admissible offer with `uvp_gross`/`bdp_gross`, ISO day effective date, allowed VERIFIED source kind/market and direct HTTPS URL. 25 pairs carry multiple observations for the same market; 61 pairs lack an ISO-day effective date (month-only or missing `price_date`); source_kind/value_status are absent on all inspected pair offers.
- Statutory field evidence eligible: **0 pairs**. Existing spec assertions lack the admission evidence fields (`source_url`, `source_market`, `value_status`) and allowed source kinds; `at_own_weight_kg` is missing for every AT pair in the population.
- Strict calculation ready (conservative B017 composite): **0 pairs**, exact IDs `[]`. This metric has no standalone repository policy definition and is reported as `UNDEFINED_POLICY`; technical completeness (6) is reported separately above.
- Human review approved: **0 pairs** (`reviews.json` is empty). Production admission eligible: **0 pairs**. All 89 rows also lack an `applicable_markets` declaration.
- Engine smoke evidence recorded: 18 pairs from the readiness matrix `scenario_verified` flag; no new engine smoke run was performed.
- Prior claims of 64 technically complete, 446 evidence-approved and 8 strictly calculation-ready pairs were **not reproducible**; old values were not forced. Record-level membership is in `matrix_89_pair_assessment.json` and `strict_readiness_membership.json`.

## Task 2 — All 37 B002 configurations

- Configurations reviewed: **37**.
- Engineering classification: 13 AT applicable, 6 AT non-offered evidence pending approval, 15 identity unresolved, 3 duplicate mapping pending.
- Research classification: **24 identities supported, 13 unresolved**.
- Reconciliation: 13 engineering unresolved IDs are the same 13 research unresolved commercial identities; the other 2 engineering unresolved rows are smart #5 Pro+ Black Collection and Premium AWD, which are research-resolved identities but still lack official AT trim/offer identity. Supported = 13 + 6 + 3 + 2 = 24.
- Potentially admissible solely through legitimate owner decisions: **0**. All 37 still need verified price/effective-date evidence, declared market scope, resolved inventory identity status and independent REVIEW approval; technical assertions also fail admission evidence rules.
- Requiring external documents: **37**. No B002 row is production-admission ready; all human approvals remain pending.

## Task 3 — Six Germany-only candidates

Reviewed exact IDs: `lucid.gravity.grand-touring.awd.bev`, `renault.r4-e-tech.52-kwh.advance.bev`, `hyundai.inster.42-kwh.trend.fwd.bev`, `hyundai.inster.49-kwh.trend.fwd.bev`, `hyundai.inster.49-kwh.lounge.fwd.bev`, `hyundai.inster.49-kwh.prime.fwd.bev`.

- AT non-availability archived evidence verified by SHA-256 for all **6/6** candidates (Lucid page, Renault AT price list, Hyundai AT price list); archived copies exist and match the B012 source hashes.
- Archived OEM document date check: Renault AT price list carries **Datenstand 16.10.2026**; Hyundai AT price list carries **Preisliste Juli 2026** (month precision); Lucid archived page has no explicit document date found. None is a dated German price offer, so no date was transferred or invented.
- German admission requirements still open for each row: owner DE-only scope approval, identity-status approval, generation decision, admissible dated DE gross price offer, VERIFIED technical assertions/provenance, and digest-bound human review.
- German admission ready: **0/6**. AT own weight was not inferred and is not required for DE-only scope.
- Each row's DE offer has `price_date = 2026-12` (month only), `source_kind`/`value_status` absent and assertions without required evidence fields.

## Task 4 — Owner decision package

- Decisions preserved: **112** total; **72 READY_FOR_OWNER_DECISION**, **24 CONDITIONAL_DECISION**, 10 MISSING_EVIDENCE, 3 RESEARCH_ONLY, 2 DUPLICATE_OBSERVATION, 1 ALREADY_RESOLVED.
- Organized into seven dependency-aware groups in `owner_decision_groups.json`: identity/duplicates, generation, price/source, technical/WLTP + evidence acquisition, market applicability, quarantine/history, potential production admissions. Group 7 has **0** admissions because no decision has PRODUCTION_ADMISSION purpose and production admission ready remains **0**.
- All human approvals remain **PENDING**. No automatic approval was created.

## Task 5 — External acquisition

- FreeBUF original private drafts: **8**; OpenCode original drafts: **19**; duplicate drafts: **9**; unique request groups: **19** = **9 confirmed** + **10 conditional**.
- Verified all 19 OpenCode draft bodies against full target registers: 18 already matched; `EXT-REQ-SMART-IDENTITY-AT` listed only 2 variants and omitted `smart.5.pro.rwd.bev`, `smart.5.premium.rwd.bev`, `smart.5.brabus.awd.bev`. Corrected package lists all **5** variants.
- Conditional non-offer candidates not required if market absence is accepted: 3 groups / 6 variant targets.
- Consolidated private German package: `C:/Users/Architekt/Documents/GitHub/Projects/_b002_cache/archive/private/TERMINUS-B017-ACQUISITION-PACKAGE-DE-UNSENT.md` (outside Git), SHA-256 `2bcf8530a0d8f47d7cc0eadd3309c04f2177401732b46bae96ac58da7888ded6`. Status: **UNSENT**.
- No emails sent, no forms submitted, no external contact, no private correspondence in public Git.

## Task 6 — B015 synchronization

- B015 checkpoint published as `f3191626ed37d245d6d1619a6ad64e4a8ce21972` (tree `35a2d0619aaaa56801762911947a06acf6e75983`). Revalidated all 48 decision configurations against B015.
- B015 changed 57 of 1353 inventory rows globally (52 completeness_score, plus 4 market_observations, 1 quarantine_notices and 1 specs/assertions/provenance row).
- Of the 48 decision configurations, **3 rows** changed at B015 (completeness_score only):
  - `tesla.model-3.highland.long-range-rwd.bev`: 35 -> 45; digest `19c57407...` -> `fcbc99ae...`
  - `tesla.model-3.highland.performance.bev`: 35 -> 45; digest `c59b8140...` -> `77787d15...`
  - `xpeng.g9l.standard.rwd.my2026.bev`: 60 -> 20; digest `274089b4...` -> `269c3ab8...`
- **12 attached stale decision digest references** were found and repaired in the B017 owner decision package; 0 stale references remain after repair. Decision statuses and counts did not change; all approvals remain PENDING. The B012 baseline files are preserved unchanged; B017 `owner_decision_groups.json` carries the repaired B015 digest bindings and `decision_digest_revalidation.json` records the repair.
- Full details: `decision_digest_revalidation.json`.

## Undefined policy metrics

The repository does not define standalone policies for `technically_complete`, `evidence_approved`, or `strict_calculation_ready` as market-pair metrics. B017 reports each with an explicit operational definition in the artifacts and marks the metric definitions with `UNDEFINED_POLICY` where no standalone policy exists. This is why the old aggregate claims were not reproduced.

## Public artifacts

- `B017-EVIDENCE-REPORT.md`
- `matrix_89_pair_assessment.json`
- `strict_readiness_membership.json`
- `b002_37_eligibility.json`
- `germany_only_six_assessment.json`
- `identity_weight_classification_reconciliation.json`
- `owner_decision_groups.json`
- `OWNER-REVIEW-FINAL.md`
- `remaining_external_evidence.json`
- `decision_digest_revalidation.json`
- `SHA256SUMS`
