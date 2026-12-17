# ROSETTA R-INT-081 — Independent Audit & Ingestion of v15 Wave 1 (Batches 1–5)

- **Source branch / commit:** `origin/audit/v15-wave1-staged` @ `a3345017397caf059f714f5c2026af3d03a4c696`
- **Target base:** `origin/main` @ `4435f84b` (PR #505)
- **Provenance tag:** `R-INT-081:V15_WAVE1_BATCH1_5_ADAC` (`ROSETTA_R_INT_081`)
- **Audit date:** 2026-12-17
- **Result:** 30 / 30 staged BEV rows live-verified (`200 OK` against ADAC & AutoBild); **51 spec fields** and **7 DE gross list prices** ingested; **5 remapping/hold guards** applied so no existing higher-precision or newer market prices/specs were overwritten.

## Readiness Impact (`tco_readiness_matrix.json`)

| Tier | Before (`origin/main`) | After (`R-INT-081`) | Delta |
|---|---:|---:|---:|
| `TCO_READY_AT_AND_DE` | 33 | 45 | +12 |
| `TCO_READY_AT` | 0 | 4 | +4 |
| `TCO_READY_DE` | 168 | 170 | +2 |
| `PARTIAL_MISSING_STATUTORY_FIELDS` | 918 | 900 | -18 |
| `NON_EU_OR_HISTORICAL_RESEARCH` | 197 | 197 | 0 |

## SQLite (`data/inventory/carautopsy.db`) Counts

- `configurations`: 1,316
- `spec_assertions`: 4,264 → 4,315 (+51)
- `market_observations`: 1,178 → 1,185 (+7)
- `quarantine_notices`: 673 · `conflicts`: 73

## Row-by-Row Audit & Mapping Table (30 Rows)

| # | Batch | Staged Make / Model / Variant | Target `config_id` | Ingested Fields | Held / Guard Notes |
|---:|---|---|---|---|---|
| 1 | B1 | audi / A6 / Avant e-tron performance | `audi.a6.avant-e-tron-performance.bev` | `electric_continuous_power_kw=120.0` | — |
| 2 | B1 | cupra / Born / e-Boost (58 kWh) | `cupra.born.e-boost-58-kwh.bev` | `at_own_weight_kg=1765.0`, `gross_vehicle_weight_kg=2290.0` | EU 1840 - 75 = 1765 |
| 3 | B1 | dacia / Spring / Expression Electric 45 | `dacia.spring.expression-electric-45.bev` | `wltp_consumption_kwh_100km=14.1`, `gross_vehicle_weight_kg=1315.0` | Combined WLTP 14.1 verified |
| 4 | B1 | mercedes-benz / GLC Electric / GLC 300 4MATIC | `mercedes-benz.glc-electric-250-300-4matic-400-4matic.glc-300-4matic.bev` | `de_eur_price=68306.0` | AutoBild Dec 2026 |
| 5 | B1 | mercedes-benz / GLC Electric / GLC 400 4MATIC | `mercedes-benz.glc-electric-250-300-4matic-400-4matic.glc-400-4matic.bev` | `de_eur_price=72471.0` | — |
| 6 | B1 | peugeot / E-308 SW / SW Elektro 156 | `peugeot.e-308-sw.p52-facelift.sw-elektro-156-55-4-kwh.fwd.estate-station-wagon.my2026.bev` | `de_eur_price=43635.0` | — |
| 7 | B1 | smart / #1 / Pure | `smart.1.pure.bev` | `electric_continuous_power_kw=75.0` | — |
| 8 | B2 | cupra / Born / VZ | `cupra.born.vz.bev` | `at_own_weight_kg=1929.0`, `gross_vehicle_weight_kg=2430.0` | EU 2004 - 75 = 1929 |
| 9 | B2 | mini / Cooper / E Classic Trim | `mini.cooper.e-classic-trim.bev` | `at_own_weight_kg=1540.0`, `gross_vehicle_weight_kg=1990.0`, `electric_continuous_power_kw=55.0` | EU 1615 - 75 = 1540 |
| 10 | B2 | fiat / 600e / LaPrima | `fiat.600e.laprima.bev` | `de_eur_price=36990.0`, `gross_vehicle_weight_kg=2025.0`, `electric_continuous_power_kw=62.0` | — |
| 11 | B2 | fiat / 600e / 600 Elektro ICON | `fiat.600e.600-elektro-icon.bev` | `gross_vehicle_weight_kg=2025.0` | — |
| 12 | B2 | fiat / 600e / 600 Elektro POP | `fiat.600e.600-elektro-pop.bev` | `gross_vehicle_weight_kg=2025.0` | — |
| 13 | B3 | smart / #1 / Brabus | `smart.1.brabus.bev` | `electric_continuous_power_kw=116.0` | — |
| 14 | B3 | smart / #5 / BRABUS | `smart.5.brabus.awd.my2026.bev` | `electric_continuous_power_kw=140.0` | — |
| 15 | B3 | opel / Corsa Electric / Yes (51 kWh, 156 PS) | `opel.corsa.electric-156-ps-115-kw.bev` | `at_own_weight_kg=1394.0`, `gross_vehicle_weight_kg=1920.0`, `electric_continuous_power_kw=62.0` | Mapped from `Corsa Electric` |
| 16 | B3 | leapmotor / C10 / Style | `leapmotor.c10.life-pro-69-9-kwh.bev` | `at_own_weight_kg=1905.0`, `gross_vehicle_weight_kg=2460.0`, `electric_continuous_power_kw=80.0` | **Remapped** (`Pro Life` 160 kW); **HOLD** `de_eur_price=37600` (main has newer `38600.0`) |
| 17 | B3 | leapmotor / C10 / Design ProMax | `leapmotor.c10.design-promax-awd-81-9-kwh.bev` | `at_own_weight_kg=2189.0`, `gross_vehicle_weight_kg=2665.0`, `electric_continuous_power_kw=204.0` | **Remapped** (`ProMax AWD 440 kW`); **HOLD** `de_eur_price=44900` (main has newer `45900.0`) |
| 18 | B4 | smart / #3 / Pro | `smart.3.pro.rwd.my2026.bev` | `at_own_weight_kg=1705.0`, `gross_vehicle_weight_kg=2199.0`, `electric_continuous_power_kw=75.0` | EU 1780 - 75 = 1705 |
| 19 | B4 | smart / #5 / Pro | `smart.5.pro.rwd.my2026.bev` | `electric_continuous_power_kw=78.0` | — |
| 20 | B4 | opel / Frontera Electric / Edition (44 kWh) | `opel.frontera.b-seit-2024.start-electric-113.fwd.elektrizitaet` | `at_own_weight_kg=1498.0`, `electric_continuous_power_kw=53.0` | Mapped from `Frontera Electric` (gvw=2030 already set) |
| 21 | B4 | opel / Frontera Electric / Extended Range (54 kWh) | `opel.frontera.b-seit-2024.edition-electric-113-extended.fwd.elektrizitaet` | `at_own_weight_kg=1535.0`, `electric_continuous_power_kw=53.0` | Mapped from `Frontera Electric` (gvw=2070 already set) |
| 22 | B4 | suzuki / e Vitara / 61 kWh FWD (Comfort+) | `suzuki.vitara-e-vitara.vitara-ii-facelift-ab-07-2024-e-vitara-ab-01-2026.e-vitara-61-kwh-2wd-shine-128-kw-174-ps-stand-jan-2026.bev` | `at_own_weight_kg=1760.0`, `gross_vehicle_weight_kg=2250.0`, `electric_continuous_power_kw=64.0` | Mapped from `e Vitara` |
| 23 | B4 | suzuki / e Vitara / 61 kWh ALLGRIP-e AWD (Comfort) | `suzuki.vitara-e-vitara.vitara-ii-facelift-ab-07-2024-e-vitara-ab-01-2026.e-vitara-61-kwh-allgrip-e-shine-135-kw-183-ps-stand-jan-2026.bev` | `at_own_weight_kg=1860.0`, `gross_vehicle_weight_kg=2360.0`, `electric_continuous_power_kw=95.0` | Mapped from `e Vitara` |
| 24 | B5 | opel / Mokka Electric / GS (54 kWh, 156 PS) | `opel.mokka.b-seit-2020.start-electric-156.fwd.elektrizitaet` | `at_own_weight_kg=1540.0`, `gross_vehicle_weight_kg=2015.0`, `electric_continuous_power_kw=62.0` | Mapped from `Mokka Electric` |
| 25 | B5 | nissan / Leaf / Engage+ 75 kWh | `nissan.leaf.gen3-2026.engage-75-kwh.fwd.my2026.bev` | `at_own_weight_kg=1881.0`, `electric_continuous_power_kw=70.0` | **HOLD** `de_eur_price=41200` (Engage non-plus vs Engage+ `42700.0`) & **HOLD** `wltp=13.8` (`14.2` kept) |
| 26 | B5 | nissan / Leaf / Advance 75 kWh | `nissan.leaf.gen3-2026.advance-75-kwh.fwd.my2026.bev` | `at_own_weight_kg=1881.0`, `electric_continuous_power_kw=70.0` | Existing DE `45500.0` & WLTP `14.4` kept |
| 27 | B5 | nissan / Leaf / Evolve 75 kWh | `nissan.leaf.gen3-2026.evolve-75-kwh.fwd.my2026.bev` | `at_own_weight_kg=1881.0`, `electric_continuous_power_kw=70.0` | Existing DE `48000.0` & WLTP `14.7` kept |
| 28 | B5 | bmw / i7 / 50 xDrive 335 kW (455 PS) AT | `bmw.i7.50-xdrive-335-kw-455-ps-at.allrad-xdrive.bev` | `de_eur_price=121400.0`, `wltp_consumption_kwh_100km=18.1` | — |
| 29 | B5 | bmw / i7 / 60 xDrive 400 kW (544 PS) AT | `bmw.i7.60-xdrive-400-kw-544-ps-at.allrad-xdrive.bev` | `de_eur_price=140100.0`, `wltp_consumption_kwh_100km=18.5` | — |
| 30 | B5 | bmw / i7 / M70 xDrive 500 kW (680 PS) AT | `bmw.i7.m70-xdrive-500-kw-680-ps-at.allrad-xdrive.bev` | `de_eur_price=195700.0` | — |
