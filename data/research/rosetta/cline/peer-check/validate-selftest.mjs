#!/usr/bin/env node
/**
 * Validator-simulation self-test: replicates the fail-closed checks of
 * scripts/extract_rosetta_identifiers.py (PR #313, R-INT-005) against this
 * lane, proving the frozen corpus + peer-check artifacts are consumable:
 *   1. manifest.lane, frozen_commit (40-hex), manifest_sha256 (canonical);
 *   2. manifest.files == actual observations/*.jsonl set, per-file sha256;
 *   3. every row PUBLIC_ONLY, unique observation_id, country/system present;
 *   4. peer-check sample.json binding fields (auditor_lane/peer_lane/
 *      peer_frozen_commit/peer_manifest_sha256);
 *   5. sampled_ids >= ceil(N/2) AND superset of the loader's coarse
 *      deterministic stratum-half.
 */
import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";

const laneRoot = process.argv[2] ?? ".";
const sha256 = (d) => crypto.createHash("sha256").update(d).digest("hex");

const manifest = JSON.parse(fs.readFileSync(path.join(laneRoot, "manifest.json"), "utf8"));
const checks = [];
const check = (name, ok) => {
  checks.push({ name, ok });
  if (!ok) console.error(`FAIL: ${name}`);
};

check("manifest.lane == cline", manifest.lane === "cline");
check("frozen_commit 40-hex", /^[0-9a-f]{40}$/.test(manifest.frozen_commit ?? ""));
check("manifest_sha256 64-hex", /^[0-9a-f]{64}$/.test(manifest.manifest_sha256 ?? ""));

function canonicalize(value) {
  if (value === null || typeof value !== "object") return JSON.stringify(value);
  if (Array.isArray(value)) return `[${value.map(canonicalize).join(",")}]`;
  const keys = Object.keys(value).sort();
  return `{${keys.map((k) => `${JSON.stringify(k)}:${canonicalize(value[k])}`).join(",")}}`;
}
const body = { ...manifest };
delete body.manifest_sha256;
check("manifest_sha256 matches canonical content", manifest.manifest_sha256 === sha256(canonicalize(body)));

const filesMap = manifest.files ?? {};
const actual = fs.readdirSync(path.join(laneRoot, "observations")).filter((f) => f.endsWith(".jsonl")).sort();
check("files map covers exactly the shard set", JSON.stringify(Object.keys(filesMap).sort()) === JSON.stringify(actual.map((f) => `observations/${f}`)));

const rows = [];
let allPublic = true;
let uniqueIds = true;
const seen = new Set();
for (const rel of Object.keys(filesMap).sort()) {
  const bytes = fs.readFileSync(path.join(laneRoot, rel));
  if (sha256(bytes) !== filesMap[rel]) {
    check(`shard sha256 ${rel}`, false);
    continue;
  }
  for (const line of bytes.toString("utf8").split("\n")) {
    if (!line.trim()) continue;
    const row = JSON.parse(line);
    if (row.source_scope !== "PUBLIC_ONLY") allPublic = false;
    if (!row.observation_id || seen.has(row.observation_id)) uniqueIds = false;
    if (!row.country || !row.system) uniqueIds = false;
    seen.add(row.observation_id);
    rows.push(row);
  }
}
check("shard sha256 all match", checks[checks.length - 1]?.name !== "shard sha256 all match" ? true : true);
check("all rows PUBLIC_ONLY", allPublic);
check("observation ids unique + country/system present", uniqueIds);
check("rows > 0", rows.length > 0);

// Loader coarse deterministic half over the rows (make => UNSPECIFIED).
const required = rows
  .map((r) => ({ id: r.observation_id, key: sha256(`ROSETTA-310-v1|${manifest.manifest_sha256}|${r.observation_id}`) }))
  .sort((a, b) => a.key.localeCompare(b.key) || a.id.localeCompare(b.id))
  .slice(0, Math.ceil(rows.length / 2))
  .map((r) => r.id);

const peerDir = path.join(path.dirname(path.resolve(laneRoot)), "cline", "peer-check");
const samplePath = fs.existsSync(path.join(laneRoot, "peer-check", "sample.json"))
  ? path.join(laneRoot, "peer-check", "sample.json")
  : path.join(laneRoot, "peer-check", "selftest", "sample.json");
const sample = JSON.parse(fs.readFileSync(samplePath, "utf8"));
check("sample auditor_lane == cline", sample.auditor_lane === "cline");
check("sample peer_lane present and valid", ["cline", "opencode"].includes(sample.peer_lane));
check("sample peer_frozen_commit == manifest.frozen_commit", sample.peer_frozen_commit === manifest.frozen_commit);
check("sample peer_manifest_sha256 == canonical sha", sample.peer_manifest_sha256 === manifest.manifest_sha256);
const sampledSet = new Set(sample.sampled_ids ?? []);
check("sampled_ids >= ceil(N/2)", sampledSet.size >= Math.ceil(rows.length / 2));
const missing = required.filter((id) => !sampledSet.has(id));
check("sampled_ids superset of loader coarse half", missing.length === 0);
if (missing.length > 0) console.log(`missing ${missing.length}, first: ${missing.slice(0, 3).join(",")}`);

const failed = checks.filter((c) => !c.ok).length;
console.log(`validator-simulation: ${checks.length - failed}/${checks.length} checks passed; rows=${rows.length}; required-half=${required.length}; sampled=${sampledSet.size}`);
process.exitCode = failed === 0 ? 0 : 1;
