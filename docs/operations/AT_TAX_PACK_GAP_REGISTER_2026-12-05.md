# Austrian Tax-Pack Gap Register — items blocking `VERIFIED`

- Date: 2026-12-05
- Pack identifier: `AT@1.2.0-draft` (country-packs/AT/manifest.yaml:3)
- Purpose: register only. This document lists every item that currently stops the Austrian tax pack from being promoted to `VERIFIED`. It changes **no pack value**. [TRACE_EXECUTION]
- Companion JSON: `docs/operations/AT_TAX_PACK_GAP_REGISTER_2026-12-05.json`
- Retained evidence: `docs/evidence/at-tax-pack/retained-2026-12-05/` (SHA-256 and retrieval timestamp per file in `RETRIEVAL_LOG.json`, see §6)
- Retrieval policy honoured: only official public sources (RIS, BMF, E-Control, Statistik Austria) were accessed. No source was invented; values that cannot be closed from an allowed authority remain `UNSOURCED_DEFAULT`/`UNKNOWN` and say so. [CLAIM_FACT]

## 1. E-Control electricity tariffs

| # | Item | Current value | Location | Tag | Official source that would close it | Public? | Effort |
|---|------|---------------|----------|-----|--------------------------------------|---------|--------|
| G-01 | `electricity.default_tariff_eur_kwh` | `0.35` €/kWh | country-packs/AT/defaults.yaml:15 (provenance :29) | `UNSOURCED_DEFAULT` | E-Control (Regulierungsbehörde): Preisportal "Strom- & Gaspreise" (https://www2.e-control.at/preismonitor), Tarifkalkulator (https://www.e-control.at/tarifkalkulator) and the explainer "Was kostet eine Kilowattstunde Strom?" (https://www.e-control.at/konsumenten/strom/strompreis/was-kostet-eine-kwh). Retrieved copies retained (§6, items 4, 5, 8). The retained E-Control page `econtrol-was-kostet-eine-kwh.html` states total household costs of 22–28 ct/kWh for the cheapest provider incl. switching bonuses (line 1214; line 1216 gives 22 ct Vorarlberg / 28 ct Kärnten without switching bonuses), ~36 ct/kWh for a ~2,000-kWh single household in Vienna with the long-established supplier and ~30 ct/kWh at 6,000 kWh with the same supplier (line 1216) — the 0.35 default is plausible against this band but has no recorded observed value. | Yes | **MEDIUM** — define methodology (which household profile / network area the default represents), record the observed value from the retained page, update provenance `observed` + `source_id`, owner sign-off. |

## 2. The `UNSOURCED_DEFAULT` values in `country-packs/AT/defaults.yaml` (8 distinct fields G-02–G-09; G-10 is the provenance row of the G-01 electricity field)

All nine defaults.yaml fields (the 8 below plus the electricity tariff G-01) have `class: UNSOURCED_DEFAULT, source_id: null, observed: null` (defaults.yaml:23–31). They split by closure path: G-02–G-07 have no official public source in the allowed authority set (RIS, BMF, E-Control, Statistik Austria); G-01/G-10 (electricity) and G-08/G-09 (fuel) have a public official source that could close them (E-Control, Statistik Austria) but no observed value is recorded yet. Per the data-rights policy all stay tagged until closed and must never be labelled verified. [CLAIM_FACT]

| # | Field | Current value | Location | Tag | Official source that would close it | Public? | Effort |
|---|-------|---------------|----------|-----|--------------------------------------|---------|--------|
| G-02 | `tyres.replacement_interval_km` | `30000` | country-packs/AT/defaults.yaml:6 (provenance :23) | `UNSOURCED_DEFAULT` | **None in the allowed authority set.** Tyre replacement intervals are not published by RIS, BMF, E-Control or Statistik Austria. Closing options: owner decision to keep as accepted default, or move to `UNKNOWN`. | n/a | LOW (owner decision only) |
| G-03 | `tyres.average_cost_eur` | `800` | country-packs/AT/defaults.yaml:7 (provenance :24) | `UNSOURCED_DEFAULT` | **None in the allowed authority set.** No official AT price statistic covers tyre replacement as a line item. | n/a | LOW (owner decision only) |
| G-04 | `maintenance.bev_annual_eur` | `150` | country-packs/AT/defaults.yaml:9 (provenance :25) | `UNSOURCED_DEFAULT` | **None in the allowed authority set.** Workshop-price statistics are club/market data (ÖAMTC etc.), not one of the four allowed authorities. | n/a | LOW (owner decision only) |
| G-05 | `maintenance.ice_annual_eur` | `450` | country-packs/AT/defaults.yaml:10 (provenance :26) | `UNSOURCED_DEFAULT` | **None in the allowed authority set** (same as G-04). | n/a | LOW (owner decision only) |
| G-06 | `insurance_proxy.bev_annual_eur` | `900` | country-packs/AT/defaults.yaml:12 (provenance :27) | `UNSOURCED_DEFAULT` | **No premium statistic in the allowed set.** BMF publishes the motorbezogene Versicherungssteuer rates (retained copy §6 item 2), which is a component of the premium, not the proxy value itself. | Partial (tax component only) | MEDIUM if the owner accepts a BMF-anchored component decomposition; otherwise LOW (owner decision) |
| G-07 | `insurance_proxy.ice_annual_eur` | `1100` | country-packs/AT/defaults.yaml:13 (provenance :28) | `UNSOURCED_DEFAULT` | Same as G-06. | Partial | as G-06 |
| G-08 | `fuel.petrol_eur_l` | `1.65` | country-packs/AT/defaults.yaml:17 (provenance :30) | `UNSOURCED_DEFAULT` | Statistik Austria: monthly fuel-price data under "Energiepreise, -steuern" (https://www.statistik.at/statistiken/energie-und-umwelt/energie/energiepreise-steuern) and the monthly CPI fuel-price announcements. Retrieved landing-page copy retained (§6 item 7). | Yes | **MEDIUM** — retrieve the current monthly average (Super 95 / Diesel), define the averaging window, record observed value, update provenance, owner sign-off. |
| G-09 | `fuel.diesel_eur_l` | `1.55` | country-packs/AT/defaults.yaml:18 (provenance :31) | `UNSOURCED_DEFAULT` | Same official source as G-08. | Yes | **MEDIUM** (same closure path) |
| G-10 | `electricity.default_tariff_eur_kwh` provenance | `0.35` / no source | country-packs/AT/defaults.yaml:15, :29 | `UNSOURCED_DEFAULT` | See G-01 (E-Control). | Yes | as G-01 |

## 3. § 57a inspection-cost items in `country-packs/AT/inspections.yaml`

| # | Field | Current value | Location | Tag | Official source that would close it | Public? | Effort |
|---|-------|---------------|----------|-----|--------------------------------------|---------|--------|
| G-11 | `defaults.average_cost_eur` | `94.00` | country-packs/AT/inspections.yaml:34 (provenance :55) | `UNSOURCED_DEFAULT` | **None in the allowed authority set.** Inspection fees are charged by ÖAMTC/ARBÖ/workshops; no RIS/BMF/E-Control/Statistik-Austria publication sets them. Owner-accepted as `UNSOURCED_DEFAULT`. | n/a | LOW (owner decision only) |
| G-12 | `defaults.average_cost_min_eur` | `60.30` | country-packs/AT/inspections.yaml:36 (provenance :56) | `UNSOURCED_DEFAULT` | Same as G-11. | n/a | LOW (owner decision only) |
| G-13 | `defaults.average_cost_max_eur` | `157.32` | country-packs/AT/inspections.yaml:38 (provenance :57) | `UNSOURCED_DEFAULT` | Same as G-11. | n/a | LOW (owner decision only) |
| G-14 | `defaults.reinspection_cost_eur` | `15.00` | country-packs/AT/inspections.yaml:42 (provenance :58) | `UNSOURCED_DEFAULT` | **Settled owner decision (2026-12-04): accepted as `UNSOURCED_DEFAULT` in AT and DE** (see AT_TAX_PACK_VERIFICATION_DECISION_2026-11-29.md amendment). No further sourcing action required; item remains tagged. | n/a | CLOSED by owner decision — register entry kept for traceability |

Also settled (do not re-argue): AT § 57a range treated as `UNSOURCED_DEFAULT`; DE floor-once rounding; NoVA M1 under § 6 Abs. 2. The legal text for § 57a itself (statutory intervals, exempt vehicle classes) is already sourced: `at-kfg-57a` (inspections.yaml:46–51, RIS).

## 4. Catalog-readiness gaps (calculation-mode gate)

`python scripts/validate_tco_readiness.py` (run 2026-12-05 on this branch): **all 120 catalog records need input completion** before AT tax calculations can run on them. Aggregated findings:

| # | Gap | Affected records | Blocking field(s) | Official source that would close it | Public? | Effort |
|---|-----|------------------|-------------------|-------------------------------------|---------|--------|
| G-15 | `dimensions.max_permissible_mass_kg` missing/not finite positive | 120 / 120 | dimensions.max_permissible_mass_kg | **Not published by the allowed authorities.** Comes from type-approval/COC/registration documents (owner-supplied). | n/a | HIGH — per-record data entry from owner-supplied documents |
| G-16 | `dimensions.own_weight_kg` missing | 11 | dimensions.own_weight_kg | Same as G-15. | n/a | HIGH (per-record) |
| G-17 | `registration.first_registration_date` missing | 6 | registration.first_registration_date | Same as G-15 (registration certificate part I). | n/a | LOW per record |
| G-18 | `identity.vehicle_class` not a string | 5 | identity.vehicle_class | Same as G-15. | n/a | LOW |
| G-19 | `identity.powertrain` not a string | 3 | identity.powertrain | Same as G-15. | n/a | LOW |
| G-20 | `performance.electric_motor_continuous_power_w` missing | 2 (incl. accepted `tesla.model-3.highland.rwd-60`) | performance.electric_motor_continuous_power_w | Manufacturer/type-approval data; not in allowed authorities. | n/a | LOW per record |
| G-21 | real-world or WLTP consumption missing | 2 | energy.consumption_wh_km.real_world / .wltp_combined | Same as G-20. | n/a | LOW per record |
| G-22 | `performance.combustion_engine_power_w` missing | 1 (`vw.tiguan.2026.tdi-150`) | performance.combustion_engine_power_w | Same as G-20. | n/a | LOW |
| G-23 | No AT/EUR offer with `purchase_price_excl_vat_eur` | 1 (`vw.tiguan.2026.tdi-150`) — blocks the entire Austrian tax computation for this accepted record | offer purchase_price_excl_vat_eur | Market-offer data; not an authority publication. | n/a | LOW per record but **blocks the accepted ICE record** |

Note: the two records with pack status `current` (`tesla.model-3.highland.rwd-60`, `vw.tiguan.2026.tdi-150`) each carry several of the findings above; the VW Tiguan additionally cannot have its Austrian tax calculated at all (G-23).

## 5. Evidence-gaps still `PENDING_OWNER` (from AT_TAX_PACK_EVIDENCE_GAPS_ADDENDUM_2026-11-29.md)

| # | Item | Current state | Location | Tag | Official source that would close it | Public? | Effort |
|---|------|---------------|----------|-----|-------------------------------------|---------|--------|
| G-24 | E22 — ICE motorbezogene Versicherungssteuer rules for 2028–2029 | No ICE rule in the pack for 2028/2029; five-year TCO horizons starting 2026 can reach those years | docs/operations/AT_TAX_PACK_EVIDENCE_GAPS_ADDENDUM_2026-11-29.md:9–59 | `PENDING_OWNER` | BMF motorbezogene Versicherungssteuer rate page (retained copy §6 item 2) documents current rates; the 2028/2029 determination itself is an owner decision (whether the tax applies and at what rate) supported by official evidence. | Yes (current rates) | **HIGH** — owner determination + rule authoring + verification for two years |
| G-25 | E23 — BMF source specificity / full rate-table traceability | `at-bmf-motorbez` source registered with only `https://www.bmf.gv.at/` | docs/operations/AT_TAX_PACK_EVIDENCE_GAPS_ADDENDUM_2026-11-29.md:61–108 | `PENDING_OWNER` | BMF "Motorbezogene Versicherungssteuer — Steuersatz" page: https://www.bmf.gv.at/themen/steuern/kraftfahrzeuge/motorbezogene-versicherungsteuer/steuersatz-motorbezogene-vers.html (retained copy §6 item 2). Point `at-bmf-motorbez` at this specific URL. | Yes | **LOW** — update sources.yaml URL + record retained SHA-256 |

## 6. Retained official-source copies (`docs/evidence/at-tax-pack/retained-2026-12-05/`)

All copies retrieved 2026-12-05 (UTC timestamps and full SHA-256 in `RETRIEVAL_LOG.json`). All are public official sources. [CLAIM_FACT]

**Integrity status.** Six of the eight committed files hash exactly to the recorded SHA-256 and byte count. Two do not, and the mismatch is **not** explained by Windows CRLF conversion (tested [TRACE_EXECUTION]: the committed blobs contain no CR; converting LF to CRLF gives 80,961/153,274 bytes against the recorded 80,949/151,514, and no hash matches). The original retrieved bytes could not be recovered, so the recorded values are marked `NOT_REPRODUCIBLE` and the actual blob values are recorded alongside; the two files are retained as reference copies of the page content only, not as hash-authenticated retrievals:

| File | Recorded SHA-256 / bytes (retrieval log) | Committed blob SHA-256 / bytes | Status |
|------|------------------------------------------|--------------------------------|--------|
| ris-kfg-57a.html | `b36ef6f75720b0fb42ec2903f81607568d6aba9a3988e779158aa33415c3a93d` / 80949 | `608594b4a28bb23188a8f0438c5169dc1133a561efab36efb367dab682f6ae2d` / 80212 | `NOT_REPRODUCIBLE` |
| statistik-energiepreise.html | `848b2c4f3ced679a52110eed3e392f569170481308e709cddbc5ef944eaa86bf` / 151514 | `1398a7fecd5d724d7b258b06805c7991587a26bf6832f6520d518202b626b8bc` / 151504 | `NOT_REPRODUCIBLE` |

Closing G-08/G-09 or the RIS § 57a reading must re-retrieve these two pages and re-hash before relying on them.

| File | Authority | URL | SHA-256 (first 16) |
|------|-----------|-----|--------------------|
| econtrol-tarifkalkulator.html | E-Control | https://www.e-control.at/tarifkalkulator | `be97fbe59c5957c9` |
| bmf-motorbezogene-versicherungsteuer.html | BMF | https://www.bmf.gv.at/themen/steuern/kraftfahrzeuge/motorbezogene-versicherungsteuer/steuersatz-motorbezogene-vers.html | `47d681e023ee127f` |
| ris-kfg-57a.html | RIS | https://www.ris.bka.gv.at/NormDokument.wxe?Abfrage=Bundesnormen&Gesetzesnummer=10011384&Paragraf=57a | `b36ef6f75720b0fb` (recorded; NOT_REPRODUCIBLE, see below) |
| econtrol-strom-gas-preise.html | E-Control | https://www.e-control.at/konsumenten/strom-gas-preise | `4d0e504b0203db2e` |
| econtrol-preismonitor.html | E-Control | https://www2.e-control.at/preismonitor | `de2efa6293d54402` |
| bmf-nova-steuersatz.html | BMF | https://www.bmf.gv.at/themen/steuern/kraftfahrzeuge/normverbrauchsabgabe-uebersicht/nova-steuersatz.html | `5781b66f177e8bfd` |
| statistik-energiepreise.html | Statistik Austria | https://www.statistik.at/statistiken/energie-und-umwelt/energie/energiepreise-steuern | `848b2c4f3ced679a` (recorded; NOT_REPRODUCIBLE, see below) |
| econtrol-was-kostet-eine-kwh.html | E-Control | https://www.e-control.at/konsumenten/strom/strompreis/was-kostet-eine-kwh | `bc3110892d9f942a` |

## 7. Summary

- `VERIFIED` is blocked by 25 register IDs (G-01…G-25), which are 24 deduplicated gaps because G-10 is the provenance row of G-01 (one electricity-tariff gap): 1 electricity-tariff sourcing gap (G-01/G-10), 6 defaults with no allowed-authority source (G-02–G-07), 2 fuel defaults closable from Statistik Austria (G-08–G-09), 4 §57a cost items (G-11–G-14, one closed by owner decision), 9 catalog-readiness field groups (G-15–G-23), and 2 owner decisions on tax-pack rules (G-24–G-25).
- Items closable **today** from official public sources: G-01/G-10 (E-Control observed value), G-08/G-09 (Statistik Austria fuel prices), G-25 (BMF URL specificity).
- Items that **cannot** be closed from the allowed authorities (RIS, BMF, E-Control, Statistik Austria) and need owner decisions instead: G-02–G-07, G-11–G-13, G-15–G-23, G-24.
- Nothing in this register changes a pack value; all `UNSOURCED_DEFAULT` tags remain in force. [TRACE_EXECUTION]
