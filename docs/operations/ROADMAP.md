# CarAutopsy engineering roadmap

**Last reconciled:** 2026-11-30  
**Default branch:** `main` at `7ff010d202e6399e6114ae5004e6edae5f3494fb`. [TRACE_EXECUTION]  
**Operating model:** one-person, zero-budget project; owner-led human review with cross-review from designated independent review services. [STATIC_READ]

This is the operational roadmap for the Hive workstream. GitHub issues remain the source of truth for discussion and acceptance; this document provides dependency order and project-level status. [STATIC_READ]

## Current operating state (2026-11-30 REST reconciliation)

- [TRACE_EXECUTION] GitHub REST state was read at 2026-11-30T16:10:30Z; no GraphQL query was used.
- [TRACE_EXECUTION] Issue #37 is OPEN (`reopened`) and issue #114 is OPEN; both are **PARKED** by owner decision and no further status, consolidation or decision-package documents will be produced for them until the owner un-parks them. [OWNER_DECISION]
- [TRACE_EXECUTION] Issues #86 (closed 2026-11-29T11:25:17Z), #119, #129 and #136 (closed 2026-11-29T10:33Z) are historical. PRs #118, #121, #133, #144 and #184 are closed without merge; their old instructions are not actionable.
- [TRACE_EXECUTION] Open PRs: #178 head `8147161ff1ec5126de5f051b03563b0a5fa25d56`, #183 head `ed11e6bd07acaec7f7251b092627fc4ae6dff80b`, #185 head `05f228378d846258d09ba0e35c04f24053f4fe98`, #186 head `f15cd98c9ec1cc929b32093c23ba0beb52ec05f8`; all `merged: false`. This is a state observation, not an approval or CI claim.
- [STATIC_READ] `data-connectors/approved-source-hosts.json` remains empty; `VERIFIED_RETRIEVAL_AVAILABLE` remains `False` and `HIVE_RESEARCH_PAUSED` remains active. [OWNER_DECISION]
- [OWNER_DECISION] Austrian tax-pack verification evidence for `AT@1.2.0-draft` is the documented critical path. No live OEM retrieval, paid provider call or research dispatch is authorized by this reconciliation.
- [STATIC_READ] TCO figures are withheld: `apps/web/public/data/autopsies.json` envelope is engine `0.4.0`, country pack `AT@1.0.0`, generated `2026-11-10T08:52:24.474152+00:00`, while `tco-contract.json` requires engine `0.5.0` and max artifact age 7 days.

## Austrian tax-pack critical path

- [STATIC_READ] Pack identity is `AT@1.2.0-draft` in `docs/operations/AT_TAX_PACK_VERIFICATION_DECISION_2026-11-29.md` and `docs/operations/AT_TAX_PACK_EVIDENCE_GAPS_ADDENDUM_2026-11-29.md`.
- [OWNER_DECISION] Owner supplies or authorizes the legal/administrative evidence before verification, promotion or TCO publication. This docs-only PR changes no pack, contract, engine output or gate.
- [TRACE_EXECUTION] PRs #183, #185 and #186 are open documentation work adjacent to this path; no merge or CI result is inferred.

## Open work and dependencies

| Order | Workstream | GitHub issue / PR | Status | Depends on |
|---:|---|---|---|---|
| 1 | Austrian tax-pack verification evidence | `AT@1.2.0-draft` | Critical path; TCO withheld | Owner evidence decision [OWNER_DECISION] |
| 2 | Retrieval/provenance hardening | #37 | PARKED — no further status/consolidation/decision documents until un-parked [OWNER_DECISION] | Owner un-park decision |
| 3 | Reuse of proven CivLab automation patterns | #114 | PARKED — no further status/consolidation/decision documents until un-parked [OWNER_DECISION] | Owner un-park decision |
| 4 | Staging input adapter | #178 | Open, head `8147161f…` [TRACE_EXECUTION] | Review under existing gates |
| 5 | Tax-pack evidence intake/requests/source map | #183, #185, #186 | Open, heads `ed11e6bd…`, `05f22837…`, `f15cd98c…` [TRACE_EXECUTION] | Owner evidence decision |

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
