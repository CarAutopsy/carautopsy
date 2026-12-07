# CarAutopsy Vehicle Inventory Reconciliation Report

Generated: `2026-12-07` · Scope: consolidated research + canonical preview (no fabricated fields, S024/D-02/LOCAL_ONLY safeguards enforced)

## 1. Before vs. After Consolidation

| Metric | Count |
|---|---:|
| MOTOR ATLAS raw observations ingested | 542 |
| MOTOR ATLAS review correction applications (across 18 files) | 250 |
| Canonical catalogue records ingested (excl. 2 incomplete identity) | 122 |
| Owner-approved approximate candidates ingested | 10 |
| Eligible NEXUS observations ingested (PUBLIC_ONLY; 50 contributing / 170 eligible issues) | 595 |
| **Unique consolidated vehicle configurations** | **1110** |
| Distinct manufacturers | 49 |
| Configurations with market price observation(s) | 568 |
| Configurations with power data | 791 |
| Configurations with battery data | 313 |
| Configurations with AT statutory Eigengewicht | 38 |
| Configurations with cross-source field conflicts flagged | 21 |
| Configurations carrying quarantine/retraction notices | 60 |
| Average configuration completeness score | 48.5 / 100 |
| SQLite database (`data/inventory/carautopsy.db`) | 1110 configs · 3220 assertions · 636 prices |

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
| Skoda | 242 |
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
| XPeng | 28 |
| Cupra | 20 |
| Alfa Romeo | 17 |
| DS Automobiles | 17 |
| Toyota | 17 |
| KGM | 14 |
| Kia | 14 |
| BYD | 11 |
| EXEED | 11 |
| Hyundai | 10 |
| Leapmotor | 10 |
| MG | 10 |
| Jeep | 9 |
| smart | 9 |
| Chery | 8 |
| Abarth | 6 |
| Ford | 6 |
| JAECOO | 6 |
| NIO | 6 |
| Geely | 5 |
| Suzuki | 5 |
| Forthing | 4 |
| Lancia | 3 |
| Lotus | 3 |
| OMODA | 3 |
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
| Polestar | 1 |

## 5. P1 Research Gaps: FIRST100 Families with 0 Concrete Configurations (31 of 152)

| Target Rank | Family | Ledger Status | Sources Cited |
|---:|---|---|---:|
| 18 | Hyundai i20 | researched | 1 |
| — | Audi A4 | unattempted | 1 |
| — | BYD Dolphin | unattempted | 3 |
| — | BYD Dolphin G DM-i | unattempted | 1 |
| — | BYD Seal | researched | 1 |
| — | BYD Sealion 7 | researched | 1 |
| — | Dongfeng Mage | researched | 1 |
| — | Ford Explorer EV | researched | 2 |
| — | Ford Focus | researched | 1 |
| — | Forthing 4er | researched | 1 |
| — | Forthing 5er | researched | 1 |
| — | Forthing 7er | researched | 1 |
| — | Forthing 9er | researched | 1 |
| — | Honda CR-V | researched | 1 |
| — | Honda Civic | researched | 1 |
| — | Honda HR-V | researched | 1 |
| — | Honda Jazz | researched | 2 |
| — | Hyundai i10 | researched | 1 |
| — | KGM Actyon | researched | 1 |
| — | Kia EV6 | unattempted | 2 |
| — | Kia Niro | researched | 2 |
| — | MG3 Hybrid+ | researched | 1 |
| — | Mazda 3 | researched | 1 |
| — | Mazda CX-5 | researched | 1 |
| — | Mitsubishi ASX | researched | 1 |
| — | Nissan Leaf | researched | 2 |
| — | Nissan X-Trail | unattempted | 2 |
| — | Peugeot 308 / 308 SW / e-308 | researched | 2 |
| — | Toyota C-HR | researched | 3 |
| — | VW ID. Polo | researched | 1 |
| — | VW ID.Buzz | researched | 1 |

## 6. ROSETTA National & EU Identifier Crosswalk Summary

- Total unique ROSETTA identifier observations staged in SQLite: **0** (`4` exact duplicates merged; `0` Swiss non-M1 excluded)
- Eligible `OBSERVED` M1 linkable observations: **46**; linked: **34** (`46` links); unmatched: **12**
- Link match status breakdown: `{'AMBIGUOUS': 20, 'FAMILY_CANDIDATE': 26}` (Exact: 0, Family candidate: 26, Ambiguous: 8)
- LOCAL_ONLY `#294-#296` enrichment: **0** existing configs enriched, **0** new specs `{}`, **0** conflicts flagged

| Country | Observations | Linked Obs | Unique Configs Linked | Total Links |
|---|---:|---:|---:|---:|
| `CH` | 25 | 19 | 13 | 25 |
| `EU` | 21 | 15 | 13 | 21 |

| Identifier System | Observations | Configuration Links |
|---|---:|---:|
| `CH_TG` | 25 | 25 |
| `EU_TYPE_APPROVAL_TVV` | 21 | 21 |

### Top Manufacturer & Country Linkages

