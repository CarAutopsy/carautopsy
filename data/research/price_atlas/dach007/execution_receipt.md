JOB: DACH-007-R2A
BASE_HEAD: 2492d60a16f2f91ec6205c2884f1fddd38aa7b07
RESULT_HEAD: (pending commit)
PR_URL: https://github.com/CarAutopsy/carautopsy/pull/432

COUNTS:
Strict: AT 29 / DE 12
Month-eligible: AT 82 / DE 51
Indicative: AT 82 / DE 51
Operating-only: AT 29 / DE 12
Blocked: AT 334 / DE 145
Assessed: AT 416 / DE 196
Total rows: 612
Unique keys: 612

Records: 137 (90 AT + 47 DE)
Date-only: 93 (54 AT + 39 DE)
Mixed: 44 (36 AT + 8 DE)
Future hold: ca.786af1606d79

TESTS: test_rosetta_policy 27 passed

REPLAY_COMMAND: python scripts/rosetta_policy.py --input ROSETTA-9.json --out-dir data/research/price_atlas/dach007 --as-of 2026-12-16

OUTPUT_SHA256:
dach007_readiness_projection.json: f1b5325ba485bb94c64ce2bd9c467e0bf777f2714926bf24b9cebed0ab950d5b
policy_reconciliation.json: d3a54da999f9b53cd45b43e5461f72ef9a09ec2c7589ddb05af4ce9e1c612a7e
configuration_readiness.jsonl: 74dc8e7c84842ddfcd1b104e84b5b0edae91e94f555a7f8745c314a2ce16b6c3
unresolved_fields.jsonl: d35f4f8dc4eb3e67b07ded5043ac08fb3fc7157026d777e4857018d2a0a64e67

PROTECTED_DATA_DIFF: Only rosetta_policy.py, test_rosetta_policy.py, and dach007/ output files changed.

BLOCKERS: (1) Inventory hash mismatch (pre-existing). (2) OpenCode 2 (DACH-008) not yet delivered.

VERDICT: PASS
