# Single Source of Truth (SSOT) — Catalogue Projection

## Scope
This note audits the duplicate/overlapping catalogue projection paths in the CarAutopsy Financial Frontline repo and defines the single authoritative customer-facing projection.

Audited sources (code only):
- `apps/web/ledger-preview.mjs` + `apps/web/ledger-data.mjs` (standalone/local ledger preview server)
- `apps/web/src/app/explorer.tsx` (client-side TCO explorer over published TCO payload)
- `apps/web/src/components/CatalogueClient.tsx` + `apps/web/src/lib/inventory.ts` (Next.js catalogue UI + projection helpers)
- `apps/web/src/lib/ledger-server.ts` + `apps/web/src/lib/ledger-browse.mjs` (Next.js ledger-family projection from FIRST100 ledger JSON)
- `apps/api/engine_service.py` (Python engine HTTP bridge over canonical catalogue variants + adapter/TCO engine)
- Canonical/ATLAS/SQLite research sources under `catalog/`, `data/`, and `data/inventory/` (read-only inputs; not inspected as large JSON payloads here)

## Duplicate / overlapping catalogue paths

### 1) Legacy/local ledger preview path (standalone)
- **Entry:** `apps/web/ledger-preview.mjs` (`node ledger-preview.mjs`).
- **Data loader/projection:** `apps/web/ledger-data.mjs` `loadInventory()` reads consolidated inventory JSON (`data/inventory/consolidated_vehicle_inventory.json`) plus optional TCO/readiness sidecars, then projects rows via `consolidatedRow()`/`gapRow()`.
- **Filtering/sorting:** `filterRows()` / `sortRows()` in `ledger-data.mjs`; `page()` in `ledger-preview.mjs` renders HTML, applies filter/sort, and only paginates the unfiltered default view (filtered views render full result set).
- **Readiness semantics:** mixes research readiness/tier labels (`tcoTier`, `tcoReady`, near-ready/missing) from inventory/matrix with scenario presence. This is a research/owner inventory projection, not the engine acceptance boundary.
- **Risk:** duplicate projection logic and readiness vocabulary diverge from the Next.js catalogue and from engine acceptance.

### 2) Next.js ledger-family browse path
- **Entry/data:** `apps/web/src/lib/ledger-server.ts` reads `data/research/first100/first100_family_ledger_...json` and projects through `projectLedger()`.
- **Projection:** `apps/web/src/lib/ledger-browse.mjs` exposes identity-only PUBLIC_ONLY family rows (`researched`/`planned`) with `filterLedger()`.
- **Risk:** separate "catalogue-like" browse model (family ledger) with different schema/status semantics than canonical variant catalogue.

### 3) Next.js customer catalogue path (engine-backed)
- **Entry:** `apps/web/src/components/CatalogueClient.tsx` (client component).
- **Data source:** fetches `/api/vehicles` and `/api/coverage` (Next route handlers; engine-service backed in deployment) and optionally `/api/vehicles/:id` for detail enrichment.
- **Projection/helpers:** `apps/web/src/lib/inventory.ts` provides presentation/filter/sort helpers (`filterByTcoReadiness`, `sortCatalogueItems`, `tcoReadinessBadge`, price/spec formatting).
- **Current behavior:** UI fetches one API page (`limit/offset`) then applies client-side filter/sort to that fetched page. Sorting is null-safe for price/power in existing helpers, but pagination is API-owned; this means global ordering across the full catalogue depends on API ordering.
- **Readiness semantics:** badge/filter are based on engine-facing `accepted` / `quarantined` (+ optional explicit `tco_ready_markets`). This is closer to engine acceptance, but the naming can be confused with statutory/TCO readiness.

