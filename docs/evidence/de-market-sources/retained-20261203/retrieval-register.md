# DE market-estimate sources (retrieval 2026-12-03)

**Owner GO:** "German market sources" (2026-12-03), follow-up to PR #223. Purpose: replace AT placeholder defaults in `country-packs/DE` with sourced German market figures where an official or primary source exists. Classification is **MARKET_ESTIMATE** (never STATUTORY, never verified).

## Robots checks
| Host | robots.txt fetched (UTC) | HTTP | Result |
|---|---|---|---|
| energy.ec.europa.eu | 2026-12-03T13:23:58Z | 200 | no disallow for `/data-and-analysis/` or `/document/download/` |
| ec.europa.eu | 2026-12-03T13:24:00Z | 200 | `/eurostat/api/dissemination/` not disallowed |
| www.tuvsud.com | 2026-12-03T13:24:03Z | 403 | **403: treated as refusing automated access; no TÜV SÜD page was fetched** |
| www.tuv.com | 2026-12-03T13:24:16Z | 200 | only `/api/locale-switch` disallowed |
| www.tuev-saar.de | 2026-12-03T13:24:18Z | 200 | checked; not used |

## Retrieved documents
| Id | URL | Retrieved (UTC) | HTTP / type | SHA-256 of the retrieved bytes | Bytes | In repo |
|---|---|---|---|---|---|---|
| de-ec-weekly-oil-bulletin | https://energy.ec.europa.eu/document/download/906e60ca-8b6a-44e7-8589-652854d2fd3f_en?filename=Weekly_Oil_Bulletin_Prices_History_maticni_4web.xlsx | 2026-12-03T13:24:49Z | 200 application/vnd.openxmlformats-officedocument.spreadsheetml.sheet | `3317ecfa4eae706f5f5a078ee14edf841db26536df06b21a9edf3d7d49918c93` | 4518734 | extract only: `wob-DE-prices-with-taxes-extract.csv` (SHA-256 `0e8ac9a9bee065a3c2f382e1db4258e5602c81a3bc69ef3fc90bac0fc3c4c91b`) |
| de-eurostat-nrg-pc-204 | https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/nrg_pc_204?format=JSON&lang=en&geo=DE&nrg_cons=KWH2500-4999&unit=KWH&tax=I_TAX&currency=EUR&lastTimePeriod=2 | 2026-12-03T13:24:35Z | 200 application/json | `f02b886dbfebe0e701a553d86b1aa830a06e58e8ccb9115cda1907101ab28c6d` | 3077 | verbatim: `eurostat-nrg_pc_204-DE.json` |
| de-tuv-rheinland-hu-2026 | https://www.tuv.com/content-media-files/germany/bs-mobility/pdfs/vehicle-inspections-entgelte-geb%C3%BChren/gebuehren-pruefstelle-mitte.pdf | 2026-12-03T13:24:38Z | 200 application/pdf | `7413c98aeedd05e4c5a734a75d077affcddd52dd2bdd12dfb26da298e3c96f40` | 712428 | **not redistributed** (no reuse licence stated); one price cited as a fact |

The Weekly Oil Bulletin page (`https://energy.ec.europa.eu/data-and-analysis/weekly-oil-bulletin_en`, SHA-256 `47b5beca44d34b0753b59400d315d427fae0ffcc93f8c76feec33143ac79db03`) was read only to find the history workbook link; its "latest week" link was dated 2026-09-21, so the history workbook (latest row 2026-11-30) was used instead.

## Figures adopted (MARKET_ESTIMATE)
| Pack field | Value | Derivation | Reference date |
|---|---|---|---|
| `fuel.petrol_eur_l` | **1.927** | Weekly Oil Bulletin, sheet "Prices with taxes", column `DE_price_with_tax_euro95`, row 2026-11-30: 1927 EUR per 1000 l | 2026-11-30 |
| `fuel.diesel_eur_l` | **2.105** | same, column `DE_price_with_tax_diesel`: 2105 EUR per 1000 l | 2026-11-30 |
| `electricity.default_tariff_eur_kwh` | **0.3618** | Eurostat `nrg_pc_204`, geo DE, band DC (2,500–4,999 kWh), all taxes and levies included, EUR/kWh, period 2026-S1 (dataset updated 2026-10-19) | 2026-06-30 (end of 2026-S1) |
| `defaults.average_cost_eur` (HU) | **166.90** | TÜV Rheinland Kraftfahrt GmbH, price list for NRW and Rheinland-Pfalz, "PKW, LKW bis 3,5 t", incl. VAT and inspection sticker, valid from 2026-01-01; includes the mandatory engine-management/emissions part (UMA) for combustion vehicles (footnote 1), lower when a workshop UMA certificate is presented (footnote 2), +20 % when more than two months overdue (footnote 3, StVZO Anlage VIIIa Nr. 2.2) | 2026-01-01 |

## Licences
- **European Commission (Weekly Oil Bulletin):** reuse permitted under Commission Decision 2011/833/EU on the reuse of Commission documents, with attribution. Source: European Commission, DG ENER, Weekly Oil Bulletin.
- **Eurostat:** free reuse with attribution under the Eurostat copyright notice (CC BY 4.0). Source: Eurostat, nrg_pc_204.
- **TÜV Rheinland:** the price list states no reuse licence (its footer only restricts use of the TÜV trademarks). The document is not stored in the repository; only the single price is cited as a fact with attribution. **Owner decision:** confirm that citing this one public price is acceptable.

## Known limits
- Petrol and diesel: one week's national average; prices move weekly. Electricity: household tariff as a proxy for home charging; public charging is more expensive and not modelled.
- HU: one regional testing organisation's list price; other organisations and states differ (published press ranges roughly EUR 105–170 for HU incl. AU). Battery-electric cars pay the same list price here (no separate BEV line).
- Still **UNSOURCED_DEFAULT** (no open official source found): insurance (depends on Typklasse/Regionalklasse), maintenance, tyres, and the HU re-inspection fee.
