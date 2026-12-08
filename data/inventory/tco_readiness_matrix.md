# Configuration-Level TCO Readiness Matrix (R-INT-009)

Total configurations evaluated: **1299**
- **By segment:** `{'European commercial': 1102, 'Historical research': 186, 'Non-European research': 11}`
- **By readiness tier:** `{'NON_EU_OR_HISTORICAL_RESEARCH': 197, 'PARTIAL_MISSING_STATUTORY_FIELDS': 1043, 'TCO_READY_AT': 4, 'TCO_READY_AT_AND_DE': 3, 'TCO_READY_DE': 52}`
- **TCO-ready configurations by powertrain:** `{'BEV': 54, 'HEV': 4, 'ICE': 1}`

## Sample Ready & Blocked Configurations

| Config ID | Segment | Tier | AT Ready | DE Ready | Missing AT | Missing DE |
|---|---|---|---|---|---|---|
| `kia.ev3.sv.air-standard-range.suv.my2027.bev` | European commercial | `TCO_READY_AT_AND_DE` | True | True | — | — |
| `renault.r5.i.techno-150-comfort-range.hatchback.my2026.bev` | European commercial | `TCO_READY_AT` | True | False | — | de_eur_price |
| `renault.scenic.i.iconic-220-long-range.suv.my2026.bev` | European commercial | `TCO_READY_AT` | True | False | — | de_eur_price |
| `skoda.elroq.60.bev` | European commercial | `TCO_READY_AT_AND_DE` | True | True | — | — |
| `skoda.elroq.85.bev` | European commercial | `TCO_READY_AT` | True | False | — | de_eur_price |
| `tesla.model-3.highland.standard-rwd.my2023.bev` | European commercial | `TCO_READY_DE` | False | True | electric_continuous_power_kw, at_own_weight_kg | — |
| `tesla.model-y.juniper.standard-rwd.my2025.bev` | European commercial | `TCO_READY_AT_AND_DE` | True | True | — | — |
| `volkswagen.id-3.neo-e3.style-79-kwh.hatchback.my2026.bev` | European commercial | `TCO_READY_AT` | True | False | — | de_eur_price |
| `xpeng.g6.oct-2026-facelift.rwd-long-range.my2026.bev` | European commercial | `TCO_READY_DE` | False | True | at_eur_price, electric_continuous_power_kw, at_own_weight_kg | — |
| `xpeng.p7-plus.oct-2026.rwd-long-range.my2026.bev` | European commercial | `TCO_READY_DE` | False | True | electric_continuous_power_kw, at_own_weight_kg | — |
| `citroen.c3-aircross.elektro-113ps-extended-range.bev` | European commercial | `TCO_READY_DE` | False | True | at_eur_price, at_own_weight_kg | — |
| `citroen.c3-aircross.elektro-113ps-standard-range.bev` | European commercial | `TCO_READY_DE` | False | True | at_eur_price, at_own_weight_kg | — |
| `dacia.spring.ii-phase-2-neuer-spring.expression-electric-80.fwd.my2026.bev` | European commercial | `TCO_READY_DE` | False | True | electric_continuous_power_kw, at_own_weight_kg | — |
| `dacia.spring.ii-phase-2-neuer-spring.journey-electric-80.fwd.my2026.bev` | European commercial | `TCO_READY_DE` | False | True | electric_continuous_power_kw, at_own_weight_kg | — |
| `honda.civic.fl-11th-gen-facelift-my2026-2025-10-present.2-0-i-mmd-e-hev-elegance-sport-advance.fwd.my2026.hev` | European commercial | `TCO_READY_DE` | False | True | purchase_price_excl_vat_eur | — |
| `jaecoo.5.bev.bev` | European commercial | `TCO_READY_DE` | False | True | at_eur_price, electric_continuous_power_kw, at_own_weight_kg | — |
| `kia.ev6.cv-pe-2025-2026.air-62-9-kwh-rwd-125-kw.crossover-suv.my2026.bev` | European commercial | `TCO_READY_DE` | False | True | electric_continuous_power_kw, at_own_weight_kg | — |
| `kia.ev6.cv-pe-2025-2026.air-84-0-kwh-awd-239-kw.crossover-suv.my2026.bev` | European commercial | `TCO_READY_DE` | False | True | at_eur_price, electric_continuous_power_kw, at_own_weight_kg | — |
| `kia.ev6.cv-pe-2025-2026.air-84-0-kwh-rwd-168-kw.crossover-suv.my2026.bev` | European commercial | `TCO_READY_DE` | False | True | electric_continuous_power_kw, at_own_weight_kg | — |
| `kia.ev6.cv-pe-2025-2026.earth-63-0-kwh-rwd-125-kw.crossover-suv.my2026.bev` | European commercial | `TCO_READY_DE` | False | True | at_eur_price, electric_continuous_power_kw, at_own_weight_kg | — |
| `kia.ev6.cv-pe-2025-2026.gt-line-84-0-kwh-awd-239-kw.crossover-suv.my2026.bev` | European commercial | `TCO_READY_DE` | False | True | electric_continuous_power_kw, at_own_weight_kg | — |
| `kia.ev6.cv-pe-2025-2026.gt-line-84-0-kwh-rwd-168-kw.crossover-suv.my2026.bev` | European commercial | `TCO_READY_DE` | False | True | electric_continuous_power_kw, at_own_weight_kg | — |
| `kia.niro.sg2-2022-2026.core-titan-1-6-gdi-hybrid-101-5-kw.fwd.crossover-suv.my2026.hev` | European commercial | `TCO_READY_DE` | False | True | at_eur_price | — |
| `mercedes-benz.cla-200-elektrisch-mma-800v.standard.rwd.bev` | European commercial | `TCO_READY_DE` | False | True | at_eur_price, electric_continuous_power_kw, at_own_weight_kg | — |
| `mercedes-benz.cla-250-elektrisch-mma-800v.standard.rwd.bev` | European commercial | `TCO_READY_DE` | False | True | at_eur_price, electric_continuous_power_kw, at_own_weight_kg | — |
| `mercedes-benz.cla-350-4matic-elektrisch-mma-800v.standard.awd.bev` | European commercial | `TCO_READY_DE` | False | True | at_eur_price, electric_continuous_power_kw, at_own_weight_kg | — |
| `mg.mg3-hybrid.zp22-2024-2026.hybrid-143-kw-74-kw-ice.fwd.hatchback.my2026.hev` | European commercial | `TCO_READY_DE` | False | True | at_eur_price | — |
| `mg.mg3.zp22-2025-2026.1-5-petrol-5mt-85-kw.fwd.hatchback.my2026.ice` | European commercial | `TCO_READY_DE` | False | True | at_eur_price | — |
| `nissan.leaf.gen3-2026.advance-75-kwh.fwd.my2026.bev` | European commercial | `TCO_READY_DE` | False | True | electric_continuous_power_kw, at_own_weight_kg | — |
| `nissan.leaf.gen3-2026.engage-75-kwh.fwd.my2026.bev` | European commercial | `TCO_READY_DE` | False | True | at_eur_price, electric_continuous_power_kw, at_own_weight_kg | — |
| `nissan.leaf.gen3-2026.evolve-75-kwh.fwd.my2026.bev` | European commercial | `TCO_READY_DE` | False | True | electric_continuous_power_kw, at_own_weight_kg | — |
| `omoda.5-ev.b005-de-2026.exclusive-61-kwh.fwd.my2026.bev` | European commercial | `TCO_READY_DE` | False | True | at_eur_price, electric_continuous_power_kw, at_own_weight_kg | — |
| `peugeot.2008.elektro-156-51-kwh.bev` | European commercial | `TCO_READY_DE` | False | True | at_eur_price, at_own_weight_kg | — |
| `renault.megane.i-e-tech-elektrisch-seit-2022.techno-e-tech-elektrisch-220.fwd.bev` | European commercial | `TCO_READY_DE` | False | True | electric_continuous_power_kw, at_own_weight_kg | — |
| `renault.r4.i-e-tech-elektrisch-seit-2025.evolution-e-tech-elektrisch-120-urban-range.fwd.bev` | European commercial | `TCO_READY_DE` | False | True | electric_continuous_power_kw, at_own_weight_kg | — |
| `renault.r5.i-e-tech-elektrisch-seit-2024.evolution-e-tech-elektrisch-120-urban-range.fwd.bev` | European commercial | `TCO_READY_DE` | False | True | electric_continuous_power_kw, at_own_weight_kg | — |
| `renault.r5.i-e-tech-elektrisch-seit-2024.evolution-e-tech-elektrisch-120-urban-range.my2026.bev` | European commercial | `TCO_READY_DE` | False | True | at_eur_price, electric_continuous_power_kw, at_own_weight_kg | — |
| `skoda.elroq.rs.bev` | European commercial | `TCO_READY_DE` | False | True | at_eur_price, electric_continuous_power_kw, at_own_weight_kg | — |
| `skoda.enyaq.60-suv.bev` | European commercial | `TCO_READY_DE` | False | True | at_eur_price, at_own_weight_kg | — |
| `skoda.enyaq.coup-85-selection.bev` | European commercial | `TCO_READY_DE` | False | True | at_eur_price, at_own_weight_kg | — |
