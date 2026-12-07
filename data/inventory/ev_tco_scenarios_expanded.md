# Expanded European EV TCO Scenarios (R-INT-010 Wave 2)

Scenarios: **20** · Markets: `{'AT': 7, 'DE': 13}` · Visibility: `{'INTERNAL': 6, 'PUBLIC_ONLY': 14}` · Distinct make+model families: **13**

Every scenario is computed live via `scripts/tco_engine.calculate_tco(..., allow_draft=True, country=market, scenario_registration_date="2026-01-15")` from evidenced inventory specs and offers only (zero fabrication).

**`total_5y_eur` = 5y Operating + Tax (list price excluded; depreciation not modeled in engine v0.5.0).**

| # | Market | Visibility | Vehicle | List Price | NOVA | 5y Tax | 5y Energy | 5y Maint/Ins/Tyres/Insp | 5y Operating + Tax Total | Monthly | Energy Basis | Pack |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| 1 | `AT` | INTERNAL | Volkswagen ID.3 Style 79 kWh (AT) | €48,490 | €0.00 | €1,843.80 | €4,725.00 | €7,344.00 | €13,912.80 | €231.88 | `real_world` (`18.0`) | `AT@1.2.0-draft` |
| 2 | `AT` | PUBLIC_ONLY | Tesla Model Y Standard Range RWD (AT) | €39,990 | €0.00 | €2,653.80 | €3,438.75 | €7,344.00 | €13,436.55 | €223.94 | `wltp_combined` (`13.1`) | `AT@1.2.0-draft` |
| 3 | `AT` | INTERNAL | Renault Renault 5 E-Tech Techno 150 Comfort Range (AT) | €32,690 | €0.00 | €1,168.20 | €4,541.25 | €7,344.00 | €13,053.45 | €217.56 | `real_world` (`17.3`) | `AT@1.2.0-draft` |
| 4 | `AT` | INTERNAL | Renault Scenic E-Tech Iconic 220 Long Range (AT) | €50,490 | €0.00 | €1,548.60 | €5,407.50 | €7,344.00 | €14,300.10 | €238.34 | `real_world` (`20.6`) | `AT@1.2.0-draft` |
| 5 | `AT` | PUBLIC_ONLY | Skoda Elroq 60 (AT) | €51,050 | €0.00 | €1,860.00 | €3,963.75 | €7,344.00 | €13,167.75 | €219.46 | `wltp_combined` (`15.1`) | `AT@1.2.0-draft` |
| 6 | `AT` | INTERNAL | Kia EV3 Air Standard Range (AT) | €37,490 | €0.00 | €1,237.20 | €4,488.75 | €7,344.00 | €13,069.95 | €217.83 | `real_world` (`17.1`) | `AT@1.2.0-draft` |
| 7 | `DE` | PUBLIC_ONLY | Tesla Model 3 Standard Range RWD (DE) | €36,990 | €0.00 | €0.00 | €4,287.33 | €7,416.90 | €11,704.23 | €195.07 | `real_world` (`15.8`) | `DE@0.1.0-draft` |
| 8 | `DE` | INTERNAL | Dacia Spring Expression Electric 80 (DE) | €17,900 | €0.00 | €0.00 | €3,500.41 | €7,416.90 | €10,917.32 | €181.96 | `wltp_combined` (`12.9`) | `DE@0.1.0-draft` |
| 9 | `DE` | PUBLIC_ONLY | XPeng G6 AWD Performance (DE) | €51,600 | €0.00 | €0.00 | €4,992.84 | €7,416.90 | €12,409.74 | €206.83 | `wltp_combined` (`18.4`) | `DE@0.1.0-draft` |
| 10 | `DE` | PUBLIC_ONLY | XPeng G9 AWD Performance (DE) | €72,600 | €0.00 | €0.00 | €5,454.14 | €7,416.90 | €12,871.03 | €214.52 | `wltp_combined` (`20.1`) | `DE@0.1.0-draft` |
| 11 | `DE` | PUBLIC_ONLY | XPeng L03 Long Range (DE) | €38,600 | €0.00 | €0.00 | €4,341.60 | €7,416.90 | €11,758.50 | €195.97 | `wltp_combined` (`16.0`) | `DE@0.1.0-draft` |
| 12 | `DE` | PUBLIC_ONLY | XPeng P7+ AWD Performance (DE) | €53,600 | €0.00 | €0.00 | €4,721.49 | €7,416.90 | €12,138.39 | €202.31 | `wltp_combined` (`17.4`) | `DE@0.1.0-draft` |
| 13 | `DE` | PUBLIC_ONLY | XPeng X9 Long Range (FWD) (DE) | €81,600 | €0.00 | €0.00 | €5,427.00 | €7,416.90 | €12,843.90 | €214.06 | `wltp_combined` (`20.0`) | `DE@0.1.0-draft` |
| 14 | `AT` | PUBLIC_ONLY | Skoda Elroq 85 (AT) | €53,850 | €0.00 | €2,491.20 | €4,777.50 | €7,344.00 | €14,612.70 | €243.54 | `real_world` (`18.2`) | `AT@1.2.0-draft` |
| 15 | `DE` | PUBLIC_ONLY | Tesla Model Y Standard Range RWD (DE) | €39,990 | €0.00 | €0.00 | €3,554.68 | €7,416.90 | €10,971.58 | €182.86 | `wltp_combined` (`13.1`) | `DE@0.1.0-draft` |
| 16 | `DE` | INTERNAL | Dacia Spring Journey Electric 80 (DE) | €19,400 | €0.00 | €0.00 | €3,446.15 | €7,416.90 | €10,863.05 | €181.05 | `wltp_combined` (`12.7`) | `DE@0.1.0-draft` |
| 17 | `DE` | PUBLIC_ONLY | XPeng G6 RWD Long Range (DE) | €47,600 | €0.00 | €0.00 | €4,748.62 | €7,416.90 | €12,165.52 | €202.76 | `wltp_combined` (`17.5`) | `DE@0.1.0-draft` |
| 18 | `DE` | PUBLIC_ONLY | XPeng G6 RWD Standard Range (DE) | €43,600 | €0.00 | €0.00 | €4,504.41 | €7,416.90 | €11,921.31 | €198.69 | `wltp_combined` (`16.6`) | `DE@0.1.0-draft` |
| 19 | `DE` | PUBLIC_ONLY | XPeng G9 RWD Long Range (DE) | €63,600 | €0.00 | €0.00 | €5,047.11 | €7,416.90 | €12,464.01 | €207.73 | `wltp_combined` (`18.6`) | `DE@0.1.0-draft` |
| 20 | `DE` | PUBLIC_ONLY | XPeng G9 RWD Standard Range (DE) | €59,600 | €0.00 | €0.00 | €4,992.84 | €7,416.90 | €12,409.74 | €206.83 | `wltp_combined` (`18.4`) | `DE@0.1.0-draft` |
