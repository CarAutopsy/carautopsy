#!/usr/bin/env node
/**
 * OPERATION ROSETTA â€” R-CL-002: deterministic stratified sampler for the
 * mandatory >=50% peer verification, implementing BOTH the issue-#312
 * protocol AND the R-INT-005 binding contract enforced by
 * scripts/extract_rosetta_identifiers.py (PR #313).
 *
 * sample.json binding fields:
 *   auditor_lane         â€” this lane ("cline"), strictly opposite of peer_lane
 *   peer_lane            â€” the audited lane ("opencode")
 *   peer_frozen_commit   â€” 40-hex frozen commit from the peer manifest
 *   peer_manifest_sha256 â€” SHA-256 of the CANONICAL manifest JSON (sorted
 *                          keys, compact separators, manifest_sha256 key
 *                          excluded) = canonical_manifest_sha256()
 *   sampled_ids          â€” observation ids; must contain ceil(N/2) ids and be
 *                          a SUPERSET of the loader's deterministic
 *                          stratum-half over the peer rows (country/system/
 *                          top-level make), ranked by
 *                          SHA256("ROSETTA-310-v1|" + manifest_sha256 + "|" +
 *                          observation_id), ties by observation_id.
 *
 * Superset guarantee: sampled_ids is the UNION of
 *   (a) the loader-compatible coarse selection (all eligible rows in ONE
 *       stratum â€” the loader reads top-level `make`, which the frozen Cline
 *       shards do not carry, so its stratum is the full row set), and
 *   (b) this lane's finer per-manufacturer stratified halves.
 *
 * Usage:
 *   node sampler.mjs --peer-dir <dir with manifest.json + observations/> \
 *     --out <dir> [--audited-lane opencode]
 */

import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";

const SEED_PREFIX = "ROSETTA-310-v1";

function sha256(data) {
  return crypto.createHash("sha256").update(data).digest("hex");
}

function parseArgs(argv) {
  const args = { auditedLane: "opencode" };
  for (let i = 0; i < argv.length; i++) {
    if (["--peer-dir", "--out", "--audited-lane"].includes(argv[i])) args[argv[i].slice(2)] = argv[++i];
  }
  return args;
}

// Canonical JSON re-serialization â€” must match Python
// json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
// over the manifest dict with the manifest_sha256 key excluded.
function canonicalize(value) {
  if (value === null || typeof value !== "object") return JSON.stringify(value);
  if (Array.isArray(value)) return `[${value.map(canonicalize).join(",")}]`;
  const keys = Object.keys(value).sort();
  return `{${keys.map((k) => `${JSON.stringify(k)}:${canonicalize(value[k])}`).join(",")}}`;
}

function canonicalManifestSha256(manifest) {
  const body = { ...manifest };
  delete body.manifest_sha256;
  return sha256(canonicalize(body));
}

// Canonical code key per system; strings preserved, leading zeros kept.
function codeKey(obs) {
  const c = obs.code_components ?? {};
  const pick = (...names) => {
    for (const n of names) {
      const v = c[n];
      if (v !== null && v !== undefined && String(v) !== "") return String(v);
    }
    return "-";
  };
  switch (obs.system) {
    case "CH_TG":
      return `CH_TG|${pick("swiss_type_approval_number")}`;
    case "AT_NATCODE":
      return `AT_NATCODE|${pick("national_code", "natcode")}`;
    case "DE_HSN_TSN":
      return `DE_HSN_TSN|${pick("hsn")}|${pick("tsn")}|${pick("tsn_full_2_2")}`;
    case "EU_TYPE_APPROVAL_TVV":
      return `EU_TVV|${pick("eu_type_approval_number")}|${pick("eu_approval_extension")}|${pick("type")}|${pick("variant")}|${pick("version")}`;
    default:
      return `${obs.system}|${JSON.stringify(c)}`;
  }
}

function identityKey(obs) {
  const id = obs.identity ?? {};
  return [id.make ?? "-", id.model ?? "-", id.variant ?? "-", id.generation ?? "-", id.model_year ?? "-"].join("|");
}

function dedupKey(obs) {
  return `${codeKey(obs)}||${identityKey(obs)}`;
}

function isEligible(obs) {
  return ["OBSERVED", "EXCEPTION_MARKER", "EXPLICITLY_NOT_ASSIGNED"].includes(obs.status);
}

