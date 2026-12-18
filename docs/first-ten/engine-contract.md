# First Ten Austrian BEV Demo Adapter — Engine Contract

Operation: **FIRST TEN B001-B**  
Scope: Python backend only. No frontend, engine, inventory, admission-rule, or database changes.

## Purpose

`scripts/first_ten_demo.py` is an isolated demonstration adapter. It reads one JSON request, resolves supported values from the committed ledger, and calls the existing engine functions. It does not calculate taxes or financial formulas itself.

## Engine functions used

- `tco_engine.load_country_config(ROOT, "AT")` — loads the existing Austrian tax, defaults and inspection pack.
- `tco_engine.calculate_tco(..., allow_draft=True, country="AT", scenario_registration_date="2026-01-15")` — produces the operating and tax cost lines.
- `engine.finance.cash_purchase(...)` — models ownership demonstration cost as purchase price plus operating cost, with resale 0.

The adapter passes modified copies of the loaded defaults to `calculate_tco`. It does not write to the country packs, engine, inventory, SQLite database or admission files.

## Request schema

```json
{
  "canonical_id": "tesla.model-y.juniper.long-range-awd.my2025.bev",
  "market": "AT",
  "annual_km": 15000,
  "ownership_years": 5,
  "electricity_price_eur_kwh": 0.30,
  "purchase_price_eur": 54990,
  "consumption_kwh_100km": 15.0
}
```

- `canonical_id` is the ledger `config_id`.
- `market` must be `AT`. Any other market is blocked; AT data is never substituted for another market.
- `annual_km`, `ownership_years`, `electricity_price_eur_kwh`, `purchase_price_eur` and `consumption_kwh_100km` are optional explicit user overrides. Missing scenario values fall back to the Austrian pack defaults; missing purchase price or consumption falls back to the ledger. The demo scenario uses `15000 km/year`, `5 years`, and `EUR 0.30/kWh`.

## Ledger field resolution

| Engine input | Source |
| --- | --- |
| `dimensions.own_weight_kg` | `specs.at_own_weight_kg` |
| `dimensions.max_permissible_mass_kg` | `specs.gross_vehicle_weight_kg` |
| `performance.electric_motor_continuous_power_w` | `specs.electric_continuous_power_kw * 1000` |
| `energy.consumption_wh_km.real_world` | `consumption_kwh_100km` override, else `specs.wltp_consumption_kwh_100km`, else measured consumption with a warning |
| purchase price | `purchase_price_eur` override, else first non-promotional `AT/EUR` ledger offer |
| `offers[0]` passed to engine | resolved purchase price as `list_price_minor` |
| scenario registration date | fixed demonstration assumption `2026-01-15` |

If the ledger contains multiple AT/EUR offers, the first non-promotional offer in ledger order is selected and a `MULTIPLE_AT_OFFERS` warning lists the alternatives. No price is averaged or invented.

## Input provenance

`input_provenance` labels every input as one of:

- `LEDGER` / `LEDGER_AT_OFFER` — resolved from the committed consolidated inventory, including source id, assertion or offer metadata.
- `USER_OVERRIDE` — supplied explicitly in the request.
- `COUNTRY_PACK_DEFAULT` — taken from the existing Austrian pack.
- `SCENARIO_ASSUMPTION` — fixed demonstration registration date.

The engine's own `cost_provenance` is also returned in `cost_breakdown` and `input_provenance`.

## Output schema

Always returns:

- `canonical_id`
- `market`
- `calculation_status`: `OK`, `PARTIAL`, or `BLOCKED`
- `demo_only`: always `true`
- `operating_cost_total`
- `ownership_cost_total`
- `monthly_cost`
- `cost_per_km`
- `cost_breakdown`
- `input_provenance`
- `missing_fields`
- `warnings`

Additional ownership helpers: `ownership_monthly_cost` and `ownership_cost_per_km`.

Unavailable results are always `null`; missing technical values are never fabricated.

- `operating_cost_total` is `calculate_tco(...).total_5y_eur` (5-year operating cost plus Austrian vehicle taxes).
- `monthly_cost` is `calculate_tco(...).monthly_eur` (operating monthly cost).
- `cost_per_km` is operating cost divided by `annual_km * ownership_years`.
- `ownership_cost_total` is `cash_purchase(...).totals.economic_cost_cents / 100` with resale 0. It equals purchase price plus operating cost. Depreciation, residual value and financing policy remain undefined and are not modelled.

## Admission and quarantine behavior

The adapter is demonstration-only and does not change production admission. It blocks a request when:

- the market is missing or not `AT` (`PROHIBITED_MARKET_SUBSTITUTION` or `INVALID_MARKET`);
- `canonical_id` is absent from the ledger (`UNKNOWN_CANONICAL_ID`);
- the configuration is not a BEV, is absent from the readiness matrix, or is not `at_ready` in `tco_readiness_matrix.json`;
- `rosetta_readiness.readiness_blockers` reports quarantine, unresolved identity or a price hold;
- a required technical field is missing from both the ledger and allowed overrides;
- any explicit numeric input is invalid.

`PARTIAL` means operating cost is available and ownership cost is `null` (for example, the purchase price is unavailable).

