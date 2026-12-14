# CarAutopsy Inventory & SQLite Quality Audit

- Generated: `2026-12-14T01:50:11Z`
- Scope: `PUBLIC_ONLY`
- Clean: **True**
- Critical failures: **0**

| Check | Severity | Status | Summary |
|---|---|---|---|
| Scope detection | report | ℹ️ INFO | Active inventory scope: PUBLIC_ONLY |
| Zero null-to-zero coercions | critical | ✅ PASS | All audited spec fields and price values are strictly positive or null |
| Currency distribution | report | ✅ PASS | Currency counts across all market observations |
| Multi-currency consistency | critical | ✅ PASS | CN domestic observations are CNY and no EXEED / Chery MSRP value is mislabeled EUR |
| Duplicate identity & slug checks | critical | ✅ PASS | 0 duplicate config_ids across 1670 configurations |
| Coexisting (5-tuple) records | report | ℹ️ INFO | 9 intentional coexisting 5-tuple group(s) reported |
| Tesla Model 3 Highland vs Pre-Highland | critical | ✅ PASS | Highland and Pre-Highland remain distinct records |
| XPeng P7 (Original) vs P7+ | critical | ✅ PASS | P7 (Original) and P7+ remain distinct model records |
| XPeng L03 EREV vs BEV | critical | ✅ PASS | L03 EREV and BEV remain distinct powertrain records |
| EXEED non-European research isolation | critical | ✅ PASS | All EXEED observations are CN-domestic (no European market / EUR) |
| SQLite integrity_check | critical | ✅ PASS | PRAGMA integrity_check returned 'ok' |
| SQLite foreign_key_check | critical | ✅ PASS | PRAGMA foreign_key_check returned no violations |
| SQLite-to-JSON table parity | critical | ✅ PASS | All 9 parity tables match JSON counts strictly |
| PUBLIC_ONLY identifier isolation | critical | ✅ PASS | 0 restricted identifier observations / links in SQLite |

## Details

### Currency distribution — `PASS`

- EUR: 1317
- CNY: 10
- SEK: 3
- CHF: 2
- NOK: 2

### Coexisting (5-tuple) records — `INFO`

