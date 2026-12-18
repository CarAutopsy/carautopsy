# TERMINUS B015 — Authoritative Consolidation Builder Repair

- Operation: TERMINUS B015 (owner execution order)
- Agent: OpenCode 2
- Repository: https://github.com/CarAutopsy/carautopsy
- PR: https://github.com/CarAutopsy/carautopsy/pull/542 (draft)
- Branch: `fix/rosetta-europe-ii-terminus-b001`
- Start head: `2509e0d1a3cfb4868ae269d6069b2120a7ff02b4` (tree `8cd5d54c782688be2a23df39d327ec7e0e1fdd9e`)
- Engineering checkpoint: `f3191626ed37d245d6d1619a6ad64e4a8ce21972`

## P0 results

1. **Builder repaired.** The builder generated 1305 configs vs 1353 committed before preflight. The exhaustive record-level register is `builder_diff_register.json`; resolution is 363 deterministic rules in `data/inventory/terminus_builder_corrections.json` applied by `scripts/terminus_corrections.py` (wired in `scripts/consolidate_vehicle_inventory.py`). `python scripts/consolidate_vehicle_inventory.py` now exits 0 and passes `ledger_admission.preflight`. Preflight was not bypassed; no generated JSON or SQLite output is an input.
2. **Ford cross-binding fixed.** DE offers removed from the four AT20250901/MY27.25 Explorer configs (39900/48900/53500/39900). MY27.75 ladder prices preserved. Test not weakened (8/8 pass).
3. **Kia EV6 81 kW removed** from accepted specs/assertions/provenance; research observation preserved in quarantine notice `B015-KIA-EV6-30MIN-HOLD`. Sibling Air 42 kW remains null.
4. **Preserved 13 cleared fields and durable holds:** `quarantine_preservation.json` (PASS; 4 rows, all checked fields null, notices present, holds in `tco_holds.json`).
5. **B002 manifest repaired:** `TERMINUS-B002-REPORT.md` digest corrected to the actual report hash; report bytes untouched (`manifest_reconciliation.json`).
6. **13 admission probes** implemented and passing (`admission_probes_b015.json`); one real bypass found and fixed in `ledger_admission.check_delta`.
7. **Two independent clean rebuilds** identical to each other and to the committed candidate (`rebuild_hash_sets.json`): JSON byte-equal; SQLite semantically equal; all 1353 IDs retained.
8. **B012-R1 research artifacts integrated** (`data/research/terminus_b012`, manifest 12/12, no database imported). B016: only the SiteHeader a11y fix (`484d7fac`) was available; B017 is not on origin yet.

## Tests

- `python -m unittest discover -s tests`: **1800 tests, OK (skipped=21)**, exit 0.
- `python -m pytest tests/ -q`: 1815 passed, 1 failed (`test_roadworthy_readiness`), 43 skipped.
- `node --test tests/` (apps/web): 94 tests, 86 passed, 8 failed (B016 scope).

## Non-actions

No merge, no deployment, no manufacturer inquiry, no human approval recorded.
