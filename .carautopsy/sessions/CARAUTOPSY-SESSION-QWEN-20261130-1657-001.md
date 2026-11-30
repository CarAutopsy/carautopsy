---
session_id: CARAUTOPSY-SESSION-QWEN-20261130-1657-001
protocol: Project Session Handover Protocol v1.01
project: CarAutopsy
agent: QWEN
co_agents: []
date_utc: 2026-11-30
time_utc: "16:57"
repository: CarAutopsy/carautopsy
branch: fix/qwen-eea-mass-mapping-20261130
base_commit_sha: 7ff010d202e6399e6114ae5004e6edae5f3494fb
handover_commit_sha: f5cff0c7e99aaacde721ceaa9fe5ee7af7978150
open_prs: [188]
active_task: eea-mass-mapping-correction
task_state: complete
automation_state: PAUSED
status: COMPLETE
confidence: HIGH
next_action: "Owner reviews draft PR #188, then decides the EEA question: supply registration-grade max_permissible_mass_kg and own_weight_kg from another source, or reclassify EEA microdata as research-only. Apply docs/research/eea-mass-correction-proposal-20261130.json in a separate catalog batch PR."
owner_go_required: true
blockers: []
supersedes: null
superseded_by: null
---

# Project Session Handover

## Current objective

Work order `CA-QWEN-EEA-MASS-20261130`. Correct the EEA mass-column mapping so
that no statutory registration weight is fabricated from a non-statutory source
column, propose the catalog correction for owner approval without touching
`catalog/variants/`, and record exact offline verification counts.

## Repository state

- Repository: CarAutopsy/carautopsy
- Branch: `fix/qwen-eea-mass-mapping-20261130`, created from `origin/main` after
  a fresh fetch. [TRACE_EXECUTION]
- Base: `7ff010d202e6399e6114ae5004e6edae5f3494fb`. [TRACE_EXECUTION]
- Code commit: `f5cff0c7e99aaacde721ceaa9fe5ee7af7978150`, 10 files,
  +3538/-29. [COMMIT]
- Draft PR #188 against `main`, `isDraft: true`, not merged. Nothing was pushed
  to `main`. [TRACE_EXECUTION]
- The session started with the checkout on `fix/gpt-129-publication-path-guard`
  at `de8847d`, clean; that branch was left untouched. [TRACE_EXECUTION]

## Completed this session

- Confirmed the finding against the data rather than accepting it statically:
  `catalog/variants/` holds 120 records, 114 have both mass fields, **all 114**
  violate `max_permissible_mass_kg >= own_weight_kg`, all 114 are EEA-sourced,
  and all 114 carry `source_fields.record_id`. [TRACE_EXECUTION]
- Corrected `scripts/validate_bulk_source.py` and
  `scripts/validate_eea_with_adapters.py`: EEA `m (kg)` (mass in running order)
  now maps to `dimensions.mass_in_running_order_kg` and `Mt` (WLTP test mass) to
  `dimensions.test_mass_kg`. Neither mapper writes
  `dimensions.max_permissible_mass_kg` or `dimensions.own_weight_kg` any
  more. [COMMIT]
- Declared both new fields in `schemas/vehicle-variant.schema.json` with
  descriptions that forbid substituting them for the statutory fields. [COMMIT]
- Added `scripts/propose_eea_mass_correction.py`, which regenerates the proposal
  deterministically offline and supports `--check` to prove the committed
  artifact is byte-current. [COMMIT]
- Generated `docs/research/eea-mass-correction-proposal-20261130.json` covering
  all 114 records with `variant_id`, `catalog_path`, `eea_record_id`, old values,
  proposed values, the source EEA column per field, and the inversion in
  kg. [COMMIT]
- Added `tests/test_eea_mass_mapping.py`: 15 unittest tests covering both
  mappers, the schema declaration, proposal integrity and reproducibility, the
  fail-closed readiness gate, and the catalog mass invariant. [COMMIT]
- Updated six existing tests that encoded the fabricated-mass expectations
  (details under Decisions). [COMMIT]
- Ran a baseline suite in a throwaway `origin/main` worktree so pre-existing
  failures could be separated from regressions. [TRACE_EXECUTION]

## Decisions made

