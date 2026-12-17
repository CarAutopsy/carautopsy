# Expanded European EV TCO Scenarios (R-INT-010 Wave 2)

Scenarios: **20** · Markets: `{'AT': 20}` · Visibility: `{'INTERNAL': 5, 'PUBLIC_ONLY': 15}` · Distinct make+model families: **20**

Every scenario is computed live via `scripts/tco_engine.calculate_tco(..., allow_draft=True, country=market, scenario_registration_date="2026-01-15")` from evidenced inventory specs and offers only (zero fabrication).

**`total_5y_eur` = 5y Operating + Tax (list price excluded; depreciation not modeled in engine v0.5.0).**

| # | Market | Visibility | Vehicle | List Price | NOVA | 5y Tax | 5y Energy | 5y Maint/Ins/Tyres/Insp | 5y Operating + Tax Total | Monthly | Energy Basis | Pack |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| 1 | `AT` | INTERNAL | Volkswagen ID.3 Style 79 kWh (AT) | €48,490 | €0.00 | €1,843.80 | €4,725.00 | €7,344.00 | €13,912.80 | €231.88 | `real_world` (`18.0`) | `AT@1.2.0-draft` |
| 2 | `AT` | PUBLIC_ONLY | Volkswagen ID.7 ID.7 Pro (AT) | €52,490 | €0.00 | €2,437.20 | €4,751.25 | €7,344.00 | €14,532.45 | €242.21 | `real_world` (`18.1`) | `AT@1.2.0-draft` |
| 3 | `AT` | PUBLIC_ONLY | Tesla Model Y Standard Range RWD (AT) | €39,990 | €0.00 | €2,653.80 | €3,438.75 | €7,344.00 | €13,436.55 | €223.94 | `wltp_combined` (`13.1`) | `AT@1.2.0-draft` |
| 4 | `AT` | PUBLIC_ONLY | Renault Renault 5 E-Tech 5 E-Tech Electric 150 PS comfort range Techno (AT) | €32,690 | €0.00 | €1,033.20 | €3,727.50 | €7,344.00 | €12,104.70 | €201.75 | `wltp_combined` (`14.2`) | `AT@1.2.0-draft` |
| 5 | `AT` | INTERNAL | Renault Scenic E-Tech Iconic 220 Long Range (AT) | €50,490 | €0.00 | €1,548.60 | €5,407.50 | €7,344.00 | €14,300.10 | €238.34 | `real_world` (`20.6`) | `AT@1.2.0-draft` |
| 6 | `AT` | PUBLIC_ONLY | Renault Twingo E-Tech Electric 80 Urban Range Standard (AT) | €19,990 | €0.00 | €437.40 | €3,307.50 | €7,344.00 | €11,088.90 | €184.81 | `wltp_combined` (`12.6`) | `AT@1.2.0-draft` |
| 7 | `AT` | PUBLIC_ONLY | Skoda Elroq 60 (AT) | €51,050 | €0.00 | €1,860.00 | €3,963.75 | €7,344.00 | €13,167.75 | €219.46 | `wltp_combined` (`15.1`) | `AT@1.2.0-draft` |
| 8 | `AT` | PUBLIC_ONLY | Skoda Enyaq 85 RWD (AT) | €52,320 | €0.00 | €2,896.20 | €4,147.50 | €7,344.00 | €14,387.70 | €239.80 | `wltp_combined` (`15.8`) | `AT@1.2.0-draft` |
| 9 | `AT` | PUBLIC_ONLY | Kia EV3 (58,3 kWh) Earth (AT) | €45,840 | €0.00 | €1,185.00 | €4,488.75 | €7,344.00 | €13,017.75 | €216.96 | `real_world` (`17.1`) | `AT@1.2.0-draft` |
| 10 | `AT` | PUBLIC_ONLY | Kia EV4 Hatchback 58.3 kWh FWD Air (150 kW) (AT) | €39,590 | €0.00 | €1,204.80 | €3,858.75 | €7,344.00 | €12,407.55 | €206.79 | `wltp_combined` (`14.7`) | `AT@1.2.0-draft` |
| 11 | `AT` | PUBLIC_ONLY | Kia EV5 81.4 kWh AWD Air (195 kW) (AT) | €48,590 | €0.00 | €2,015.40 | €4,751.25 | €7,344.00 | €14,110.65 | €235.18 | `wltp_combined` (`18.1`) | `AT@1.2.0-draft` |
| 12 | `AT` | INTERNAL | Kia EV6 Air 62.9 kWh RWD (125 kW) (AT) | €49,290 | €0.00 | €1,464.00 | €4,305.00 | €7,344.00 | €13,113.00 | €218.55 | `wltp_combined` (`16.4`) | `AT@1.2.0-draft` |
| 13 | `AT` | PUBLIC_ONLY | Kia EV9 99.8 kWh AWD Earth (283 kW) (AT) | €81,490 | €0.00 | €3,870.00 | €5,985.00 | €7,344.00 | €17,199.00 | €286.65 | `wltp_combined` (`22.8`) | `AT@1.2.0-draft` |
| 14 | `AT` | INTERNAL | Kia Niro EV 150 kW (64.8 kWh) (AT) | €46,740 | €0.00 | €1,167.60 | €4,252.50 | €7,344.00 | €12,764.10 | €212.74 | `wltp_combined` (`16.2`) | `AT@1.2.0-draft` |
| 15 | `AT` | PUBLIC_ONLY | Mercedes-Benz GLB Electric (200 / 250+ / 350 4MATIC, replaces EQB) GLB 200 elektrisch (AT) | €52,911 | €0.00 | €3,597.00 | €4,068.75 | €7,344.00 | €15,009.75 | €250.16 | `wltp_combined` (`15.5`) | `AT@1.2.0-draft` |
| 16 | `AT` | INTERNAL | BMW i5 xDrive40 290 kW (394 PS) AT (AT) | €73,452 | €0.00 | €4,434.00 | €4,278.75 | €7,344.00 | €16,056.75 | €267.61 | `wltp_combined` (`16.3`) | `AT@1.2.0-draft` |
| 17 | `AT` | PUBLIC_ONLY | Audi A6 Avant e-tron performance (AT) | €78,064 | €0.00 | €3,394.80 | €4,698.75 | €7,344.00 | €15,437.55 | €257.29 | `real_world` (`17.9`) | `AT@1.2.0-draft` |
| 18 | `AT` | PUBLIC_ONLY | Dacia Spring Expression Electric 45 (AT) | €19,990 | €0.00 | €330.00 | €3,701.25 | €7,344.00 | €11,375.25 | €189.59 | `wltp_combined` (`14.1`) | `AT@1.2.0-draft` |
| 19 | `AT` | PUBLIC_ONLY | Citroen C3 Aircross ë- Elektro 113PS Extended Range (AT) | €32,640 | €0.00 | €837.60 | €4,265.62 | €7,344.00 | €12,447.23 | €207.45 | `wltp_combined` (`16.25`) | `AT@1.2.0-draft` |
| 20 | `AT` | PUBLIC_ONLY | Fiat 600e 600 Elektro ICON (AT) | €31,149 | €0.00 | €921.00 | €3,963.75 | €7,344.00 | €12,228.75 | €203.81 | `wltp_combined` (`15.1`) | `AT@1.2.0-draft` |
