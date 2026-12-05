# Austrian Tax-Pack Verification — Owner Decision Package

Date: 2026-11-29
Prepared by: OPENCODE (offline preparation only; no verification performed)

## Decision required

The owner must decide whether to authorize legal/administrative verification of
the Austrian TCO tax pack and, if approved, provide or commission the exact
evidence listed below. OPENCODE does **not** verify the pack, change its status,
bypass a guard, alter a freshness limit, modify a validator, publish directly to
`main`, or enable retrieval.

## Pack identity

- Country: `AT` (Austria)
- Pack identifier: `AT@1.2.0-draft`
- Manifest: `country-packs/AT/manifest.yaml`
  - `version: "1.2.0-draft"`
  - `status: draft`
  - `effective_from: "2025-04-01"`
- Component versions:
  - `country-packs/AT/taxes.yaml` — `1.2.0-draft`, status `draft`
  - `country-packs/AT/inspections.yaml` — `1.0.0`
  - `country-packs/AT/defaults.yaml` — `1.0.0`
  - `country-packs/AT/sources.yaml` — `1.0.0`
- Engine contract: `tco-contract.json` — `engine_version: 0.5.0`,
  `max_artifact_age_days: 7`, `max_future_skew_minutes: 5`.
- Current published artifact: `apps/web/public/data/autopsies.json`
  - envelope `engine_version: 0.4.0`, `country_pack: AT@1.0.0`,
    `generated_utc: 2026-11-10T08:52:24.474152+00:00`
  - results: `tesla.model-3.highland.rwd-60`,
    `vw.tiguan.2026.tdi-150`

## Exact verification evidence required

1. **NoVA (Normverbrauchsabgabe) legal position**
   - Confirm the per-year rules for 2025–2029 in `country-packs/AT/taxes.yaml`:
     `co2_deduction_gkm`, `divisor`, `min/max_percentage`, `rounding`,
     `malus_threshold_gkm`, `malus_eur_per_gkm`, `fixed_deduction_eur`.
   - Confirm the `bev`/`fcev` exemptions and the VAT/NoVA-exclusive price-base
     rule.
   - Owner-provided document: official BMF NoVA tax-rate/legal-position
     document for the effective dates, with URL, retrieval date, and licence/
     terms status recorded in `country-packs/AT/taxes.yaml` sources.
   - Existing source pointer: `at-bmf-nova`, BMF NoVA tax rate, legal position
     from 1 July 2025, in `country-packs/AT/taxes.yaml` and
     `country-packs/AT/sources.yaml`.

2. **Motorbezogene Versicherungssteuer**
   - Confirm BEV M1 power/weight tiers effective `2025-04-01`, and ICE/PHEV
     annual rules for 2024–2029 (deductions, minima, `rate_eur`) in
     `country-packs/AT/taxes.yaml`.
   - Owner-provided document: official BMF rate table with URL, retrieval date,
     and licence/terms status.
   - Existing source pointer: `at-bmf-motorbez`, BMF motorbezogene
     Versicherungssteuer tax rate, in `country-packs/AT/taxes.yaml` and
     `country-packs/AT/sources.yaml`.

