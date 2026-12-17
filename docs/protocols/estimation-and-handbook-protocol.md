# Estimation, Badges & Website Handbook Protocol

- **Status:** Draft (Hardened v2)
- **Issue:** [#536](https://github.com/CarAutopsy/carautopsy/issues/536)
- **Scope:** Inventory display/preview figures, statutory firewall, UI badges & tooltips, and the website Handbook (`/handbook` / `/help`).

---

## 1. Core Principle: Two-Track Truth (`VERIFIED` vs. `ESTIMATED`)

CarAutopsy never mixes unverified estimates with statutory/TCO-ready data.
When an official OEM, ADAC, ÖAMTC, or Eurotax figure is unavailable, a best-effort estimate may be recorded **strictly for display/list completeness** under the following schema:

- `value_status`: `"VERIFIED"` | `"ESTIMATED"`
- `estimation_tier`: `"E1_CROSS_MARKET"` | `"E2_TRIM_INTERPOLATION"` | `"E3_PRESS_OR_DEALER"`
- `estimation_basis`: concise human-readable explanation (e.g., `"Derived from DE list price €40,995; official AT price not published"`)
- `estimated_at`: ISO-8601 timestamp (`E3_PRESS_OR_DEALER` entries are flagged stale after **90 days** for re-audit)
- `estimation_model_version`: rule/version string (e.g., `"e1-vat-v1"`)

### Statutory Firewall & Taint Rules
- **Hard Gate:** `ESTIMATED` values **never** promote a vehicle to `TCO_READY_AT_AND_DE` and **never** pass the statutory TCO publication firewall.
- **Atomic Auto-Eviction:** When a `VERIFIED` observation is ingested for `(config_id, field)`, the ingest script must atomically delete `value_status: "ESTIMATED"`, `estimation_tier`, `estimation_basis`, `estimated_at`, and `estimation_model_version` in the same transaction.
- **Negative-Test Suite (`validate_tco_readiness.py`):**
  1. Assert that a row with even one `ESTIMATED` statutory field (`at_eur_price`, `de_eur_price`, `at_own_weight_kg`, `electric_continuous_power_kw`, `consumption_kwh_100km`) is **never** classified as `TCO_READY_AT_AND_DE`.
  2. Assert that `tax_pack` / statutory export endpoints hard-refuse or strip `ESTIMATED` rows unless an explicit `include_estimated=true` preview flag is passed.
- **Taint Propagation:** If the UI renders a preview TCO calculation using any `ESTIMATED` input, the entire TCO output object must inherit `tco_status: "ESTIMATED"` and list the exact tainted input fields (never show an unbadged Austrian *Sachbezug*, *Luxustangente*, or *motorbezogene Versicherungssteuer* number).

---

## 2. Estimation Hierarchy & Math

1. **`E1_CROSS_MARKET` (Strongest):** Identical trim in a neighbouring EU market:
   - AT from DE: `DE_gross × (1.20 / 1.19)` rounded to the nearest `€10`, with an explicit `±3%` confidence note in the tooltip (accounts for market-specific destination fees and trim bundling).
2. **`E2_TRIM_INTERPOLATION`:** Nearest sibling trim (same battery/drivetrain) or prior model-year list price.
3. **`E3_PRESS_OR_DEALER` (Weakest):** Reputable press test figure or live dealer listing (e.g., AutoScout24 / AutoUncle).
   - **Forbidden on statutory tax inputs:** `E3` may be used for display prices (`at_eur_price`, `de_eur_price`) and WLTP consumption, but **never** for `electric_continuous_power_kw` (30-min *Nennleistung*) or `at_own_weight_kg` (*Eigengewicht*), which must remain `null` until verified from CoC/OEM/ADAC data.

*Canonical examples:* `dongfeng.box.e3-42-3-kwh-premium-edition.bev`, `forthing.5er.eu-2026.5-bev-200-kw-75-kwh-lfp.fwd.my2026.bev`.

---

## 3. UI Badges, Sorting & Accessibility

- **Color + Text Redundancy:** Every `ESTIMATED` figure displays a `~ Est.` prefix pill (amber/slate) so color-blind users and CSV/PDF exports preserve the distinction.
- **Tap- & Keyboard-Accessible Popover:** Render `~ Est.` as a focusable `<button>` with `aria-describedby` that opens a popover on click/tap as well as hover, showing `estimation_tier`, `estimation_basis`, `±3%` confidence (if `E1`), and a direct link (`Learn more → /handbook#badges`).
- **"Verified Only" Toggle:** Every comparison table must provide a one-click **Verified Only** filter (and secondary sort option so `E3` dealer estimates do not silently beat verified list prices in "Cheapest first" rankings).

---

## 4. Website Handbook (`/handbook` / `/help`)

The website Handbook must include:
1. **About CarAutopsy:** Project mission, evidence-first methodology, and AT/DE statutory focus.
2. **Calculations & Methodology:** Worked AT vs. DE statutory example (e.g., `EU curb weight - 75 kg = KFG Eigengewicht` and 30-min *Nennleistung* vs. peak kW) explaining why unverified numbers are refused.
3. **Badges & Warnings Guide:** Visual legend for `VERIFIED`, `~ Est.` (`E1`/`E2`/`E3`), `DE-only`, and `BLOCKED`.
4. **Data Freshness & Changelog:** Current dataset version (e.g., `v24`), last sync date, and re-audit cadence.
5. **Export & API Contract:** Explicit note that CSV/JSON exports include a `value_status` column (`VERIFIED` vs. `ESTIMATED`).
6. **Report an Official Price List:** Link (GitHub issue template or email) for dealers, OEMs, or users to submit primary PDFs to upgrade `ESTIMATED` rows to `VERIFIED`.
7. **Terms & Conditions:** Legal disclaimers, data-provenance limits, and non-advisory notice.
