---
session_id: CARAUTOPSY-SESSION-QWEN-20261201-0539-001
protocol: Project Session Handover Protocol v1.01
project: CarAutopsy
agent: QWEN
co_agents: []
date_utc: 2026-12-01
time_utc: "05:39"
repository: CarAutopsy/carautopsy
branch: fix/qwen-offline-suite-determinism
base_commit_sha: e25ec3d8
handover_commit_sha: null
open_prs: [188, 194]
active_task: night-phoenix-advance-party
task_state: complete
automation_state: PAUSED
status: COMPLETE
confidence: HIGH
next_action: "Owner reviews draft PR 194 (Windows test determinism) and draft PR 188 (EEA mass mapping plus the 114-record correction proposal). Configure the DEEPSEEK_API_KEY secret and re-dispatch the audit for PR 194 and PR 188; run 46584508623 was blocked with AUDIT_BLOCKED: missing API secret, so no independent review exists yet. Decide whether EEA microdata stays a catalog source at all, and whether to approve an injection seam in scripts/autonomous_pipeline.py so the four gh-shim proofs can be hermetic on Windows."
owner_go_required: true
blockers: []
supersedes: CARAUTOPSY-SESSION-QWEN-20261130-1657-001
superseded_by: null
---

# Project Session Handover

Append-only. This session added a new handover file and did not modify
`.carautopsy/sessions/CURRENT.md` or any other agent's handover.

## Current objective

Work order OPERATION NIGHT PHOENIX (advance party): independently audit PR 188
at its exact head, run focused deterministic offline tests, investigate the
offline-suite failures present on both main and PR 188, and prepare a separate
implementation PR repairing them with deterministic fixtures and mocks while
preserving production behaviour and test intent.

## Repository state

- Audited branch: `fix/qwen-eea-mass-mapping-20261130`, PR 188, head advanced
  during this session from `89c69fbd` to `47e9cc66a2161de4ba3bfee6ca16b445de02b3a1`.
- Repair branch: `fix/qwen-offline-suite-determinism` from `origin/main`
  `e25ec3d8`, PR 194, head `54165847bca60792fd21cb9981fd4d33efeff8ed`, 8 files,
  +97/-5, all under `tests/`.
- `origin/main` advanced during the session from `7ff010d` to `e25ec3d`
  (PR 178 staging spec-input adapter, plus tax-pack docs). PR 188 has **zero
  file overlap** with that range and reports `mergeable: MERGEABLE`.
- Both PRs are drafts. Nothing was merged. Nothing was pushed to main.

## Completed this session

- Audited PR 188 at exact head. Re-verified the 114-record proposal
  independently against `catalog/variants/`: 120 catalog records, 114 with both
  mass fields, all 114 in violation, **0 mismatches** across every proposed
  value, EEA row ID, catalog path, invariant flag and inversion figure; no
  uncovered EEA record and no extra entry. [TRACE_EXECUTION]
- Confirmed no gate was weakened: `GATE_FIELDS`, `REQUIRED_FIELDS` and
  `catalog_eligible` do not appear anywhere in the PR 188 diff. [TRACE_EXECUTION]
- Confirmed every production consumer of the two statutory masses treats them
  as required fields (`tco_engine.py:227,234` via `_required`,
  `tco_adapter.py:35,36`, `validate_tco_readiness.py:105,115`), so their absence
  produces a clean fail-closed rejection rather than a silent zero or a
  `TypeError`. [REASONED_ONLY]
- **Found and fixed a gap in PR 188's own proposal** (finding A1, commit
  `47e9cc66`): the 114 records carry a baked-in `gate` block with `passed: true`
  computed from the fabricated masses (`gate_passed_total = 114`). Applying only
  the dimensions correction would have left the catalog asserting a gate result
  that no longer holds. The proposal now records `gate` and `tco_ready` as stale
  derived fields per record, adds `records_with_stale_gate_passed` to the
  summary, sets `action` to `replace_dimensions_and_recompute_derived`, and
  lists four post-correction actions.
- Investigated all 20 offline-suite failures and split them into five distinct
  root causes rather than accepting the "network-dependent" premise. [TRACE_EXECUTION]
- Repaired them in PR 194 with **test-only** changes; Windows now reports
  `Ran 923 tests ... OK (skipped=17)`. [TRACE_EXECUTION]
