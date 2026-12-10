#!/usr/bin/env node
/** Builds manifest.json + coverage.json for the cline-at-de lane.
 *  R-INT-005 loader contract: lane name, frozen_commit (set AFTER the
 *  corpus commit via --frozen-commit), files map, canonical manifest_sha256. */
import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";

const dir = path.resolve(process.argv[2] ?? ".");
const frozenCommit = process.argv.includes("--frozen-commit") ? process.argv[process.argv.indexOf("--frozen-commit") + 1] : null;
const sha256File = (p) => crypto.createHash("sha256").update(fs.readFileSync(p)).digest("hex");
const sha256Text = (t) => crypto.createHash("sha256").update(t, "utf8").digest("hex");
function canonicalize(v) {
  if (v === null || typeof v !== "object") return JSON.stringify(v);
  if (Array.isArray(v)) return "[" + v.map(canonicalize).join(",") + "]";
  const keys = Object.keys(v).sort();
  return "{" + keys.map((k) => JSON.stringify(k) + ":" + canonicalize(v[k])).join(",") + "}";
}

const stats = JSON.parse(fs.readFileSync(path.join(dir, "extraction-stats.json"), "utf8"));
const shardFiles = fs.readdirSync(path.join(dir, "observations")).filter((f) => f.endsWith(".jsonl")).sort();
const shards = shardFiles.map((f) => ({ path: "observations/" + f, sha256: sha256File(path.join(dir, "observations", f)), bytes: fs.statSync(path.join(dir, "observations", f)).size }));

const manifest = {
  schema_version: "rosetta-manifest-2",
  lane: "cline-at-de",
  issue: 311,
  parent_issue: 310,
  base_commit: "2259627079d551efee05326a72a432de99987e36",
  sources: [
    { source_id: "kba-fz-hersteller-handelsnamen-pkw-bestand", country: "DE", system: "DE_HSN_TSN", url: "https://www.govdata.de/web/guest/daten/-/details/fz-hersteller-handelsnamen-pkw", mobilithek_url: "https://mobilithek.info//offers/923564609877446656", csv_url: "https://das-kba-statistikportal.hub.arcgis.com/api/download/v1/items/d277ec18ff1e442597c9411d7c1aaeaa/csv%3Flayers=0", release: "KBA-FZ-HHN-PKW-2026-01-26", retrieved_at: "2026-12-08", artifact_sha256: stats.artifact_sha256, artifact_bytes: 65366675, rights_status: "DL_DE_BY_2_0", hsn_available: false },
    { source_id: "bmimi-nationaler-code-information", country: "AT", system: "AT_NATCODE", url: "https://www.bmimi.gv.at/themen/verkehr/strasse/fahrzeuge/fahrzeugtechnik/natcode.html", release: "information page, retrieved 2026-12-08", rights_status: "NO_DATASET_PUBLISHED" }
  ],
  retrieval_failures: [
    { source: "AT Nationaler Code bulk register (Genehmigungsdatenbank / Eurotax assignment)", attempted: "2026-12-08", failure: "No lawful bulk source exists: BMIMI publishes an information page without downloads; the code assignment is delegated to EUROTAX (EUROTAX_RESTRICTED per PR #313); data.gv.at automated search produced no Natcode dataset. Zero AT_NATCODE observations; explicit shortfall recorded instead of fabricated codes." }
  ],
  shards: shards,
  files: Object.fromEntries(shards.map((s) => [s.path, s.sha256])),
  counts: {
    total_observations: stats.emitted,
    by_country: { DE: stats.emitted, AT: 0 },
    by_system: { DE_HSN_TSN: stats.emitted, AT_NATCODE: 0 },
    by_status: { OBSERVED: stats.emitted },
    de_by_make: stats.by_make,
    de_by_identity_match_status: stats.by_match_status
  },
  dedup_rules: ["one observation per unique (Hersteller, Handelsname, Typschluessel) triple; per-period and per-Bundesland rows aggregate into evidence"],
  known_exclusions: [
    "HSN not published in the KBA release - every observation is a TSN-only partial pair and never a join key per issue #310",
    "Berichtszeitpunkt is a stock-reference date, never a model year",
    "stock counts are registration statistics, not homologation records",
    "AT: explicit shortfall - zero observations (no lawful bulk source)"
  ]
};
if (frozenCommit) {
  if (!/^[0-9a-f]{40}$/.test(frozenCommit)) throw new Error("frozen commit must be 40-hex");
  manifest.frozen_commit = frozenCommit;
}
const body = Object.assign({}, manifest);
delete body.manifest_sha256;
manifest.manifest_sha256 = sha256Text(canonicalize(body));

const coverage = {
  schema_version: "rosetta-coverage-1",
  lane: "cline-at-de",
  de: {
    system: "DE_HSN_TSN",
    source_release: "KBA-FZ-HHN-PKW-2026-01-26",
    denominator_rows_in_release: stats.source_rows,
    rows_without_tsn: stats.skipped_no_tsn,
    distinct_triples_emitted: stats.emitted,
    distinct_hersteller: Object.keys(stats.by_make).length,
    identity_match_status: stats.by_match_status,
    hsn_available: false,
    completeness_claim: "complete for the pinned KBA release (all 1,047,991 rows aggregated; every TSN-bearing triple emitted); NOT a homologation register - stock statistics only"
  },
  at: {
    system: "AT_NATCODE",
    explicit_shortfall: true,
    observations_collected: 0,
    reason: "no lawful bulk source (BMIMI info page only; Eurotax-held assignment; EUROTAX_RESTRICTED per PR #313; data.gv.at lists no Natcode dataset)"
  },
  peer_check_status: "PENDING - Qwen and DeepSeek will independently cross-reference >=50% of this corpus per the owner directive; sampler tooling from research/rosetta-cline-ch-eu peer-check/ is lane-agnostic and ready"
};

fs.writeFileSync(path.join(dir, "manifest.json"), JSON.stringify(manifest, null, 2) + "\n");
fs.writeFileSync(path.join(dir, "coverage.json"), JSON.stringify(coverage, null, 2) + "\n");
console.log("manifest written; observations=" + stats.emitted + "; shards=" + shards.length + (frozenCommit ? "; frozen_commit=" + frozenCommit : "; frozen_commit NOT set (corpus commit first)"));