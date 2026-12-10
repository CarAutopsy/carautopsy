# ROADWORTHY 100 Audit — Mission 4 (CarAutopsy Financial Frontline)

Engine `0.5.1` · scenario registration date `2026-01-15` · target **100** genuinely engine-accepted configs.

Every statutory-ready configuration is tested live via `tco_engine.calculate_tco` (`allow_draft=True`) for each market the readiness matrix marks ready, using only evidenced inventory specs/offers (zero fabrication). Provenance purity distinguishes public NEXUS / research-packet PUBLIC_ONLY evidence from internal Canonical / MOTOR ATLAS / approximate evidence.

## Headline counts

- Statutory-ready configs: **75** · ready (config, market) pairs: **79**
- Engine-accepted pairs: **75** · engine-blocked pairs: **4**
- Engine-accepted configs (≥1 market): **71** · gap to 100: **29**
- Config classes: `{'ENGINE_ACCEPTED_MIXED_PROVENANCE': 11, 'ENGINE_ACCEPTED_PUBLIC_ONLY': 60, 'ENGINE_BLOCKED': 4}`
- Pair classes: `{'ENGINE_ACCEPTED_MIXED_PROVENANCE': 13, 'ENGINE_ACCEPTED_PUBLIC_ONLY': 62, 'ENGINE_BLOCKED': 4}`

## Engine-blocked pairs (exact reasons)

| Config | Market | Powertrain | Blocking error |
|---|---|---|---|
| `honda.civic.fl-11th-gen-facelift-my2026-2025-10-present.2-0-i-mmd-e-hev-elegance-sport-advance.fwd.my2026.hev` | DE | HEV | ValueError: Cannot calculate German vehicle tax: missing extensions.ignition_type |
| `kia.niro.sg2-2022-2026.core-titan-1-6-gdi-hybrid-101-5-kw.fwd.crossover-suv.my2026.hev` | DE | HEV | ValueError: Cannot calculate German vehicle tax: missing extensions.ignition_type |
| `mg.mg3-hybrid.zp22-2024-2026.hybrid-143-kw-74-kw-ice.fwd.hatchback.my2026.hev` | DE | HEV | ValueError: Cannot calculate German vehicle tax: missing extensions.ignition_type |
| `toyota.c-hr.ax20-my2025-2026-euro-6e.2-0-vvt-i-hybrid-awd-i.my2026.hev` | DE | HEV | ValueError: Cannot calculate German vehicle tax: missing extensions.ignition_type |

## Accepted pairs with mixed (internal) provenance

| Config | Market | Internal consumed fields |
|---|---|---|
| `dacia.spring.ii-phase-2-neuer-spring.expression-electric-80.fwd.my2026.bev` | DE | electric_peak_power_kw, gross_vehicle_weight_kg, offers.0, wltp_consumption_kwh_100km |
| `dacia.spring.ii-phase-2-neuer-spring.journey-electric-80.fwd.my2026.bev` | DE | electric_peak_power_kw, gross_vehicle_weight_kg, offers.0, wltp_consumption_kwh_100km |
| `kia.ev3.sv.air-standard-range.suv.my2027.bev` | AT | at_own_weight_kg, electric_continuous_power_kw, gross_vehicle_weight_kg, measured_consumption_kwh_100km, offers.0 |
| `kia.ev3.sv.air-standard-range.suv.my2027.bev` | DE | at_own_weight_kg, electric_continuous_power_kw, gross_vehicle_weight_kg, measured_consumption_kwh_100km |
| `renault.megane.i-e-tech-elektrisch-seit-2022.techno-e-tech-elektrisch-220.fwd.bev` | DE | electric_peak_power_kw, gross_vehicle_weight_kg, wltp_consumption_kwh_100km |
| `renault.r4.i-e-tech-elektrisch-seit-2025.evolution-e-tech-elektrisch-120-urban-range.fwd.bev` | DE | electric_peak_power_kw, gross_vehicle_weight_kg, wltp_consumption_kwh_100km |
| `renault.r5.i-e-tech-elektrisch-seit-2024.evolution-e-tech-elektrisch-120-urban-range.fwd.bev` | DE | electric_peak_power_kw, gross_vehicle_weight_kg, wltp_consumption_kwh_100km |
| `renault.r5.i-e-tech-elektrisch-seit-2024.evolution-e-tech-elektrisch-120-urban-range.my2026.bev` | DE | electric_peak_power_kw, offers.0, wltp_consumption_kwh_100km |
| `renault.r5.i.techno-150-comfort-range.hatchback.my2026.bev` | AT | at_own_weight_kg, electric_continuous_power_kw, gross_vehicle_weight_kg, measured_consumption_kwh_100km, offers.0 |
| `renault.scenic.i.iconic-220-long-range.suv.my2026.bev` | AT | at_own_weight_kg, electric_continuous_power_kw, gross_vehicle_weight_kg, measured_consumption_kwh_100km, offers.0 |
| `tesla.model-y.juniper.standard-rwd.my2025.bev` | AT | at_own_weight_kg, electric_continuous_power_kw, gross_vehicle_weight_kg, offers.0, wltp_consumption_kwh_100km |
| `tesla.model-y.juniper.standard-rwd.my2025.bev` | DE | at_own_weight_kg, electric_continuous_power_kw, gross_vehicle_weight_kg, wltp_consumption_kwh_100km |
| `volkswagen.id-3.neo-e3.style-79-kwh.hatchback.my2026.bev` | AT | at_own_weight_kg, electric_continuous_power_kw, gross_vehicle_weight_kg, measured_consumption_kwh_100km, offers.0 |

