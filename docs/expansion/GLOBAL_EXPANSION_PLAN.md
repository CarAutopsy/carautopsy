# Global expansion: plan and technical design

Issue: #387. Status: plan only, no code yet. Owner request of 2026-12-14: "expand to other regions and build location-based features like in USA, Canada, Philippines".

## 1. Starting point (read from the code on 2026-12-14)

| Layer | Today | Market-ready? |
|---|---|---|
| Engine | `engine/countries/base.py` `CountryAdapter`; packs in `country-packs/<CODE>/` (taxes, defaults, inspections, golden vectors); registry `_ADAPTERS` | **Yes**, per country. No sub-national level. |
| Packs | AT, DE live; CH draft (#382) | Pattern proven |
| Inventory | `data/inventory/carautopsy.db`, prices per market (`markets.<CODE>`), sources with date, confidence and needs_research | **Yes**, data only |
| Gateway | `scripts/shadow_gateway.py` hard-codes `("AT", "DE")` in `view()` and `estimate()`; the dedup score reads only the AT price | **No** |
| Web app | `apps/web`: market choice AT/DE, EUR, metric units | **No** |
| Vehicle data | EEA (EU WLTP, masses) | EU only |

## 2. Target architecture

### 2.1 Market registry (phase 1)
- One source of truth: `country-packs/markets.json` lists code, name, currency, unit system, locale, status (`live` / `draft` / `planned`) and whether the market has regions.
- The gateway, the exporter and the web app read the registry instead of `("AT", "DE")`. An unknown market is refused with the registry's list.
- Acceptance: AT/DE golden vectors, `shadow_verify` (FIRST-03 = 30,464.04) and the 34 journeys are unchanged.

### 2.2 Money and units
- Amounts stay in **minor units of the market currency** (cents), as the engine already does. No FX conversion inside a calculation; a cross-market comparison converts only for display, with the rate and date shown.
- Unit systems `metric` and `us_customary`. Store canonical metric (km, kg, kWh/100 km). Convert only at the edge, and show the official figure in its own units (EPA MPGe, NRCan Le/100 km), so no rounding drift enters a tax base.

### 2.3 Regions (sub-national)
- `CountryAdapter` gains an optional `region` (ISO 3166-2, e.g. `US-CA`, `CA-ON`, `PH-00`). A pack may hold `regions/<CODE>.yaml` that overrides or adds fees (registration, EV road fee, sales tax, provincial rebate).
- Resolution order: national rule → region rule → local (city/county) rule, each with source and date. A missing region rule is shown as "not covered", never as 0.

### 2.4 Location features
- User location → market + region (selected or derived from postal code; no tracking, no storage without consent).
- Per location: taxes and fees (2.3), electricity and fuel prices (ties in with #281), charging tariffs, insurance-class hints where public.

## 3. Market notes

| Market | Vehicle data | Price basis | Tax model | Data risk |
|---|---|---|---|---|
| Rest of EU (FR, IT, NL, BE, ES, PL, Nordics) | EEA (already loaded) | gross list incl. VAT | national (FR malus/bonus, NL BPM/MRB, BE regional TC) | low–medium |
| USA | EPA fueleconomy.gov (public domain) | MSRP + destination, before sales tax | federal credit + state sales tax, registration, EV fee; county/city taxes | medium (50 states) |
| Canada | NRCan Fuel Consumption Ratings (Open Government Licence – Canada) | MSRP + freight/PDI, before GST/HST/PST | federal iZEV + provincial rebates and taxes | medium |
| Philippines | thin (LTO/DOE); OEM PH sites | SRP incl. 12 % VAT | excise (EVs exempt under EVIDA, RA 11697), LTO registration, MVUC | **high**, needs research |

Licences of every new bulk source are recorded in `docs/data-sources/SOURCE_PERMISSION_MANIFEST.md` before import.

## 4. Roadmap

| Phase | Scope | Exit criteria |
|---|---|---|
| P0 | This plan, issue #387, agent audit checklist, handover | Owner OK |
| P1 | Market registry, currency/unit seam, gateway and web app market-generic | AT/DE results identical; CH draft selectable as "draft" |
| P2 | Region level in `CountryAdapter` + one draft US state pack (US-CA) | Golden vectors for US-CA; fail-closed on uncovered regions |
| P3 | Rest of EU: tax packs + list prices, one market per PR | Per market: pack draft, 100 priced configs, golden vectors |
| P4 | USA: EPA import, federal + top-5 states (CA, TX, FL, NY, WA) | EPA IDs mapped to the identity crosswalk (#310) |
| P5 | Canada: NRCan import, federal + ON, QC, BC, AB | as P4 |
| P6 | Philippines: owner-approved research, national pack | research vetted like rounds 9/10 |
| P7 | Location features: postal-code lookup, local energy prices (#281) | privacy check, no stored location |

Order rule: each phase lands behind a `draft` market status, so the live AT/DE app never changes until the owner promotes a market.

## 5. Agent routing
- Hard work (data merges, consensus fills, new adapters): OpenCode or Qwen. With the paid quota used up, the free OpenCode model `subq-savant-1.4-free` (owner approved), backup `muse-ember-1.1-free`.
- Research: Gemini and DeepSeek through the owner, with one prompt per market, vetted by Claude.
- Executions, test runs and audits: Kilo and Cline.
- Reviews: independent paid reviewers; the author never reviews its own PR.

## 6. Open owner decisions
1. Order after P1: rest of EU first (recommended, data is already there), or USA first?
2. Which US states and Canadian provinces first (proposal: CA, TX, FL, NY, WA / ON, QC, BC, AB)?
3. Display currency for comparisons across markets: the local currency only, or also EUR?
4. Legal: an Impressum, terms and privacy notice per market before a market goes live (the existing rule: no paid legal review until live).
