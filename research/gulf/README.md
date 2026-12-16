# OPERATION GULF — ROSETTA GCC extension preparation (PR #427)

Scope: prepare the research intake so Qwen (FALCON B002) and DeepSeek (OASIS
B003) can submit Markdown/JSONL once, without repeated research. Base of this
branch is the exact head `c1ca89747e237d967012d09f594b93b7e1c2b7d4`.

**Research staging only.** No production inventory/database write, no engine
activation, no AT/DE pricing change, no CA ID minting, no accepted evidence
until real official research arrives and is independently reviewed. Freebuff
retains European pricing execution ownership.

## Files

| Path | Purpose |
|---|---|
| `CHARTER.md` | Original GULF B001 charter (unchanged) |
| `SCHEMA_INSPECTION.md` | Read-only findings for ROSETTA, FINGERPRINT, PRICE ATLAS, TRIDENT |
| `gcc_markets.json` | AE/SA/QA/KW/BH/OM ↔ AED/SAR/QAR/KWD/BHD/OMR table with ISO minor exponents |
| `schema/gcc-submission.schema.json` | Draft-07 shape contract for one submission record |
| `FIELD_MAPPING.md` | Explicit FALCON B002 and OASIS B003 field mappings and quarantine rules |
| `scripts/gulf_intake.py` | Deterministic, idempotent intake/validator (run from repo root) |
| `fixtures/*.md`, `fixtures/*.jsonl` | Synthetic test-only fixtures, never evidence |
| `fixtures/evidence/*.txt` | Synthetic evidence stubs (SHA-256 anchors for fixtures) |

## Intake instructions (for Qwen / DeepSeek)

1. Submit one `.jsonl` (one JSON record per line) or one `.md` file. Markdown
   may contain **fenced ```jsonl blocks** and/or **pipe tables** whose header
   uses dotted canonical field names (see `fixtures/falcon_b002_synthetic.md`).
   A `.json` file containing an object, an array, or `{"records": [...]}` is
   also accepted.
2. Use `batch` = `FALCON-B002` for vehicle/marketPrice submissions and
   `OASIS-B003` for statutory/operating cost packs. Use `GULF-B001` for other
   B001 records. `record_type` must be `vehicle_market_observation` or
   `statutory_cost_pack`.
3. Use market codes `AE`, `SA`, `QA`, `KW`, `BH`, `OM`. Currency must match the
   market table. Give money either as `price_major`/`amount_major` decimal text
   **or** integer `price_minor`/`amount_minor`; if both, they must agree exactly.
   Precision: AED/SAR/QAR → 2 decimals; KWD/BHD/OMR → 3 decimals. No rounding,
   no FX conversion.
4. State `price_basis` (`list_price`, `promotional`, `financing`, `transaction`,
   `other`) and `vat_inclusion` (`incl_vat`, `excl_vat`, `mixed`, `unknown`).
   Promotions and financing are never list prices. Do not invent a VAT rate.
5. For `vehicle.specs`, always state `consumption_standard` and
   `consumption_unit` with `consumption_value`; non-WLTP standards stay
   labelled and never become canonical WLTP values. Missing values stay
   `null` — never guessed.
6. Provide provenance: `source_id`, `source_url`, `retrieval_date`,
   `source_sha256`, `publisher`, `evidence_classification` (must start with
   `official_`). Preserve Arabic source text in `provenance.source_text`.
7. Set `test_only: true` on any synthetic example. Synthetic records never
   become accepted evidence (they land in `test_only.jsonl`).
8. Validate first, then stage:

```powershell
python scripts/gulf_intake.py validate <submission.md> <submission.jsonl>
python scripts/gulf_intake.py process <submission.md> <submission.jsonl> `
  --out-dir research/gulf/staging/<batch> --merge-accepted
```

`validate` exits 1 only for real rejects/parse errors. `process` writes
deterministic `accepted.jsonl`, `quarantine.jsonl`, `rejected.jsonl`,
`test_only.jsonl`, `coverage.json`, `coverage.md`,
`missing_field_worklist.json` and `intake_summary.json` under the chosen
staging directory. It refuses any output path under `data/inventory` or `db/`.

9. Re-running `process --merge-accepted` with the same submissions is a
   byte-identical no-op for `accepted.jsonl` (counted as
   `duplicate_unchanged`). Reusing a `submission_id` with a different payload
   is rejected. Output files are sorted by ID and canonical JSON, so reruns
   are stable.
10. Optional: pass `--ca-registry <path-to-ca_id_registry.jsonl>` to verify
    declared `ca_id` values against the FINGERPRINT registry (read-only).
    Without a registry, declared IDs are flagged `UNVERIFIED_REFERENCE`; no
    identity is minted by this tool.

## Acceptance gates (fail-closed)

- Schema conformance (Draft-07) + provenance completeness + `official_*` source
  classification.
- Currency/market match and exact minor-unit precision; no rounding.
- Canonical identity reused only with a single compatible config and no
  conflicting comparable specification (tolerance 0.1%).
- Regional variants, ambiguous identities, conflicting specs, incomplete
  provenance and `ca.tmp.*` references are quarantined with explicit reason
  codes; rejected records are never staged as accepted.
- Real research remains `research` grade, never `tco_ready`, never published,
  until owner review. No CA ID is issued from this PR.

## Test-only fixtures

`fixtures/falcon_b002_synthetic.md`, `fixtures/oasis_b003_synthetic.jsonl` and
`fixtures/duplicate_conflict_synthetic.jsonl` are synthetic shapes with
invented numbers and `test_only: true`. They exercise every disposition and
currency exponent. They are not research findings and are not accepted
evidence. See `tests/test_gulf_intake.py`.

## Blockers (not resolved here, by design)

1. The v2.1 canonical index `market_offer` CHECK allows only `AT/DE/CH`;
   admitting GCC markets requires a separate, reviewed migration and an owner
   decision. No new production table or migration is added in this PR.
2. FINGERPRINT (`#423`) and PRICE ATLAS (`#423`) are separate open PRs. This
   branch only consumes their published shapes; it cannot verify declarations
   against a registry that is not on this base. `--ca-registry` is optional.
3. Actual Qwen/DeepSeek submissions have not arrived. Until then only
   synthetic, test-only fixtures exist; no real GCC price, tax, spec or
   accepted evidence is present.
4. Independent review of this exact head is required before any merge; merge
   remains owner-only and no deployment is performed by this work.