## Research target roadmap to 100 engine-accepted configs (zero duplication)

Base accepted: **71** → +Tier A (engine-blocked ready): **75** → +Tier B (1-field-away new): **99** → Tier C targets needed: **1**.

Projected gains assume each named field is acquired from a genuine public source and the pair is re-verified against tco_engine.calculate_tco; no value is invented here.

### Tier A — matrix-ready but engine-blocked (one evidenced public field each)

| Config | Powertrain | Blocked markets | Blocking error |
|---|---|---|---|
| `honda.civic.fl-11th-gen-facelift-my2026-2025-10-present.2-0-i-mmd-e-hev-elegance-sport-advance.fwd.my2026.hev` | HEV | DE | ValueError: Cannot calculate German vehicle tax: missing extensions.ignition_type |
| `kia.niro.sg2-2022-2026.core-titan-1-6-gdi-hybrid-101-5-kw.fwd.crossover-suv.my2026.hev` | HEV | DE | ValueError: Cannot calculate German vehicle tax: missing extensions.ignition_type |
| `mg.mg3-hybrid.zp22-2024-2026.hybrid-143-kw-74-kw-ice.fwd.hatchback.my2026.hev` | HEV | DE | ValueError: Cannot calculate German vehicle tax: missing extensions.ignition_type |
| `toyota.c-hr.ax20-my2025-2026-euro-6e.2-0-vvt-i-hybrid-awd-i.my2026.hev` | HEV | DE | ValueError: Cannot calculate German vehicle tax: missing extensions.ignition_type |

### Tier B — one-field-away near-ready configs (not already accepted), popularity order

| # | Config | Market | Missing field | Brand rank |
|---:|---|---|---|---:|
| 1 | `tesla.model-y.juniper.long-range-rwd.bev` | AT | gross_vehicle_weight_kg | 2 |
| 2 | `tesla.model-y.juniper.standard-rwd.bev` | AT | gross_vehicle_weight_kg | 2 |
| 3 | `fiat.600e.600-elektro-icon.bev` | AT | gross_vehicle_weight_kg | 14 |
| 4 | `fiat.600e.600-elektro-pop.bev` | AT | gross_vehicle_weight_kg | 14 |
| 5 | `volkswagen.id-3.id-3-neo-trend.rwd.bev` | DE | consumption_kwh_100km | 1 |
| 6 | `tesla.model-y.juniper.long-range-awd.my2025.bev` | DE | de_eur_price | 2 |
| 7 | `tesla.model-y.juniper.long-range-rwd.my2025.bev` | DE | de_eur_price | 2 |
| 8 | `tesla.model-y.juniper.performance.awd.my2025.bev` | DE | de_eur_price | 2 |
| 9 | `renault.megane.i-e-tech-elektrisch-seit-2022.esprit-alpine-e-tech-elektrisch-220.fwd.bev` | DE | de_eur_price | 3 |
| 10 | `renault.r4.i-e-tech-elektrisch-seit-2025.techno-e-tech-elektrisch-150-comfort-range.fwd.bev` | DE | de_eur_price | 3 |
| 11 | `renault.r5.5-e-tech-electric-150-ps-comfort-range-techno.bev` | DE | de_eur_price | 3 |
| 12 | `renault.r5.i-e-tech-elektrisch-seit-2024.roland-garros-e-tech-elektrisch-150-comfort-range.fwd.bev` | DE | de_eur_price | 3 |
| 13 | `renault.r5.i-e-tech-elektrisch-seit-2024.techno-e-tech-elektrisch-120-urban-range.fwd.bev` | DE | de_eur_price | 3 |
| 14 | `renault.r5.i-e-tech-elektrisch-seit-2024.techno-e-tech-elektrisch-150-comfort-range.fwd.bev` | DE | de_eur_price | 3 |
| 15 | `renault.r5.i-e-tech-elektrisch-seit-2024.techno-e-tech-elektrisch-150-comfort-range.my2026.bev` | DE | gross_vehicle_weight_kg | 3 |
| 16 | `renault.scenic.i-e-tech-elektrisch-seit-2024.esprit-alpine-e-tech-elektrisch-220-long-range.fwd.bev` | DE | de_eur_price | 3 |
| 17 | `renault.scenic.i-e-tech-elektrisch-seit-2024.iconic-e-tech-elektrisch-220-long-range.fwd.bev` | DE | de_eur_price | 3 |
| 18 | `renault.scenic.i-e-tech-elektrisch-seit-2024.techno-e-tech-elektrisch-220-comfort-range.fwd.bev` | DE | de_eur_price | 3 |
| 19 | `renault.scenic.i-e-tech-elektrisch-seit-2024.techno-e-tech-elektrisch-220-long-range.fwd.bev` | DE | de_eur_price | 3 |
| 20 | `skoda.enyaq.facelift-2025.60.rwd.suv.my2025.bev` | DE | de_eur_price | 4 |
| 21 | `skoda.enyaq.facelift-2025.85.rwd.suv.my2025.bev` | DE | de_eur_price | 4 |
| 22 | `skoda.enyaq.facelift-2025.85x.awd.suv.my2025.bev` | DE | de_eur_price | 4 |
| 23 | `skoda.enyaq.85x-sportline.bev` | DE | gross_vehicle_weight_kg | 4 |
| 24 | `skoda.enyaq.facelift-2025.rs.awd.suv.my2025.bev` | DE | de_eur_price | 4 |

