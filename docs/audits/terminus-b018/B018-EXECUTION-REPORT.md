# TERMINUS B018 — Europe II Final Engineering Convergence

- Operation: TERMINUS B018 (owner execution order)
- Agent: OpenCode 2
- Repository: https://github.com/CarAutopsy/carautopsy
- PR: https://github.com/CarAutopsy/carautopsy/pull/542 (draft)
- Branch: `fix/rosetta-europe-ii-terminus-b001`
- Start head: `a990f730c31264bf6a7973e3edb35d5d9eca3e8a` (tree `a123a03c4de153318bfa0097392985972ecbec99`)
- Engineering checkpoint: `9e7a1415131b70a1c79864f13ee86b1a7f2aa646`

## Task results

1. **B015 preserved.** Checkpoint bundle + local ref created and verified; baseline hashes confirmed (inventory `acfe0488…`, corrections `599cd2be…`, SQLite semantic `de7fa24c…`). No B015 correction lost: the final rebuild reproduces all 1353 rows with only the B018-intended changes.
2. **B017 integrated.** Exact commit `9ac1624a…` (tree `3f5b06fc…`) fetched; 11 files imported as exact Git blob bytes from `data/research/terminus_b017/`; no inventory, database, ledger or projection imported. Manifest: 10/10 entries verify under CRLF projection, 0/10 against LF blobs (line-ending-dependent manifest, documented, unmodified). All 112 active decision digests match the current inventory; 12 historical digests are explicitly marked stale/repaired in B017.
3. **Roadworthy repaired safely.** The B016-R1 implementation was inspected, not cherry-picked; all four suspected defects were confirmed in it. Implemented a strict offer-identity contract in `scripts/tco_adapter.py::_field_provenance` (offer-scoped evidence only, no price-block inheritance, no index fallback, no cross-offer inheritance, declared research_only/rejected never promoted). 12-case positive/negative matrix added; `tests/test_roadworthy_readiness.py` 19 passed.
4. **All eight web failures fixed.** All eight reproduce at `d5fb8d31`; they were obsolete selectors/counts tied to a quarantined Tesla scenario and a stale 19-count, not app defects. Expectations replaced with stronger policy-derived invariants (no held configuration embedded; exact delta recomputation; AT-Eigengewicht label absent where null). Web suite 94/94, lint 0, typecheck 0, build 0, Playwright 2/2.
5. **Residual anomalies resolved.** Kia EV6 GT-Line WLTP range 522 vs 546: neither chosen; accepted value removed, both observations preserved in a quarantine notice. Tesla 12.2 duplicate: alias of the same evidence; alias assertion removed, kept the provenance-matching one, trace preserved in a notice. Both encoded as builder correction rules.
6. **Rule durability.** All 365 rules now carry a derived `expect` precondition; 9 guardrail probes pass (missing target, duplicate addition, unexpected value, unknown removal, modified row, reordered input, repeated application, identity change, full-ruleset coverage).
7. **Reconstruction.** Two isolated rebuilds exit 0 with preflight executed; JSON byte-identical to each other and the committed candidate; SQLite semantically identical (physical bytes differ only by `ingestion_runs` timestamp); 1353 IDs; 0 FK violations. pytest 1836 passed / 0 failed; unittest 1809 OK; web 94/94; admission vs parent PASS, vs main EXPECTED_REFUSAL.
8. **Readiness reconciled.** Independent trace of all 89 matrix-ready pairs: 6 technically complete, 0 price-evidence eligible, 0 statutory-support eligible, 0 digest-bound approvals, 0 adapter-accepted, 0 strict-ready. Reconciles exactly with B017 (technical 89/89, price 89/89, strict 89/89 pairs agree). No evidence lost through SQLite/JSON serialization (0 parity failures); the gaps are missing source metadata in legacy records. Published for B020 coordination; no evidence approved.

## Non-actions

No merge, no deployment, no manufacturer inquiry, no human approval impersonation, no new expansion.
