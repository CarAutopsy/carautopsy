# CarAutopsy session handover — Operation Convergence III

Date: 2026-12-06
Agent: OpenCode
Work order: OPERATION CONVERGENCE III
Repository: CarAutopsy/carautopsy
Branch: feat/launchpad-local-first
PR: #305 (draft, on HOLD)
Exact head: 2e48406ef3693ba850374d495798bbe80a1eeb41

## Website implementation frozen

The website implementation is frozen at the exact head above. No further pages,
endpoints, synthetic production records or cosmetic changes were made after
this receipt.

## Verification at exact head

- `npm run build`: pass
- `npm run typecheck`: pass
- `npm run lint`: 0 errors, 0 warnings (8 informational style suggestions)
- `npm run test`: 29 passed
- `npm run test:e2e`: 14 passed (desktop + mobile)
- Engine-side: `python3 -m py_compile apps/api/engine_service.py` pass
- `python3 tests/test_engine_service_convergence.py`: 10 passed
- Web-build workflow runs unit and browser tests in CI.

## Convergence III repairs

- Removed remaining operating_cents UNKNOWN-to-zero fallbacks.
- Resolved FIRST100 supersession through validated metadata, not filename sorting.
- Bound finance calculations to canonical vehicle identity and authoritative TCO scenario.
- Rejected conflicting finance horizons, vehicle identities and operating costs.
- Verified no double-counting of acquisition, depreciation, financing and operating expenses.
- Verified financial outputs carry evidence classifications.
- API validation rejects fractional integers, invalid countries and out-of-range values.
- Added exact regression tests in tests/test_engine_service_convergence.py.
- Confirmed unit and browser tests are executed in CI via .github/workflows/web-build.yml.
- Added reproducible acceptance command: scripts/acceptance_first_vehicle.sh.

## Data status

No catalog variant is currently calculation-ready. FIRST100 ledger: 144 families
researched, 0 verified, 0 TCO-ready. Cline and Qwen-Max own vehicle data
recovery; this session did not duplicate that work.

## Guardrails

- No merge, public deployment, DNS change or hosting purchase.
- No Python executed on the Windows desktop.
- PR #305 remains on HOLD until a real vehicle analysis reconciles across the
  engine, website and PRESSROOM.
EOF