// Mirrors scripts/extract_rosetta_identifiers.py is_high_risk_obs().
function isHighRisk(obs) {
  if (obs.status !== "OBSERVED") return true;
  if (obs.identity_match_status === "AMBIGUOUS") return true;
  if (obs.system === "DE_HSN_TSN" && !String(obs.code_components?.tsn ?? "").trim()) return true;
  return false;
}

function hashRank(manifestSha, observationId) {
  return sha256(`${SEED_PREFIX}|${manifestSha}|${observationId}`);
}

function halfByRank(rows, manifestSha) {
  const ranked = rows
    .map((obs) => ({ obs, key: hashRank(manifestSha, obs.observation_id) }))
    .sort((a, b) => (a.key < b.key ? -1 : a.key > b.key ? 1 : 0) || (String(a.obs.observation_id) < String(b.obs.observation_id) ? -1 : 1));
  return { ids: ranked.slice(0, Math.ceil(rows.length / 2)).map((r) => r.obs.observation_id) };
}

function main() {
  const args = parseArgs(process.argv.slice(2));
  if (!args["peer-dir"] || !args.out) {
    console.error("usage: node sampler.mjs --peer-dir <dir> --out <dir> [--audited-lane opencode]");
    process.exitCode = 2;
    return;
  }
  const manifestPath = path.join(args["peer-dir"], "manifest.json");
  const manifestBytes = fs.readFileSync(manifestPath);
  const peerManifest = JSON.parse(manifestBytes);
  const peerManifestSha = canonicalManifestSha256(peerManifest);
  const peerFrozenCommit = String(peerManifest.frozen_commit ?? "");
  if (!/^[0-9a-f]{40}$/.test(peerFrozenCommit)) {
    console.error(`peer manifest frozen_commit missing or not 40-hex: ${peerFrozenCommit}`);
    process.exitCode = 1;
    return;
  }

  // Load and hash-verify every observation shard the peer manifest lists.
  const filesMap = peerManifest.files ?? null;
  const peerObsDir = path.join(args["peer-dir"], "observations");
  const shardFiles = filesMap
    ? Object.keys(filesMap).sort()
    : fs.readdirSync(peerObsDir).filter((f) => f.endsWith(".jsonl")).sort().map((f) => `observations/${f}`);
  const loaded = [];
  const shardHashCheck = [];
  let hashMismatches = 0;
  for (const rel of shardFiles) {
    const full = path.join(args["peer-dir"], rel);
    const bytes = fs.readFileSync(full);
    const sha = sha256(bytes);
    if (filesMap && filesMap[rel] && filesMap[rel] !== sha) hashMismatches += 1;
    shardHashCheck.push({ path: rel, sha256: sha, bytes: bytes.length });
    for (const line of bytes.toString("utf8").split("\n")) {
      if (!line.trim()) continue;
      loaded.push(JSON.parse(line));
    }
  }

  // Dedup to unique evidence-backed identifier assertions + claimed identity.
  const byDedup = new Map();
  const statusCounts = {};
  for (const obs of loaded) {
    statusCounts[obs.status] = (statusCounts[obs.status] ?? 0) + 1;
    if (!isEligible(obs)) continue;
    const key = dedupKey(obs);
    const existing = byDedup.get(key);
    if (!existing || String(obs.observation_id) < String(existing.observation_id)) {
      byDedup.set(key, obs);
    }
  }
  const eligible = [...byDedup.values()];
  const eligibleById = new Map(eligible.map((o) => [String(o.observation_id), o]));
  const loadedById = new Map(loaded.map((o) => [String(o.observation_id), o]));

  // (a) loader-compatible coarse half: computed over ALL raw loaded rows
  //     WITHOUT dedup and WITHOUT eligibility filtering â€” exactly what
  //     scripts/extract_rosetta_identifiers.py compute_stratified_sample_ids()
  //     receives and returns (top-level make absent in the frozen shards, so
  //     the loader's single stratum is the full row set).
  const coarse = halfByRank(loaded, peerManifestSha);

  // (b) finer stratified halves by (country/system/identity.make).
  const strata = new Map();
  for (const obs of eligible) {
    const s = `${obs.country ?? "?"}/${obs.system ?? "?"}/${obs.identity?.make ?? "UNKNOWN"}`;
    if (!strata.has(s)) strata.set(s, []);
    strata.get(s).push(obs);
  }
  const strataTable = [];
  const fineIds = [];
  for (const [name, members] of [...strata.entries()].sort((a, b) => a[0].localeCompare(b[0]))) {
    const { ids } = halfByRank(members, peerManifestSha);
    for (const id of ids) fineIds.push(id);
    strataTable.push({ stratum: name, population: members.length, sampled: ids.length });
  }

  // Superset union, deduplicated, deterministic order.
  const sampledIds = [...new Set([...coarse.ids, ...fineIds])].sort(
    (a, b) => { const ha = hashRank(peerManifestSha, a); const hb = hashRank(peerManifestSha, b); return ha < hb ? -1 : ha > hb ? 1 : a < b ? -1 : 1; },
  );

  const highRiskIds = eligible.filter(isHighRisk).map((o) => String(o.observation_id));
  const highRiskNotSampled = highRiskIds.filter((id) => !sampledIds.includes(id));

  const result = {
    schema_version: "rosetta-peer-sample-2",
    protocol: "issue-312 deterministic stratified sampling + R-INT-005 binding contract (key ROSETTA-310-v1)",
    auditor_lane: "cline",
    peer_lane: args.auditedLane,
    peer_frozen_commit: peerFrozenCommit,
    peer_manifest_sha256: peerManifestSha,
    peer_manifest_canonicalization:
      "SHA-256 over canonical JSON (sorted keys, compact separators, manifest_sha256 key excluded) - matches scripts/extract_rosetta_identifiers.py canonical_manifest_sha256()",
    peer_manifest_summary: {
      total_observations: peerManifest.counts?.total_observations ?? null,
      shards_listed: shardFiles.length,
      shard_hash_mismatches: hashMismatches,
    },
    peer_shard_hashes: shardHashCheck,
    peer_status_counts: statusCounts,
    eligible_unique_assertions: eligible.length,
    strata: strataTable,
    strata_count: strataTable.length,
    sampled_total: sampledIds.length,
    coverage_ratio: eligible.length > 0 ? `${((sampledIds.length / eligible.length) * 100).toFixed(1)}%` : "n/a",
    superset_guarantee:
      "sampled_ids includes the loader's own coarse deterministic stratum-half (all rows, top-level make unspecified) plus this lane's finer per-manufacturer stratified halves",
    coarse_half_size: coarse.ids.length,
    coarse_half_basis: "all raw loaded rows (no dedup, no eligibility filter) - mirrors the loader's compute_stratified_sample_ids(rows) input",
    fine_half_size: fineIds.length,
    high_risk_rule: "status != OBSERVED, identity_match_status == AMBIGUOUS, or DE_HSN_TSN without TSN",
    high_risk_total: highRiskIds.length,
    high_risk_also_in_sample: highRiskIds.length - highRiskNotSampled.length,
    high_risk_ids: highRiskIds,
    dedup_rules: [
      "duplicate market/source copies collapse by (system canonical code key) + (claimed identity make|model|variant|generation|model_year)",
      "ties in the hash sort order resolve by ascending observation_id",
      "statuses NOT_FOUND / UNKNOWN / CONFLICT are counted in the denominator breakdown but are not sampling units",
    ],
    sampled_ids: sampledIds,
    sampled_records: sampledIds.map((id) => {
      const obs = eligibleById.get(id) ?? loadedById.get(id);
      return {
        observation_id: id,
        rank_hash: hashRank(peerManifestSha, id),
        selection_source: coarse.ids.includes(id) ? "coarse" : "fine",
        high_risk: isHighRisk(obs),
        observation: obs,
      };
    }),
  };

  fs.mkdirSync(args.out, { recursive: true });
  fs.writeFileSync(path.join(args.out, "sample.json"), `${JSON.stringify(result, null, 2)}\n`);
  console.log(`peer unique eligible assertions: ${eligible.length}`);
  console.log(`coarse half: ${coarse.ids.length} | fine picks: ${fineIds.length} | union sampled: ${sampledIds.length} (${result.coverage_ratio})`);
  console.log(`high-risk rows: ${highRiskIds.length}`);
  console.log(`peer frozen commit: ${peerFrozenCommit}`);
  console.log(`peer manifest canonical sha256: ${peerManifestSha}`);
  console.log(`wrote ${path.join(args.out, "sample.json")} - sample FROZEN before re-lookup`);
}

main();


