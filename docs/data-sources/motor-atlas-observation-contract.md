# A26 — MOTOR ATLAS Common Observation Contract (`Qwen` & `Mistral`)

**Work Order:** `CarAutopsy/carautopsy#212` (`A26`)  
**Normalizer:** `scripts/motor_atlas_normalizer.py`  
**Contract Version:** `1.1`  
**Mode:** Offline normalization over synthetic shape-faithful fixtures only (`network_calls = 0`, `catalog_writes = 0`, `can_promote = False`).

## Contract Overview (`motor-atlas-common-observation`, v1.1)

Maps both **Mistral** (`identity`, `powertrain`, `mass_measurements`, `wltp`, `pricing`, `provenance`, `conflicts`, `missing_fields`) and actual **Qwen** (`manufacturer`, `model_family`, `generation`, `trim`, `market`, `powertrain`, `price`, `provenance`, `conflicts`, `unresolved_fields`) research payloads into one canonical observation contract while preserving:

1. **Separated Power Metrics (`observations.power`):** Keeps `system_power_kw`, `ice_power_kw`, `electric_motor_power_kw`, `peak_power_kw`, and `continuous_power_30min_kw` strictly distinct — never conflating component power with system power or peak with UNECE R85 30-minute continuous power.
2. **Exact vs Starting Prices & Uncertainty (`observations.price`):** Separates `price_class` (`EXACT`, `STARTING_FROM`, `UNKNOWN`), never defaults missing `currency` or `vat_status` (marks `"UNKNOWN"`), and only populates `list_price_minor` when `price_class == "EXACT"` and currency is explicitly known.
3. **Mass Definitions (`observations.masses`):** Records explicit `curb_mass_basis` (`eu_mass_in_running_order`, `din_unladen`, `UNKNOWN`) and holds `at_eigengewicht_kg` / `own_weight_kg` at `null`.
4. **Separated Integrity Digests:** Distinguishes original input byte digest (`artifact_raw_sha256` from bounded file reads) from normalized per-record digest (`canonical_record_sha256`).
5. **Field-Level Source Bindings & Unresolved Fields:** Preserves `field_provenance`, `sources`, `conflicts`, and `unresolved_fields`; self-attested `confidence_tier` never unlocks promotion while `VERIFIED_RETRIEVAL_AVAILABLE` is `False`.
