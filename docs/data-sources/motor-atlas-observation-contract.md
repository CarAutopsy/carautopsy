# A26 — MOTOR ATLAS Common Observation Contract (`Qwen` & `Mistral`)

**Work Order:** `CarAutopsy/carautopsy#212` (`A26`)  
**Normalizer:** `scripts/motor_atlas_normalizer.py`  
**Contract Version:** `1.2`  
**Mode:** Offline normalization over synthetic shape-faithful fixtures only (`network_calls = 0`, `catalog_writes = 0`, `can_promote = False`).

## Contract Overview (`motor-atlas-common-observation`, v1.2)

Maps both **Mistral** (`identity`, `powertrain`, `mass_measurements`, `wltp`, `pricing`, `provenance`, `conflicts`, `missing_fields`) and actual **Qwen** (`manufacturer`, `model_family`, `generation`, `trim`, `market`, `powertrain`, `price`, `provenance`, `conflicts`, `unresolved_fields`) research payloads into one deterministic contract while enforcing:

1. **Duplicate & Determinism Guards:** Rejects duplicate `observation_id`s (NFC + stripped + casefolded) within a batch, flags identical canonical content digests under different IDs (`DUPLICATE_CANONICAL_CONTENT`), NFC-normalizes strings before identity normalization/hashing, and deterministically sorts output `observations` by `observation_id`.
2. **Separated Power Metrics (`observations.power`):** Keeps `system_power_kw`, `ice_power_kw`, `electric_motor_power_kw`, `peak_power_kw`, `continuous_power_30min_kw`, and generic `unclassified_power_kw` strictly distinct — never relabelling `specs.power_kw` as `peak_power_kw`.
3. **Market/Currency Isolation, Bounds & Exact vs Starting Prices (`observations.price`):** Separates `price_class` (`EXACT`, `STARTING_FROM`, `UNKNOWN`), rejects string coercion and out-of-bounds amounts, never defaults missing `currency` or `vat_status` (`"UNKNOWN"`), flags market/currency mismatches (`MARKET_CURRENCY_MISMATCH`), and only populates `list_price_minor` when `price_class == "EXACT"` and currency matches the record market.
4. **Mass Definitions (`observations.masses`):** Records explicit `curb_mass_basis` (or `"UNKNOWN"` when absent — never invented) and holds `at_eigengewicht_kg` / `own_weight_kg` at `null`.
5. **Separated Integrity Digests & Sanitized Rights:** Drops raw caller `raw_payload` blocks from output, distinguishes `artifact_raw_sha256` from `canonical_record_sha256` and `canonical_content_sha256`, and hardcodes `rights_status = "RESEARCH_ONLY_UNVERIFIED"` across both Mistral and Qwen paths (recording caller claims only under `declared_rights_status_ignored` / `declared_confidence_ignored`).
