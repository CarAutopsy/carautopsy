#!/usr/bin/env node
/**
 * OPERATION ROSETTA — R-CL-001: builds manifest.json and coverage.json for
 * the Cline CH/EU primary corpus from the extraction statistics and the
 * actual shard files. Deterministic: same inputs -> same manifest content
 * (file order sorted, hashes SHA-256).
 *
 *   node build_manifest.mjs --dir <this directory>
 */

import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";

function sha256File(filePath) {
  return crypto.createHash("sha256").update(fs.readFileSync(filePath)).digest("hex");
}

function sha256Text(text) {
  return crypto.createHash("sha256").update(text, "utf8").digest("hex");
}

function parseArgs(argv) {
  const args = { _: [] };
  for (let i = 0; i < argv.length; i++) {
    if (argv[i] === "--dir") args.dir = argv[++i];
    else args._.push(argv[i]);
  }
  return args;
}

const args = parseArgs(process.argv.slice(2));
const dir = path.resolve(args.dir ?? ".");
const obsDir = path.join(dir, "observations");

const shardFiles = fs
  .readdirSync(obsDir)
  .filter((f) => f.endsWith(".jsonl"))
  .sort();
const shardEntries = shardFiles.map((f) => {
  const full = path.join(obsDir, f);
  return { path: `observations/${f}`, sha256: sha256File(full), bytes: fs.statSync(full).size };
});

const statsTas = JSON.parse(fs.readFileSync(path.join(dir, "extraction-stats.json"), "utf8"));
const statsEuFiles = fs.readdirSync(dir).filter((f) => f.startsWith("extraction-stats-eu-")).sort();
const statsEu = statsEuFiles.map((f) => JSON.parse(fs.readFileSync(path.join(dir, f), "utf8")));

const euEmitted = statsEu.reduce((sum, s) => sum + s.emitted, 0);
const euByMatch = {};
for (const s of statsEu) {
  for (const [k, v] of Object.entries(s.by_match_status)) euByMatch[k] = (euByMatch[k] ?? 0) + v;
}
const euByMake = {};
for (const s of statsEu) {
  for (const [k, v] of Object.entries(s.by_make)) euByMake[k] = (euByMake[k] ?? 0) + v;
}

const totalRows = statsTas.emitted + euEmitted;
const chExceptionMarkers = statsTas.by_status.EXCEPTION_MARKER ?? 0;
const byStatus = {
  OBSERVED: statsTas.emitted + euEmitted - chExceptionMarkers,
  EXCEPTION_MARKER: chExceptionMarkers,
};

const FROZEN_COMMIT = "645bcb1ecd073ae77b676855d680110981ae1ffc";

// R-INT-003 loader compatibility (scripts/extract_rosetta_identifiers.py):
// - manifest.lane must equal the lane name ("cline");
// - manifest.frozen_commit must be the 40-hex commit of the frozen shards;
// - manifest.files must map "observations/<name>" -> shard sha256;
// - manifest.manifest_sha256 must equal the SHA-256 of the canonical JSON
//   re-serialization of the manifest body WITHOUT the manifest_sha256 key
//   (sorted keys, compact separators) — computed below after assembly.
const manifest = {
  schema_version: "rosetta-manifest-2",
  lane: "cline",
  lane_legacy: "clinch-eu",
  issue: 312,
  parent_issue: 310,
  base_commit: "2259627079d551efee05326a72a432de99987e36",
  frozen_commit: FROZEN_COMMIT,
  frozen_corpus_note:
    "Observation shards are byte-identical to the frozen corpus commit 645bcb1ecd073ae77b676855d680110981ae1ffc; manifest v2 adds only the loader-compatibility fields (lane/frozen_commit/files/manifest_sha256).",
  sources: [
    {
      source_id: "astra-tas-personenwagen",
      system: "CH_TG",
      url: "https://opendata.astra.admin.ch/ivzod/4000-Typengenehmigungen_TAS/4300-Datensaetze/TAS_Personenwagen.xlsb",
      release: "TAS-PW-2026-12-04",
      retrieved_at: "2026-12-07",
      artifact_sha256: statsTas.artifact_sha256,
      rights_status: "OGD-CH-ATTRIBUTION-REQUIRED",
      notes:
        "Official Swiss M1 passenger-car type-approval extract (TAS, successor of TARGA). Raw file kept outside git; only bounded observation shards are committed.",
    },
    {
      source_id: "eea-at-2018-wltp",
      system: "EU_TYPE_APPROVAL_TVV",
      url: "https://www.eea.europa.eu/data-and-maps/data/co2-cars-emission-20",
      datahub_url: "https://www.eea.europa.eu/en/datahub/datahubitem-view/fa8b1229-3db6-495d-b18e-9c9b3267c02b",
      release: "EEA CO2 microdata 2018 (staged extract, harvested 2026-11-21)",
      staged_path: "docs/data-sources/sample/eea_at_2018_wltp_sample.tsv",
      rights_status: "CC-BY-4.0-EEA",
    },
    {
      source_id: "eea-at-2017-120",
      system: "EU_TYPE_APPROVAL_TVV",
      url: "https://www.eea.europa.eu/data-and-maps/data/co2-cars-emission-20",
      release: "EEA CO2 microdata 2017 (staged 120-record extract; dataset year per docs/data-sources/step2-adapter-results.md)",
      staged_path: "docs/data-sources/sample/eea_at_120.tsv",
      rights_status: "CC-BY-4.0-EEA",
    },
  ],
  retrieval_failures: [
    {
      source: "EEA datahub bulk release (fa8b1229-3db6-495d-b18e-9c9b3267c02b)",
      attempted: "2026-12-07",
      failure:
        "eea.europa.eu unreachable from the owner workstation (curl HEAD timeout, exit 28) and from the runner VM (connection failure). The bulk EU file was therefore NOT downloaded and no owner approval for a large download was sought, because access itself failed first. Committed EU observations come exclusively from repository-staged extracts.",
    },
  ],
  shards: shardEntries,
  files: Object.fromEntries(shardEntries.map((s) => [s.path, s.sha256])),
  counts: {
    total_observations: totalRows,
    by_country: { CH: statsTas.emitted, EU: euEmitted },
    by_system: { CH_TG: statsTas.emitted, EU_TYPE_APPROVAL_TVV: euEmitted },
    by_status: byStatus,
    ch_by_make: statsTas.by_make,
    ch_by_identity_match_status: statsTas.by_match_status,
    eu_by_make: euByMake,
    eu_by_identity_match_status: euByMatch,
  },
  dedup_rules: [
    "CH: one observation per chTypeApprovalNumber (verified unique across the whole Personenwagen release); language duplicates do not occur in the xlsb extract.",
    "EU: one observation per (dataset_year, member_state, EEA record ID); the 20-record eea_at_2017_sample.tsv is a subset of eea_at_120.tsv and is recorded as a duplicate staged copy, not as extra observations.",
  ],
  known_exclusions: [
    "chVinPrefix column deliberately not emitted (VIN-adjacent pattern data, not required for the identifier crosswalk).",
    "chEbFlag was empty for every row of the Personenwagen release; the EXCEPTION_MARKER status mechanism is implemented and tested but 0 rows qualified in this release.",
    "No model_year is derived from approval or registration data; EU identity model_year comes only from the pinned identity map.",
    "Emission/consumption specification fields are out of scope for identifier observations.",
  ],
};

