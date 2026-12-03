# A26 — MOTOR ATLAS Common Observation Contract (`Qwen` & `Mistral`)

**Work Order:** `CarAutopsy/carautopsy#212` (`A26`)  
**Normalizer:** `scripts/motor_atlas_normalizer.py`  
**Mode:** Offline normalization over synthetic fixtures only (`network_calls = 0`, `catalog_writes = 0`, `can_promote = False`).

## Contract Overview (`motor-atlas-common-observation`, v1.0)

Maps both **Mistral** (`identity`, `powertrain`, `mass_measurements`, `wltp`, `pricing`, `provenance.field_provenance`, `conflicts`, `missing_fields`) and **Qwen** (`research_agent: "qwen"`, `vehicle`, `specs`, `price`, `source`, `rights`, `field_provenance`) outputs into a single deterministic schema while preserving:

1. **Verbatim Raw Payload:** Complete unmutated input record under `raw_payload` paired with canonical `raw_payload_sha256`.
2. **Field-Level Provenance:** Section/field citations (`field_provenance` + `sources`).
3. **Market & Statutory Isolation:** Explicit 2-letter `market` (`AT`, `DE`, ...) and `own_weight_kg: null` so foreign curb weights never enter as Austrian statutory *Eigengewicht*.
4. **Temporal & Rights Metadata:** Explicit `dates` (`retrieved_at`, `price_date`, `document_dates`) and `rights` (`redistribution_allowed: false`, `rights_status`, `license_terms`). Self-attested `"confidence_tier": "official"` is recorded only as `declared_confidence_ignored` while `VERIFIED_RETRIEVAL_AVAILABLE` is `False`.
