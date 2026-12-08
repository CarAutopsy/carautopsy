# Expanded European EV TCO Scenarios (R-INT-010 Wave 2)

Scenarios: **20** · Markets: `{'AT': 3, 'DE': 17}` · Visibility: `{'PUBLIC_ONLY': 20}` · Distinct make+model families: **18**

Every scenario is computed live via `scripts/tco_engine.calculate_tco(..., allow_draft=True, country=market, scenario_registration_date="2026-01-15")` from evidenced inventory specs and offers only (zero fabrication).

**`total_5y_eur` = 5y Operating + Tax (list price excluded; depreciation not modeled in engine v0.5.0).**

| # | Market | Visibility | Vehicle | List Price | NOVA | 5y Tax | 5y Energy | 5y Maint/Ins/Tyres/Insp | 5y Operating + Tax Total | Monthly | Energy Basis | Pack |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| 1 | `AT` | PUBLIC_ONLY | Tesla Model Y Standard Range RWD (AT) | €39,990 | €0.00 | €2,653.80 | €3,438.75 | €7,344.00 | €13,436.55 | €223.94 | `wltp_combined` (`13.1`) | `AT@1.2.0-draft` |
| 2 | `AT` | PUBLIC_ONLY | Skoda Elroq 60 (AT) | €51,050 | €0.00 | €1,860.00 | €3,963.75 | €7,344.00 | €13,167.75 | €219.46 | `wltp_combined` (`15.1`) | `AT@1.2.0-draft` |
| 3 | `DE` | PUBLIC_ONLY | Tesla Model 3 Long Range AWD (DE) | €49,990 | €0.00 | €0.00 | €3,690.36 | €7,416.90 | €11,107.26 | €185.12 | `wltp_combined` (`13.6`) | `DE@0.1.0-draft` |
| 4 | `DE` | PUBLIC_ONLY | Skoda Enyaq 60 (SUV) (DE) | €43,490 | €0.00 | €0.00 | €4,070.25 | €7,416.90 | €11,487.15 | €191.45 | `wltp_combined` (`15.0`) | `DE@0.1.0-draft` |
| 5 | `DE` | PUBLIC_ONLY | Kia EV3 (58,3 kWh) Air (DE) | €36,190 | €0.00 | €0.00 | €4,043.12 | €7,416.90 | €11,460.01 | €191.00 | `wltp_combined` (`14.9`) | `DE@0.1.0-draft` |
| 6 | `DE` | PUBLIC_ONLY | Peugeot 2008 / E-2008 ë- ELEKTRO 156 (51 kWh) (DE) | €40,700 | €0.00 | €0.00 | €4,151.65 | €7,416.90 | €11,568.55 | €192.81 | `wltp_combined` (`15.3`) | `DE@0.1.0-draft` |
| 7 | `DE` | PUBLIC_ONLY | Mercedes-Benz CLA 200 elektrisch (MMA, 800V) Standard (DE) | €49,421 | €0.00 | €0.00 | €3,337.61 | €7,416.90 | €10,754.50 | €179.24 | `wltp_combined` (`12.3`) | `DE@0.1.0-draft` |
| 8 | `DE` | PUBLIC_ONLY | Mercedes-Benz CLA 250 elektrisch (MMA, 800V) Standard (DE) | €52,872 | €0.00 | €0.00 | €3,364.74 | €7,416.90 | €10,781.64 | €179.69 | `wltp_combined` (`12.4`) | `DE@0.1.0-draft` |
| 9 | `DE` | PUBLIC_ONLY | Mercedes-Benz CLA 350 4MATIC elektrisch (MMA, 800V) Standard (DE) | €60,380 | €0.00 | €0.00 | €3,446.15 | €7,416.90 | €10,863.05 | €181.05 | `wltp_combined` (`12.7`) | `DE@0.1.0-draft` |
| 10 | `DE` | PUBLIC_ONLY | BMW iX1 eDrive20 (DE) | €49,400 | €0.00 | €0.00 | €3,853.17 | €7,416.90 | €11,270.07 | €187.83 | `wltp_combined` (`14.2`) | `DE@0.1.0-draft` |
| 11 | `DE` | PUBLIC_ONLY | Citroen C3 Aircross ë- Elektro 113PS Extended Range (DE) | €30,840 | €0.00 | €0.00 | €4,409.44 | €7,416.90 | €11,826.34 | €197.11 | `wltp_combined` (`16.25`) | `DE@0.1.0-draft` |
| 12 | `DE` | PUBLIC_ONLY | Citroen C5 Aircross ë- Elektro 210 Standard Range (DE) | €42,590 | €0.00 | €0.00 | €4,640.09 | €7,416.90 | €12,056.98 | €200.95 | `wltp_combined` (`17.1`) | `DE@0.1.0-draft` |
| 13 | `DE` | PUBLIC_ONLY | XPeng G6 AWD Performance (DE) | €51,600 | €0.00 | €0.00 | €4,992.84 | €7,416.90 | €12,409.74 | €206.83 | `wltp_combined` (`18.4`) | `DE@0.1.0-draft` |
| 14 | `DE` | PUBLIC_ONLY | XPeng G9 AWD Performance (DE) | €72,600 | €0.00 | €0.00 | €5,454.14 | €7,416.90 | €12,871.03 | €214.52 | `wltp_combined` (`20.1`) | `DE@0.1.0-draft` |
| 15 | `DE` | PUBLIC_ONLY | XPeng L03 Long Range (DE) | €38,600 | €0.00 | €0.00 | €4,341.60 | €7,416.90 | €11,758.50 | €195.97 | `wltp_combined` (`16.0`) | `DE@0.1.0-draft` |
| 16 | `DE` | PUBLIC_ONLY | XPeng P7+ AWD Performance (DE) | €53,600 | €0.00 | €0.00 | €4,721.49 | €7,416.90 | €12,138.39 | €202.31 | `wltp_combined` (`17.4`) | `DE@0.1.0-draft` |
| 17 | `DE` | PUBLIC_ONLY | XPeng X9 Long Range (FWD) (DE) | €81,600 | €0.00 | €0.00 | €5,427.00 | €7,416.90 | €12,843.90 | €214.06 | `wltp_combined` (`20.0`) | `DE@0.1.0-draft` |
| 18 | `DE` | PUBLIC_ONLY | JAECOO 5 BEV (DE) | €32,400 | €0.00 | €0.00 | €4,477.28 | €7,416.90 | €11,894.18 | €198.24 | `wltp_combined` (`16.5`) | `DE@0.1.0-draft` |
| 19 | `AT` | PUBLIC_ONLY | Skoda Elroq 85 (AT) | €53,850 | €0.00 | €2,491.20 | €4,777.50 | €7,344.00 | €14,612.70 | €243.54 | `real_world` (`18.2`) | `AT@1.2.0-draft` |
| 20 | `DE` | PUBLIC_ONLY | Tesla Model 3 Long Range RWD (DE) | €44,990 | €0.00 | €0.00 | €3,310.47 | €7,416.90 | €10,727.37 | €178.79 | `wltp_combined` (`12.2`) | `DE@0.1.0-draft` |
