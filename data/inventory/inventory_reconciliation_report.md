# CarAutopsy Vehicle Inventory Reconciliation Report

Generated: `2026-12-07` · Scope: consolidated research + canonical preview (no fabricated fields, S024/D-02/LOCAL_ONLY safeguards enforced)

## 1. Before vs. After Consolidation

| Metric | Count |
|---|---:|
| MOTOR ATLAS raw observations ingested | 542 |
| MOTOR ATLAS review correction applications (across 18 files) | 250 |
| Canonical catalogue records ingested (excl. 2 incomplete identity) | 122 |
| Owner-approved approximate candidates ingested | 10 |
| Eligible NEXUS observations ingested (PUBLIC_ONLY; 61 contributing / 201 eligible issues) | 706 |
| **Unique consolidated vehicle configurations** | **1798** |
| Distinct manufacturers | 55 |
| Configurations with market price observation(s) | 1070 |
| Configurations with power data | 1427 |
| Configurations with battery data | 568 |
| Configurations with AT statutory Eigengewicht | 398 |
| Configurations with cross-source field conflicts flagged | 31 |
| Configurations carrying quarantine/retraction notices | 256 |
| Average configuration completeness score | 56.8 / 100 |
| SQLite database (`data/inventory/carautopsy.db`) | 1787 configs · 7640 assertions · 1466 prices |

## 2. Safeguards Preserved

- **S024 retracted/held issues excluded:** `[213, 216, 218, 222, 223]`
- **`LOCAL_ONLY` material:** excluded from ingestion.
- **Incomplete canonical identities excluded:** `fiat.500e.hatch.42kwh.json`, `tesla.model-y.juniper.rwd-60.json`
- **D-02 Tesla Model 3 quarantine (`tesla.model-3.highland.rwd-60.json`):** numerical values withheld; clean values sourced from NEXUS `#136`, `#142`, `#165`, `#169`.
- **Skoda Enyaq / Elroq 85x & RS continuous power:** retracted/withheld across all sources.

## 3. Tesla Consolidation Breakdown

Total consolidated Tesla configurations: **26**

