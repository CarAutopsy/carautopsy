# Next Actions

> **RETIRED 2026-12-02 — historical snapshot, not maintained.** Owner decision D4 ([#200](https://github.com/CarAutopsy/carautopsy/issues/200#issuecomment-7357687714), work order [#206](https://github.com/CarAutopsy/carautopsy/issues/206)). The content below is the state as last reconciled on 2026-11-30 and is kept unchanged as a record. For live state use open GitHub issues and pull requests and the append-only handovers in `.carautopsy/sessions/`. For sequence and still-binding owner decisions use [ROADMAP.md](ROADMAP.md). For agent and review rules use [AGENTS.md](../../AGENTS.md). Do not update this file.


**Last reconciled:** 2026-11-30  
**Authoritative sequence:** [ROADMAP.md](ROADMAP.md)  
**Base:** `origin/main` at `7ff010d202e6399e6114ae5004e6edae5f3494fb`. [TRACE_EXECUTION]

## Immediate

1. [OWNER_DECISION] The Austrian tax pack `AT@1.2.0-draft` is the documented critical path, scoped to `tesla.model-3.highland.rwd-60` and `vw.tiguan.2026.tdi-150`. The ordered sequence below replaces any generic "owner supplies evidence" instruction; this reconciliation performs no verification and publishes no TCO figures.
2. [STATIC_READ] TCO figures remain withheld: `apps/web/public/data/autopsies.json` envelope is `engine_version: 0.4.0`, `country_pack: AT@1.0.0`, `generated_utc: 2026-11-10T08:52:24.474152+00:00`, while `tco-contract.json` requires `engine_version: 0.5.0` and `max_artifact_age_days: 7`.
3. [TRACE_EXECUTION] Open PRs from REST at 2026-11-30T16:10:30Z: #178, #183, #185 and #186; all are `merged: false`. Exact open-PR head SHAs are recorded only in `.carautopsy/sessions/CURRENT.md`. No agent merge or approval is authorized here.
4. [OWNER_DECISION] Issue #37 (Hive activation) and issue #114 (engineering controller activation) are **PARKED**. No further status documents, consolidation documents, or decision-package documents are to be produced for them until the owner explicitly un-parks them.
5. [TRACE_EXECUTION] Closed items are historical, not immediate: issue #86 closed 2026-11-29T11:25:17Z; issues #119, #129 and #136 closed 2026-11-29T10:33Z; PRs #118, #121, #133, #144 and #184 closed without merge.
6. [OWNER_DECISION] Two retrieval cases: tax-pack evidence retrieval under a per-work-order owner GO is permitted. Work orders CA-ATTAX-EVIDENCE-20261130 (5 URLs) and CA-ATTAX-EVIDENCE-20261130-B (10 pages on `ris.bka.gv.at` / `bmf.gv.at`, PR #186 head `fe612bf1fddf30c7f8007bc4a5d0f34e3d12271a`) were executed. Hive/OEM retrieval stays OFF: `approved-source-hosts.json` is empty, `VERIFIED_RETRIEVAL_AVAILABLE = False`, `HIVE_RESEARCH_PAUSED` active. No paid provider call or research dispatch is authorized. [STATIC_READ]

## Critical path — ordered (two published vehicles)

[OWNER_DECISION] Scope: `tesla.model-3.highland.rwd-60` and `vw.tiguan.2026.tdi-150`.

1. [OWNER_DECISION] Close E01/E02a (NoVAG §6, version valid in 2026), E05/E06 (VersStG §6), E22 (ICE 2028–2029), and E09 (done via KFG §57a, partial).
2. [OWNER_DECISION] Owner verifies the AT pack for that scope.
3. [OWNER_DECISION] Regenerate `apps/web/public/data/autopsies.json` with engine `0.5.0`.
4. [OWNER_DECISION] Publish only after steps 1–3 are complete. No pack, contract, engine output or gate is changed by this documentation PR.

### Known data defects

- [STATIC_READ] EEA bulk mapping in `scripts/validate_bulk_source.py` stores `m (kg)` as `max_permissible_mass_kg` and `Mt` as `own_weight_kg`; 114 of 120 catalog records show `max_permissible_mass_kg < own_weight_kg`. Fix assigned to work order CA-QWEN-EEA-MASS-20261130; no catalog data was changed here.

## Implemented on main (historical record)

- [STATIC_READ] Source retrieval and policy helpers enforce owner-controlled host/URL scope, fail-closed robots/terms checks, DNS-pinned HTTPS, bounded responses and safe diagnostics.
- [STATIC_READ] Deterministic candidate/identity/evidence validation precedes the two independent research auditors; evidence bindings require exact quoted spans and structured locators.
- [STATIC_READ] Offline catalog quality, EEA evidence harvesting and bulk ingestion landed via merged PRs #140, #141 and #145; tooling is offline and does not write `catalog/variants/`.
- [TRACE_EXECUTION] The 120-record catalog measurement at HEAD `245f8fd` (0 structural errors, 0 blocking findings, completeness 0.2633) is a historical reading, not current-head evidence.

## Required verification (unchanged gates; no result claimed here)

- [OWNER_DECISION] Full Python suite, catalog validation, recursive compilation and Repository Audit must be executed on the exact candidate SHA by the responsible lane; this docs-only reconciliation ran no tests and claims none.
- [OWNER_DECISION] Review activity for #37 is suspended while the issue is parked; do not produce new status, consolidation or decision-package documents for it or #114 until the owner un-parks them.
- [STATIC_READ] Source-manifest entries and automated-access terms still require owner review before any change; the manifest is not changed by this PR.

## Do not do yet

- [OWNER_DECISION] Do not populate `data-connectors/approved-source-hosts.json`, set `VERIFIED_RETRIEVAL_AVAILABLE = True`, remove `HIVE_RESEARCH_PAUSED`, perform Hive/OEM retrieval, or incur paid provider calls. Tax-pack evidence retrieval remains permitted only under a per-work-order owner GO such as CA-ATTAX-EVIDENCE-20261130 / -B.
- [OWNER_DECISION] Do not dispatch, retry or promote the queued/failed vehicle records; do not treat them as verified data.
- [OWNER_DECISION] Do not publish TCO figures while the artifact envelope does not match `tco-contract.json`; do not change the contract, engine data, catalog, country packs, gates or the approved-host manifest to force a match.
- [OWNER_DECISION] Do not produce further status, consolidation or decision-package documents for parked issues #37 and #114.
- [OWNER_DECISION] No merge, code change, issue closure, provider call, credential access or activation is authorized by this documentation PR.

## Backlog reconciliation (2026-11-30, REST source)

- [TRACE_EXECUTION] Priority is the Austrian tax-pack verification evidence path, not the former `#37/#86/#114/#119/#129/#136` immediate list: #37 and #114 are parked, #86/#119/#129/#136 are closed, and #118/#121/#133/#144/#184 are closed without merge.
- [TRACE_EXECUTION] Open PRs are #178, #183, #185 and #186; exact head SHAs are recorded only in `.carautopsy/sessions/CURRENT.md`. No CI, test or approval outcome is inferred from REST state.