## Demonstration selection

The readiness matrix contains 44 AT-ready BEV configurations at the base HEAD.

The demonstration prioritises the three Tesla Model Y Juniper configurations:

1. `tesla.model-y.juniper.long-range-awd.my2025.bev`
2. `tesla.model-y.juniper.long-range-rwd.my2025.bev`
3. `tesla.model-y.juniper.performance.awd.my2025.bev`

Then seven other AT-ready configurations with the strongest available ledger inputs: five configurations with 7 of 8 tracked spec fields present, followed by two with 6 of 8 and usable battery capacity plus dated AT price evidence, all with clean quarantine and conflict status:

4. `skoda.enyaq.facelift-2025.60.rwd.suv.my2025.bev`
5. `skoda.enyaq-coupe.facelift-2025.60.rwd.suv.my2025.bev`
6. `skoda.enyaq-coupe.facelift-2025.85.rwd.suv.my2025.bev`
7. `volkswagen.id-3.neo-e3.style-79-kwh.hatchback.my2026.bev`
8. `renault.r5.i.techno-150-comfort-range.hatchback.my2026.bev`
9. `renault.megane.i-e-tech-elektrisch-seit-2022.esprit-alpine-e-tech-elektrisch-220.fwd.bev`
10. `renault.r4.i-e-tech-elektrisch-seit-2025.techno-e-tech-elektrisch-150-comfort-range.fwd.bev`

## Scenario results

Scenario: AT, 15,000 km/year, 5 years, EUR 0.30/kWh. Full responses and blocked-case responses are in `docs/first-ten/demo-vehicle-results.json`.

| # | Canonical ID | Operating EUR | Ownership EUR | Monthly EUR | EUR/km |
| --- | --- | ---: | ---: | ---: | ---: |
| 1 | `tesla.model-y.juniper.long-range-awd.my2025.bev` | 14913.60 | 69903.60 | 248.56 | 0.20 |
| 2 | `tesla.model-y.juniper.long-range-rwd.my2025.bev` | 13251.30 | 63241.30 | 220.85 | 0.18 |
| 3 | `tesla.model-y.juniper.performance.awd.my2025.bev` | 15923.40 | 78913.40 | 265.39 | 0.21 |
| 4 | `skoda.enyaq.facelift-2025.60.rwd.suv.my2025.bev` | 12666.30 | 57446.30 | 211.10 | 0.17 |
| 5 | `skoda.enyaq-coupe.facelift-2025.60.rwd.suv.my2025.bev` | 12716.70 | 60196.70 | 211.95 | 0.17 |
| 6 | `skoda.enyaq-coupe.facelift-2025.85.rwd.suv.my2025.bev` | 13072.20 | 60552.20 | 217.87 | 0.17 |
| 7 | `volkswagen.id-3.neo-e3.style-79-kwh.hatchback.my2026.bev` | 12405.30 | 60895.30 | 206.75 | 0.17 |
| 8 | `renault.r5.i.techno-150-comfort-range.hatchback.my2026.bev` | 11707.20 | 44397.20 | 195.12 | 0.16 |
| 9 | `renault.megane.i-e-tech-elektrisch-seit-2022.esprit-alpine-e-tech-elektrisch-220.fwd.bev` | 12146.10 | 53636.10 | 202.44 | 0.16 |
| 10 | `renault.r4.i-e-tech-elektrisch-seit-2025.techno-e-tech-elektrisch-150-comfort-range.fwd.bev` | 11798.10 | 46588.10 | 196.64 | 0.16 |

All 10 selected vehicles returned `OK` for operating and ownership calculations. No selected vehicle was blocked.

Blocked cases tested in the results artifact:

- `tesla.model-y.juniper.long-range-awd.my2025.bev` with `market: "DE"` -> `BLOCKED` (`PROHIBITED_MARKET_SUBSTITUTION`).
- `tesla.model-y.juniper.long-range-rwd.bev` -> `BLOCKED` (`NOT_AT_READY`, `QUARANTINED`, missing `dimensions.max_permissible_mass_kg`).
- `tesla.model-y.juniper.standard-rwd.bev` -> `BLOCKED` (`NOT_AT_READY`, `QUARANTINED`, `MULTIPLE_AT_OFFERS`).
- `does.not.exist.bev` -> `BLOCKED` (`UNKNOWN_CANONICAL_ID`).

## Remaining blockers for production

- The Austrian tax pack status is `draft`; calculations require `allow_draft=True` and publication remains refused.
- Most engine cost defaults (energy, maintenance, insurance, tyres, inspection) are `UNSOURCED_DEFAULT`.
- Ownership cost has no repository depreciation, residual or financing policy; the demo uses zero resale and purchase + operating only.
- Production admission and publication gates are unchanged and no vehicle is admitted by this demo.
- Several selected vehicles use the first ledger AT/EUR offer when the ledger contains multiple offers; warnings disclose this.

## Tests

`tests/test_first_ten_demo.py` covers valid engine outputs, explicit overrides, missing fields, missing purchase price, invalid canonical IDs, prohibited market substitution, invalid numeric inputs, and stdin CLI output.

Run:

```bash
python -m unittest tests.test_first_ten_demo -v
```
