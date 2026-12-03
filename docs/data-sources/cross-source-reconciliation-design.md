# A23 — Cross-Source Identity & Specification Reconciliation Design

**Work Order:** `CarAutopsy/carautopsy#212` (`A23`)  
**Module:** `scripts/cross_source_reconciliation.py`  
**Sources Covered:** `EEA`, `RDW`, `ADEME`, `ASTRA`, `VCA`, `MOTOR_ATLAS`

## 1. Deterministic Matching Hierarchy

1. **Tier 1 (`EXACT_TVV_MATCH`):**
   - Keys strictly on the normalized EU TVV `(type_approval_number, variant_code, version_code)`. A partial TVV is treated as no TVV.
   - One TVV observed with more than one powertrain is never split into separate entities. It becomes a single entity routed to `AMBIGUOUS_REVIEW_REQUIRED` (`CONFLICTING_POWERTRAIN_ON_SAME_TVV`).
   - Any conflicting `make_slug` or `model_slug` on the same TVV triggers `AMBIGUOUS_REVIEW_REQUIRED` (`CONFLICTING_COMMERCIAL_IDENTITY_ON_SAME_TVV`).
2. **Tier 2 (`COMMERCIAL_IDENTITY_FALLBACK`):**
   - Uses `catalog_quality.normalize_identity` (`canonical_key = make_slug|model_slug|generation_slug|variant_slug|model_year_from`) + `powertrain` when the full TVV is unavailable (for example ADEME, VCA or MOTOR ATLAS). A record attaches to a Tier 1 entity only when its key maps to exactly one TVV with the same powertrain.
   - Routes to **`AMBIGUOUS_REVIEW_REQUIRED`** when:
     - `catalog_quality.has_sufficient_identity(canon)` is `False`;
     - the commercial key matches **more than one distinct full TVV** (`MULTIPLE_TVV_COLLISION`); or
     - two or more commercial-only groups share make, model, model year and powertrain but differ in trim or generation wording, such as `Long Range` vs `LR` (`PROBABLE_DUPLICATE_COMMERCIAL_IDENTITY`, with `probable_duplicate_of`). These are neither auto-merged nor auto-split.

## 2. Record Identity & Determinism

- `record_id` must be unique across the input; a duplicate raises `ReconciliationError`.
- A missing `record_id` defaults to `<source>-<sha256 of the record>[:16]`, so identical rows collide and are rejected rather than counted twice.
- Records, entity members, observations and prices are sorted by `(source_system, record_id)`, so the output is byte-identical under any permutation of the input.

## 3. Preservation of Conflicts, Market Isolation & Austrian Statutory Guards

- **Conflict Preservation:** Disagreements exceeding explicit per-field tolerances (`continuous_power_30min_kw` ±1.0 kW, `mass_in_running_order_kg` ±25.0 kg, `co2_wltp_gpkm` ±3.0 g/km, etc.) or across distinct measurement cycles do not silently pick a winner; all observations stay intact under `preserved_observations` + structured `conflicts` (`CONFLICT_PRESERVED`).
- **Market Isolation:** `market` must be one of `AT`, `DE`, `CH`, `FR`, `GB`, `NL`, `EU`. A price must belong to its record's market, carry that market's currency (`EUR`; `CHF` for `CH`; `GBP` for `GB`), and give `list_price_minor` as a non-negative integer. Anything else fails closed. Prices are keyed per `(market, currency)` so figures from different markets never mix.
- **Austrian Statutory *Eigengewicht* (KDV 1967 § 1k):** Foreign MRO / unladen weights (`EEA`, `RDW`, `ADEME`, `ASTRA`, `VCA`, `MOTOR_ATLAS`) never populate `at_eigengewicht_kg` (remains `None`); attempted substitution raises `FOREIGN_MASS_CANNOT_SUBSTITUTE_AT_EIGENGEWICHT` guard flags.
- **Verification Gate:** Respects `catalog_quality.GATES["VERIFIED_RETRIEVAL_AVAILABLE"]`. While it is `False`, any provenance claiming more than unverified evidence is rejected: `license_verified`, confidence `official`/`high`/`verified`, or an `evidence_class` containing `VERIFIED` but not `UNVERIFIED`. `can_promote_to_verified` is always `False`.
- **MOTOR ATLAS (A11):** Records are accepted only as A11 intake output with `evidence_status = "accepted"` and every `provenance_by_field` entry `owner_reviewed`. Even then they are research-only and never count toward `independent_sources`.

## 4. Adapter Output Mapping (A21 RDW, A22 ADEME)

`adapter_report_to_records` (and `--input <adapter report>` on the CLI, repeatable) maps adapter reports onto reconciliation input without inferring any value:

- **RDW:** `powertrain_specs`, `dimensions` and `wltp` scalars map to `specifications`. Fields listed in `intra_tvv_conflicts` are omitted.
- **ADEME:** `engine_specifications` scalars map directly. A published range (`Masse_OM`, WLTP consumption, CO2) is used only when its minimum equals its maximum; otherwise it is omitted. The TVV is read from `identity.tvv`.
- `own_weight_kg`, prices and any field the adapter did not emit are never produced. Adapter provenance (`evidence_class`, `confidence`, `license_verified`) is carried through to the verification gate.

## 5. Trust Boundaries

- **Provenance is mandatory.** Every input record needs `provenance.evidence_class`; a record without it is rejected. The full provenance block is copied unchanged onto every observation, together with the `original_value` as supplied and, for adapter input, the `source_field_path` it came from.
- **A11 acceptance is a shape check, not authentication.** `evidence_status: accepted` and `review_status: owner_reviewed` are ordinary caller-supplied JSON. MOTOR ATLAS observations are tagged `trust: UNAUTHENTICATED_A11_CLAIM`, every entity reports `a11_acceptance_authenticated: false`, and a metric seen only in research records has status `RESEARCH_ONLY_UNAUTHENTICATED` with no candidate value.
- **Reconciled values are analytical candidates.** A metric within tolerance yields `candidate_value` (the mean, or the single distinct value) with `value_kind: ANALYTICAL_CANDIDATE_UNVERIFIED`, `statutory_use_permitted: false` and `selected_by_source_authority: false`. It is never a statutory input, never a verified value, and `at_eigengewicht_kg` stays `null`.
- **Mass definitions must match.** Mass observations carry a `mass_definition` (adapter mapping sets `NL_RDW_MASSA_RIJKLAAR`, `EU_MRO_MASSE_OM_INCL_75KG_DRIVER` or `TECHNICALLY_PERMISSIBLE_MAX_LADEN_MASS`; anything else is `UNSPECIFIED`). Observations under different definitions are a `definition_conflict` and are never averaged.
