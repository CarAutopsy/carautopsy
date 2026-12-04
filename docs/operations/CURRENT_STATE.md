# Current Project State

> **RETIRED 2026-12-02 — historical snapshot, not maintained.** Owner decision D4 ([#200](https://github.com/CarAutopsy/carautopsy/issues/200#issuecomment-7357687714), work order [#206](https://github.com/CarAutopsy/carautopsy/issues/206)). The content below is the state as last reconciled on 2026-11-30 and is kept unchanged as a record. For live state use open GitHub issues and pull requests and the append-only handovers in `.carautopsy/sessions/`. For sequence and still-binding owner decisions use [ROADMAP.md](ROADMAP.md). For agent and review rules use [AGENTS.md](../../AGENTS.md). Do not update this file.


**Last reconciled:** 2026-11-30  
**Repository:** CarAutopsy/carautopsy  
**Default branch:** `main` — base `7ff010d202e6399e6114ae5004e6edae5f3494fb` at reconciliation. [TRACE_EXECUTION]  
**Operating model:** one-person, zero-budget project; owner-led human review with AI cross-review. [STATIC_READ]

## Reconciliation method and exact SHAs

- [TRACE_EXECUTION] GitHub state was read with the REST API only (`GET /repos/CarAutopsy/carautopsy/issues/{n}` and `GET /repos/CarAutopsy/carautopsy/pulls?state=open&per_page=100`), at 2026-11-30T16:10:30Z. No GraphQL query was used for this reconciliation.
- [TRACE_EXECUTION] `origin/main` at reconciliation: `7ff010d202e6399e6114ae5004e6edae5f3494fb` (fetched from remote, matched local `git rev-parse HEAD`).
- [TRACE_EXECUTION] Open PRs: #178, #183, #185 and #186 (numbers only). Exact open-PR head SHAs are recorded only in `.carautopsy/sessions/CURRENT.md`.
- [TRACE_EXECUTION] Issue #114 body references `0933695c814d452be3943a778177d06bf492ebfb`; issue #119 references `0afac78c5244e39fbb12f4fb5d4f8419f1c971a5`; issue #136 references `d3d6188134a8fa1bf5a1046b36dc8e21f139e8cf` and `492390abec21ea268b22829f1017242d9b930121`. These are historical body references, not current head certification.

## GitHub state from REST

- [TRACE_EXECUTION] Issue #37 (retrieval/provenance hardening) is **OPEN**, `state_reason: reopened`, updated 2026-11-29T13:46:23Z. It is **PARKED** by owner decision; see below.
- [TRACE_EXECUTION] Issue #86 is **CLOSED** (`completed`) at 2026-11-29T11:25:17Z. It is historical; the apply-path scope item is not an immediate action.
- [TRACE_EXECUTION] Issue #114 (reuse of proven CivLab automation patterns) is **OPEN**, updated 2026-11-29T13:46:24Z. It is **PARKED** by owner decision; see below.
- [TRACE_EXECUTION] Issue #119 is **CLOSED** (`completed`) at 2026-11-29T10:33:33Z.
- [TRACE_EXECUTION] Issue #129 is **CLOSED** (`completed`) at 2026-11-29T10:33:31Z.
- [TRACE_EXECUTION] Issue #136 is **CLOSED** (`completed`) at 2026-11-29T10:33:29Z.
- [TRACE_EXECUTION] PRs #178, #183, #185 and #186 are the complete open PR set; all are `merged: false`. PR #184 is **CLOSED** without merge (`merged: false`, closed 2026-11-29T22:24:46Z, head `c9083bcede493b2ca22a1fe903ee8bf36432bd14`). Its `merge_commit_sha` field is a GitHub test-merge artifact and is not proof of merge.
- [TRACE_EXECUTION] PRs #118, #121, #133 and #144 are **CLOSED** without merge (heads `005028a5bc9fe9990578d2ea5655256866e3b3c4`, `eb69c65717761d0ee0e57393b69c679037105502`, `bec3266696ea7738a4f90b370873c41af67f4fe2`, `e05ddf8eb717afe21485e2b08803e2e3fe67a883`). Their old merge instructions are historical and not actionable.

## Owner decision — parked items

- [OWNER_DECISION] Work order CA-DOCS-RECON-20261130 records the owner decision to **PARK** issue #37 (Hive activation) and issue #114 (engineering controller activation).
- [OWNER_DECISION] No further status documents, consolidation documents, or decision-package documents are to be produced for #37 or #114 until the owner explicitly un-parks them. This documentation PR does not revive, close, or reassign them.
- [STATIC_READ] Existing technical gates and safety invariants for those workstreams remain unchanged; parking changes documentation activity only, not code or activation state.

## Austrian tax pack — critical path

- [STATIC_READ] The documented pack identity is `AT@1.2.0-draft` (`docs/operations/AT_TAX_PACK_VERIFICATION_DECISION_2026-11-29.md` and `docs/operations/AT_TAX_PACK_EVIDENCE_GAPS_ADDENDUM_2026-11-29.md`).
- [STATIC_READ] TCO figures are intentionally withheld: `apps/web/public/data/autopsies.json` envelope reports `engine_version: 0.4.0`, `country_pack: AT@1.0.0` and `generated_utc: 2026-11-10T08:52:24.474152+00:00`, while `tco-contract.json` requires `engine_version: 0.5.0` and `max_artifact_age_days: 7`.
[OWNER_DECISION] Austrian tax-pack verification evidence is the documented critical path, scoped to `tesla.model-3.highland.rwd-60` and `vw.tiguan.2026.tdi-150`. Ordered sequence:

1. [OWNER_DECISION] Close E01/E02a (NoVAG §6, version valid in 2026), E05/E06 (VersStG §6), E22 (ICE 2028–2029), and E09 (done via KFG §57a, partial).
2. [OWNER_DECISION] Owner verifies the AT pack for that scope.
3. [OWNER_DECISION] Regenerate `apps/web/public/data/autopsies.json` with engine `0.5.0`.
4. [OWNER_DECISION] Publish only after steps 1–3 complete; no verification, promotion or TCO publication is performed by this documentation reconciliation.

- [OWNER_DECISION] Two retrieval cases: tax-pack evidence retrieval under a per-work-order owner GO is permitted. Work orders CA-ATTAX-EVIDENCE-20261130 (5 URLs) and CA-ATTAX-EVIDENCE-20261130-B (10 pages on `ris.bka.gv.at` / `bmf.gv.at`, PR #186 head `fe612bf1fddf30c7f8007bc4a5d0f34e3d12271a`) were executed. Hive/OEM retrieval stays OFF (see below). This reconciliation executed no retrieval.
- [TRACE_EXECUTION] PRs #183, #185 and #186 are open documentation work adjacent to that path; exact open-PR head SHAs are in `.carautopsy/sessions/CURRENT.md`. No merge, approval or CI result is claimed here.

### Known data defects

- [STATIC_READ] EEA bulk mapping in `scripts/validate_bulk_source.py` stores `m (kg)` as `max_permissible_mass_kg` and `Mt` as `own_weight_kg`; 114 of 120 catalog records show `max_permissible_mass_kg < own_weight_kg`. Fix assigned to CA-QWEN-EEA-MASS-20261130; no catalog data was changed here.

## Retained operational constraints

- [STATIC_READ] `data-connectors/approved-source-hosts.json` remains empty; `VERIFIED_RETRIEVAL_AVAILABLE` remains `False` and `HIVE_RESEARCH_PAUSED` remains active. Hive/OEM retrieval stays OFF; this is distinct from the permitted, per-work-order tax-pack evidence retrieval recorded above.
- [OWNER_DECISION] No Hive/OEM retrieval, paid provider call, source activation, catalog write, host-manifest change, gate change, or research dispatch is authorized by this document.
- [STATIC_READ] The vehicle queue and failed-candidate ledger remain quarantined; do not automatically retry or promote failed records.
- [STATIC_READ] AI cross-review is advisory; the owner records the final human verdict.

## Historical completed work (retained record)

- [TRACE_EXECUTION] Merged PRs #43, #49, #50, #52, #53, #56–#63, #67–#69, #71, #72, #85, #113, #130, #135, #138, #140–#143, #145, #168 and #182 are historical repository state; PRs #64–#66 are closed without merge. No new test, CI or activation claim is made here.
- [STATIC_READ] Issue #47 is closed with owner PASS at reviewed PR #43 head `492390abec21ea268b22829f1017242d9b930121`; this is a historical record, not a fresh audit.
- [TRACE_EXECUTION] The 2026-11-22 reconciliation at HEAD `245f8fd` and the 2026-11-25 backlog checkpoint remain historical measurements, not current-head evidence.
