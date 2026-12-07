# CarAutopsy Vehicle Inventory Reconciliation Report

Generated: `2026-12-07` · Scope: consolidated research + canonical preview (no fabricated fields, S024/D-02/LOCAL_ONLY safeguards enforced)

## 1. Before vs. After Consolidation

| Metric | Count |
|---|---:|
| MOTOR ATLAS raw observations ingested | 542 |
| MOTOR ATLAS review correction applications (across 18 files) | 250 |
| Canonical catalogue records ingested (excl. 2 incomplete identity) | 122 |
| Owner-approved approximate candidates ingested | 10 |
| Eligible `PUBLIC_ONLY` NEXUS observations ingested (47 contributing / 167 eligible issues) | 476 |
| **Unique consolidated vehicle configurations** | **972** |
| Distinct manufacturers | 47 |
| Configurations with market price observation(s) | 489 |
| Configurations with power data | 653 |
| Configurations with battery data | 247 |
| Configurations with AT statutory Eigengewicht | 38 |
| Configurations with cross-source field conflicts flagged | 18 |
| Configurations carrying quarantine/retraction notices | 14 |
| Average configuration completeness score | 46.5 / 100 |
| SQLite database (`data/inventory/carautopsy.db`) | 972 configs · 2588 assertions · 520 prices |

## 2. Safeguards Preserved

- **S024 retracted/held issues excluded:** `[213, 216, 218, 222, 223]`
- **`LOCAL_ONLY` material:** excluded from ingestion.
- **Incomplete canonical identities excluded:** `fiat.500e.hatch.42kwh.json`, `tesla.model-y.juniper.rwd-60.json`
- **D-02 Tesla Model 3 quarantine (`tesla.model-3.highland.rwd-60.json`):** numerical values withheld; clean values sourced from NEXUS `#136`, `#142`, `#165`, `#169`.
- **Skoda Enyaq / Elroq 85x & RS continuous power:** retracted/withheld across all sources.

## 3. Tesla Consolidation Breakdown

Total consolidated Tesla configurations: **34**

