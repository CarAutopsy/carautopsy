# TCO engine trial ROADWORTHY_BMW_IX1_XDRIVE30_20261206

**TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION.** Every number below is a trial output from research-unverified inputs. It is not catalog data, not a published figure and must not be copied into any publication path.

## Header

| Item | Value |
|---|---|
| Trial date | 2026-12-06 |
| Pilot spec | `data/trials/roadworthy_bmw_ix1_xdrive30_20261206.json` (blob SHA-256 `ac68bf0e99e1e8e9d8238b322cc19ed9cfdda0bcf6f8ecd008093dafd6ea8e58`) |
| Harness repo git SHA | `ed609972ada17915c07872a457a7d58ffe1710f6` |
| Scenario | first registration 2026-12-06 (SCENARIO), market AT, horizon from defaults pack |
| Boundary labels | TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION |
| Engine `roadworthy` | version 0.5.0, git `ed609972ada17915c07872a457a7d58ffe1710f6` (dirty), AT tax pack 1.2.0-draft (status draft), defaults 1.0.0 (5 y x 15000 km/y) |

Settled owner decisions in force (from the packs, not changed here): DE floor-once rounding; AT § 57a cost range UNSOURCED_DEFAULT 60.30/94/157.32; NoVA M1 under § 6 Abs. 2; EUR 15 re-inspection UNSOURCED_DEFAULT.

## Outcome summary

| Car | Trim | roadworthy: status | roadworthy: total EUR | roadworthy: per month EUR |
|---|---|---|---|---|
| xDrive30 (BMW iX1) | xDrive30 (catalogue record bmw.ix1.xdrive30) | RAN | 15,069.75 | 251.16 |

## xDrive30 (BMW iX1) (bmw-ix1-xdrive30)

Trim: xDrive30 (catalogue record bmw.ix1.xdrive30). Selection: ADAC Autotest: BMW iX1 xDrive30 (at6312) provides exact/near-exact configuration data; AT price documented via ix1-at-bev-306; price tier per evidence artifact.

Engine `roadworthy` (0.5.0): RAN

| Cost line | EUR | Engine provenance | Labels |
|---|---:|---|---|
| nova | 0.00 | STATUTORY | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| motor_tax | 2,502.00 | STATUTORY | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| energy | 5,223.75 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| maintenance | 750.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| insurance | 4,500.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| tyres | 2,000.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| inspection | 94.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| **total (5 y)** | **15,069.75** | - | TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION |
| per month | 251.16 | - | TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION |
| per km (harness: total / (years x annual km)) | 0.2009 | - | TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION |

Coverage:

| Input | Status | Value | Citation / reason |
|---|---|---|---|
| `identity.powertrain` | RESEARCH_UNVERIFIED | `bev` | `rw_evidence` `fields.identity.powertrain.value` = `"bev"`; excerpt `BEV; enum resolved in the evidence artifact` |
| `identity.vehicle_class` | RESEARCH_UNVERIFIED | `M1` | `rw_evidence` `fields.identity.vehicle_class.value` = `"M1"`; excerpt `KFG M1; convention per pilot_set_v2 and eea-2887803` |
| `registration.first_registration_date` | SCENARIO | `2026-12-06` | task scenario parameter |
| `dimensions.max_permissible_mass_kg` | RESEARCH_UNVERIFIED | `2580` | `rw_evidence` `fields.dimensions.max_permissible_mass_kg.value` = `2580`; caveat: Documented Leergewicht+Zuladung arithmetic (ADAC test car 2.085+495 = 2.580 kg); atlas GVW empty; single source Ã¢â‚¬â€ derived tier; xDrive30 is the ONLY electric iX1 variant (ADAC) Ã¢â‚¬â€ exact configuration match |
| `dimensions.own_weight_kg` | RESEARCH_UNVERIFIED | `2085` | `rw_evidence` `fields.dimensions.own_weight_kg.value` = `2085`; owner ruling `OPERATION ROADWORTHY owner directive: manufacturer/club evidence closes gaps for conditional scenarios; VERIFIED claims remain blocked`; caveat: ADAC Leergewicht for the tested configuration; KDV 1967 Par. 1k equivalence open (foreign-MRO guard); analytical candidate, CONDITIONAL only. Motor-tax note: statutory formula, approximate input — amounts are scenario values. |
| `performance.electric_motor_continuous_power_w` | RESEARCH_UNVERIFIED | `94000` | `rw_evidence` `fields.performance.electric_motor_continuous_power_w.value` = `94000`; excerpt `ADAC 'Dauerleistung nach Fahrzeugschein 94 kW' (at6312) for the xDrive30 Ã¢â‚¬â€ the T2 atlas gap filled from the registration-document lane` |
| `energy.consumption_wh_km.wltp_combined` | RESEARCH_UNVERIFIED | `171` | `rw_evidence` `fields.energy.consumption_wh_km.wltp_combined.value` = `171`; excerpt `ADAC main sheet 'Verbrauch pro 100 km (WLTP) 17,1 kWh' for the tested xDrive30; atlas wltp 15,6 deviates Ã¢â‚¬â€ CONFLICT_PRESERVED (atlas value likely a different-spec extraction; ADAC main sheet is the tested configuration)` |
| `energy.consumption_wh_km.real_world` | RESEARCH_UNVERIFIED | `199` | `rw_evidence` `fields.energy.consumption_wh_km.real_world.value` = `199`; caveat: ADAC Ecotest 19,9 kWh/100 km incl. charging losses (Reichweite 377 km); single test vehicle |
| `offer.purchase_price_excl_vat_eur` | RESEARCH_UNVERIFIED | `47330.0` | `rw_evidence` `fields.purchase_price_excl_vat_eur.value` = `47330.0`; caveat: AT price via ix1-at-bev-306; BMW AT PDF-Preisliste: Listenpreis exkl. MwSt. und NoVA 47.330,00 EUR (netto documented by the source); brutto derived (47.330 x 1,2 = 56.796, NoVA-Spalte wortgetreu 0%) |
| `emissions.co2_wltp_gpkm` | RESEARCH_UNVERIFIED | `0` | `rw_evidence` `fields.emissions.co2_wltp_gpkm.value` = `0`; excerpt `BEV tailpipe CO2 = 0 g/km; convention per eea-2887803` |

## Sources (verified git-blob SHA-256 at the harness repo HEAD)

| Alias | File | Blob SHA-256 |
|---|---|---|
| `atlas` | `data/research/motor_atlas_mistral_b014_20261204.json` | `f4a3a99b1449eb9ee4fc661fbb53702b3740ad9df9d1e01fc3bd3eaa3d7da51c` |
| `rw_evidence` | `data/research/roadworthy/bmw.ix1.xdrive30_evidence_20261206.json` | `bf710bd1180a08002de201d22de019afb719214c92288709f8a20e1f405d9fd3` |

_TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION_
