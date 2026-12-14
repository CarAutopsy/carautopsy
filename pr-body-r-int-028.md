# R-INT-028 — top-200 research batches 1–5 (pilot mode)

Ingests the five R9 research batches (`R9_BATCH_1..5.json`, 418 trims across ~100 model
families / 26 makes) and the `TOP200_DE_AT_CH.json` registration table into the integrated
pilot ledger, under the R-INT-025/026 pilot rules. Stacked on `feat/r-int-027-integrate`
(head of PR #380, `e254042c`). Research answers are never `verified`; every applied field is
flagged `needs_research`.

## What changed
- **Identity matching** (`scripts/audit_and_digest_r_int_028.py`): each trim is matched to an
  existing config by make, model family, powertrain, power, battery/displacement and drivetrain
  (fuel-aware, PHEV/BEV name detection, explicit-drivetrain hard check, name-power fallback for
  empty shells). Matched trims fill empty fields post-fold; unmatched trims are added through the
  normal ingest path (`add_observation_to_store`, same id scheme). No second row is created for
  hardware that already exists.
- **Pilot values**: confidence `secondary` (official primary) / `secondary-low` (database) /
  `derived` (range midpoints, computed gross weight); a filled non-verified value is replaced only
  by a strictly better source. EU running-order weights (incl. driver) → `at_own_weight_kg` −75 kg;
  DIN/Eigengewicht as is. ICE displacement → `engine_displacement_cm3` assertion, CO2 →
  `wltp_co2_g_km` (PHEV weighted → `wltp_co2_weighted_g_km`), fuel consumption →
  `wltp_consumption_l_100km` / `_kwh_100km` (existing AT/DE tax-engine fields). F04 guard: no
  electric power is written to a row the ledger labels pure ICE.
- **Prices**: `market_observations` AT (EUR), DE (EUR), CH (CHF), basis `list`/`ab`.
- **Top-200 table**: `data/autobahn/top200_de_at_ch.json` (family ranks + per-country DE/AT/CH
  registrations + sources).
- **Selector**: `scripts/shadow_pack.py` `MAKES` extended with the 21 batch makes;
  `scripts/shadow_census.py` `PRIORITY`/`priority_order` extended to match.
- **Re-pin**: `scripts/shadow_verify.py` `INVENTORY` = sha256 of the rebuilt `carautopsy.db`.

## Results
| metric | value |
|---|---|
| CONFIGS before → after | **1348 → 1670** (+322) |
| trims matched / added | **96 matched / 322 added** |
| spec fills on existing configs (post-fold) | 475 specs + 77 displacement assertions + 73 price observations |
| total filled spec fields | 4512 → 6936 (+2424) |
| full suite | **1914 passed**, 99 skipped, 1475 subtests passed |
| shadow_verify | **ALL CHECKS PASSED** (gateway 8795 / web 3095) |
| journeys | **34/34** |

## Safety (verified before/after against `e254042c`)
- No `config_id` lost (0); JSON and SQLite agree.
- No `verified` value changed (0); verified-field count unchanged (311).
- Per-field filled counts never lower.
- **Tesla baseline intact: 26** (ids unchanged); FIRST-03 Austria still reproduces 30,464.04.

## Pre-existing failures (not caused by this branch)
Two failures also fail on the clean baseline (`e254042c`, confirmed by stash/run) and are
documented in `docs/shadow/FIRST_DRIVE.md`:
- `tests/test_pressroom_render.py::PdfTests::test_p25_pdf_labels_and_figures` (Edge headless
  print-to-pdf writes no PDF on this host).
- `tests/test_roadworthy_readiness.py::test_adapter_accepts_renault_5_record` (adapter finding
  `offers.0.country`, `offers.0.currency`).

## Tests
`tests/test_r_int_028.py`: a new BEV / PHEV / ICE config each carry values (ICE asserts
displacement/CO2/consumption land in the existing tax fields), an existing config got a filled
field, a CH price is stored with currency CHF, no id lost vs `e254042c`, no verified change, and
the top-200 table is stored with sources. Snapshot tests (`test_r_int_022/023/026`) updated for
the new ledger totals; TCO readiness matrix / scenarios / quality audit regenerated.
