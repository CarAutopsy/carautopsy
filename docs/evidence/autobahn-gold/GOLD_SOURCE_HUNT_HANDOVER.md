# A24 — GOLD Source Hunt Reviewable Evidence Handover

**Work Order:** `CarAutopsy/carautopsy#212` (`A24`)  
**Machine-Readable Manifest:** [`gold-source-hunt-manifest.json`](gold-source-hunt-manifest.json)  
**Validator:** `scripts/validate_gold_handover_manifest.py`  
**Coordinated PRs (Non-Overlapping):** `#229`, `#230`, `#231`, `#232`, `#233`

## Purpose & Reproducibility Guarantees

This handover captures every public URL, retrieval timestamp, document version/effective date, field locator, full 64-character SHA-256 digest, copyright/redistribution policy, market isolation boundary, and unresolved field across the six GOLD configurations (`Kia EV3`, `VW Tiguan AT 4Me / DE Trend`, `Renault 5 E-Tech 52 kWh`, `Fiat 500e`, `Tesla Model 3`, `Tesla Model Y`) plus the Austrian RIS statutory basis (`KFG 1967 § 2` & `KDV 1967 § 1k`).

- **Zero dependency on local agent scratch directories:** All reproduction instructions reference official public URLs directly.
- **Copyright & Redistribution Compliance:** OEM pricelist PDFs and configurator/version HTML documents remain `METADATA_AND_EXTRACTS_ONLY` (not committed as raw binaries); NL RDW fixtures are `CC0_PUBLIC_DOMAIN`, FR ADEME is `ETALAB_LICENCE_OUVERTE_V2`, and Austrian RIS statutes are `OPEN_LAW_STATUTE`.
- **Respected Access Controls:** `fiat.at`, `fiat.de`, `media.stellantis.com`, and `tesla.com` returned `HTTP 403` and were never bypassed; their prices remain `UNKNOWN`.
- **Statutory & Quarantine Integrity:** Austrian `own_weight_kg` (`Zulassungsschein Feld G`) remains `UNKNOWN` for all six configurations, including the VW Tiguan, pending individual CoC / Zulassungsschein proof per **KDV 1967 § 1k**. No source in this manifest binds it. Tesla Model 3 and Model Y usable battery capacity remains quarantined (`#229`). Each vehicle lists these as exact field paths in `quarantined_fields`, and the validator rejects any locator that would bind them.

## Digest Status: Format Check Is Not Verification

The SHA-256 digests were recorded by the retrieving agent. OEM documents are `METADATA_AND_EXTRACTS_ONLY` and are not committed, so nothing in this repository can be re-hashed against them. Every digest is therefore marked `digest_status: CLAIMED_UNVERIFIED`, and the validator checks only its format: 64 lowercase hex characters, not a repeated-character placeholder. A digest becomes `ARTIFACT_VERIFIED` only when `artifact_path` names a committed file under `docs/evidence/` that the validator re-hashes to the same value. For the same reason, evidence tiers say `PRIMARY_SOURCE_UNVERIFIED`; the validator rejects a tier that claims `VERIFIED` unless every source on that vehicle is artifact-verified.

## Field-Level Binding

`field_locators` may only use bindable canonical field names: `continuous_power_30min_kw`, `peak_power_kw`, `max_permissible_mass_kg`, `mass_in_running_order_kg`, `at_list_price_eur`, `de_list_price_eur`, `wltp_consumption_wh_km`, `wltp_fuel_l_per_100km`, `co2_wltp_gpkm`, `engine_displacement_cm3` and `tvv`. Ranges and multi-field extracts (for example brochure mass ranges or combined price/WLTP notes) are kept verbatim under `context_locators` and do not bind any field.
