# TCO Near-Ready Research Queue — 1-Field-Away from TCO Ready (R-INT-010 Wave 2)

European commercial BEV (config_id, market) pairs that are only 1 or 2 missing statutory fields away from TCO readiness, derived strictly from tco_readiness_matrix.json missing-field lists and non-ready market flags (zero fabrication). Sorted by fewest missing fields first, then AT before DE, then editorial brand popularity; AT near-ready and DE near-ready are summarized separately.

Queue entries: **28** · By market: `{'AT': 23, 'DE': 5}` · 1 field away: **23** · 2 fields away: **5**

## AT near-ready (Austria) — acquiring these exact fields closes the AT gap

| # | Missing | Blocking Fields | Vehicle | Config ID | DE ready? | Priority |
|---:|---:|---|---|---|---|---|
| 1 | 1 | `at_eur_price` | Tesla Model 3 Long Range AWD | `tesla.model-3.highland.long-range-awd.bev` | yes | P1 |
| 2 | 1 | `at_eur_price` | Tesla Model 3 Long Range RWD | `tesla.model-3.highland.long-range-rwd.bev` | yes | P1 |
| 3 | 1 | `at_eur_price` | Tesla Model 3 Performance | `tesla.model-3.highland.performance.bev` | yes | P1 |
| 4 | 1 | `at_eur_price` | Tesla Model 3 Standard Range RWD | `tesla.model-3.highland.standard-rwd.my2026.bev` | yes | P1 |
| 5 | 1 | `at_eur_price` | Renault Renault 5 E-Tech Standard | `renault.r5.standard.fwd.bev` | yes | P1 |
| 6 | 1 | `at_eur_price` | Skoda Elroq 50 (52 kWh net, 125 kW max / 70 kW 30-min, MY2026) Standard | `skoda.elroq-50-52-kwh-net-125-kw-max-70-kw-30-min-my2026.standard.bev` | yes | P1 |
| 7 | 1 | `at_eur_price` | Skoda Elroq 85 (77 kWh net, 210 kW max / 89 kW 30-min, MY2026) Standard | `skoda.elroq-85-77-kwh-net-210-kw-max-89-kw-30-min-my2026.standard.bev` | yes | P1 |
| 8 | 1 | `at_eur_price` | Kia EV3 (81,4 kWh) GT AWD (215 kW) | `kia.ev3.81-4-kwh-awd-gt.bev` | yes | P1 |
| 9 | 1 | `at_eur_price` | Kia EV4 Fastback 58.3 kWh FWD Earth (150 kW) | `kia.ev4.fb.58-3-kwh-fwd-150-kw-earth.sedan.my2026.bev` | yes | P1 |
| 10 | 1 | `at_eur_price` | Kia EV4 Fastback 81.4 kWh FWD Earth (150 kW) | `kia.ev4.fb.81-4-kwh-fwd-150-kw-earth.sedan.my2026.bev` | yes | P1 |
| 11 | 1 | `at_eur_price` | XPeng G9L AWD Performance Ultra (6-seater) | `xpeng.g9l.2026-launch.awd-performance-ultra-6-seater.my2026.bev` | yes | P1 |
| 12 | 1 | `at_eur_price` | XPeng G9L AWD Performance Ultra (7-seater) | `xpeng.g9l.2026-launch.awd-performance-ultra-7-seater.my2026.bev` | yes | P1 |
| 13 | 1 | `at_eur_price` | XPeng L03 Long Range | `xpeng.l03.d03v.long-range.rwd.my2026.bev` | yes | P1 |
| 14 | 1 | `at_eur_price` | XPeng L03 Performance | `xpeng.l03.d03v.performance.awd.my2026.bev` | yes | P1 |
| 15 | 1 | `at_eur_price` | XPeng L03 Performance Ultra | `xpeng.l03.d03v.performance-ultra.awd.my2026.bev` | yes | P1 |
| 16 | 1 | `consumption_kwh_100km` | Alpine A290 (GT / GT Performance / GTS) Standard | `alpine.a290-gt-gt-performance-gts.standard.fwd.bev` | no | P1 |
| 17 | 1 | `at_eur_price` | Lotus Eletre 900 (MY2025-2026) Standard | `lotus.eletre-900-my2025-2026.standard.awd.bev` | yes | P1 |
| 18 | 1 | `at_eur_price` | Lotus Emeya 600 / Emeya 900 (MY2025-2026) Emeya 600 AWD | `lotus.emeya-600-emeya-900-my2025-2026.emeya-600-awd.bev` | yes | P1 |
| 19 | 1 | `at_eur_price` | Lotus Emeya 600 / Emeya 900 (MY2025-2026) Emeya 900 AWD | `lotus.emeya-600-emeya-900-my2025-2026.emeya-900-awd.bev` | no | P1 |
| 20 | 1 | `at_eur_price` | Rolls-Royce Spectre Black Badge (RR25, ab 11/26) Standard | `rolls-royce.spectre-black-badge-rr25-ab-11-26.standard.awd.bev` | yes | P1 |
| 21 | 1 | `at_eur_price` | Rolls-Royce Spectre Series II (RR25, ab 11/26) Standard | `rolls-royce.spectre-series-ii-rr25-ab-11-26.standard.awd.bev` | yes | P1 |
| 22 | 1 | `consumption_kwh_100km` | KGM Torres EVX 73.4 kWh FWD | `kgm.torres-evx.73-4-kwh-fwd.bev` | no | P1 |
| 23 | 2 | `at_eur_price`, `electric_continuous_power_kw` | Forthing 5er 5 BEV (200 kW / 75 kWh LFP) | `forthing.5er.eu-2026.5-bev-200-kw-75-kwh-lfp.fwd.my2026.bev` | yes | P2 |

## DE near-ready (Germany) — acquiring these exact fields closes the DE gap

| # | Missing | Blocking Fields | Vehicle | Config ID | AT ready? | Priority |
|---:|---:|---|---|---|---|---|
| 1 | 1 | `de_eur_price` | Lotus Emeya 600 / Emeya 900 (MY2025-2026) Emeya 900 AWD | `lotus.emeya-600-emeya-900-my2025-2026.emeya-900-awd.bev` | no | P1 |
| 2 | 2 | `de_eur_price`, `consumption_kwh_100km` | Alpine A290 (GT / GT Performance / GTS) Standard | `alpine.a290-gt-gt-performance-gts.standard.fwd.bev` | no | P2 |
| 3 | 2 | `de_eur_price`, `gross_vehicle_weight_kg` | Rimac Nevera & Nevera R Nevera (150 units) | `rimac.nevera-nevera-r.nevera-150-units.bev` | no | P2 |
| 4 | 2 | `de_eur_price`, `consumption_kwh_100km` | Dongfeng Box E3 42.3 kWh Premium Edition | `dongfeng.box.e3-42-3-kwh-premium-edition.bev` | no | P2 |
| 5 | 2 | `de_eur_price`, `consumption_kwh_100km` | KGM Torres EVX 73.4 kWh FWD | `kgm.torres-evx.73-4-kwh-fwd.bev` | no | P2 |