| Config ID | Model | Variant | Battery (Usable / Gross) | Power (30m Cont / Peak) | AT Eigengewicht | Markets / Prices | Sources |
|---|---|---|---|---|---|---|---|
| `tesla.model-3.highland.long-range-awd.bev` | Model 3 | Long Range AWD | 79.0 / 83.0 kWh | 153.0 / 366.0 kW | 1853.0 kg | AT €49,990, DE €49,990 | 3 |
| `tesla.model-3.pre-highland.long-range-awd.bev` | Model 3 | Long Range AWD | 75.0 / 82.0 kWh | — / 338.0 kW | 1772.0 kg | DE €58,990 | 1 |
| `tesla.model-3.highland.long-range-rwd.bev` | Model 3 | Long Range RWD | 79.0 / 83.0 kWh | 88.0 / 208.0 kW | 1747.0 kg | AT €44,990, DE €44,990 | 3 |
| `tesla.model-3.highland.performance.bev` | Model 3 | Performance | 79.0 / 83.0 kWh | 190.0 / 338.0 kW | 1860.0 kg | AT €59,990, DE €58,490 | 3 |
| `tesla.model-3.pre-highland.performance.awd.bev` | Model 3 | Performance | 75.0 / 82.0 kWh | — / 338.0 kW | 1772.0 kg | DE €64,990 | 1 |
| `tesla.model-3.pre-highland.standard-range-plus.rwd.bev` | Model 3 | Standard Range Plus | 55.0 / 60.0 kWh | — / 208.0 kW | 1686.0 kg | DE €45,560, AT €44,990 | 1 |
| `tesla.model-3.highland.standard-rwd.bev` | Model 3 | Standard Range RWD | 60.0 / 64.5 kWh | 88.0 / 208.0 kW | 1772.0 kg | AT €36,990, DE €36,990, AT €37,970, AT €36,990 | 10 |
| `tesla.model-s.facelift-2016.100d.awd.bev` | Model S | 100D | 95.0 / 100.0 kWh | — / 311.0 kW | 2215.0 kg | DE €108,420 | 1 |
| `tesla.model-s.facelift-2016.75d.awd.bev` | Model S | 75D | 71.0 / 75.0 kWh | — / 311.0 kW | 2165.0 kg | DE €85,000 | 1 |
| `tesla.model-s.palladium.dual-motor-awd.bev` | Model S | Dual Motor AWD | 95.0 / 100.0 kWh | — / 493.0 kW | 2087.0 kg | AT €89,990, DE €89,990 | 2 |
| `tesla.model-s.facelift-2016.p100d.awd.bev` | Model S | P100D | 95.0 / 100.0 kWh | — / 500.0 kW | 2241.0 kg | DE €145,420 | 1 |
| `tesla.model-s.palladium.plaid.awd.bev` | Model S | Plaid | 95.0 / 100.0 kWh | — / 750.0 kW | 2115.0 kg | AT €109,990 | 1 |
| `tesla.model-x.original-2016.100d.awd.bev` | Model X | 100D | 95.0 / 100.0 kWh | — / 311.0 kW | 2384.0 kg | DE €115,000 | 1 |
| `tesla.model-x.original-2016.75d.awd.bev` | Model X | 75D | 71.0 / 75.0 kWh | — / 311.0 kW | 2384.0 kg | DE €95,000 | 1 |
| `tesla.model-x.palladium.dual-motor-awd.bev` | Model X | Dual Motor AWD | 95.0 / 100.0 kWh | — / 493.0 kW | 2375.0 kg | AT €99,990 | 1 |
| `tesla.model-x.original-2016.p100d.awd.bev` | Model X | P100D | 95.0 / 100.0 kWh | — / 500.0 kW | 2412.0 kg | DE €145,000 | 1 |
| `tesla.model-x.palladium.plaid.awd.bev` | Model X | Plaid | 95.0 / 100.0 kWh | — / 750.0 kW | 2405.0 kg | AT €119,990 | 1 |
| `tesla.model-y.juniper.long-range-awd.bev` | Model Y | Long Range AWD | 79.0 / 83.0 kWh | — / 338.0 kW | 2005.0 kg | AT €54,990 | 1 |
| `tesla.model-y.pre-juniper.long-range-awd.2021-2023.bev` | Model Y | Long Range AWD | 79.0 / 82.0 kWh | — / 338.0 kW | 1970.0 kg | DE €55,990 | 1 |
| `tesla.model-y.juniper.long-range-rwd.bev` | Model Y | Long Range RWD (Maximum Range) | 79.0 / 83.0 kWh | 114.0 / 220.0 kW | 1953.0 kg | AT €49,990, AT €50,990 | 7 |
| `tesla.model-y.juniper.performance.awd.bev` | Model Y | Performance | 79.0 / 83.0 kWh | — / 338.0 kW | 2033.0 kg | AT €62,990 | 1 |
| `tesla.model-y.pre-juniper.performance.awd.bev` | Model Y | Performance | 79.0 / 82.0 kWh | — / 338.0 kW | 1970.0 kg | DE €65,990 | 1 |
| `tesla.model-y.juniper.standard-rwd.bev` | Model Y | Standard Range RWD | 60.0 / 64.5 kWh | 114.0 / 220.0 kW | 1906.0 kg | AT €39,990, AT €39,990, DE €39,990, AT €40,990, AT €40,990 | 11 |
| `tesla.model-y.pre-juniper.standard-rwd.2021-2023.bev` | Model Y | Standard Range RWD | 60.0 / 64.5 kWh | — / 220.0 kW | 1915.0 kg | DE €45,990 | 1 |
| `tesla.model-y.pre-juniper.long-range-awd.bev` | Model Y | Long Range AWD | 75.0 / 79.0 kWh | 179 / 255.0 kW | 1979.0 kg | AT €49,990 | 1 |
| `tesla.model-y.pre-juniper.standard-rwd.bev` | Model Y | Standard Range RWD | 57.5 / 60.0 kWh | 114 / 220.0 kW | 1909.0 kg | — | 1 |

