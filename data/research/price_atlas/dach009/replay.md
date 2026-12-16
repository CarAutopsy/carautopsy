# DACH-009 replay receipt

Research-only execution of the 148 DACH market pairs from the #432 owner-policy
ledger through the pinned #420 TCO engine. Nothing here is publishable product
output: both country packs are draft, and no publication gate was disabled,
bypassed or re-implemented.

- Ledger (PR #432, branch `fix/dach007-owner-policy`): `fee2efc508e3105ad822beba59252bcdc2431e37`
- Engine (PR #420): `b42d8d9347782f9b9f4b104bedde8bb36444d1e7`
- Reference date: `2026-12-16`
- Independent expected set: `candidates.jsonl` SHA256 `2c334a2e6780ab8dd2c9d7fd5db284f7d3f7d2922e6b4d38909867f9d4fdb41c`
  (extracted package, kept outside Git; used only for the diff, never as calculator input)

## Commands

Portable form (`<...>` are local checkouts; no machine path is stored in any output):

```text
python scripts/dach009_replay.py \
  --ledger-root <LEDGER_ROOT> \
  --engine-root <ENGINE_ROOT> \
  --as-of 2026-12-16 \
  --candidates <CANDIDATES_JSONL> \
  --expect-engine-head b42d8d9347782f9b9f4b104bedde8bb36444d1e7 \
  --out-dir <OUT_DIR>

node <PACKAGE>/check.mjs <OUT_DIR>/results.jsonl
```

Tests:

```text
# ledger worktree
CARAUTOPSY_ENGINE_ROOT=<ENGINE_ROOT> python -m pytest tests/test_dach009_replay.py -q
python -m pytest tests/test_rosetta_policy.py tests/test_price_atlas.py -q

# engine worktree
python -m pytest tests/test_tco_engine.py tests/test_calibration.py -q
```

## Inputs and denominator

- 612 unique `new` AT/DE pairs from `b001_census.json`, joined by
  `(config_id, market)` to `dach007/configuration_readiness.jsonl` and
  `dach007/pricing_resolution.jsonl`; `ca_id` verified separately across census,
  readiness and pricing (0 mismatches).
- Canonical inventory fingerprint: LF-normalized SHA256
  `e4755144fd91091723c6c0a57c7e40cb7879d84c1efcc24c8887cde25be66a98`
  equals the `inventory_sha256` declared in `ROSETTA-9.json`. Raw (CRLF)
  bytes hash to `c5cc11ccd9b9a119e5619c661d414a383b05c3fbd01a584637e525fdb0a74640`
  over 9,938,498 bytes. The Git blob equals the LF-normalized working copy;
  no data drift.
- Selection uses the existing DACH-007 policy fields only: technical
  readiness, positive finite price, no future hold, no identity ambiguity, no
  source conflict, then STRICT / MONTH / BDP / historical.
- Excluded: 267 not technically eligible, 168 no eligible cohort, 11 no
  positive price, 11 source conflict, 4 identity ambiguous, 2 undated BDP
  reference, 1 future-dated hold.
- Result: 148 pairs, 124 unique `ca_id`, 24 shared AT+DE IDs.
  AT: 29 STRICT + 53 MONTH + 10 BDP = 92. DE: 12 STRICT + 39 MONTH + 5 historical = 56.
- Diff against `candidates.jsonl`: 0 missing keys, 0 extra keys,
  0 provenance mismatches, 0 duplicate candidate keys. The expected set is
  reproduced exactly by the ledger policy data.

## Engine entry points

Executed in a separate interpreter process whose working directory is the
engine checkout, with `<ENGINE_ROOT>/scripts` first on `sys.path`:

- `tco_engine.load_country_config(root, market)`
- `tco_engine.calculate_tco(...)`
- `tco_adapter.adapt_record(record, country)`
- `engine.valuation.depreciation.ownership_cost(...)`

Resolved modules (asserted to live inside the pinned tree):
`tco_engine` = `scripts/tco_engine.py`, `tco_adapter` = `scripts/tco_adapter.py`,
`engine.countries` = `engine/countries/__init__.py`,
`engine.countries.at` = `engine/countries/at.py`,
`engine.countries.de` = `engine/countries/de.py`,
`engine.valuation.depreciation` = `engine/valuation/depreciation.py`.
Engine version `0.5.0`. The engine HEAD was read with `git rev-parse HEAD` in
the engine worktree and equals the pinned SHA above.

## Mapping

Documented inventory-to-engine mapping, per field with its source path and
conversion (recorded per case in `receipts.jsonl`):

| Engine field | Inventory source | Conversion |
|---|---|---|
| `dimensions.max_permissible_mass_kg` | `specs.gross_vehicle_weight_kg` | kg identity; never curb weight |
| `dimensions.own_weight_kg` | `specs.at_own_weight_kg` | kg identity |
| `performance.electric_motor_continuous_power_w` | `specs.electric_continuous_power_kw` | x 1000 (kW to W); peak never substituted |
| `energy.consumption_wh_km.real_world` | `specs.measured_consumption_kwh_100km` | x 10 (kWh/100 km to Wh/km) |
| `energy.consumption_wh_km.wltp_combined` | `specs.wltp_consumption_kwh_100km` | x 10, kept labelled WLTP |
| `emissions.co2_wltp_gpkm` | `specs.wltp_co2_g_km` | identity, optional |

`identity.vehicle_class = M1` is an explicit assumption for passenger-car
catalogue entries (the engine supports M1 only). The gross price is
deliberately not mapped into an engine offer: the price observations are
gross (VAT/NoVA included) and not a VAT-exclusive NoVA base. No offer, battery
or peak-power value is invented.

`adapt_record` was called for every case. It rejected all 148 catalogue
records at its per-field provenance gate (the inventory has no per-field
source URLs) and for `registration.first_registration_date` /
`energy.consumption_wh_km.real_world` where absent. The replay therefore used
the minimal documented transformation above; it never passed a raw inventory
configuration to the engine.

## Scenario

5 years, 15,000 km/year, 75,000 km total, electricity tariff EUR 0.30/kWh as
an explicit scenario assumption, `ownership_start` 2026-12-16, and
`scenario_registration_date` 2026-12-16 only as a new-car simulation (no
observed first-registration date exists for these new pairs; no price day was
invented). Country defaults stay as loaded from the packs;
`horizon_years_default` and `annual_km_default` are overridden on a deep copy
per case. `allow_draft=True` is the engine's documented research-only path:
`assert_tax_pack_publishable` is never called and every row is
`publishable: false`.

## Results

- Operating TCO: AT 92 OK / 0 blocked / 0 error; DE 56 OK / 0 blocked / 0 error.
- Ownership: AT 82 OK, 10 blocked (BDP rows: only a DE reference price exists and
  it is not relabelled as AT); DE 56 blocked (`ownership_cost` requires an
  AT/EUR result). Ownership uses `depreciation_v1` with the engine default
  resale curve, which is an unverified assumption (label `NOT VERIFIED`), not a
  market resale value.
- Country packs: `AT@1.2.0-draft` (92 rows), `DE@0.1.0-draft` (56 rows).
  Pack status `draft` on every row.
- Shared IDs: 24 checked; AT rows resolve to the AT pack and DE rows to the DE
  pack; 0 pack mismatches; 0 market leaks (the 10 BDP AT rows are disclosed as
  foreign reference prices with `indicative_only: true` and
  `official_local_price: false`).
- Reconciliation (Decimal, seven rounded components): max component delta
  0 cents (tolerance 4), 0 breaches; max |monthly - subtotal/60| 0.5 cents
  (tolerance 1), 0 breaches; max per-km delta 2e-17 EUR, 0 breaches.

## check.mjs

`Input verified: 148 pairs / 124 IDs` and
`{ 'AT OK': 92, 'DE OK': 56 } Structure and reconciliation checked.`
The checker validates structure and selected arithmetic only; raw receipts
were inspected separately in `receipts.jsonl`.

## Tests

- `tests/test_dach009_replay.py`: 31 passed (19 subtests), including real-engine
  AT and DE integration cases, repeated-run isolation, digest verification and
  one-failure isolation.
- `tests/test_rosetta_policy.py` + `tests/test_price_atlas.py`: 145 passed,
  1 skipped, 1 failed:
  `test_dry_run_and_no_db_are_read_only_for_inventory_csv_and_sqlite` fails
  because the apply step rewrites the copied inventory with LF endings
  (raw CRLF hash `c5cc...` becomes `e475...`). This is pre-existing at the
  pinned ledger SHA and is caused by the CRLF working copy on Windows; it is
  not touched by this change and no test was weakened.
- `tests/test_tco_engine.py` + `tests/test_calibration.py` (engine worktree):
  44 passed.

## Determinism

The replay was run twice into empty separate temporary directories (and once
into the committed output directory); `results.jsonl`, `failures.jsonl`,
`receipts.jsonl` and `summary.json` are byte-identical between runs.
`SHA256SUMS` (next to this file) records the four generated data files;
its own SHA256 is `9cf903240dc1e4247cb67f6cdc6d14ba3cb409c8a03ba78d1a2f5199623db498`.

## Blockers

1. `adapt_record`'s per-field provenance gate cannot accept inventory records
   without per-field source URLs; recorded as adapter-blocked, not hidden.
2. Ownership TCO is unsupported for DE results and for AT rows that only have
   a foreign (BDP) reference price. Kept as operating-only success with
   `ownership_status: BLOCKED`.
3. Both country packs are draft: results are research-only and not publishable.
4. Pre-existing Windows CRLF failure in `test_price_atlas.py` (see Tests).
