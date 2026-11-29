# Local deployment procedure (no public deployment)

This procedure starts the CarAutopsy web application on the local machine only.
It does not publish a service, activate a source, dispatch research or call any
paid API. The published artifact is evidence-gated and remains read-only.

## Prerequisites

- Python 3.12 (CI uses Python 3.12; do not rely on 3.14-only behaviour).
- Node.js with npm (frontend build verified on Node 26 / npm 12).
- A clean checkout of `main`.

## 1. Python environment

```bash
python3.12 -m venv .venv
. .venv/bin/activate          # Windows: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m pytest -q
```

`tools/run_scoped_ruff.py` and `tools/validate_handover.py` use the same
environment. A full Linux Python 3.12 regression must finish with zero failures
before the frontend is built.

## 2. Frontend build

```bash
cd apps/web
npm install
npm run lint
npm run typecheck
npm run build
```

The production build writes to `apps/web/.next`. It does not publish anything.

## 3. Verify the publication boundary

`apps/web/src/app/page.tsx` hides all figures unless the artifact matches the
current engine version, country-pack version/status and freshness window. The
Austrian tax pack is `draft`/unverified on `main`, so a real checkout correctly
shows the stale/unapproved notice.

## 4. Optional local fixture demonstration

Only in a disposable copy of the checkout:

1. Set `country-packs/AT/manifest.yaml` and `taxes.yaml` status to `verified`
   and use calculation-ready fixture vehicles with registration year 2026.
2. Run `PYTHONPATH=src:. python scripts/validate_catalog.py`.
3. Run `PYTHONPATH=src:. python scripts/autonomous_pipeline.py`. It writes
   `apps/web/public/data/autopsies.json` and prints a proposal-only receipt
   (`direct_main_push: false`, `draft_pr_created: false`).
4. Rebuild the frontend and start it locally:

```bash
cd apps/web
node node_modules/next/dist/bin/next start -p 3000
```

5. Open `http://127.0.0.1:3000`. Stop the process with Ctrl+C.

Never commit fixture status changes, generated artifacts or `node_modules`.

## 5. Security and scope

- Security headers are set in `apps/web/next.config.ts`; no CSP relaxation is
  added for local development.
- `robots` metadata is `noindex, nofollow`; this app is not for public indexing.
- No credentials, provider keys, cookies or source tokens are read by the app.
- No live retrieval, metered call, source activation, queue dispatch, publication
  or merge is performed by this procedure.

## 6. Evidence

Record exact Python/Node versions, test counts, lint/typecheck/build results and
any browser smoke results in a `.carautopsy/sessions/` handover and publish the
exact head/evidence on GitHub.
