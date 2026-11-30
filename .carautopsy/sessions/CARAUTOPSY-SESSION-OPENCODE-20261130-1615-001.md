---
session_id: CARAUTOPSY-SESSION-OPENCODE-20261130-1615-001
protocol: Project Session Handover Protocol v1.01 (SHP)
project: CarAutopsy
agent: OPENCODE
co_agents: []
date_utc: 2026-11-30
time_utc: "16:15"
repository: CarAutopsy/carautopsy
branch: research/at-tax-pack-e01-e23-source-map-20261130
base_commit_sha: dc68573ff4858e46667e05879f1d3dd836a74f83
handover_commit_sha: null
open_prs: [186]
active_task: CA-ATTAX-EVIDENCE-20261130-B
task_state: complete
automation_state: PAUSED
status: COMPLETE
confidence: HIGH
next_action: "Owner decision required on the remaining per-item evidence gaps; no further retrieval or promotion without a new dated GO."
owner_go_required: true
blockers:
  - "RIS robots.txt disallows /GeltendeFassung/; VersStG §6 official text was not obtained and two alternate Gesetzesnummer attempts returned other laws."
  - "E22 has no official 2028 or 2029 ICE determination; inference from 2027 remains prohibited."
supersedes: null
superseded_by: null
---

# Project Session Handover

## Current objective

Execute owner work order CA-ATTAX-EVIDENCE-20261130-B: controlled, read-only
retrieval limited to five authorized hosts and 15 pages, reconcile the results
into PR #186 research documents, and record exact per-page metadata without
promoting any item to `VERIFIED`.

## Repository state

- Repository: `CarAutopsy/carautopsy`
- Branch: `research/at-tax-pack-e01-e23-source-map-20261130`
- PR #186: OPEN, draft. Head before handover commit: `dc68573f…`.
- Base: `7ff010d202e6399e6114ae5004e6edae5f3494fb`.
- Files changed in the work-order commit: four `docs/research/at-tax-pack/**`
  documents plus the new
  `docs/evidence/at-tax-pack/owner-supplied/CA-ATTAX-B/retrieval-register-20261130.md`.

## Completed this session

- `[TRACE_EXECUTION]` Checked robots.txt for `ris.bka.gv.at`, `findok.bmf.gv.at`
  and `www.bmf.gv.at` at `2026-11-30T16:12:35Z`; RIS disallows
  `/GeltendeFassung/`, so no disallowed URL was fetched.
- `[TRACE_EXECUTION]` Retrieved 10 content pages out of the 15-page budget (13
  including robots checks), only from authorized hosts, with no crawling,
  logins, forms, host-manifest changes or Hive activation. Saved text, exact
  URLs, UTC retrieval windows and SHA-256 digests are in the new evidence
  register.
- `[STATIC_READ]` Extracted exact spans and locators: NoVAG 1991 § 1 Z 3 lit. a
  (first-registration attachment), § 6 Abs. 2 (no tax credit, the statutory
  basis for `min_percentage = 0`), BMF §57a replacement page stating 2025-04-01
  and BSMG 2025, and KFG 1967 § 57a Abs. 3 Z 3 lit. a sublit. bb (3-2-1-1-1 for
  M1) with the inspection-window wording.
- `[STATIC_READ]` Confirmed no official 2028 or 2029 ICE determination was
  retrieved; E22 remains `BLOCKED_BY_SCOPE` and the 2027 rule was not extended.
- `[COMMIT]` Documentation commit `dc68573f…` added the retrieval register and
  updated E01, E02a, E05, E06 and E09 statuses.

## Status reconciliation (24 research rows)

| Item | Status after work order B |
| --- | --- |
| E01 | `RETRIEVED_PARTIAL` — first-registration attachment and no-credit basis evidenced; complete-formula/Fassung reconciliation outstanding |
| E02a | `RETRIEVED_PARTIAL` — same statutory fields evidenced; complete-formula reconciliation outstanding |
| E03 (BEV) | `RETRIEVED_AND_ACCEPTABLE` — unchanged from prior owner retrieval |
| E05 | `RETRIEVED_PARTIAL` — 2025-04-01 and BSMG transition evidenced; VersStG § 6 text not obtained |
| E06 | `RETRIEVED_PARTIAL` — mass basis and effective date evidenced; VersStG § 6 text not obtained |
| E07 | `RETRIEVED_AND_ACCEPTABLE` — unchanged; OD-02 first-registration-year attachment retained |
| E09 | `RETRIEVED_PARTIAL` — KFG § 57a statutory text retrieved; ÖAMTC/ARBÖ cross-check unavailable |
| E22 | `BLOCKED_BY_SCOPE` — no 2028/2029 determination; no inference |
| BLOCKED_BY_SCOPE | E02b, E14, E15, E16, E22 — 5 |
| OWNER_DECIDED | E08, E10, E17 — 3, non-verifying |
| PENDING_OWNER | E04, E11, E12, E13, E18, E19, E20, E21, E23 — 9 |

No item is marked `VERIFIED`.

## Verified

- `[TRACE_EXECUTION]` Page budget: 10 content pages used out of 15; three robots
  checks recorded separately.
- `[STATIC_READ]` All external URLs are recorded with UTC retrieval windows and
  SHA-256 of the saved text; RIS pages state official consolidated law text and
  © Bundeskanzleramt der Republik Österreich; BMF pages state no licence/terms in
  the retrieved content.
- `[STATIC_READ]` No pack, TCO, guard, validator, catalog, freshness-limit,
  EVIDENCE_REQUEST, approved-host manifest or Hive change occurred.

## Not verified and known risks

- `[REASONED_ONLY]` VersStG § 6 official wording was not retrieved; two
  alternate Gesetzesnummer attempts returned unrelated laws and were discarded
  fail-closed.
- `[REASONED_ONLY]` The RIS § 6 Fassung retrieved carries older M1 parameters
  than the BMF 2026 rate page; no reconciliation or inference was made.
- `[REASONED_ONLY]` No hosted CI or Semgrep claim is made for this branch.

## Next actions

1. Owner supplies or authorizes a correct, retrievable VersStG § 6 source for
   E05/E06 and a 2028/2029 ICE determination for E22.
2. Owner decides whether to accept the KFG § 57a statutory text as closing the
   E09 cross-check requirement, or supplies new publisher sources.

## Owner decisions required

- Dated GO for any further retrieval, naming exact URLs/hosts.
- Evidence acceptance or rejection per item; no automatic promotion.

## Do not do

- Do not mark VERIFIED, promote a candidate, amend a pack, TCO artifact, guard,
  catalog, freshness limit or host manifest, merge, close an issue, or push to
  `main`.

## Context pointers

- `.carautopsy/sessions/CURRENT.md`
- `docs/research/at-tax-pack/e01-e23-source-map.md`
- `docs/research/at-tax-pack/e01-e23-research-plan.md`
- `docs/research/at-tax-pack/e01-e23-open-questions.md`
- `docs/research/at-tax-pack/owner-decisions-20261130.md`
- `docs/evidence/at-tax-pack/owner-supplied/CA-ATTAX-B/retrieval-register-20261130.md`

## References

- PR #186: https://github.com/CarAutopsy/carautopsy/pull/186
- Work order: CA-ATTAX-EVIDENCE-20261130-B
