#!/usr/bin/env node
/**
 * OPERATION ROSETTA — R-CL-002: verdict engine for the mandatory peer
 * verification. Compares the frozen sample (sampler.mjs, R-INT-005 binding
 * contract) against an INDEPENDENT re-lookup file produced by this lane
 * (never by copying peer values) and writes results.jsonl + report.md.
 *
 * Coverage requirement (R-INT-005): results.jsonl must contain a row-level
 * disposition for EVERY sampled_ids entry AND every high-risk row
 * (status != OBSERVED, identity_match_status == AMBIGUOUS, or DE_HSN_TSN
 * without TSN), each with explicit per-source redistribution license
 * metadata taken from the peer manifest sources (no implicit defaults).
 *
 * Re-lookup JSONL format (produced by this lane's independent re-reading):
 *   {"observation_id":"…","access":"OK"|"BLOCKED",
 *    "independent_source_classification":"INDEPENDENT_SOURCE"|"SAME_SOURCE_INDEPENDENT_EXTRACTION",
 *    "observed":{"code_components":{…},"identity":{…}},"source_ref":{…},"evidence":"…"}
 *
 * Usage:
 *   node compare.mjs --sample <sample.json> --peer-dir <peer dir> \
 *     --reread <reread.jsonl> --out <dir>
 */

import fs from "node:fs";
import path from "node:path";

function parseArgs(argv) {
  const args = {};
  for (let i = 0; i < argv.length; i++) {
    if (["--sample", "--reread", "--out", "--peer-dir"].includes(argv[i])) args[argv[i].slice(2)] = argv[++i];
  }
  return args;
}

function compact(value) {
  if (value === null || value === undefined) return null;
  const text = String(value).replace(/\s+/g, " ").trim();
  return text === "" ? null : text;
}

function comparedFields(obs) {
  switch (obs.system) {
    case "CH_TG":
      return {
        code: [
          ["code_components", "swiss_type_approval_number"],
          ["code_components", "eu_type_approval_number"],
          ["code_components", "type"],
          ["code_components", "variant"],
          ["code_components", "version"],
        ],
        identity: [["identity", "make"], ["identity", "model"]],
      };
    case "AT_NATCODE":
      return {
        code: [["code_components", "national_code"], ["code_components", "natcode"]],
        identity: [["identity", "make"], ["identity", "model"]],
      };
    case "DE_HSN_TSN":
      return {
        code: [["code_components", "hsn"], ["code_components", "tsn"], ["code_components", "tsn_full_2_2"]],
        identity: [["identity", "make"], ["identity", "model"]],
      };
    case "EU_TYPE_APPROVAL_TVV":
      return {
        code: [
          ["code_components", "eu_type_approval_number"],
          ["code_components", "eu_approval_extension"],
          ["code_components", "type"],
          ["code_components", "variant"],
          ["code_components", "version"],
        ],
        identity: [["identity", "make"], ["identity", "model"]],
      };
    default:
      return { code: [], identity: [["identity", "make"], ["identity", "model"]] };
  }
}

function isHighRisk(obs) {
  if (obs.status !== "OBSERVED") return true;
  if (obs.identity_match_status === "AMBIGUOUS") return true;
  if (obs.system === "DE_HSN_TSN" && !String(obs.code_components?.tsn ?? "").trim()) return true;
  return false;
}

// Explicit redistribution license per row from the peer manifest sources[];
// unknown -> UNSPECIFIED_NO_IMPLICIT_DEFAULT (fail-closed, never guessed).
function licenseFor(obs, licenseBySource) {
  const sourceId = obs.source_ref?.source_id ?? null;
  if (sourceId && licenseBySource.has(sourceId)) return licenseBySource.get(sourceId);
  return "UNSPECIFIED_NO_IMPLICIT_DEFAULT";
}

function compareOne(entry, reread, licenseBySource) {
  const obs = entry.observation;
  const result = {
    observation_id: obs.observation_id,
    stratum: entry.stratum ?? null,
    selection: entry.selection ?? "high_risk",
    peer_system: obs.system,
    high_risk: isHighRisk(obs),
    verdict: "INSUFFICIENT_EVIDENCE",
    independent_source_classification: null,
    compared: [],
    conflicts: [],
    redistribution_license: licenseFor(obs, licenseBySource),
    peer_source_ref: obs.source_ref ?? null,
    reread_source_ref: reread?.source_ref ?? null,
    peer_code_components: obs.code_components ?? null,
    reread_code_components: reread?.observed?.code_components ?? null,
    peer_identity: obs.identity ?? null,
    reread_identity: reread?.observed?.identity ?? null,
  };
  if (!reread) {
    result.notes = "no independent re-lookup present for this observation";
    return result;
  }
  result.independent_source_classification = reread.independent_source_classification ?? null;
  if (reread.access === "BLOCKED") {
    result.verdict = "ACCESS_BLOCKED";
    result.notes = reread.evidence ?? "source inaccessible during re-lookup";
    return result;
  }
  const fields = comparedFields(obs);
  const get = (obj, section, key) => compact(obj?.[section]?.[key]);
  let anyComparison = false;
  for (const [section, key] of [...fields.code, ...fields.identity]) {
    const peerValue = get(obs, section, key);
    const ownValue = get(reread.observed, section, key);
    const compared = { section, field: key, peer: peerValue, independent: ownValue };
    if (ownValue === null) {
      compared.result = "NOT_RE_READ";
      result.compared.push(compared);
      continue;
    }
    anyComparison = true;
    compared.result = peerValue === ownValue ? "EQUAL" : "DIFFERENT";
    result.compared.push(compared);
    if (peerValue !== ownValue) result.conflicts.push(compared);
  }
  if (!anyComparison) {
    result.notes = "re-lookup present but no overlapping fields were re-read";
  } else if (result.conflicts.length > 0) {
    result.verdict = "CONFLICT";
  } else {
    result.verdict = "MATCH";
  }
  return result;
}

