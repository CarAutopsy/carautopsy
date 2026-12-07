# peer-check — mandatory ≥ 50 % peer verification tooling (issue #312 protocol)

Status: **READY, EXECUTION BLOCKED ON PEER FREEZE** — OpenCode's AT/DE corpus (issue #311)
had no frozen manifest as of 2026-12-08. The moment it freezes:

1. **Sample (deterministic, frozen before re-lookup):**

   ```bash
   node sampler.mjs --peer-dir <OpenCode checkout>/data/research/rosetta/opencode \
     --out .
   ```

   - Reads the peer `manifest.json`, verifies every listed shard's sha256,
   - dedups to unique evidence-backed identifier assertions + claimed identity
     (duplicate market/source copies collapse; rules embedded in the output),
   - stratifies by `country/system/manufacturer`,
   - selects ceil(N/2) per stratum by ascending
     `SHA256('ROSETTA-310-v1|' + peerManifestSha256 + '|' + observation_id)`,
     ties by observation id — singletons covered,
   - writes `sample.json` (peer manifest sha256, shard hashes, strata table,
     per-item sort keys). The sample is frozen at this point.

2. **Independent re-lookup (this lane, never the peer's values):** for each sampled
   observation, re-read the official source named in the peer's `source_ref` and record
   observed values in a JSONL "re-read" file:

   ```
   {"observation_id":"…","access":"OK","independent_source_classification":"SAME_SOURCE_INDEPENDENT_EXTRACTION",
    "observed":{"code_components":{…},"identity":{…}},"source_ref":{…},"evidence":"…"}
   ```

   Where only one registry exists (AT Natcode, DE HSN/TSN), the re-read is labelled
   `SAME_SOURCE_INDEPENDENT_EXTRACTION` — an independent extraction from the same pinned
   source, **not** independent factual corroboration.

3. **Verdicts:**

   ```bash
   node compare.mjs --sample sample.json --reread reread.jsonl --out .
   ```

   Emits `results.jsonl` (per-observation field-level comparison) and `report.md`
   (MATCH / CONFLICT / INSUFFICIENT_EVIDENCE / ACCESS_BLOCKED counts, independent-source
   classification, unresolved conflicts). All high-risk ambiguities and exceptional markers
   are additionally reviewed on top of the random sample; they never substitute for it.
   Unchecked and failed rows remain provisional; the 50 % audit does not verify the other 50 %.

`selftest/` contains a dry run of the sampler against this lane's own frozen corpus
(`645bcb1…`) purely as tooling evidence — it is NOT a peer verification.
