# TERMINUS B020 — Evidence Eligibility Forensics

- Operation: TERMINUS B020 — EVIDENCE ELIGIBILITY FORENSICS
- Agent: FreeBUF
- Repository: https://github.com/CarAutopsy/carautopsy
- PR: https://github.com/CarAutopsy/carautopsy/pull/543
- Branch: `research/rosetta-europe-ii-terminus-b002`
- Mandatory start HEAD: `9ac1624a30fefd095ba5f35e0c5fc98759ff2464` (expected tree `3f5b06fc4942220d8ba8da12c730d4ecf65ea536`; observed at build `9ac1624a30fefd095ba5f35e0c5fc98759ff2464`, tree `3f5b06fc4942220d8ba8da12c730d4ecf65ea536`)
- Engineering database reference: `a990f730c31264bf6a7973e3edb35d5d9eca3e8a` (tree `a123a03c4de153318bfa0097392985972ecbec99`; observed `a990f730c31264bf6a7973e3edb35d5d9eca3e8a`, tree `a123a03c4de153318bfa0097392985972ecbec99`)
- B015 checkpoint: `f3191626ed37d245d6d1619a6ad64e4a8ce21972`; B012-R1 reference: `e1cd1f82721b0269c81b75c333f95f3076d7e88f`
- Constraint: research-only. No production DB/inventory/SQLite/admission/script change, no approval, no merge, no external contact.

## Executive verdict

The B017 zero counts are **real under the admission evidence gate**, but they are **not mostly primary-evidence absence**. They are dominated by legacy schema/metadata gaps and strict field/date rules, with some genuinely missing evidence and technical inputs. Strict readiness is **UNDEFINED/CONTRADICTORY** as repository policy; do not treat it as a measured repository failure.

| Metric | Classification | Result |
|---|---|---|
| Matrix readiness | REPOSITORY_ENFORCED (calculation eligibility only) | 89/89 pairs |
| Technical completeness (B017 named metric) | RESEARCHER_PROPOSED; underlying M1 BEV admission technical rule REPOSITORY_ENFORCED | 6/89 pairs |
| Price evidence eligibility | Named aggregate UNDEFINED; admission offer gate REPOSITORY_ENFORCED | 0/89 pairs |
| Statutory evidence eligibility | Named aggregate UNDEFINED; admission spec gate REPOSITORY_ENFORCED | 0/89 pairs |
| Evidence approval | REPOSITORY_ENFORCED review gate; aggregate undefined | 0/89 pairs (reviews.json empty) |
| Calculation eligibility | REPOSITORY_ENFORCED matrix/engine contract | 89 matrix; 88 BEV conditional draft smoke constructible; 0 publication-ready |
| Human admission | REPOSITORY_ENFORCED | 0/89 pairs |
| Commercial availability | REPOSITORY_DOCUMENTED reviewer scope; automated metric UNDEFINED | 45 configs lack applicable_markets; 6 archived AT non-offer decisions pending owner |
| Strict calculation ready | CONTRADICTORY historical definitions; no repository policy | B017 composite 0/89; B009 8 not reproducible; policy status UNDEFINED |

## Task 1 — actual eligibility contracts

Exact functions, line numbers, required fields, provenance, market differences and missing-data behavior are in `metric_policy_definitions.json`. Key distinctions:

- `evaluate_tco_readiness()` (`scripts/build_r_int_009_artifacts.py`) defines **matrix readiness**. It checks numeric fields, a positive non-promotional EUR offer per market, and `readiness_blockers()` (identity/quarantine/tco_holds). It does **not** require price evidence metadata, assertion evidence metadata, a digest-bound review, or `applicable_markets`.
- `ledger_admission.validate()` (`scripts/ledger_admission.py`) defines **human admission** and the price/technical/statutory sub-gates. It requires explicit `applicable_markets`, M1 BEV, resolved identity, no holds/conflicts/estimated fields, full technical fields, one assertion/provenance per field with allowed evidence metadata, one admissible dated gross EUR offer per declared market, digest-bound APPROVED review, and an engine smoke test.
- `tco_adapter`, `validate_tco_readiness`, `tco_engine.calculate_tco` and `engine/countries/*` define **operating-cost calculation**. Draft packs are allowed for conditional smoke; production publication is refused while tax packs are draft. **Ownership cost** (`engine/valuation/depreciation.ownership_cost`) requires an AT/EUR TCO result, so DE ownership-cost mode is unsupported by contract.
- By market: AT BEV matrix/engine requires `at_own_weight_kg`, positive GVW, continuous power, consumption and AT/EUR offer; DE BEV requires 0 < GVW <= 3500, consumption and DE/EUR offer; DE alone does not require AT own weight. AT+DE requires one offer per market. AT `uvp_gross` allows source_kind OEM only; DE allows OEM or ADAC; BDP requires explicit `bdp_approved`.
- B017 `technically_complete`, `price_evidence_eligible`, `statutory_evidence_eligible` and `strict_calculation_ready` are **researcher-proposed** operationalizations, not standalone repository policy names. They are kept labelled.

