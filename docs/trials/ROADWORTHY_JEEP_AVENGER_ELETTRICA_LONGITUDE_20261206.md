# TCO engine trial ROADWORTHY_JEEP_AVENGER_ELETTRICA_LONGITUDE_20261206

**TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION.** Every number below is a trial output from research-unverified inputs. It is not catalog data, not a published figure and must not be copied into any publication path.

## Header

| Item | Value |
|---|---|
| Trial date | 2026-12-06 |
| Pilot spec | `data/trials/roadworthy_jeep_avenger_elettrica_longitude_20261206.json` (blob SHA-256 `b027a71fe376519bd4d478fd0f00157994d16c1dfca3ea43d6f801e88a29be4b`) |
| Harness repo git SHA | `ed609972ada17915c07872a457a7d58ffe1710f6` |
| Scenario | first registration 2026-12-06 (SCENARIO), market AT, horizon from defaults pack |
| Boundary labels | TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION |
| Engine `roadworthy` | version 0.5.0, git `ed609972ada17915c07872a457a7d58ffe1710f6` (dirty), AT tax pack 1.2.0-draft (status draft), defaults 1.0.0 (5 y x 15000 km/y) |

Settled owner decisions in force (from the packs, not changed here): DE floor-once rounding; AT § 57a cost range UNSOURCED_DEFAULT 60.30/94/157.32; NoVA M1 under § 6 Abs. 2; EUR 15 re-inspection UNSOURCED_DEFAULT.

## Outcome summary

| Car | Trim | roadworthy: status | roadworthy: total EUR | roadworthy: per month EUR |
|---|---|---|---|---|
| Longitude Elektro (Jeep Avenger) | Longitude (catalogue record jeep.avenger.elettrica.longitude) | RAN | 13,123.80 | 218.73 |

## Longitude Elektro (Jeep Avenger) (jeep-avenger-elettrica-longitude)

Trim: Longitude (catalogue record jeep.avenger.elettrica.longitude). Selection: ADAC Autotest: Jeep Avenger Elektro Summitplus (at6362) provides exact/near-exact configuration data; AT price documented via jeep-avenger-at-elektro; price tier per evidence artifact.

Engine `roadworthy` (0.5.0): RAN

| Cost line | EUR | Engine provenance | Labels |
|---|---:|---|---|
| nova | 0.00 | STATUTORY | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| motor_tax | 949.80 | STATUTORY | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| energy | 4,830.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| maintenance | 750.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| insurance | 4,500.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| tyres | 2,000.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| inspection | 94.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| **total (5 y)** | **13,123.80** | - | TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION |
| per month | 218.73 | - | TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION |
| per km (harness: total / (years x annual km)) | 0.1750 | - | TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION |

Coverage:

| Input | Status | Value | Citation / reason |
|---|---|---|---|
| `identity.powertrain` | RESEARCH_UNVERIFIED | `bev` | `rw_evidence` `fields.identity.powertrain.value` = `"bev"`; excerpt `BEV; enum resolved in the evidence artifact` |
| `identity.vehicle_class` | RESEARCH_UNVERIFIED | `M1` | `rw_evidence` `fields.identity.vehicle_class.value` = `"M1"`; excerpt `KFG M1; convention per pilot_set_v2 and eea-2887803` |
| `registration.first_registration_date` | SCENARIO | `2026-12-06` | task scenario parameter |
| `dimensions.max_permissible_mass_kg` | RESEARCH_UNVERIFIED | `2015` | `rw_evidence` `fields.dimensions.max_permissible_mass_kg.value` = `2015`; caveat: EXACT cross-check: ADAC test car (Summitplus, mehr Ausstattung) 1.536+479 = 2.015 kg = AT-doc GVW 2.015 kg; AT-market document primary |
| `dimensions.own_weight_kg` | RESEARCH_UNVERIFIED | `1536` | `rw_evidence` `fields.dimensions.own_weight_kg.value` = `1536`; owner ruling `OPERATION ROADWORTHY owner directive: manufacturer/club evidence closes gaps for conditional scenarios; VERIFIED claims remain blocked`; caveat: ADAC Leergewicht for the tested configuration; KDV 1967 Par. 1k equivalence open (foreign-MRO guard); analytical candidate, CONDITIONAL only. Motor-tax note: statutory formula, approximate input — amounts are scenario values. |
| `performance.electric_motor_continuous_power_w` | RESEARCH_UNVERIFIED | `62000` | `rw_evidence` `fields.performance.electric_motor_continuous_power_w.value` = `62000`; excerpt `ADAC 'Dauerleistung nach Fahrzeugschein 62 kW' (at6362) for the 115 kW (156 PS)/54 kWh configuration Ã¢â‚¬â€ the T2 atlas gap filled from the registration-document lane` |
| `energy.consumption_wh_km.wltp_combined` | RESEARCH_UNVERIFIED | `158` | `rw_evidence` `fields.energy.consumption_wh_km.wltp_combined.value` = `158`; excerpt `ADAC main sheet 'Verbrauch pro 100 km (WLTP) 15,8 kWh' for the tested 115 kW configuration; atlas WLTP empty` |
| `energy.consumption_wh_km.real_world` | RESEARCH_UNVERIFIED | `184` | `rw_evidence` `fields.energy.consumption_wh_km.real_world.value` = `184`; caveat: ADAC Ecotest 18,4 kWh/100 km incl. charging losses (Reichweite 314 km); single test vehicle |
| `offer.purchase_price_excl_vat_eur` | RESEARCH_UNVERIFIED | `30500.0` | `rw_evidence` `fields.purchase_price_excl_vat_eur.value` = `30500.0`; caveat: AT price via jeep-avenger-at-elektro; AT Richtpreis ab Werk inkl. NoVA 2026 + 20% MwSt., Frachtkosten; netto 30.500,00 EUR wie gedruckt uebernommen (Preispunkt Longitude, order code 420.M2E.2.000); Hinweis des Dokuments: Preise mit NoVA 2026, Neubestellung nicht mehr moeglich |
| `emissions.co2_wltp_gpkm` | RESEARCH_UNVERIFIED | `0` | `rw_evidence` `fields.emissions.co2_wltp_gpkm.value` = `0`; excerpt `BEV tailpipe CO2 = 0 g/km; convention per eea-2887803` |

## Sources (verified git-blob SHA-256 at the harness repo HEAD)

| Alias | File | Blob SHA-256 |
|---|---|---|
| `atlas` | `data/research/motor_atlas_mistral_b004_20261203.json` | `a81e96d5e0694d3009fdc923fbe28597b31c7183b9d96674ad04a8ff95876d30` |
| `rw_evidence` | `data/research/roadworthy/jeep.avenger.elettrica.longitude_evidence_20261206.json` | `2baabed58656689cdaeb20fc7e33ba67ac0ca204a2b5631e27f46d212a0ed895` |

_TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION_
