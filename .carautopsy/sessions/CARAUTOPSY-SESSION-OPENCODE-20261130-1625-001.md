---
session_id: CARAUTOPSY-SESSION-OPENCODE-20261130-1625-001
protocol: Project Session Handover Protocol v1.01 (SHP)
project: CarAutopsy
agent: OPENCODE
co_agents: []
date_utc: 2026-11-30
time_utc: "16:25"
repository: CarAutopsy/carautopsy
branch: research/at-tax-pack-e01-e23-source-map-20261130
base_commit_sha: fe612bf1fddf30c7f8007bc4a5d0f34e3d12271a
handover_commit_sha: null
open_prs: [186]
active_task: CA-ATTAX-EVIDENCE-20261130-C
task_state: complete
automation_state: PAUSED
status: COMPLETE
confidence: HIGH
next_action: "Owner decision on the E01/E02a parameter mismatches and on a permissible VersStG §6 source; no further retrieval without a new dated GO."
owner_go_required: true
blockers:
  - "RIS §6 versions retrieved show 112 g / 50 % / 200 g / EUR 50, mismatching BMF 2026 values 91 g / 80 % / 155 g / EUR 80; fail closed."
  - "VersStG 1953 §6 was not retrieved: the authorized BMF page provides no RIS link and guessing a Gesetzesnummer is prohibited."
supersedes: null
superseded_by: null
---

# Project Session Handover

## Current objective

Execute work order CA-ATTAX-EVIDENCE-20261130-C within 6 content pages, commit extracted official § text only, reconcile NoVAG §6 against the BMF 2026 rate page, and record open question OQ-29 on the KFG §57a expiry inside the 5-year TCO horizon.

## Repository state

- Repository: `CarAutopsy/carautopsy`, branch `research/at-tax-pack-e01-e23-source-map-20261130`, draft PR #186.
- Head before handover commit: `fe612bf1fddf30c7f8007bc4a5d0f34e3d12271a`.
- Only `docs/research/at-tax-pack/**`, `docs/evidence/at-tax-pack/**` and this SHP handover were touched.

## Completed this session

- `[TRACE_EXECUTION]` Used 4 of 6 content pages: BMF Versicherungssteuer page plus three RIS §6 URLs derived from existing links (two `FassungVom` variants and ELI NOR40269623). No `/GeltendeFassung/` or `/showdata/` path was used.
- `[STATIC_READ]` Read NoVAG §6 Abs. 2 in full and §6 Abs. 7 annual-adjustment wording; no explicit 2026 parameter table was present.
- `[STATIC_READ]` Per-parameter reconciliation vs BMF 2026: divisor 5, EUR 350 fixed deduction, commercial rounding and no-credit minimum match; deduction 112 vs 91 g, cap 50 % vs 80 %, malus threshold 200 vs 155 g/km and malus EUR 50 vs 80 mismatch.
- `[STATIC_READ]` BMF Versicherungssteuer page contains no RIS link; VersStG 1953 §6 fail-closed, so E05/E06 remain partial and E22 remains blocked.
- `[COMMIT]` Committed four extracted plain-text § files (one NoVAG §6 from CA-C; NoVAG §1, NoVAG §6 and KFG §57a from CA-B), the CA-C register, and the two updated research documents.

## Status reconciliation (24 research rows)

| Item | Status |
| --- | --- |
| E01 | `RETRIEVED_PARTIAL` — first-registration attachment and no-credit basis evidenced; four parameter mismatches recorded |
| E02a | `RETRIEVED_PARTIAL` — same mismatches recorded |
| E03 | `RETRIEVED_AND_ACCEPTABLE` (BEV only) |
| E05 | `RETRIEVED_PARTIAL` — 2025-04-01/BSMG evidenced; VersStG §6 fail closed |
| E06 | `RETRIEVED_PARTIAL` — mass basis evidenced; VersStG §6 fail closed |
| E07 | `RETRIEVED_AND_ACCEPTABLE` |
| E09 | `RETRIEVED_PARTIAL` — KFG §57a text expired 2027-05-18 (OQ-29) |
| E22 | `BLOCKED_BY_SCOPE` — no 2028/2029 determination |
| Other | BLOCKED 5, OWNER_DECIDED 3, PENDING_OWNER 9; no item `VERIFIED` |

## Verified

- `[TRACE_EXECUTION]` Page budget 4/6; exact URLs, UTC retrieval windows, saved-text SHA-256 and committed § text digests in `docs/evidence/at-tax-pack/owner-supplied/CA-ATTAX-C/retrieval-register-20261130.md`.
- `[STATIC_READ]` Austrian law text is official work without copyright under § 7 UrhG; only extracted § text was committed, no BMF HTML.
- `[STATIC_READ]` Open questions increased from 28 to 29 with OQ-29 (KFG §57a expiry within 5-year horizon).

## Not verified and known risks

- `[REASONED_ONLY]` No value was inferred to resolve the RIS/BMF mismatch; no item marked `VERIFIED`.
- `[REASONED_ONLY]` No hosted CI or Semgrep claim is made for this branch.

## Next actions

1. Owner supplies or authorizes an identifiable, non-guessed source for VersStG §6 and resolves the NoVAG §6/BMF 2026 parameter mismatch.
2. Owner decides how OQ-29 affects the approved 5-year TCO scenario.

## Owner decisions required

- Dated GO naming exact URLs for any further retrieval.
- Per-item evidence acceptance or rejection; no automatic promotion.

## Do not do

- Do not mark VERIFIED, promote, amend pack/TCO/guard/validator/catalog/freshness/host manifest, merge, close an issue, or push to `main`.

## Context pointers

- `.carautopsy/sessions/CURRENT.md`
- `docs/research/at-tax-pack/e01-e23-source-map.md`
- `docs/research/at-tax-pack/e01-e23-open-questions.md`
- `docs/evidence/at-tax-pack/owner-supplied/CA-ATTAX-C/retrieval-register-20261130.md`

## References

- PR #186: https://github.com/CarAutopsy/carautopsy/pull/186
- Work order: CA-ATTAX-EVIDENCE-20261130-C
