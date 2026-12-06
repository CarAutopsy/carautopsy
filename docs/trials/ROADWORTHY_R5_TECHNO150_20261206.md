# TCO engine trial ROADWORTHY_R5_TECHNO150_20261206

**TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION.** Every number below is a trial output from research-unverified inputs. It is not catalog data, not a published figure and must not be copied into any publication path.

## Header

| Item | Value |
|---|---|
| Trial date | 2026-12-06 |
| Pilot spec | `data/trials/roadworthy_r5_techno150_20261206.json` (blob SHA-256 `de1d15c5abb57e383af488fd937ccfc2b3a210c9cf20bac66521332a0a93d455`) |
| Harness repo git SHA | `ed609972ada17915c07872a457a7d58ffe1710f6` |
| Scenario | first registration 2026-12-06 (SCENARIO), market AT, horizon from defaults pack |
| Boundary labels | TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION |
| Engine `roadworthy` | version 0.5.0, git `ed609972ada17915c07872a457a7d58ffe1710f6` (dirty), AT tax pack 1.2.0-draft (status draft), defaults 1.0.0 (5 y x 15000 km/y) |

Settled owner decisions in force (from the packs, not changed here): DE floor-once rounding; AT § 57a cost range UNSOURCED_DEFAULT 60.30/94/157.32; NoVA M1 under § 6 Abs. 2; EUR 15 re-inspection UNSOURCED_DEFAULT.

## Outcome summary

| Car | Trim | roadworthy: status | roadworthy: total EUR | roadworthy: per month EUR |
|---|---|---|---|---|
| Renault 5 E-Tech elektrisch 150 Comfort Range Techno | Techno 150 Comfort Range (AT, order code E3 A1 N 6, catalogue record renault.5.etech.52kwh-150) | RAN | 13,053.45 | 217.56 |

## Renault 5 E-Tech elektrisch 150 Comfort Range Techno (r5-at-techno-150-comfort-range-bev)

Trim: Techno 150 Comfort Range (AT, order code E3 A1 N 6, catalogue record renault.5.etech.52kwh-150). Selection: Strongest AT BEV evidence in the corpus: official Renault Austria price list (Datenstand 2026-11-04, AT-R5-PL via MOTOR ATLAS B003 record r5-at-techno-electric-150 [10]) documents exact trim price with netto value and NoVA 0%, Dauerleistung 78 kW (30-min continuous, separate from 110 kW Spitzenleistung), GVW 1920 kg, WLTP 14.2 kWh/100 km; ADAC Autotest at6481 corroborates continuous power per Fahrzeugschein (78 kW), Leergewicht 1524 kg, real-world Ecotest 17.3 kWh/100 km, battery 55.2/52.0 kWh, warranty 8y/160,000 km/70%.

Engine `roadworthy` (0.5.0): RAN

| Cost line | EUR | Engine provenance | Labels |
|---|---:|---|---|
| nova | 0.00 | STATUTORY | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| motor_tax | 1,168.20 | STATUTORY | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| energy | 4,541.25 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| maintenance | 750.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| insurance | 4,500.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| tyres | 2,000.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| inspection | 94.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| **total (5 y)** | **13,053.45** | - | TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION |
| per month | 217.56 | - | TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION |
| per km (harness: total / (years x annual km)) | 0.1740 | - | TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION |

Coverage:

| Input | Status | Value | Citation / reason |
|---|---|---|---|
| `identity.powertrain` | RESEARCH_UNVERIFIED | `bev` | `b003` `[10].powertrain.fuel` = `"Elektrisch (BEV)"`; transform {"op": "enum", "map": {"Elektrisch (BEV)": "bev"}} |
| `identity.vehicle_class` | RESEARCH_UNVERIFIED | `M1` | `rw_r5_evidence` `fields.identity.vehicle_class.value` = `"M1"`; excerpt `KFG M1 passenger car; documented transform per pilot_set_v2 and accepted EEA record eea-2887803` |
| `registration.first_registration_date` | SCENARIO | `2026-12-06` | task scenario parameter |
| `dimensions.max_permissible_mass_kg` | RESEARCH_UNVERIFIED | `1920` | `b003` `[10].mass_measurements.gross_vehicle_weight_kg` = `1920`; excerpt `AT price list GVW; ADAC corroboration 1524 + 396 = 1920` |
| `dimensions.own_weight_kg` | RESEARCH_UNVERIFIED | `1524` | `rw_r5_evidence` `fields.dimensions.own_weight_kg.value` = `1524`; owner ruling `OPERATION ROADWORTHY owner directive: use authoritative manufacturer evidence to close specific gaps for conditional scenarios; VERIFIED claims remain blocked`; caveat: AT price list documents Leergewicht as RANGE 1524-1544 kg incl. 75 kg driver; value = documented lower bound corroborated by ADAC Leergewicht 1524 kg (EU MRO incl. driver). KDV 1967 Par. 1k Eigengewicht equivalence open (foreign-MRO guard); analytical candidate, CONDITIONAL only. |
| `performance.electric_motor_continuous_power_w` | RESEARCH_UNVERIFIED | `78000` | `b003` `[10].powertrain.electric_motor.continuous_power_30min_kW` = `78`; transform {"op": "scale", "factor": 1000}; excerpt `Dauerleistung 78 kW (106 PS) documented separately from Spitzenleistung 110 kW; ADAC: 'Dauerleistung nach Fahrzeugschein 78 kW'; retraction #153 (peak-as-continuous) honored` |
| `energy.consumption_wh_km.wltp_combined` | RESEARCH_UNVERIFIED | `142.0` | `b003` `[10].wltp.consumption_combined_kwh_100km` = `14.2`; transform {"op": "scale", "factor": 10}; excerpt `Kombinierter Stromverbrauch 14,2 kWh/100 km (AT price list)` |
| `energy.consumption_wh_km.real_world` | RESEARCH_UNVERIFIED | `173` | `rw_r5_evidence` `fields.energy.consumption_wh_km.real_world.value` = `173`; caveat: ADAC Ecotest measured 17.3 kWh/100 km incl. charging losses (single test vehicle); approximate |
| `offer.purchase_price_excl_vat_eur` | RESEARCH_UNVERIFIED | `27241.67` | `rw_r5_evidence` `fields.purchase_price_excl_vat_eur.value` = `27241.67`; excerpt `AT-R5-PL price_note: 'Netto 27.241,67 EUR, NoVA-Satz 0% laut Dokument, brutto 32.690,00 EUR' (order code E3 A1 N 6); UPE non-binding; Datenstand 2026-11-04` |
| `emissions.co2_wltp_gpkm` | RESEARCH_UNVERIFIED | `0` | `rw_r5_evidence` `fields.emissions.co2_wltp_gpkm.value` = `0`; excerpt `BEV tailpipe CO2 = 0 g/km; accepted-record convention (eea-2887803); BMF NoVA BEV exemption` |

## Sources (verified git-blob SHA-256 at the harness repo HEAD)

| Alias | File | Blob SHA-256 |
|---|---|---|
| `b003` | `data/research/motor_atlas_mistral_b003_20261203.json` | `2934639e3cd50e424951426fb9fba8c893592c90f07f07b2b15ec910e45ebaee` |
| `rw_r5_evidence` | `data/research/roadworthy/renault5_e_tech_at_evidence_20261206.json` | `1b77351a17c5e5ba9cb8b37f379871cfb651b53ae66e1b727f416c8195480057` |

_TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION_
