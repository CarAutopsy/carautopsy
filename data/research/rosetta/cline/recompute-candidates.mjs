#!/usr/bin/env node
/**
 * OPERATION ROSETTA — R-CL-002: recompute candidate_config_ids and
 * identity_match_status for the Cline CH/EU observation corpus against ANY
 * consolidated-inventory snapshot (e.g. R-INT-003's 1,077-configuration
 * world), WITHOUT modifying the frozen shards. Output goes to a separate
 * directory; the integration lane compares and decides.
 *
 *   node recompute-candidates.mjs --corpus <frozen observations dir> \
 *     --inventory <consolidated_vehicle_inventory.json> \
 *     --out <recomputed dir> [--identity-map <v1.json>]
 */

import fs from "node:fs";
import path from "node:path";
import { buildInventoryIndex, findCandidates, normalizeMake } from "./extract_tas_personenwagen.mjs";
import { buildInventoryIndex as buildEuList, exactConfigMatches, fuzzyCandidates, buildIdentityIndex } from "./extract_eea_staged.mjs";

function parseArgs(argv) {
  const args = {};
  for (let i = 0; i < argv.length; i++) {
    if (["--corpus", "--inventory", "--out", "--identity-map"].includes(argv[i])) args[argv[i].slice(2)] = argv[++i];
  }
  return args;
}

const args = parseArgs(process.argv.slice(2));
if (!args.corpus || !args.inventory || !args.out) {
  console.error("usage: node recompute-candidates.mjs --corpus <obs dir> --inventory <json> --out <dir> [--identity-map <json>]");
  process.exitCode = 2;
} else {
  const inventoryJson = JSON.parse(fs.readFileSync(args.inventory, "utf8"));
  const tasIndex = buildInventoryIndex(inventoryJson);
  const euList = buildEuList(inventoryJson);
  const identityByRecordId = buildIdentityIndex(
    args["identity-map"] ? JSON.parse(fs.readFileSync(args["identity-map"], "utf8")) : {},
  );

  const outDir = path.join(args.out, "observations");
  fs.mkdirSync(outDir, { recursive: true });
  const stats = { files: 0, recomputed: 0, unchanged: 0, changed: 0, by_match_status: {} };

  for (const file of fs.readdirSync(args.corpus).filter((f) => f.endsWith(".jsonl")).sort()) {
    const lines = fs.readFileSync(path.join(args.corpus, file), "utf8").split("\n").filter(Boolean);
    const outLines = [];
    for (const line of lines) {
      const obs = JSON.parse(line);
      if (obs.system === "CH_TG") {
        const make = normalizeMake(obs.identity.make ?? "");
        const candidates = make ? findCandidates(tasIndex, make, obs.identity.model ?? "") : [];
        const status = candidates.length === 1 ? "CANDIDATE" : candidates.length > 1 ? "AMBIGUOUS" : "UNMATCHED";
        if (JSON.stringify(candidates) !== JSON.stringify(obs.candidate_config_ids) || status !== obs.identity_match_status) {
          stats.changed += 1;
          obs.candidate_config_ids = candidates;
          obs.identity_match_status = status;
          obs.evidence = obs.evidence ?? {};
          obs.evidence.candidates_recomputed_note = "recomputed against a newer inventory snapshot; frozen-shard values are preserved in the frozen commit";
        } else {
          stats.unchanged += 1;
        }
      } else if (obs.system === "EU_TYPE_APPROVAL_TVV") {
        const recordId = obs.observation_id.split("_").pop();
        const pinned = identityByRecordId.get(recordId) ?? null;
        let candidates;
        let status;
        if (pinned) {
          const exact = exactConfigMatches(euList, normalizeMake(pinned.consumer_make), pinned.consumer_model);
          candidates = exact.length <= 5 ? exact : exact.slice(0, 5);
          status = exact.length === 1 ? "EXACT_EVIDENCE" : exact.length > 1 ? "AMBIGUOUS" : "UNMATCHED";
        } else {
          candidates = fuzzyCandidates(euList, obs.identity.make ?? "", obs.identity.model ?? "");
          status = candidates.length === 1 ? "CANDIDATE" : candidates.length > 1 ? "AMBIGUOUS" : "UNMATCHED";
        }
        if (JSON.stringify(candidates) !== JSON.stringify(obs.candidate_config_ids) || status !== obs.identity_match_status) {
          stats.changed += 1;
          obs.candidate_config_ids = candidates;
          obs.identity_match_status = status;
          obs.evidence = obs.evidence ?? {};
          obs.evidence.candidates_recomputed_note = "recomputed against a newer inventory snapshot; frozen-shard values are preserved in the frozen commit";
        } else {
          stats.unchanged += 1;
        }
      }
      stats.by_match_status[obs.identity_match_status] = (stats.by_match_status[obs.identity_match_status] ?? 0) + 1;
      stats.recomputed += 1;
      outLines.push(JSON.stringify(obs));
    }
    fs.writeFileSync(path.join(outDir, file), `${outLines.join("\n")}\n`);
    stats.files += 1;
  }
  fs.writeFileSync(path.join(args.out, "recompute-stats.json"), `${JSON.stringify(stats, null, 2)}\n`);
  console.log(`recomputed ${stats.recomputed} observations (${stats.changed} changed, ${stats.unchanged} unchanged) -> ${outDir}`);
}
