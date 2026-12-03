# A28 — Dataset-Specific Source Permission Manifest

**Work Order:** `CarAutopsy/carautopsy#212` (`A28`)  
**Manifest:** [`source-permission-manifest.json`](source-permission-manifest.json)  
**Validator:** `scripts/validate_source_permissions.py`

## Governance Rules

1. **Public availability never grants authorization:** Every dataset carries `publicly_available` separately from `owner_authorized` (currently `false` across all datasets until explicit owner sign-off).
2. **Seven Explicit Rights Dimensions per Dataset:**
   - `retrieval`: allowed flag, approved protocol, owner GO requirement, rate/size limit.
   - `storage`: allowed flag, mandatory PII stripping (`nl-rdw-open-data`, `ch-astra-ivz`, `motor-atlas-research`), raw binary retention policy.
   - `processing`: purpose bound and market-isolation rule (e.g., `NL_NOT_AT_EIGENGEWICHT`, `STRICT_AT_VS_DE`).
   - `redistribution`: OEM PDFs/HTML strictly forbid raw binary redistribution (`raw_binary_allowed: false`).
   - `attribution`: mandatory copyright/open-licence attribution string.
   - `expiry`: hard ISO `expires_on` cutoff and review cadence (`90d` OEM/research, `180d` open-data/statutes).
   - `revocation`: live `revoked` flag, `revoked_at` timestamp, and mandatory takedown/quarantine procedure.
