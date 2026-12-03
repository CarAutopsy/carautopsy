# A24 — GOLD Source Hunt Reviewable Evidence Handover

**Work Order:** `CarAutopsy/carautopsy#212` (`A24`)  
**Machine-Readable Manifest:** [`gold-source-hunt-manifest.json`](gold-source-hunt-manifest.json)  
**Validator:** `scripts/validate_gold_handover_manifest.py`  
**Coordinated PRs (Non-Overlapping):** `#229`, `#230`, `#231`, `#232`, `#233`

## Purpose & Reproducibility Guarantees

This handover captures every verified public URL, retrieval timestamp, document version/effective date, field locator, full 64-character SHA-256 digest, copyright/redistribution policy, market isolation boundary, and unresolved field across the six GOLD configurations (`Kia EV3`, `VW Tiguan AT 4Me / DE Trend`, `Renault 5 E-Tech 52 kWh`, `Fiat 500e`, `Tesla Model 3`, `Tesla Model Y`) plus the Austrian RIS statutory basis (`KFG 1967 § 2` & `KDV 1967 § 1k`).

- **Zero dependency on local agent scratch directories:** All reproduction instructions reference official public URLs directly.
- **Copyright & Redistribution Compliance:** OEM pricelist PDFs and configurator/version HTML documents remain `METADATA_AND_EXTRACTS_ONLY` (not committed as raw binaries); NL RDW fixtures are `CC0_PUBLIC_DOMAIN`, FR ADEME is `ETALAB_LICENCE_OUVERTE_V2`, and Austrian RIS statutes are `OPEN_LAW_STATUTE`.
- **Respected Access Controls:** `fiat.at`, `fiat.de`, `media.stellantis.com`, and `tesla.com` returned `HTTP 403` and were never bypassed; their prices remain `UNKNOWN`.
- **Statutory & Quarantine Integrity:** Austrian `own_weight_kg` (`Zulassungsschein Feld G`) remains `UNKNOWN` across all BEVs pending individual CoC / Zulassungsschein proof per **KDV 1967 § 1k**, and Tesla Model 3 battery capacity remains quarantined (`#229`).
