# Austrian Tax-Pack Evidence Gaps — Motorbezogene Versicherungssteuer

Date: 2026-11-29
Status: evidence-request addendum only
Austrian pack status: draft (`AT@1.2.0-draft`)

This addendum identifies two material evidence gaps in the Austrian tax-pack verification request. It does not verify the Austrian tax pack, change its status, regenerate the TCO artifact, alter any safety gate, promote a candidate, or enable retrieval.

## E22 — ICE 2028–2029 applicability and rules

### Status

`PENDING_OWNER`

### Issue

The Austrian tax pack contains ICE motorbezogene Versicherungssteuer annual rules only for 2024–2027. It contains no ICE rule for 2028 or 2029.

The accepted VW Tiguan 2026 TDI 150 is an ICE vehicle. A five-year TCO horizon beginning in 2026 can extend into 2028–2029. The pack must either contain a verified ICE rule for those years or explicitly document that no ICE motorbezogene Versicherungssteuer applies from 2028 onward, supported by official evidence.

### Required determination

Determine whether ICE motorbezogene Versicherungssteuer applies in 2028 and 2029.

### Required evidence

If the tax applies:

- Official BMF rule for ICE 2028.
- Official BMF rule for ICE 2029.
- Annual `rate_eur` for each year.
- Power deduction, if applicable.
- CO2 deduction, if applicable.
- Minimum taxable power and CO2 values, if applicable.
- Effective dates.
- Vehicle-class and powertrain scope.
- Any transition, phase-in, expiry, or termination rule.

If the tax does not apply:

- Official BMF legal or administrative source establishing termination, expiry, or non-applicability.
- Effective date of termination, expiry, or non-applicability.
- Scope of the termination, expiry, or non-applicability.

### Required owner action

Provide an official BMF URL, official BMF PDF/document, or commissioned legal/tax professional attestation. Do not infer that the 2027 ICE rule continues into 2028 or 2029.

### Affected accepted result

- VW Tiguan 2026 TDI 150

### Acceptance criterion

The verification worksheet must contain an explicit, evidence-backed determination for ICE 2028 and ICE 2029. Every rate, deduction, minimum, threshold, and effective date must be supported by a dated official BMF source. The evidence must explicitly address the accepted VW Tiguan 2026 TDI 150.

### Upload path

`docs/evidence/at-tax-pack/owner-supplied/E22/`

## E23 — Authoritative BMF source and full rate-table traceability

### Status

`PENDING_OWNER`

### Issue

`country-packs/AT/sources.yaml` identifies `at-bmf-motorbez` with only `https://www.bmf.gv.at/`. The tax pack identifies the more specific BMF Versicherungssteuer rate page:

`https://www.bmf.gv.at/themen/steuern/kraftfahrzeuge/motorbezogene-versicherungsteuer/steuersatz-motorbezogene-vers.html`

The owner must confirm the specific BMF page is authoritative and provide evidence traceable to every Versicherungssteuer value in the pack.

### Required determination

Confirm that the specific BMF Versicherungssteuer page is the authoritative source for the rates and rules in the Austrian tax pack.

### Required evidence

Provide the exact BMF document version, title, publication date if available, retrieval date, and licence/terms status.

Provide the exact rate table or concise factual extract supporting:

- BEV power thresholds and rates.
- BEV weight thresholds and rates.
- ICE 2024–2027 rates, deductions, and minima.
- PHEV 2024–2029 rates, deductions, and minima.
- The ICE 2028–2029 determination recorded in E22.
- Deductions and minima.
- Transition, phase-in, expiry, or termination rules.

### Required owner action

Provide an official BMF URL, official BMF PDF/document, or commissioned legal/tax professional attestation. The evidence must identify the exact official BMF source, not merely the BMF homepage.

### Affected accepted results

- Tesla Model 3 Highland RWD 60
- VW Tiguan 2026 TDI 150

### Acceptance criterion

Every Versicherungssteuer value in the Austrian tax pack can be traced to the specific official BMF source or another dated official BMF source. The source-register discrepancy must be explicitly recorded as an owner decision or evidence requirement.

### Upload path

`docs/evidence/at-tax-pack/owner-supplied/E23/`

## Required local workflow amendment

OpenCode must incorporate these gaps into:

- `docs/operations/AT_TAX_PACK_EVIDENCE_INTAKE_WORKFLOW_2026-11-29.json`
- `docs/operations/AT_TAX_PACK_EVIDENCE_OWNER_CHECKLIST_2026-11-29.md`

Required updates:

- Add E22 and E23 using the same fields as E01–E21.
- Set both items to `PENDING_OWNER`.
- Update `items_total` from 21 to 23.
- Update `PENDING_OWNER` from 21 to 23.
- Update `missing_items` from 3 to 5.
- Retain `partial_items` at 18.
- Retain `RECEIVED`, `VALIDATED`, and `REJECTED` at 0.
- Cross-reference E23 to the ICE 2028–2029 determination in E22.
- Retain E07 as the ICE 2026 evidence item.
- Retain E08 as the PHEV temporal-rules evidence item.

## Boundaries

- Do not modify `country-packs/AT/manifest.yaml`.
- Do not modify `country-packs/AT/taxes.yaml`.
- Do not modify `country-packs/AT/sources.yaml`.
- Do not mark the Austrian tax pack verified.
- Do not regenerate the TCO artifact.
- Do not bypass or alter any guard, validator, freshness limit, or publication path.
- Do not enable retrieval, make provider calls, make paid calls, or access credentials.
- Do not alter approved-source-hosts.json.
- Do not promote candidates or close issues.
- Do not push directly to `main`.
- Do not merge the eventual publication PR automatically.
