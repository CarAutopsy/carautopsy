# CarAutopsy Launchpad — local-first website

Work orders: **#303** (branding) and **#304** (carautopsy.com launch readiness).
Status: **local draft only**. No deployment, DNS change, hosting purchase or public data collection.

## Run locally

```powershell
cd apps/web
npm install
npm run dev
```

Open <http://localhost:3000>.

Production-mode local check:

```powershell
cd apps/web
npm run build
npm run start
```

The site reads the existing published artifact at `apps/web/public/data/autopsies.json` and the Austrian defaults from `country-packs/AT/defaults.yaml`. It does not modify the TCO engine, tax packs, provenance gates or catalogue.

## Pages

- `/` homepage
- `/catalogue` vehicle catalogue and search
- `/compare?v=…` vehicle comparison
- `/calculator/personal` personal ownership calculator
- `/calculator/business` illustrative business calculator
- `/fleet` fleet planner
- `/dashboard` results dashboard
- `/reports` HTML/A4 report with Print / Save as PDF
- `/about`, `/contact`

The legacy `/estimate` and `/explorer` routes remain available.

## Calculations and evidence

- Personal calculator reuses the existing `apps/web/src/app/estimate/ownership.mjs` contract.
- Catalogue/report calculations reuse the existing explorer formulas via `apps/web/src/lib/vehicle.ts`.
- Business VAT/tax-shield figures are explicitly illustrative user assumptions; they are not statutory advice.
- Missing vehicle values remain `UNKNOWN`; low-confidence records are labelled `LOW CONFIDENCE`.
- Every page carries an illustrative-data notice. No verified claim is made for a draft tax pack.

## Branding

Runtime assets are copied byte-for-byte from private `CarAutopsy/brand-assets` at commit `74e2d1a824cddcbf2ddbd4392c6f4870f3f8d774`.
See `apps/web/public/brand/README.md` for SHA-256, dimensions, alpha, sampled palette, usage and approval status.

Palette inspected from the supplied assets:

- mint `#48B395`
- charcoal `#141C1F`
- white `#FFFFFF`
- monochrome gray `#1B1B1B` / `#A1A1A1`

Public production use of the branding remains subject to owner acceptance under #303.

## Verification

Executed locally (Node only; no Python):

| Check | Result |
|---|---|
| `npm run build` | pass |
| `npm run typecheck` | pass |
| `npm run lint` | 0 errors, 0 warnings (8 informational style suggestions) |
| `npm run test` | 29 passed |
| `npm run test:e2e` | 16 passed (desktop + mobile) |

A clean rebuild removes `.next` before `npm run build`; the resulting route table includes `/reports`. The report route is application source under `apps/web/src/app/reports/` and is explicitly un-ignored in `apps/web/.gitignore` because the repository root ignores generated `reports/` directories. Browser tests use their own port (`3199`) so they cannot reuse another agent's server.

Browser coverage: primary routes, internal link resolution, no page/console errors, no page-level horizontal overflow, catalogue search/comparison, personal and business calculator validation, print report chrome hiding, logo loading and A4 PDF generation.

Screenshots are in `apps/web/screenshots/`:

- `desktop-home.png`
- `desktop-catalogue.png`
- `desktop-dashboard.png`
- `desktop-print-report.png`
- `mobile-home.png`
- `mobile-dashboard.png`
- `mobile-print-report.png`

## Engine-first rebuild (Launchpad II)

The website is now a thin customer-facing interface to the existing CarAutopsy
engine. Financial arithmetic was removed from the frontend; TCO, coverage,
scenario and PRESSROOM report results come from `apps/api/engine_service.py`
running on the private Ubuntu runner VM.

- `GET /api/health`, `/api/coverage`, `/api/vehicles`
- `GET /api/vehicles/:id`
- `POST /api/scenario`, `/api/report`, `/api/finance`
- Canonical catalogue search exposes ledger coverage separately from
  calculation-ready coverage; missing fields remain `UNKNOWN`.
- Synthetic fixture `synthetic-demo` is isolated for integration testing only.

Verification (Node only; no Python on the desktop):

| Check | Result |
|---|---|
| `npm run build` | pass |
| `npm run typecheck` | pass |
| `npm run lint` | 0 errors, 0 warnings (8 informational style suggestions) |
| `npm run test` | 29 passed |
| `npm run test:e2e` | 16 passed (desktop + mobile) |

Engine-side checks run on the VM: `python3 -m py_compile apps/api/engine_service.py`,
plus scenario/report smoke tests against `synthetic-demo`.

## Owner gates before public launch

1. Accept or reject the branding/asset usage under #303.
2. Approve legal/privacy wording for the public landing page.
3. Decide static hosting vs EU VPS, DNS/www–apex plan, rollback and budget under #304.
4. Approve a staged public calculator/report release only after exact-head tests, independent arithmetic acceptance, rights clearance and security/privacy review.
5. Keep vehicle photos, NEXUS payloads, credentials and unresolved-provenance claims out of the public site.
