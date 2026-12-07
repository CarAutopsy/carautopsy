# CarAutopsy Inventory & SQLite Quality Audit

- Generated: `2026-12-07T19:43:14Z`
- Scope: `PUBLIC_ONLY`
- Clean: **True**
- Critical failures: **0**

| Check | Severity | Status | Summary |
|---|---|---|---|
| Scope detection | report | ℹ️ INFO | Active inventory scope: PUBLIC_ONLY |
| Zero null-to-zero coercions | critical | ✅ PASS | All audited spec fields and price values are strictly positive or null |
| Currency distribution | report | ✅ PASS | Currency counts across all market observations |
| Multi-currency consistency | critical | ✅ PASS | CN domestic observations are CNY and no EXEED / Chery MSRP value is mislabeled EUR |
| Duplicate identity & slug checks | critical | ✅ PASS | 0 duplicate config_ids across 1110 configurations |
| Coexisting (5-tuple) records | report | ℹ️ INFO | 14 intentional coexisting 5-tuple group(s) reported |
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

- EUR: 621
- CNY: 10
- SEK: 3
- NOK: 2

### Coexisting (5-tuple) records — `INFO`

- ('renault', 'austral', 'Evolution Mild Hybrid 150 Automatik', 'I (seit 2022)', 'ICE Petrol') (2 records):
-   - renault.austral.i-seit-2022.evolution-mild-hybrid-150-automatik.fwd.ice-petrol -> {'drivetrain': 'FWD', 'body_style': None, 'model_year': None, 'trim': 'Evolution'}
-   - renault.austral.i-seit-2022.evolution-mild-hybrid-150-automatik.ice-petrol -> {'drivetrain': None, 'body_style': None, 'model_year': None, 'trim': 'Evolution'}
- ('renault', 'r5', 'Evolution E-Tech elektrisch 120 Urban Range', 'I (E-Tech elektrisch, seit 2024)', 'BEV') (2 records):
-   - renault.r5.i-e-tech-elektrisch-seit-2024.evolution-e-tech-elektrisch-120-urban-range.fwd.bev -> {'drivetrain': 'FWD', 'body_style': None, 'model_year': None, 'trim': 'Evolution'}
-   - renault.r5.i-e-tech-elektrisch-seit-2024.evolution-e-tech-elektrisch-120-urban-range.my2026.bev -> {'drivetrain': None, 'body_style': None, 'model_year': 2026, 'trim': 'Evolution'}
- ('renault', 'r5', 'Techno E-Tech elektrisch 150 Comfort Range', 'I (E-Tech elektrisch, seit 2024)', 'BEV') (2 records):
-   - renault.r5.i-e-tech-elektrisch-seit-2024.techno-e-tech-elektrisch-150-comfort-range.fwd.bev -> {'drivetrain': 'FWD', 'body_style': None, 'model_year': None, 'trim': 'Techno'}
-   - renault.r5.i-e-tech-elektrisch-seit-2024.techno-e-tech-elektrisch-150-comfort-range.my2026.bev -> {'drivetrain': None, 'body_style': None, 'model_year': 2026, 'trim': 'Techno'}
- ('renault', 'rafale', 'Techno Full Hybrid E-Tech 200', 'I (seit 2024)', 'ICE Petrol') (2 records):
-   - renault.rafale.i-seit-2024.techno-full-hybrid-e-tech-200.fwd.ice-petrol -> {'drivetrain': 'FWD', 'body_style': None, 'model_year': None, 'trim': 'Techno'}
-   - renault.rafale.i-seit-2024.techno-full-hybrid-e-tech-200.ice-petrol -> {'drivetrain': None, 'body_style': None, 'model_year': None, 'trim': 'Techno'}
- ('tesla', 'model-3', 'Long Range AWD', 'Highland', 'BEV') (2 records):
-   - tesla.model-3.highland.long-range-awd.my2023.bev -> {'drivetrain': 'AWD', 'body_style': 'sedan', 'model_year': 2023, 'trim': None}
-   - tesla.model-3.highland.long-range-awd.bev -> {'drivetrain': None, 'body_style': None, 'model_year': None, 'trim': None}
- ('tesla', 'model-3', 'Long Range RWD', 'Highland', 'BEV') (2 records):
-   - tesla.model-3.highland.long-range-rwd.my2024.bev -> {'drivetrain': 'RWD', 'body_style': 'sedan', 'model_year': 2024, 'trim': None}
-   - tesla.model-3.highland.long-range-rwd.bev -> {'drivetrain': None, 'body_style': None, 'model_year': None, 'trim': None}
- ('tesla', 'model-3', 'Performance', 'Highland', 'BEV') (2 records):
-   - tesla.model-3.highland.performance.awd.my2024.bev -> {'drivetrain': 'AWD', 'body_style': 'sedan', 'model_year': 2024, 'trim': None}
-   - tesla.model-3.highland.performance.bev -> {'drivetrain': None, 'body_style': None, 'model_year': None, 'trim': None}
- ('tesla', 'model-3', 'Standard Range RWD', 'Highland', 'BEV') (3 records):
-   - tesla.model-3.highland.standard-rwd.my2023.bev -> {'drivetrain': 'RWD', 'body_style': 'sedan', 'model_year': 2023, 'trim': None}
-   - tesla.model-3.highland.standard-rwd.bev -> {'drivetrain': None, 'body_style': None, 'model_year': None, 'trim': None}
-   - tesla.model-3.highland.standard-rwd.my2026.bev -> {'drivetrain': None, 'body_style': 'sedan', 'model_year': 2026, 'trim': None}
- ('tesla', 'model-y', 'Long Range AWD', 'Pre-Juniper', 'BEV') (2 records):
-   - tesla.model-y.pre-juniper.long-range-awd.my2021.bev -> {'drivetrain': 'AWD', 'body_style': 'suv', 'model_year': 2021, 'trim': None}
-   - tesla.model-y.pre-juniper.long-range-awd.my2024.bev -> {'drivetrain': 'AWD', 'body_style': 'SUV', 'model_year': 2024, 'trim': 'Long Range AWD'}
- ('tesla', 'model-y', 'Long Range RWD (Maximum Range)', 'Juniper', 'BEV') (2 records):
-   - tesla.model-y.juniper.long-range-rwd.bev -> {'drivetrain': None, 'body_style': None, 'model_year': None, 'trim': None}
-   - tesla.model-y.juniper.long-range-rwd.my2025.bev -> {'drivetrain': 'RWD', 'body_style': 'suv', 'model_year': 2025, 'trim': None}
- ('tesla', 'model-y', 'Standard Range RWD', 'Juniper', 'BEV') (2 records):
-   - tesla.model-y.juniper.standard-rwd.bev -> {'drivetrain': None, 'body_style': None, 'model_year': None, 'trim': None}
-   - tesla.model-y.juniper.standard-rwd.my2025.bev -> {'drivetrain': 'RWD', 'body_style': 'SUV', 'model_year': 2025, 'trim': 'Hinterradantrieb'}
- ('tesla', 'model-y', 'Standard Range RWD', 'Pre-Juniper', 'BEV') (2 records):
-   - tesla.model-y.pre-juniper.standard-rwd.my2021.bev -> {'drivetrain': 'RWD', 'body_style': 'suv', 'model_year': 2021, 'trim': None}
-   - tesla.model-y.pre-juniper.standard-rwd.my2024.bev -> {'drivetrain': 'RWD', 'body_style': 'SUV', 'model_year': 2024, 'trim': 'Rear-Wheel Drive'}
- ('volkswagen', 'passat', 'Variant TDI 4MOTION DSG 142 kW', None, 'ICE Diesel') (2 records):
-   - volkswagen.passat.variant-tdi-4motion-dsg-142-kw.awd.ice-diesel -> {'drivetrain': 'AWD', 'body_style': None, 'model_year': None, 'trim': None}
-   - volkswagen.passat.variant-tdi-4motion-dsg-142-kw.ice-diesel -> {'drivetrain': None, 'body_style': None, 'model_year': None, 'trim': None}
- ('volkswagen', 'passat', 'Variant TDI DSG 110 kW', None, 'ICE Diesel') (2 records):
-   - volkswagen.passat.variant-tdi-dsg-110-kw.fwd.ice-diesel -> {'drivetrain': 'FWD', 'body_style': None, 'model_year': None, 'trim': None}
-   - volkswagen.passat.variant-tdi-dsg-110-kw.ice-diesel -> {'drivetrain': None, 'body_style': None, 'model_year': None, 'trim': None}

### Tesla Model 3 Highland vs Pre-Highland — `PASS`

- Tesla Model 3 Highland configs: 9
- Tesla Model 3 Pre-Highland configs: 3
- Tesla Model 3 unresolved-observation configs: 1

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

- manufacturers: 49
- models: 248
- configurations: 1110
- market_observations: 636
- conflicts: 73
- quarantine_notices: 213
- family_gaps: 31
- identifier_observations: 0
- configuration_identifier_links: 0