function main() {
  const args = parseArgs(process.argv.slice(2));
  if (!args.sample || !args.reread || !args.out) {
    console.error("usage: node compare.mjs --sample <sample.json> --reread <reread.jsonl> --out <dir> [--peer-dir <dir>]");
    process.exitCode = 2;
    return;
  }
  const sample = JSON.parse(fs.readFileSync(args.sample, "utf8"));

  // License map from the peer manifest sources[] (explicit, no defaults).
  const licenseBySource = new Map();
  if (args["peer-dir"]) {
    const peerManifest = JSON.parse(fs.readFileSync(path.join(args["peer-dir"], "manifest.json"), "utf8"));
    for (const src of peerManifest.sources ?? []) {
      if (src?.source_id && src?.rights_status) licenseBySource.set(src.source_id, src.rights_status);
    }
  }

  const rereadById = new Map();
  for (const line of fs.readFileSync(args.reread, "utf8").split("\n")) {
    if (!line.trim()) continue;
    const row = JSON.parse(line);
    rereadById.set(String(row.observation_id), row);
  }

  // Required coverage: every sampled_ids entry AND every high-risk row.
  const sampledEntries = sample.sampled_records.map((r) => ({
    observation_id: r.observation_id,
    stratum: r.stratum ?? null,
    selection: r.selection_source ?? "sampled",
    observation: r.observation,
  }));
  const results = [];
  for (const entry of sampledEntries) {
    results.push(compareOne(entry, rereadById.get(String(entry.observation_id)), licenseBySource));
  }

  const counts = { MATCH: 0, CONFLICT: 0, INSUFFICIENT_EVIDENCE: 0, ACCESS_BLOCKED: 0 };
  for (const r of results) counts[r.verdict] += 1;
  const byClassification = {};
  for (const r of results) {
    if (r.independent_source_classification) {
      byClassification[r.independent_source_classification] = (byClassification[r.independent_source_classification] ?? 0) + 1;
    }
  }

  fs.mkdirSync(args.out, { recursive: true });
  fs.writeFileSync(path.join(args.out, "results.jsonl"), `${results.map((r) => JSON.stringify(r)).join("\n")}\n`);
  const report = {
    schema_version: "rosetta-peer-report-1",
    lane: "Cline (CH/EU) verifying OpenCode AT/DE corpus",
    peer_lane_issue: 311,
    own_issue: 312,
    protocol: "issue-312 mandatory >=50% stratified random redundancy + R-INT-005 coverage contract",
    peer_frozen_commit: sample.peer_frozen_commit ?? null,
    peer_manifest_sha256: sample.peer_manifest_sha256 ?? null,
    verdict_counts: counts,
    independent_source_classification_counts: byClassification,
    sampled_total: sample.sampled_total ?? null,
    results_rows: results.length,
    license_metadata: "explicit per-row redistribution_license from peer manifest sources; UNSPECIFIED_NO_IMPLICIT_DEFAULT when a source has no recorded license",
    unresolved_conflicts: results
      .filter((r) => r.verdict === "CONFLICT")
      .map((r) => ({ observation_id: r.observation_id, conflicts: r.conflicts })),
    note:
      "A MATCH under SAME_SOURCE_INDEPENDENT_EXTRACTION does not constitute independent factual corroboration; it documents an independent re-extraction from the same pinned official source. Unchecked and failed rows remain provisional. The 50% audit does not verify the other 50%.",
  };
  fs.writeFileSync(
    path.join(args.out, "report.md"),
    `# Peer verification report (Cline -> OpenCode corpus)\n\n\`\`\`json\n${JSON.stringify(report, null, 2)}\n\`\`\`\n`,
  );
  console.log(`results rows: ${results.length}`);
  console.log(`verdicts: ${JSON.stringify(counts)}`);
  console.log(`wrote ${path.join(args.out, "results.jsonl")} and report.md`);
}

main();


