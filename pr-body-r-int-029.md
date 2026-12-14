# R-INT-029 — top-200 research batches 6–7 (pilot mode)

Ingests research batches 6–7 (`R9_BATCH_6.json` + `R9_BATCH_7.json`, 141 trims across 40 top-200
model families / 24 makes, ranks 135–183) into the integrated pilot ledger, under the R-INT-025/026
pilot rules. Stacked on `feat/r-int-028-top200-batch1-5` (head of PR #381, `98b52d8b`). Research
answers are never `verified`; every applied field is flagged `needs_research`.

## What changed
- **Identity matching** (`scripts/audit_and_digest_r_int_029.py`): same hardware-identity matching as
  R-INT-028 (make, model family, powertrain, power, battery/displacement, drivetrain; fuel-aware,
  explicit-drivetrain hard check, name-power fallback for empty shells), plus three narrow helpers so
  existing hardware is never duplicated: KBA family aliases ("MG RX6" = MG HS), empty-shell matching
  (a research trim fills a shell instead of adding a second row), and name kW/PS-token matching where
  sources print conflicting power (Jeep Compass e-Hybrid 106 vs 107 kW; PS-only Compass 1.6 PHEV).
  The ledger powertrain column is authoritative for BEV/PHEV detection (free-text "Elektromotor"/
  Stellantis "e-Hybrid" branding no longer misclassifies mild hybrids).
- **Pilot values**: confidence `secondary` (official primary) / `secondary-low` / `derived`; a filled
  non-verified value is replaced only by a strictly better source. EU running-order weights →
  `at_own_weight_kg` −75 kg (87 of 120 printed weights); DIN/unlabelled as is. ICE displacement →
  `engine_displacement_cm3` assertion, CO2 → `wltp_co2_g_km` (PHEV weighted →
  `wltp_co2_weighted_g_km`), consumption → `wltp_consumption_l_100km` / `_kwh_100km`. F04 guard kept.
- **Prices**: `market_observations` AT (EUR), DE (EUR) with date, basis `list`/`ab`, source. Batches
  6–7 record **no CH price**, so none was stored or fabricated; the CH storage contract (market "CH",
  currency CHF, data only) is asserted intact in `tests/test_r_int_029.py` via the surviving
  R-INT-028 CH observation.
- **Top-200 table**: `data/autobahn/top200_de_at_ch.json` extended in place (all 200 families were
  already stored by R-INT-028; nothing recreated, sources kept).
- **Consolidator** (`scripts/consolidate_vehicle_inventory.py`): the R-INT-028 digest integration and
  post-fold fill application are generalised and run for the `R-INT-029` digest as well
  (`data/inventory/rosetta_r_int_029_digest.json`).
- **Selector**: `scripts/shadow_pack.py` `MAKES` extended with the makes that got configs from this
  batch (`LAND ROVER`, `POLESTAR`); `scripts/shadow_census.py` `PRIORITY`/`priority_order` extended to
  match. Re-pin: `scripts/shadow_verify.py` `INVENTORY` = sha256 of the rebuilt `carautopsy.db`.
- **Report**: `docs/reports/R-INT-029_TOP200_COVERAGE.md` (families covered, configs added/filled per
  make, still-missing fields).

## Results
| metric | value |
|---|---|
| CONFIGS before → after | **1670 → 1795** (+125) |
| trims matched / added | **16 matched / 125 added** |
| fills on existing configs | 86 spec fills + 11 displacement assertions + 17 price observations (7 skipped not-better-source, 1 skipped verified) |
| full suite | see PR checks (2 pre-existing failures: pressroom PDF/Edge, roadworthy adapter) |

## Safety (verified before/after against `98b52d8b`)
- No `config_id` lost (0); JSON and SQLite agree; Tesla baseline intact (26).
- No `verified` value changed (0); verified-field count unchanged (311).
- Per-field filled counts never lower.

## Tests
`tests/test_r_int_029.py`: a new BEV (Polestar 4) / PHEV (Toyota RAV4 PHEV) / ICE (BMW Z4) config each
carry values (ICE asserts displacement/CO2/consumption land in the existing tax fields), an existing
config got a filled field (Audi Q7 3.0 TDI: EU weight −75, displacement assertion, CO2, consumption,
DE price), a CH price is stored with currency CHF (contract; no CH data in this batch, nothing
fabricated), matched trims did not duplicate hardware, no id lost vs `98b52d8b`, no verified change,
per-field filled counts not lower, and the top-200 table is extended not recreated. Snapshot tests
(`test_r_int_022`/`test_r_int_026`) updated for the new ledger totals (1795 rows); TCO readiness
matrix / scenarios / quality audit regenerated.
