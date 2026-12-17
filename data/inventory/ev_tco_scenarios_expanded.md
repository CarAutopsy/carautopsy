# Expanded European EV TCO Scenarios (R-INT-010 Wave 2)

Scenarios: **20** · Markets: `{'AT': 20}` · Visibility: `{'INTERNAL': 5, 'PUBLIC_ONLY': 15}` · Distinct make+model families: **20**

Every scenario is computed live via `scripts/tco_engine.calculate_tco(..., allow_draft=True, country=market, scenario_registration_date="2026-01-15")` from evidenced inventory specs and offers only (zero fabrication).

**`total_5y_eur` = 5y Operating + Tax (list price excluded; depreciation not modeled in engine v0.5.0).**

| # | Market | Visibility | Vehicle | List Price | NOVA | 5y Tax | 5y Energy | 5y Maint/Ins/Tyres/Insp | 5y Operating + Tax Total | Monthly | Energy Basis | Pack |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| 1 | `AT` | INTERNAL | Volkswagen ID. Polo GTI (AT) | €38,990 | €0.00 | €861.00 | €3,727.50 | €7,344.00 | €11,932.50 | €198.88 | `wltp_combined` (`14.2`) | `AT@1.2.0-draft` |
| 2 | `AT` | PUBLIC_ONLY | Volkswagen ID.3 ID.3 Neo (50 kWh) Life (AT) | €36,690 | €0.00 | €1,563.00 | €4,541.25 | €7,344.00 | €13,448.25 | €224.14 | `real_world` (`17.3`) | `AT@1.2.0-draft` |
| 3 | `AT` | PUBLIC_ONLY | Volkswagen ID.4 ID.4 Pro Performance (77 kWh) Max (AT) | €56,790 | €0.00 | €1,993.20 | €5,985.00 | €7,344.00 | €15,322.20 | €255.37 | `real_world` (`22.8`) | `AT@1.2.0-draft` |
| 4 | `AT` | PUBLIC_ONLY | Volkswagen ID.7 ID.7 Pro (AT) | €52,490 | €0.00 | €2,437.20 | €4,751.25 | €7,344.00 | €14,532.45 | €242.21 | `real_world` (`18.1`) | `AT@1.2.0-draft` |
| 5 | `AT` | INTERNAL | Volkswagen ID.Buzz GTX 4MOTION KR (250 kW) (AT) | €75,902 | €0.00 | €3,507.60 | €4,961.25 | €7,344.00 | €15,812.85 | €263.55 | `wltp_combined` (`18.9`) | `AT@1.2.0-draft` |
| 6 | `AT` | PUBLIC_ONLY | Volkswagen Polo ID. Life 155 kW (211 PS) 52 kWh (AT) | €33,790 | €0.00 | €781.80 | €3,491.25 | €7,344.00 | €11,617.05 | €193.62 | `wltp_combined` (`13.3`) | `AT@1.2.0-draft` |
| 7 | `AT` | PUBLIC_ONLY | Tesla Model 3 Long Range AWD (AT) | €49,990 | €0.00 | €3,611.40 | €3,570.00 | €7,344.00 | €14,525.40 | €242.09 | `wltp_combined` (`13.6`) | `AT@1.2.0-draft` |
| 8 | `AT` | PUBLIC_ONLY | Tesla Model Y Long Range AWD (AT) | €54,990 | €0.00 | €4,194.60 | €3,937.50 | €7,344.00 | €15,476.10 | €257.94 | `wltp_combined` (`15.0`) | `AT@1.2.0-draft` |
| 9 | `AT` | PUBLIC_ONLY | Renault 4 E-Tech Evolution (AT) | €29,560 | €0.00 | €963.00 | €3,911.25 | €7,344.00 | €12,218.25 | €203.64 | `wltp_combined` (`14.9`) | `AT@1.2.0-draft` |
| 10 | `AT` | PUBLIC_ONLY | Renault Kangoo E-Tech Electric Equilibre (M1 Passenger) Standard (AT) | €35,950 | €0.00 | €1,307.40 | €5,040.00 | €7,344.00 | €13,691.40 | €228.19 | `wltp_combined` (`19.2`) | `AT@1.2.0-draft` |
| 11 | `AT` | INTERNAL | Renault Megane E-Tech Esprit Alpine E-Tech elektrisch 220 (AT) | €41,490 | €0.00 | €1,269.60 | €4,121.25 | €7,344.00 | €12,734.85 | €212.25 | `wltp_combined` (`15.7`) | `AT@1.2.0-draft` |
| 12 | `AT` | INTERNAL | Renault Renault 4 E-Tech Evolution E-Tech elektrisch 120 Urban Range (AT) | €29,690 | €0.00 | €963.00 | €3,858.75 | €7,344.00 | €12,165.75 | €202.76 | `wltp_combined` (`14.7`) | `AT@1.2.0-draft` |
| 13 | `AT` | PUBLIC_ONLY | Renault Renault 5 E-Tech 5 E-Tech Electric 150 PS comfort range Techno (AT) | €32,690 | €0.00 | €1,033.20 | €3,727.50 | €7,344.00 | €12,104.70 | €201.75 | `wltp_combined` (`14.2`) | `AT@1.2.0-draft` |
| 14 | `AT` | INTERNAL | Renault Scenic E-Tech Esprit Alpine E-Tech elektrisch 220 Long Range (AT) | €48,990 | €0.00 | €1,406.40 | €4,620.00 | €7,344.00 | €13,370.40 | €222.84 | `wltp_combined` (`17.6`) | `AT@1.2.0-draft` |
| 15 | `AT` | PUBLIC_ONLY | Renault Twingo E-Tech Electric 80 Urban Range Standard (AT) | €19,990 | €0.00 | €437.40 | €3,307.50 | €7,344.00 | €11,088.90 | €184.81 | `wltp_combined` (`12.6`) | `AT@1.2.0-draft` |
| 16 | `AT` | PUBLIC_ONLY | Skoda Elroq 50 (AT) | €43,980 | €0.00 | €1,813.20 | €4,147.50 | €7,344.00 | €13,304.70 | €221.75 | `wltp_combined` (`15.8`) | `AT@1.2.0-draft` |
| 17 | `AT` | PUBLIC_ONLY | Skoda Enyaq 60 (AT) | €44,780 | €0.00 | €1,834.80 | €4,068.75 | €7,344.00 | €13,247.55 | €220.79 | `wltp_combined` (`15.5`) | `AT@1.2.0-draft` |
| 18 | `AT` | PUBLIC_ONLY | Skoda Enyaq Coupe 60 (AT) | €47,480 | €0.00 | €1,840.20 | €4,121.25 | €7,344.00 | €13,305.45 | €221.76 | `wltp_combined` (`15.7`) | `AT@1.2.0-draft` |
| 19 | `AT` | PUBLIC_ONLY | Kia EV3 (58,3 kWh) Air (AT) | €37,490 | €0.00 | €1,185.00 | €3,911.25 | €7,344.00 | €12,440.25 | €207.34 | `wltp_combined` (`14.9`) | `AT@1.2.0-draft` |
| 20 | `AT` | PUBLIC_ONLY | Kia EV4 Hatchback 58.3 kWh FWD Air (150 kW) (AT) | €39,590 | €0.00 | €1,204.80 | €3,858.75 | €7,344.00 | €12,407.55 | €206.79 | `wltp_combined` (`14.7`) | `AT@1.2.0-draft` |
