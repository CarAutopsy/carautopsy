# OPERATION ROSETTA R-INT-017 — Reconciled Gap-Fill Audit & Field-Level Delta

> **Audit Notice:** Previous PR #330 audit receipts against `24098d1` and `bc8acc1` are **STALE / SUPERSEDED** by this OPERATION FIREWALL exact-head reconciliation.
> **Readiness Semantics:** Statutory input readiness (`59 -> 75` PUBLIC_ONLY configs) measures statutory operating/tax input availability only — it is **NOT** complete financial ownership TCO readiness.

- **Enrichments**: `20` target patches (`6` DE GVW + `15` DE UVP + `2` AT UVP; `25` spec hygiene fills).
- **New records**: `6` Ford Explorer EV DE MY2027.75 ladder records (DE20261120, gueltig ab 20.11.2026).
- **Machine-readable field delta**: `data/inventory/rosetta_r_int_017_field_delta.json` (`6` DE GVW + `15` DE UVP + `2` AT UVP = `23` individual observations).
- **Hard boundaries**: Fiat 600e AT GVW NULL; Ford DE GVW/consumption NULL (no averaging, C8 no cross-edition binding); EV6 Dauerleistung NULL (42 kW secondary excluded); Skoda battery/30-min NULL (JS-gated); Hyundai Kona DE ladder staged (AT-trim mismatch); R-INT-016 AT P1 boundary unchanged; zero -75 kg subtraction; zero promo/bonus UVP.

## Individual DE GVW Promotions (6 / 6)

| # | Config ID | Model Year | GVW (kg) | Document Edition |
|---:|---|---:|---:|---|
| 1 | `kia.ev3.58-3-kwh-air.bev` | None | 2270 | Kia EV3 DE Preisliste Stand 01.10.2026 |
| 2 | `kia.ev3.58-3-kwh-earth.bev` | None | 2270 | Kia EV3 DE Preisliste Stand 01.10.2026 |
| 3 | `kia.ev3.81-4-kwh-air.bev` | None | 2355 | Kia EV3 DE Preisliste Stand 01.10.2026 |
| 4 | `kia.ev6.cv-pe-2025-2026.gt-84-0-kwh-awd-448-kw.crossover-suv.my2026.bev` | 2026 | 2660 | Kia EV6 GT DE Preisliste Stand 08.06.2026 |
| 5 | `mg.im5.100-kwh-premium.rwd.bev` | None | 2640 | MG IM5 DE Preise/Ausstattung Stand Juli 2026 |
| 6 | `mg.im5.100-kwh-premium-awd.bev` | None | 2730 | MG IM5 DE Preise/Ausstattung Stand Juli 2026 |

## Individual DE UVP Promotions (15 / 15)

| # | Config ID | Model Year | DE UVP (EUR) | Price Basis | Document Edition |
|---:|---|---:|---:|---|---|
| 1 | `kia.ev3.58-3-kwh-air.bev` | None | 36,190 | `oem_list_price_brutto_eur` | Kia EV3 DE Preisliste Stand 01.10.2026 |
| 2 | `kia.ev3.58-3-kwh-earth.bev` | None | 38,490 | `oem_list_price_brutto_eur` | Kia EV3 DE Preisliste Stand 01.10.2026 |
| 3 | `kia.ev3.81-4-kwh-air.bev` | None | 41,590 | `oem_list_price_brutto_eur` | Kia EV3 DE Preisliste Stand 01.10.2026 |
| 4 | `skoda.enyaq.85-suv.bev` | None | 50,990 | `oem_list_price_brutto_eur` | Skoda Enyaq DE Preisliste Stand 15.10.2026 |
| 5 | `skoda.enyaq.85-selection-suv.bev` | None | 50,990 | `oem_list_price_brutto_eur` | Skoda Enyaq DE Preisliste Stand 15.10.2026 |
| 6 | `skoda.enyaq.85x-suv.bev` | None | 53,790 | `oem_list_price_brutto_eur` | Skoda Enyaq DE Preisliste Stand 15.10.2026 |
| 7 | `skoda.enyaq.85x-selection-suv.bev` | None | 53,790 | `oem_list_price_brutto_eur` | Skoda Enyaq DE Preisliste Stand 15.10.2026 |
| 8 | `skoda.enyaq.coup-85.bev` | None | 53,690 | `oem_list_price_brutto_eur` | Skoda Enyaq DE Preisliste Stand 15.10.2026 |
| 9 | `skoda.enyaq.85x-sportline.bev` | None | 57,270 | `oem_list_price_brutto_eur` | Skoda Enyaq DE Preisliste Stand 15.10.2026 |
| 10 | `skoda.elroq.85.bev` | None | 46,890 | `oem_list_price_brutto_eur` | Skoda Elroq DE Preisliste Stand 15.10.2026 |
| 11 | `skoda.elroq.85x.bev` | None | 49,190 | `oem_list_price_brutto_eur` | Skoda Elroq DE Preisliste Stand 15.10.2026 |
| 12 | `citroen.c5-aircross.elektro-210-standard-range.bev` | None | 42,590 | `oem_list_price_brutto_eur` | Citroen e-C5 Aircross DE Preisliste Stand 06.10.2026 V2 |
| 13 | `citroen.c5-aircross.elektro-230-long-range.bev` | None | 49,690 | `oem_list_price_brutto_eur` | Citroen e-C5 Aircross DE Preisliste Stand 06.10.2026 V2 |
| 14 | `bmw.ix1.u11.edrive20.bev` | None | 49,400 | `oem_list_price_brutto_eur` | BMW X1/iX1 DE Preisliste November 2026 (Ausgabe 1, 30.09.2026) |
| 15 | `bmw.ix1.u11.xdrive30.bev` | None | 56,600 | `oem_list_price_brutto_eur` | BMW X1/iX1 DE Preisliste November 2026 (Ausgabe 1, 30.09.2026) |

