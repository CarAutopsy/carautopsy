# TCO Near-Ready Research Queue — 1-Field-Away from TCO Ready (R-INT-010 Wave 2)

European commercial BEV (config_id, market) pairs that are only 1 or 2 missing statutory fields away from TCO readiness, derived strictly from tco_readiness_matrix.json missing-field lists and non-ready market flags (zero fabrication). Sorted by fewest missing fields first, then AT before DE, then editorial brand popularity; AT near-ready and DE near-ready are summarized separately.

Queue entries: **10** · By market: `{'AT': 7, 'DE': 3}` · 1 field away: **8** · 2 fields away: **2**

## AT near-ready (Austria) — acquiring these exact fields closes the AT gap

| # | Missing | Blocking Fields | Vehicle | Config ID | DE ready? | Priority |
|---:|---:|---|---|---|---|---|
| 1 | 1 | `at_eur_price` | Tesla Model 3 Long Range AWD | `tesla.model-3.highland.long-range-awd.bev` | yes | P1 |
| 2 | 1 | `at_eur_price` | XPeng G9L AWD Performance Ultra (6-seater) | `xpeng.g9l.2026-launch.awd-performance-ultra-6-seater.my2026.bev` | yes | P1 |
| 3 | 1 | `at_eur_price` | XPeng G9L AWD Performance Ultra (7-seater) | `xpeng.g9l.2026-launch.awd-performance-ultra-7-seater.my2026.bev` | yes | P1 |
| 4 | 1 | `at_eur_price` | XPeng L03 Long Range | `xpeng.l03.d03v.long-range.rwd.my2026.bev` | yes | P1 |
| 5 | 1 | `at_eur_price` | XPeng L03 Performance | `xpeng.l03.d03v.performance.awd.my2026.bev` | yes | P1 |
| 6 | 1 | `at_eur_price` | XPeng L03 Performance Ultra | `xpeng.l03.d03v.performance-ultra.awd.my2026.bev` | yes | P1 |
| 7 | 2 | `at_eur_price`, `electric_continuous_power_kw` | Forthing 5er 5 BEV (200 kW / 75 kWh LFP) | `forthing.5er.eu-2026.5-bev-200-kw-75-kwh-lfp.fwd.my2026.bev` | yes | P2 |

## DE near-ready (Germany) — acquiring these exact fields closes the DE gap

| # | Missing | Blocking Fields | Vehicle | Config ID | AT ready? | Priority |
|---:|---:|---|---|---|---|---|
| 1 | 1 | `de_eur_price` | Alpine A290 (GT / GT Performance / GTS) Standard | `alpine.a290-gt-gt-performance-gts.standard.fwd.bev` | yes | P1 |
| 2 | 1 | `de_eur_price` | KGM Torres EVX 73.4 kWh FWD | `kgm.torres-evx.73-4-kwh-fwd.bev` | yes | P1 |
| 3 | 2 | `de_eur_price`, `consumption_kwh_100km` | Dongfeng Box E3 42.3 kWh Premium Edition | `dongfeng.box.e3-42-3-kwh-premium-edition.bev` | no | P2 |
