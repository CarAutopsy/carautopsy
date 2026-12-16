# DACH-010 execution receipt

ROSETTA to CHRONOS standard-adapter integration, research only. No production
database was touched, no engine was repinned, nothing was merged, deployed or
published. Both country packs are draft (`AT@1.2.0-draft`, `DE@0.1.0-draft`),
so every result is non-publishable and no publication gate was called.

- Ledger / PR #432 base: `0019c39de0ae54f595f4f245a4ae9021b3102ac5`
- Engine / PR #420: `b42d8d9347782f9b9f4b104bedde8bb36444d1e7`
- Reference date: `2026-12-16`

## Commands

```text
python scripts/rosetta_engine_bridge.py \
  --ledger-root <LEDGER_ROOT> \
  --engine-root <ENGINE_ROOT> \
  --as-of 2026-12-16 \
  --expect-engine-head b42d8d9347782f9b9f4b104bedde8bb36444d1e7 \
  --out-dir <OUT_DIR>

CARAUTOPSY_ENGINE_ROOT=<ENGINE_ROOT> python -m pytest \
  tests/test_rosetta_engine_bridge.py tests/test_dach009_replay.py \
  tests/test_rosetta_policy.py tests/test_price_atlas.py -q

# engine worktree
python -m pytest tests/test_tco_engine.py tests/test_calibration.py -q
```

## Entry points and pinned modules

The adapter runs in the ledger process (`scripts/tco_adapter.py`); the engine
runs in a separate interpreter whose working directory is the engine checkout,
with `<ENGINE_ROOT>/scripts` first on `sys.path`. Resolved engine modules
(asserted at runtime to live inside the pinned tree):

- `tco_engine` = `scripts/tco_engine.py`
- `engine.countries` = `engine/countries/__init__.py`
- `engine.countries.at` = `engine/countries/at.py`
- `engine.countries.de` = `engine/countries/de.py`
- `engine.valuation.depreciation` = `engine/valuation/depreciation.py`

Engine version `0.5.0`; no engine file was modified.

## Bridge

`scripts/rosetta_engine_bridge.py` maps each consolidated-inventory
configuration to the adapter contract:

| Engine field | Inventory source | Conversion |
|---|---|---|
| `dimensions.max_permissible_mass_kg` | `specs.gross_vehicle_weight_kg` | kg identity |
| `dimensions.own_weight_kg` | `specs.at_own_weight_kg` | kg identity |
| `performance.electric_motor_continuous_power_w` | `specs.electric_continuous_power_kw` | x 1000 |
| `energy.consumption_wh_km.real_world` | `specs.measured_consumption_kwh_100km` | x 10 |
| `energy.consumption_wh_km.wltp_combined` | `specs.wltp_consumption_kwh_100km` | x 10 |
| `emissions.co2_wltp_gpkm` | `specs.wltp_co2_g_km` | identity |

The record preserves `config_id` (as `variant_id`), `ca_id`, powertrain,
vehicle class, masses, continuous power, WLTP consumption, the matching local
market offer (gross list price, market tag, URL, month-precision date), source
references and field-level provenance. Peak power, battery capacity and any
VAT-exclusive price base are never invented.

Evidence policy:

- `verified` only for a primary official per-field basis with URL, quote, ISO
  date and spec confidence `verified` (no bulk assignment; the real run has 0).
- `approximate` when the value is traceable but not verified; the limitation
  states the basis, quote, inventory provenance, assertion or confidence and
  says "not verified".
- `owner_decision_required` only for a value with no evidence at all.
- `unavailable` when the inventory has no value.

The scenario registration date is carried in the adapter record with a
scenario limitation, then removed from `tco_input` before `calculate_tco` and
passed as `scenario_registration_date`, so it is never mistaken for observed
evidence. `identity.vehicle_class = M1` is an assumption recorded as
`approximate` with "not certified"; it is never `verified`.

## Population

Identical to DACH-009: 612 new AT/DE pairs, 148 selected market pairs, 124
distinct `ca_id`, 24 shared AT+DE IDs. AT: 29 STRICT + 53 MONTH + 10 BDP.
DE: 12 STRICT + 39 MONTH + 5 historical. No pair was added or dropped.

## Adapter results

- Adapter accepted before (DACH-009 baseline): 0.
- Adapter accepted after: 12 (AT 9, DE 3).
- Adapter rejected after: 136 (AT 83, DE 53).
- No minimal-input fallback: only adapter-accepted pairs reached the engine.
- All 12 accepted pairs ran the real engine and returned OK (AT 9, DE 3).
- Ownership: 7 OK (AT), 2 blocked (AT BDP rows have no AT acquisition price),
  3 blocked (DE ownership is unsupported because `ownership_cost` requires an
  AT/EUR result).

Financial comparison against the DACH-009 receipts (component by component):
12 comparable rows, maximum total delta 0 cents, 0 discrepancies over EUR 0.01.
Every component (nova, motor tax, energy, maintenance, insurance, tyres,
inspection) matched exactly.

## Remaining evidence blockers

The adapter still refuses 136 pairs, every one for genuine missing evidence:

- `energy.consumption_wh_km.real_world` missing for 136: the inventory has
  WLTP consumption (mapped as `wltp_combined`) but no measured real-world
  value. WLTP is never relabelled as real-world.
- `performance.electric_motor_continuous_power_w` missing for 22 (all DE):
  the DE engine path does not read this field, but the shared adapter requires
  it for every BEV. Peak power is never substituted.
- No pair is rejected for an incorrect field path or unit conversion, and no
  pair has an owner-decision field in the real run.

`field_rejection_census.json` records the per-field census across all 148
pairs with evidence levels and causes.

## Tests

Ledger worktree (bridge, DACH-009 replay, rosetta policy, price atlas):
162 passed, 1 failed, 1 skipped.

- The failure is pre-existing at the base SHA:
  `test_price_atlas.py::SqliteParityAndReconciliationTests::test_dry_run_and_no_db_are_read_only_for_inventory_csv_and_sqlite`
  rewrites a copied inventory with LF endings on Windows (raw CRLF hash
  `c5cc...` becomes `e475...`). It is unrelated to this change and no test was
  weakened.
- The skip is pre-existing: original PDF unavailable in the checkout for
  `byd-seal-at-2026-09-30`.
- `test_rosetta_engine_bridge.py` alone: 17 passed (all required regression
  classes, including real-engine integration, no-fallback, no-publication and
  deterministic replay).

Engine worktree (`test_tco_engine.py`, `test_calibration.py`): 44 passed.

## Determinism

The bridge was run twice into empty separate temporary directories and once
into the committed output directory; `adapter_results.jsonl`,
`field_rejection_census.json`, `financial_comparison.jsonl`,
`remaining_evidence_gaps.jsonl` and `summary.json` are byte-identical between
runs. `SHA256SUMS` records them.
