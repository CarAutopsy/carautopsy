# Independent review instructions — Phase 5a resolver

1. Check out the exact commit under review and do not modify the production worktree.
2. Run `python tools/rosetta_phase5a/estimate_probe.py`.
3. Run `python -m unittest tools.rosetta_phase5a.test_resolver -v`.
4. Inspect `RESOLVER_TRACEABILITY.md` and confirm every T1-T3 and R-A..R-D requirement has at least one executable test.
5. Confirm no production database, catalogue, country pack or publication artifact is modified by these files.
6. Confirm the financial handoff uses the existing engine and returns EUR 37,009.80 for the assumption scenario while `verified_calculation` remains false for unresolved identity.
7. Confirm restricted-rights and missing-required-input cases remain financially blocked.
8. Confirm the R-A..R-D adversarial tests actually exercise fail-closed behaviour, not status labels or aliases.
9. Do not mark Phase 5a complete until T4-T17 contracts are implemented and independently reviewed.
