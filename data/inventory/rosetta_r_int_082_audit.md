# ROSETTA R-INT-082 — Independent Audit & Ingestion of v15 Wave 2 (Batches 6–7)

- **Source branch / commit:** `origin/audit/v15-wave2-staged` @ `59dbcb3e3d2a155621f3ed1113d7a5546a22d235`
- **Base PR / branch:** Stacked on `data/rosetta-r-int-081-v15-wave1` (PR #506)
- **Provenance tag:** `R-INT-082:V15_WAVE2_BATCH6_7_ADAC` (`ROSETTA_R_INT_082`)
- **Result:** 14 / 14 staged BEV rows live-verified (`200 OK` against ADAC); **28 spec fields** and **7 DE gross list prices** ingested; **4 hold guards** applied.

## Readiness Impact (`tco_readiness_matrix.json`)

| Tier | Before (PR #506) | After (`R-INT-082`) | Delta |
|---|---:|---:|---:|
| `TCO_READY_AT_AND_DE` | 45 | 50 | +5 |
| `TCO_READY_AT` | 4 | 4 | 0 |
| `TCO_READY_DE` | 170 | 169 | -1 |
| `PARTIAL_MISSING_STATUTORY_FIELDS` | 900 | 896 | -4 |

## Row-by-Row Audit & Mapping Table (14 Rows)

| # | Batch | Staged Make / Model / Variant | Target `config_id` | Ingested Fields | Held / Guard Notes |
|---:|---|---|---|---|---|
| 1 | B6 | smart / #1 / Pro+ | `smart.1.pro.bev` | `at_own_weight_kg=1713.0`, `electric_continuous_power_kw=75.0` | `gvw=2258.0` already set |
| 2 | B6 | fiat / Grande Panda Electric / Pop | `fiat.grande-panda.pop-elektro-44-kwh-lfp.elektrizitaet` | `at_own_weight_kg=1440.0`, `gvw=1910.0`, `wltp=16.8`, `de_eur_price=25990.0` | — |
| 3 | B6 | fiat / Grande Panda Electric / Icon | `fiat.grande-panda.icon-elektro-44-kwh-lfp.elektrizitaet` | `at_own_weight_kg=1459.0`, `gvw=1910.0`, `de_eur_price=27990.0` | — |
| 4 | B6 | fiat / Grande Panda Electric / La Prima | `fiat.grande-panda.la-prima-elektro-44-kwh-lfp.elektrizitaet` | `at_own_weight_kg=1482.0`, `gvw=1910.0`, `de_eur_price=29990.0` | — |
| 5 | B6 | mg / MGS5 EV / Long Range Comfort | `mg.mgs5-ev.comfort-long-range.bev` | `at_own_weight_kg=1672.0`, `gvw=2125.0`, `electric_continuous_power_kw=84.0`, `de_eur_price=43490.0` | — |
| 6 | B6 | leapmotor / B10 / BEV Pro Life | `leapmotor.b10.life-56-2-kwh.bev` | `at_own_weight_kg=1705.0`, `gvw=2215.0`, `electric_continuous_power_kw=70.0`, `de_eur_price=29900.0` | — |
| 7 | B6 | leapmotor / B10 / BEV ProMax Design | `leapmotor.b10.design-long-range-67-1-kwh.bev` | `at_own_weight_kg=1770.0`, `gvw=2280.0`, `electric_continuous_power_kw=70.0`, `de_eur_price=34400.0` | — |
| 8–10 | B7 | mini / Countryman SE / Essential, Classic, Favoured ALL4 | `mini.countryman-electric-u25-countryman-e-countryman-se-all4.standard.fwd-e-awd-se-all4.bev` | `at_own_weight_kg=2000.0`, `gvw=2570.0`, `electric_continuous_power_kw=104.0` | **HELD** 3 SE ALL4 DE prices (`42300/43450/44950`) because target is a combined E/SE row |
| 11 | B7 | mg / MGS5 EV / Standard Range Comfort | `mg.mgs5-ev.comfort-standard-range.bev` | `at_own_weight_kg=1627.0`, `gvw=2080.0`, `electric_continuous_power_kw=54.0` | **HELD** `de_eur_price=37990` (already set) |
| 12 | B7 | citroen / e-C3 Aircross / 113 Standard-Range You | `citroen.c3-aircross.elektro-113ps-standard-range.bev` | `at_own_weight_kg=1497.0` | `gvw=2030.0`, `DE=26640.0` already set |
| 13 | B7 | citroen / e-C3 Aircross / 113 Extended-Range Plus | `citroen.c3-aircross.elektro-113ps-extended-range.bev` | `at_own_weight_kg=1532.0` | **HELD** `de_eur_price=31240` & `wltp=16.0` (`DE=30840.0`, `wltp=16.25` kept) |
| 14 | B7 | citroen / e-C3 / 113 Urban Range Plus | `citroen.c3.iii-seit-2024.you-elektro-113-urban-range.fwd.elektrizitaet` | `at_own_weight_kg=1338.0`, `electric_continuous_power_kw=53.0`, `de_eur_price=23750.0` | `gvw=1810.0` already set |