3. **§57a inspection interval and cost proxy**

   > **OWNER-DECISION AMENDMENT 2026-12-04.** The owner decided in chat on
   > 2026-12-04 that this condition accepts the tagged research range of PR #261
   > instead of the ÖAMTC/ARBÖ evidence originally listed below. The amendment
   > is recorded here by Claude at the owner's instruction; the original text is
   > kept below as superseded. It changes no pack file, status, guard or test.
   - Confirm `intervals_years: [3, 2, 1, 1, 1]` and `grace_period_months: 4` in
     `country-packs/AT/inspections.yaml` against the retained KFG § 57a text
     (`docs/evidence/at-tax-pack/owner-supplied/CA-ATTAX-B/KFG-1967-P57a.txt`,
     source `at-kfg-57a`).
   - Accept the inspection price as an **unverified research range**, class
     `UNSOURCED_DEFAULT`, with no source URL: `average_cost_min_eur: 60.30`,
     `average_cost_eur: 94.00` (the value the engine uses),
     `average_cost_max_eur: 157.32` (PR #261; Gemini research note,
     nexus FareGraph/nexus#123, payload sha256
     `409cf365f3edca2b3d6b353f1724846165be4f35c51e551a4658e4f550e43e75`,
     Vienna 2026 sample). The range must stay tagged `UNSOURCED_DEFAULT` and must
     not be labelled verified or market price.
   - **OWNER-DECISION AMENDMENT 2026-12-04 (second amendment):**
     `reinspection_cost_eur: 15.00` is accepted by the owner as
     `UNSOURCED_DEFAULT` in **both AT and DE**, in the same way as the
     inspection range above. It stays tagged `UNSOURCED_DEFAULT` in
     `country-packs/AT/inspections.yaml` and
     `country-packs/DE/inspections.yaml`, must never be labelled verified or
     market price, and no further owner confirmation is pending. A guard test
     (`tests/test_reinspection_cost_default_guard.py`) fails if either file
     loses the `UNSOURCED_DEFAULT` tag or changes the `15.00` value.
     ~~Superseded: "Not covered by this amendment: `reinspection_cost_eur:
     15.00` (also `UNSOURCED_DEFAULT`). The owner has not said whether it is
     accepted the same way; it stays an open owner confirmation."~~
   - ~~Superseded: `average_cost_eur: 35.00`; owner-provided official
     ÖAMTC/ARBÖ §57a information with URL, retrieval date and licence/terms
     status; source pointers `at-oeamtc-57a`, `at-arboe-57a`.~~ (Those pointers
     were dropped from the pack in #261.) `reinspection_cost_eur: 15.00` is
     **superseded by the 2026-12-04 owner decision above** and no longer an
     open confirmation.

4. **Defaults and assumptions**
   - Confirm in `country-packs/AT/defaults.yaml`: horizon 5 years, 15,000 km/y,
     tyre interval 30,000 km / €800, BEV/ICE maintenance €150/€450, BEV/ICE
     insurance proxies €900/€1100, electricity €0.35/kWh, petrol €1.65/L,
     diesel €1.55/L.
   - Owner-provided document or written approval for each assumption source,
     including E-Control electricity-tariff evidence (`at-econtrol` in
     `country-packs/AT/sources.yaml`), with retrieval date and licence/terms
     status.

5. **Calculation evidence binding**
   - Confirm the two accepted catalog records remain unchanged:
     `catalog/variants/tesla.model-3.highland.rwd-60.json` and
     `catalog/variants/vw.tiguan.2026.tdi-150.json`, including their provenance
     sources and freshness indicators in `reports/catalog-quality.json`.

## Consequences of verification

- The owner changes `country-packs/AT/manifest.yaml` and
  `country-packs/AT/taxes.yaml` from `draft` to `verified` only after the above
  evidence is satisfied. This decision package does **not** make that change.
- With a verified pack, the controlled regeneration path is
  `scripts/publish_tco.py`, which currently stops at
  `assert_tax_pack_publishable(taxes)`. Regeneration produces a fresh envelope
  from current `tco_engine.publication_metadata` (including
  `country_pack_status`) and keeps the same two accepted results.
- Publication remains draft-PR-only under the controlled publication proposals
  in `scripts/tco_publication.py`; there is no automatic merge and no direct
  push to `main`.
- Verification does **not** promote any vehicle candidate, add new TCO results,
  change Golf/Tiguan candidate status, weaken the draft-pack guard, alter
  freshness limits, or make any candidate TCO-ready.

## Explicit non-action statement

This package is evidence preparation only. No retrieval, provider call, paid
call, credential access, approved-host change, validator change, guard change,
catalog write, or candidate promotion was performed or authorized here.