### Tier C — two-field-away fill pool (top of list shown; full list in JSON)

| # | Config | Market | Missing fields | Brand rank |
|---:|---|---|---|---:|
| 1 | `tesla.model-3.highland.standard-rwd.bev` | AT | at_own_weight_kg, gross_vehicle_weight_kg | 2 |
| 2 | `skoda.elroq.50.bev` | AT | electric_continuous_power_kw, gross_vehicle_weight_kg | 4 |
| 3 | `skoda.elroq.elroq-i-model-period-01-2025-04-2026.50-125-kw-170-ps.bev` | AT | at_eur_price, gross_vehicle_weight_kg | 4 |
| 4 | `skoda.elroq.elroq-i-model-period-01-2025-04-2026.60-150-kw-204-ps.bev` | AT | at_eur_price, gross_vehicle_weight_kg | 4 |
| 5 | `skoda.elroq.elroq-i-model-period-01-2025-04-2026.85-210-kw.bev` | AT | at_eur_price, gross_vehicle_weight_kg | 4 |
| 6 | `skoda.enyaq.85-rwd.bev` | AT | electric_continuous_power_kw, gross_vehicle_weight_kg | 4 |
| 7 | `dacia.spring.expression-electric-45.bev` | AT | consumption_kwh_100km, gross_vehicle_weight_kg | 11 |
| 8 | `fiat.600e.laprima.bev` | AT | electric_continuous_power_kw, gross_vehicle_weight_kg | 14 |
| 9 | `byd.atto-2.active.bev` | AT | electric_continuous_power_kw, gross_vehicle_weight_kg | 28 |
| 10 | `volkswagen.id-polo.gen1-2026.gti.fwd.my2026.bev` | DE | consumption_kwh_100km, gross_vehicle_weight_kg | 1 |
| 11 | `volkswagen.id-polo.gen1-2026.trend-37-kwh.fwd.my2026.bev` | DE | consumption_kwh_100km, gross_vehicle_weight_kg | 1 |
| 12 | `volkswagen.id-3.id-3-neo-50-kwh-life.bev` | DE | de_eur_price, gross_vehicle_weight_kg | 1 |
| 13 | `volkswagen.id-3.neo-50-kwh-life.bev` | DE | de_eur_price, gross_vehicle_weight_kg | 1 |
| 14 | `volkswagen.id-4.id-4-pro-performance-77-kwh-max.bev` | DE | de_eur_price, gross_vehicle_weight_kg | 1 |
| 15 | `volkswagen.id-7.id-7-pro.bev` | DE | de_eur_price, gross_vehicle_weight_kg | 1 |
| 16 | `volkswagen.id-buzz.eu-2026.gtx-4motion-kr-250-kw.awd.my2026.bev` | DE | consumption_kwh_100km, gross_vehicle_weight_kg | 1 |
| 17 | `volkswagen.id-buzz.eu-2026.gtx-4motion-lr-250-kw.awd.my2026.bev` | DE | consumption_kwh_100km, gross_vehicle_weight_kg | 1 |
| 18 | `volkswagen.id-buzz.eu-2026.pro-79-kwh-kr-210-kw.rwd.my2026.bev` | DE | consumption_kwh_100km, gross_vehicle_weight_kg | 1 |
| 19 | `volkswagen.id-buzz.eu-2026.pro-lr-86-kwh-210-kw.rwd.my2026.bev` | DE | consumption_kwh_100km, gross_vehicle_weight_kg | 1 |
| 20 | `volkswagen.id-buzz.eu-2026.pure-58-kwh-kr-140-kw.rwd.my2026.bev` | DE | consumption_kwh_100km, gross_vehicle_weight_kg | 1 |
