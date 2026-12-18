# EUROPE II - FINAL CONSOLIDATION (TERMINUS B024)

- Operation: TERMINUS B024 - Europe II final consolidation
- Agent: OpenCode 2
- Repository: https://github.com/CarAutopsy/carautopsy
- PR: https://github.com/CarAutopsy/carautopsy/pull/542 (draft)
- Branch: `fix/rosetta-europe-ii-terminus-b001`
- Start head: `9765180493de8a7283da19360ac1ad3608d12c51` (tree `5e2750cb4e2adc16fbe0387685137ddfa371300b`)

## 1. Engineering completion vs commercial completeness

**Engineering is complete and reproducible**: the consolidation builder exits 0 in isolated
environments, two independent rebuilds are byte-identical in JSON and semantically identical in
SQLite, correction rules are precondition-guarded and idempotent, and the full test suites pass.

**The commercial database is not complete**: no configuration has document-complete evidence,
market scope approval or a digest-bound human review. 0 of 89 matrix-ready pairs are eligible for
customer calculation. This is an evidence and approval state, not a builder defect.

## 2. Counts

| Item | Value |
|---|---:|
| Configurations | 1353 |
| Candidate AT/DE market assessments | 2706 |
| Observed market pairs | 1156 |
| Undetermined configurations (no AT/DE offer) | 507 |
| Matrix-ready pairs | 89 |
| Observed pairs outside matrix-ready | 1067 |
| B002 research configurations (held) | 37 |

The 507 undetermined configurations are not "not offered": market applicability is undetermined
until evidence exists. 6 B002 configurations have explicit AT non-availability evidence awaiting
the owner's DE-only scope decision.

## 3. B023 evidence recovery

All 1661 B023 migration candidates were processed deterministically: **982 applied** as
document-verified metadata (source URL/kind/market, 30-min or AT-Eigengewicht basis, documented
day dates), **318 staged** (value status, price-basis mapping, legacy catalog reuse - all require
owner policy or digest-bound review), **361 rejected** (unconfirmed variant identity, missing
locator or document hash, quarantined targets, documented conflicts, source-market mismatch,
ambiguous SQLite duplicate keys). No VERIFIED status and no approval was manufactured. B023's
own recovery counts (72 document-verified offers, 202 assertions, 165 statutory candidates,
38 day dates) are reproduced in the receipt with denominator explanations.

B023 was revalidated against B021: 112 active decision digests match; the two stale Tesla
Standard RWD digests are non-ready decisions re-pinned in the owner batch register.

## 4. What changed in this operation

- 36 correction rules (`B024-META-001..036`) applying B023 document-verified metadata.
- No vehicle value changed: specs and assertion values are identical before/after.
- Matrix membership, scenarios and near-ready queue are unchanged (89 pairs, 20 expanded scenarios).

## 5. Runtime serving customers

The customer-facing catalogue runtime is the standalone ledger-preview server
(`node ledger-preview.mjs`, HTTP 200 verified, blocked values withheld per row). The Next.js
application builds successfully (`npx next build`, exit 0) but currently emits only a `/404`
route because `src/app` defines no page route; it must not be described as a functioning
customer application until a page route exists.

## 6. Remaining to become commercially complete

1. Owner policy decisions POL-01..POL-11 (`docs/audits/terminus-b021/owner_policy_dependencies.json`).
2. 112 owner decision groups, all PENDING (`owner_decisions.md`).
3. External documents: 19 manufacturer/importer groups (`external_documents_required.csv`), none requested.
4. An independent human reviewer for digest-bound approval after gates pass.

No merge, deployment, manufacturer communication, approval or admission is part of this report.
