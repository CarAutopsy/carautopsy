# DACH-007 Execution Receipt

## JOB
DACH-007

## BASE_HEAD
66a2d8287b56f3c58e613d8639b42bf4dd6cec97

## RESULT_HEAD
2a6bc2ef086a5e455eae3901c13e5eb41dff04e7

## REMOTE_HEAD
2a6bc2ef086a5e455eae3901c13e5eb41dff04e7

## PR_URL
https://github.com/CarAutopsy/carautopsy/pull/432

## CHANGED_FILES
scripts/rosetta_policy.py
tests/test_rosetta_policy.py
data/research/price_atlas/dach007/dach007_readiness_projection.json
data/research/price_atlas/dach007/configuration_readiness.jsonl
data/research/price_atlas/dach007/policy_reconciliation.json
data/research/price_atlas/dach007/unresolved_fields.jsonl
data/research/price_atlas/dach007/execution_receipt.md

## COUNTS
Strict: AT 29 / DE 12
Month-eligible: AT 82 / DE 51
Indicative: AT 82 / DE 51
Operating-only: AT 29 / DE 12
Blocked: AT 334 / DE 145
Assessed: AT 416 / DE 196

Records: 137 (90 AT + 47 DE)
Date-only: 93 (54 AT + 39 DE)
Mixed: 44 (36 AT + 8 DE)
Future hold: ca.786af1606d79
BDP references: 29
Price conflicts: 13
XPeng market rows: 12
Price review cases: 271
Technical tasks: 423 over 240 configs
DE availability targets: 220 (all unassessed)

## TESTS
test_rosetta_policy: 27 passed
validate_catalog: passed (124 records)
validate_tco_readiness: exit 0
compileall: clean

## REPLAY_COMMAND
python scripts/rosetta_policy.py --input ROSETTA-9.json --out-dir data/research/price_atlas/dach007 --as-of 2026-12-16

## OUTPUT_SHA256
dach007_readiness_projection.json: d5b3e86063c0e61b46da753f51fe88ed593003e00876c3b41ef03327c92ff187
policy_reconciliation.json: c7996908cfc2a975e95a5cc0ea07e4722ed0bf5b6ba02b1cbf341ee3d0058d3e
configuration_readiness.jsonl: e693ce4fd636be28e28cb752b74682b0a4e8e5ea1a8b14396f7ce61720a718a9
unresolved_fields.jsonl: d35f4f8dc4eb3e67b07ded5043ac08fb3fc7157026d777e4857018d2a0a64e67

## PROTECTED_DATA_DIFF
No inventory, catalog, or database files modified. Only rosetta_policy.py, test_rosetta_policy.py, and dach007/ output files.

## BLOCKERS
1. Inventory hash mismatch (pre-existing, actual c5cc11cc vs expected e4755144).
2. OpenCode 2 (DACH-008 German availability) not yet delivered - 220 DE targets unassessed.

## VERDICT: PASS (with noted pre-existing inventory hash discrepancy and pending OpenCode 2 delivery)
