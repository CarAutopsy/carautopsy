# TCO engine trial ROADWORTHY_PEUGEOT_208_ETANK_156_GT_EXCLUSIVE_20261206

**TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION.** Every number below is a trial output from research-unverified inputs. It is not catalog data, not a published figure and must not be copied into any publication path.

## Header

| Item | Value |
|---|---|
| Trial date | 2026-12-06 |
| Pilot spec | `data/trials/roadworthy_peugeot_208_etank_156_gt_exclusive_20261206.json` (blob SHA-256 `cf9f8e539fcfc2af5cf69937baa9f7cd860aa8c0b156017b404a7934de69e14c`) |
| Harness repo git SHA | `92aa7d5f8ce4613b2bc490ce896bef45f5fe5a79` |
| Scenario | first registration 2026-12-06 (SCENARIO), market AT, horizon from defaults pack |
| Boundary labels | TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION |
| Engine `roadworthy` | version 0.5.0, git `92aa7d5f8ce4613b2bc490ce896bef45f5fe5a79` (dirty), AT tax pack 1.2.0-draft (status draft), defaults 1.0.0 (5 y x 15000 km/y) |

Settled owner decisions in force (from the packs, not changed here): DE floor-once rounding; AT § 57a cost range UNSOURCED_DEFAULT 60.30/94/157.32; NoVA M1 under § 6 Abs. 2; EUR 15 re-inspection UNSOURCED_DEFAULT.

## Outcome summary

| Car | Trim | roadworthy: status | roadworthy: total EUR | roadworthy: per month EUR |
|---|---|---|---|---|
| GT EXCLUSIVE Elektro 156 (Peugeot 208) | GT EXCLUSIVE (catalogue record peugeot.208.etank.156-gt-exclusive) | RAN | 12,483.00 | 208.05 |

## GT EXCLUSIVE Elektro 156 (Peugeot 208) (peugeot-208-etank-156-gt-exclusive)

Trim: GT EXCLUSIVE (catalogue record peugeot.208.etank.156-gt-exclusive). Selection: ADAC Autotest: Peugeot e-208 156 GT (at6392) provides exact/near-exact configuration data; AT price documented via peugeot-208-at-electromotor-156-gt-exclusive; price tier per evidence artifact.

Engine `roadworthy` (0.5.0): RAN

| Cost line | EUR | Engine provenance | Labels |
|---|---:|---|---|
| nova | 0.00 | STATUTORY | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| motor_tax | 939.00 | STATUTORY | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| energy | 4,200.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| maintenance | 750.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| insurance | 4,500.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| tyres | 2,000.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| inspection | 94.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| **total (5 y)** | **12,483.00** | - | TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION |
| per month | 208.05 | - | TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION |
| per km (harness: total / (years x annual km)) | 0.1664 | - | TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION |

Coverage:

| Input | Status | Value | Citation / reason |
|---|---|---|---|
| `identity.powertrain` | RESEARCH_UNVERIFIED | `bev` | `rw_evidence` `fields.identity.powertrain.value` = `"bev"`; excerpt `BEV; enum resolved in the evidence artifact` |
| `identity.vehicle_class` | RESEARCH_UNVERIFIED | `M1` | `rw_evidence` `fields.identity.vehicle_class.value` = `"M1"`; excerpt `KFG M1; convention per pilot_set_v2 and eea-2887803` |
| `registration.first_registration_date` | SCENARIO | `2026-12-06` | task scenario parameter |
| `dimensions.max_permissible_mass_kg` | RESEARCH_UNVERIFIED | `1910` | `rw_evidence` `fields.dimensions.max_permissible_mass_kg.value` = `1910`; caveat: Documented Leergewicht+Zuladung arithmetic (ADAC test car 1.530+380 = 1.910 kg); atlas GVW empty; single source â€” derived tier |
| `dimensions.own_weight_kg` | RESEARCH_UNVERIFIED | `1530` | `rw_evidence` `fields.dimensions.own_weight_kg.value` = `1530`; owner ruling `OPERATION ROADWORTHY owner directive: manufacturer/club evidence closes gaps for conditional scenarios; VERIFIED claims remain blocked`; caveat: ADAC Leergewicht for the tested configuration; KDV 1967 Par. 1k equivalence open (foreign-MRO guard); analytical candidate, CONDITIONAL only. Motor-tax note: statutory formula, approximate input — amounts are scenario values. |
| `performance.electric_motor_continuous_power_w` | RESEARCH_UNVERIFIED | `62000` | `rw_evidence` `fields.performance.electric_motor_continuous_power_w.value` = `62000`; excerpt `ADAC 'Dauerleistung nach Fahrzeugschein 62 kW' (at6392) for the 115 kW (156 PS) configuration â€” the T2 atlas gap filled from the registration-document lane` |
| `energy.consumption_wh_km.wltp_combined` | RESEARCH_UNVERIFIED | `161` | `rw_evidence` `fields.energy.consumption_wh_km.wltp_combined.value` = `161`; excerpt `ADAC Motorvarianten 'lt. Hersteller (WLTP)' 16,1 kWh/100 km assigned to the 156 PS column (column-order reading; atlas WLTP empty â€” divergence risk documented)` |
| `energy.consumption_wh_km.real_world` | RESEARCH_UNVERIFIED | `160` | `rw_evidence` `fields.energy.consumption_wh_km.real_world.value` = `160`; caveat: ADAC Ecotest 16,0 kWh/100 km incl. charging losses (Reichweite 362 km); single test vehicle |
| `offer.purchase_price_excl_vat_eur` | RESEARCH_UNVERIFIED | `32600.0` | `rw_evidence` `fields.purchase_price_excl_vat_eur.value` = `32600.0`; caveat: AT price via peugeot-208-at-electromotor-156-gt-exclusive; AT UPE brutto inkl. 20% MwSt und NoVA; zugehoeriger Nettopreis 32.600 EUR documented; netto x 1,2 = brutto arithmetisch geprueft (NoVA 0%) |
| `emissions.co2_wltp_gpkm` | RESEARCH_UNVERIFIED | `0` | `rw_evidence` `fields.emissions.co2_wltp_gpkm.value` = `0`; excerpt `BEV tailpipe CO2 = 0 g/km; convention per eea-2887803` |

## Sources (verified git-blob SHA-256 at the harness repo HEAD)

| Alias | File | Blob SHA-256 |
|---|---|---|
| `atlas` | `data/research/motor_atlas_mistral_b004_20261203.json` | `a81e96d5e0694d3009fdc923fbe28597b31c7183b9d96674ad04a8ff95876d30` |
| `rw_evidence` | `data/research/roadworthy/peugeot.208.etank.156-gt-exclusive_evidence_20261206.json` | `5c08a75a65a3f085591f7cb240f604c311068418334db9d2d7fabbed945daa61` |

_TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION_