## Task 2 — all 89 market pairs at a990f730

- 89 pairs across 45 configurations (44 dual-market, 1 DE-only MG3 ICE). All 89 have a matrix-ready calculation flag at `a990f730c31264bf6a7973e3edb35d5d9eca3e8a`.
- Technical completeness: **6** pairs (all six are Tesla Model Y Juniper Long Range AWD / Long Range RWD / Performance × AT+DE).
- Price evidence eligible: **0**; statutory evidence eligible: **0**; B017 strict composite ready: **0**; production admission eligible: **0**.
- Human review approved: **0**; pairs with unresolved identity status: **0**; pairs without `applicable_markets`: **89**; pairs with active holds: **4**.
- Per-pair identity, offer, source market, price/currency/gross-net/promo status, date precision, source reference, source hash status, required specs, statutory evidence failures, provenance links, approval, runtime adapter availability, operating/ownership mode results and exact exclusion reasons are in `market_pair_89_field_trace.json`.
- Runtime adapter availability: no catalog/variants record uses these 45 canonical IDs; `build_engine_payload` provides a BEV inventory smoke path, and `ledger_admission.engine_check` is available. The single ICE pair's inventory payload path is not implemented by `build_engine_payload`; its non-BEV admission policy is undefined.

Operating-cost mode vs ownership-cost mode:

- Matrix: 89/89 numeric calculation-ready.
- Operating-cost draft contract: 88 BEV pairs satisfy the static contract; the 1 ICE pair has an undefined inventory payload path. All tax packs are draft; publication is refused.
- Ownership-cost contract: 44 AT pairs have an AT route conditional on TCO + explicit acquisition/residual assumptions; 45 DE pairs are unsupported because `ownership_cost()` requires AT/EUR. No pair is production-ready.

## Task 3 — why the evidence gates collapse to zero

Category counts for every failed requirement (primary occurrence, secondary occurrence, unique pairs):

| Code | Category | Primary occ. | Secondary occ. | Primary pairs | Any pairs |
|---|---|---:|---:|---:|---:|
| A | PRIMARY_EVIDENCE_GENUINELY_MISSING | 285 | 0 | 80 | 80 |
| B | EVIDENCE_ALREADY_ARCHIVED_BUT_UNLINKED | 27 | 1542 | 26 | 79 |
| C | EVIDENCE_PRESENT_LEGACY_SCHEMA | 2302 | 0 | 89 | 89 |
| D | EVIDENCE_LOST_IN_SQLITE_PROJECTION | 0 | 0 | 0 | 0 |
| E | EVIDENCE_LOST_IN_JSON_PROJECTION | 0 | 275 | 0 | 8 |
| F | MARKET_REFERENCE_MISMATCH | 0 | 0 | 0 | 0 |
| G | DATE_PRECISION_INSUFFICIENT | 86 | 0 | 77 | 77 |
| H | HUMAN_APPROVAL_PENDING | 89 | 0 | 89 | 89 |
| I | SOURCE_CONTRADICTION | 13 | 0 | 13 | 13 |
| J | IDENTIFICATION_UNRESOLVED | 0 | 0 | 0 | 0 |
| K | PROMOTIONAL_OR_HISTORICAL_ONLY | 1 | 0 | 1 | 1 |
| L | POLICY_UNDEFINED | 1 | 0 | 1 | 1 |
| M | RESEARCHER_CLASSIFICATION_ERROR | 0 | 0 | 0 | 0 |
| N | OTHER_DOCUMENTED_REASON | 129 | 0 | 89 | 89 |