## Individual AT UVP Promotions (2 / 2)

| # | Config ID | Model Year | AT UVP (EUR) | Price Basis | Document Edition |
|---:|---|---:|---:|---|---|
| 1 | `fiat.600e.600-elektro-icon.bev` | None | 34,900 | `oem_list_price_brutto_eur` | Fiat AT Preisliste 2026-12-01 |
| 2 | `fiat.600e.600-elektro-pop.bev` | None | 33,400 | `oem_list_price_brutto_eur` | Fiat AT Preisliste 2026-12-01 |

## Staged / blocked fetches (exact URLs)

- **R17-FIAT-AT-GVW** (FIELD_HELD_NULL): Fiat AT Preisliste 2026-12-01 (fetched cleanly) publishes only Masse des Fahrzeugs minimal 1,520 kg and battery 54/51 kWh; no zulaessiges Gesamtgewicht. AT GVW stays NULL; zero -75 kg subtraction; secondary KBA/CH rows excluded. Index page direct urllib/curl returned 403 (bot protection); fetched via web_fetch.
  - source_url: https://www.fiat.at/content/dam/fiat2023/at/pricelist/600/dec-26/Preisliste_Fiat_600_2026-12-01.pdf
  - missing_reason: official_preisliste_omits_gvw
- **R17-FORD-DE-GVW-WLTP** (FIELD_HELD_NULL): DE20261120FordExplorer (MY2027.75) has no weight table; WLTP only as ranges (e.g. 16.4-15.5). Canonical GVW/consumption stay NULL (zero averaging). C8: AT20250901 52/77/79 kWh and MY27.25 configs NOT cross-bound to the DE MY2027.75 58/79/77 kWh ladder. Direct curl timed out; fetched via web_fetch.
  - source_url: https://www.ford.de/content/dam/guxeu/de/documents/price-list/cars/explorer/Preisliste_des_Explorer_Bestellnummer_DE20261120.pdf
  - missing_reason: de_preisliste_omits_gvw_and_single_wltp
- **R17-KIA-EV3-HTML-JS** (JS_GATED_FETCH): Kia EV3 DE technische-daten HTML tables (Abmessungen/Ausstattungslinien/Motordaten) are JS-gated; static HTML only shows Ab 36,190 EUR (Air) and EV3 GT Ab 53,990 EUR. Resolved via official Kia-Germany-EV3-Preisliste.pdf (Stand 01.10.2026). EV3 GT 215 kW AWD not in the EV3 Preisliste and has no PUBLIC_ONLY config -> staged only. Kia-Germany-EV3_Pricelist.pdf URL pattern returned 404.
  - source_url: https://www.kia.com/de/modelle/ev3/technische-daten/
  - missing_reason: js_gated_tables
