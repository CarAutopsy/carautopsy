# Expanded European EV TCO Scenarios (R-INT-010 Wave 2)

Scenarios: **20** · Markets: `{'AT': 17, 'DE': 3}` · Visibility: `{'INTERNAL': 9, 'PUBLIC_ONLY': 11}` · Distinct make+model families: **20**

Every scenario is computed live via `scripts/tco_engine.calculate_tco(..., allow_draft=True, country=market, scenario_registration_date="2026-01-15")` from evidenced inventory specs and offers only (zero fabrication).

**`total_5y_eur` = 5y Operating + Tax (list price excluded; depreciation not modeled in engine v0.5.0).**

| # | Market | Visibility | Vehicle | List Price | NOVA | 5y Tax | 5y Energy | 5y Maint/Ins/Tyres/Insp | 5y Operating + Tax Total | Monthly | Energy Basis | Pack |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| 1 | `AT` | INTERNAL | Volkswagen ID.3 Style 79 kWh (AT) | €48,490 | €0.00 | €1,843.80 | €4,725.00 | €7,344.00 | €13,912.80 | €231.88 | `real_world` (`18.0`) | `AT@1.2.0-draft` |
| 2 | `AT` | PUBLIC_ONLY | Tesla Model 3 Long Range AWD (AT) | €49,990 | €0.00 | €3,746.40 | €3,570.00 | €7,344.00 | €14,660.40 | €244.34 | `wltp_combined` (`13.6`) | `AT@1.2.0-draft` |
| 3 | `AT` | PUBLIC_ONLY | Tesla Model Y Long Range RWD (Maximum Range) (AT) | €49,990 | €0.00 | €2,738.40 | €3,806.25 | €7,344.00 | €13,888.65 | €231.48 | `wltp_combined` (`14.5`) | `AT@1.2.0-draft` |
| 4 | `AT` | INTERNAL | Renault Renault 4 E-Tech Techno E-Tech elektrisch 150 Comfort Range (AT) | €34,790 | €0.00 | €1,056.60 | €3,963.75 | €7,344.00 | €12,364.35 | €206.07 | `wltp_combined` (`15.1`) | `AT@1.2.0-draft` |
| 5 | `AT` | INTERNAL | Renault Renault 5 E-Tech Roland Garros E-Tech elektrisch 150 Comfort Range (AT) | €36,590 | €0.00 | €1,168.20 | €3,727.50 | €7,344.00 | €12,239.70 | €204.00 | `wltp_combined` (`14.2`) | `AT@1.2.0-draft` |
| 6 | `AT` | INTERNAL | Renault Scenic E-Tech Iconic 220 Long Range (AT) | €50,490 | €0.00 | €1,548.60 | €5,407.50 | €7,344.00 | €14,300.10 | €238.34 | `real_world` (`20.6`) | `AT@1.2.0-draft` |
| 7 | `AT` | PUBLIC_ONLY | Skoda Elroq 60 (AT) | €51,050 | €0.00 | €1,860.00 | €3,963.75 | €7,344.00 | €13,167.75 | €219.46 | `wltp_combined` (`15.1`) | `AT@1.2.0-draft` |
| 8 | `AT` | PUBLIC_ONLY | Skoda Enyaq 60 (SUV) (AT) | €44,780 | €0.00 | €1,885.20 | €3,937.50 | €7,344.00 | €13,166.70 | €219.45 | `wltp_combined` (`15.0`) | `AT@1.2.0-draft` |
| 9 | `AT` | INTERNAL | Kia EV3 Air Standard Range (AT) | €37,490 | €0.00 | €1,237.20 | €4,488.75 | €7,344.00 | €13,069.95 | €217.83 | `real_world` (`17.1`) | `AT@1.2.0-draft` |
| 10 | `AT` | PUBLIC_ONLY | Fiat 600e 600 Elektro ICON (AT) | €31,149 | €0.00 | €921.00 | €3,963.75 | €7,344.00 | €12,228.75 | €203.81 | `wltp_combined` (`15.1`) | `AT@1.2.0-draft` |
| 11 | `AT` | PUBLIC_ONLY | BYD Atto 2 Standard (AT) | €29,990 | €0.00 | €1,056.00 | €4,200.00 | €7,344.00 | €12,600.00 | €210.00 | `wltp_combined` (`16.0`) | `AT@1.2.0-draft` |
| 12 | `AT` | INTERNAL | BYD Dolphin Comfort (60.4 kWh) (AT) | €36,990 | €0.00 | €1,214.40 | €4,173.75 | €7,344.00 | €12,732.15 | €212.20 | `wltp_combined` (`15.9`) | `AT@1.2.0-draft` |
| 13 | `AT` | PUBLIC_ONLY | BYD Dolphin Surf Active 30 kWh (AT) | €22,890 | €0.00 | €504.60 | €4,068.75 | €7,344.00 | €11,917.35 | €198.62 | `wltp_combined` (`15.5`) | `AT@1.2.0-draft` |
| 14 | `AT` | INTERNAL | BYD Seal Design (RWD 230 kW / 82.5 kWh LFP) (AT) | €50,990 | €0.00 | €2,004.00 | €4,357.50 | €7,344.00 | €13,705.50 | €228.43 | `wltp_combined` (`16.6`) | `AT@1.2.0-draft` |
| 15 | `AT` | PUBLIC_ONLY | BYD Sealion 7 Comfort (AT) | €49,990 | €0.00 | €2,422.80 | €5,223.75 | €7,344.00 | €14,990.55 | €249.84 | `wltp_combined` (`19.9`) | `AT@1.2.0-draft` |
| 16 | `AT` | PUBLIC_ONLY | BYD Tang Standard (AT) | €72,000 | €0.00 | €4,866.00 | €6,300.00 | €7,344.00 | €18,510.00 | €308.50 | `wltp_combined` (`24.0`) | `AT@1.2.0-draft` |
| 17 | `AT` | PUBLIC_ONLY | JAECOO 5 BEV Comfort-Line (AT) | €30,990 | €0.00 | €1,473.00 | €4,331.25 | €7,344.00 | €13,148.25 | €219.14 | `wltp_combined` (`16.5`) | `AT@1.2.0-draft` |
| 18 | `DE` | PUBLIC_ONLY | Tesla Model S 100D (DE) | €108,420 | €0.00 | €0.00 | €4,612.95 | €7,416.90 | €12,029.85 | €200.50 | `wltp_combined` (`17.0`) | `DE@0.1.0-draft` |
| 19 | `DE` | INTERNAL | Renault Megane E-Tech Techno E-Tech elektrisch 220 (DE) | €35,250 | €0.00 | €0.00 | €4,260.19 | €7,416.90 | €11,677.09 | €194.62 | `wltp_combined` (`15.7`) | `DE@0.1.0-draft` |
| 20 | `DE` | INTERNAL | Kia EV6 Air 62.9 kWh RWD (125 kW) (DE) | €44,990 | €0.00 | €0.00 | €4,450.14 | €7,416.90 | €11,867.04 | €197.78 | `wltp_combined` (`16.4`) | `DE@0.1.0-draft` |
