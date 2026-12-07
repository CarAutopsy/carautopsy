# R-INT-009 Sanitized Website Integration PR Plan

Target branches:
- **Sanitized website integration PR branch (`PUBLIC_ONLY`):** `feat/website-inventory-tco-integration` (branched locally from `origin/audit/rosetta-public-only` at `842d9422cde347548fd529003c8dc5a6fe77ca3e`)
- **Owner-internal integration branch (LOCAL ONLY — NEVER PUSH):** `feat/consolidated-vehicle-inventory`

## Included Website & TCO Deliverables
1. **Customer-Facing Consolidated Catalogue (`apps/web/ledger-data.mjs`, `apps/web/ledger-preview.mjs`):**
   - Manufacturer -> Model -> Variant grouping for complete browsing across Tesla, BYD, XPeng, Skoda, VW, Renault, Kia, and all consolidated makes.
   - Multi-currency formatting (`EUR`, `CNY`, `NOK`, `SEK`) across summary pills and price rows (`formatMoney`).
   - Explicit segmentation filtering (`European commercial`, `Historical research`, `Non-European research`, `Research gap (family only)`).
   - Configuration-level `TCO readiness` tier & missing statutory field visibility (`AT_EV_TCO_READY`, `DE_EV_TCO_READY`, `PARTIAL_MISSING_STATUTORY_FIELDS`, `NON_EU_OR_HISTORICAL_RESEARCH`).
   - Embedded **First 10 Evidence-Supported European EV TCO Scenarios** comparison panel powered by `scripts/tco_engine.py`.
   - Exact national-code search (`AT_NATCODE`, `DE_HSN_TSN`, `DE_KBA_HHN_PARTIAL` via explicit `TSN:<code>`, `CH_TG` including `AX*`, `EU_TYPE_APPROVAL_TVV`) with fail-closed `PUBLIC_ONLY` rights allowlist gating.
2. **TCO & Readiness Tooling + Tests:**
   - `scripts/build_r_int_009_artifacts.py`
   - `tests/test_r_int_009_tco_and_catalog.py`
   - `apps/web/tests/ledger-preview.test.mjs`
   - `docs/operations/r-int-009-opencode-interface.md`

## Sanitization Boundaries Preserved
- **Excluded:** `OWNER_INTERNAL_ALL_SCOPES` SQLite ledger, `LOCAL_ONLY` sources (`#282`, `#294`, `#295`, `#296`), `EUROTAX_RESTRICTED` raw identifier codes, non-allowlisted `#314` / `#315` bulk files, `nexus_*_cache.json`, and quarantined `#318` ADEME enrichments.
- **No fabricated values:** Missing statutory inputs (`at_own_weight_kg`, `electric_continuous_power_kw`, `gross_vehicle_weight_kg`, consumption, CO2, displacement) fail closed cleanly in `tco_readiness_matrix.json`.
- **No automatic merge or deploy:** Prepared locally for owner review and PR publication decision only.
