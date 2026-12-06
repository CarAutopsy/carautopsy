# TCO engine trial ROADWORTHY_CITROEN_C3_ETANK_113_STANDARD_YOU_20261206

**TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION.** Every number below is a trial output from research-unverified inputs. It is not catalog data, not a published figure and must not be copied into any publication path.

## Header

| Item | Value |
|---|---|
| Trial date | 2026-12-06 |
| Pilot spec | `data/trials/roadworthy_citroen_c3_etank_113_standard_you_20261206.json` (blob SHA-256 `f8659d71fb9a5a0e02c65a615985c01118c3bc74953d1d3b3739c5e590181d75`) |
| Harness repo git SHA | `ed609972ada17915c07872a457a7d58ffe1710f6` |
| Scenario | first registration 2026-12-06 (SCENARIO), market AT, horizon from defaults pack |
| Boundary labels | TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION |
| Engine `roadworthy` | version 0.5.0, git `ed609972ada17915c07872a457a7d58ffe1710f6` (dirty), AT tax pack 1.2.0-draft (status draft), defaults 1.0.0 (5 y x 15000 km/y) |

Settled owner decisions in force (from the packs, not changed here): DE floor-once rounding; AT § 57a cost range UNSOURCED_DEFAULT 60.30/94/157.32; NoVA M1 under § 6 Abs. 2; EUR 15 re-inspection UNSOURCED_DEFAULT.

## Outcome summary

| Car | Trim | roadworthy: status | roadworthy: total EUR | roadworthy: per month EUR |
|---|---|---|---|---|
| YOU Elektro 113 Standard Range (Citroen C3) | YOU (catalogue record citroen.c3.etank.113-standard-you) | RAN | 13,331.55 | 222.19 |

## YOU Elektro 113 Standard Range (Citroen C3) (citroen-c3-etank-113-standard-you)

Trim: YOU (catalogue record citroen.c3.etank.113-standard-you). Selection: ADAC Autotest: Citroen e-C3 YOU (AT6525) provides exact/near-exact configuration data; AT price documented via citroen-c3-at-electromotor-113-standard-you; price tier per evidence artifact.

Engine `roadworthy` (0.5.0): RAN

| Cost line | EUR | Engine provenance | Labels |
|---|---:|---|---|
| nova | 0.00 | STATUTORY | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| motor_tax | 763.80 | STATUTORY | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| energy | 5,223.75 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| maintenance | 750.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| insurance | 4,500.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| tyres | 2,000.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| inspection | 94.00 | UNSOURCED_DEFAULT | TRIAL, RESEARCH_UNVERIFIED, NOT_FOR_PUBLICATION |
| **total (5 y)** | **13,331.55** | - | TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION |
| per month | 222.19 | - | TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION |
| per km (harness: total / (years x annual km)) | 0.1778 | - | TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION |

Coverage:

| Input | Status | Value | Citation / reason |
|---|---|---|---|
| `identity.powertrain` | RESEARCH_UNVERIFIED | `bev` | `rw_evidence` `fields.identity.powertrain.value` = `"bev"`; excerpt `BEV; enum resolved in the evidence artifact` |
| `identity.vehicle_class` | RESEARCH_UNVERIFIED | `M1` | `rw_evidence` `fields.identity.vehicle_class.value` = `"M1"`; excerpt `KFG M1; convention per pilot_set_v2 and eea-2887803` |
| `registration.first_registration_date` | SCENARIO | `2026-12-06` | task scenario parameter |
| `dimensions.max_permissible_mass_kg` | RESEARCH_UNVERIFIED | `1910` | `rw_evidence` `fields.dimensions.max_permissible_mass_kg.value` = `1910`; caveat: EXACT cross-check: ADAC test car 1.491+419 = 1.910 kg = AT-doc GVW 1.910 kg (same YOU configuration) |
| `dimensions.own_weight_kg` | RESEARCH_UNVERIFIED | `1491` | `rw_evidence` `fields.dimensions.own_weight_kg.value` = `1491`; owner ruling `OPERATION ROADWORTHY owner directive: manufacturer/club evidence closes gaps for conditional scenarios; VERIFIED claims remain blocked`; caveat: ADAC Leergewicht for the tested configuration; KDV 1967 Par. 1k equivalence open (foreign-MRO guard); analytical candidate, CONDITIONAL only. Motor-tax note: statutory formula, approximate input — amounts are scenario values. |
| `performance.electric_motor_continuous_power_w` | RESEARCH_UNVERIFIED | `53000` | `rw_evidence` `fields.performance.electric_motor_continuous_power_w.value` = `53000`; excerpt `AT price list Dauerleistung 53 kW (atlas) = ADAC 'Dauerleistung nach Fahrzeugschein 53 kW' (AT6525) ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€šÃ‚Â double-sourced` |
| `energy.consumption_wh_km.wltp_combined` | RESEARCH_UNVERIFIED | `168` | `rw_evidence` `fields.energy.consumption_wh_km.wltp_combined.value` = `168`; excerpt `ADAC main sheet 'Verbrauch pro 100 km (WLTP) 16,8 kWh' for the tested YOU (Motorvarianten columns 16,7/16,8; atlas WLTP empty)` |
| `energy.consumption_wh_km.real_world` | RESEARCH_UNVERIFIED | `199` | `rw_evidence` `fields.energy.consumption_wh_km.real_world.value` = `199`; caveat: ADAC Ecotest 19,9 kWh/100 km incl. charging losses (Reichweite 255 km); single test vehicle |
| `offer.purchase_price_excl_vat_eur` | RESEARCH_UNVERIFIED | `21466.67` | `rw_evidence` `fields.purchase_price_excl_vat_eur.value` = `21466.67`; caveat: AT price via citroen-c3-at-electromotor-113-standard-you; AT Listenpreis inkl. NoVA und 20% USt; netto as separate documented column (21.466,67 EUR); Paarbildung arithmetisch verifiziert |
| `emissions.co2_wltp_gpkm` | RESEARCH_UNVERIFIED | `0` | `rw_evidence` `fields.emissions.co2_wltp_gpkm.value` = `0`; excerpt `BEV tailpipe CO2 = 0 g/km; convention per eea-2887803` |

## Sources (verified git-blob SHA-256 at the harness repo HEAD)

| Alias | File | Blob SHA-256 |
|---|---|---|
| `atlas` | `data/research/motor_atlas_mistral_b005_20261203.json` | `14507f0262a0d733f48d47bf28e9fd04f0963bf7e1a99a2faaa0430ebf7057f0` |
| `rw_evidence` | `data/research/roadworthy/citroen.c3.etank.113-standard-you_evidence_20261206.json` | `3f473afc051b6a726d7ff1f0078abc5fec07768dff20a828b310e2435d108f86` |

_TRIAL / RESEARCH_UNVERIFIED / NOT_FOR_PUBLICATION_