**Price evidence zero.** All 114 offers on the 89 pairs fail the admission offer gate: source_kind, source_market and value_status are null on every offer; 103/114 use a legacy `price_basis` not in `{uvp_gross, bdp_gross}`; 86/114 lack an ISO day `price_date` (72 missing, 14 month-only `2026-12`); 40/114 lack `source_url`; 25 pairs have two offers, of which 9 have differing price values. Only 11 offers use `uvp_gross`, and none passes all metadata fields. The matrix does not ask for these fields, which is why 89 matrix-ready pairs and 0 evidence-eligible pairs coexist.

**Statutory evidence zero.** All 317 spec assertions on the 45 pair configurations lack `source_url`, `source_market` and `value_status`; every `source_kind` is a legacy class (`NEXUS PUBLIC_ONLY`, `MOTOR ATLAS`, `Canonical catalogue`, `RESEARCH PACKET PUBLIC_ONLY`, `OEM PRICELIST PUBLIC_ONLY`) outside admission classes; every `basis` is null. 83/89 pairs are also technically incomplete; the 6 technically complete Tesla pairs still fail statutory evidence on metadata/basis. The six Germany-only rows are not in the 89 pairs; they are better shaped (`ADAC`, `DE`, direct URL in `source_id`) but still need `source_url`, `value_status`, `30_MIN` basis, ISO day date and review.

**Legacy-assertion investigation.** Yes, legacy assertions with plausible values and source IDs are rejected. 86 of 113 unique source IDs on the 89 pairs appear in tracked non-inventory research/catalog files, and 3 offers match archived B005 URLs by exact URL. These are **recoverable references**, not verified admission evidence: all still need source-document checks and allowed metadata. B020 does not silently reclassify any evidence as VERIFIED.

**Projection.** SQLite schema lacks `source_url`, `source_market`, `value_status` columns for these evidence fields; the admission gate reads JSON, so SQLite is not the cause of the zero count. Four positive-control configurations (8 market pairs) have richer legacy catalog records/evidence artifacts outside the consolidated inventory projection; this is tracked as a secondary JSON-projection finding, not automatic proof.

**Recoverable evidence and exact transformations.** `recoverable_evidence_register.json` lists source references per pair and the 10 OpenCode 2 repair transformations. Headline actions: normalize legacy price_basis only after verification (103 offers); backfill offer provenance metadata and ISO-day dates (114 offers); resolve 25 multi-offer pairs (9 value conflicts); re-link 317 assertion evidence records with allowed classes/bases after review; complete missing technical fields for 83 pairs; add `applicable_markets` (89 pairs); add digest-bound reviews only after gates pass; extend SQLite only if provenance parity is required.

## Task 4 — positive controls

| Control | Primary canonical ID(s) | In 89 pairs? | Catalog/evidence/run present? | Prior approval? | Current admission result | Rejection justified? |
|---|---|---|---|---|---|---|
| Renault 5 E-Tech Techno 150 | `renault.r5.i.techno-150-comfort-range.hatchback.my2026.bev` | yes | yes | no (reviews empty; reviewed_by null) | rejected by strict admission | yes for admission; no for conditional demonstration |
| Renault Scenic Iconic 220 Long Range | `renault.scenic.i.iconic-220-long-range.suv.my2026.bev` | yes | yes | no (reviews empty; reviewed_by null) | rejected by strict admission | yes for admission; no for conditional demonstration |
| Kia EV3 Air Standard | `kia.ev3.sv.air-standard-range.suv.my2027.bev` | no | yes | no (reviews empty; reviewed_by null) | rejected by strict admission | yes for admission; no for conditional demonstration |
| Tesla Model Y RWD Juniper | `tesla.model-y.juniper.standard-rwd.my2025.bev` | yes | yes | no (reviews empty; reviewed_by null) | rejected by strict admission | yes for admission; no for conditional demonstration |
| Volkswagen ID.3 Neo 79 Style | `volkswagen.id-3.neo-e3.style-79-kwh.hatchback.my2026.bev` | yes | yes | no (reviews empty; reviewed_by null) | rejected by strict admission | yes for admission; no for conditional demonstration |

All five historic controls have catalog records, evidence artifacts and engine run/scenario files at a990f730. All are `acceptance_class: CONDITIONAL_SCENARIO_CANDIDATE` with `publication_ready: false`; no control has an admission review. Former runs relied on draft tax packs, unsourced defaults, approximate fields and RESEARCH_ONLY source licences. Kia EV3 Air Standard is not in the 89 matrix-ready pairs. Tesla Model Y RWD Juniper is represented by both Standard RWD (conflict-held) and Long Range RWD inventory IDs; the primary label resolves to Standard RWD and the sibling is recorded. Detail is in `positive_control_verification.json`.