### 4) TCO explorer path (published artifact, not catalogue inventory)
- **Entry:** `apps/web/src/app/explorer.tsx`.
- **Data source:** published TCO payload (`data.results` + envelope), not the canonical catalogue inventory.
- **Behavior:** local assumption adjustments (km/years/energy price/depreciation) recalculate displayed totals client-side for comparison planning; it does not compute statutory NoVA/motor-tax rates. Tax values come from the published payload/result fields.
- **Risk:** separate "vehicle results" UI with its own types (`Result`) and adjustment math; can be mistaken for catalogue SSOT.

### 5) Python engine service / canonical adapter path (calculation authority)
- **Entry:** `apps/api/engine_service.py`.
- **Data source:** canonical variant JSON files under `catalog/variants` (loaded into memory).
- **Authority boundary:** performs adapter acceptance (`adapt_record`), scenario TCO calculation (`calculate_tco`), finance and report assembly. It exposes accepted/missing/quarantined state and rejects non-calculation-ready vehicles.
- **Risk:** if UI duplicates tax/acceptance logic, it can drift from engine rules.

## Authoritative customer-facing projection (SSOT)

**Single authoritative customer-facing catalogue projection:** the engine-backed canonical vehicle catalogue projection consumed by the Next.js catalogue UI, normalized through `apps/web/src/lib/inventory.ts` SSOT helpers.

Concretely:
- **Source of records:** canonical catalogue variants served by engine service (`/vehicles`, `/coverage`, `/vehicles/:id`) derived from `catalog/variants` + engine adapter acceptance.
- **Projection owner (code):** `apps/web/src/lib/inventory.ts` exports the authoritative query/projection helpers:
  - `classifyCatalogueReadiness(item)` — explicit classifier returning `RESEARCH_OBSERVATION | STATUTORY_INPUT_READY | ENGINE_ACCEPTED`.
  - `queryAuthoritativeCatalogue(items, options, details?)` — single query path that applies PUBLIC_ONLY eligibility + filters + global sort over the full input set **before** pagination slicing; null metrics sort last and are never coerced to `0`.
- **UI consumer:** `apps/web/src/components/CatalogueClient.tsx` uses the SSOT helper for deterministic filtering/sorting/pagination of the catalogue items it renders.
- **Non-authoritative/secondary projections:**
  - `ledger-preview.mjs`/`ledger-data.mjs` = local/owner research inventory preview (not customer-facing SSOT).
  - `ledger-browse.mjs`/`ledger-server.ts` = FIRST100 family-ledger identity projection (family-level research view, not variant catalogue SSOT).
  - `explorer.tsx` = published TCO artifact comparison/exploration UI (calculation result exploration, not catalogue inventory SSOT).

## Readiness semantics (must not be conflated)

`classifyCatalogueReadiness()` distinguishes:

1. **RESEARCH_OBSERVATION** — observed/researched/quarantined/unknown record. No statutory-input readiness claim and no engine-accepted claim.
2. **STATUTORY_INPUT_READY** — upstream evidence indicates statutory inputs are ready for a market (explicit ready-market / matrix/tier signal). This does **not** mean the engine accepted a scenario result.
3. **ENGINE_ACCEPTED** — engine adapter/service acceptance signal (`accepted === true` and not quarantined). This is the only state that represents engine acceptance.

Rules:
- No TS code computes statutory tax (NoVA/motor tax/CO2 tax). Statutory calculations remain in Python engine/country packs.
- Missing values remain missing (`null`/unavailable). Sorting/query helpers never coerce missing prices/metrics to `0`.
- Unknown/unrecognized readiness/filter values fail closed (do not inflate to ready/accepted).

## Migration / enforcement notes
- New customer-facing catalogue filtering/sorting/pagination should go through `queryAuthoritativeCatalogue()`.
- Do not add browser-side statutory tax math.
- Keep ledger preview and research ledger projections clearly labeled as non-authoritative research views.
- When API pagination is used, the API should supply/align with the same authoritative ordering/filter contract; the SSOT helper defines the deterministic contract for full-set projection.
