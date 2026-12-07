# TCO engine trial ROADWORTHY_EV3_AIR_STD_20261206

**TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION.** Every number below is a trial output from research-unverified inputs. It is not catalog data, not a published figure and must not be copied into any publication path.

## Header

| Item | Value |
|---|---|
| Trial date | 2026-12-06 |
| Pilot spec | `data/trials/roadworthy_ev3_air_std_20261206.json` (blob SHA-256 `6b88c1de31f584a5ab6314e2a8e395ccbed607e0cce1a89e919484cb875517dd`) |
| Harness repo git SHA | `d80bd544a9d556a082bef7efee8fdd9566d6dfd1` |
| Scenario | first registration 2026-12-06 (SCENARIO), market AT, horizon from defaults pack |
| Boundary labels | TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION |
| Engine `roadworthy` | version 0.5.0, git `d80bd544a9d556a082bef7efee8fdd9566d6dfd1` (dirty), AT tax pack 1.2.0-draft (status draft), defaults 1.0.0 (5 y x 15000 km/y) |

Settled owner decisions in force (from the packs, not changed here): DE floor-once rounding; AT § 57a cost range UNSOURCED_DEFAULT 60.30/94/157.32; NoVA M1 under § 6 Abs. 2; EUR 15 re-inspection UNSOURCED_DEFAULT.

## Outcome summary

| Car | Trim | roadworthy: status | roadworthy: total EUR | roadworthy: per month EUR |
|---|---|---|---|---|
| Kia EV3 Air Standard Range 58,3 kWh | Air Standard Range 58,3 kWh FWD (AT, EV3MY27/2701, catalogue record kia.ev3.standard-range-air) | RAN | 13,069.95 | 217.83 |

## Kia EV3 Air Standard Range 58,3 kWh (ev3-at-air-standard-range-bev)

Trim: Air Standard Range 58,3 kWh FWD (AT, EV3MY27/2701, catalogue record kia.ev3.standard-range-air). Selection: Kia Austria price list EV3MY27/2701 (SHA-256 f06b0fcd... matching the sha already recorded in the EV3 catalogue record provenance) documents the exact AT configuration: AIR Standard Range 58,3 kWh FWD at EUR 37.490,- Richtpreis brutto; tech data documents GVW 2.270 kg and WLTP 14,9-15,8 kWh/100 km. ADAC Autotest at6480 (58,3 kWh configuration) documents Dauerleistung nach Fahrzeugschein 50 kW, Leergewicht 1.754 kg (Motorvarianten Air column), Ecotest 17,1 kWh/100 km, battery 58,3/58,3, warranty 7y/150.000 km/70%. Price excl. VAT is DERIVED (brutto/1,2) because Kia prints no netto — approximate tier, honestly flagged.

Engine `roadworthy` (0.5.0): RAN

| Cost line | EUR | Engine provenance | Labels |
|---|---:|---|---|
| nova | 0.00 | STATUTORY | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| motor_tax | 1,237.20 | STATUTORY | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| energy | 4,488.75 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| maintenance | 750.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| insurance | 4,500.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| tyres | 2,000.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| inspection | 94.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| **total (5 y)** | **13,069.95** | - | TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION |
| per month | 217.83 | - | TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION |
| per km (harness: total / (years x annual km)) | 0.1743 | - | TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION |

Coverage:

| Input | Status | Value | Citation / reason |
|---|---|---|---|
| `identity.powertrain` | RESEARCH_UNVERIFIED | `bev` | `rw_ev3_evidence` `fields.identity.powertrain.value` = `"bev"`; excerpt `e-Motor FWD with 58,3 kWh battery (electric drive); enum already resolved in the evidence artifact` |
| `identity.vehicle_class` | RESEARCH_UNVERIFIED | `M1` | `rw_ev3_evidence` `fields.identity.vehicle_class.value` = `"M1"`; excerpt `KFG M1; convention per pilot_set_v2 and eea-2887803` |
| `registration.first_registration_date` | SCENARIO | `2026-12-06` | task scenario parameter |
| `dimensions.max_permissible_mass_kg` | RESEARCH_UNVERIFIED | `2270` | `rw_ev3_evidence` `fields.dimensions.max_permissible_mass_kg.value` = `2270`; excerpt `Kia AT tech data 'Höchstzulässiges Gesamtgewicht kg 2.270' (58,3 kWh column); ADAC cross-check 1.754+516=2.270 exact` |
| `dimensions.own_weight_kg` | RESEARCH_UNVERIFIED | `1754` | `rw_ev3_evidence` `fields.dimensions.own_weight_kg.value` = `1754`; owner ruling `OPERATION ROADWORTHY owner directive: manufacturer/club evidence closes gaps for conditional scenarios; VERIFIED claims remain blocked`; caveat: ADAC Motorvarianten Leergewicht for the 58,3 kWh Air column (Kia prints no Leergewicht); KDV 1967 Par. 1k equivalence open (foreign-MRO guard); analytical candidate, CONDITIONAL only. |
| `performance.electric_motor_continuous_power_w` | RESEARCH_UNVERIFIED | `50000` | `rw_ev3_evidence` `fields.performance.electric_motor_continuous_power_w.value` = `50000`; excerpt `ADAC 'Dauerleistung nach Fahrzeugschein 50 kW' for the 58,3 kWh configuration; Kia publishes no 30-min power; peak 150 kW separate (retraction #153 honored)` |
| `energy.consumption_wh_km.wltp_combined` | RESEARCH_UNVERIFIED | `149` | `rw_ev3_evidence` `fields.energy.consumption_wh_km.wltp_combined.value` = `149`; excerpt `Kia AT 'Stromverbrauch 14,9 ~ 15,8' (58,3 kWh column, range start) = ADAC Hersteller 14,9 kWh/100 km` |
| `energy.consumption_wh_km.real_world` | RESEARCH_UNVERIFIED | `171` | `rw_ev3_evidence` `fields.energy.consumption_wh_km.real_world.value` = `171`; caveat: ADAC Ecotest 17,1 kWh/100 km incl. charging losses (exact 58,3 kWh configuration, Earth trim); approximate |
| `offer.purchase_price_excl_vat_eur` | RESEARCH_UNVERIFIED | `31241.67` | `rw_ev3_evidence` `fields.purchase_price_excl_vat_eur.value` = `31241.67`; caveat: DERIVED per approximate-price-protocol tier 'derived': 37.490,00 EUR brutto (Kia AT EV3MY27/2701 AIR Standard Range) / 1,2 (AT 20% MwSt statutory arithmetic, NoVA 0% BEV); Kia prints no netto — approximate, never verified |
| `emissions.co2_wltp_gpkm` | RESEARCH_UNVERIFIED | `0` | `rw_ev3_evidence` `fields.emissions.co2_wltp_gpkm.value` = `0`; excerpt `BEV tailpipe CO2 = 0 g/km (ADAC 'CO2 lt. Hersteller (WLTP) 0'); convention per eea-2887803` |

## Sources (verified git-blob SHA-256 at the harness repo HEAD)

| Alias | File | Blob SHA-256 |
|---|---|---|
| `rw_ev3_evidence` | `data/research/roadworthy/kia_ev3_at_evidence_20261206.json` | `b9f5124c97e171f1a5404d097c4efa9d072fa21175a171cd8786becf38ba90f5` |

_TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION_
