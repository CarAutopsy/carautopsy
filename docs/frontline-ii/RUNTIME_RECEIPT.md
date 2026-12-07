# OPERATION FRONTLINE II — Runtime receipt

Work order: OPERATION FRONTLINE II (P0 CarAutopsy runtime and web integration); implementation
basis: PR #305 P0 comment `7473877708`. Lane: Cline — `apps/web/**`, web regression tests and
frontend runtime receipts only. No backend files were modified. [STATIC_READ]

## Original serving process (P0 subject)

Observed 2026-12-07 on the owner Windows 11 PC with `Get-NetTCPConnection -LocalPort 3000 -State Listen`:

- Listener PID 56272: `C:\Program Files\nodejs\node.exe` running
  `C:\Users\Architekt\Documents\GitHub\carautopsy-launchpad\apps\web\node_modules\next\dist\server\lib\start-server.js`
- Parent PID 15976: `node.exe C:\Users\Architekt\Documents\GitHub\carautopsy-launchpad\apps\web\node_modules\.bin\..\next dev`

Port 3000 was therefore served by `next dev` (development mode), not a production build. [TRACE_EXECUTION]

## Original checkout

- `C:\Users\Architekt\Documents\GitHub\carautopsy-launchpad` is a detached-HEAD checkout at
  `665cd920d01bdbc827ac166adfd70414bc5156a1` ("style(web): clear print and specificity lint warnings",
  2026-12-06 19:19 +0100), with one modified file (`apps/web/next-env.d.ts`, generated). [TRACE_EXECUTION]
- `665cd92` is an ancestor of BOTH the pinned PR #305 head `094411c4…` and the pinned integration
  head `7b94c1a36…`; it is an early, pre-`engine.ts` iteration of the launchpad work. [TRACE_EXECUTION]
- At `665cd92` the tree contains NO `apps/web/src/app/api/**` routes and NO `apps/web/src/lib/engine.ts`. [STATIC_READ]
- Its homepage (`src/app/page.tsx:24`) contains the exact screenshot headline
  "Know the real cost before you buy." and renders through the legacy `loadSiteData()`
  (`src/lib/site.ts`) reading `public/data/autopsies.json`. [STATIC_READ]
- That artifact matches the owner screenshot exactly: envelope engine `0.4.0`, pack `AT@1.0.0`,
  generated `2026-11-10T08:52:24Z`; summary `variants: 2`, `bev_avg_monthly_eur: 198.6`
  (`tesla.model-3.highland.rwd-60`), `ice_avg_monthly_eur: 387.16` (`vw.tiguan.2026.tdi-150`);
  arithmetic catalogue average `(198.60 + 387.16) / 2 = 292.88`. Its `DATA_NOTICE`
  ("Illustrative local build. Published vehicle figures are evidence-gated …") matches the
  notice in the screenshot. [TRACE_EXECUTION]

**Verdict:** the screenshot was produced by an obsolete `next dev` server on an obsolete
pre-#305 checkout still serving the legacy artifact loader. Neither pinned homepage is wrong;
the wrong build was running. No code was killed, reset or discarded during this diagnosis. [TRACE_EXECUTION]

## Direct engine vs. proxy responses

Engine configuration at the integration head: `ENGINE_URL = CARAUTOPSY_ENGINE_URL || http://100.77.22.45:8000`
(`apps/web/src/lib/engine.ts`). No `.env*` file exists in the checked-out trees, so the fallback
was the effective configuration. [STATIC_READ]

| Endpoint | Direct engine (100.77.22.45:8000) | Proxy on the original dev server (localhost:3000/api/*) |
|---|---|---|
| `/health` | 200 — status ok, engine 0.5.0, engine_commit `2d74d406706d76b57a1b6c897846c337134e6e5b`, catalog_revision `b335e17d58cd1039`, country_pack_status draft | 404 (no /api routes exist at `665cd92`) |
| `/coverage` | 200 — catalog_variant_count 124, accepted_count 5, rejected_count 119, research_coverage 144 researched / 0 verified / 0 TCO-ready, pack `AT@1.2.0-draft` | 404 |
| `/facets` | 200 — 7 makes, 12 models, 3 powertrains | 404 |
| `/vehicles?make=Tesla&limit=100&offset=0` | 200 — total 3: `tesla.model-y.hinterradantrieb.rwd` accepted; `tesla.model-3.highland.rwd-60` quarantined; `tesla.model-y.juniper.rwd-60` research-only | 404 |

After the corrected runtime (below), the same four proxy endpoints return 200 through the
Next.js route handlers and the full browser suite runs against them (ACCEPTANCE.md). [TEST_OBSERVED]

## Corrected runtime

- Worktree: `C:\Users\Architekt\Documents\GitHub\Projects\_worktrees\carautopsy\frontline-ii-web-runtime`
- Branch: `fix/frontline-ii-web-runtime`, created from the exact integration head `7b94c1a361a0f05fdae5c6fd6a64e1877af8e8e3`. No existing worktree was overwritten.
- Toolchain at this head: Next.js `^16.0.0`, React `^19.2.0`, Tailwind `^4.1.0`, Biome 2.6.7, Playwright 1.65.2 (channel msedge), Node v26.14.0, npm 12.2.2. The work-order header lists "Next.js 15.5.29 / Tailwind 3.4.19"; that does not match the pinned integration head and is recorded here as a discrepancy — the pinned head governs. [STATIC_READ]
- Verification runtime: production build (`npm run build`, then `next start -p 3199` launched by Playwright); all 60 browser tests executed against the live engine through the proxies. [TEST_OBSERVED]
- The original stale dev server (PIDs 56272/15976) was deliberately left running, per the
  "do not kill unrelated Node processes" constraint. The owner should stop it and restart the
  frontend from this branch (or the approved integration head) so only one CarAutopsy frontend
  is served locally.

## Engine facts the frontend now relies on (frontend-lane evidence)

- The engine ignores an `accepted=true` query parameter (`/vehicles?accepted=true` returned
  `total: 124` with mixed flags) and caps `limit` at 100. The calculation-ready list is
  therefore taken from `/coverage` `accepted_ids` and each id is fetched individually
  (`src/lib/acceptedClient.ts`, `getAcceptedCards()` in `src/lib/engine.ts`). [TRACE_EXECUTION]
- Engine ordering places accepted records first; pages 1–5 (5 × 24) were fetched directly and
  contained no duplicate `variant_id`, consistent with `total: 124`. [TRACE_EXECUTION]
- `/facets?make=Tesla` returns make-filtered models `["Model 3", "Model Y"]`. [TRACE_EXECUTION]
- No `API_CONTRACT.md` was found in the repository or in OpenCode's `backbone-ii` worktree at
  the time of work; payload shapes were derived exclusively from live engine responses and are
  listed in DESIGN_HANDOVER.md for reconciliation with BACKBONE II. [STATIC_READ]
