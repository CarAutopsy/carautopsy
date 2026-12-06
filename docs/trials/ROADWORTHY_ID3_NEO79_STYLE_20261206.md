# TCO engine trial ROADWORTHY_ID3_NEO79_STYLE_20261206

**TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION.** Every number below is a trial output from research-unverified inputs. It is not catalog data, not a published figure and must not be copied into any publication path.

## Header

| Item | Value |
|---|---|
| Trial date | 2026-12-06 |
| Pilot spec | `data/trials/roadworthy_id3_neo79_style_20261206.json` (blob SHA-256 `e822a6f2dcec8ca821d14c0c01a04a3545b8fa587cbd9b436d74faaa36b9c3d7`) |
| Harness repo git SHA | `ed609972ada17915c07872a457a7d58ffe1710f6` |
| Scenario | first registration 2026-12-06 (SCENARIO), market AT, horizon from defaults pack |
| Boundary labels | TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION |
| Engine `roadworthy` | version 0.5.0, git `ed609972ada17915c07872a457a7d58ffe1710f6` (dirty), AT tax pack 1.2.0-draft (status draft), defaults 1.0.0 (5 y x 15000 km/y) |

Settled owner decisions in force (from the packs, not changed here): DE floor-once rounding; AT § 57a cost range UNSOURCED_DEFAULT 60.30/94/157.32; NoVA M1 under § 6 Abs. 2; EUR 15 re-inspection UNSOURCED_DEFAULT.

## Outcome summary

| Car | Trim | roadworthy: status | roadworthy: total EUR | roadworthy: per month EUR |
|---|---|---|---|---|
| VW ID.3 Neo 79 kWh Style | Neo 79 kWh Style (AT price row id3-at-170-79 Style; catalogue record volkswagen.id3.neo.79-style) | RAN | 13,912.80 | 231.88 |

## VW ID.3 Neo 79 kWh Style (id3-at-neo-79-style-bev)

Trim: Neo 79 kWh Style (AT price row id3-at-170-79 Style; catalogue record volkswagen.id3.neo.79-style). Selection: ADAC Autotest at6679 tested the EXACT configuration (ID.3 Neo 79 kWh Style, 170 kW): Dauerleistung 70 kW, Leergewicht 1.966/464, battery 84,0/79,0, WLTP 14,3, Ecotest 18,0, battery warranty 8y/160k/70%, vehicle warranty 2 Jahre. AT price: B010 VW AT price-list row 'ID.3 Neo Style 170 kW - 79 kWh' starting price 48.490 EUR. Price excl. VAT DERIVED (brutto/1,2) — approximate, honestly flagged.

Engine `roadworthy` (0.5.0): RAN

| Cost line | EUR | Engine provenance | Labels |
|---|---:|---|---|
| nova | 0.00 | STATUTORY | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| motor_tax | 1,843.80 | STATUTORY | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| energy | 4,725.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| maintenance | 750.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| insurance | 4,500.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| tyres | 2,000.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| inspection | 94.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| **total (5 y)** | **13,912.80** | - | TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION |
| per month | 231.88 | - | TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION |
| per km (harness: total / (years x annual km)) | 0.1855 | - | TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION |

Coverage:

| Input | Status | Value | Citation / reason |
|---|---|---|---|
| `identity.powertrain` | RESEARCH_UNVERIFIED | `bev` | `b010` `[29].powertrain.fuel` = `"Elektrizitaet"`; transform {"op": "enum", "map": {"Elektrizitaet": "bev"}}; excerpt `BEV (ADAC 'Elektro, permanenterregter Synchronmotor'); enum transform to the pilot_set_v2 convention` |
| `identity.vehicle_class` | RESEARCH_UNVERIFIED | `M1` | `rw_id3_evidence` `fields.identity.vehicle_class.value` = `"M1"`; excerpt `KFG M1; convention per pilot_set_v2 and eea-2887803` |
| `registration.first_registration_date` | SCENARIO | `2026-12-06` | task scenario parameter |
| `dimensions.max_permissible_mass_kg` | RESEARCH_UNVERIFIED | `2430` | `rw_id3_evidence` `fields.dimensions.max_permissible_mass_kg.value` = `2430`; caveat: Documented Leergewicht+Zuladung arithmetic (ADAC 1.966+464 = 2.430); no second GVW source — derived tier. |
| `dimensions.own_weight_kg` | RESEARCH_UNVERIFIED | `1966` | `rw_id3_evidence` `fields.dimensions.own_weight_kg.value` = `1966`; owner ruling `OPERATION ROADWORTHY owner directive: manufacturer/club evidence closes gaps for conditional scenarios; VERIFIED claims remain blocked`; caveat: ADAC Leergewicht for the exact 79 kWh Style configuration. KDV 1967 Par. 1k equivalence open (foreign-MRO guard); analytical candidate, CONDITIONAL only. Motor-tax note: statutory formula, approximate input — amounts are scenario values (Qwen-Max batch-2 audit finding applied). |
| `performance.electric_motor_continuous_power_w` | RESEARCH_UNVERIFIED | `70000` | `rw_id3_evidence` `fields.performance.electric_motor_continuous_power_w.value` = `70000`; excerpt `ADAC 'Dauerleistung laut Fahrzeugschein 70 kW' for the exact 79 kWh Style configuration; VW publishes no 30-min rating in the AT rows; peak 170 kW separate (retraction #153 honored)` |
| `energy.consumption_wh_km.wltp_combined` | RESEARCH_UNVERIFIED | `143` | `rw_id3_evidence` `fields.energy.consumption_wh_km.wltp_combined.value` = `143`; excerpt `ADAC Hersteller 14,3 kWh/100 km for the tested Style 79; B010 AT row documents '14,4-18,7' (0,1 divergence preserved)` |
| `energy.consumption_wh_km.real_world` | RESEARCH_UNVERIFIED | `180` | `rw_id3_evidence` `fields.energy.consumption_wh_km.real_world.value` = `180`; caveat: ADAC Ecotest 18,0 kWh/100 km incl. AC charging losses (exact configuration); single test vehicle |
| `offer.purchase_price_excl_vat_eur` | RESEARCH_UNVERIFIED | `48490` | `b010` `[29].pricing.price_points[1].value_eur` = `48490`; caveat: AT starting price for the named trim (Style 170-79); DERIVED per approximate-price-protocol tier 'derived': 48.490,00 / 1,2 = 40.408,33 EUR (AT 20% MwSt statutory arithmetic, NoVA 0% BEV); netto not printed — approximate, never verified. price_points[1] = Style entry of the id3-at-170-79 price_points array (Trend/Life/Style order per source_row labels). |
| `emissions.co2_wltp_gpkm` | RESEARCH_UNVERIFIED | `0` | `rw_id3_evidence` `fields.emissions.co2_wltp_gpkm.value` = `0`; excerpt `BEV tailpipe CO2 = 0 g/km (ADAC 'CO2 lt. Hersteller (WLTP) 0'); convention per eea-2887803` |

## Sources (verified git-blob SHA-256 at the harness repo HEAD)

| Alias | File | Blob SHA-256 |
|---|---|---|
| `b010` | `data/research/motor_atlas_mistral_b010_20261204.json` | `9f1bcb1a3892af9f39e85022b8e655a81624bc585f7d81e6900942f46b7974c0` |
| `rw_id3_evidence` | `data/research/roadworthy/vw_id3_neo_at_evidence_20261206.json` | `d54dfe664343b91600823c7814a72c642de02ce0807861f003ec9eddf67dbff3` |

_TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION_