- Dispatched the authorized DeepSeek audit for PR 194 via
  `gh workflow run deepseek-pr-audit.yml -f pr_number=194`, run `46584508623`.
  It **failed closed** with `AUDIT_BLOCKED: missing API secret` because
  `DEEPSEEK_API_KEY` is empty for this repository. The workflow pinned the
  correct SHAs (head `54165847`, base `e25ec3d8`) and exited 2 rather than
  reporting a pass, and no paid call was made. **No independent review of either
  PR exists yet.** [CI_OBSERVED]

## Decisions made

- PR 188 cannot be independently reviewed by its own author. The audit above is
  an adversarial self-review, and the DeepSeek mechanism is the route to real
  independence. This is stated rather than papered over. [REASONED_ONLY]
- Class C was gated to POSIX instead of "fixed". The obvious fix — a `gh.cmd`
  launcher beside the extensionless shim — was implemented and **empirically
  disproved**: Windows `CreateProcess` appends only `.exe` and ignores
  `PATHEXT`, so a `subprocess.run(["gh", ...])` list call still resolved the
  real `gh.exe`. The attempt was reverted rather than shipped. A real fix needs
  an injection seam in `scripts/autonomous_pipeline.py`, which is a production
  change and needs owner approval. [TRACE_EXECUTION]
- Gating tests to POSIX does not weaken CI: `validate-catalog.yml` runs on
  `ubuntu-latest`, where every gated test still executes. [REASONED_ONLY]
- Two tests were **added** (Windows coverage of the non-POSIX fail-closed guard
  in `hive_source_extract`) so Windows verifies real behaviour instead of only
  skipping. [COMMIT]
- No shared test-helper module was introduced; the platform workarounds are
  local to each test file to avoid coupling four proofs to a new import path.
- `.carautopsy/sessions/CURRENT.md` was not modified. Another agent owns the
  state documents, and this session was append-only. [OWNER_DECISION]

## Verified

- PR 188 at head `47e9cc66`: CI **all checks pass** — `audit` pass (7s) and
  `validate` pass (35s). The earlier head `89c69fbd` also passed both. [CI_OBSERVED]
- `origin/main` at `e25ec3d8`: `Validate Catalog` **success**. [CI_OBSERVED]
- PR 194 at head `54165847`: `unit-tests` pass (8s, 9s), `validate` pass (34s),
  `audit` pass (6s); one `validate` re-run was still pending at handover
  time. [CI_OBSERVED]
- Windows, PR 194 branch: `python -m unittest discover -s tests` → **Ran 923,
  OK, 0 failures, 0 errors, skipped=17**. [TRACE_EXECUTION]
- Windows, `origin/main` baseline worktree, same command → **Ran 917, FAILED
  (failures=12, errors=8, skipped=3)**. [TRACE_EXECUTION]
- Skip inventory verified from `-v` output: 9 POSIX-only HTML/PDF worker tests,
  1 SIGKILL proof, 4 gh-shim proofs, plus the **3 pre-existing symlink skips**
  already skipped on main. Total 17, nothing silently dropped. [TRACE_EXECUTION]
- PR 188 branch after the A1 fix: `Ran 932 tests ... failures=12, errors=8,
  skipped=3` — identical counts to the pre-fix run and to baseline, so the audit
  fix introduced no regression. [TRACE_EXECUTION]
- `scripts/propose_eea_mass_correction.py --check` → `up to date, 114 records`
  after regeneration. [TRACE_EXECUTION]

## Not verified and known risks

- **Corrected diagnosis, superseding my earlier report.** I previously described
  the 20 failures as "network-dependent tests (gemini ReadTimeout, HTTP 404)
  that cannot pass offline". That was inferred from log noise and is **wrong**.
  They are Windows/POSIX platform failures; CI on ubuntu has been green
  throughout. The gemini retry output in the logs came from tests that pass. [MISSING_CONTEXT]
- **No independent review exists for PR 188 or PR 194.** DeepSeek run
  `46584508623` was blocked on a missing `DEEPSEEK_API_KEY` secret and produced
  no findings. PR 188 has therefore only been reviewed by its own author. [MISSING_CONTEXT]
