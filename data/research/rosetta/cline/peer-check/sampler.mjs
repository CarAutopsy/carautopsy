#!/usr/bin/env node
/**
 * OPERATION ROSETTA — R-CL-002: deterministic stratified sampler for the
 * mandatory >=50% peer verification (issue #312 protocol), prepared for the
 * OpenCode AT/DE corpus (issue #311) and executable the moment OpenCode
 * freezes its manifest.
 *
 * Protocol (verbatim from issue #312):
 *   - sampling unit: unique evidence-backed identifier assertion + claimed
 *     vehicle identity (duplicate market/source copies collapse);
 *   - strata: country/system and manufacturer;
 *   - selection: sort by SHA256('ROSETTA-310-v1|' + peer frozen manifest
 *     sha256 + '|' + stable observation ID) ascending, ties by observation
 *     ID; take ceil(N/2) per stratum; every stratum incl. singletons is
 *     covered; freeze the sample before re-lookup.
 *
 * Usage:
 *   node sampler.mjs --peer-dir <dir with OpenCode manifest.json + observations> \
 *     --out <dir for peer-check artifacts>
 */

import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";

function sha256(data) {
  return crypto.createHash("sha256").update(data).digest("hex");
}

function parseArgs(argv) {
  const args = {};
  for (let i = 0; i < argv.length; i++) {
    if (["--peer-dir", "--out"].includes(argv[i])) args[argv[i].slice(2)] = argv[++i];
  }
  return args;
}

// Canonical code key per system; components are strings, leading zeros
// preserved, null components rendered as '-'. System names follow #310.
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
  // Evidence-backed identifier assertions only; NOT_FOUND / UNKNOWN rows
  // without evidence are counted in the denominator breakdown but are not
  // sampling units.
  return ["OBSERVED", "EXCEPTION_MARKER", "EXPLICITLY_NOT_ASSIGNED"].includes(obs.status);
}

function makeStratum(obs) {
  return `${obs.country ?? "?"}/${obs.system ?? "?"}/${obs.identity?.make ?? "UNKNOWN"}`;
}

function main() {
  const args = parseArgs(process.argv.slice(2));
  if (!args["peer-dir"] || !args.out) {
    console.error("usage: node sampler.mjs --peer-dir <dir> --out <dir>");
    process.exitCode = 2;
    return;
  }
  const peerManifestPath = path.join(args["peer-dir"], "manifest.json");
  const peerManifestBytes = fs.readFileSync(peerManifestPath);
  const peerManifestSha = sha256(peerManifestBytes);
  const peerManifest = JSON.parse(peerManifestBytes);

  // Load every observation file the peer manifest lists (fallback: all .jsonl).
  const peerObsDir = path.join(args["peer-dir"], "observations");
  const shardFiles = Array.isArray(peerManifest.shards)
    ? peerManifest.shards.map((s) => (typeof s === "string" ? s : s.path))
    : fs.readdirSync(peerObsDir).filter((f) => f.endsWith(".jsonl")).map((f) => `observations/${f}`);
  const loaded = [];
  const shardHashCheck = [];
  for (const rel of shardFiles) {
    const full = path.join(args["peer-dir"], rel);
    const bytes = fs.readFileSync(full);
    shardHashCheck.push({ path: rel, sha256: sha256(bytes), bytes: bytes.length });
    for (const line of bytes.toString("utf8").split("\n")) {
      if (!line.trim()) continue;
      loaded.push(JSON.parse(line));
    }
  }

  // Dedup: unique evidence-backed identifier assertion + claimed identity.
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

  // Stratify by country/system/manufacturer; ceil(N/2) per stratum.
  const strata = new Map();
  for (const obs of eligible) {
    const s = makeStratum(obs);
    if (!strata.has(s)) strata.set(s, []);
    strata.get(s).push(obs);
  }

  const sample = [];
  const strataTable = [];
  for (const [name, members] of [...strata.entries()].sort((a, b) => a[0].localeCompare(b[0]))) {
    const ranked = members
      .map((obs) => ({ obs, sortKey: sha256(`ROSETTA-310-v1|${peerManifestSha}|${obs.observation_id}`) }))
      .sort((a, b) => a.sortKey.localeCompare(b.sortKey) || String(a.obs.observation_id).localeCompare(String(b.obs.observation_id)));
    const chosen = ranked.slice(0, Math.ceil(members.length / 2));
    for (const item of chosen) {
      sample.push({ stratum: name, sort_key: item.sortKey, observation: item.obs, peer_source_ref: item.obs.source_ref ?? null });
    }
    strataTable.push({ stratum: name, population: members.length, sampled: chosen.length });
  }

  sample.sort((a, b) => a.sort_key.localeCompare(b.sort_key));

  const result = {
    schema_version: "rosetta-peer-sample-1",
    protocol: "issue-312 deterministic stratified sampling, key ROSETTA-310-v1",
    peer_lane: "OpenCode AT/DE (issue #311)",
    peer_manifest_sha256: peerManifestSha,
    peer_manifest_summary: { total_observations: peerManifest.counts?.total_observations ?? null, shards_listed: shardFiles.length },
    peer_shard_hashes: shardHashCheck,
    peer_status_counts: statusCounts,
    eligible_unique_assertions: eligible.length,
    strata: strataTable,
    strata_count: strataTable.length,
    sampled_total: sample.length,
    coverage_ratio: eligible.length > 0 ? `${((sample.length / eligible.length) * 100).toFixed(1)}%` : "n/a",
    dedup_rules: [
      "duplicate market/source copies collapse by (system canonical code key) + (claimed identity make|model|variant|generation|model_year)",
      "ties in the hash sort order resolve by ascending observation_id",
      "statuses NOT_FOUND / UNKNOWN / CONFLICT are counted in the denominator breakdown but are not sampling units",
    ],
    sampled: sample,
  };

  fs.mkdirSync(args.out, { recursive: true });
  fs.writeFileSync(path.join(args.out, "sample.json"), `${JSON.stringify(result, null, 2)}\n`);
  console.log(`peer unique eligible assertions: ${eligible.length}`);
  console.log(`strata: ${strataTable.length}, sampled: ${sample.length} (${result.coverage_ratio})`);
  console.log(`peer manifest sha256: ${peerManifestSha}`);
  console.log(`wrote ${path.join(args.out, "sample.json")} — sample FROZEN before re-lookup`);
}

main();

