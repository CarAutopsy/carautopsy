# Expanded European EV TCO Scenarios (R-INT-010 Wave 2)

Scenarios: **20** · Markets: `{'AT': 7, 'DE': 13}` · Visibility: `{'INTERNAL': 8, 'PUBLIC_ONLY': 12}` · Distinct make+model families: **20**

Every scenario is computed live via `scripts/tco_engine.calculate_tco(..., allow_draft=True, country=market, scenario_registration_date="2026-01-15")` from evidenced inventory specs and offers only (zero fabrication).

**`total_5y_eur` = 5y Operating + Tax (list price excluded; depreciation not modeled in engine v0.5.0).**

| # | Market | Visibility | Vehicle | List Price | NOVA | 5y Tax | 5y Energy | 5y Maint/Ins/Tyres/Insp | 5y Operating + Tax Total | Monthly | Energy Basis | Pack |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| 1 | `AT` | INTERNAL | Volkswagen ID.3 Style 79 kWh (AT) | €48,490 | €0.00 | €1,843.80 | €4,725.00 | €7,344.00 | €13,912.80 | €231.88 | `real_world` (`18.0`) | `AT@1.2.0-draft` |
| 2 | `AT` | PUBLIC_ONLY | Tesla Model Y Long Range RWD (Maximum Range) (AT) | €49,990 | €0.00 | €2,738.40 | €3,806.25 | €7,344.00 | €13,888.65 | €231.48 | `wltp_combined` (`14.5`) | `AT@1.2.0-draft` |
| 3 | `AT` | INTERNAL | Renault Renault 5 E-Tech Techno 150 Comfort Range (AT) | €32,690 | €0.00 | €1,168.20 | €4,541.25 | €7,344.00 | €13,053.45 | €217.56 | `real_world` (`17.3`) | `AT@1.2.0-draft` |
| 4 | `AT` | INTERNAL | Renault Scenic E-Tech Iconic 220 Long Range (AT) | €50,490 | €0.00 | €1,548.60 | €5,407.50 | €7,344.00 | €14,300.10 | €238.34 | `real_world` (`20.6`) | `AT@1.2.0-draft` |
| 5 | `AT` | PUBLIC_ONLY | Skoda Elroq 60 (AT) | €51,050 | €0.00 | €1,860.00 | €3,963.75 | €7,344.00 | €13,167.75 | €219.46 | `wltp_combined` (`15.1`) | `AT@1.2.0-draft` |
| 6 | `AT` | INTERNAL | Kia EV3 Air Standard Range (AT) | €37,490 | €0.00 | €1,237.20 | €4,488.75 | €7,344.00 | €13,069.95 | €217.83 | `real_world` (`17.1`) | `AT@1.2.0-draft` |
| 7 | `AT` | PUBLIC_ONLY | JAECOO 5 BEV Comfort-Line (AT) | €30,990 | €0.00 | €1,473.00 | €4,331.25 | €7,344.00 | €13,148.25 | €219.14 | `wltp_combined` (`16.5`) | `AT@1.2.0-draft` |
| 8 | `DE` | PUBLIC_ONLY | Tesla Model 3 Long Range AWD (DE) | €49,990 | €0.00 | €0.00 | €3,690.36 | €7,416.90 | €11,107.26 | €185.12 | `wltp_combined` (`13.6`) | `DE@0.1.0-draft` |
| 9 | `DE` | PUBLIC_ONLY | Tesla Model S 100D (DE) | €108,420 | €0.00 | €0.00 | €4,612.95 | €7,416.90 | €12,029.85 | €200.50 | `wltp_combined` (`17.0`) | `DE@0.1.0-draft` |
| 10 | `DE` | INTERNAL | Renault Megane E-Tech Techno E-Tech elektrisch 220 (DE) | €35,250 | €0.00 | €0.00 | €4,260.19 | €7,416.90 | €11,677.09 | €194.62 | `wltp_combined` (`15.7`) | `DE@0.1.0-draft` |
| 11 | `DE` | INTERNAL | Renault Renault 4 E-Tech Evolution E-Tech elektrisch 120 Urban Range (DE) | €27,690 | €0.00 | €0.00 | €3,988.85 | €7,416.90 | €11,405.75 | €190.10 | `wltp_combined` (`14.7`) | `DE@0.1.0-draft` |
| 12 | `DE` | PUBLIC_ONLY | Skoda Enyaq 60 (SUV) (DE) | €43,490 | €0.00 | €0.00 | €4,070.25 | €7,416.90 | €11,487.15 | €191.45 | `wltp_combined` (`15.0`) | `DE@0.1.0-draft` |
| 13 | `DE` | INTERNAL | Kia EV6 Air 62.9 kWh RWD (125 kW) (DE) | €44,990 | €0.00 | €0.00 | €4,450.14 | €7,416.90 | €11,867.04 | €197.78 | `wltp_combined` (`16.4`) | `DE@0.1.0-draft` |
| 14 | `DE` | PUBLIC_ONLY | Peugeot 2008 / E-2008 ë- ELEKTRO 156 (51 kWh) (DE) | €40,700 | €0.00 | €0.00 | €4,151.65 | €7,416.90 | €11,568.55 | €192.81 | `wltp_combined` (`15.3`) | `DE@0.1.0-draft` |
| 15 | `DE` | PUBLIC_ONLY | Mercedes-Benz CLA 200 elektrisch (MMA, 800V) Standard (DE) | €49,421 | €0.00 | €0.00 | €3,337.61 | €7,416.90 | €10,754.50 | €179.24 | `wltp_combined` (`12.3`) | `DE@0.1.0-draft` |
| 16 | `DE` | PUBLIC_ONLY | Mercedes-Benz CLA 250 elektrisch (MMA, 800V) Standard (DE) | €52,872 | €0.00 | €0.00 | €3,364.74 | €7,416.90 | €10,781.64 | €179.69 | `wltp_combined` (`12.4`) | `DE@0.1.0-draft` |
| 17 | `DE` | PUBLIC_ONLY | Mercedes-Benz CLA 350 4MATIC elektrisch (MMA, 800V) Standard (DE) | €60,380 | €0.00 | €0.00 | €3,446.15 | €7,416.90 | €10,863.05 | €181.05 | `wltp_combined` (`12.7`) | `DE@0.1.0-draft` |
| 18 | `DE` | PUBLIC_ONLY | BMW iX1 eDrive20 (DE) | €49,400 | €0.00 | €0.00 | €3,853.17 | €7,416.90 | €11,270.07 | €187.83 | `wltp_combined` (`14.2`) | `DE@0.1.0-draft` |
| 19 | `DE` | INTERNAL | Dacia Spring Expression Electric 80 (DE) | €17,900 | €0.00 | €0.00 | €3,500.41 | €7,416.90 | €10,917.32 | €181.96 | `wltp_combined` (`12.9`) | `DE@0.1.0-draft` |
| 20 | `DE` | PUBLIC_ONLY | Citroen C3 Aircross ë- Elektro 113PS Extended Range (DE) | €30,840 | €0.00 | €0.00 | €4,409.44 | €7,416.90 | €11,826.34 | €197.11 | `wltp_combined` (`16.25`) | `DE@0.1.0-draft` |
