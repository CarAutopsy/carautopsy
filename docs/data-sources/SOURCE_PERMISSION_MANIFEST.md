# A28 — Dataset-Specific Source Permission Manifest

**Work Order:** `CarAutopsy/carautopsy#212` (`A28`)  
**Manifest:** [`source-permission-manifest.json`](source-permission-manifest.json)  
**Validator:** `scripts/validate_source_permissions.py`

## Governance Rules

1. **Advisory Offline Policy Only Until Authenticated Authority:** Every dataset carries `publicly_available` separately from `owner_authorized` (`false` across all datasets). Caller-mutated `owner_authorized=True` NEVER grants runtime authority; `is_action_authorized()` requires an explicit validated `evaluation_date`, clean revocation/expiry state, `catalog_quality.GATES["VERIFIED_RETRIEVAL_AVAILABLE"] == True`, and an independently verified dataset/action authority receipt.
2. **Fail-Closed Validation & Date Integrity:** Duplicate JSON keys, duplicate `dataset_id` entries, impossible calendar dates (e.g. `2026-02-30`), and missing/non-boolean `revocation.revoked` fields fail closed.
3. **Seven Explicit Rights Dimensions per Dataset:**
   - `retrieval`: allowed flag, approved protocol, owner GO requirement, rate/size limit.
   - `storage`: allowed flag, mandatory PII stripping (`nl-rdw-open-data`, `ch-astra-ivz`, `motor-atlas-research`), raw binary retention policy.
   - `processing`: purpose bound and market-isolation rule (e.g., `NL_NOT_AT_EIGENGEWICHT`, `STRICT_AT_VS_DE`).
   - `redistribution`: OEM PDFs/HTML strictly forbid raw binary redistribution (`raw_binary_allowed: false`).
   - `attribution`: mandatory copyright/open-licence attribution string.
   - `expiry`: hard ISO `expires_on` cutoff and review cadence (`90d` OEM/research, `180d` open-data/statutes).
   - `revocation`: live boolean `revoked` flag, `revoked_at` timestamp, and mandatory takedown/quarantine procedure.