## Task 5 — external acquisition minimization and Germany-only six

- Existing B017 groups reconciled: **19** total — **9 confirmed**, **10 conditional**. No external contact sent; 0 emails; 0 forms.
- Confirmed groups remain potential requests. Seven conditional identity/AT-weight groups require owner AT scope and identity confirmation before contact. The 3 conditional non-offer groups (Lucid, Renault, Hyundai; 6 variants) should **not** receive AT weight/price requests if the owner accepts the archived official AT non-availability evidence; their remaining blockers are DE admission evidence, identity/market scope and review.
- Every group has exact target IDs, missing document/field, archive records searched, public-evidence status, identity prerequisite, necessity, and owner-approval limits in `external_acquisition_minimum.json`.
- Germany-only six: all 6 have archived AT non-availability evidence hashes verified (Renault AT list has day date 16.10.2026; Hyundai list is July 2026 month precision; Lucid page has no explicit document date). **No AT own weight is required or requested for DE-only scope.**
- Six Germany-only remaining DE fields: identity `RESOLVED_CONFIGURATION`; owner market decision for `applicable_markets=['DE']`; DE offer ISO-day date (currently `2026-12`), `source_kind` (ADAC/OEM), `source_market=DE`, `value_status=VERIFIED`; spec assertion `source_url` (direct ADAC URL currently stored in `source_id`), `value_status`, `30_MIN` continuous-power basis; no missing DE numeric specs; digest-bound APPROVED review; DE engine smoke. Detail in `germany_only_six_remaining_fields.json`.

## Task 6 — owner action package

- Revalidated all **112** existing decisions against the current a990 row digests: **112/112 match**, 0 digest mismatches, 0 stale after revalidation. Statuses: **72 READY**, **24 CONDITIONAL** (plus other non-actionable statuses as recorded in B017).
- New B020 policy decisions: **8** (strict readiness, legacy evidence migration, price-basis mapping, source-kind mapping, SQLite provenance, DE-only no-AT-weight, multi-offer rule, legacy catalog reuse).
- `OWNER-ACTIONS.md` separates the nine requested categories: identity approvals, duplicate mappings, generation decisions, market non-availability, price evidence, statutory evidence, policy decisions, items owner approval cannot resolve, and external acquisition groups requiring authorization. `owner_decision_revalidation.json` contains every decision with primary/conflicting evidence, recommendation, consequences, dependencies and current engineering row digest.
- **No approval recorded**: `reviews.json` remains `{}`, all 112 existing decisions remain PENDING, all new policy decisions PENDING.

## Task 7 — publication and remaining blockers

Deliverables are published only under `data/research/terminus_b020/` on PR #543 at the result head recorded in the final receipt. Hashes are in `SHA256SUMS`.

Exact remaining blockers:

1. Undefined/contradictory strict-readiness policy (define or retire; do not treat as measured failure).
2. Legacy schema/metadata gaps across 114 offers and 317 assertions; no source may be marked VERIFIED without document review.
3. Missing or imprecise offer dates (86 offers) and missing offer URLs (40 offers).
4. 25 multi-offer pairs with 9 value conflicts; 4 active conflict-held pairs.
5. 83/89 technically incomplete pairs; missing technical inputs and assertion provenance.
6. All 89 pairs lack `applicable_markets` and a digest-bound APPROVED review.
7. External evidence/identity requests (9 confirmed groups; 7 conditional AT groups; 3 non-offer groups only if owner does not accept archived non-availability).
8. Six Germany-only rows still need identity resolution, DE scope approval, ISO-day DE offer metadata, assertion metadata, and independent review.
9. SQLite projection lacks strict provenance columns (not the cause of the JSON gate zero).
10. Positive controls remain conditional demonstrations only; no historic assumption-based run is current admission.

## Checks

- Reference HEAD/tree checked: a990f730 / a123a03...; start 9ac1624a / 3f5b06fc observed.
- All 89 B011 membership pairs counted; 89/89 matrix-ready; 6 technical; 0 price; 0 statutory; 0 B017 strict; 0 approved.
- All 112 existing owner decisions digest-revalidated against a990; 0 mismatches.
- `sha256sum -c SHA256SUMS` must pass before publication.
