# Configuration-Level TCO Readiness Matrix (R-INT-009)

Total configurations evaluated: **1105**
- **By segment:** `{'European commercial': 966, 'Historical research': 128, 'Non-European research': 11}`
- **By readiness tier:** `{'NON_EU_OR_HISTORICAL_RESEARCH': 139, 'PARTIAL_MISSING_STATUTORY_FIELDS': 940, 'TCO_READY_AT': 6, 'TCO_READY_AT_AND_DE': 1, 'TCO_READY_DE': 19}`
- **TCO-ready configurations by powertrain:** `{'BEV': 26}`

## Sample Ready & Blocked Configurations

| Config ID | Segment | Tier | AT Ready | DE Ready | Missing AT | Missing DE |
|---|---|---|---|---|---|---|
| `kia.ev3.sv.air-standard-range.suv.my2027.bev` | European commercial | `TCO_READY_AT` | True | False | — | de_eur_price |
| `renault.r5.i.techno-150-comfort-range.hatchback.my2026.bev` | European commercial | `TCO_READY_AT` | True | False | — | de_eur_price |
| `renault.scenic.i.iconic-220-long-range.suv.my2026.bev` | European commercial | `TCO_READY_AT` | True | False | — | de_eur_price |
| `skoda.elroq.60.bev` | European commercial | `TCO_READY_AT` | True | False | — | de_eur_price |
| `skoda.elroq.85.bev` | European commercial | `TCO_READY_AT` | True | False | — | de_eur_price |
| `tesla.model-3.highland.standard-rwd.my2023.bev` | European commercial | `TCO_READY_DE` | False | True | electric_continuous_power_kw, at_own_weight_kg | — |
| `tesla.model-y.juniper.standard-rwd.my2025.bev` | European commercial | `TCO_READY_AT_AND_DE` | True | True | — | — |
| `volkswagen.id-3.neo-e3.style-79-kwh.hatchback.my2026.bev` | European commercial | `TCO_READY_AT` | True | False | — | de_eur_price |
| `xpeng.g6.oct-2026-facelift.rwd-long-range.my2026.bev` | European commercial | `TCO_READY_DE` | False | True | at_eur_price, electric_continuous_power_kw, at_own_weight_kg | — |
| `xpeng.p7-plus.oct-2026.rwd-long-range.my2026.bev` | European commercial | `TCO_READY_DE` | False | True | electric_continuous_power_kw, at_own_weight_kg | — |
| `dacia.spring.ii-phase-2-neuer-spring.expression-electric-80.fwd.my2026.bev` | European commercial | `TCO_READY_DE` | False | True | electric_continuous_power_kw, at_own_weight_kg | — |
| `dacia.spring.ii-phase-2-neuer-spring.journey-electric-80.fwd.my2026.bev` | European commercial | `TCO_READY_DE` | False | True | electric_continuous_power_kw, at_own_weight_kg | — |
| `xpeng.g6.oct-2026-facelift.awd-performance.my2026.bev` | European commercial | `TCO_READY_DE` | False | True | at_eur_price, electric_continuous_power_kw, at_own_weight_kg | — |
| `xpeng.g6.oct-2026-facelift.rwd-standard-range.my2026.bev` | European commercial | `TCO_READY_DE` | False | True | electric_continuous_power_kw, at_own_weight_kg | — |
| `xpeng.g9.oct-2026-facelift.awd-performance.my2026.bev` | European commercial | `TCO_READY_DE` | False | True | at_eur_price, electric_continuous_power_kw, at_own_weight_kg | — |
| `xpeng.g9.oct-2026-facelift.rwd-long-range.my2026.bev` | European commercial | `TCO_READY_DE` | False | True | at_eur_price, electric_continuous_power_kw, at_own_weight_kg | — |
| `xpeng.g9.oct-2026-facelift.rwd-standard-range.my2026.bev` | European commercial | `TCO_READY_DE` | False | True | electric_continuous_power_kw, at_own_weight_kg | — |
| `xpeng.l03.d03v.long-range.rwd.my2026.bev` | European commercial | `TCO_READY_DE` | False | True | at_eur_price, electric_continuous_power_kw, at_own_weight_kg | — |
| `xpeng.l03.d03v.performance-ultra.awd.my2026.bev` | European commercial | `TCO_READY_DE` | False | True | at_eur_price, electric_continuous_power_kw, at_own_weight_kg | — |
| `xpeng.l03.d03v.performance.awd.my2026.bev` | European commercial | `TCO_READY_DE` | False | True | at_eur_price, electric_continuous_power_kw, at_own_weight_kg | — |
| `xpeng.l03.d03v.standard-range.rwd.my2026.bev` | European commercial | `TCO_READY_DE` | False | True | electric_continuous_power_kw, at_own_weight_kg | — |
| `xpeng.p7-plus.oct-2026.awd-performance.my2026.bev` | European commercial | `TCO_READY_DE` | False | True | electric_continuous_power_kw, at_own_weight_kg | — |
| `xpeng.p7-plus.oct-2026.rwd-standard-range.my2026.bev` | European commercial | `TCO_READY_DE` | False | True | electric_continuous_power_kw, at_own_weight_kg | — |
| `xpeng.x9.h93aevr.long-range-fwd.my2026.bev` | European commercial | `TCO_READY_DE` | False | True | electric_continuous_power_kw, at_own_weight_kg | — |
| `xpeng.x9.h93aevr.performance-awd.my2026.bev` | European commercial | `TCO_READY_DE` | False | True | electric_continuous_power_kw, at_own_weight_kg | — |
| `xpeng.x9.h93aevr.standard-range-fwd.my2026.bev` | European commercial | `TCO_READY_DE` | False | True | electric_continuous_power_kw, at_own_weight_kg | — |
| `abarth.500e.cabrio-elettrica-42-2-kwh.elektrizitaet` | European commercial | `PARTIAL_MISSING_STATUTORY_FIELDS` | False | False | supported_powertrain | de_eur_price, supported_powertrain |
| `abarth.500e.hatchback-elettrica-42-2-kwh.elektrizitaet` | European commercial | `PARTIAL_MISSING_STATUTORY_FIELDS` | False | False | supported_powertrain | de_eur_price, supported_powertrain |
| `abarth.500e.turismo-cabrio-elettrica-42-2-kwh.elektrizitaet` | European commercial | `PARTIAL_MISSING_STATUTORY_FIELDS` | False | False | supported_powertrain | de_eur_price, supported_powertrain |
| `abarth.500e.turismo-hatchback-elettrica-42-2-kwh.elektrizitaet` | European commercial | `PARTIAL_MISSING_STATUTORY_FIELDS` | False | False | supported_powertrain | de_eur_price, supported_powertrain |
| `abarth.600e.competizione-elettrica-54-kwh.elektrizitaet` | European commercial | `PARTIAL_MISSING_STATUTORY_FIELDS` | False | False | supported_powertrain | de_eur_price, supported_powertrain |
| `abarth.600e.turismo-elettrica-54-kwh.elektrizitaet` | European commercial | `PARTIAL_MISSING_STATUTORY_FIELDS` | False | False | supported_powertrain | de_eur_price, supported_powertrain |
| `alfa-romeo.giulia.quadrifoglio-oro-quadrifoglio-oro-2-9-v6-bi-turbo-382-kw-520-ps.rwd.ice-petrol` | European commercial | `PARTIAL_MISSING_STATUTORY_FIELDS` | False | False | at_eur_price, fuel_consumption_l_100km, co2_wltp_gpkm | fuel_consumption_l_100km, co2_wltp_gpkm, engine_displacement_cm3 |
| `alfa-romeo.giulia.quadrifoglio-quadrifoglio-2-9-v6-bi-turbo-382-kw-520-ps.rwd.ice-petrol` | European commercial | `PARTIAL_MISSING_STATUTORY_FIELDS` | False | False | at_eur_price, fuel_consumption_l_100km, co2_wltp_gpkm | fuel_consumption_l_100km, co2_wltp_gpkm, engine_displacement_cm3 |
| `alfa-romeo.junior.elettrica-115-kw-156-ps.my2026.elektrizitaet` | European commercial | `PARTIAL_MISSING_STATUTORY_FIELDS` | False | False | at_eur_price, supported_powertrain | supported_powertrain |
| `alfa-romeo.junior.elettrica-280-veloce-207-kw-280-ps.my2026.elektrizitaet` | European commercial | `PARTIAL_MISSING_STATUTORY_FIELDS` | False | False | at_eur_price, supported_powertrain | supported_powertrain |
| `alfa-romeo.junior.elettrica-54-kwh-115-kw-156-ps.elektrizitaet` | European commercial | `PARTIAL_MISSING_STATUTORY_FIELDS` | False | False | supported_powertrain | de_eur_price, supported_powertrain |
| `alfa-romeo.junior.elettrica-veloce-207-kw-280-ps.elektrizitaet` | European commercial | `PARTIAL_MISSING_STATUTORY_FIELDS` | False | False | supported_powertrain | de_eur_price, supported_powertrain |
| `alfa-romeo.junior.ibrida-1-2-fwd-e-dct6.ice-petrol` | European commercial | `PARTIAL_MISSING_STATUTORY_FIELDS` | False | False | fuel_consumption_l_100km, combustion_power_kw, co2_wltp_gpkm, purchase_price_excl_vat_eur | de_eur_price, fuel_consumption_l_100km, co2_wltp_gpkm, engine_displacement_cm3 |
| `alfa-romeo.junior.ibrida-107-kw-145-ps-fwd.my2026.ice-petrol` | European commercial | `PARTIAL_MISSING_STATUTORY_FIELDS` | False | False | at_eur_price, fuel_consumption_l_100km, co2_wltp_gpkm | fuel_consumption_l_100km, co2_wltp_gpkm, engine_displacement_cm3 |
