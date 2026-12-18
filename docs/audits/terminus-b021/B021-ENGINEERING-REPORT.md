# TERMINUS B021 - Europe II Evidence Migration and Database Completion

- Operation: TERMINUS B021 (owner execution order)
- Agent: OpenCode 2
- Repository: https://github.com/CarAutopsy/carautopsy
- PR: https://github.com/CarAutopsy/carautopsy/pull/542 (draft)
- Branch: `fix/rosetta-europe-ii-terminus-b001`
- Start head: `c79e9100947273ad9851083f9100bfded627e1aa` (tree `3cccca008d9557235630934448a0b02cd9411ef1`)

## Results

1. **B018 preserved and verified.** Checkpoint bundle verified; 1353 configs, 365 correction rules, 37 B002 held, zero admission bypass, Tesla/G9L cells null, Kia 81 kW and range null, Ford bindings removed.
2. **B020 intake.** Exact commit `be2dd8cda2c96586353380a60826c849b1dd379a` (tree `9ebc130bd0d5d61090a8c2fa6ecfe6dcf36ec67f`); 12 research files imported as Git blob bytes; no inventory, SQLite, scripts or admission records. B020 and B017 manifests verify only under CRLF projection (0/11 and 0/10 against LF blobs); originals preserved and `SHA256SUMS.portable` LF-blob manifests generated. All 112 decision digests revalidated (112/112 active match).
3. **Census.** 2706 configuration-market assessments over all 1353 configurations: 310 dual, 276 AT-only, 260 DE-only, 507 undetermined, 846 with observations, 1156 observed pairs, 89 matrix-ready, 1067 observed pairs outside it. Differences from the baseline (314/272/1160) are exactly the 4 Ford DE offers removed by B018, documented in the census reconciliation.
4. **Evidence migration.** `scripts/evidence_migration.py` (8 versioned migrations, fingerprint pinned) + shadow application over the 89 pairs: 431 evidence records migrated idempotently, 40 continuous-power assertions flagged without 30-min basis. REPAIR-01..10 dispositioned (2 shadow/proposed policy sets, 1 implemented shadow SQLite migration, 1 not performed: human review).
5. **89-pair reconciliation.** Both B018 and B020 sets reproduced on the identical pinned input: all offers 114 (103 legacy basis / 86 missing ISO day / 40 missing URL / 25 multi-offer / 9 conflicts), selected offers 89 (79/61/38), 317 assertions, 113 source documents. The 8 secondary JSON-projection findings are confirmed catalog metadata never projected into inventory; SQLite loses nothing; production repair rights-gated (shadow only).
6. **Readiness contract.** Proposed shadow-only contract with 8 independent gates, AT/DE separated, operating vs ownership modes: 89 pairs - market applicable 89, identity 89, technical 6, price 0, statutory 0, approval 0, engine smoke 0, customer-calculation eligible 0. Undefined policies enumerated (6).
7. **SQLite provenance.** Additive migration module + round-trip on a temporary DB copy: 843 metadata values preserved, parity true, 0 mismatch; 263 ambiguous duplicate rows documented as a key limitation. Production DB not altered.
8. **Production build.** Next.js is a real target: `npx next build` exits 0 (Next 16.5.0; only /404 route exists because no page route is defined). Standalone ledger server: HTTP 200, blocked values withheld per row. Web 94/94, lint 0, typecheck 0, Playwright 2/2.
9. **Regression.** pytest 1851 passed / 0 failed; unittest 1824 OK; two isolated rebuilds JSON byte-equal and SQLite semantic-equal to committed; 0 FK violations; admission vs parent PASS, vs main EXPECTED_REFUSAL.

## Non-actions

No merge, no deployment, no manufacturer contact, no human approval recorded, no Europe III / Gulf expansion.
