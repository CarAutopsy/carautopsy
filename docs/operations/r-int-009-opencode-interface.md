# R-INT-009 Interface Contract for OpenCode Audit & Exact Identifier Resolution

Branch owner (`feat/consolidated-vehicle-inventory`): consolidated inventory, website integration, and TCO readiness.
OpenCode audit & exact-match workstream: independent audit of R-INT-008 + exact national identifier resolution on a separate branch.

## 1. Consolidated Identifier Schema (`data/inventory/carautopsy.db`)

- **`identifier_observations`**:
  - Key columns: `observation_id`, `source_issue`, `country`, `system`, `raw_code`, `code_parts_json`, `status`, `make`, `model`, `generation`, `variant`, `model_year`, `drivetrain`, `powertrain`, `source_id`, `source_scope`, `rights_status`, `public_export_allowed`, `identity_match_status`, `evidence_note`.
  - Systems: `AT_NATCODE`, `CH_TG`, `DE_HSN_TSN`, `DE_KBA_HHN_PARTIAL`, `EU_TYPE_APPROVAL_TVV`.
  - `DE_KBA_HHN_PARTIAL` rows keep `hsn: null` and `partial_pair: true` isolated from `DE_HSN_TSN`.
  - `EU_TYPE_APPROVAL_TVV` deduplication preserves distinct `type`/`variant`/`version`/`extension` sub-TVVs losslessly (`203` unique PR `#314` sub-TVVs).
- **`configuration_identifier_links`**:
  - `match_status` taxonomy: `AMBIGUOUS`, `FAMILY_CANDIDATE`, `EXACT_CONFIGURATION`.
  - `EXACT_CONFIGURATION` remains strictly fail-closed until independent peer verification (`PEER_MATCH` + `independent_identity_acceptance == True` + matching `accepted_config_id`).

## 2. Website & API Contracts (`apps/web/ledger-data.mjs`)

- `loadInventory(root)` returns `{ rows, ownerInternal, summary, safeguards, counts, tcoScenarios }`.
- Every consolidated row exposes:
  - `id` (`config_id`), `make`, `model`, `name`, `category`, `powertrain`, `segment` (`"European commercial"` | `"Historical research"` | `"Non-European research"`), `completeness`, `tcoTier`, `tcoReady`, `tcoScenario` (`null` or verified engine output), `identifierCodes`, `fields`, `auditFields`.
- `filterRows(rows, query, make, category, segment, tcoFilter, powertrain)` keeps exact normalized token lookup for identifier codes (`AT_NATCODE`, `DE_HSN_TSN`, `CH_TG` including `AX*`, `EU_TYPE_APPROVAL_TVV`) alongside free-text, manufacturer, category, segment, TCO readiness, and powertrain filters.
- `lookupExactNationalCode(query, root, ownerInternal)` performs read-only exact SQLite lookup (`WHERE raw_code IN (...)`, or `system = 'DE_KBA_HHN_PARTIAL'` for `TSN:<code>`), strictly hiding non-allowlisted observations when `ownerInternal === false` and returning `unmatchedRows` under `"Unmatched national code (staged observation)"`.

## 3. OpenCode First100 Alias Reconciliation Scope (12 Families)

See `data/inventory/first100_missing_41_assignments.json` (`track = "OC-ALIAS-RECON"`):
`BYD Seal U / Seal U DM-i`, `BYD Shark`, `Ford Puma`, `Ford Tourneo Courier / E-Tourneo Courier`, `JAECOO 8`, `MG HS`, `MG ZS`, `MG4 EV`, `MGS5 EV`, `OMODA 5`, `OMODA 7`, `OMODA 9`.