const coverage = {
  schema_version: "rosetta-coverage-1",
  lane: "clinch-eu",
  ch: {
    system: "CH_TG",
    source_release: "TAS-PW-2026-12-04",
    denominator_rows_in_release: statsTas.source_rows,
    emitted_observations: statsTas.emitted,
    skipped_non_m1_category: statsTas.skipped_not_m1,
    skipped_empty_approval_number: statsTas.skipped_empty_number,
    distinct_type_approval_numbers: statsTas.distinct_observation_ids,
    rows_with_eu_type_approval_number: statsTas.with_eu_number,
    rows_with_leading_zero_number: statsTas.with_leading_zero_number,
    rows_with_inventory_candidates: statsTas.with_candidates,
    distinct_makes: Object.keys(statsTas.by_make).length,
    identity_match_status: statsTas.by_match_status,
    completeness_claim:
      "complete for the pinned Personenwagen release (128,608 of 128,608 rows); NOT a claim of completeness over all Swiss registrations or over vehicle types outside Personenwagen",
  },
  eu: {
    system: "EU_TYPE_APPROVAL_TVV",
    staged_inputs: statsEu.map((s, i) => ({
      source_id: i === 0 ? "eea-at-2018-wltp" : "eea-at-2017-120",
      source_rows: s.source_rows,
      emitted: s.emitted,
      artifact_sha256: s.artifact_sha256,
      duplicate_staged_copies: i === 1 ? ["docs/data-sources/sample/eea_at_2017_sample.tsv (20-row subset)"] : [],
    })),
    emitted_observations: euEmitted,
    identity_map_bound: statsEu.reduce((sum, s) => sum + s.with_identity_map_binding, 0),
    identity_match_status: euByMatch,
    bulk_release_status:
      "BLOCKED - the EEA datahub was unreachable on 2026-12-07 from both the owner workstation and the runner VM; coverage is limited to the repository-staged extracts (274 records). extract_eea_staged.mjs accepts any official EEA microdata TSV, so the bulk run is reproducible once access is restored or the owner approves an alternative lawful mirror.",
    completeness_claim:
      "NOT complete: only staged extracts; the full EEA release remains uncollected due to the recorded access failure",
  },
  crosswalk: {
    note:
      "The Swiss register records the EU type-approval number (with extension validity range) for 126,696 of 128,608 Swiss approvals; these crosswalk pairs are carried inside the CH_TG observations as code components.",
    pairs_available: statsTas.with_eu_number,
  },
  peer_check_status:
    "PENDING - OpenCode lane (#311) had no frozen manifest on 2026-12-07 (issue had zero comments); the mandatory 50% random redundancy check will be executed after both primary manifests are frozen, using the deterministic sampling protocol from issue #312.",
};

// Canonical manifest sha256 — must match scripts/extract_rosetta_identifiers.py
// canonical_manifest_sha256(): JSON body with sorted keys, compact separators,
// ensure_ascii=False, manifest_sha256 key excluded.
function canonicalize(value) {
  if (value === null || typeof value !== "object") return JSON.stringify(value);
  if (Array.isArray(value)) return `[${value.map(canonicalize).join(",")}]`;
  const keys = Object.keys(value).sort();
  return `{${keys.map((k) => `${JSON.stringify(k)}:${canonicalize(value[k])}`).join(",")}}`;
}
const manifestBody = { ...manifest };
delete manifestBody.manifest_sha256;
manifest.manifest_sha256 = sha256Text(canonicalize(manifestBody));

fs.writeFileSync(path.join(dir, "manifest.json"), `${JSON.stringify(manifest, null, 2)}\n`);
fs.writeFileSync(path.join(dir, "coverage.json"), `${JSON.stringify(coverage, null, 2)}\n`);
console.log(
  `manifest: ${totalRows} observations, ${shardEntries.length} shards; manifest.json + coverage.json written`,
);
console.log(`manifest_sha256 (canonical): ${manifest.manifest_sha256}`);


