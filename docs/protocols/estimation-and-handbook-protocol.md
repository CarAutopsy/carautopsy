# Estimation, Badges & Website Handbook Protocol

- **Status:** Draft
- **Scope:** Inventory display/preview figures, UI badges & tooltips, and the website Handbook / Help section.

---

## 1. Core Principle: `VERIFIED` vs. `ESTIMATED`

CarAutopsy never mixes unverified estimates with statutory/TCO-ready data.
When an official OEM, ADAC, ÖAMTC, or Eurotax figure is unavailable, a best-effort estimate may be recorded **strictly for display/list completeness** under the following rules:

- `value_status`: `"VERIFIED"` | `"ESTIMATED"`
- `estimation_tier`: `"E1_CROSS_MARKET"` | `"E2_TRIM_INTERPOLATION"` | `"E3_PRESS_OR_DEALER"`
- `estimation_basis`: concise human-readable explanation (e.g., `"Derived from DE list price €40,995; official AT price not published"`)
- **Hard Gate:** `ESTIMATED` values **never** promote a vehicle to `TCO_READY_AT_AND_DE` and **never** pass the statutory TCO publication firewall.

---

## 2. Estimation Hierarchy

1. **`E1_CROSS_MARKET` (Strongest):** Identical trim in a neighbouring EU market (e.g., DE → AT adjusted for 19% vs. 20% VAT).
2. **`E2_TRIM_INTERPOLATION`:** Nearest sibling trim (same battery/drivetrain) or prior model-year list price.
3. **`E3_PRESS_OR_DEALER` (Weakest):** Reputable press test figure or dealer listing (e.g., AutoScout24 / AutoUncle).

---

## 3. UI Badges & Tooltips

Every `ESTIMATED` figure in the UI must display:
- **Badge:** `~ Est.` (amber/slate pill) next to the value.
- **Tooltip:** Displays `estimation_tier` + `estimation_basis` on hover/focus.
- **Warning:** Clear note that estimated figures are excluded from statutory tax/TCO guarantees.

---

## 4. Website Handbook / Help Section

The website Handbook (`/help` or `/handbook`) must include:
1. **About CarAutopsy:** Project mission, evidence-first methodology, and AT/DE statutory focus.
2. **Calculations & Methodology:** How TCO, Austrian KFG Eigengewicht (`EU curb weight - 75 kg`), WLTP consumption, and national tax rules are computed.
3. **Badges & Warnings Guide:** Visual legend for `VERIFIED`, `~ Est.` (`E1`/`E2`/`E3`), `DE-only`, and `BLOCKED` statuses.
4. **Help & Instructions:** How to read vehicle rows, compare trims, and interpret missing-field indicators.
5. **Terms & Conditions:** Legal disclaimers, data-provenance limits, and non-advisory notice.
