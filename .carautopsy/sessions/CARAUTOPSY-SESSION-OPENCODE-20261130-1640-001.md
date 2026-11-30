---
session_id: CARAUTOPSY-SESSION-OPENCODE-20261130-1640-001
protocol: Project Session Handover Protocol v1.01 (SHP)
project: CarAutopsy
agent: OPENCODE
co_agents: []
date_utc: 2026-11-30
time_utc: "16:40"
repository: CarAutopsy/carautopsy
branch: research/at-tax-pack-e01-e23-source-map-20261130
base_commit_sha: 44ea989d034c57a239e7247dbc989a6a1e8a661c
handover_commit_sha: null
open_prs: [186]
active_task: CA-ATTAX-EVIDENCE-20261130-D
task_state: complete
automation_state: PAUSED
status: COMPLETE
confidence: HIGH
next_action: "Owner decision on OQ-30/OQ-31 and on supplying VersStG §6 text; no further retrieval without a new dated GO."
owner_go_required: true
blockers:
  - "No registration.first_registration_date exists for vw.tiguan.2026.tdi-150 (OQ-30)."
  - "NoVAG §6 Abs.7 prior-year transition clause is not modelled in the pack (OQ-31); pack edits require a separate GO."
supersedes: null
superseded_by: null
---

# Project Session Handover

## Current objective

Execute work order CA-ATTAX-EVIDENCE-20261130-D: retrieve NoVAG § 6 with `FassungVom=2026-08-01`, compare against committed NOR40269623 text, add the owner-reviewed `[REASONED_ONLY]` arithmetic table, add OQ-30/OQ-31, and leave E05/E06 as `RETRIEVED_PARTIAL` pending owner-supplied VersStG § 6 text.

## Repository state

- `CarAutopsy/carautopsy`, branch `research/at-tax-pack-e01-e23-source-map-20261130`, draft PR #186.
- Head before handover commit: `44ea989d034c57a239e7247dbc989a6a1e8a661c`.
- Only `docs/research/at-tax-pack/**`, `docs/evidence/at-tax-pack/**` and this SHP handover were touched.

## Completed this session

- `[TRACE_EXECUTION]` Used 1 of 2 authorized content pages on `ris.bka.gv.at`; URL derived from an existing RIS § 6 link, no guessed IDs, no other host.
- `[STATIC_READ]` § 6 Abs. 7 is byte-identical to the committed NOR40269623 text; § 6 Abs. 2 substantive values (112 g, 50 %, 200 g, EUR 50, EUR 350, no-credit sentence) are unchanged. Raw segment length differs only because of duplicated screen-reader text.
- `[STATIC_READ]` Added the `[REASONED_ONLY]` arithmetic table applying § 6 Abs. 7 to the Abs. 2 base values; 2026 = 91 / 80 % / 155 / 80, matching the BMF rate page and `country-packs/AT/taxes.yaml`. No item marked `VERIFIED`.
- `[STATIC_READ]` Added OQ-30 (missing `registration.first_registration_date`) and OQ-31 (Abs. 7 transition clause unmodelled); open questions now 31.
- `[COMMIT]` Added `CA-ATTAX-D/NOVAG-1991-P6-2026-08-01.txt` and its register, plus the two updated research documents.

## Status reconciliation

| Item | Status |
| --- | --- |
| E01 | `RETRIEVED_PARTIAL` — § 6 2026-08-01 version unchanged; mismatches vs BMF remain recorded |
| E02a | `RETRIEVED_PARTIAL` — same |
| E03 | `RETRIEVED_AND_ACCEPTABLE` (BEV) |
| E05 | `RETRIEVED_PARTIAL` — owner to supply VersStG 1953 § 6 text into owner-supplied/E05/ |
| E06 | `RETRIEVED_PARTIAL` — same owner-supply note |
| E07 | `RETRIEVED_AND_ACCEPTABLE` |
| E09 | `RETRIEVED_PARTIAL` — OQ-29 expiry within horizon |
| E22 | `BLOCKED_BY_SCOPE` |
| Others | BLOCKED 5, OWNER_DECIDED 3, PENDING_OWNER 9; no `VERIFIED` |

## Verified

- `[TRACE_EXECUTION]` Page budget 1/2; exact URL, UTC retrieval window and SHA-256 digests in `docs/evidence/at-tax-pack/owner-supplied/CA-ATTAX-D/retrieval-register-20261130.md`.
- `[STATIC_READ]` No pack/TCO/guard/validator/catalog/freshness/host-manifest/Hive change.

## Not verified and known risks

- `[REASONED_ONLY]` Arithmetic is derived from committed text, not a new official value.
- `[REASONED_ONLY]` No hosted CI or Semgrep claim for this branch.

## Next actions

1. Owner supplies VersStG 1953 § 6 text into `owner-supplied/E05/`.
2. Owner decides OQ-30/OQ-31; any pack change requires a separate dated GO.

## Owner decisions required

- Dated GO for further retrieval or any pack/TCO change.
- Evidence acceptance/rejection per item; no automatic promotion.

## Do not do

- Do not mark VERIFIED, promote, amend pack/TCO/guard/validator/catalog/freshness/host manifest, merge, close an issue, or push to `main`.

## Context pointers

- `.carautopsy/sessions/CURRENT.md`
- `docs/research/at-tax-pack/e01-e23-source-map.md`
- `docs/research/at-tax-pack/e01-e23-open-questions.md`
- `docs/evidence/at-tax-pack/owner-supplied/CA-ATTAX-D/retrieval-register-20261130.md`

## References

- PR #186: https://github.com/CarAutopsy/carautopsy/pull/186
- Work order: CA-ATTAX-EVIDENCE-20261130-D
