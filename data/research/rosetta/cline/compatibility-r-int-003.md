# Compatibility with R-INT-003 (Gemini, PR #313)

Gemini's audit PR (#313, branch `audit/rosetta-public-only`, head `37324e67`) extends the
consolidated inventory from 972 to 1,077 configurations and adds normalized
`identifier_observations` + `configuration_identifier_links` to `data/inventory/carautopsy.db`
and `consolidated_vehicle_inventory.json`. Coordination notes for manifest compatibility:

1. **Frozen corpus untouched.** The Cline primary shards, `manifest.json` and `coverage.json`
   remain at commit `645bcb1ecd073ae77b676855d680110981ae1ffc`. Nothing was rewritten.
2. **Intake shape.** `intake.json` now provides the issue-#310 common intake object
   (`schema_version: 1`, `lane`, `sources[]`, `identifier_observations`, `coverage`,
   `limitations[]`) pointing at the JSONL shards, so the integration lane can consume the
   corpus without re-deriving the contract from the manifest.
3. **Candidate recomputation.** The frozen `candidate_config_ids` were computed against the
   972-configuration snapshot at base `2259627…`. `recompute-candidates.mjs` re-derives
   candidates + `identity_match_status` against any newer inventory snapshot (e.g. the
   1,077-configuration world) into a separate output directory — the integration lane can
   diff and decide; the frozen shards stay authoritative for the freeze.
4. **Rights alignment.** Gemini withholds 16 `EUROTAX_RESTRICTED` AT rows; the Cline corpus
   contains no AT data and no restricted rows — its two rights markers are
   `OGD-CH-ATTRIBUTION-REQUIRED` (CH, not customer-facing-cleared, licence confirmation
   drafted in `astra-commercial-reuse-research.md`, letter NOT sent) and `CC-BY-4.0-EEA` (EU).
   No conflict with the `EUROTAX_RESTRICTED` enforcement.
5. **Dispositions.** `reconciliation.json` records the nine blank-category Swiss records
   (`SPECIAL_PURPOSE_VEHICLE_NOT_M1`) — the integration lane must not consume them as M1
   configuration evidence.
6. **Peer-check status.** Both #311 (OpenCode) and this lane are recorded as
   `PENDING_FROZEN_MANIFEST` in PR #313; this lane's primary corpus is now frozen at
   `645bcb1…` — the peer-check tooling in `peer-check/` executes against OpenCode's corpus
   as soon as it freezes.
