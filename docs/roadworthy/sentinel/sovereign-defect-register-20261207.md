# SOVEREIGN P0 — open defect register (recorded 2026-12-07, no completion claimed)

ROADWORTHY expansion TERMINATED. Independent audit verdict: HOLD. PR #307 @ c7b518e.

Confirmed remaining defects (owner-verified):
1. scripts/roadworthy_batch_pipeline.py line 116 still defaults body_style to "suv" via `ident.get("body_style", "suv")` — a silent default survives in the pipeline layer even though the composer itself requires the argument.
2. Scenic record retains an assumed January registration date (phase-2 record not yet regenerated with the SCENARIO marker on the pushed head; re-compose outputs were not pulled after the final sentinel cycle).
3. Scenic usable battery capacity remains unresolved (record usable=89,000 Wh vs datasheet "Batteriekapazität (brutto/netto) 87,0/- kWh" — usable not printed in the datasheet; Motorvarianten re-sourcing owed).
4. Finance audit in the SENTINEL matrix checks file presence only — no financial-correctness recomputation (loan/lease math unverified).
5. Evidence timestamps conflate original retrieval with subsequent evidence generation; collected_utc must be split into retrieved_at (source observation) vs generated_utc (artifact production).

Preserved artifacts: docs/roadworthy/sentinel/sentinel_audit_matrix_20261207.{json,md}, sentinel_discrepancy_register_20261207.md (125 entries), docs/roadworthy/qwen/* audit receipts.

Prohibitions in force: no fresh research, no expansion to 25, no merges, no publication, no quarantine bypass, no Python on Windows.