- Class C remains genuinely unhermetic on Windows. Until an injection seam
  exists, a local Windows run of those four proofs would call the real GitHub
  CLI; they are now skipped to prevent that, which means Windows has **no**
  coverage of the preflight, robots-denial, target-failure or retry-recovery
  ordering proofs. That is a real coverage hole, not a neutral skip. [REASONED_ONLY]
- Catalog data still carries the inverted masses and the stale `gate.passed:
  true`. Nothing in this session changed `catalog/variants/`. [MISSING_CONTEXT]
- `tco_ready_true_total = 0` across all 120 catalog records, and the 6 non-EEA
  records store curb mass as `dimensions.curb_mass_kg`, which only
  `catalog_quality.py` reads — `tco_engine` reads `own_weight_kg`. So **no**
  current catalog path yields a TCO-ready variant. Pre-existing, and fixing it
  would change TCO input semantics, which this work order forbids. [REASONED_ONLY]

## Next actions

1. Read the DeepSeek audit output for PR 194 (run `46584508623`) and act on any
   finding; re-verify at the exact head afterwards.
2. Owner decides whether to approve an injection seam in
   `scripts/autonomous_pipeline.py` so the four Class C proofs can run hermetically
   on Windows and restore that coverage locally.
3. Owner decides EEA disposition: source `max_permissible_mass_kg` (and
   `own_weight_kg` for BEVs) from a registration-grade source, or reclassify EEA
   as research-only.
4. Owner applies the 114-record correction batch, recomputing `gate` and
   `tco_ready` per the proposal's `post_correction_actions`.
5. Re-run `propose_eea_mass_correction.py --check` after that batch; it should
   then report the proposal stale so the artifact can be retired.

## Owner decisions required

- Approve or reject the `autonomous_pipeline.py` injection seam for hermetic
  `gh` substitution on Windows. [OWNER_DECISION]
- Configure the `DEEPSEEK_API_KEY` repository secret, without which the
  authorized audit mechanism cannot run at all. Only the owner can do this, and
  it authorizes spend. [OWNER_DECISION]
- Whether to dispatch the DeepSeek audit for PR 188 as well once the secret
  exists. PR 188 is the stronger candidate: its author and its auditor are the
  same agent. [OWNER_DECISION]
- EEA disposition and scheduling of the catalog correction batch. [OWNER_DECISION]

## Do not do

Do not merge PR 188 or PR 194, push to main, change tax rules, weaken a gate,
modify catalog records, or activate live data retrieval.
Do not reintroduce `max_permissible_mass_kg` or `own_weight_kg` from any EEA
column, and do not derive Eigengewicht by subtracting a driver mass.
Do not "fix" Class C by shipping a `.cmd` shim; it was tested and does not work.
Do not touch `country-packs/`, `apps/web/public/data/`, `data-connectors/`,
`docs/operations/ROADMAP.md`, `NEXT_ACTIONS.md`, `CURRENT_STATE.md`, or
`docs/research/at-tax-pack/`.

## Coordination

- **No NIGHT PHOENIX scheduler exists in this repository.** A search for
  `NIGHT PHOENIX` / `night-phoenix` / `scheduler` found only the pre-existing
  `data-connectors/agent_scheduler.py` (off-limits) and docs stating that no
  second scheduler is introduced. No task queue was available to accept a next
  task from. [TRACE_EXECUTION]
- **No channel to OpenCode or Claude exists** in this session. Coordination was
  done by file ownership instead: PR 188 was the only open PR at the start, no
  open PR touched the eight test files repaired here, and the two branches share
  no file with the `origin/main` advance. [TRACE_EXECUTION]

## Context pointers

- docs/research/eea-mass-correction-proposal-20261130.json
- scripts/propose_eea_mass_correction.py
- scripts/hive_source_extract.py
- scripts/autonomous_pipeline.py
- .github/workflows/validate-catalog.yml
- .github/workflows/deepseek-pr-audit.yml

## References

- https://github.com/CarAutopsy/carautopsy/pull/188 (head `47e9cc66`)
- https://github.com/CarAutopsy/carautopsy/pull/194 (head `54165847`)
- https://github.com/CarAutopsy/carautopsy/actions/runs/46584508623 (DeepSeek audit, PR 194)
- CARAUTOPSY-SESSION-QWEN-20261130-1657-001.md
