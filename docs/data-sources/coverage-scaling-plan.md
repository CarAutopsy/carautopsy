# A25 — Staged European Coverage Scaling Plan (100 -> 1,000 Configurations / 100 Families)

**Work Order:** `CarAutopsy/carautopsy#212` (`A25`)  
**Aligned With:** `scripts/eu_coverage_manifest.py` (`TARGET_FAMILIES = 100`, `TARGET_CONFIGURATIONS = 1000`), `scripts/catalog_quality.py`, `docs/data-sources/eu-coverage-manifest.json`  
**Mode:** Design & governance specification only (offline; zero live bulk acquisition without separate owner GO).

---

## 1. Five-Layer Population Separation (Strict Non-Conflation)

Every scaling milestone reports counts across **five non-overlapping layers** so bulk ingestion never inflates verified coverage:

| Layer | Definition | Promotion Gate |
|---|---|---|
| **1. `raw_records`** | Bounded local source rows (EEA, RDW, ADEME, ASTRA, VCA, MOTOR ATLAS, OEM extracts). | Bounded read, schema check, SHA-256 recorded. |
| **2. `canonical_identities`** | Deduplicated `(make, model, generation, variant, model_year)` / EU TVV entities via `catalog_quality.normalize_identity` & TVV Tier-1 key. | Zero unresolved conflicts or `DUPLICATE_IDENTITY`. |
| **3. `verified_specifications`** | Canonical configs with zero `critical_missing_fields`, non-low evidence tier, and market-correct mass/power definitions. | Regulatory + primary corroboration (`VERIFIED_RETRIEVAL_AVAILABLE=True` & owner acceptance). |
| **4. `verified_prices`** | Effective-dated, market-isolated (`AT`, `DE`, `GB`, ...) `variant_level` offers with explicit VAT/tax basis. | Never derived cross-border or from model-level `"ab €"`. |
| **5. `tco_ready_configurations`** | Country-specific (`AT` / `DE`) TCO-computable records passing `validate_tco_readiness.py` + current statutory tax pack. | Requires market-specific statutory fields (e.g., AT `P.2` + **KDV 1967 § 1k `own_weight_kg`** for AT BEVs). |

> **Statutory Guard:** Dutch (`NL`) `massa_ledig` / `massa_rijklaar`, French (`FR`) `Poids_à_vide` / `Masse_OM`, Swiss (`CH`) `Leergewicht`, and EU `EEA` mass `m` are **never** promoted silently to Austrian statutory `Eigengewicht`.

---

## 2. Four Staged Acquisition Milestones

| Stage | Canonical Configurations | Min Model Families | Min Verified Specs Ratio | Min Verified Prices Ratio | Min TCO-Ready Ratio | Acquisition Budget Ceiling |
|---|---:|---:|---:|---:|---:|---|
| **Stage 1 — Bootstrap** | **100** | **20** | `40%` | `15%` | `10%` | `<= 25,000` raw rows, `<= 25` manual dossiers, `0` paid API calls |
| **Stage 2 — DACH & Core EU** | **250** | **45** | `55%` | `25%` | `18%` | `<= 100,000` raw rows, `<= 60` manual dossiers, `0` paid API calls |
| **Stage 3 — Powertrain Depth** | **500** | **75** | `70%` | `40%` | `30%` | `<= 250,000` raw rows, `<= 150` manual dossiers, `<= 1,000` paid API calls |
| **Stage 4 — Full Target** | **1,000** | **100** | `85%` | `60%` | `50%` | `<= 1,000,000` raw rows, `<= 300` manual dossiers, `<= 5,000` paid API calls |

**Ratio denominators.** Every ratio uses the same denominator: post-dedup `canonical_identities` at stage close, excluding records in `AMBIGUOUS_REVIEW_REQUIRED` or `PROBABLE_DUPLICATE`. Numerators are configurations with all required specification fields verified, with at least one verified market-specific list price, or TCO-ready for at least one market (see `ratio_definitions` in the JSON).

