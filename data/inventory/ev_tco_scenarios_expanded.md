# Expanded European EV TCO Scenarios (R-INT-010 Wave 2)

Scenarios: **20** · Markets: `{'AT': 18, 'DE': 2}` · Visibility: `{'INTERNAL': 10, 'PUBLIC_ONLY': 10}` · Distinct make+model families: **20**

Every scenario is computed live via `scripts/tco_engine.calculate_tco(..., allow_draft=True, country=market, scenario_registration_date="2026-01-15")` from evidenced inventory specs and offers only (zero fabrication).

**`total_5y_eur` = 5y Operating + Tax (list price excluded; depreciation not modeled in engine v0.5.0).**

| # | Market | Visibility | Vehicle | List Price | NOVA | 5y Tax | 5y Energy | 5y Maint/Ins/Tyres/Insp | 5y Operating + Tax Total | Monthly | Energy Basis | Pack |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| 1 | `AT` | INTERNAL | Volkswagen ID.3 Style 79 kWh (AT) | €48,490 | €0.00 | €1,843.80 | €4,725.00 | €7,344.00 | €13,912.80 | €231.88 | `real_world` (`18.0`) | `AT@1.2.0-draft` |
| 2 | `AT` | PUBLIC_ONLY | Tesla Model Y Standard Range RWD (AT) | €39,990 | €0.00 | €2,653.80 | €3,438.75 | €7,344.00 | €13,436.55 | €223.94 | `wltp_combined` (`13.1`) | `AT@1.2.0-draft` |
| 3 | `AT` | INTERNAL | Renault Megane E-Tech Esprit Alpine E-Tech elektrisch 220 (AT) | €41,490 | €0.00 | €1,269.60 | €4,121.25 | €7,344.00 | €12,734.85 | €212.25 | `wltp_combined` (`15.7`) | `AT@1.2.0-draft` |
| 4 | `AT` | INTERNAL | Renault Renault 4 E-Tech Techno E-Tech elektrisch 150 Comfort Range (AT) | €34,790 | €0.00 | €1,056.60 | €3,963.75 | €7,344.00 | €12,364.35 | €206.07 | `wltp_combined` (`15.1`) | `AT@1.2.0-draft` |
| 5 | `AT` | INTERNAL | Renault Renault 5 E-Tech Techno 150 Comfort Range (AT) | €32,690 | €0.00 | €1,168.20 | €4,541.25 | €7,344.00 | €13,053.45 | €217.56 | `real_world` (`17.3`) | `AT@1.2.0-draft` |
| 6 | `AT` | INTERNAL | Renault Scenic E-Tech Iconic 220 Long Range (AT) | €50,490 | €0.00 | €1,548.60 | €5,407.50 | €7,344.00 | €14,300.10 | €238.34 | `real_world` (`20.6`) | `AT@1.2.0-draft` |
| 7 | `AT` | PUBLIC_ONLY | Skoda Elroq 60 (150 kW / 204 PS) (AT) | €37,820 | €0.00 | €1,860.00 | €4,147.50 | €7,344.00 | €13,351.50 | €222.53 | `wltp_combined` (`15.8`) | `AT@1.2.0-draft` |
| 8 | `AT` | PUBLIC_ONLY | Skoda Enyaq 60 (AT) | €44,780 | €0.00 | €1,834.80 | €4,068.75 | €7,344.00 | €13,247.55 | €220.79 | `wltp_combined` (`15.5`) | `AT@1.2.0-draft` |
| 9 | `AT` | PUBLIC_ONLY | Skoda Enyaq Coupe 60 (AT) | €47,480 | €0.00 | €1,840.20 | €4,121.25 | €7,344.00 | €13,305.45 | €221.76 | `wltp_combined` (`15.7`) | `AT@1.2.0-draft` |
| 10 | `AT` | INTERNAL | Dacia Spring Expression Electric 80 (AT) | €17,990 | €0.00 | €430.80 | €3,386.25 | €7,344.00 | €11,161.05 | €186.02 | `wltp_combined` (`12.9`) | `AT@1.2.0-draft` |
| 11 | `AT` | PUBLIC_ONLY | Fiat Grande Panda Elektro (AT) | €23,900 | €0.00 | €744.00 | €4,383.75 | €7,344.00 | €12,471.75 | €207.86 | `wltp_combined` (`16.7`) | `AT@1.2.0-draft` |
| 12 | `AT` | INTERNAL | Ford Puma Gen-E Black Edition (AT 46.8 kWh) (AT) | €39,390 | €0.00 | €758.40 | €3,596.25 | €7,344.00 | €11,698.65 | €194.98 | `wltp_combined` (`13.7`) | `AT@1.2.0-draft` |
| 13 | `AT` | INTERNAL | Nissan Leaf Engage+ (AT) | €40,650 | €0.00 | €1,690.80 | €3,622.50 | €7,344.00 | €12,657.30 | €210.95 | `wltp_combined` (`13.8`) | `AT@1.2.0-draft` |
| 14 | `AT` | PUBLIC_ONLY | smart #3 Pro (AT) | €36,300 | €0.00 | €1,449.00 | €4,515.00 | €7,344.00 | €13,308.00 | €221.80 | `wltp_combined` (`17.2`) | `AT@1.2.0-draft` |
| 15 | `AT` | PUBLIC_ONLY | smart #5 BRABUS (AT) | €59,600 | €0.00 | €4,252.80 | €5,223.75 | €7,344.00 | €16,820.55 | €280.34 | `wltp_combined` (`19.9`) | `AT@1.2.0-draft` |
| 16 | `AT` | PUBLIC_ONLY | Suzuki Vitara / e Vitara e Vitara 61 kWh 2WD shine (128 kW / 174 PS, Stand Jan 2026) (AT) | €36,590 | €0.00 | €1,383.00 | €3,963.75 | €7,344.00 | €12,690.75 | €211.51 | `wltp_combined` (`15.1`) | `AT@1.2.0-draft` |
| 17 | `AT` | INTERNAL | BYD Seal Excellence (AWD 390 kW / 82.5 kWh LFP) (AT) | €53,990 | €0.00 | €4,069.80 | €4,777.50 | €7,344.00 | €16,191.30 | €269.85 | `wltp_combined` (`18.2`) | `AT@1.2.0-draft` |
| 18 | `AT` | INTERNAL | BYD Sealion 7 Design (AWD) (AT) | €36,990 | €0.00 | €4,285.20 | €5,617.50 | €7,344.00 | €17,246.70 | €287.44 | `wltp_combined` (`21.4`) | `AT@1.2.0-draft` |
| 19 | `DE` | PUBLIC_ONLY | Leapmotor B05 Life (DE) | €27,900 | €0.00 | €0.00 | €3,798.90 | €7,416.90 | €11,215.80 | €186.93 | `wltp_combined` (`14.0`) | `DE@0.1.0-draft` |
| 20 | `DE` | PUBLIC_ONLY | Leapmotor B10 BEV EU (Zaragoza) ProMax EU-DESIGN (DE) | €34,900 | €0.00 | €0.00 | €4,775.76 | €7,416.90 | €12,192.66 | €203.21 | `wltp_combined` (`17.6`) | `DE@0.1.0-draft` |
