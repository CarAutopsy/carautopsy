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
SQLite, correction rules are precondition-guarded and idempotent, and the full test suite passes
except the optional headless-PDF test (1858 passed, 43 skipped, 1 failed; the local Edge build
exits 0 without writing a PDF - environmental, not a code defect).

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

All 1661 B023 migration candidates were processed deterministically: **811 applied** as
metadata (165 B023 assertions with document-verified provenance - 660 field candidates - and
151 offer field candidates; no VERIFIED status), **408 staged** (318 policy- or
approval-dependent, plus 90 metadata field candidates on 36 assertions labelled
`DOCUMENT_TOKEN_MATCH_REVIEW_REQUIRED`), **81 removed** (metadata on 23 `UNRECOVERABLE`
assertions, including AT-Eigengewicht citations to ADAC/OAMTC articles) and **361 rejected**
(unconfirmed variant identity, missing locator or document hash, quarantined targets,
documented conflicts, source-market mismatch, ambiguous SQLite duplicate keys). No VERIFIED
status and no approval was manufactured. B023's own recovery counts (72 document-verified
offers, 202 assertions, 165 statutory candidates, 38 day dates) are reproduced in the receipt
with denominator explanations.

B023 was revalidated against B021: 112 active decision digests match; the two Tesla
Standard RWD decisions remain stale in the owner batch register (`stale_digest_against_c79: true`,
no current digest recorded) and were not re-pinned.

## 4. What changed in this operation

- 202 per-assertion correction rules: `B024-ASSERT-0001..0165` apply B023 document-verified
  provenance; `B024-STAGE-001..037` mark the 37 review-required assertions without provenance (36 of them had received B024 metadata; STAGE-037, BYD Sealion 7 Excellence AWD [3], never had). 36
  `B024-EVID-001..036` rules carry offer/evidence metadata. No wholesale assertion-array patch
  remains.
- No vehicle value changed: specs and assertion values are identical before/after.
- Matrix membership, scenarios and near-ready queue are unchanged (89 pairs, 20 expanded scenarios).
- The committed SQLite database carries no provenance columns. `scripts/sqlite_provenance_migration.py`
  prepares the additive migration (the assertion projection key includes `source_id`) and is
  exercised on temporary copies only; it is not applied to `data/inventory/carautopsy.db`.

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


## 7. B024-R2 offer attribution repair (final)

The 64 B023-modified offers were re-reviewed against archived document bytes (144/144 documents hash-verified):
51 confirmed, 12 unsupported attributions removed and staged in `offer_attribution_review`, and 16 offers had
their revision dates reclassified. All 22 added price dates were Stand/Datenstand revision dates, not effective
dates; they are preserved as `source_document_date` and restored out of `price_date` (0 effective dates confirmed).
No price or specification value changed and readiness membership is unchanged (44 AT+DE, 1 DE ready).
Detail: `B024-R2-REPORT.md`, `offer_64_independent_review.csv`, `price_date_22_review.csv`.
