# CARAUTOPSY-SESSION-OPENCODE-20261216-DACH-001

- Repository: CarAutopsy/carautopsy, issue ROSETTA DACH-001.
- Base: PR #423, exact BASE_HEAD `538b2d27e3390a7f51aa211a5c099c6a3f5b512c`.
- Isolated branch/worktree: `fix/rosetta-dach-readiness-001` under `_worktrees/CarAutopsy/dach001`. Freebuff's #423 branch was not modified.

## Defect and fix

`calculation_ready_configurations` only checked the `new` section, a verified AT price and a full price date. It never checked a CHRONOS technical input. It is renamed `price_date_ready_configurations`; `calculation_ready_configurations` remains as a deprecated alias with the same value.

## Real CHRONOS input requirements (from engine/countries/at.py, de.py, scripts/tco_engine.py)

- AT BEV motor tax: `performance.electric_motor_continuous_power_w`, `dimensions.own_weight_kg`, `dimensions.max_permissible_mass_kg` (≤ 3,500 kg). NoVA exempts BEV, so no AT/EUR offer is needed for the one-off tax.
- DE BEV tax: `dimensions.max_permissible_mass_kg` only.
- Both: `energy.consumption_wh_km` real_world or wltp_combined for BEV running cost.
- `registration.first_registration_date` is a scenario input (`calculate_tco(ownership_start=...)`; TRIDENT supplies REGISTRATION as an assumption), not a per-configuration blocker.

Inventory sources: continuous power ← `electric_continuous_power_kw`; own weight ← `at_own_weight_kg`; max mass ← `gross_vehicle_weight_kg`; energy ← `measured_consumption_kwh_100km` or `wltp_consumption_kwh_100km`.

## Results (exact head data, read-only)

- AT: 416 new configurations, price-date-ready 81, technical-ready 176, TCO-ready 29.
- Among the 81: 52 lack continuous power, 12 lack own weight, 15 lack WLTP consumption (10 lack gross weight).
- DE: 196 new configurations, price-date-ready 12, technical-ready 169, TCO-ready 12.
- Artifact: `data/research/price_atlas/dach_readiness.json` (`price-atlas-dach-readiness-1`), configuration rows with `ca_id, config_id, market, price_ready, technical_ready, tco_ready, missing_fields, blocking_reasons`.
- No inventory, price or identity was changed; the readiness builder is read-only and a test asserts the inventory is unchanged.

## Checks

- `python -m unittest tests.test_price_atlas -v`: 31 tests, all new DACH tests pass. One pre-existing failure `test_dry_run_and_no_db_are_read_only_for_inventory_csv_and_sqlite` is a Windows CRLF checkout artifact (`core.autocrlf=true`): the tracked inventory hashes to the expected value with LF, so it is not a code defect.
- Full suite and CI results recorded in the PR delivery comment.

## Status

One issue, one branch, one PR. No merge, no deployment. Owner review required.
