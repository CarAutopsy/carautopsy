# Estimation, Badges & Website Handbook Protocol (v3)

- **Status:** Draft (v3 — Ready for Final Review)
- **Tracking Issue:** [#536](https://github.com/CarAutopsy/carautopsy/issues/536) *(keep `#536` open for implementation PRs)*
- **Scope:** Display/preview estimates, statutory firewall, immutable history & provenance, UI badges & accessibility, and the website Handbook (`/handbook` / `/help`).

---

## 1. Core Principle: Two-Track Truth (`VERIFIED` vs. `ESTIMATED`)

CarAutopsy never mixes unverified estimates with statutory/TCO-ready data.
Estimates live in a **separate logical layer** referencing existing canonical `config_id`s—never creating duplicate identities, overwriting evidence, increasing verified coverage, or clearing ROSETTA/research gaps.

### Per-Field Estimate Schema
Every `ESTIMATED` field stores:
- `estimate_id`, `config_id`, `field`
- `value_status`: `"ESTIMATED"`
- `estimation_tier`: `"E1_CROSS_MARKET"` | `"E2_TRIM_INTERPOLATION"` | `"E3_PRESS_OR_DEALER"`
- `estimation_basis`: concise human-readable explanation
- `estimation_model_version`: rule/version string (e.g., `"e1-vat-v1"`)
- `target_market`, `source_market`
- `source_observation_ids`, `source_effective_date`, `evidence_ref`
- `estimated_at` (ISO-8601; re-running jobs **never** refreshes `estimated_at`), `expires_at`
- `superseding_observation_id` (nullable)
- `calibration_sample_size` (nullable), `lower_bound` (nullable), `upper_bound` (nullable)

### Statutory Firewall & Unconditional Rejection
- **Hard Gate:** `ESTIMATED` values **never** promote a vehicle to `TCO_READY_AT_AND_DE` and **never** pass the statutory TCO publication firewall.
- **Unconditional Rejection:** Tax packs, statutory calculations, verified TCO, and official financial exports require all required inputs for the target market (both statutory tax inputs and non-tax ownership inputs such as purchase price) to be `VERIFIED`, and **unconditionally reject** missing or `ESTIMATED` inputs regardless of any query/CLI flag (tested for `true`, `false`, and omitted). An estimated purchase price prevents verified ownership TCO even when every statutory tax input is verified.
- **Preview Isolation & Taint Propagation:** Preview/discovery calculations are a separate non-statutory surface. Any preview using an `ESTIMATED` input must inherit `tco_status: "ESTIMATED"` and list `tainted_fields: [...]`. If required verified tax inputs (e.g., `at_own_weight_kg`, `electric_continuous_power_kw`) are missing, the tax component is shown as `UNAVAILABLE` and a complete total is withheld.
- **Negative-Test Suite (`validate_tco_readiness.py`):** Assert that (1) any row with even one `ESTIMATED` statutory field is never `TCO_READY_AT_AND_DE`, and (2) statutory/tax-pack endpoints unconditionally reject `ESTIMATED` dependencies.

---

## 2. Estimation Hierarchy, Lifecycle & Calibration

1. **`E1_CROSS_MARKET` (VAT-adjusted proxy):** Identical trim in a neighbouring EU market: `DE_gross × (1.20 / 1.19)` rounded to nearest `€10`. Labelled strictly as a **VAT-adjusted proxy**; `lower_bound`, `upper_bound`, and `calibration_sample_size` remain `null` until calibrated on held-out matched AT/DE observations.
2. **`E2_TRIM_INTERPOLATION`:** Nearest sibling trim (**same battery and drivetrain**) or prior model-year list price. Prior-year E2 inputs are tagged visibly historical and never promoted to current list prices.
3. **`E3_PRESS_OR_DEALER`:** Reputable press test figure or live dealer listing. Asking prices are distinguished from list prices, promotions, finance/lease bonuses, subsidies, and demonstrators (excluded from standard price rankings).
   - **Prohibited on Statutory Tax Inputs:** **E1, E2, and E3 are all explicitly prohibited** for `at_own_weight_kg` and `electric_continuous_power_kw` (must remain `null` until verified from CoC/OEM/ADAC). A verified DE observation never clears an AT gap.

### Replacement, Expiry & Calibration Eligibility
- **Atomic Replacement + Immutable History:** On `VERIFIED` ingest matching `(config_id, field, target_market, model_year, effective_period, price_basis)`, the active estimate is atomically moved to an immutable history record marked `status: "SUPERSEDED"` (retaining `superseding_observation_id` and `signed_error_pct`), while the active field is set to `VERIFIED` with active estimation metadata cleared.
- **Expiry & Overlapping Validity:** `E3` estimates expire after **90 days**; `E1`/`E2` estimates invalidate immediately when their underlying source observations change or are superseded. Overlapping or unknown validity periods are resolved by exact match on `(config_id, field, target_market, model_year, effective_period, price_basis)`; an unknown (`null`) `effective_period` never silently matches a dated period, and ambiguous overlaps are rejected rather than guessed.
- **Calibration Eligibility:** Only `SUPERSEDED` estimates with matching trim, equipment, model year, dates, and fee basis are eligible for held-out calibration (median/p90 absolute percentage error and signed bias).

---

## 3. Mixed AT/DE Worked Example *(Illustrative)*

> *Note: The figures below are illustrative to trace system behaviour, not verified ADAC evidence.*

- **Catalogue (`forthing.5er.eu-2026.5-bev-200-kw-75-kwh-lfp.fwd.my2026.bev`):** `de_eur_price: 40995` (`VERIFIED`), `consumption_kwh_100km: 17.2` (`VERIFIED`), `at_eur_price: 41340` (`ESTIMATED`, `E1_CROSS_MARKET` VAT-adjusted proxy), `electric_continuous_power_kw: null`.
- **Readiness:** `TCO_READY_DE=true`, `TCO_READY_AT=false`, `TCO_READY_AT_AND_DE=false`.
- **Preview:** AT preview returns `tco_status: "ESTIMATED"`, `tainted_fields: ["at_eur_price"]`, and `motorbezogene_versicherungssteuer: "UNAVAILABLE"`.
- **Export:** Statutory/tax-pack export unconditionally refuses AT; CSV discovery export outputs `de_eur_price=40995, de_eur_price_status=VERIFIED, at_eur_price=41340, at_eur_price_status=ESTIMATED`; PDFs preserve `~ Est.` inline labels.

---

## 4. UI, Accessibility, Metrics & Handbook (`/handbook`)

- **Rankings & Filters:** Default financial rankings to **Verified Only**; offer **Include Estimates** for discovery; isolate customer-entered **My Price** as scenario-only `USER_PROVIDED` provenance.
- **Badges & A11y:** Render `~ Est.` (color + text redundancy) as a focusable `<button>` with `aria-describedby` opening a popover on click/tap/hover (Escape-dismissible, focus-returning, with `Learn more → /handbook#badges`).
- **4 Ledger Metrics (explicit denominators by market and date):** Verified coverage, Estimated-only coverage, Combined display coverage, and Strict vehicle TCO readiness.
- **Website Handbook (`/handbook`):** About CarAutopsy, Worked AT/DE statutory examples (including when `EU curb weight - 75 kg` applies), Badges & Warnings legend, Calibration performance, Data Freshness & Changelog, CSV/JSON `value_status` export contract, Correction/Source Submission link, Privacy, and Terms & Conditions.