- Owner decision 2026-11-30: `own_weight_kg` / Eigengewicht is left null and is
  **not** derived by subtracting a driver mass from any EEA column. Deriving it
  would fabricate a motor-tax input. [OWNER_DECISION]
- Owner decision 2026-11-30: fix **both** mappers. The work order named only
  `scripts/validate_bulk_source.py`, but `scripts/validate_eea_with_adapters.py`
  carries the identical defect and is the mapper that actually produced the
  affected catalog rows. [OWNER_DECISION]
- Owner decision 2026-11-30: accept that EEA rows lose catalog eligibility as a
  consequence of the honest mapping. [OWNER_DECISION]
- `catalog/variants/` was not modified. The correction is a proposal for a
  separate owner-approved batch PR, as instructed. [OWNER_DECISION]
- No gate was changed. `GATE_FIELDS` and `REQUIRED_FIELDS` were left untouched;
  the changed eligibility outcome comes from the existing gate correctly
  rejecting data the source cannot support. [REASONED_ONLY]
- `source_fields.mass_kg` (the raw EEA column echo) keeps its existing key name
  so regenerated proposals do not drift from already-committed artifacts. Only
  the value's source variable was renamed. [REASONED_ONLY]
- Catalog invariant test asserts *violations ⊆ proposal* rather than a hard
  `max >= own`, because `catalog/variants/` is off-limits in this work order.
  It stays green after the owner's correction batch and fails immediately if a
  **new** record violates the invariant. Owner-approved approach. [OWNER_DECISION]
- Three `test_ingest_bulk_catalog.py` tests whose intent is staging writes,
  duplicate grouping and schema rejection — not EEA mass — now stub
  `ingest.validate_variant_readiness`, using the same idiom those tests already
  apply to `existing_catalog_records`, `detect_duplicates` and
  `Draft7Validator`. This preserves their coverage instead of asserting
  zero-counts that would test nothing. [REASONED_ONLY]
- Three tests whose subject genuinely *is* EEA gate readiness had their
  expectations updated to the honest values: `artifacts_written` 9 → 0 in
  `test_validate_eea_with_adapters.py` (renamed to
  `test_run_rejects_eea_rows_lacking_statutory_mass`),
  `gate_ready_after_resolution.count` 114 → 0 in `test_harvest_evidence.py`, and
  `readiness_gate_passing_before_research` 9 → 0 plus
  `gate_ready_after_resolution` 9 → 0 / pct 5.8 → 0.0 in
  `test_report_research_coverage.py`. [REASONED_ONLY]
- `.carautopsy/sessions/CURRENT.md` was deliberately **not** updated: it points
  at an OPENCODE session on `main`, and the work order reserves the state
  documents to another agent. [REASONED_ONLY]
- The generator was named `propose_eea_mass_correction.py` because
  `.gitignore:47` contains a `build_*.py` pattern that silently ignored the
  original `build_eea_mass_correction_proposal.py`. Renaming was preferred over
  `git add -f` against the repository's own ignore rules. [TRACE_EXECUTION]

## Verified

- `python -m unittest discover -s tests` on this branch → **Ran 932 tests,
  failures=12, errors=8, skipped=3**. [TRACE_EXECUTION]
- The same command in a detached `origin/main` worktree (baseline) → **Ran 917
  tests, failures=12, errors=8, skipped=3**. [TRACE_EXECUTION]
- Failing test **names** compared between branch and baseline → **identical set,
  21 names each**. Zero new failures; the 15 added tests all pass. The
  pre-existing failures are network-dependent tests (gemini `ReadTimeout` retry
  chains, one HTTP 404) that cannot pass under an offline work
  order. [TRACE_EXECUTION]
- `python scripts/validate_catalog.py` → exit 0, `Catalog validation passed: 120
  vehicle record(s)`. [TRACE_EXECUTION]
- `python scripts/catalog_quality.py --now 2026-11-30T00:00:00+00:00` → exit 0,
  `variants=120 completeness=0.2633 blocking=0`, report written only to the temp
  directory. [TRACE_EXECUTION]
- `python scripts/propose_eea_mass_correction.py --check` → exit 0, `up to date,
  114 records`. [TRACE_EXECUTION]
- `python -m unittest discover -s tests -p "test_eea_mass_mapping.py"` → 15
  tests, OK. [TRACE_EXECUTION]
