# Expanded European EV TCO Scenarios (R-INT-010 Wave 2)

Scenarios: **20** · Markets: `{'AT': 15, 'DE': 5}` · Visibility: `{'INTERNAL': 8, 'PUBLIC_ONLY': 12}` · Distinct make+model families: **20**

Every scenario is computed live via `scripts/tco_engine.calculate_tco(..., allow_draft=True, country=market, scenario_registration_date="2026-01-15")` from evidenced inventory specs and offers only (zero fabrication).

**`total_5y_eur` = 5y Operating + Tax (list price excluded; depreciation not modeled in engine v0.5.0).**

| # | Market | Visibility | Vehicle | List Price | NOVA | 5y Tax | 5y Energy | 5y Maint/Ins/Tyres/Insp | 5y Operating + Tax Total | Monthly | Energy Basis | Pack |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| 1 | `AT` | INTERNAL | Volkswagen ID.3 Style 79 kWh (AT) | €48,490 | €0.00 | €1,843.80 | €4,725.00 | €7,344.00 | €13,912.80 | €231.88 | `real_world` (`18.0`) | `AT@1.2.0-draft` |
| 2 | `AT` | PUBLIC_ONLY | Volkswagen ID.7 ID.7 Pro (AT) | €52,490 | €0.00 | €2,437.20 | €4,751.25 | €7,344.00 | €14,532.45 | €242.21 | `real_world` (`18.1`) | `AT@1.2.0-draft` |
| 3 | `AT` | PUBLIC_ONLY | Tesla Model Y Standard Range RWD (AT) | €39,990 | €0.00 | €2,653.80 | €3,438.75 | €7,344.00 | €13,436.55 | €223.94 | `wltp_combined` (`13.1`) | `AT@1.2.0-draft` |
| 4 | `AT` | INTERNAL | Renault Renault 5 E-Tech Techno 150 Comfort Range (AT) | €32,690 | €0.00 | €1,168.20 | €4,541.25 | €7,344.00 | €13,053.45 | €217.56 | `real_world` (`17.3`) | `AT@1.2.0-draft` |
| 5 | `AT` | INTERNAL | Renault Scenic E-Tech Iconic 220 Long Range (AT) | €50,490 | €0.00 | €1,548.60 | €5,407.50 | €7,344.00 | €14,300.10 | €238.34 | `real_world` (`20.6`) | `AT@1.2.0-draft` |
| 6 | `AT` | PUBLIC_ONLY | Skoda Elroq 60 (AT) | €51,050 | €0.00 | €1,860.00 | €3,963.75 | €7,344.00 | €13,167.75 | €219.46 | `wltp_combined` (`15.1`) | `AT@1.2.0-draft` |
| 7 | `AT` | PUBLIC_ONLY | Skoda Enyaq 85 RWD (AT) | €52,320 | €0.00 | €2,896.20 | €4,147.50 | €7,344.00 | €14,387.70 | €239.80 | `wltp_combined` (`15.8`) | `AT@1.2.0-draft` |
| 8 | `AT` | INTERNAL | Kia EV3 Air Standard Range (AT) | €37,490 | €0.00 | €1,237.20 | €4,488.75 | €7,344.00 | €13,069.95 | €217.83 | `real_world` (`17.1`) | `AT@1.2.0-draft` |
| 9 | `AT` | PUBLIC_ONLY | Kia EV4 Hatchback 58.3 kWh FWD Air (150 kW) (AT) | €39,590 | €0.00 | €1,204.80 | €3,858.75 | €7,344.00 | €12,407.55 | €206.79 | `wltp_combined` (`14.7`) | `AT@1.2.0-draft` |
| 10 | `AT` | PUBLIC_ONLY | Kia EV5 81.4 kWh FWD Air (158 kW) (AT) | €45,590 | €0.00 | €1,669.20 | €4,436.25 | €7,344.00 | €13,449.45 | €224.16 | `wltp_combined` (`16.9`) | `AT@1.2.0-draft` |
| 11 | `AT` | INTERNAL | Kia Niro EV 150 kW (64.8 kWh) (AT) | €46,740 | €0.00 | €1,167.60 | €4,252.50 | €7,344.00 | €12,764.10 | €212.74 | `wltp_combined` (`16.2`) | `AT@1.2.0-draft` |
| 12 | `AT` | PUBLIC_ONLY | Mercedes-Benz GLB Electric (200 / 250+ / 350 4MATIC, replaces EQB) GLB 200 elektrisch (AT) | €52,911 | €0.00 | €3,597.00 | €4,068.75 | €7,344.00 | €15,009.75 | €250.16 | `wltp_combined` (`15.5`) | `AT@1.2.0-draft` |
| 13 | `AT` | INTERNAL | BMW i5 xDrive40 290 kW (394 PS) AT (AT) | €73,452 | €0.00 | €4,434.00 | €4,278.75 | €7,344.00 | €16,056.75 | €267.61 | `wltp_combined` (`16.3`) | `AT@1.2.0-draft` |
| 14 | `AT` | PUBLIC_ONLY | BYD Atto 2 Active (AT) | €27,480 | €0.00 | €1,056.00 | €4,200.00 | €7,344.00 | €12,600.00 | €210.00 | `wltp_combined` (`16.0`) | `AT@1.2.0-draft` |
| 15 | `AT` | PUBLIC_ONLY | BYD Atto 3 EV Design (AT) | €35,990 | €0.00 | €1,380.00 | €5,171.25 | €7,344.00 | €13,895.25 | €231.59 | `real_world` (`19.7`) | `AT@1.2.0-draft` |
| 16 | `DE` | INTERNAL | Volkswagen ID. Polo GTI (DE) | €39,995 | €0.00 | €0.00 | €3,853.17 | €7,416.90 | €11,270.07 | €187.83 | `wltp_combined` (`14.2`) | `DE@0.1.0-draft` |
| 17 | `DE` | PUBLIC_ONLY | Volkswagen ID.4 ID.4 Pro Performance (77 kWh) Max (DE) | €40,580 | €0.00 | €0.00 | €6,186.78 | €7,416.90 | €13,603.68 | €226.73 | `real_world` (`22.8`) | `DE@0.1.0-draft` |
| 18 | `DE` | INTERNAL | Volkswagen ID.Buzz GTX 4MOTION KR (250 kW) (DE) | €68,223 | €0.00 | €0.00 | €5,128.51 | €7,416.90 | €12,545.41 | €209.09 | `wltp_combined` (`18.9`) | `DE@0.1.0-draft` |
| 19 | `DE` | PUBLIC_ONLY | Volkswagen Polo ID. Life 155 kW (211 PS) 52 kWh (DE) | €33,795 | €0.00 | €0.00 | €3,608.96 | €7,416.90 | €11,025.85 | €183.76 | `wltp_combined` (`13.3`) | `DE@0.1.0-draft` |
| 20 | `DE` | PUBLIC_ONLY | Tesla Model 3 Long Range AWD (DE) | €49,990 | €0.00 | €0.00 | €3,690.36 | €7,416.90 | €11,107.26 | €185.12 | `wltp_combined` (`13.6`) | `DE@0.1.0-draft` |
