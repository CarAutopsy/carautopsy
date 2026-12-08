# Mission 3 — Financial Workspace (engine-backed)

Draft PR. Implements the Financial Frontline Mission 3 financial workspace in `apps/web/`, with one additive endpoint in `apps/api/engine_service.py`. **All authoritative statutory/financial results come from the Python engine** (`scripts/tco_engine.py` + `engine/finance`); the web layer only validates user input, builds engine payloads, converts engine results to display units and renders them. Unavailable values stay `Not available` / null — never coerced to zero.

## What is new

- **`/workspace` route** in the preview server (`apps/web/ledger-preview.mjs`) + new browser-safe module `apps/web/financial-workspace.mjs` (helpers, page renderer, inline client module).
- **Same-origin `/engine/*` proxy** to the authoritative engine (`CARAUTOPSY_ENGINE_URL`, default `http://127.0.0.1:8000`), buffering POST bodies with explicit `Content-Length` (the stdlib engine does not read chunked bodies); 502 fail-closed when the engine is down. CSP gains `connect-src 'self'`.
- **`GET /defaults?country=`** in `engine_service.py`: read-only pack baselines (annual km, horizon, electricity tariff, fuel prices) with their provenance classes, so tariff overrides can be flagged against the exact statutory baseline. No existing engine behaviour changed.

## Requirements coverage

| # | Requirement | Implementation |
|---|---|---|
| 1 | Vehicle search & multi-select | `/engine/vehicles` + `/engine/facets` search; eligibility = engine `accepted` **and** an explicit offer tagged with the selected market |
| 2 | Side-by-side up to **6** configurations, explicit AT/DE identity | Selection keys `variant_id::market`, capped at 6; every column carries a market badge; ambiguous/bare tokens dropped |
| 3 | Annual mileage + duration 1–10 years | Engine `/scenario` `annual_km` / `years` (validated both sides) |
| 4 | AT / DE market selection | Market selector drives engine `country`; switching re-binds selection and drops configurations without an explicit market offer |
| 5 | Home / workplace / public charging tariffs | Weighted split (shares must sum to 100, positive rates) → weighted EUR/kWh sent to the engine; deviation from the pack default flagged **USER_ASSUMPTION** on screen and in print |
| 6 | Cash / loan / lease | Engine `/finance`: down payment, nominal APR (bp) + effective APR output, residual value as explicit % of acquisition price, fees, lease rental/allowance/excess-km; depreciation = price − residual, computed by the engine |
| 7 | Operating+Tax vs Complete Ownership | Two never-merged scopes: engine TCO total (energy, tax/NoVA, maintenance, insurance, tyres, inspection) vs `finance.totals.economic_cost_cents` (depreciation + financing + operating) |
| 8 | Monthly / annual / total / EUR/km | Unit conversions of engine totals only, for both scopes |
| 9 | Printable A4 report | `@page { size: A4 }` print layout, controls hidden, comparison + **always-visible** disclosures (pack identity/draft status, engine version/commit, every user assumption, SYNTHETIC / ILLUSTRATIVE finance labels, unavailable items). Zero collapsed disclaimers |

## Data reality (fail-closed, not a defect)

The canonical catalogue currently carries **AT offers only**; 5 configurations are calculation-ready (all BEV, all with gross prices). The DE pack and DE selection are fully supported by the engine and UI, but DE finance fails closed (`422 no offer for requested country DE`) and the workspace shows `Not available` rather than reusing a foreign offer. Statutory packs remain **draft**; nothing here promotes pack status.

## Boundaries respected

- No changes to `data/inventory/`, `scripts/build_r_int_*`, or M1/M2 scenario visibility logic in `ledger-data.mjs` / `ledger-preview.mjs` (the preview diff is routing/proxy/CSP/nav only).
- `engine_service.py` change is additive (`/defaults`), for the tariff baseline requirement.

## Verification (local Windows workstation, 2026-12-08, at this head)

- `python -m unittest tests.test_engine_service_convergence tests.test_engine_service_defaults tests.test_tco_engine tests.test_tco_adapter tests.test_tco_engine_refusals tests.test_tco_known_answer tests.test_tco_precision tests.test_pressroom_finance` → **Ran 136 tests, OK** (incl. 4 new `/defaults` tests).
- `apps/web`: `node --test tests/` → **110 tests, 110 pass, 0 fail** (17 new workspace tests, incl. inline-client-script syntax regression and proxy forwarding/fail-closed tests).
- `npm run typecheck`, `npm run lint` (pre-existing warnings only), `npm run build` → all exit 0.
- Live smoke: engine on `:8000` + preview on `:3199`; `/engine/health`, `/engine/defaults?country=DE`, `/engine/vehicles`, POST `/engine/scenario` and `/engine/finance` for cash/loan/lease all 200 with engine totals; tariff override recomputed by the engine; DE finance 422 fail-closed.

## Local preview

```
python apps/api/engine_service.py --port 8000
cd apps/web && node ledger-preview.mjs --port 3199
# open http://127.0.0.1:3199/workspace
```

## Review

One consolidated independent review of this exact head is requested (per AGENTS.md review loop). Author does not self-approve; owner merges only on explicit request. **Do not merge this draft automatically.**