- Adapter report after the fix, on
  `docs/data-sources/sample/eea_at_2018_wltp_sample.tsv` → `sampled=154
  passed=0 rejected=154 artifacts_written=0 catalog_variants_written=0`,
  reasons: `dimensions.max_permissible_mass_kg must be a finite positive number`
  ×154, `dimensions.own_weight_kg` ×9,
  `offers[0].purchase_price_excl_vat_eur must be a finite positive number`
  ×145. [TRACE_EXECUTION]
- `completeness=0.2633` is unaffected by the schema addition because
  `catalog_quality.coverage()` iterates a hardcoded `FIELD_SPECS` tuple, not the
  JSON Schema `properties`. [REASONED_ONLY]

## Not verified and known risks

- **Catalog data still carries the inverted masses.** The 114 records are
  unchanged by design; until the owner applies the proposal, any TCO figure
  computed from `catalog/variants/` still uses the wrong physical quantities for
  the BEV weight tier and the 3500 kg limit. [MISSING_CONTEXT]
- **EEA microdata can no longer feed the catalog gate at all.** `sampled=154
  passed=0`. This is honest but it is a product-level regression in coverage that
  only the owner can resolve. [REASONED_ONLY]
- Hosted CI was not run for PR #188 in this session; the work order is offline
  and no CI status was inspected. All evidence above is local. [MISSING_CONTEXT]
- The 12 pre-existing failures and 8 errors on `origin/main` were not
  investigated; they are outside this work order. [MISSING_CONTEXT]
- `test_harvest_evidence.py` still asserts `catalog_eligible` is true for a
  harvested variant in an earlier test that did not fail; whether that path
  should also become ineligible was not examined. [MISSING_CONTEXT]

## Next actions

1. Owner reviews draft PR #188 and decides the EEA question: source
   `max_permissible_mass_kg` (and `own_weight_kg` for BEVs) from a
   registration-grade source, or reclassify EEA microdata as research-only and
   stop feeding it to the catalog gate.
2. Owner applies `docs/research/eea-mass-correction-proposal-20261130.json` in a
   separate catalog batch PR; afterwards
   `python scripts/propose_eea_mass_correction.py --check` will report the
   proposal as stale and it can be retired.
3. Re-run the full suite and hosted CI on the exact final SHA once CI is
   available, and confirm the failing-name set still matches baseline.
4. Consider whether `test_harvest_evidence.py`'s remaining `catalog_eligible`
   assertion needs the same honest review.

## Owner decisions required

- Disposition of EEA microdata as a catalog source, given it cannot satisfy the
  statutory mass requirement. [OWNER_DECISION]
- Approval and scheduling of the 114-record catalog correction batch. [OWNER_DECISION]
- Whether the six updated test expectations are accepted as the honest baseline,
  in particular the three stubbed-readiness tests in
  `test_ingest_bulk_catalog.py`. [OWNER_DECISION]

## Do not do

- Do not merge PR #188, push to `main`, activate retrieval, call paid services,
  or change any gate.
- Do not repopulate `dimensions.max_permissible_mass_kg` or
  `dimensions.own_weight_kg` from any EEA column, and do not derive Eigengewicht
  by subtracting a driver mass.
- Do not edit `catalog/variants/` outside an owner-approved batch PR.
- Do not touch `country-packs/`, `apps/web/public/data/`, `data-connectors/`,
  `docs/operations/ROADMAP.md`, `NEXT_ACTIONS.md`, `CURRENT_STATE.md`, or
  `docs/research/at-tax-pack/`; another agent owns those.

## Context pointers

- docs/research/eea-mass-correction-proposal-20261130.json
- scripts/propose_eea_mass_correction.py
- tests/test_eea_mass_mapping.py
- scripts/validate_tco_readiness.py
- scripts/tco_engine.py
- docs/data-sources/bulk-source-selection.md

## References

- https://github.com/CarAutopsy/carautopsy/pull/188
- Work order CA-QWEN-EEA-MASS-20261130
- scripts/validate_eea_with_adapters.py lines 277-278 and 316-331 (pre-fix mapping)
- scripts/tco_engine.py lines 227 and 234 (consumers of the two statutory masses)