| Config ID | Model | Variant | Battery (Usable / Gross) | Power (30m Cont / Peak) | AT Eigengewicht | Markets / Prices | Sources |
|---|---|---|---|---|---|---|---|
| `tesla.model-3.highland.long-range-awd.my2023.bev` | Model 3 | Long Range AWD | 79.0 / 83.0 kWh | — / 366.0 kW | — | AT €49,990 | 1 |
| `tesla.model-3.pre-highland.long-range-awd.my2021.bev` | Model 3 | Long Range AWD | 75.0 / 82.0 kWh | — / 338.0 kW | — | DE €58,990 | 1 |
| `tesla.model-3.highland.long-range-rwd.my2024.bev` | Model 3 | Long Range RWD | 79.0 / 83.0 kWh | — / 208.0 kW | — | AT €44,990 | 1 |
| `tesla.model-3.highland.performance.awd.my2024.bev` | Model 3 | Performance | 79.0 / 83.0 kWh | — / 338.0 kW | — | AT €59,990 | 1 |
| `tesla.model-3.pre-highland.performance.awd.my2021.bev` | Model 3 | Performance | 75.0 / 82.0 kWh | — / 338.0 kW | — | DE €64,990 | 1 |
| `tesla.model-3.pre-highland.standard-range-plus.rwd.my2021.bev` | Model 3 | Standard Range Plus | 55.0 / 60.0 kWh | — / 208.0 kW | — | DE €45,560 | 1 |
| `tesla.model-3.highland.standard-rwd.my2023.bev` | Model 3 | Standard Range RWD | 60.0 / 64.5 kWh | — / 208.0 kW | — | AT €36,990, DE €36,990 | 2 |
| `tesla.model-3.highland.standard-rwd.bev` | Model 3 | Standard Range RWD | 60.0 / 64.5 kWh | 88.0 / — kW | — | AT €37,970 | 5 |
| `tesla.model-3.standard-rwd.bev` | Model 3 | Standard Range RWD | — / — kWh | — / 208.0 kW | — | AT €36,990 | 1 |
| `tesla.model-3.highland.long-range-awd.bev` | Model 3 | Long Range AWD | — / — kWh | 153.0 / — kW | — | — | 1 |
| `tesla.model-3.highland.long-range-rwd.bev` | Model 3 | Long Range RWD | — / — kWh | 88.0 / — kW | — | — | 1 |
| `tesla.model-3.highland.performance.bev` | Model 3 | Performance | — / — kWh | 190.0 / — kW | — | — | 1 |
| `tesla.model-3.highland.standard-rwd.my2026.bev` | Model 3 | Standard Range RWD | — / — kWh | — / — kW | — | — | 1 |
| `tesla.model-s.facelift-2016.100d.awd.my2017.bev` | Model S | 100D | 95.0 / 100.0 kWh | — / 311.0 kW | — | DE €108,420 | 1 |
| `tesla.model-s.facelift-2016.75d.awd.my2016.bev` | Model S | 75D | 71.0 / 75.0 kWh | — / 311.0 kW | — | DE €85,000 | 1 |
| `tesla.model-s.palladium.dual-motor-awd.my2021.bev` | Model S | Dual Motor AWD | 95.0 / 100.0 kWh | — / 493.0 kW | — | AT €89,990, DE €89,990 | 2 |
| `tesla.model-s.facelift-2016.p100d.awd.my2016.bev` | Model S | P100D | 95.0 / 100.0 kWh | — / 500.0 kW | — | DE €145,420 | 1 |
| `tesla.model-s.palladium.plaid.awd.my2021.bev` | Model S | Plaid | 95.0 / 100.0 kWh | — / 750.0 kW | — | AT €109,990 | 1 |
| `tesla.model-x.original-2016.100d.awd.my2017.bev` | Model X | 100D | 95.0 / 100.0 kWh | — / 311.0 kW | — | DE €115,000 | 1 |
| `tesla.model-x.original-2016.75d.awd.my2016.bev` | Model X | 75D | 71.0 / 75.0 kWh | — / 311.0 kW | — | DE €95,000 | 1 |
| `tesla.model-x.palladium.dual-motor-awd.my2021.bev` | Model X | Dual Motor AWD | 95.0 / 100.0 kWh | — / 493.0 kW | — | AT €99,990 | 1 |
| `tesla.model-x.original-2016.p100d.awd.my2017.bev` | Model X | P100D | 95.0 / 100.0 kWh | — / 500.0 kW | — | DE €145,000 | 1 |
| `tesla.model-x.palladium.plaid.awd.my2021.bev` | Model X | Plaid | 95.0 / 100.0 kWh | — / 750.0 kW | — | AT €119,990 | 1 |
| `tesla.model-y.juniper.long-range-awd.my2025.bev` | Model Y | Long Range AWD | 79.0 / 83.0 kWh | — / 338.0 kW | — | AT €54,990 | 1 |
| `tesla.model-y.pre-juniper.long-range-awd.my2021.bev` | Model Y | Long Range AWD | 79.0 / 82.0 kWh | — / 338.0 kW | — | DE €55,990 | 1 |
| `tesla.model-y.juniper.long-range-rwd.bev` | Model Y | Long Range RWD (Maximum Range) | — / — kWh | 114.0 / 220.0 kW | 1953.0 kg | AT €50,990 | 5 |
| `tesla.model-y.juniper.long-range-rwd.my2025.bev` | Model Y | Long Range RWD (Maximum Range) | 79.0 / 83.0 kWh | — / 220.0 kW | — | AT €49,990 | 1 |
| `tesla.model-y.juniper.performance.awd.my2025.bev` | Model Y | Performance | 79.0 / 83.0 kWh | — / 338.0 kW | — | AT €62,990 | 1 |
| `tesla.model-y.pre-juniper.performance.awd.my2021.bev` | Model Y | Performance | 79.0 / 82.0 kWh | — / 338.0 kW | — | DE €65,990 | 1 |
| `tesla.model-y.juniper.standard-rwd.bev` | Model Y | Standard Range RWD | — / — kWh | 114.0 / 220.0 kW | 1981.0 kg | AT €40,990, AT €40,990 | 7 |
| `tesla.model-y.juniper.standard-rwd.my2025.bev` | Model Y | Standard Range RWD | 60.0 / 64.5 kWh | 114.0 / 220.0 kW | 1906.0 kg | AT €39,990, AT €39,990, DE €39,990 | 3 |
| `tesla.model-y.pre-juniper.standard-rwd.my2021.bev` | Model Y | Standard Range RWD | 60.0 / 64.5 kWh | — / 220.0 kW | — | DE €45,990 | 1 |
| `tesla.model-y.pre-juniper.long-range-awd.my2024.bev` | Model Y | Long Range AWD | 75.0 / 79.0 kWh | — / 255.0 kW | — | — | 1 |
| `tesla.model-y.pre-juniper.standard-rwd.my2024.bev` | Model Y | Standard Range RWD | 57.5 / 60.0 kWh | — / 220.0 kW | — | — | 1 |

