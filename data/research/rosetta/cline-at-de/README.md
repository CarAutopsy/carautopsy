# OPERATION ROSETTA — Cline AT/DE lane (R-CL-003)

Owner GO 2026-12-08: OpenCode removed from active ROSETTA assignments; Cline authorized to
take over the outstanding AT/DE collection under issue #311. This lane delivered no OpenCode
work (no branch, no PR, no comments existed) — nothing was discarded.

Branch: research/rosetta-cline-at-de (base 2259627079d551efee05326a72a432de99987e36,
verified PUBLIC_ONLY). Exclusive directory: data/research/rosetta/cline-at-de/.

## DE — KBA "FZ Hersteller Handelsnamen Pkw" (system DE_HSN_TSN)

- Official KBA bulk release via GovData/Mobilithek (offer 923564609877446656, ArcGIS item
  d277ec18ff1e442597c9411d7c1aaeaa), licence DL-DE/BY-2.0 (dct:license on every distribution
  in the official TTL; allowlisted in the R-INT-005 loader).
- **18,422 observations** — every unique (Hersteller, Handelsname, Typschluessel) triple from
  all 1,047,991 CSV rows across four Berichtszeitpunkte (2023/2024/2025/2026-01-01), 98
  manufacturers of origin, per-Bundesland and per-period stock aggregation in evidence.
- **TSN without HSN**: the KBA release publishes no HSN. Every observation is a partial pair
  and is flagged `partial_pair: true` — never a join key per issue #310.
- Stock statistics, not homologation records; Berichtszeitpunkt is never a model year.
- Rights: DL_DE_BY_2_0 — customer-facing use CLEARED with attribution (loader allowlisted).

## AT — Nationaler Code (system AT_NATCODE) — EXPLICIT SHORTFALL

Zero observations. The BMIMI page describes the Nationaler Code (6-digit codes assigned by
EUROTAX on behalf of the ministry) but publishes **no download**; the assignment is
EUROTAX-held (PR #313 records AT Natcode evidence as EUROTAX_RESTRICTED); data.gv.at lists
no Natcode dataset. Fabricating codes is prohibited, so the shortfall is recorded explicitly
in sources.json retrieval_failures and coverage.json.

## Files

| File | Purpose |
|---|---|
| sources.json | Source inventory with rights, releases, sizes, retrieval failures |
| observations/de-001..007.jsonl | 18,422 DE observations (shards <= 10,000 rows / 5 MiB) |
| manifest.json | R-INT-005 loader contract (lane cline-at-de, frozen_commit, files map, canonical manifest_sha256) |
| coverage.json | Denominators, completeness claims, AT shortfall, peer-check status |
| extract_kba_hhn.mjs | Reproducible extractor (Node + SheetJS) |
| build_manifest.mjs | Deterministic manifest builder |
| intake.json | Issue-#310 intake object + loader coordination note |

## Reproduction

```bash
# stage the official CSV outside git:
curl -L -o TAS_kba.csv "https://das-kba-statistikportal.hub.arcgis.com/api/download/v1/items/d277ec18ff1e442597c9411d7c1aaeaa/csv%3Flayers=0"
npm install xlsx
node extract_kba_hhn.mjs TAS_kba.csv --out . --inventory <repo>/data/inventory/consolidated_vehicle_inventory.json --retrieved <ISO>
node build_manifest.mjs .            # corpus commit first
node build_manifest.mjs . --frozen-commit <sha>   # after corpus commit
```

## Peer verification

Qwen and DeepSeek will independently cross-reference >=50% of this corpus (owner directive).
The lane-agnostic sampler in `research/rosetta-cline-ch-eu` `peer-check/sampler.mjs` works
against this directory the moment its manifest freezes. **Gemini coordination required**:
`OPPOSITE_PEER_LANE` in scripts/extract_rosetta_identifiers.py must gain the new lane name
`cline-at-de` (auditor: qwen/deepseek); `DL_DE_BY_2_0` is already in
`PUBLIC_EXPORT_RIGHTS_ALLOWLIST`, so no other loader change is needed.

## Related lanes

- `research/rosetta-cline-ch-eu` (issue #312, PR #314, frozen 645bcb1): CH/EU corpus,
  preserved unchanged.
- `audit/rosetta-public-only` (PR #313, R-INT-005): integration loader + contract this lane
  implements.