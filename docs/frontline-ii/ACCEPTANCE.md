# OPERATION FRONTLINE II — Acceptance receipt

Lane: Cline (`apps/web/**`, web tests, frontend receipts). Exact head: recorded in the final
commit of branch `fix/frontline-ii-web-runtime` (see PR description). All commands were run on
the owner Windows workstation with the scripts defined in `apps/web/package.json`. [TRACE_EXECUTION]

## Baseline (pre-change, exact integration head `7b94c1a`)

- `npm run typecheck` — pass (exit 0). Log: `baseline-typecheck.log`.
- `npm run test` — 29/29 pass. Log: `baseline-test.log`.
- `npm run lint` — FAIL (exit 1): 2 errors (`useExhaustiveDependencies` in `CatalogueClient.tsx`
  and `PersonalCalculator.tsx`), 3 warnings, 8 infos. Both error sites were rewritten by this
  sprint. Log: `baseline-lint.log`.

## Post-change results

- `npm run typecheck` — pass (exit 0).
- `npm run lint` — pass (exit 0; 0 errors, 0 warnings; 8 informational style suggestions remain
  in `estimate/ownership.mjs`, `estimate/page.tsx`, `lib/business.ts` and one
  `noDescendingSpecificity` info in `globals.css`, all pre-existing).
- `npm run test` — 34/34 pass (29 pre-existing + 5 new: coverage separation, malformed-payload
  tolerance, field humanization, query builder, detail→card mapping incl. the
  no-fabricated-identity rule).
- `npm run build` — pass; all routes compiled (`/`, `/catalogue`, `/compare`, `/calculator/*`,
  `/dashboard`, `/diagnostics`, `/estimate`, `/explorer`, `/fleet`, `/reports`, `/about`,
  `/contact`, `/vehicles/[id]`, 8 `/api/*` handlers).
- `npm run test:e2e` — **60 passed** (desktop + mobile; `A01–A15`, `F01–F14`, capture spec),
  29.7 s, against the production server on 127.0.0.1:3199 and the live engine
  (`http://100.77.22.45:8000`) through the proxies. Logs: `e2e2-out.log` / `e2e2-err.log`.

## Mandatory browser test matrix (F01–F14)

| ID | Requirement | Result |
|---|---|---|
| F01 | Homepage search Tesla preserves query | PASS (URL `/?q=` → `/catalogue?q=Tesla`; input keeps value) |
| F02 | Manufacturer Tesla opens all eligible records | PASS (3 records: accepted, quarantined, research-only) |
| F03 | Model 3 deep link survives asynchronous facet load | PASS (`Model 3` stays selected after facets arrive; exactly 1 filtered row) |
| F04 | Rapid Tesla/VW/Renault switching — no stale facet responses | PASS (AbortController rejects obsolete responses). BYD is not selectable because the current inventory has no BYD records; recorded as an inventory fact, not a test skip. |
| F05 | All paginated unique ids reconcile to API total | PASS (124 ids walked via Next pagination, zero duplicates, equals `/api/vehicles` total) |
| F06 | Research detail opens without TCO authorization | PASS (spec sections render; no action buttons) |
| F07 | Accepted vehicle opens eligible calculator flow | PASS (VW ID.3 → personal calculator preselected) |
| F08 | Quarantined Model 3 cannot execute TCO | PASS (restricted notice; no Calculate; direct `?variant=` refused with explicit notice; engine rejects the scenario POST) |
| F09 | Engine outage shows explicit unavailable state | PASS (simulated via route abort: catalogue shows unavailable + Retry + Retry filters, zero rows). Homepage outage is SSR-side and cannot be simulated from the browser; homepage degrades via `EngineUnavailableError` handling in code. |
| F10 | No legacy EUR 198.60 / 387.16 / 292.88 metrics on landing page | PASS (headline and legacy metrics absent) |
| F11 | Personal/business/fleet/report routes remain functional | PASS (all routes < 400; fleet renders; report renders) |
| F12 | Six-vehicle selection respects eligibility | PASS (research/quarantined Compare buttons disabled; 5 accepted selectable; `?v=` with 7 ids caps at 6 rows) |
| F13 | No internal schema paths or private evidence leak | PASS (no `100.77.22.45`, `CARAUTOPSY_ENGINE_URL`, `missing_mandatory_inputs`, `owner_decision_fields`, `provenance.confidence`, `first100`, `packed-refs` on customer pages) |
| F14 | Desktop/mobile search and navigation | PASS (mobile 390px search works; no horizontal overflow) |

## Required screenshots (real browser, Chromium/Edge via Playwright)

`apps/web/screenshots/frontline-ii/`:
`desktop-homepage.png`, `desktop-tesla-catalogue.png`, `desktop-tesla-model-detail.png`,
`desktop-research-only-detail.png`, `desktop-calculation-ready-flow.png`,
`mobile-homepage.png`, `mobile-tesla-catalogue.png`.

## Runtime receipt

See [RUNTIME_RECEIPT.md](RUNTIME_RECEIPT.md): original serving process (PID tree), original
checkout and commit, direct/proxy health responses, and the corrected runtime.

## Explicit outstanding blockers / limitations

1. **No formal API contract exists yet.** Payload shapes were derived from live engine
   responses only; they must be reconciled with BACKBONE II's `API_CONTRACT.md` when OpenCode
   publishes it. Backend-dependent browser acceptance remains blocked until OpenCode's
   exact-head build is available; nothing here claims backend acceptance.
2. **Stale dev server on port 3000** (`carautopsy-launchpad` @ `665cd92`) is still running and
   was left untouched. It also interferes with any tooling that hardcodes port 3000 (A14 did,
   and was fixed to be baseURL-relative). Owner should replace it with the corrected runtime.
3. **Photography rights pending.** No photograph is rendered; cards and detail pages carry the
   existing "Photo pending rights clearance" placeholder. PRs #301/#302 media remain unpublished.
4. **TCO figures remain evidence-gated.** The published `autopsies.json` artifact is still
   engine `0.4.0` / pack `AT@1.0.0` (2026-11-10) versus contract engine `0.5.0`; the
   `/explorer` publication gate was not modified and still withholds figures. No gate was
   weakened.
5. **Known live-engine behaviours** (frontend accommodates, backend owns): no `accepted`
   filter; `limit` cap 100; ordering accepted-first.
6. The e2e outage simulation covers client-proxied data paths; SSR homepage degradation is
   covered by code (`EngineUnavailableError` handling) but not by a browser test.
