# OPERATION GULF — field mapping (FALCON B002 / OASIS B003)

This mapping is explicitly **staging-only**. It never writes
`data/inventory/consolidated_vehicle_inventory.json`, `data/inventory/carautopsy.db`,
the v2.1 canonical index, FINGERPRINT registry, PRICE ATLAS evidence or any
country-pack engine input. European pricing execution remains Freebuff's.

## Targets consulted

| Target | Source of truth | Role for GCC |
|---|---|---|
| Consolidated ROSETTA inventory | `data/inventory/consolidated_vehicle_inventory.json` | read-only canonical identity/spec lookup |
| Canonical v2.1 index | `db/carautopsy_index_v2.sql`, `db/migrations/0002_index_v2_1.sql` | field vocabulary; `market_offer` still AT/DE/CH only → **GCC market table is a blocker, intentionally not created here** |
| FINGERPRINT | `scripts/fingerprint_registry.py`, `db/migrations/0007_fingerprint_ca_issuance.sql` (#423) | optional `ca_id` verification only; no minting/binding |
| PRICE ATLAS | `scripts/price_atlas.py`, `b002a_evidence.json` (#423) | observation vocabulary, deterministic ID pattern and official-source gate; hard-coded EUR/AT scope is not changed |
| TRIDENT | `scripts/trident_trial.py` (#423) | shadow-only cost context; no engine activation, no accepted receipts |

## Market / currency precision

| Market | Currency | ISO exponent | Minor-unit divisor | Submitted decimal example (synthetic) | Staged `price_minor` |
|---|---|---:|---:|---:|---:|
| AE | AED | 2 | 100 | `123456.78` | `12345678` |
| SA | SAR | 2 | 100 | `350.50` | `35050` |
| QA | QAR | 2 | 100 | `12345.67` | `1234567` |
| KW | KWD | 3 | 1000 | `12.345` | `12345` |
| BH | BHD | 3 | 1000 | `12.345` | `12345` |
| OM | OMR | 3 | 1000 | `45.678` | `45678` |

Rules: `price_major` and `price_minor` may both be supplied only if they agree
exactly; excess decimal precision (e.g. `123456.789` AED) and minor/major
disagreement are rejected. No FX conversion, rounding, VAT-rate inference or
currency substitution is performed. `currency` must match the market in
`research/gulf/gcc_markets.json`.

## FALCON B002 — vehicle/market submission (`record_type: vehicle_market_observation`)

| Submission field (Markdown dotted key or JSON path) | Staged field | Canonical / legacy target | Notes |
|---|---|---|---|
| `submission_id`, `batch`, `producer` | same | census provenance | `batch = FALCON-B002` expected; duplicate submission IDs rejected |
| `market` | `market` | n/a | must be `AE/SA/QA/KW/BH/OM` |
| `vehicle.make`, `vehicle.model` | `vehicle.make`, `vehicle.model` | `consolidated...configurations[].make/model`; slugified lookup | equivalence proof uses identical slug pair |
| `vehicle.generation` | `vehicle.generation` | `configurations[].generation` | slugified comparison; missing → worklist, never assumed |
| `vehicle.model_year` | `vehicle.model_year` | `configurations[].model_year` | exact equality if both stated |
| `vehicle.drivetrain` | `vehicle.drivetrain` | `configurations[].drivetrain` (`RWD/FWD/AWD`) | case-insensitive exact if both stated |
| `vehicle.powertrain` | `identity.powertrain_normalised` | `configurations[].powertrain` | mapped to `BEV/PHEV/HEV/MHEV/EREV/ICE`; unknown → `AMBIGUOUS_IDENTITY` quarantine |
| `vehicle.local_trim` | `market_observation.local_trim` | **market observation only** | Arabic/local trim preserved verbatim; never a canonical variant proof |
| `vehicle.variant` | `vehicle.variant` | candidate display only | exact local variant; not silently canonicalised |
| `vehicle.canonical_config_id` | `identity.canonical_config_id` | existing config_id | reused only if a single known ID is compatible and has no conflicting comparable spec |
| `vehicle.ca_id` | `identity.ca_id` | FINGERPRINT registry `ca_id` | `ca.tmp.*` quarantined; verified only when a registry is supplied; never minted here |
| `vehicle.regional_variant = true` | `quarantine_reasons += REGIONAL_VARIANT` | no canonical merge | local market difference preserved in the observation |
| `vehicle.specs.battery_usable_kwh` | `canonical_spec_assertions[battery_usable_kwh]` | `configurations[].specs.battery_usable_kwh` | relative tolerance 0.1% for equivalence; beyond → conflict quarantine |
| `vehicle.specs.battery_gross_kwh` | `canonical_spec_assertions[battery_gross_kwh]` | `...specs.battery_gross_kwh` | as above |
| `vehicle.specs.battery_kwh` | `...battery_unspecified_kwh` | `...specs.battery_unspecified_kwh` | ambiguous usable/gross stays explicitly unspecified |
| `vehicle.specs.electric_peak_power_kw`, `electric_continuous_power_kw`, `system_power_kw`, `combustion_power_kw`, `engine_displacement_cm3`, `curb_weight_kg`, `gross_vehicle_weight_kg` | same canonical field names | `...specs.*` | only compared when both sides state a value |
| `vehicle.specs.consumption_value` + `consumption_unit` + `consumption_standard` | labelled assertion | `wltp_consumption_kwh_100km` / `wltp_consumption_l_100km` **only when standard is WLTP**; otherwise `consumption_<standard>_<unit>` | EPA/CLTC/NEDC never merged into WLTP; missing standard → `consumption_unlabelled` |
| `vehicle.specs.range_km` + `range_standard` | `wltp_range_km` or `range_<standard>_km` | `...specs.wltp_range_km` only for WLTP | other standards kept labelled |
| `market_observation.currency` | `market_observation.currency` | n/a | must match market currency |
| `market_observation.price_major` / `price_minor` | `price_minor`, `price_value_decimal`, `minor_exponent` | future `market_offer.list_price_gross_minor` shape (new GCC table required — blocker) | Decimal exact; never rounded |
| `market_observation.price_basis` | `price_basis`, `legacy_price_basis` | `list` + `incl_vat` → `uvp_gross_listenpreis` (PRICE ATLAS token); `promotional/financing/transaction` stay distinct | no promotion/financing amount ever becomes a list price |
| `market_observation.vat_inclusion` | `vat_inclusion` | VAT basis label only | **no VAT rate asserted**; `unknown` remains missing-field worklist |
| `market_observation.effective_date` | `effective_date` | future offer `valid_from` shape | ISO `YYYY-MM-DD` |
| `market_observation.distributor`, `promotion_conditions` | same | market observation only | conditions preserved verbatim |
| `market_observation.warranty.*` | `market_observation.warranty` | market observation only | local distributor warranty, never canonical spec |
| `provenance.source_id/url/retrieval_date/source_sha256/publisher/evidence_classification` | `provenance.*` + `provenance_gaps` | PRICE ATLAS official-source gate shape | missing/placeholder → `INCOMPLETE_PROVENANCE`; non-`official_*` → `NON_OFFICIAL_SOURCE` |
| `provenance.language`, `source_text` | `provenance.*` | verbatim preserved | Arabic source text kept unchanged |

Staging IDs: `gulf-<sha256(canonical payload)[:24]>` (PRICE ATLAS `pa-` pattern
adapted, separate namespace).

## OASIS B003 — statutory/operating cost pack (`record_type: statutory_cost_pack`)

| Submission field | Staged field | Canonical / legacy target | Notes |
|---|---|---|---|
| `market`, `cost_pack.currency` | `market`, `cost_items[].currency` | country-pack market code | mismatch → `CURRENCY_MARKET_MISMATCH` reject |
| `cost_pack.items[].item_type` | `cost_items[].item_type` | `country-packs/<CC>/*.yaml` (future, separate) | registration/tax/inspection/fuel/electricity/charging/insurance/other |
| `amount_major` / `amount_minor` | `amount_minor`, `amount_value_decimal`, `minor_exponent` | future country-pack cost field | same precision rules as prices; no invented tax/fee values |
| `unit` | `cost_items[].unit` | cost semantics | missing → exact missing-field worklist entry |
| `effective_from`, `effective_to` | same | effective-dated rules (#425) | ISO dates; `effective_to >= effective_from` |
| `authority` | `cost_items[].authority` | provenance | missing → worklist; no authority invented |
| `estimate = true` | `cost_items[].estimate` | estimates vs statutory facts | an estimate is **never** labelled statutory |
| `provenance.*` | same as FALCON | official-source gate | same quarantine rules |

## Identity/quarantine decision table

| Condition | Result |
|---|---|
| Single declared `config_id`, compatible identity, no comparable spec conflict | `PROVEN_CANONICAL` → canonical identity reused |
| No declared ID, exactly one compatible canonical candidate, no spec conflict | `PROVEN_CANONICAL` (proposed, unverified `ca_id` flagged) |
| Two or more compatible candidates / incompatible declared ID | `AMBIGUOUS_IDENTITY` → quarantine |
| Comparable spec differs beyond 0.1% | `CONFLICTING_SPECIFICATION` → quarantine |
| `regional_variant = true` | `REGIONAL_VARIANT` → quarantine; observation preserved |
| Missing/placeholder provenance or non-`official_*` source | `INCOMPLETE_PROVENANCE` / `NON_OFFICIAL_SOURCE` → quarantine |
| `ca.tmp.*` or malformed `ca_id` | `TEMPORARY_CA_ID` / `CA_ID_MISMATCH` → quarantine |
| Money precision, amount mismatch or currency mismatch | rejected, never staged as accepted |
| `test_only = true` | staged in `test_only.jsonl` only; `disposition = TEST_ONLY`, `diagnostic_disposition` records the underlying validation result; never accepted evidence |

Missing research fields stay `null`; the exact per-market/manufacturer field
list is emitted to `missing_field_worklist.json` and `coverage.md`.
