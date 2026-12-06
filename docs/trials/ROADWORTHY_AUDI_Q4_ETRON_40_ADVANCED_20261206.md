# TCO engine trial ROADWORTHY_AUDI_Q4_ETRON_40_ADVANCED_20261206

**TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION.** Every number below is a trial output from research-unverified inputs. It is not catalog data, not a published figure and must not be copied into any publication path.

## Header

| Item | Value |
|---|---|
| Trial date | 2026-12-06 |
| Pilot spec | `data/trials/roadworthy_audi_q4_etron_40_advanced_20261206.json` (blob SHA-256 `177f0aa7acea84d1ac9277ce5a5b95d63527ac60c41ddde5b64e4731dadf0139`) |
| Harness repo git SHA | `ed609972ada17915c07872a457a7d58ffe1710f6` |
| Scenario | first registration 2026-12-06 (SCENARIO), market AT, horizon from defaults pack |
| Boundary labels | TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION |
| Engine `roadworthy` | version 0.5.0, git `ed609972ada17915c07872a457a7d58ffe1710f6` (dirty), AT tax pack 1.2.0-draft (status draft), defaults 1.0.0 (5 y x 15000 km/y) |

Settled owner decisions in force (from the packs, not changed here): DE floor-once rounding; AT § 57a cost range UNSOURCED_DEFAULT 60.30/94/157.32; NoVA M1 under § 6 Abs. 2; EUR 15 re-inspection UNSOURCED_DEFAULT.

## Outcome summary

| Car | Trim | roadworthy: status | roadworthy: total EUR | roadworthy: per month EUR |
|---|---|---|---|---|
| 40 Advanced (Audi Q4 e-tron) | 40 Advanced (catalogue record audi.q4-etron.40-advanced) | RAN | 14,877.00 | 247.95 |

## 40 Advanced (Audi Q4 e-tron) (audi-q4-etron-40-advanced)

Trim: 40 Advanced (catalogue record audi.q4-etron.40-advanced). Selection: ADAC Autotest: Audi Q4 40 e-tron Advanced (AT6591) provides exact/near-exact configuration data; AT price documented via q4-etron-at-bev-204; price tier per evidence artifact.

Engine `roadworthy` (0.5.0): RAN

| Cost line | EUR | Engine provenance | Labels |
|---|---:|---|---|
| nova | 0.00 | STATUTORY | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| motor_tax | 1,968.00 | STATUTORY | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| energy | 5,565.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| maintenance | 750.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| insurance | 4,500.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| tyres | 2,000.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| inspection | 94.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| **total (5 y)** | **14,877.00** | - | TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION |
| per month | 247.95 | - | TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION |
| per km (harness: total / (years x annual km)) | 0.1984 | - | TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION |

Coverage:

| Input | Status | Value | Citation / reason |
|---|---|---|---|
| `identity.powertrain` | RESEARCH_UNVERIFIED | `bev` | `rw_evidence` `fields.identity.powertrain.value` = `"bev"`; excerpt `BEV; enum resolved in the evidence artifact` |
| `identity.vehicle_class` | RESEARCH_UNVERIFIED | `M1` | `rw_evidence` `fields.identity.vehicle_class.value` = `"M1"`; excerpt `KFG M1; convention per pilot_set_v2 and eea-2887803` |
| `registration.first_registration_date` | SCENARIO | `2026-12-06` | task scenario parameter |
| `dimensions.max_permissible_mass_kg` | RESEARCH_UNVERIFIED | `2540` | `rw_evidence` `fields.dimensions.max_permissible_mass_kg.value` = `2540`; caveat: Documented Leergewicht+Zuladung arithmetic (ADAC test car Advanced 2.035+505 = 2.540 kg); atlas GVW empty; single source Ã¢â‚¬â€ derived tier |
| `dimensions.own_weight_kg` | RESEARCH_UNVERIFIED | `2035` | `rw_evidence` `fields.dimensions.own_weight_kg.value` = `2035`; owner ruling `OPERATION ROADWORTHY owner directive: manufacturer/club evidence closes gaps for conditional scenarios; VERIFIED claims remain blocked`; caveat: ADAC Leergewicht for the tested configuration; KDV 1967 Par. 1k equivalence open (foreign-MRO guard); analytical candidate, CONDITIONAL only. Motor-tax note: statutory formula, approximate input — amounts are scenario values. |
| `performance.electric_motor_continuous_power_w` | RESEARCH_UNVERIFIED | `70000` | `rw_evidence` `fields.performance.electric_motor_continuous_power_w.value` = `70000`; excerpt `ADAC 'Dauerleistung laut 70 kW' (AT6591) for the 150 kW (204 PS) configuration Ã¢â‚¬â€ the T2 atlas gap filled from the registration-document lane` |
| `energy.consumption_wh_km.wltp_combined` | RESEARCH_UNVERIFIED | `166` | `rw_evidence` `fields.energy.consumption_wh_km.wltp_combined.value` = `166`; excerpt `ADAC main sheet 'Verbrauch pro 100 km (WLTP) 16,6 kWh' for the tested Q4 40; atlas WLTP empty` |
| `energy.consumption_wh_km.real_world` | RESEARCH_UNVERIFIED | `212` | `rw_evidence` `fields.energy.consumption_wh_km.real_world.value` = `212`; caveat: ADAC 'Autotest-Verbrauch 21,2 kWh/100 km inklusive der Ladeverluste' (AT6591) Ã¢â‚¬â€ heavy real-world consumer, disclosed; single test vehicle |
| `offer.purchase_price_excl_vat_eur` | RESEARCH_UNVERIFIED | `40563.33` | `rw_evidence` `fields.purchase_price_excl_vat_eur.value` = `40563.33`; caveat: AT price via q4-etron-at-bev-204; audi.at Web-Preisliste 'Preis ab EUR 48.676,00' brutto (Beobachtung 2026-12-04); netto derived (brutto/1,2 = 40.563,33, NoVA 0% laut NoVA-Spalte wortgetreu 'Audi Q4 e-tron ab 0%'); netto NOT printed Ã¢â‚¬â€ derived/approximate tier |
| `emissions.co2_wltp_gpkm` | RESEARCH_UNVERIFIED | `0` | `rw_evidence` `fields.emissions.co2_wltp_gpkm.value` = `0`; excerpt `BEV tailpipe CO2 = 0 g/km; convention per eea-2887803` |

## Sources (verified git-blob SHA-256 at the harness repo HEAD)

| Alias | File | Blob SHA-256 |
|---|---|---|
| `atlas` | `data/research/motor_atlas_mistral_b013_20261204.json` | `0145fa171ce3c76ff49bee273ff16c52ac27650f2a6e3c1577673e0b4b36b168` |
| `rw_evidence` | `data/research/roadworthy/audi.q4-etron.40-advanced_evidence_20261206.json` | `eb2469a2d570cbac82af5c9fb508747a7e44f66a8819c45eb696dc8a0eaa47e4` |

_TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION_
