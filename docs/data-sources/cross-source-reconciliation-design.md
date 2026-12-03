# A23 — Cross-Source Identity & Specification Reconciliation Design

**Work Order:** `CarAutopsy/carautopsy#212` (`A23`)  
**Module:** `scripts/cross_source_reconciliation.py`  
**Sources Covered:** `EEA`, `RDW`, `ADEME`, `ASTRA`, `VCA`, `MOTOR_ATLAS`

## 1. Deterministic Matching Hierarchy

1. **Tier 1 (`EXACT_TVV_MATCH`):**
   - Keys strictly on normalized EU TVV `(type_approval_number, variant_code, version_code)` + normalized `powertrain`.
   - Any conflicting `make_slug` or `model_slug` on the exact same TVV immediately triggers `AMBIGUOUS_REVIEW_REQUIRED` (`CONFLICTING_COMMERCIAL_IDENTITY_ON_SAME_TVV`).
2. **Tier 2 (`COMMERCIAL_IDENTITY_FALLBACK`):**
   - Uses `catalog_quality.normalize_identity` (`canonical_key = make_slug|model_slug|generation_slug|variant_slug|model_year_from`) + `powertrain` when full TVV is unavailable (e.g., ADEME/VCA/MOTOR ATLAS).
   - Routes unconditionally to **`AMBIGUOUS_REVIEW_REQUIRED`** if:
     - `catalog_quality.has_sufficient_identity(canon)` is `False`, OR
     - the commercial key matches **more than one distinct full TVV** (`MULTIPLE_TVV_COLLISION`).

## 2. Preservation of Conflicts, Market Isolation & Austrian Statutory Guards

- **Conflict Preservation:** Disagreements exceeding explicit per-field tolerances (`continuous_power_30min_kw` ±1.0 kW, `mass_in_running_order_kg` ±25.0 kg, `co2_wltp_gpkm` ±3.0 g/km, etc.) or across distinct measurement cycles do not silently pick a winner; all observations stay intact under `preserved_observations` + structured `conflicts` (`CONFLICT_PRESERVED`).
- **Market Isolation:** Pricing rows are keyed per `(market, currency)` (`market_isolated_prices`) so `GB`, `AT`, `DE`, `FR`, `NL`, and `CH` figures never mix.
- **Austrian Statutory *Eigengewicht* (KDV 1967 § 1k):** Foreign MRO / unladen weights (`EEA`, `RDW`, `ADEME`, `ASTRA`, `VCA`, `MOTOR_ATLAS`) never populate `at_eigengewicht_kg` (remains `None`); attempted substitution raises `FOREIGN_MASS_CANNOT_SUBSTITUTE_AT_EIGENGEWICHT` guard flags.
- **Verification Gate:** Respects `catalog_quality.GATES["VERIFIED_RETRIEVAL_AVAILABLE"]`; rejects self-attested `official` / `license_verified` inputs offline (`can_promote_to_verified = False`).