- **R17-KIA-EV6-30MIN** (FIELD_HELD_NULL): Kia EV6 (Stand 08.06.2026) and EV6 GT (Stand 08.06.2026) DE Preislisten publish only Leistung max (125/168/239/448 kW), no Dauerleistung/30-min value. electric_continuous_power_kw stays NULL; NEXUS-329 42 kW secondary candidate remains excluded. GVW table covers 63 RWD 2405 / 84 RWD 2495 / 84 AWD 2600 (corroborates R-INT-016); GT GVW 2660 from the separate GT PDF.
  - source_url: https://www.kia.com/content/dam/kwcms/kme/de/de/assets/contents/utility/Preisliste/Kia-Germany-EV6_Pricelist.pdf
  - missing_reason: official_preisliste_omits_dauerleistung
- **R17-SKODA-BATTERY-JS** (JS_GATED_FETCH): Skoda DE Preislisten (Stand 15.10.2026) carry no battery netto/30-min/weight tables; https://www.skoda-auto.de/modelle/enyaq/enyaq/enyaq-technische-details, https://www.skoda-auto.de/modelle/elroq/elroq/elroq-technische-details and https://kontaktcenter.skoda-auto.de/kataloge/enyaq/ are JS-gated shells. battery_usable_kwh / electric_continuous_power_kw stay NULL for the listed configs (Elroq 85 already has 77 kWh usable from prior verified packets).
  - source_url: https://www.skoda-auto.de/modelle/enyaq/enyaq/enyaq-technische-details
  - missing_reason: js_gated_technical_data
- **R17-HYUNDAI-KONA-TRIM-MISMATCH** (TRIM_MISMATCH_HELD): Hyundai KONA Elektro DE Preisliste fetched cleanly (hyundai.de TLS leaf-cert failure; hyundai.com serves the PDF): 49 kWh 99 kW Select 38,340 / Trend 40,840; 65 kWh 150 kW Select 41,340 / Trend 43,840 / N Line 45,340 / Prime 47,440 / N Line X 48,940. Existing PUBLIC_ONLY Kona configs are AT-lineup trims (48.6/64.8 kWh Smart Line/Go/Prestige Line) -> no exact-tier DE binding; ladder staged only.
  - source_url: https://www.hyundai.com/de/de/preislisten/kona-elektro.html
  - missing_reason: de_lineup_does_not_exact_match_at_trim_configs
- **R17-SKODA-EXTRA-TRIMS** (EXTRA_TRIMS_STAGED): Skoda DE ladders staged beyond promoted targets: Enyaq 60 Essence 43,490 / Selection 46,290 / Sportline 49,770; Enyaq 85 Sportline 54,470; Enyaq RS 59,440; Coupe 60 Selection 48,990 / Sportline 52,470; Coupe 85 Sportline 57,170; Coupe 85x Selection 56,490 / Sportline 59,970; Coupe RS 62,140; Elroq 60 Essence 37,890 / Selection 42,390 / Sportline 45,940; Elroq 85 Sportline 50,440; Elroq 85x Sportline 52,740; Elroq RS 55,240 (all Stand 15.10.2026).
  - source_url: https://www.skoda-auto.de/_doc/c1847f69-4c0d-45a2-a000-138dbf591d38
  - missing_reason: no_public_only_config_target
- **R17-AT-BOUNDARY-CARRYFORWARD** (AT_EIGENGEWICHT_AND_GVW_HELD): R-INT-016 Priority 1 AT boundary unchanged: ID.3 Neo Trend / Model 3 Standard RWD / Enyaq 85 AT Eigengewicht and Model Y Juniper LR/Standard RWD AT GVW remain NULL pending CoC/Typenschein/ZB1. Zero -75 kg subtraction; zero secondary substitution.
  - missing_reason: statutory_document_not_public
- **R17-BMW-MODEL-PAGES-404** (FETCH_NOTE): bmw.de model pages (neufahrzeuge/ix1.html, neufahrzeuge/x1.html, neufahrzeuge/bmw-ix1.html) returned 404; R-INT-016 JS-gate hold resolved via the official BMW X1/iX1 Preisliste PDF (November 2026). UVP + 30-min power + battery net promoted.
  - source_url: https://www.bmw.de/content/dam/bmw/marketDE/bmw_de/new-vehicles/pricelists/preisliste-bmwx1-003.pdf.coredownload.inline.pdf
  - missing_reason: resolved_via_official_preisliste_pdf
