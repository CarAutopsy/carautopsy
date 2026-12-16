# OPERATION ROSETTA — Cline primary lane (CH + EU identifier collection)

Lane: `R-CL-001`, issue #312, parent #310. Branch `research/rosetta-cline-ch-eu`, base
`2259627079d551efee05326a72a432de99987e36` (verified PUBLIC_ONLY baseline `feat/consolidated-vehicle-inventory`).
The owner's LOCAL_ONLY commit `3791c3f` and descendants were not touched.

## What was collected

### CH — Swiss ASTRA/FEDRO TAS "Personenwagen" (system `CH_TG`)
- Official bulk extract `TAS_Personenwagen.xlsb` (30,795,955 bytes, publication 2026-12-04),
  downloaded to a local staging directory **outside git**; SHA-256 pinned in `manifest.json`.
- **128,608 observations** — every row of the release (128,599 explicit `M1` + 9 blank-category
  rows kept and flagged), 170 makes, each with:
  - `swiss_type_approval_number` (the Swiss TG number, successor of the TARGA code),
  - `eu_type_approval_number` + `eu_extension_valid_from/to` as recorded by Switzerland
    (**126,696 of 128,608 rows** carry the EU crosswalk),
  - `type` / `variant` / `version` preserved exactly,
  - make name + make code, fuel code, drive code (raw codes kept in evidence),
  - approval / expiry / cancellation lifecycle fields.
- `model_year` is **never** derived; approval and registration dates are not model years.
- Identity links to the consolidated inventory are **name-based candidates only**
  (`CANDIDATE`/`AMBIGUOUS`/`UNMATCHED`); nothing is auto-merged.

### EU — EEA type-approval microdata (system `EU_TYPE_APPROVAL_TVV`)
- Repository-staged extracts only: 2018 WLTP sample (154 records) + 2017 120-record extract
  (120 records) = **274 observations**, CC BY 4.0, pinned to the staged artifact hashes.
- The pinned identity map (`docs/data-sources/identity-map/v1.json`, 58 entries) binds EEA
  record IDs to consumer identities; where exactly one inventory configuration carries that
  make+model, the observation is `EXACT_EVIDENCE` (13 rows, e.g. `EU_TVV_2018_AT_2887803`
  → `e9*2007/46*6537*00` → Nissan Leaf 40KWH → `nissan.leaf-40kwh.leaf-40kwh.bev`).
- **The full EEA datahub release could not be retrieved on 2026-12-07** (eea.europa.eu
  unreachable from both the workstation and the runner VM — recorded in `sources.json`
  retrieval_failures). Coverage is therefore explicitly NOT complete for EU; the extractor
  accepts any official EEA microdata TSV so the bulk run reproduces once access exists.

## Files

| File | Purpose |
|---|---|
| `sources.json` | Source inventory with rights, releases, sizes and retrieval failures |
| `observations/ch-001..037.jsonl` | 128,608 Swiss observations, shards ≤ 10,000 rows and ≤ 5 MiB |
| `observations/eu-001..002.jsonl` | 274 EU observations from staged extracts |
| `manifest.json` | Shard hashes, input artifact hashes, counts by country/system/make/status, dedup rules, exclusions, retrieval failures |
| `coverage.json` | Denominators, match-status distribution, completeness claims, crosswalk volume, peer-check status |
| `extract_tas_personenwagen.mjs` | Reproducible Swiss extractor (Node + SheetJS) |
| `extract_eea_staged.mjs` | Reproducible EEA extractor (any official microdata TSV) |
| `build_manifest.mjs` | Deterministic manifest/coverage builder |
| `test_extractors.mjs` | Node test suite for both extractors |
| `check-eea-overlap.mjs`, `verify-sample.mjs` | Collection-time verification utilities |

## Reproduction

```bash
# Swiss lane (raw xlsb staged outside git; never committed):
npm install xlsx   # SheetJS, used via createRequire
node extract_tas_personenwagen.mjs <TAS_Personenwagen.xlsb> --out <dir> \
  --inventory <repo>/data/inventory/consolidated_vehicle_inventory.json \
  --retrieved <ISO date>
node extract_eea_staged.mjs <repo>/docs/data-sources/sample/eea_at_2018_wltp_sample.tsv \
  --out <dir> --identity-map <repo>/docs/data-sources/identity-map/v1.json \
  --inventory <repo>/data/inventory/consolidated_vehicle_inventory.json \
  --dataset-year 2018 --source-id eea-at-2018-wltp
node test_extractors.mjs
node build_manifest.mjs --dir <dir>
```

## Rights and redaction

- CH: Swiss federal OGD publication; attribution required; the portal root returned 403 to
  automated inspection, so the exact licence text is flagged for owner confirmation — the
  corpus is `PUBLIC_ONLY`, research-only, not cleared for customer-facing display.
- EU: CC BY 4.0 (EEA), attribution required.
- No raw archives, no VINs (`chVinPrefix` deliberately excluded), no personal data, no
  LOCAL_ONLY or S024 material, no tokens.

## Peer verification (Mission B)

Status: **PENDING PEER FREEZE** — issue #311 (OpenCode AT/DE lane) had no comments or frozen
manifest as of 2026-12-07. The mandatory ≥ 50% random redundancy check follows the
deterministic protocol in #312 (SHA256 key `ROSETTA-310-v1|<peer frozen manifest sha256>|<stable
observation id>`, stratified by country/system/manufacturer, ceil(N/2) per stratum) and will be
delivered as `peer-check/{sample.json,results.jsonl,report.md}` in this directory after both
primary corpora are frozen.
