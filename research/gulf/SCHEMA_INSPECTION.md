# OPERATION GULF — read-only schema inspection

All findings below were obtained read-only from PR #427's exact head
`c1ca89747e237d967012d09f594b93b7e1c2b7d4` and from other branches via
`git show <ref>:<path>` / `git ls-tree`. Nothing in #420, #423, the production
database or the consolidated inventory was changed by this preparation.

## 1. ROSETTA (base of #427)

- `data/inventory/consolidated_vehicle_inventory.json` — `schema_version: 2`,
  1,305 configurations, 51 manufacturers. Configuration fields include
  `config_id`, `make`, `model`, `generation`, `variant`, `trim`, `model_year`,
  `powertrain`, `drivetrain`, `specs`, `spec_assertions`, `spec_provenance`,
  `market_observations`, `conflicts`, `quarantine_notices` and `identifiers`.
  `market_observations` entries carry `market`, `price_value`, `currency`,
  `price_basis`, `price_date`, `vat_status` and `source_id`/`source_ids`.
- Markets actually present: `AT` (461), `DE` (388), `CN`, `NL`, `SE`, `NO` and
  one legacy `Austria (AT)` label. **No GCC market or non-EUR/other currency
  observation exists.** Powertrains include BEV, ICE Petrol/Diesel, HEV, PHEV,
  MHEV, EREV plus legacy German labels (`Elektrizitaet`, `Strom`, `Super`, ...).
- `data/inventory/carautopsy.db` (tracked, read-only here) is the v2 research
  ledger: `configurations` (1,305), `market_observations` (870),
  `spec_assertions` (3,967), `conflicts` (73), `quarantine_notices` (626),
  `manufacturers` (51), `models` (286), `identifier_observations` (0),
  `configuration_identifier_links` (0).
- `scripts/rosetta_exact_lookup.py` is a strict exact-code lookup with five
  systems (`AT_NATCODE`, `CH_TG`, `DE_HSN_TSN`, `DE_KBA_HHN_PARTIAL`,
  `EU_TYPE_APPROVAL_TVV`), fail-closed rights gating, leading-zero preservation
  and no fuzzy matching. There are no GCC identifier namespaces; GCC records
  must not be invented into these systems.
- `db/carautopsy_index_v2.sql` and `db/migrations/0002_index_v2_1.sql` define the
  *canonical index*: `vehicle_config` (permanent `ca.*` identity),
  `market_offer` with `market CHECK (market IN ('AT','DE','CH'))`,
  `source_assertions`, `production_interval`, `commercial_versions`,
  `commercial_aliases`, `commercial_technical_links`,
  `vehicle_identifiers`, `research_snapshots` and `snapshot_refs`. v2.1 is
  additive and keeps `schema_version = '2.1.0'`.
- `schemas/vehicle-variant.schema.json` and `schemas/vehicle-specification.schema.json`
  are the public structural contracts. The latter is strictly
  `additionalProperties: false` with an integer `schema_version: 1` and a
  closed `specifications` object. The GCC extension therefore lives in a
  **separate research schema**, not inside these frozen contracts.

## 2. FINGERPRINT (#423, inspected at `origin/feat/price-atlas-b002a-at-pricing`)

- `scripts/fingerprint_registry.py` reconciles four historical identity pools
  into `data/master/fingerprint_identity_manifest.json` and a JSONL registry
  keyed by `current_config_id`. Classes: `confirmed_issued`,
  `calculated_unissued_legacy_hash`, `leaked_shadow_ephemeral`, `burned_gap`;
  statuses: `active`, `retired`, `reserved`, `burned`. Active CA IDs are
  grandfathered/minted/backfilled; legacy hashes are **audit-only, never
  reissued**. `legacy_hash_ca_id(cfg) = ca.<sha256(cfg)[:12]>`.
- `db/migrations/0007_fingerprint_ca_issuance.sql` rebuilds `ca_issuance` as
  append-only, rejects `ca.tmp.*`, and adds append-history
  `ca_identity_bindings` with unique active bindings per `ca_id`/`config_id`.
  `master_mode = production`, `fingerprint_version = 1` in `fingerprint_meta`.
- **Implication for GULF:** this PR never mints or binds CA IDs. A submitted
  `ca_id` is only a reference and is verified against the registry if supplied;
  `ca.tmp.*` is quarantined. Genuine GCC identities remain proposed until an
  owner-authorised issuance on the registry side.

## 3. PRICE ATLAS (#423)

- `scripts/price_atlas.py` classifies every BEV/market pair. Accepted AT price
  evidence requires a source with URL, publisher, effective date, SHA-256 and
  `evidence_classification` starting `official_`; exact EUR decimal prices are
  kept as `price_value_decimal` plus a numeric field. Accepted basis is
  `uvp_gross_listenpreis`; promotions and financing are excluded. IDs are
  deterministic: `pa-<sha256(canonical payload)[:24]>`. Ingestion is idempotent
  and never removes existing observations. `build_census` reports
  manufacturer/country counts and a missing-price worklist. Publication is
  fail-closed (`publication_authorized_configurations: 0`).
- `_validate_evidence` hard-rejects `source["currency"] != "EUR"` or
  `source["market"] != "AT"`. PRICE ATLAS cannot accept GCC evidence as-is.
- `b002a_evidence.json` is `schema_version: price-atlas-evidence-1`, batch
  `B002-A`, with `sources[]` and `observations[]`. **FALCON B002** in this
  mission uses its own batch code (`FALCON-B002`) and a separate GCC schema;
  it maps onto PRICE ATLAS observation fields without editing #423.

## 4. TRIDENT (#423)

- `scripts/trident_trial.py` is a shadow-only selector → engine → financial
  report driver. It copies a pinned CHRONOS tree to a throwaway directory,
  reads `STATUTORY` fields (`at_own_weight_kg`, `gross_vehicle_weight_kg`,
  `electric_continuous_power_kw`, `wltp_consumption_kwh_100km`), binds explicit
  assumptions, and labels receipts `SYNTHETIC CONTROL, RECEIPTS PROPOSED, NOT
  ACCEPTED` or `USER_ASSUMPTION`. It performs no publication and no production
  write. GULF does not activate the engine; GCC cost packs are staged research
  only and never become TCO-ready receipts.

## 5. Gap that this extension closes (without touching those schemas)

1. No GCC market/currency vocabulary or precision rule existed.
2. No intake accepted Qwen/DeepSeek Markdown or JSONL.
3. No explicit split existed between canonical technical specs and local market
   observations (price, VAT label, distributor warranty, Arabic source text).
4. No deterministic, idempotent, fail-closed GCC validation with quarantine
   and an exact missing-field worklist existed.

`research/gulf/gcc_markets.json`, `research/gulf/schema/gcc-submission.schema.json`
and `scripts/gulf_intake.py` provide those four pieces strictly in the research
staging area. See `FIELD_MAPPING.md` and `README.md`.
