# TCO engine trial ROADWORTHY_ALFA_ROMEO_JUNIOR_ELETTRICA_20261206

**TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION.** Every number below is a trial output from research-unverified inputs. It is not catalog data, not a published figure and must not be copied into any publication path.

## Header

| Item | Value |
|---|---|
| Trial date | 2026-12-06 |
| Pilot spec | `data/trials/roadworthy_alfa_romeo_junior_elettrica_20261206.json` (blob SHA-256 `d88fb7c2d129b29b6c0372e073b1243ac3984fd7393c21ea288c7d9db57612e7`) |
| Harness repo git SHA | `ed609972ada17915c07872a457a7d58ffe1710f6` |
| Scenario | first registration 2026-12-06 (SCENARIO), market AT, horizon from defaults pack |
| Boundary labels | TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION |
| Engine `roadworthy` | version 0.5.0, git `ed609972ada17915c07872a457a7d58ffe1710f6`, AT tax pack 1.2.0-draft (status draft), defaults 1.0.0 (5 y x 15000 km/y) |

Settled owner decisions in force (from the packs, not changed here): DE floor-once rounding; AT § 57a cost range UNSOURCED_DEFAULT 60.30/94/157.32; NoVA M1 under § 6 Abs. 2; EUR 15 re-inspection UNSOURCED_DEFAULT.

## Outcome summary

| Car | Trim | roadworthy: status | roadworthy: total EUR | roadworthy: per month EUR |
|---|---|---|---|---|
| Elettrica (Alfa Romeo Junior) | Elettrica (Basis) (catalogue record alfa-romeo.junior.elettrica) | RAN | 12,776.25 | 212.94 |

## Elettrica (Alfa Romeo Junior) (alfa-romeo-junior-elettrica)

Trim: Elettrica (Basis) (catalogue record alfa-romeo.junior.elettrica). Selection: ADAC Autotest: Alfa Romeo Junior Elettrica 156 Speciale (AT6501) provides exact/near-exact configuration data; AT price documented via alfa-junior-at-elettrica; price tier per evidence artifact.

Engine `roadworthy` (0.5.0): RAN

| Cost line | EUR | Engine provenance | Labels |
|---|---:|---|---|
| nova | 0.00 | STATUTORY | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| motor_tax | 1,101.00 | STATUTORY | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| energy | 4,331.25 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| maintenance | 750.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| insurance | 4,500.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| tyres | 2,000.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| inspection | 94.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| **total (5 y)** | **12,776.25** | - | TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION |
| per month | 212.94 | - | TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION |
| per km (harness: total / (years x annual km)) | 0.1704 | - | TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION |

Coverage:

| Input | Status | Value | Citation / reason |
|---|---|---|---|
| `identity.powertrain` | RESEARCH_UNVERIFIED | `bev` | `rw_evidence` `fields.identity.powertrain.value` = `"bev"`; excerpt `BEV; enum resolved in the evidence artifact` |
| `identity.vehicle_class` | RESEARCH_UNVERIFIED | `M1` | `rw_evidence` `fields.identity.vehicle_class.value` = `"M1"`; excerpt `KFG M1; convention per pilot_set_v2 and eea-2887803` |
| `registration.first_registration_date` | SCENARIO | `2026-12-06` | task scenario parameter |
| `dimensions.max_permissible_mass_kg` | RESEARCH_UNVERIFIED | `2040` | `rw_evidence` `fields.dimensions.max_permissible_mass_kg.value` = `2040`; caveat: Documented Leergewicht+Zuladung arithmetic (ADAC test car Speciale 1.620+420 = 2.040 kg); atlas GVW empty; single source Ã¢â‚¬â€ derived tier; AT atlas trim is the base Elettrica (less equipment than the tested Speciale) |
| `dimensions.own_weight_kg` | RESEARCH_UNVERIFIED | `1620` | `rw_evidence` `fields.dimensions.own_weight_kg.value` = `1620`; owner ruling `OPERATION ROADWORTHY owner directive: manufacturer/club evidence closes gaps for conditional scenarios; VERIFIED claims remain blocked`; caveat: ADAC Leergewicht for the tested configuration; KDV 1967 Par. 1k equivalence open (foreign-MRO guard); analytical candidate, CONDITIONAL only. Motor-tax note: statutory formula, approximate input — amounts are scenario values. |
| `performance.electric_motor_continuous_power_w` | RESEARCH_UNVERIFIED | `62000` | `rw_evidence` `fields.performance.electric_motor_continuous_power_w.value` = `62000`; excerpt `ADAC 'Dauerleistung nach Fahrzeugschein 62 kW' (AT6501) for the 115 kW (156 PS)/54 kWh configuration Ã¢â‚¬â€ the T2 atlas gap filled from the registration-document lane` |
| `energy.consumption_wh_km.wltp_combined` | RESEARCH_UNVERIFIED | `151` | `rw_evidence` `fields.energy.consumption_wh_km.wltp_combined.value` = `151`; excerpt `ADAC Motorvarianten header-verified: columns Elettrica 156 (115 kW, 15,1) vs Elettrica Veloce (207 kW, 17,5); tested 156 column = 15,1` |
| `energy.consumption_wh_km.real_world` | RESEARCH_UNVERIFIED | `165` | `rw_evidence` `fields.energy.consumption_wh_km.real_world.value` = `165`; caveat: ADAC Ecotest 16,5 kWh/100 km incl. charging losses (Reichweite 335 km); single test vehicle |
| `offer.purchase_price_excl_vat_eur` | RESEARCH_UNVERIFIED | `33250.0` | `rw_evidence` `fields.purchase_price_excl_vat_eur.value` = `33250.0`; caveat: AT price via alfa-junior-at-elettrica; AT Richtpreis ab Werk inkl. NoVA 0% + 20% MwSt.; netto = brutto/1,2 wie im Dokument ausgewiesen (39.900/1,2 = 33.250,00) |
| `emissions.co2_wltp_gpkm` | RESEARCH_UNVERIFIED | `0` | `rw_evidence` `fields.emissions.co2_wltp_gpkm.value` = `0`; excerpt `BEV tailpipe CO2 = 0 g/km; convention per eea-2887803` |

## Sources (verified git-blob SHA-256 at the harness repo HEAD)

| Alias | File | Blob SHA-256 |
|---|---|---|
| `atlas` | `data/research/motor_atlas_mistral_b004_20261203.json` | `a81e96d5e0694d3009fdc923fbe28597b31c7183b9d96674ad04a8ff95876d30` |
| `rw_evidence` | `data/research/roadworthy/alfa-romeo.junior.elettrica_evidence_20261206.json` | `49a3f5f1f3ae9a15c1e3b482a8b43601a7b5ae0021e61c04f486d0c9602c6141` |

_TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION_
