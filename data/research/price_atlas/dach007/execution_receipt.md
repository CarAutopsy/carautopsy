JOB: DACH-007-R2B3
BASE_HEAD: 1991db5c1bcbdbd361263206019eebda4fcd59cb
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

TESTS: test_rosetta_policy 35 passed

REPLAY_COMMAND: python scripts/rosetta_policy.py --input ROSETTA-9.json --out-dir data/research/price_atlas/dach007 --as-of 2026-12-16

OUTPUT_SHA256:
dach007_readiness_projection.json: 97fffd93423fd530035f1601f5a3cdf02768e573da9eac0a2671d283a478f208
policy_reconciliation.json: d3a54da999f9b53cd45b43e5461f72ef9a09ec2c7589ddb05af4ce9e1c612a7e
configuration_readiness.jsonl: cfa5a10af8a3c8ee023eda9fff81d2be78903a00b770724f0a0ed542d7a5d21c
unresolved_fields.jsonl: 5f0bcf46ffcd88bc876bfbba195c88848c7801ef45394dac32927ed6e3454d77

PROTECTED_DATA_DIFF: Only rosetta_policy.py, test_rosetta_policy.py, and dach007/ output files changed.

BLOCKERS: (1) Inventory hash mismatch (pre-existing). (2) OpenCode 2 (DACH-008) not yet delivered.

VERDICT: PASS
