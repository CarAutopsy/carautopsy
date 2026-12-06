# TCO engine trial ROADWORTHY_SCENIC_ICONIC_LR_20261206

**TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION.** Every number below is a trial output from research-unverified inputs. It is not catalog data, not a published figure and must not be copied into any publication path.

## Header

| Item | Value |
|---|---|
| Trial date | 2026-12-06 |
| Pilot spec | `data/trials/roadworthy_scenic_iconic_lr_20261206.json` (blob SHA-256 `260e8cbbef9dcb100143ce6da6e56a32038f1872988f0a6fcf3664cef323c51b`) |
| Harness repo git SHA | `cecd05eccfaebc6b3f7d072590a29b08cf622cc3` |
| Scenario | first registration 2026-12-06 (SCENARIO), market AT, horizon from defaults pack |
| Boundary labels | TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION |
| Engine `roadworthy` | version 0.5.0, git `cecd05eccfaebc6b3f7d072590a29b08cf622cc3` (dirty), AT tax pack 1.2.0-draft (status draft), defaults 1.0.0 (5 y x 15000 km/y) |

Settled owner decisions in force (from the packs, not changed here): DE floor-once rounding; AT § 57a cost range UNSOURCED_DEFAULT 60.30/94/157.32; NoVA M1 under § 6 Abs. 2; EUR 15 re-inspection UNSOURCED_DEFAULT.

## Outcome summary

| Car | Trim | roadworthy: status | roadworthy: total EUR | roadworthy: per month EUR |
|---|---|---|---|---|
| Renault Scenic E-Tech elektrisch 220 Long Range Iconic | Iconic 220 Long Range (AT, order code EA4 V3J1 J, catalogue record renault.scenic.etech.220-long-range-iconic) | RAN | 14,300.10 | 238.34 |

## Renault Scenic E-Tech elektrisch 220 Long Range Iconic (scenic-at-iconic-220-lr-bev)

Trim: Iconic 220 Long Range (AT, order code EA4 V3J1 J, catalogue record renault.scenic.etech.220-long-range-iconic). Selection: AT price list (Datenstand 2026-11-02) documents exact trim price with netto 42.075,00 EUR / brutto 50.490,00 EUR / NoVA 0% and Dauerleistung 55 kW; ADAC Autotest at6440 (exact configuration) documents Leergewicht 1.927 kg, Ecotest 20,6 kWh/100 km, warranty 8y/160.000 km/70%.

Engine `roadworthy` (0.5.0): RAN

| Cost line | EUR | Engine provenance | Labels |
|---|---:|---|---|
| nova | 0.00 | STATUTORY | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| motor_tax | 1,548.60 | STATUTORY | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| energy | 5,407.50 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| maintenance | 750.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| insurance | 4,500.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| tyres | 2,000.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| inspection | 94.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| **total (5 y)** | **14,300.10** | - | TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION |
| per month | 238.34 | - | TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION |
| per km (harness: total / (years x annual km)) | 0.1907 | - | TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION |

Coverage:

| Input | Status | Value | Citation / reason |
|---|---|---|---|
| `identity.powertrain` | RESEARCH_UNVERIFIED | `bev` | `b003` `[19].powertrain.fuel` = `"Elektrisch (BEV)"`; transform {"op": "enum", "map": {"Elektrisch (BEV)": "bev"}} |
| `identity.vehicle_class` | RESEARCH_UNVERIFIED | `M1` | `rw_scenic_evidence` `fields.identity.vehicle_class.value` = `"M1"`; excerpt `KFG M1; convention per pilot_set_v2 and eea-2887803` |
| `registration.first_registration_date` | SCENARIO | `2026-12-06` | task scenario parameter |
| `dimensions.max_permissible_mass_kg` | RESEARCH_UNVERIFIED | `2340` | `b003` `[19].mass_measurements.gross_vehicle_weight_kg` = `2340`; caveat: CONFLICT_PRESERVED: ADAC test car 1.927+514=2.441 kg vs AT-doc 2.340 kg (measurement basis/generation); AT-market manufacturer document primary |
| `dimensions.own_weight_kg` | RESEARCH_UNVERIFIED | `1927` | `rw_scenic_evidence` `fields.dimensions.own_weight_kg.value` = `1927`; owner ruling `OPERATION ROADWORTHY owner directive: manufacturer/club evidence closes gaps for conditional scenarios; VERIFIED claims remain blocked`; caveat: ADAC Leergewicht for the exact Long Range Iconic configuration; KDV 1967 Par. 1k equivalence open (foreign-MRO guard); analytical candidate, CONDITIONAL only. Motor-tax note: the formula is statutory, this input is approximate — motor-tax amounts derived here are scenario values (Qwen-Max batch-2 audit finding applied). |
| `performance.electric_motor_continuous_power_w` | RESEARCH_UNVERIFIED | `55000` | `b003` `[19].powertrain.electric_motor.continuous_power_30min_kW` = `55`; transform {"op": "scale", "factor": 1000}; excerpt `Dauerleistung 55 kW (AT price list) = ADAC 'Dauerleistung laut Fahrzeugschein 55 kW'; peak 160 kW separate (retraction #153 honored)` |
| `energy.consumption_wh_km.wltp_combined` | RESEARCH_UNVERIFIED | `176.0` | `b003` `[19].wltp.consumption_combined_kwh_100km` = `17.6`; transform {"op": "scale", "factor": 10}; excerpt `17,6 kWh/100 km combined (AT price list; ADAC Hersteller value matches)` |
| `energy.consumption_wh_km.real_world` | RESEARCH_UNVERIFIED | `206` | `rw_scenic_evidence` `fields.energy.consumption_wh_km.real_world.value` = `206`; caveat: ADAC Ecotest 20,6 kWh/100 km incl. charging losses, measured on the MY24 87 kWh generation of the same model/motor (AT MY26/27 uses 89 kWh) — configuration deviation documented; approximate |
| `offer.purchase_price_excl_vat_eur` | RESEARCH_UNVERIFIED | `42075.0` | `rw_scenic_evidence` `fields.purchase_price_excl_vat_eur.value` = `42075.0`; excerpt `AT-SCENIC-PL price_note: 'Netto 42.075,00 EUR, NoVA-Satz 0% laut Dokument, brutto 50.490,00 EUR' (order code EA4 V3J1 J); UPE non-binding; Datenstand 2026-11-02` |
| `emissions.co2_wltp_gpkm` | RESEARCH_UNVERIFIED | `0` | `rw_scenic_evidence` `fields.emissions.co2_wltp_gpkm.value` = `0`; excerpt `BEV tailpipe CO2 = 0 g/km; convention per eea-2887803; BMF NoVA BEV exemption` |

## Sources (verified git-blob SHA-256 at the harness repo HEAD)

| Alias | File | Blob SHA-256 |
|---|---|---|
| `b003` | `data/research/motor_atlas_mistral_b003_20261203.json` | `2934639e3cd50e424951426fb9fba8c893592c90f07f07b2b15ec910e45ebaee` |
| `rw_scenic_evidence` | `data/research/roadworthy/renault_scenic_e_tech_at_evidence_20261206.json` | `75e1465d8266aea7cb3202584dd948ffb5d8b0772436dfd36ab3eef911a67d36` |

_TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION_
