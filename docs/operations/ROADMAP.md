# CarAutopsy engineering roadmap

**Last reconciled:** 2026-11-30  
**Default branch:** `main` at `7ff010d202e6399e6114ae5004e6edae5f3494fb`. [TRACE_EXECUTION]  
**Operating model:** one-person, zero-budget project; owner-led human review with cross-review from designated independent review services. [STATIC_READ]

This is the project engineering roadmap for CarAutopsy, not an operational roadmap for the Hive workstream. GitHub issues remain the source of truth for discussion and acceptance; this document provides dependency order and project-level status. [OWNER_DECISION]

## Current operating state (2026-11-30 REST reconciliation)

- [TRACE_EXECUTION] GitHub REST state was read at 2026-11-30T16:10:30Z; no GraphQL query was used.
- [TRACE_EXECUTION] Issue #37 is OPEN (`reopened`) and issue #114 is OPEN; both are **PARKED** by owner decision and no further status, consolidation or decision-package documents will be produced for them until the owner un-parks them. [OWNER_DECISION]
- [TRACE_EXECUTION] Issues #86 (closed 2026-11-29T11:25:17Z), #119, #129 and #136 (closed 2026-11-29T10:33Z) are historical. PRs #118, #121, #133, #144 and #184 are closed without merge; their old instructions are not actionable.
- [TRACE_EXECUTION] Open PRs from REST: #178, #183, #185 and #186; all `merged: false`. Exact open-PR head SHAs are recorded only in `.carautopsy/sessions/CURRENT.md`. This is a state observation, not an approval or CI claim.
- [STATIC_READ] `data-connectors/approved-source-hosts.json` remains empty; `VERIFIED_RETRIEVAL_AVAILABLE` remains `False` and `HIVE_RESEARCH_PAUSED` remains active. [OWNER_DECISION]
- [OWNER_DECISION] Two distinct retrieval cases: tax-pack evidence retrieval under a per-work-order owner GO is permitted; Hive/OEM retrieval stays OFF. Work orders CA-ATTAX-EVIDENCE-20261130 (5 URLs) and CA-ATTAX-EVIDENCE-20261130-B (10 pages on `ris.bka.gv.at` / `bmf.gv.at`, PR #186 head `fe612bf1fddf30c7f8007bc4a5d0f34e3d12271a`) were executed under that authority. This reconciliation itself executed no retrieval.
- [OWNER_DECISION] Hive/OEM retrieval remains OFF: `approved-source-hosts.json` is empty, `VERIFIED_RETRIEVAL_AVAILABLE = False`, and `HIVE_RESEARCH_PAUSED` is active. No paid provider call or research dispatch is authorized by this reconciliation.
- [STATIC_READ] TCO figures are withheld: `apps/web/public/data/autopsies.json` envelope is engine `0.4.0`, country pack `AT@1.0.0`, generated `2026-11-10T08:52:24.474152+00:00`, while `tco-contract.json` requires engine `0.5.0` and max artifact age 7 days.

### Carried over from the retired status documents (D4, 2026-12-02)

These rules were stated only in `CURRENT_STATE.md` / `NEXT_ACTIONS.md`, which are now retired. They remain binding.

- [OWNER_DECISION] The vehicle queue and the failed-candidate ledger remain quarantined. Do not dispatch, retry (manually or automatically) or promote queued or failed records, and do not treat them as verified data.
- [OWNER_DECISION] Do not change the contract, engine data, catalog, country packs, gates or the approved-host manifest to force the published artifact to match `tco-contract.json`.
- [OWNER_DECISION] Required verification (unchanged gates, carried over verbatim in substance): the full Python suite, catalog validation, recursive compilation and the Repository Audit must be executed on the exact candidate SHA by the responsible lane. No result is claimed by this document.
- [STATIC_READ] Known data defect (EEA masses): the mapper was corrected by #188 (work order CA-QWEN-EEA-MASS-20261130), but the committed EEA catalog records were not regenerated. See "Known data defects" below. Do not treat their mass fields as statutory inputs.

## Austrian tax-pack critical path (two published vehicles)

[OWNER_DECISION] Scope is limited to the two published vehicles `tesla.model-3.highland.rwd-60` and `vw.tiguan.2026.tdi-150`. Ordered sequence:

1. [OWNER_DECISION] Close E01/E02a (NoVAG §6, version valid in 2026), E05/E06 (VersStG §6), E22 (ICE 2028–2029), and E09 (done via KFG §57a, partial).
2. [OWNER_DECISION] Owner verifies the AT pack for that scope only.
3. [OWNER_DECISION] Regenerate `apps/web/public/data/autopsies.json` with engine `0.5.0`.
4. [OWNER_DECISION] Publish only after the owner verification and regeneration are complete; this docs-only PR changes no pack, contract, engine output or gate.

- [STATIC_READ] Pack identity is `AT@1.2.0-draft` in `docs/operations/AT_TAX_PACK_VERIFICATION_DECISION_2026-11-29.md` and `docs/operations/AT_TAX_PACK_EVIDENCE_GAPS_ADDENDUM_2026-11-29.md`.
- [TRACE_EXECUTION] PRs #183, #185 and #186 are open documentation work adjacent to this path; exact open-PR head SHAs are in `.carautopsy/sessions/CURRENT.md`. No merge or CI result is inferred.

### Known data defects

- [STATIC_READ] EEA mass mapping. *Historical (to 2026-11-30):* `scripts/validate_bulk_source.py` stored `m (kg)` as `max_permissible_mass_kg` and `Mt` as `own_weight_kg` (work order CA-QWEN-EEA-MASS-20261130). *Current mapper (since #188):* `m (kg)` maps to `mass_in_running_order_kg` and `Mt` to `test_mass_kg`; `max_permissible_mass_kg` and `own_weight_kg` stay absent because the source has neither, and the readiness gate rejects on that gap by design. *Current catalog (re-counted 2026-12-03):* all 114 of the 120 `catalog/variants/` records that are EEA imports (`eea-*`, last written 2026-11-21) still carry the legacy fields with `max_permissible_mass_kg < own_weight_kg`. They were not regenerated, and regenerating or changing them needs an owner decision under the quarantine rule. No catalog data was changed by this reconciliation.

## Open work and dependencies

| Order | Workstream | GitHub issue / PR | Status | Depends on |
|---:|---|---|---|---|
| 1 | Austrian tax-pack verification evidence | `AT@1.2.0-draft` | Critical path; TCO withheld | Owner evidence decision [OWNER_DECISION] |
| 2 | Retrieval/provenance hardening | #37 | PARKED — no further status/consolidation/decision documents until un-parked [OWNER_DECISION] | Owner un-park decision |
| 3 | Reuse of proven CivLab automation patterns | #114 | PARKED — no further status/consolidation/decision documents until un-parked [OWNER_DECISION] | Owner un-park decision |
| 4 | Staging input adapter | #178 | Open [TRACE_EXECUTION] | Review under existing gates |
| 5 | Tax-pack evidence intake/requests/source map | #183, #185, #186 | Open [TRACE_EXECUTION] | Owner evidence decision |

[TRACE_EXECUTION] Exact head SHAs for open PRs are recorded only in `.carautopsy/sessions/CURRENT.md`.

[STATIC_READ] Issues #44 and #45 are closed; their guarantees remain mandatory regression requirements.

## Parked workstreams (frozen documentation state)

- [OWNER_DECISION] #37 (Hive activation) and #114 (engineering controller activation) are parked. Sections M2, M3 and M4 remain historical checklists only; no new status, consolidation or decision-package documents will be produced for them until the owner explicitly un-parks them.
- [STATIC_READ] All technical gates recorded below remain in force; parking does not weaken or activate anything.

## M1 — Owner audit of prompt/schema contract (#47; closed, historical checklist)

- [STATIC_READ] Owner PASS recorded historically at reviewed PR #43 head `492390abec21ea268b22829f1017242d9b930121`. This is not a fresh audit and no activation follows from it.

## M2 — Retrieval, provenance and security acceptance (#37; parked)

- [STATIC_READ] Historical requirements: pinned exact source SHA, owner human security review covering SSRF/DNS pinning, TLS, URL parsing, robots/terms, extraction safety, prompt injection, evidence semantics, candidate validation, auditor ordering and retry/restart invariants; designated independent cross-review; full validation at exact SHA; owner review of every manifest entry.
- [OWNER_DECISION] No new status, consolidation or decision-package documents for this workstream while parked.

## M3 — No-bypass and no-spend regression proof (parked with #37)

- [STATIC_READ] Historical requirements: deny before target fetch on empty/malformed manifest or denied robots; zero provider calls and durable changes on transport/parser failure; zero auditor calls on malformed evidence; equivalent immutable inputs to both auditors; no retry/restart bypass; distinct provider-failure, provenance-rejection and operational-pause outcomes. No new execution is claimed here.

## M4 — Separate activation decision (parked with #37)

- [OWNER_DECISION] No activation decision is requested. Source permissions, automated-access terms and explicit owner authorization remain mandatory before any manifest change or activation.

## Vehicle-data backlog

- [STATIC_READ] `tasks/queue.json` and `tasks/failed.json` contain reserved variants and previously rejected candidates/diagnostics.
- [OWNER_DECISION] Do not dispatch or automatically retry these records while research is paused. Preserve rejected candidates and diagnostics; do not silently overwrite or promote them.
- [STATIC_READ] Schema validity or HTTP 2xx is not verified vehicle data.

## Safety invariants

1. [STATIC_READ] Candidate/model output never controls source hosts, URLs, variant identity or policy approval.
2. [STATIC_READ] Empty or invalid owner policy fails closed.
3. [STATIC_READ] HTTPS transport remains DNS-pinned, redirect-rejecting, bounded and exact-host constrained.
4. [STATIC_READ] Raw source bodies, secrets and untrusted page instructions are not persisted in retry/state records.
5. [STATIC_READ] No candidate reaches either research auditor before deterministic validation succeeds.
6. [STATIC_READ] Two independent research-vendor PASS verdicts remain mandatory for candidate acceptance; designated independent cross-review is a separate activity.
7. [OWNER_DECISION] No live retrieval, paid provider call or research activation without explicit owner authorization.
8. [STATIC_READ] The owner records the final human verdict; AI cross-review remains advisory and traceable.

## Offline vehicle catalog quality milestone (historical)

- [STATIC_READ] `scripts/catalog_quality.py` is an additive quality layer over `validate_catalog.py` with normalization, duplicate/conflict detection, completeness metrics, refresh planning and a machine-readable report. CI integration exists in `.github/workflows/validate-catalog.yml`.
- [TRACE_EXECUTION] Historical measurements: main `4e4398f` — 6 variants, 0 errors, 0 blocking findings, completeness 0.3277; main `245f8fd` — 120 variants, 0 errors, 0 blocking findings, completeness 0.2633. These are tool-quality metrics, not verified vehicle data.

## Change control

- [STATIC_READ] Update this roadmap when an issue changes state, a PR merges, a dependency is discovered or an acceptance criterion changes; record exact SHAs for validation and review claims.
- [OWNER_DECISION] Never mark an audit complete based only on documentation, mocked tests or AI-generated output. No test, CI, approval or activation result is claimed by this reconciliation.