## 4. Manufacturer Breakdown (Unique Consolidated Configurations)

| Manufacturer | Configurations |
|---|---:|
| Skoda | 137 |
| Volkswagen | 116 |
| BMW | 62 |
| Mercedes-Benz | 58 |
| Renault | 58 |
| Audi | 47 |
| Opel | 46 |
| Fiat | 44 |
| Dacia | 37 |
| Peugeot | 37 |
| Citroen | 34 |
| Tesla | 34 |
| SEAT | 28 |
| Cupra | 20 |
| Alfa Romeo | 17 |
| DS Automobiles | 17 |
| Toyota | 17 |
| XPeng | 16 |
| KGM | 14 |
| Kia | 14 |
| BYD | 11 |
| Hyundai | 10 |
| Leapmotor | 10 |
| Jeep | 9 |
| smart | 9 |
| Chery | 8 |
| MG | 8 |
| Abarth | 6 |
| Ford | 6 |
| NIO | 6 |
| Geely | 5 |
| Suzuki | 5 |
| Forthing | 4 |
| Lancia | 3 |
| Lotus | 3 |
| GAC | 2 |
| MINI | 2 |
| Rimac | 2 |
| Rolls-Royce | 2 |
| Alpine | 1 |
| Dongfeng | 1 |
| Firefly | 1 |
| Maxus | 1 |
| Mazda | 1 |
| Nissan | 1 |
| OMODA | 1 |
| Polestar | 1 |

## 5. P1 Research Gaps: FIRST100 Families with 0 Concrete Configurations (49 of 152)

| Target Rank | Family | Ledger Status | Sources Cited |
|---:|---|---|---:|
| 18 | Hyundai i20 | researched | 1 |
| — | Audi A4 | unattempted | 1 |
| — | BYD Dolphin | unattempted | 3 |
| — | BYD Dolphin G DM-i | unattempted | 1 |
| — | BYD Seal | researched | 1 |
| — | BYD Seal U / Seal U DM-i | researched | 4 |
| — | BYD Sealion 7 | researched | 1 |
| — | BYD Shark | researched | 1 |
| — | Chery Tiggo 4 | researched | 2 |
| — | Chery Tiggo 7 | researched | 1 |
| — | Chery Tiggo 8 | researched | 1 |
| — | Chery Tiggo 9 | researched | 3 |
| — | Dongfeng Mage | researched | 1 |
| — | Ford Explorer EV | researched | 2 |
| — | Ford Focus | researched | 1 |
| — | Ford Puma | researched | 1 |
| — | Ford Tourneo Courier / E-Tourneo Courier | researched | 1 |
| — | Forthing 4er | researched | 1 |
| — | Forthing 5er | researched | 1 |
| — | Forthing 7er | researched | 1 |
| — | Forthing 9er | researched | 1 |
| — | Honda CR-V | researched | 1 |
| — | Honda Civic | researched | 1 |
| — | Honda HR-V | researched | 1 |
| — | Honda Jazz | researched | 2 |
| — | Hyundai i10 | researched | 1 |
| — | JAECOO 5 | researched | 2 |
| — | JAECOO 7 | researched | 2 |
| — | JAECOO 8 | researched | 1 |
| — | KGM Actyon | researched | 1 |
| — | Kia EV6 | unattempted | 2 |
| — | Kia Niro | researched | 2 |
| — | MG HS | researched | 3 |
| — | MG ZS | researched | 2 |
| — | MG3 Hybrid+ | researched | 1 |
| — | MG4 EV | researched | 2 |
| — | MGS5 EV | researched | 2 |
| — | Mazda 3 | researched | 1 |
| — | Mazda CX-5 | researched | 1 |
| — | Mitsubishi ASX | researched | 1 |
| — | Nissan Leaf | researched | 2 |
| — | Nissan X-Trail | unattempted | 2 |
| — | OMODA 5 | researched | 3 |
| — | OMODA 7 | researched | 2 |
| — | OMODA 9 | researched | 1 |
| — | Peugeot 308 / 308 SW / e-308 | researched | 2 |
| — | Toyota C-HR | researched | 3 |
| — | VW ID. Polo | researched | 1 |
| — | VW ID.Buzz | researched | 1 |
