# TCO engine trial ROADWORTHY_RENAULT_R4_ETECH_150_TECHNO_20261206

**TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION.** Every number below is a trial output from research-unverified inputs. It is not catalog data, not a published figure and must not be copied into any publication path.

## Header

| Item | Value |
|---|---|
| Trial date | 2026-12-06 |
| Pilot spec | `data/trials/roadworthy_renault_r4_etech_150_techno_20261206.json` (blob SHA-256 `a1a8914c42143b5bab896fa4846b0e202c0f6489f0d9ed5f2cdd0b71d760bbcc`) |
| Harness repo git SHA | `ed609972ada17915c07872a457a7d58ffe1710f6` |
| Scenario | first registration 2026-12-06 (SCENARIO), market AT, horizon from defaults pack |
| Boundary labels | TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION |
| Engine `roadworthy` | version 0.5.0, git `ed609972ada17915c07872a457a7d58ffe1710f6` (dirty), AT tax pack 1.2.0-draft (status draft), defaults 1.0.0 (5 y x 15000 km/y) |

Settled owner decisions in force (from the packs, not changed here): DE floor-once rounding; AT § 57a cost range UNSOURCED_DEFAULT 60.30/94/157.32; NoVA M1 under § 6 Abs. 2; EUR 15 re-inspection UNSOURCED_DEFAULT.

## Outcome summary

| Car | Trim | roadworthy: status | roadworthy: total EUR | roadworthy: per month EUR |
|---|---|---|---|---|
| Techno 150 (Renault R4) | Techno (catalogue record renault.r4.etech.150-techno) | RAN | 12,998.10 | 216.64 |

## Techno 150 (Renault R4) (renault-r4-etech-150-techno)

Trim: Techno (catalogue record renault.r4.etech.150-techno). Selection: ADAC Autotest: Renault R4 E-Tech Electric 150 Comfort Range 52 kWh Iconic (at6541) provides exact/near-exact configuration data; AT price documented via r4-at-techno-electric-150; price tier per evidence artifact.

Engine `roadworthy` (0.5.0): RAN

| Cost line | EUR | Engine provenance | Labels |
|---|---:|---|---|
| nova | 0.00 | STATUTORY | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| motor_tax | 1,191.60 | STATUTORY | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| energy | 4,462.50 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| maintenance | 750.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| insurance | 4,500.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| tyres | 2,000.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| inspection | 94.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| **total (5 y)** | **12,998.10** | - | TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION |
| per month | 216.64 | - | TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION |
| per km (harness: total / (years x annual km)) | 0.1733 | - | TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION |

Coverage:

| Input | Status | Value | Citation / reason |
|---|---|---|---|
| `identity.powertrain` | RESEARCH_UNVERIFIED | `bev` | `rw_evidence` `fields.identity.powertrain.value` = `"bev"`; excerpt `BEV; enum resolved in the evidence artifact` |
| `identity.vehicle_class` | RESEARCH_UNVERIFIED | `M1` | `rw_evidence` `fields.identity.vehicle_class.value` = `"M1"`; excerpt `KFG M1; convention per pilot_set_v2 and eea-2887803` |
| `registration.first_registration_date` | SCENARIO | `2026-12-06` | task scenario parameter |
| `dimensions.max_permissible_mass_kg` | RESEARCH_UNVERIFIED | `1980` | `rw_evidence` `fields.dimensions.max_permissible_mass_kg.value` = `1980`; caveat: EXACT cross-check: ADAC test car 1.537+443 = 1.980 kg = AT-doc GVW 1.980 kg (same powertrain configuration; ADAC test trim is the German-market Iconic ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€šÃ‚Â equipment equivalent) |
| `dimensions.own_weight_kg` | RESEARCH_UNVERIFIED | `1537` | `rw_evidence` `fields.dimensions.own_weight_kg.value` = `1537`; owner ruling `OPERATION ROADWORTHY owner directive: manufacturer/club evidence closes gaps for conditional scenarios; VERIFIED claims remain blocked`; caveat: ADAC Leergewicht for the tested configuration; KDV 1967 Par. 1k equivalence open (foreign-MRO guard); analytical candidate, CONDITIONAL only. Motor-tax note: statutory formula, approximate input — amounts are scenario values. |
| `performance.electric_motor_continuous_power_w` | RESEARCH_UNVERIFIED | `78000` | `rw_evidence` `fields.performance.electric_motor_continuous_power_w.value` = `78000`; excerpt `AT price list Dauerleistung 78 kW (b003) = ADAC 'Dauerleistung nach Fahrzeugschein 78 kW' (at6541) ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€šÃ‚Â double-sourced` |
| `energy.consumption_wh_km.wltp_combined` | RESEARCH_UNVERIFIED | `151` | `rw_evidence` `fields.energy.consumption_wh_km.wltp_combined.value` = `151`; excerpt `atlas b003 wltp 15,1 = ADAC Motorvarianten 52-kWh column 15,1 (consistent)` |
| `energy.consumption_wh_km.real_world` | RESEARCH_UNVERIFIED | `170` | `rw_evidence` `fields.energy.consumption_wh_km.real_world.value` = `170`; caveat: ADAC Ecotest 17,0 kWh/100 km incl. charging losses (Reichweite 349 km); single test vehicle |
| `offer.purchase_price_excl_vat_eur` | RESEARCH_UNVERIFIED | `28991.67` | `rw_evidence` `fields.purchase_price_excl_vat_eur.value` = `28991.67`; caveat: AT price via r4-at-techno-electric-150; AT UPE brutto inkl. 20% MwSt, NoVA-Satz 0% laut Dokument; netto documented by the source |
| `emissions.co2_wltp_gpkm` | RESEARCH_UNVERIFIED | `0` | `rw_evidence` `fields.emissions.co2_wltp_gpkm.value` = `0`; excerpt `BEV tailpipe CO2 = 0 g/km; convention per eea-2887803` |

## Sources (verified git-blob SHA-256 at the harness repo HEAD)

| Alias | File | Blob SHA-256 |
|---|---|---|
| `atlas` | `data/research/motor_atlas_mistral_b003_20261203.json` | `2934639e3cd50e424951426fb9fba8c893592c90f07f07b2b15ec910e45ebaee` |
| `rw_evidence` | `data/research/roadworthy/renault.r4.etech.150-techno_evidence_20261206.json` | `949e097995b513a18a0847ef0317e32e152eef0939a9e429dd78439b63ccffb9` |

_TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION_
