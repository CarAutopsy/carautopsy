# CARAUTOPSY-SESSION-OPENCODE-20261216-GULF-427

- Repository: CarAutopsy/carautopsy, PR #427 (`research/gulf-b001`).
- Base/exact preparation head: `c1ca89747e237d967012d09f594b93b7e1c2b7d4`.
- Mission: prepare existing ROSETTA infrastructure for GCC (AE, SA, QA, KW, BH, OM) research intake from FALCON B002 / OASIS B003 without repeated research.
- No production writes: consolidated inventory, tracked `data/inventory/carautopsy.db`, #420, #423, FINGERPRINT registry, country packs and engine were read-only. Freebuff retains European pricing execution.

## Delivered (research-only staging)

- `research/gulf/SCHEMA_INSPECTION.md` — read-only schema findings for ROSETTA, FINGERPRINT (#423), PRICE ATLAS (#423) and TRIDENT (#423).
- `research/gulf/gcc_markets.json` + `research/gulf/schema/gcc-submission.schema.json` — market/currency exponents and Draft-07 submission shape.
- `research/gulf/FIELD_MAPPING.md` — explicit FALCON B002 and OASIS B003 field mappings, identity/quarantine decision table and precision rules.
- `scripts/gulf_intake.py` — deterministic, idempotent Markdown/JSONL/JSON intake with Decimal money handling, fail-closed provenance/identity gates, quarantine and coverage/worklist generation. Output refused under `data/inventory` or `db/`.
- `research/gulf/README.md` — intake instructions and named blockers.
- `research/gulf/fixtures/**` — synthetic `test_only: true` fixtures and SHA-256 evidence stubs. No real GCC price, specification, tax or accepted evidence.
- `research/gulf/staging/synthetic/**` — generated coverage report and exact missing-field worklist; `accepted.jsonl` is empty by design.
- `tests/test_gulf_intake.py` — 13 acceptance tests including idempotent merge, duplicate rejection, all six currencies and byte-identical European inventory/database.

## Local checks (exact CI command sequence from validate-catalog.yml)

- `python -m unittest discover -s tests -v`: 1758 tests, OK, 23 skipped. First local pass had 6 errors solely because `pdfplumber` was absent from the local interpreter; installed locally and reran clean. CI installs it from `requirements.txt`.
- `python scripts/validate_catalog.py`: passed (124 vehicle records).
- `python scripts/catalog_quality.py --report ...`: exit 0 (variants=124, completeness=0.2807, blocking=0).
- `python scripts/validate_tco_readiness.py`: exit 0.
- `python -m compileall -q scripts tests`: exit 0.
- CLI idempotency: two consecutive `process --merge-accepted` runs produced byte-identical staging files.

## Blockers (by design, not resolved here)

- Canonical v2.1 `market_offer.market` CHECK permits only AT/DE/CH; admitting GCC markets needs a separately reviewed migration and owner decision. None added here.
- FINGERPRINT and PRICE ATLAS live on #423, not this base. Declared `ca_id` values are only verified if a registry is supplied via `--ca-registry`; no IDs minted or bound here.
- Real Qwen/DeepSeek submissions have not arrived; all present values are synthetic test-only fixtures.
- Owner-only merge after one consolidated independent review of the exact head; no deployment performed.
