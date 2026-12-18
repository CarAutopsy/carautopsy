# TERMINUS B006 Execution Report

## G05 Reproduction and Fix
- Reproduced: fiat.grande-panda.2026-base-configuration-model-year-2026.my2026.unknown -> expected M1 BEV.
- Root cause: market-label normalization (Austria (AT) -> AT) broke held-research skip equality.
- Fix: unknown/missing powertrain held records skip only when held; market-label normalization tolerated in held skip; .bev and admission candidates still validated.
- Regression tests: 8 passed (test_ledger_admission).

## B005 Integration
- Integrated 6addbf3ff357c04535ee9c40dfe84bf47b32c751 artifacts.
- All expected SHA256 verified; manifest 19/19 OK.
- Research status preserved.

## XPENG G9L
- Conflated ID quarantined from calculation.
- Mapping proposal to three official variants (Long Range Ultra 7-seat RWD, Performance Ultra 6-seat AWD, Performance Ultra 7-seat AWD) prepared; existing variant IDs present; owner approval required.

## Tesla Highland
- Three unsupported cells quarantined from calculation, admission, and projections.
- Values preserved as unsupported historical candidates.

## Smart Price
- Conflict documented; misattribution corrected in research; canonical IDs preserved pending owner approval.

## XPENG AT Offers
- Four Austrian candidates documented; remain quarantined; German evidence preserved.

## Coverage Metrics
See complete_configuration_census.json.

## Tests
- Python admission: 8 passed.
- Full suites to be run before final commit.
# end