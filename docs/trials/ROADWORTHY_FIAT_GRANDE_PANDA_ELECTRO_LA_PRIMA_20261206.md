# TCO engine trial ROADWORTHY_FIAT_GRANDE_PANDA_ELECTRO_LA_PRIMA_20261206

**TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION.** Every number below is a trial output from research-unverified inputs. It is not catalog data, not a published figure and must not be copied into any publication path.

## Header

| Item | Value |
|---|---|
| Trial date | 2026-12-06 |
| Pilot spec | `data/trials/roadworthy_fiat_grande_panda_electro_la_prima_20261206.json` (blob SHA-256 `19ca9d38b28753834ca5211600a200e4828786b2297b45347b774d011398e330`) |
| Harness repo git SHA | `ed609972ada17915c07872a457a7d58ffe1710f6` |
| Scenario | first registration 2026-12-06 (SCENARIO), market AT, horizon from defaults pack |
| Boundary labels | TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION |
| Engine `roadworthy` | version 0.5.0, git `ed609972ada17915c07872a457a7d58ffe1710f6` (dirty), AT tax pack 1.2.0-draft (status draft), defaults 1.0.0 (5 y x 15000 km/y) |

Settled owner decisions in force (from the packs, not changed here): DE floor-once rounding; AT § 57a cost range UNSOURCED_DEFAULT 60.30/94/157.32; NoVA M1 under § 6 Abs. 2; EUR 15 re-inspection UNSOURCED_DEFAULT.

## Outcome summary

| Car | Trim | roadworthy: status | roadworthy: total EUR | roadworthy: per month EUR |
|---|---|---|---|---|
| LA PRIMA Elektro (Fiat Grande Panda) | LA PRIMA (catalogue record fiat.grande-panda.electro.la-prima) | RAN | 13,418.70 | 223.65 |

## LA PRIMA Elektro (Fiat Grande Panda) (fiat-grande-panda-electro-la-prima)

Trim: LA PRIMA (catalogue record fiat.grande-panda.electro.la-prima). Selection: ADAC Autotest: Fiat Grande Panda Electric LA PRIMA 44 kWh (at6526) provides exact/near-exact configuration data; AT price documented via fiat-grande-panda-at-elektro-la-prima; price tier per evidence artifact.

Engine `roadworthy` (0.5.0): RAN

| Cost line | EUR | Engine provenance | Labels |
|---|---:|---|---|
| nova | 0.00 | STATUTORY | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| motor_tax | 877.20 | STATUTORY | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| energy | 5,197.50 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| maintenance | 750.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| insurance | 4,500.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| tyres | 2,000.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| inspection | 94.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| **total (5 y)** | **13,418.70** | - | TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION |
| per month | 223.65 | - | TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION |
| per km (harness: total / (years x annual km)) | 0.1789 | - | TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION |

Coverage:

| Input | Status | Value | Citation / reason |
|---|---|---|---|
| `identity.powertrain` | RESEARCH_UNVERIFIED | `bev` | `rw_evidence` `fields.identity.powertrain.value` = `"bev"`; excerpt `BEV; enum resolved in the evidence artifact` |
| `identity.vehicle_class` | RESEARCH_UNVERIFIED | `M1` | `rw_evidence` `fields.identity.vehicle_class.value` = `"M1"`; excerpt `KFG M1; convention per pilot_set_v2 and eea-2887803` |
| `registration.first_registration_date` | SCENARIO | `2026-12-06` | task scenario parameter |
| `dimensions.max_permissible_mass_kg` | RESEARCH_UNVERIFIED | `1985` | `rw_evidence` `fields.dimensions.max_permissible_mass_kg.value` = `1985`; caveat: Documented Leergewicht+Zuladung arithmetic (ADAC test car 1.554+431 = 1.985 kg); atlas GVW empty; single source ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€šÃ‚Â derived tier |
| `dimensions.own_weight_kg` | RESEARCH_UNVERIFIED | `1554` | `rw_evidence` `fields.dimensions.own_weight_kg.value` = `1554`; owner ruling `OPERATION ROADWORTHY owner directive: manufacturer/club evidence closes gaps for conditional scenarios; VERIFIED claims remain blocked`; caveat: ADAC Leergewicht for the tested configuration; KDV 1967 Par. 1k equivalence open (foreign-MRO guard); analytical candidate, CONDITIONAL only. Motor-tax note: statutory formula, approximate input — amounts are scenario values. |
| `performance.electric_motor_continuous_power_w` | RESEARCH_UNVERIFIED | `53000` | `rw_evidence` `fields.performance.electric_motor_continuous_power_w.value` = `53000`; excerpt `ADAC 'Dauerleistung nach Fahrzeugschein 53 kW' (at6526) ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€šÃ‚Â the T2 atlas gap filled from the registration-document lane` |
| `energy.consumption_wh_km.wltp_combined` | RESEARCH_UNVERIFIED | `168` | `rw_evidence` `fields.energy.consumption_wh_km.wltp_combined.value` = `168`; excerpt `ADAC Motorvarianten 'lt. Hersteller (WLTP) 16,8 kWh' (both columns); atlas WLTP empty` |
| `energy.consumption_wh_km.real_world` | RESEARCH_UNVERIFIED | `198` | `rw_evidence` `fields.energy.consumption_wh_km.real_world.value` = `198`; caveat: ADAC Ecotest 19,8 kWh/100 km incl. charging losses (Reichweite 253 km); single test vehicle |
| `offer.purchase_price_excl_vat_eur` | RESEARCH_UNVERIFIED | `23666.67` | `rw_evidence` `fields.purchase_price_excl_vat_eur.value` = `23666.67`; caveat: AT price via fiat-grande-panda-at-elektro-la-prima; AT Richtpreis inkl. NoVA, 20% MwSt., Frachtkosten; Elektro-Zeile 313.1SE.1.000 LA PRIMA: netto 23.666,67 EUR, brutto 28.400 EUR (Paarbildung exakt: 23.666,67 x 1,2 = 28.400); KORREKTUR: die im Atlas b007 vermerkte netto 19.400 gehoert zur Hybrid-LA-PRIMA-Zeile 325.1SK.1.000 (Kreuzzeilen-Kontamination im Atlas-Extrakt, per PDF-Verifikation fbcefbd04e96fa8bb2cbffcf4109fe222eec4890cbce850f5948fde9d9fef476 ausgeschlossen) |
| `emissions.co2_wltp_gpkm` | RESEARCH_UNVERIFIED | `0` | `rw_evidence` `fields.emissions.co2_wltp_gpkm.value` = `0`; excerpt `BEV tailpipe CO2 = 0 g/km; convention per eea-2887803` |

## Sources (verified git-blob SHA-256 at the harness repo HEAD)

| Alias | File | Blob SHA-256 |
|---|---|---|
| `atlas` | `data/research/motor_atlas_mistral_b007_20261204.json` | `c9be9a95ee36a4354a3dbb30d8066fb8930ea97ae26147e408a949302b650f97` |
| `rw_evidence` | `data/research/roadworthy/fiat.grande-panda.electro.la-prima_evidence_20261206.json` | `567cbaf443901d7cacf1e642f716e66a47829edbc878a9b56e2d6aeb353b9d13` |

_TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION_