## 4. Manufacturer Breakdown (Unique Consolidated Configurations)

| Manufacturer | Configurations |
|---|---:|
| Skoda | 242 |
| Volkswagen | 153 |
| BMW | 135 |
| Mercedes-Benz | 133 |
| Audi | 94 |
| Ford | 70 |
| Renault | 66 |
| Peugeot | 60 |
| Citroen | 51 |
| Fiat | 47 |
| Hyundai | 47 |
| Opel | 47 |
| XPeng | 44 |
| Toyota | 43 |
| Kia | 40 |
| Dacia | 38 |
| BYD | 32 |
| SEAT | 32 |
| Mazda | 30 |
| Cupra | 28 |
| Honda | 28 |
| Porsche | 28 |
| Tesla | 26 |
| Nissan | 25 |
| KGM | 21 |
| Alfa Romeo | 17 |
| DS Automobiles | 17 |
| Forthing | 17 |
| Volvo | 17 |
| Land Rover | 15 |
| MG | 15 |
| Mitsubishi | 15 |
| Suzuki | 15 |
| EXEED | 11 |
| Jeep | 11 |
| Leapmotor | 10 |
| MINI | 10 |
| smart | 9 |
| Chery | 8 |
| JAECOO | 8 |
| Abarth | 6 |
| NIO | 6 |
| Geely | 5 |
| OMODA | 4 |
| Forthing (DFM) | 3 |
| Lancia | 3 |
| Lotus | 3 |
| Polestar | 3 |
| GAC | 2 |
| Rimac | 2 |
| Rolls-Royce | 2 |
| Alpine | 1 |
| Dongfeng | 1 |
| Firefly | 1 |
| Maxus | 1 |

## 5. P1 Research Gaps: FIRST100 Families with 0 Concrete Configurations (1 of 152)

| Target Rank | Family | Ledger Status | Sources Cited |
|---:|---|---|---:|
| — | Dongfeng Mage | researched | 1 |

## 6. ROSETTA National & EU Identifier Crosswalk Summary

- Total unique ROSETTA identifier observations staged in SQLite: **0** (`4` exact duplicates merged; `0` Swiss non-M1 excluded)
- Eligible `OBSERVED` M1 linkable observations: **46**; linked: **34** (`46` links); unmatched: **209**
- Link match status breakdown: `{'AMBIGUOUS': 20, 'FAMILY_CANDIDATE': 26}` (Exact: 0, Family candidate: 26, Ambiguous: 8)
- LOCAL_ONLY `#294-#296` enrichment: **0** existing configs enriched, **0** new specs `{}`, **0** conflicts flagged

| Country | Observations | Linked Obs | Unique Configs Linked | Total Links |
|---|---:|---:|---:|---:|
| `CH` | 25 | 19 | 13 | 25 |
| `DE` | 197 | 0 | 0 | 0 |
| `EU` | 21 | 15 | 13 | 21 |

| Identifier System | Observations | Configuration Links |
|---|---:|---:|
| `CH_TG` | 25 | 25 |
| `DE_HSN_TSN` | 197 | 0 |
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
| XPeng | `17` / `36.2%` | `44` / `74.3%` | `0` -> `25` | `6` -> `41` | `15` -> `42` |
| Chery | `8` / `58.8%` | `8` / `24.4%` | `7` -> `6` | `0` -> `0` | `6` -> `8` |
| OMODA | `4` / `35.0%` | `4` / `47.5%` | `1` -> `3` | `0` -> `2` | `0` -> `4` |
| JAECOO | `1` / `35.0%` | `8` / `58.8%` | `0` -> `5` | `0` -> `5` | `0` -> `6` |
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
