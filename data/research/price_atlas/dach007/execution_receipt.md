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

REPLAY_COMMAND: python scripts/rosetta_policy.py --input ROSETTA-9.json --out-dir data/research/price_atlas/dach007 --as-of 2026-12-16

OUTPUT_SHA256:
dach007_readiness_projection.json: 53a8bb84942645c92db8120b606ca0063c2b2bf023844cca47f0c5b34def0ccb
policy_reconciliation.json: 4655f135d3f9d508f5bce4b80661e940ad028bb10fc1cb92de3309ea3e4dd9aa
configuration_readiness.jsonl: 51fc68a6bbf4254abb7f4707c09ad34fb770da2538bb6a0b3786a0e52652e259
unresolved_fields.jsonl: 6a98abecc5e94be4eeefc723668b74312a3feb575d3860987d76b927a2cbbcc3

PROTECTED_DATA_DIFF: Only rosetta_policy.py, test_rosetta_policy.py, and dach007/ output files changed.

BLOCKERS: (1) Inventory hash mismatch (pre-existing, LF-normalized hash matches).

