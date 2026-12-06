# TCO engine trial ROADWORTHY_MODELY_RWD_20261206

**TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION.** Every number below is a trial output from research-unverified inputs. It is not catalog data, not a published figure and must not be copied into any publication path.

## Header

| Item | Value |
|---|---|
| Trial date | 2026-12-06 |
| Pilot spec | `data/trials/roadworthy_modely_rwd_20261206.json` (blob SHA-256 `c1050e3e123a226dc68bce6b6ee42914285aa922a29b19e9ca8b7669dd38c741`) |
| Harness repo git SHA | `ed609972ada17915c07872a457a7d58ffe1710f6` |
| Scenario | first registration 2026-12-06 (SCENARIO), market AT, horizon from defaults pack |
| Boundary labels | TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION |
| Engine `roadworthy` | version 0.5.0, git `ed609972ada17915c07872a457a7d58ffe1710f6` (dirty), AT tax pack 1.2.0-draft (status draft), defaults 1.0.0 (5 y x 15000 km/y) |

Settled owner decisions in force (from the packs, not changed here): DE floor-once rounding; AT § 57a cost range UNSOURCED_DEFAULT 60.30/94/157.32; NoVA M1 under § 6 Abs. 2; EUR 15 re-inspection UNSOURCED_DEFAULT.

## Outcome summary

| Car | Trim | roadworthy: status | roadworthy: total EUR | roadworthy: per month EUR |
|---|---|---|---|---|
| Tesla Model Y Hinterradantrieb (RWD, Juniper) | Hinterradantrieb (RWD; catalogue record tesla.model-y.hinterradantrieb.rwd) | RAN | 14,302.80 | 238.38 |

## Tesla Model Y Hinterradantrieb (RWD, Juniper) (modely-at-hinterradantrieb-bev)

Trim: Hinterradantrieb (RWD; catalogue record tesla.model-y.hinterradantrieb.rwd). Selection: OeAMTC auto touring test (19.02.2026) documents the AT list price 39.990 EUR for the Einstiegsmodell, Dauerleistung 114 kW, Gewicht 1.906/510 kg, WLTP 13,1 kWh/100 km; ADAC Autotest at6613 (220 kW RWD test configuration) documents Dauerleistung 114 kW independently, Ecotest 16,4 kWh/100 km, battery 60,0 kWh netto (Motorvarianten RWD column — Tesla discloses no capacity), warranty 4y/80k vehicle + 8y/160k/70% battery. Price excl. VAT DERIVED (brutto/1,2) — approximate, honestly flagged.

Engine `roadworthy` (0.5.0): RAN

| Cost line | EUR | Engine provenance | Labels |
|---|---:|---|---|
| nova | 0.00 | STATUTORY | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| motor_tax | 2,653.80 | STATUTORY | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| energy | 4,305.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| maintenance | 750.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| insurance | 4,500.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| tyres | 2,000.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| inspection | 94.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| **total (5 y)** | **14,302.80** | - | TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION |
| per month | 238.38 | - | TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION |
| per km (harness: total / (years x annual km)) | 0.1907 | - | TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION |

Coverage:

| Input | Status | Value | Citation / reason |
|---|---|---|---|
| `identity.powertrain` | RESEARCH_UNVERIFIED | `bev` | `rw_modely_evidence` `fields.identity.powertrain.value` = `"bev"`; excerpt `electric drive (ADAC at6613); enum resolved in the evidence artifact` |
| `identity.vehicle_class` | RESEARCH_UNVERIFIED | `M1` | `rw_modely_evidence` `fields.identity.vehicle_class.value` = `"M1"`; excerpt `KFG M1; convention per pilot_set_v2 and eea-2887803` |
| `registration.first_registration_date` | SCENARIO | `2026-12-06` | task scenario parameter |
| `dimensions.max_permissible_mass_kg` | RESEARCH_UNVERIFIED | `2416` | `rw_modely_evidence` `fields.dimensions.max_permissible_mass_kg.value` = `2416`; caveat: Documented Leergewicht+Zuladung arithmetic: OeAMTC 1.906/510 = 2.416 and ADAC 1.981/435 = 2.416 (exact cross-check); no source prints the GVW directly — derived tier. |
| `dimensions.own_weight_kg` | RESEARCH_UNVERIFIED | `1906` | `rw_modely_evidence` `fields.dimensions.own_weight_kg.value` = `1906`; owner ruling `OPERATION ROADWORTHY owner directive: manufacturer/club evidence closes gaps for conditional scenarios; VERIFIED claims remain blocked`; caveat: OeAMTC AT-market base value; ADAC German test car 1.981 kg (conflict preserved, equipment difference). KDV 1967 Par. 1k equivalence open (foreign-MRO guard); analytical candidate, CONDITIONAL only. Motor-tax note: statutory formula, approximate input — amounts are scenario values (Qwen-Max batch-2 audit finding applied). |
| `performance.electric_motor_continuous_power_w` | RESEARCH_UNVERIFIED | `114000` | `rw_modely_evidence` `fields.performance.electric_motor_continuous_power_w.value` = `114000`; excerpt `ADAC at6613 'Dauerleistung 114 kW' + OeAMTC 'Dauerleistung: 114 kW (155 PS)' — independent double documentation for the RWD configuration; Tesla publishes no 30-min rating; peak 220 kW separate (retraction #153 honored)` |
| `energy.consumption_wh_km.wltp_combined` | RESEARCH_UNVERIFIED | `131` | `rw_modely_evidence` `fields.energy.consumption_wh_km.wltp_combined.value` = `131`; excerpt `ADAC Motorvarianten RWD column 13,1 kWh/100 km (Hersteller) = OeAMTC 'Normverbrauch: 13,1 kWh/100 km (WLTP)'` |
| `energy.consumption_wh_km.real_world` | RESEARCH_UNVERIFIED | `164` | `rw_modely_evidence` `fields.energy.consumption_wh_km.real_world.value` = `164`; caveat: ADAC Ecotest 16,4 kWh/100 km incl. charging losses (standardized, cross-vehicle comparable); OeAMTC winter measurement 20,7 kWh/100 km (5 Grad) documented in the evidence artifact as the cold-weather deviation |
| `offer.purchase_price_excl_vat_eur` | RESEARCH_UNVERIFIED | `33325.0` | `rw_modely_evidence` `fields.purchase_price_excl_vat_eur.value` = `33325.0`; caveat: DERIVED per approximate-price-protocol tier 'derived': 39.990,00 EUR brutto (Tesla AT list price via OeAMTC 19.02.2026) / 1,2 (AT 20% MwSt statutory arithmetic, NoVA 0% BEV); Tesla prints no netto — approximate, never verified |
| `emissions.co2_wltp_gpkm` | RESEARCH_UNVERIFIED | `0` | `rw_modely_evidence` `fields.emissions.co2_wltp_gpkm.value` = `0`; excerpt `BEV tailpipe CO2 = 0 g/km (ADAC 'CO2 lt. Hersteller (WLTP) 0'); convention per eea-2887803` |

## Sources (verified git-blob SHA-256 at the harness repo HEAD)

| Alias | File | Blob SHA-256 |
|---|---|---|
| `rw_modely_evidence` | `data/research/roadworthy/tesla_model_y_at_evidence_20261206.json` | `d6a7e6479e9bb96d62b5d09b896c4b19c4414ffea8d615fecf0d053e15c8fc78` |

_TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION_