| Manufacturer | Country | Observations | Linked Obs | Unique Configs Linked | Total Links | Restricted Obs |
|---|---|---:|---:|---:|---:|---:|
| Chery | CH | 5 | 5 | 8 | 11 | 5 |
| Chery | EU | 5 | 5 | 8 | 11 | 5 |
| OMODA | CH | 8 | 8 | 2 | 8 | 8 |
| JAECOO | CH | 6 | 6 | 3 | 6 | 6 |
| JAECOO | EU | 6 | 6 | 3 | 6 | 6 |
| OMODA | EU | 4 | 4 | 2 | 4 | 4 |

### ROSETTA Source & Lane Dispositions

| Source | Disposition | Action | Rows Ingested |
|---|---|---|---:|
| NEXUS #289 | `DEFERRED_SCHEMA_BASELINE_NO_BULK_DATASET` | `KEEP_OPEN` | 0 |
| NEXUS #290 | `DEFERRED_CODE_PROPOSAL_NO_SYNTHETIC_ROWS` | `KEEP_OPEN` | 0 |
| CarAutopsy #311 | `PENDING_FROZEN_MANIFEST` | `COORDINATE_AWAIT_FREEZE` | 0 |
| CarAutopsy #312 | `PENDING_FROZEN_MANIFEST` | `COORDINATE_AWAIT_FREEZE` | 0 |

- **Mandatory stratified random cross-check:** 79/149 (`53.0%`) sampled across 14 strata (manifest SHA-256 `c67e07fdf36eaa6d...`).

## 7. XPeng & Chery Consolidation & Research Audit (#297 / #298 / #299 / #300 / #301)

| Brand | Before (`c9509220`) Configs / Avg | After (`R-INT-008`) Configs / Avg | Power (Before -> After) | Battery (Before -> After) | Prices (Before -> After) |
|---|---|---|---|---|---|
| XPeng | `17` / `36.2%` | `28` / `91.8%` | `0` -> `25` | `6` -> `25` | `15` -> `28` |
| Chery | `8` / `58.8%` | `8` / `24.4%` | `7` -> `1` | `0` -> `0` | `6` -> `6` |
| OMODA | `4` / `35.0%` | `3` / `18.3%` | `1` -> `1` | `0` -> `0` | `0` -> `0` |
| JAECOO | `1` / `35.0%` | `6` / `10.0%` | `0` -> `0` | `0` -> `0` | `0` -> `0` |
| EXEED | `0` / `0.0%` | `11` / `30.0%` | `0` -> `3` | `0` -> `3` | `0` -> `7` |

- **#301 XPENG B002 (`d5653c6` / `2d8a591`):** Populated G6/G9/P7+/X9/L03/original P7 variants and DE/AT/NL/NO/SE prices; original `P7` kept separate from `P7+`, historical `G9` (`Oct 2025 Historical`) separate from facelift `G9`, and `L03 PowerX Long Range (EREV)` separate from `L03` BEV. Rated power retained provisionally in assertions; German kerb mass mapped strictly to `curb_weight_kg`; `p7plus-de-2026-02` flagged narrative-only.
- **#314 XPENG Swiss reproduction:** Reproduced all `33` `CH_TG` rows in `ch-036.jsonl` and `ch-037.jsonl`, correcting `#301`'s `0 XPENG rows` negative scan error.
- **#299 OMODA/JAECOO (`48c93e8`) & #300 EXEED (`140619f`):** Ingested `10` Swiss TAS rows (`20` `CH_TG`+`EU` obs), resolving `RD-B001-C02` via `off_vehicle_charging_index`, plus `11` EXEED CN observations with `CNY` prices and CLTC ranges preserved separately from WLTP.
- **R-INT-010 XPENG B003 (`c9a0615`) & MG B001 (`a9d9208`):** Applied `13` B002 visual-render corrections across `12` configs (X9 LR NCM/110/106.7 kWh & DC 542; G6 LR rated 110 kW / 440 Nm; G6 AWD DC 451; G9 DC 445/525 mapping; L03 visually confirmed), added `3` G9L Ultra variants (DE 74.600/79.600/85.600 EUR, AT from 75.600 EUR, 110-kWh-NCM, 270/430 kW, 591/553 km, 540 kW DC), enriched `7` MG configs and added `2` MG IM5 configs from sha256-pinned media.mgmotor.eu sources (missing values stay null, zero null-to-zero coercions).

## 8. Lossless EU 274 Reconciliation & R-INT-007 Correctness Repairs

- **PR #314 EU lossless reconciliation:** `0` raw EU input rows = `0` identical TVV registration duplicates + `0` distinct sub-TVVs (`0` distinct sub-TVVs restored from R-INT-007's 5-tuple collapse) -> `21` total staged EU observations after `#298`/`#299`.
- **PR #318 ADEME Quarantine Repair:** `0` records read (`payload_bound_to_metadata=None`); strictly quarantined (`matched_existing_configs=0`, `body_styles_populated=0`, `None` matches / `None` body styles withheld in `rosetta_ademe_318_quarantine.json`).
- **Chery `#298`/`#299` Power & Mass Semantics Repair:** Swiss TAS `max_net_power_kw` and `running_order_min_kg` kept strictly as scoped register assertions (`swiss_tas_max_net_power_kw`, `swiss_tas_running_order_mass_kg`); zero unsupported promotions into canonical `combustion_power_kw` or `curb_weight_kg`.
- **PR #316 German KBA commercial models:** `0` TSN-only rows isolated under `DE_KBA_HHN_PARTIAL`.
