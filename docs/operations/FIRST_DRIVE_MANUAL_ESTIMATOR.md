# FIRST DRIVE — manual ownership-cost estimator

Work order #200, FD-01. This route is an independent user-assumption calculator, not a published vehicle calculation. It does not import the existing catalog, tax pack, TCO artifact, engine or restricted research.

## Local use (after owner approval)

In an existing trusted checkout, start the normal local web application using the repository's existing LOCAL_DEPLOYMENT.md instructions. Open /estimate on that local application. This is a separate route; the existing verified vehicle explorer remains unchanged. Do not deploy the candidate before review.

Enter all six inputs explicitly:

- All-in purchase price (EUR), including any acquisition taxes/fees, excluding interest.
- Expected net sale proceeds (EUR), after selling costs.
- Annual running costs (EUR), including insurance, fuel/electricity, recurring taxes, maintenance, repairs, tyres and inspections.
- Total financing interest and lender fees over the ownership period (EUR), excluding principal and installment repayments; enter zero for cash.
- Whole years (1–30) and annual distance (0–1,000,000 km).

Use a decimal point or comma, no thousands separators. Zero is explicit, never a default for missing data. Money inputs are capped at EUR 10,000,000 each. Calculation uses bounded integer cents.

Net nominal cost = all-in purchase - net resale + annual running costs * years + total financing interest and fees. Signed net gain is retained; monthly and distance equivalents use signed half-away-from-zero cent rounding. Zero distance returns N/A. No inflation, discounting, amortization, forecasting, statutory inference, data import or user input persistence. Every result is USER_ASSUMPTIONS_NOT_VERIFIED.

## Evidence

[WITHDRAWN] An earlier revision of this section claimed a ChatGPT-container Node test run and git blob-hash verification. Those claims were withdrawn as unsubstantiated (PR #201 correction comment 7357618265) and are not evidence.

[TEST_OBSERVED] 2026-12-04, Claude, local Windows workstation, Node v26.14.0, from `apps/web` at the PR head: `node --test tests/ownership.test.mjs` reported 10 passed, 0 failed, 0 cancelled, 0 skipped. `git hash-object` of `src/app/estimate/ownership.mjs` is e5068b05bacc6aaf8404a816742f4273110f56b4 and of `tests/ownership.test.mjs` is 537af50f0397b11f5e127a473b21620b767e46b7 (observed, not compared with any earlier claim). This is arithmetic-only evidence.

[STATIC_READ] `apps/web/tsconfig.json` sets `allowJs: true`, so the `.mjs` import in `page.tsx` is expected to type-resolve.

Not run: `npm run lint`, `npm run typecheck`, `npm run build` (no `node_modules` installed in the checkout) and any browser check.

## Independent review and next gates

On the approved existing candidate checkout, from apps/web, run `node --test tests/ownership.test.mjs`, `npm run lint`, `npm run typecheck`, `npm run build` using the project's trusted dependency setup. Review the browser route with synthetic inputs, invalid inputs, zero km, changing inputs invalidating prior result, keyboard accessibility and absence of calculator data egress. Confirm the original homepage still withholds unapproved vehicle data. Owner merges only.

FD-02 Austrian evidence verification and FD-03 existing explorer reconciliation remain separate work orders. No changes to tax pack, official artifact, catalog, engine contract, publication gates or live retrieval.
