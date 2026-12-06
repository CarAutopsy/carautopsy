# TCO engine trial ROADWORTHY_RENAULT_MEGANE_ETECH_220_LONG_RANGE_TECHNO_20261206

**TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION.** Every number below is a trial output from research-unverified inputs. It is not catalog data, not a published figure and must not be copied into any publication path.

## Header

| Item | Value |
|---|---|
| Trial date | 2026-12-06 |
| Pilot spec | `data/trials/roadworthy_renault_megane_etech_220_long_range_techno_20261206.json` (blob SHA-256 `26cae39c3de6da66cbe55c145c9cc9ed2c36addcf908e5a9f4c58ad520bbd0f6`) |
| Harness repo git SHA | `ed609972ada17915c07872a457a7d58ffe1710f6` |
| Scenario | first registration 2026-12-06 (SCENARIO), market AT, horizon from defaults pack |
| Boundary labels | TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION |
| Engine `roadworthy` | version 0.5.0, git `ed609972ada17915c07872a457a7d58ffe1710f6` (dirty), AT tax pack 1.2.0-draft (status draft), defaults 1.0.0 (5 y x 15000 km/y) |

Settled owner decisions in force (from the packs, not changed here): DE floor-once rounding; AT § 57a cost range UNSOURCED_DEFAULT 60.30/94/157.32; NoVA M1 under § 6 Abs. 2; EUR 15 re-inspection UNSOURCED_DEFAULT.

## Outcome summary

| Car | Trim | roadworthy: status | roadworthy: total EUR | roadworthy: per month EUR |
|---|---|---|---|---|
| Techno 220 (Renault Megane) | Techno (catalogue record renault.megane.etech.220-long-range-techno) | RAN | 13,673.40 | 227.89 |

## Techno 220 (Renault Megane) (renault-megane-etech-220-long-range-techno)

Trim: Techno (catalogue record renault.megane.etech.220-long-range-techno). Selection: ADAC Autotest: Renault Megane E-Tech Electric EV60 220hp Techno (at6222) provides exact/near-exact configuration data; AT price documented via megane-at-techno-electric-220; price tier per evidence artifact.

Engine `roadworthy` (0.5.0): RAN

| Cost line | EUR | Engine provenance | Labels |
|---|---:|---|---|
| nova | 0.00 | STATUTORY | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| motor_tax | 1,289.40 | STATUTORY | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| energy | 5,040.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| maintenance | 750.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| insurance | 4,500.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| tyres | 2,000.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| inspection | 94.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| **total (5 y)** | **13,673.40** | - | TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION |
| per month | 227.89 | - | TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION |
| per km (harness: total / (years x annual km)) | 0.1823 | - | TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION |

Coverage:

| Input | Status | Value | Citation / reason |
|---|---|---|---|
| `identity.powertrain` | RESEARCH_UNVERIFIED | `bev` | `rw_evidence` `fields.identity.powertrain.value` = `"bev"`; excerpt `BEV; enum resolved in the evidence artifact` |
| `identity.vehicle_class` | RESEARCH_UNVERIFIED | `M1` | `rw_evidence` `fields.identity.vehicle_class.value` = `"M1"`; excerpt `KFG M1; convention per pilot_set_v2 and eea-2887803` |
| `registration.first_registration_date` | SCENARIO | `2026-12-06` | task scenario parameter |
| `dimensions.max_permissible_mass_kg` | RESEARCH_UNVERIFIED | `2265` | `rw_evidence` `fields.dimensions.max_permissible_mass_kg.value` = `2265`; caveat: CONFLICT_PRESERVED: ADAC test car 1.783+375=2.158 kg vs AT-doc GVW 2.265 kg (~107 kg, measurement basis/generation); AT-market manufacturer document primary |
| `dimensions.own_weight_kg` | RESEARCH_UNVERIFIED | `1783` | `rw_evidence` `fields.dimensions.own_weight_kg.value` = `1783`; owner ruling `OPERATION ROADWORTHY owner directive: manufacturer/club evidence closes gaps for conditional scenarios; VERIFIED claims remain blocked`; caveat: ADAC Leergewicht for the tested configuration; KDV 1967 Par. 1k equivalence open (foreign-MRO guard); analytical candidate, CONDITIONAL only. Motor-tax note: statutory formula, approximate input — amounts are scenario values. |
| `performance.electric_motor_continuous_power_w` | RESEARCH_UNVERIFIED | `55000` | `rw_evidence` `fields.performance.electric_motor_continuous_power_w.value` = `55000`; excerpt `AT price list Dauerleistung 55 kW (b003) = ADAC 'Dauerleistung nach Fahrzeugschein 55 kW' (at6222) ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€šÃ‚Â double-sourced` |
| `energy.consumption_wh_km.wltp_combined` | RESEARCH_UNVERIFIED | `157` | `rw_evidence` `fields.energy.consumption_wh_km.wltp_combined.value` = `157`; excerpt `atlas b003 wltp 15,7 kWh/100 km (AT document)` |
| `energy.consumption_wh_km.real_world` | RESEARCH_UNVERIFIED | `192` | `rw_evidence` `fields.energy.consumption_wh_km.real_world.value` = `192`; caveat: ADAC Ecotest 19,2 kWh/100 km incl. charging losses (Reichweite 367 km); single test vehicle |
| `offer.purchase_price_excl_vat_eur` | RESEARCH_UNVERIFIED | `32075.0` | `rw_evidence` `fields.purchase_price_excl_vat_eur.value` = `32075.0`; caveat: AT price via megane-at-techno-electric-220; AT UPE brutto inkl. 20% MwSt, NoVA-Satz 0% laut Dokument; netto documented by the source |
| `emissions.co2_wltp_gpkm` | RESEARCH_UNVERIFIED | `0` | `rw_evidence` `fields.emissions.co2_wltp_gpkm.value` = `0`; excerpt `BEV tailpipe CO2 = 0 g/km; convention per eea-2887803` |

## Sources (verified git-blob SHA-256 at the harness repo HEAD)

| Alias | File | Blob SHA-256 |
|---|---|---|
| `atlas` | `data/research/motor_atlas_mistral_b003_20261203.json` | `2934639e3cd50e424951426fb9fba8c893592c90f07f07b2b15ec910e45ebaee` |
| `rw_evidence` | `data/research/roadworthy/renault.megane.etech.220-long-range-techno_evidence_20261206.json` | `1900378017513ddfa9f972b270dc1b829bbbcdfc86f6bc66409be1e2e6384819` |

_TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION_