**Budgets are ceilings, not authorizations.** Every stage budget and every source limit carries `requires_owner_go: true` and `authorization: NOT_GRANTED`. Nothing in this plan permits acquisition; each stage and source needs a separate owner GO.

Stage transition requires:
1. Meeting all threshold floors in [`coverage-scaling-stages.json`](coverage-scaling-stages.json) as measured by `scripts/eu_coverage_manifest.py`.
2. Zero catalog validation errors (`scripts/validate_catalog.py`), zero audit errors (`scripts/repo_audit.py`), and zero PII retention (`kenteken`, VINs).
3. Explicit owner GO before unlocking bulk downloads or paid adapters (e.g., One Auto API / KBA custom CSV) for Stage 3+.

---

## 3. Source Limits, Licences & Compliance Controls

- **EEA CO2 Monitoring (`DAT-116-en`, `CC BY 4.0`):** Streamed via A10 (`<= 512 MiB` bounded archive intake, `50,000` rows/chunk). `ep (KW)` is peak motor power (never 30-min `P.2`); column `r` is aggregate proxy only; missing `F.1` permissible mass.
- **NL RDW Open Data (`CC0 Public Domain`):** Up to `50,000` rows per offline fixture; **mandatory in-memory stripping of `kenteken` / VIN / `meldcode` before serialization**. Primary zero-cost source for UNECE R85 `30-min` electric power (`nominaal_continu_maximumvermogen`).
- **FR ADEME Car Labelling (`Licence Ouverte / Etalab v2.0`):** Attribution required (`Source: ADEME`); `Poids_à_vide` tagged non-AT-statutory; preserves min/max WLTP & mass bounds.
- **CH ASTRA IVZ / TARGA (`CH OGD`):** Swiss *Typenscheinnummer* <-> EU TVV bridge; respect WAF/User-Agent limits and isolate Swiss weights from AT `Eigengewicht`.
- **UK VCA Car Fuel Data (`OGL v3.0`):** Energy/CO2 corroboration only; strictly isolate `GB` offers from `AT`/`DE`.
- **MOTOR ATLAS Research (`A11`, `<= 100` records/batch):** Candidate/provisional intake only; never counted as verified coverage.
- **OEM Pricelists & Statutory Law (`RIS`, `BMWK`/`gesetze-im-internet`):** Strictly honour `HTTP 403` / `robots.txt` refusals (zero bypasses). Store metadata, URLs, full SHA-256 digests, and factual extracts only when binary redistribution is disallowed.

---

## 4. Deduplication Rules & Freshness Policies

- **Deduplication Hierarchy:**
  1. **Tier 1 (Exact EU TVV):** `(type_approval_number, variant_code, version_code)` + compatible powertrain -> deterministic join across RDW/EEA/ASTRA.
  2. **Tier 2 (Canonical Commercial Key):** `catalog_quality.normalize_identity` `(make_slug|model_slug|generation_slug|variant_slug|model_year_from)` + powertrain. Any collision across distinct TVVs or ambiguous trim names enters `AMBIGUOUS_REVIEW_REQUIRED`.
  3. **Yearless Probable Duplicates:** Records missing `model_year_from` match on `(make_slug, model_slug, variant_slug)` + `_technical_fingerprint` -> `PROBABLE_DUPLICATE` warning (never silent collapse).
- **Freshness & Staleness SLAs (`catalog_quality.source_freshness`):**
  - **OEM Price Lists:** `90 days` max age (prices shift quarterly / MY rollover).
  - **Regulatory Open-Data Snapshots (RDW/ADEME/ASTRA/VCA) & Statutory Tax Packs:** `180 days` max age.
  - **Baseline Vehicle Specs:** `365 days` max age (matches `DEFAULT_MAX_SOURCE_AGE_DAYS = 365`).
  - Stale entries drop to refresh priority `P1` and block automatic promotion until refreshed under owner authorization.
