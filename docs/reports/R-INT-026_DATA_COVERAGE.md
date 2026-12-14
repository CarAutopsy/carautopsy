# R-INT-026 Data Coverage (round-8 Qwen ingest)

Pilot mode (R-INT-025 rules): best available value; uncertainty is a label, not a block.
Research answers are never `verified`: class primary (official AT/EU source quoted) and class
secondary both land as confidence `secondary` (official ranked above a database site), and every
applied field is flagged `needs_research`. Verified values are never touched; a filled non-verified
value is replaced only by a strictly better source (official > database site > inferred).

Input: `R8_QWEN_RESULTS.json` (round 8, Qwen) -> committed digest `data/inventory/rosetta_r_int_026_digest.json`.
Applied: **217 spec fills + 48 price observations = 265 values** across 108 configurations; **0 skipped**.
Source classes: primary=198, secondary=67.

## Per brand applied (spec fills / price observations)

| Brand | spec fills | price obs |
|---|---:|---:|
| BMW | 25 | 10 |
| Mercedes-Benz | 28 | 12 |
| Renault | 25 | 4 |
| Skoda | 76 | 19 |
| Volkswagen | 63 | 3 |

## Weight rule (EU running-order / fahrbereit / inkl. Fahrer / Tatsächliche Masse -> −75 kg)

All 25 round-8 own-weight values carried an EU/running-order label, so each was reduced by the 75 kg
driver allowance. No DIN / ohne Fahrer / Eigengewicht (as-is) values were present.

| config_id | quoted kg | statutory own kg (−75) |
|---|---:|---:|
| `mercedes-benz.glc-electric-250-300-4matic-400-4matic.glc-250-elektrisch-sterreich-edition.bev` | 2370 | 2295.0 |
| `mercedes-benz.glc-electric-250-300-4matic-400-4matic.glc-300-4matic.bev` | 2485 | 2410.0 |
| `mercedes-benz.glc-electric-250-300-4matic-400-4matic.glc-400-4matic.bev` | 2535 | 2460.0 |
| `renault.4-e-tech.evolution.fwd.bev` | 1485 | 1410.0 |
| `renault.4-e-tech.iconic.fwd.bev` | 1537 | 1462.0 |
| `renault.kangoo-e-tech-electric-equilibre-m1-passenger.standard.fwd.bev` | 1871 | 1796.0 |
| `renault.megane.i-e-tech-elektrisch-seit-2022.techno-e-tech-elektrisch-220.fwd.bev` | 1772 | 1697.0 |
| `renault.twingo-e-tech-electric-80-urban-range.standard.fwd.bev` | 1275 | 1200.0 |
| `skoda.citigo-e-iv.gen1-2019.bev.fwd.hatchback.my2019.bev` | 1235 | 1160.0 |
| `skoda.enyaq-coupe.gen1-2021.80x.awd.suv.my2022.bev` | 2214 | 2139.0 |
| `volkswagen.id-3.neo-125-kw-50-kwh.rwd.bev` | 1899 | 1824.0 |
| `volkswagen.id-3.neo-140-kw-58-kwh.rwd.bev` | 1899 | 1824.0 |
| `volkswagen.id-4.id-4-pro-performance-77-kwh-max.bev` | 2120 | 2045.0 |
| `volkswagen.id-7.gtx-4motion-250-kw-86-kwh.awd.bev` | 2341 | 2266.0 |
| `volkswagen.id-7.pro-210-kw-77-kwh.rwd.bev` | 2190 | 2115.0 |
| `volkswagen.id-7.pro-s-210-kw-86-kwh.rwd.bev` | 2236 | 2161.0 |
| `volkswagen.id-7.pure-150-kw-59-kwh.rwd.bev` | 2071 | 1996.0 |
| `volkswagen.id-7.id-7-pro.bev` | 2190 | 2115.0 |
| `volkswagen.id-buzz.eu-2026.gtx-4motion-kr-250-kw.awd.my2026.bev` | 2670 | 2595.0 |
| `volkswagen.id-buzz.eu-2026.gtx-4motion-lr-250-kw.awd.my2026.bev` | 2844 | 2769.0 |
| `volkswagen.id-buzz.eu-2026.pro-79-kwh-kr-210-kw.rwd.my2026.bev` | 2540 | 2465.0 |
| `volkswagen.id-buzz.eu-2026.pro-lr-86-kwh-210-kw.rwd.my2026.bev` | 2721 | 2646.0 |
| `volkswagen.id-buzz.eu-2026.pure-58-kwh-kr-140-kw.rwd.my2026.bev` | 2438 | 2363.0 |
| `volkswagen.polo.id-life-155-kw-211-ps-52-kwh.bev` | 1583 | 1508.0 |
| `volkswagen.polo.id-life-85-kw-115-ps-37-kwh.bev` | 1582 | 1507.0 |

## Calculable in the shadow selector (AT), per brand (calculable / visible)

| Brand | calculable / visible |
|---|---:|
| Renault | 23 / 23 |
| Škoda | 62 / 62 |
| Volkswagen | 23 / 23 |
| BMW | 13 / 13 |
| Mercedes-Benz | 19 / 19 |

No EU5 configuration is blocked on drivetrain; the only visible blockers in the whole selector are
4 BYD + 1 JAECOO (untouched by this round).

## Guarantees checked

- No verified value changed (all 311 verified fields unchanged before/after).
- No configuration added or removed (1348 before and after; JSON and SQLite config sets identical).
- Every round-8 config_id still resolves (own row, or the row it was folded into).
- Tesla baseline intact (26 cars; FIRST-03 reproduces 30,464.04).

Tests: `tests/test_r_int_026.py`. Rebuilt with the committed consolidator (`--public-only`), readiness
matrix / TCO suite / quality audit regenerated, inventory digest re-pinned in `scripts/shadow_verify.py`.
shadow_verify ALL CHECKS PASSED; first-drive journeys 34/34.
