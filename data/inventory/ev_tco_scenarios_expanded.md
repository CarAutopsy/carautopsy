# Expanded European EV TCO Scenarios (R-INT-010 Wave 2)

Scenarios: **20** · Markets: `{'AT': 20}` · Visibility: `{'INTERNAL': 7, 'PUBLIC_ONLY': 13}` · Distinct make+model families: **20**

Every scenario is computed live via `scripts/tco_engine.calculate_tco(..., allow_draft=True, country=market, scenario_registration_date="2026-01-15")` from evidenced inventory specs and offers only (zero fabrication).

**`total_5y_eur` = 5y Operating + Tax (list price excluded; depreciation not modeled in engine v0.5.0).**

| # | Market | Visibility | Vehicle | List Price | NOVA | 5y Tax | 5y Energy | 5y Maint/Ins/Tyres/Insp | 5y Operating + Tax Total | Monthly | Energy Basis | Pack |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| 1 | `AT` | INTERNAL | Volkswagen ID. Polo Trend 37 kWh (AT) | €25,490 | €0.00 | €769.20 | €3,622.50 | €7,344.00 | €11,735.70 | €195.59 | `wltp_combined` (`13.8`) | `AT@1.2.0-draft` |
| 2 | `AT` | PUBLIC_ONLY | Volkswagen ID.3 Neo (50 kWh) Life (AT) | €36,690 | €0.00 | €1,843.80 | €4,541.25 | €7,344.00 | €13,729.05 | €228.82 | `real_world` (`17.3`) | `AT@1.2.0-draft` |
| 3 | `AT` | INTERNAL | Volkswagen ID.7 GTX 4MOTION 250 kW - 86 kWh (AT) | €70,890 | €0.00 | €2,893.20 | €4,200.00 | €7,344.00 | €14,437.20 | €240.62 | `wltp_combined` (`16.0`) | `AT@1.2.0-draft` |
| 4 | `AT` | INTERNAL | Volkswagen ID.Buzz GTX 4MOTION KR (250 kW) (AT) | €75,902 | €0.00 | €3,526.20 | €5,617.50 | €7,344.00 | €16,487.70 | €274.80 | `wltp_combined` (`21.4`) | `AT@1.2.0-draft` |
| 5 | `AT` | PUBLIC_ONLY | Volkswagen Polo ID. Life 155 kW (211 PS) 52 kWh (AT) | €33,790 | €0.00 | €794.40 | €3,491.25 | €7,344.00 | €11,629.65 | €193.83 | `wltp_combined` (`13.3`) | `AT@1.2.0-draft` |
| 6 | `AT` | PUBLIC_ONLY | Tesla Model 3 Long Range AWD (AT) | €49,990 | €0.00 | €3,611.40 | €3,570.00 | €7,344.00 | €14,525.40 | €242.09 | `wltp_combined` (`13.6`) | `AT@1.2.0-draft` |
| 7 | `AT` | PUBLIC_ONLY | Tesla Model Y Long Range RWD (Maximum Range) (AT) | €49,990 | €0.00 | €2,738.40 | €3,806.25 | €7,344.00 | €13,888.65 | €231.48 | `wltp_combined` (`14.5`) | `AT@1.2.0-draft` |
| 8 | `AT` | PUBLIC_ONLY | Renault 4 E-Tech Evolution (AT) | €29,560 | €0.00 | €963.00 | €3,911.25 | €7,344.00 | €12,218.25 | €203.64 | `wltp_combined` (`14.9`) | `AT@1.2.0-draft` |
| 9 | `AT` | INTERNAL | Renault Megane E-Tech Techno E-Tech elektrisch 220 (AT) | €38,490 | €0.00 | €1,134.60 | €4,121.25 | €7,344.00 | €12,599.85 | €210.00 | `wltp_combined` (`15.7`) | `AT@1.2.0-draft` |
| 10 | `AT` | INTERNAL | Renault Renault 4 E-Tech Evolution E-Tech elektrisch 120 Urban Range (AT) | €29,690 | €0.00 | €963.00 | €3,858.75 | €7,344.00 | €12,165.75 | €202.76 | `wltp_combined` (`14.7`) | `AT@1.2.0-draft` |
| 11 | `AT` | PUBLIC_ONLY | Renault Renault 5 E-Tech 5 E-Tech Electric 150 PS comfort range Techno (AT) | €32,690 | €0.00 | €1,033.20 | €3,727.50 | €7,344.00 | €12,104.70 | €201.75 | `wltp_combined` (`14.2`) | `AT@1.2.0-draft` |
| 12 | `AT` | INTERNAL | Renault Scenic E-Tech Esprit Alpine E-Tech elektrisch 220 Long Range (AT) | €48,990 | €0.00 | €1,548.60 | €4,620.00 | €7,344.00 | €13,512.60 | €225.21 | `wltp_combined` (`17.6`) | `AT@1.2.0-draft` |
| 13 | `AT` | PUBLIC_ONLY | Renault Twingo E-Tech Electric 80 Urban Range Standard (AT) | €19,990 | €0.00 | €420.00 | €3,333.75 | €7,344.00 | €11,097.75 | €184.96 | `wltp_combined` (`12.7`) | `AT@1.2.0-draft` |
| 14 | `AT` | PUBLIC_ONLY | Skoda Elroq 50 (AT) | €43,980 | €0.00 | €1,813.20 | €4,147.50 | €7,344.00 | €13,304.70 | €221.75 | `wltp_combined` (`15.8`) | `AT@1.2.0-draft` |
| 15 | `AT` | PUBLIC_ONLY | Skoda Elroq 50 (52 kWh net, 125 kW max / 70 kW 30-min, MY2026) Standard (AT) | €37,780 | €0.00 | €1,813.20 | €4,121.25 | €7,344.00 | €13,278.45 | €221.31 | `wltp_combined` (`15.7`) | `AT@1.2.0-draft` |
| 16 | `AT` | PUBLIC_ONLY | Skoda Elroq 85 (77 kWh net, 210 kW max / 89 kW 30-min, MY2026) Standard (AT) | €53,850 | €0.00 | €2,491.20 | €3,990.00 | €7,344.00 | €13,825.20 | €230.42 | `wltp_combined` (`15.2`) | `AT@1.2.0-draft` |
| 17 | `AT` | PUBLIC_ONLY | Skoda Enyaq 60 (AT) | €44,780 | €0.00 | €2,557.20 | €4,068.75 | €7,344.00 | €13,969.95 | €232.83 | `wltp_combined` (`15.5`) | `AT@1.2.0-draft` |
| 18 | `AT` | PUBLIC_ONLY | Skoda Enyaq Coupe 60 (AT) | €47,480 | €0.00 | €1,896.00 | €3,963.75 | €7,344.00 | €13,203.75 | €220.06 | `wltp_combined` (`15.1`) | `AT@1.2.0-draft` |
| 19 | `AT` | INTERNAL | Kia EV3 Air Standard Range (AT) | €37,490 | €0.00 | €1,237.20 | €4,488.75 | €7,344.00 | €13,069.95 | €217.83 | `real_world` (`17.1`) | `AT@1.2.0-draft` |
| 20 | `AT` | PUBLIC_ONLY | Mercedes-Benz CLA 200 elektrisch (MMA, 800V) Standard (AT) | €46,635 | €0.00 | €3,336.00 | €3,228.75 | €7,344.00 | €13,908.75 | €231.81 | `wltp_combined` (`12.3`) | `AT@1.2.0-draft` |
