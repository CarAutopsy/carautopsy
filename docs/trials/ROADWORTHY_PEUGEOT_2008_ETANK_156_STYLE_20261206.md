# TCO engine trial ROADWORTHY_PEUGEOT_2008_ETANK_156_STYLE_20261206

**TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION.** Every number below is a trial output from research-unverified inputs. It is not catalog data, not a published figure and must not be copied into any publication path.

## Header

| Item | Value |
|---|---|
| Trial date | 2026-12-06 |
| Pilot spec | `data/trials/roadworthy_peugeot_2008_etank_156_style_20261206.json` (blob SHA-256 `b68f6dd81615af4c369f07959c86cf323cc29c2a4495a3d749bfbb95cb91e9be`) |
| Harness repo git SHA | `ed609972ada17915c07872a457a7d58ffe1710f6` |
| Scenario | first registration 2026-12-06 (SCENARIO), market AT, horizon from defaults pack |
| Boundary labels | TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION |
| Engine `roadworthy` | version 0.5.0, git `ed609972ada17915c07872a457a7d58ffe1710f6` (dirty), AT tax pack 1.2.0-draft (status draft), defaults 1.0.0 (5 y x 15000 km/y) |

Settled owner decisions in force (from the packs, not changed here): DE floor-once rounding; AT § 57a cost range UNSOURCED_DEFAULT 60.30/94/157.32; NoVA M1 under § 6 Abs. 2; EUR 15 re-inspection UNSOURCED_DEFAULT.

## Outcome summary

| Car | Trim | roadworthy: status | roadworthy: total EUR | roadworthy: per month EUR |
|---|---|---|---|---|
| STYLE Elektro 156 (Peugeot 2008) | STYLE (catalogue record peugeot.2008.etank.156-style) | RAN | 13,149.15 | 219.15 |

## STYLE Elektro 156 (Peugeot 2008) (peugeot-2008-etank-156-style)

Trim: STYLE (catalogue record peugeot.2008.etank.156-style). Selection: ADAC Autotest: Peugeot e-2008 156 GT (at6412) provides exact/near-exact configuration data; AT price documented via peugeot-2008-at-electromotor-156-style; price tier per evidence artifact.

Engine `roadworthy` (0.5.0): RAN

| Cost line | EUR | Engine provenance | Labels |
|---|---:|---|---|
| nova | 0.00 | STATUTORY | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| motor_tax | 1,106.40 | STATUTORY | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| energy | 4,698.75 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| maintenance | 750.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| insurance | 4,500.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| tyres | 2,000.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| inspection | 94.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| **total (5 y)** | **13,149.15** | - | TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION |
| per month | 219.15 | - | TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION |
| per km (harness: total / (years x annual km)) | 0.1753 | - | TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION |

Coverage:

| Input | Status | Value | Citation / reason |
|---|---|---|---|
| `identity.powertrain` | RESEARCH_UNVERIFIED | `bev` | `rw_evidence` `fields.identity.powertrain.value` = `"bev"`; excerpt `BEV; enum resolved in the evidence artifact` |
| `identity.vehicle_class` | RESEARCH_UNVERIFIED | `M1` | `rw_evidence` `fields.identity.vehicle_class.value` = `"M1"`; excerpt `KFG M1; convention per pilot_set_v2 and eea-2887803` |
| `registration.first_registration_date` | SCENARIO | `2026-12-06` | task scenario parameter |
| `dimensions.max_permissible_mass_kg` | RESEARCH_UNVERIFIED | `2030` | `rw_evidence` `fields.dimensions.max_permissible_mass_kg.value` = `2030`; caveat: Documented Leergewicht+Zuladung arithmetic (ADAC test car GT 1.623+407 = 2.030 kg); atlas GVW empty; single source Ã¢â‚¬â€ derived tier; AT atlas trim STYLE vs tested GT (same 115 kW/51 kWh powertrain; equipment delta documented) |
| `dimensions.own_weight_kg` | RESEARCH_UNVERIFIED | `1623` | `rw_evidence` `fields.dimensions.own_weight_kg.value` = `1623`; owner ruling `OPERATION ROADWORTHY owner directive: manufacturer/club evidence closes gaps for conditional scenarios; VERIFIED claims remain blocked`; caveat: ADAC Leergewicht for the tested configuration; KDV 1967 Par. 1k equivalence open (foreign-MRO guard); analytical candidate, CONDITIONAL only. Motor-tax note: statutory formula, approximate input — amounts are scenario values. |
| `performance.electric_motor_continuous_power_w` | RESEARCH_UNVERIFIED | `62000` | `rw_evidence` `fields.performance.electric_motor_continuous_power_w.value` = `62000`; excerpt `ADAC 'Dauerleistung nach Fahrzeugschein 62 kW' (at6412) for the 115 kW (156 PS) configuration Ã¢â‚¬â€ the T2 atlas gap filled from the registration-document lane` |
| `energy.consumption_wh_km.wltp_combined` | RESEARCH_UNVERIFIED | `155` | `rw_evidence` `fields.energy.consumption_wh_km.wltp_combined.value` = `155`; excerpt `ADAC Motorvarianten header-verified: columns 136 (100 kW, 16,0) vs 156 (115 kW, 15,5); tested 156 column = 15,5; atlas WLTP empty` |
| `energy.consumption_wh_km.real_world` | RESEARCH_UNVERIFIED | `179` | `rw_evidence` `fields.energy.consumption_wh_km.real_world.value` = `179`; caveat: ADAC Ecotest 17,9 kWh/100 km incl. charging losses (Reichweite 321 km); single test vehicle |
| `offer.purchase_price_excl_vat_eur` | RESEARCH_UNVERIFIED | `28750.0` | `rw_evidence` `fields.purchase_price_excl_vat_eur.value` = `28750.0`; caveat: AT price via peugeot-2008-at-electromotor-156-style; AT UPE brutto inkl. 20% MwSt und NoVA; zugehoeriger Nettopreis 28.750 EUR documented; arithmetische Pruefung netto x 1,2 = brutto bei NoVA 0% bestanden |
| `emissions.co2_wltp_gpkm` | RESEARCH_UNVERIFIED | `0` | `rw_evidence` `fields.emissions.co2_wltp_gpkm.value` = `0`; excerpt `BEV tailpipe CO2 = 0 g/km; convention per eea-2887803` |

## Sources (verified git-blob SHA-256 at the harness repo HEAD)

| Alias | File | Blob SHA-256 |
|---|---|---|
| `atlas` | `data/research/motor_atlas_mistral_b004_20261203.json` | `a81e96d5e0694d3009fdc923fbe28597b31c7183b9d96674ad04a8ff95876d30` |
| `rw_evidence` | `data/research/roadworthy/peugeot.2008.etank.156-style_evidence_20261206.json` | `72d3c39fff65a866cf5a7ac19c3f6dc2418a2840e45287c53d9a4a71e187e6ea` |

_TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION_
