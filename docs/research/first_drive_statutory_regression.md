# FIRST DRIVE statutory regression register

The test module `tests/test_first_drive_statutory.py` uses synthetic inputs and the shared CarAutopsy TCO engine with the checked-in draft Austrian pack. Monetary expectations in the tests are fixed values. The test runner neither imports nor executes any submission script.

## Fixture lineage

Source keys use `batch:id`. An ID range is inclusive. Cases grouped below share an engine behavior, even when their individual inputs or dates differ. Original submissions and benchmark evidence stay in the four NEXUS records [D07 #177](https://github.com/FareGraph/nexus/issues/177), [D08 #188](https://github.com/FareGraph/nexus/pull/188), [G09 #190](https://github.com/FareGraph/nexus/issues/190) and [D09 #192](https://github.com/FareGraph/nexus/pull/192).

| Executed behavior | Source IDs |
|---|---|
| Electricity tariff units, mileage, and charging measurement boundary | D07:REG-01, REG-24; D08:REG-01, REG-03–05; D09:G-01, G-07–08 |
| Tyre marking and service description | D07:REG-03; D09:G-03 |
| BEV tax commencement, pre-existing registrations and period fractions | D07:REG-04, REG-21; D08:REG-06; G09:REG-16; D09:B-05–07 |
| BEV continuous power, own weight, minima and tier edges | D07:REG-13–14; D08:REG-07–08; G09:REG-17–23; D09:B-01–04 |
| ICE/HEV minima, rounded-up inputs and registration cohort | G09:REG-24–27 |
| PHEV combustion power and weighted CO₂ without cohort drift | D07:REG-15; D08:REG-09; G09:REG-28–29; D09:B-10 |
| NoVA percentage, malus, net base and annual rates | D07:REG-17; D08:REG-13–15; G09:REG-01–15; D09:A-01–07 |
| NoVA taxable event and annual prior-year election cutoffs | D07:REG-16; D08:REG-16; D09:A-08 |
| NoVA July 2025 transition under § 15(27), with separate contract and delivery cutoffs | Separate midyear follow-up to D09:A-08 |
| Legacy § 57a schedule and fifth-anniversary inclusion boundary | D07:REG-20; D08:REG-10 |

| Open coverage and acceptance gates | Source IDs |
|---|---|
| Ordinary historical NoVA before July 2025 remains outside the supported tariff model. The first-half M1 tariff is available for the explicit § 15(27) election. | Historical tariff coverage |
| Pickerl from 19 May 2027, including § 132(37), inspection history and exchange-sticker status. The engine still uses its legacy anniversary estimate. | D08:REG-11–12; G09:REG-30 |
| Pre-October 2020 and non-WLTP motor tax require their own evidenced schedule and insurance inputs. | D09:B-08–09 |
| Registration bundle and plates, insurance tax inclusion, optional fixed electricity charges, maintenance scope, financing-linked incentives, tolls and roadside assistance cannot be exercised as itemized contractual inputs in this engine. | D07:REG-02, REG-06–07, REG-11–12, REG-18, REG-23; D08:REG-02, REG-19–21; D09:G-02, G-04, G-06, G-10 |
| Missing statutory inputs are rejected by the new tests. The broader unknown-cost ledger, usable-capacity charging/range model, PHEV distance share and exact depreciation price basis still need their own modeled inputs or evidence. | D07:REG-08–10, REG-19, REG-22; D09:G-05, G-09 |
| Historical aggregate, subscription, and financing benchmarks stay research-only. Component coverage and source image evidence are required before comparison. | D07:REG-05; D08:REG-17–18, REG-22–24; D09:G-11 |

The split gives all 107 prior IDs a destination or an open disposition. An engine PASS applies only to the executable behavior in the first table.

## Official sources and boundaries

- **Motor tax** follows VersStG § 6 and the BEV change in BGBl. I No. 7/2025. The ICE/HEV minimums are 5 kW and 5 g/km separately. The BEV minimums are 10 assessed kW and 200 assessed kg. The coverage interval is half-open and the deregistration day is included by passing the following date as its end. Full months have 30 units. The partial-month tests cover the BMF examples of registration on the 20th and deregistration on the 25th. The monthly display is the rate at ownership start. The horizon uses the unrounded tariff through proration, rounded to cents at the end. [RIS law](https://ris.bka.gv.at/Dokumente/BgblAuth/BGBLA_2025_I_7/BGBLA_2025_I_7.html) · [BMF rate and proration](https://www.bmf.gv.at/themen/steuern/kraftfahrzeuge/motorbezogene-versicherungsteuer/steuersatz-motorbezogene-vers.html)
- **NoVA** applies commercial whole-percentage rounding before multiplication of the net basis. The malus still applies when the percentage reaches its cap. The exact half case is a synthetic arithmetic test. The general transition permits a prior-year election when the irrevocable written contract and qualifying delivery/acquisition dates satisfy the statutory conditions. [BMF M1 tariff from 1 July 2025](https://www.bmf.gv.at/themen/steuern/kraftfahrzeuge/normverbrauchsabgabe-uebersicht/nova-steuersatz/rechtslage_ab_1_juli_2025.html) · [BMF general transition](https://www.bmf.gv.at/themen/steuern/kraftfahrzeuge/normverbrauchsabgabe-uebersicht/nova-steuersatz.html)
- The selected Austrian offer may include `nova_transaction` with `kind` (`domestic_delivery` or `intra_eu_acquisition`) and `taxable_event_date`. To elect the previous year's tariff, supply `elect_prior_year: true`, `contract_date`, `contract_written: true` and `contract_irrevocable: true`. The contract must precede 1 December of the previous year and the taxable event must precede 1 April of the current year. An invalid requested election raises an error. Transaction facts are supplied by the caller and require supporting evidence for real use. Offers without transaction facts use the existing first-registration model.
- The separate July 2025 transition uses `elect_midyear_2025: true` with the same contract evidence fields. The irrevocable written contract must precede 1 July 2025. The qualifying delivery or acquisition can occur from 1 July through 30 December 2025. This election selects the first-half 2025 M1 tariff and is mutually exclusive with the annual election. [RIS § 15(27)](https://www.ris.bka.gv.at/eli/bgbl/1991/695/P15/NOR40269624) · [BMF first-half 2025 tariff](https://www.bmf.gv.at/themen/steuern/kraftfahrzeuge/normverbrauchsabgabe-uebersicht/nova-steuersatz/rechtslage_von_1_juli_2021_bis_30_Juni_2025.html)
- **Charging** accepts a selected real-world measurement labeled `grid` or `battery`. A battery measurement needs a loss fraction measured as a share of grid input. A grid or WLTP value may not carry a loss adjustment. Legacy unlabeled real-world values continue to be priced as supplied. The mains-side basis of WLTP electric consumption comes from Sub-Annex 8. [Commission Regulation (EU) 2017/1151, Official Journal](https://www.legislation.gov.uk/eur/2017/1151/pdfs/eur_20171151_adopted_en.pdf#page=598)
- **Cost bundles** are opt-in. With `insurance_includes_motor_tax=True`, the result displays insurance net of the separately computed motor tax. The engine rejects a bundled premium below that tax. With `maintenance_includes_tyres=True`, the maintenance amount carries the tyre expense and the separate tyre amount is suppressed. Set either flag only when the matching source defines the bundle for the same scope and period.
- **Pickerl** has a confirmed transition on 19 May 2027. The old 3:2:1 test exercises a period that ends before the new regime. The transition also depends on prior inspections, the current sticker and its exchange, and special windows during 2027. [42nd KFG amendment, especially § 132(37)](https://www.ris.bka.gv.at/Dokumente/BgblAuth/BGBLA_2026_I_79/BGBLA_2026_I_79.html)
