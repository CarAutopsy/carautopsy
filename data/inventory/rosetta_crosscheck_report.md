# ROSETTA Stratified Random Cross-Check Report

- Manifest file: `data/inventory/rosetta_identifier_observations.json`
- Manifest SHA-256: `d49547cac2bd5b01774fd8e9ac02bb4427ea9b4ccffb1616016615173e537721`
- Total observations (denominator N): **149**
- Mandatory random sample selected (`>= 50%` per `(country, system, make)` stratum): **79** (`53.0%`)
- Separate high-risk observations audited (`status != OBSERVED`, `AMBIGUOUS`, or HSN-only anchor): **19** (8 additional outside random sample; zero substitution)
- Random sample verdicts: `{'MATCH': 79}` (`SAME_SOURCE_INDEPENDENT_EXTRACTION`)
- High-risk sweep verdicts: `{'MATCH': 19}`
- Public-only rights redaction: `True` (`20` `EUROTAX_RESTRICTED` IDs/codes redacted in sample & results when true)

> **Scope limitation:** Passing the stratified random cross-check verifies only the **sampled** rows against their pinned source payloads; unsampled rows remain provisional (`SAME_SOURCE_INDEPENDENT_EXTRACTION` applies only to checked rows). Same-source independent extraction does NOT establish independent factual corroboration.

## Per-Stratum Sample Allocation

| Country | System | Make | Stratum N | Sampled (`ceil(N/2)`) |
|---|---|---|---:|---:|
| AT | `AT_NATCODE` | Skoda | 8 | 4 |
| AT | `AT_NATCODE` | Tesla | 5 | 3 |
| AT | `AT_NATCODE` | Volkswagen | 7 | 4 |
| DE | `DE_HSN_TSN` | Audi | 1 | 1 |
| DE | `DE_HSN_TSN` | BMW | 1 | 1 |
| DE | `DE_HSN_TSN` | Ford | 1 | 1 |
| DE | `DE_HSN_TSN` | Opel | 1 | 1 |
| DE | `DE_HSN_TSN` | Renault | 1 | 1 |
| DE | `DE_HSN_TSN` | Skoda | 8 | 4 |
| DE | `DE_HSN_TSN` | Tesla | 22 | 11 |
| DE | `DE_HSN_TSN` | UNSPECIFIED | 4 | 2 |
| DE | `DE_HSN_TSN` | Volkswagen | 10 | 5 |
| EU | `EU_TYPE_APPROVAL_TVV` | Nissan | 1 | 1 |
| EU | `EU_TYPE_APPROVAL_TVV` | Skoda | 79 | 40 |