- ('mazda', '3', 'Standard', None, None) (2 records):
-   - mazda.3.standard.hatchback-5-door-fastback-4-door.unknown -> {'drivetrain': None, 'body_style': 'Hatchback (5-door) / Fastback (4-door)', 'model_year': None, 'trim': None}
-   - mazda.3.standard.hatchback-5-door.unknown -> {'drivetrain': None, 'body_style': 'Hatchback (5-door)', 'model_year': None, 'trim': None}
- ('peugeot', '308', 'Standard', None, None) (2 records):
-   - peugeot.308.standard.estate-station-wagon-5-door.unknown -> {'drivetrain': None, 'body_style': 'Estate / Station Wagon (5-door)', 'model_year': None, 'trim': None}
-   - peugeot.308.standard.hatchback-5-door.unknown -> {'drivetrain': None, 'body_style': 'Hatchback (5-door)', 'model_year': None, 'trim': None}
- ('renault', 'austral', 'Evolution Mild Hybrid 150 Automatik', 'I (seit 2022)', 'ICE Petrol') (2 records):
-   - renault.austral.i-seit-2022.evolution-mild-hybrid-150-automatik.fwd.ice-petrol -> {'drivetrain': 'FWD', 'body_style': None, 'model_year': None, 'trim': 'Evolution'}
-   - renault.austral.i-seit-2022.evolution-mild-hybrid-150-automatik.ice-petrol -> {'drivetrain': None, 'body_style': None, 'model_year': None, 'trim': 'Evolution'}
- ('renault', 'r5', 'Evolution E-Tech elektrisch 120 Urban Range', 'I (E-Tech elektrisch, seit 2024)', 'BEV') (2 records):
-   - renault.r5.i-e-tech-elektrisch-seit-2024.evolution-e-tech-elektrisch-120-urban-range.fwd.bev -> {'drivetrain': 'FWD', 'body_style': None, 'model_year': None, 'trim': 'Evolution'}
-   - renault.r5.i-e-tech-elektrisch-seit-2024.evolution-e-tech-elektrisch-120-urban-range.my2026.bev -> {'drivetrain': 'FWD', 'body_style': None, 'model_year': 2026, 'trim': 'Evolution'}
- ('renault', 'r5', 'Techno E-Tech elektrisch 150 Comfort Range', 'I (E-Tech elektrisch, seit 2024)', 'BEV') (2 records):
-   - renault.r5.i-e-tech-elektrisch-seit-2024.techno-e-tech-elektrisch-150-comfort-range.fwd.bev -> {'drivetrain': 'FWD', 'body_style': None, 'model_year': None, 'trim': 'Techno'}
-   - renault.r5.i-e-tech-elektrisch-seit-2024.techno-e-tech-elektrisch-150-comfort-range.my2026.bev -> {'drivetrain': 'FWD', 'body_style': None, 'model_year': 2026, 'trim': 'Techno'}
- ('renault', 'rafale', 'Techno Full Hybrid E-Tech 200', 'I (seit 2024)', 'ICE Petrol') (2 records):
-   - renault.rafale.i-seit-2024.techno-full-hybrid-e-tech-200.fwd.ice-petrol -> {'drivetrain': 'FWD', 'body_style': None, 'model_year': None, 'trim': 'Techno'}
-   - renault.rafale.i-seit-2024.techno-full-hybrid-e-tech-200.ice-petrol -> {'drivetrain': None, 'body_style': None, 'model_year': None, 'trim': 'Techno'}
- ('tesla', 'model-y', 'Long Range AWD', 'Pre-Juniper', 'BEV') (2 records):
-   - tesla.model-y.pre-juniper.long-range-awd.2021-2023.bev -> {'drivetrain': 'AWD', 'body_style': 'suv', 'model_year': None, 'trim': None}
-   - tesla.model-y.pre-juniper.long-range-awd.bev -> {'drivetrain': 'AWD', 'body_style': 'SUV', 'model_year': None, 'trim': 'Long Range AWD'}
- ('tesla', 'model-y', 'Standard Range RWD', 'Pre-Juniper', 'BEV') (2 records):
-   - tesla.model-y.pre-juniper.standard-rwd.2021-2023.bev -> {'drivetrain': 'RWD', 'body_style': 'suv', 'model_year': None, 'trim': None}
-   - tesla.model-y.pre-juniper.standard-rwd.bev -> {'drivetrain': 'RWD', 'body_style': 'SUV', 'model_year': None, 'trim': 'Rear-Wheel Drive'}
- ('volkswagen', 'passat', 'Variant TDI DSG 110 kW', None, 'ICE Diesel') (2 records):
-   - volkswagen.passat.variant-tdi-dsg-110-kw.fwd.ice-diesel -> {'drivetrain': 'FWD', 'body_style': None, 'model_year': None, 'trim': None}
-   - volkswagen.passat.variant-tdi-dsg-110-kw.ice-diesel -> {'drivetrain': 'RWD', 'body_style': None, 'model_year': None, 'trim': None}

### Tesla Model 3 Highland vs Pre-Highland — `PASS`

- Tesla Model 3 Highland configs: 4
- Tesla Model 3 Pre-Highland configs: 3
- Tesla Model 3 unresolved-observation configs: 0

### XPeng P7 (Original) vs P7+ — `PASS`

- XPeng P7 (Original) configs: 3
- XPeng P7+ configs: 3

### XPeng L03 EREV vs BEV — `PASS`

- XPeng L03 EREV configs: 1
- XPeng L03 BEV configs: 4

### EXEED non-European research isolation — `PASS`

- EXEED configs: 11
- EXEED CN-domestic market observations: 7

### SQLite-to-JSON table parity — `PASS`

- manufacturers: 54
- models: 347
- configurations: 1670
- market_observations: 1334
- conflicts: 118
- quarantine_notices: 630
- family_gaps: 1
- identifier_observations: 0
- configuration_identifier_links: 0

