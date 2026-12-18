# TERMINUS B011 — Execution Report (EUROPE II completion)

- Operation: TERMINUS B011 completion under owner directive "ROSETTA EUROPE II" (10 points)
- Branch: `fix/rosetta-europe-ii-terminus-b001` (worktree CarAutopsy-terminus-b001)
- Start HEAD: `d5fb8d31` (B011 scaffold, empty deliverables)
- Production admission / canonical ID retirement / merge / deployment: **None** (point 10)
- External communication: **None** (point 9; drafts only)

## Outcome by owner point

1. **Canonical identities & historical evidence preserved.** No config_id added, removed,
   renamed or retired (1353 configurations before and after). Nulled candidate values remain
   in `data/research/terminus_b002/technical_12_cell_resolution.json` and B010 decisions.
2. **Conflated XPENG G9L + unsupported Tesla cells quarantined.** `xpeng.g9l.standard.rwd.my2026.bev`
   (conflated RWD/AWD specs) and the 3 Tesla Model 3 Highland `.bev` rows: unsupported spec
   fields nulled in the accepted projection (see `statutory_boundary_results.json`), quarantine
   notices appended, and durable holds added to `tco_holds.json` so blocks survive regeneration.
3. **Existing variant-ID reuse permitted as policy.** Smart Pro/Premium/Brabus B002 candidates map
   to existing `.my2026.bev` IDs and the G9L duplicate row maps to the existing Long Range Ultra
   variant — recorded in B010/B011 registers only. No row was retired or merged (point 10).
4. **Unsupported statutory values rejected from accepted projections.** Tesla 8 cells + G9L standard
   consonant fields (13 fields) removed from specs/assertions/provenance; readiness matrix now lists
   them as missing and blocks the rows. DB rebuilt so SQLite matches JSON (parity 1353/4847/742).
5. **Regression protection restored.** Full suite: 1800 passed, 3 pre-existing failures remain
   (documented, outside EUROPE II). Obsolete fixed thresholds replaced with policy tests:
   R-INT-009 scenario membership (ready-targets set, not count=10), expanded-scenario floor
   conditional on eligible pool, identifier-link counting restricted to link-schema records.
   Near-ready queue regenerated (90 entries). FIRST100 dispatch builder now surfaces readiness blockers.
6. **DE-only / AT-only admission permitted where evidenced — as policy.** 6 B002 configs with
   official AT-non-availability evidence classified DE-only-eligible in `b002_37_classification.json`;
   no `applicable_markets` was written and no admission performed (points 8/10).
7. **Nothing invented.** No effective dates, statutory weights, continuous power or specs created.
   Header counts were recomputed from rows where stale (at_own_weight configs 293->253 actual,
   quarantine-noticed configs 293->298 actual).
8. **Human review + digest-bound approval preserved.** B010 statuses remain PENDING; admission
   checks recorded in `admission_13_case_results.json` (parent PASS, main EXPECTED_REFUSAL).
9. **Acquisition drafts prepared, not sent.** 19 manufacturer/importer drafts under
   `acquisition_drafts/` (+ `INDEX.md`), grouped from B010 `external_acquisition_requirements.json`.
10. **No production admission, retirement, merge, deployment or expansion.** This completion is
    confined to this branch/worktree; subsequent explicit owner approval is still required for any of those.

## Tests

`python -m pytest tests/ -q` — 1800 passed, 3 failed (pre-existing, outside EUROPE II:
Ford DE price cross-bind, Kia EV6 GT continuous power, roadworthy adapter schema),
43 skipped. Detail in `full_test_execution.json` / `test_failure_reconciliation.json`.

## Known remaining defects

See `remaining_internal_defects.json` (6 items), incl. non-reproducible consolidate rebuild
(preflight refusal) and 1 stale B002 manifest hash. No defect was waived or hidden.
