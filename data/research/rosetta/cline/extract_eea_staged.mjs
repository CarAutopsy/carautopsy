#!/usr/bin/env node
/**
 * OPERATION ROSETTA — R-CL-001 (issue #312), Cline lane, EU sub-lane.
 *
 * Reproducible offline extractor for EEA CO2 type-approval microdata from
 * the repository's own staged extracts (docs/data-sources/sample/*.tsv) and
 * the pinned identity map (docs/data-sources/identity-map/v1.json).
 *
 * The full EEA datahub bulk file could NOT be retrieved on 2026-12-07
 * (eea.europa.eu unreachable from both the owner workstation and the
 * runner VM; see sources.json retrieval_failures). This extractor accepts
 * any EEA microdata TSV with the official column layout, so the bulk
 * collection can be reproduced later against the full release without
 * code changes:
 *
 *   node extract_eea_staged.mjs <eea-file.tsv> --out <dir> \
 *     [--identity-map <v1.json>] [--inventory <consolidated.json>] \
 *     [--dataset-year <yyyy>] [--source-id <id>] [--source-url <url>] \
 *     [--staged-at <repo-relative path>]
 *
 * Output: observations/eu-NNN.jsonl shards (<= 10,000 rows and <= 5 MiB)
 * plus extraction-stats-eu.json. Only bounded observation shards are
 * committed; staged source files stay at their existing repository paths.
 */

import { createRequire } from "node:module";
import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";

const require = createRequire(import.meta.url);
const XLSX = require("xlsx");

const DEFAULT_SOURCE_URL = "https://www.eea.europa.eu/data-and-maps/data/co2-cars-emission-20";
const DATAHUB_URL =
  "https://www.eea.europa.eu/en/datahub/datahubitem-view/fa8b1229-3db6-495d-b18e-9c9b3267c02b";
const MAX_SHARD_ROWS = 10_000;
const MAX_SHARD_BYTES = 5 * 1024 * 1024;

// Small make-normalisation map for EEA harmonised names that differ from
// the consolidated inventory spelling. Mirrors the TAS lane map.
const MAKE_ALIASES = {
  VW: "Volkswagen",
  "MERCEDES-BENZ": "Mercedes-Benz",
  SKODA: "Skoda",
  AUDI: "Audi",
  SEAT: "Seat",
  PORSCHE: "Porsche",
  BMW: "BMW",
  MINI: "Mini",
  "ALFA ROMEO": "Alfa Romeo",
  CITROEN: "Citroen",
  FIAT: "Fiat",
  OPEL: "Opel",
  RENAULT: "Renault",
  PEUGEOT: "Peugeot",
  TOYOTA: "Toyota",
  NISSAN: "Nissan",
  FORD: "Ford",
  VOLVO: "Volvo",
  HYUNDAI: "Hyundai",
  KIA: "Kia",
  MAZDA: "Mazda",
  TESLA: "Tesla",
};

function normalizeText(value) {
  return String(value ?? "").replace(/\s+/g, " ").trim();
}

function nullIfEmpty(value) {
  const text = normalizeText(value);
  return text === "" ? null : text;
}

function normalizeMake(makeName) {
  const raw = normalizeText(makeName).toUpperCase();
  return MAKE_ALIASES[raw] ?? normalizeText(makeName);
}

function slugToken(text) {
  return normalizeText(text)
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, " ")
    .trim();
}

function sha256File(filePath) {
  return crypto.createHash("sha256").update(fs.readFileSync(filePath)).digest("hex");
}

// ------------------------------------------------------------------ indexes

function buildIdentityIndex(identityMap) {
  const byRecordId = new Map();
  const entries = Array.isArray(identityMap?.entries) ? identityMap.entries : [];
  for (const entry of entries) {
    const ids = entry?.evidence?.eea_record_ids;
    if (!Array.isArray(ids)) continue;
    for (const id of ids) {
      byRecordId.set(String(id), {
        consumer_make: normalizeText(entry.consumer_make),
        consumer_model: normalizeText(entry.consumer_model),
        consumer_variant: normalizeText(entry.variant ?? ""),
        consumer_trim: normalizeText(entry.trim ?? ""),
        model_year: entry.model_year ?? null,
        powertrain: normalizeText(entry.powertrain ?? ""),
        market: normalizeText(entry.market ?? ""),
        confidence: normalizeText(entry.confidence ?? ""),
      });
    }
  }
  return byRecordId;
}

function buildInventoryIndex(inventory) {
  const configs = Array.isArray(inventory?.configurations) ? inventory.configurations : [];
  const list = [];
  for (const config of configs) {
    if (typeof config?.config_id !== "string" || config.config_id === "") continue;
    list.push({
      config_id: config.config_id,
      make: normalizeMake(config.make ?? ""),
      model: normalizeText(config.model ?? ""),
      variant: normalizeText(config.variant ?? ""),
      generation: normalizeText(config.generation ?? ""),
    });
  }
  return list;
}

// Exact-normalised equality against a consumer identity from the pinned
// identity map. The map's "variant" field carries the EEA variant code, not
// a consumer trim, so the config match binds on make + model only; several
// same-model configurations stay AMBIGUOUS by design.
function exactConfigMatches(list, make, model) {
  const wantModel = slugToken(model);
  if (wantModel === "") return [];
  const hits = [];
  for (const config of list) {
    if (config.make !== make) continue;
    if (slugToken(config.model) !== wantModel) continue;
    hits.push(config.config_id);
  }
  return hits;
}

// Name-token fallback for records that the identity map does not pin.
function fuzzyCandidates(list, make, commercialName, maxCandidates = 5) {
  const queryTokens = new Set(slugToken(commercialName).split(" ").filter(Boolean));
  if (queryTokens.size === 0) return [];
  const scored = [];
  for (const config of list) {
    if (config.make !== make) continue;
    const targetTokens = new Set(slugToken(`${config.model} ${config.variant} ${config.generation}`).split(" ").filter(Boolean));
    if (targetTokens.size === 0) continue;
    let overlap = 0;
    for (const token of queryTokens) if (targetTokens.has(token)) overlap += 1;
    const score = overlap / queryTokens.size;
    if (score >= 0.5) scored.push({ config_id: config.config_id, score });
  }
  scored.sort((a, b) => b.score - a.score || a.config_id.localeCompare(b.config_id));
  return scored.slice(0, maxCandidates).map((s) => s.config_id);
}

// ------------------------------------------------------------ observations

function buildObservation(row, ctx) {
  const recordId = normalizeText(row.ID);
  const tan = normalizeText(row.TAN);
  if (recordId === "" || tan === "") return null;
  const extension = tan.includes("*") ? tan.split("*").pop() : null;
  const ms = normalizeText(row.MS);
  const pinned = ctx.identityByRecordId.get(recordId) ?? null;

  let identity;
  let matchStatus;
  let candidates;
  const evidence = {
    dataset_year: ctx.datasetYear,
    eea_pool: nullIfEmpty(row.Mp),
    fuel_type_eea: nullIfEmpty(row.Ft),
    fuel_mode_eea: nullIfEmpty(row.Fm),
    mass_running_order_kg: nullIfEmpty(row["m (kg)"]),
    mass_in_service_kg: nullIfEmpty(row.Mt),
  };
  const limitations = [
    "registration year is not the model year; model_year is only set when the pinned identity map states it",
    "identity link to inventory configurations follows the pinned identity map plus exact name equality; it is not an automatic merge",
  ];

  if (pinned) {
    identity = {
      make: normalizeMake(pinned.consumer_make),
      model: pinned.consumer_model === "" ? null : pinned.consumer_model,
      generation: null,
      variant: pinned.consumer_variant === "" ? null : pinned.consumer_variant,
      model_year: pinned.model_year,
      drivetrain: null,
      powertrain: pinned.powertrain === "" ? null : pinned.powertrain,
    };
    const exact = exactConfigMatches(ctx.inventory, identity.make, pinned.consumer_model);
    if (exact.length === 1) {
      candidates = exact;
      matchStatus = "EXACT_EVIDENCE";
    } else if (exact.length > 1) {
      candidates = exact.slice(0, ctx.maxCandidates);
      matchStatus = "AMBIGUOUS";
      limitations.push(`${exact.length} inventory configurations carry the pinned consumer identity; link stays ambiguous`);
    } else {
      candidates = [];
      matchStatus = "UNMATCHED";
      limitations.push("identity map pins the EEA record to a consumer identity, but no inventory configuration carries that identity");
    }
    evidence.identity_map_binding = {
      consumer_make: pinned.consumer_make,
      consumer_model: pinned.consumer_model,
      consumer_variant: pinned.consumer_variant,
      confidence: pinned.confidence,
      market: pinned.market,
    };
  } else {
    const makeRaw = normalizeText(row.Mk);
    const commercialName = normalizeText(row.Cn);
    identity = {
      make: makeRaw === "" ? null : normalizeMake(makeRaw),
      model: commercialName === "" ? null : commercialName,
      generation: null,
      variant: null,
      model_year: null,
      drivetrain: null,
      powertrain: null,
    };
    candidates = fuzzyCandidates(ctx.inventory, identity.make ?? "", commercialName);
    matchStatus = candidates.length === 1 ? "CANDIDATE" : candidates.length > 1 ? "AMBIGUOUS" : "UNMATCHED";
    evidence.make_name_as_recorded = makeRaw === "" ? null : makeRaw;
  }

  return {
    observation_id: `EU_TVV_${ctx.datasetYear}_${ms}_${recordId}`,
    country: "EU",
    system: "EU_TYPE_APPROVAL_TVV",
    code_components: {
      eu_type_approval_number: tan,
      eu_approval_extension: extension,
      type: nullIfEmpty(row.T),
      variant: nullIfEmpty(row.Va),
      version: nullIfEmpty(row.Ve),
      vehicle_family_identification_number: nullIfEmpty(row.VFN),
      member_state_of_registration: ms === "" ? null : ms,
      vehicle_category: nullIfEmpty(row.Ct),
    },
    status: "OBSERVED",
    identity,
    source_ref: {
      source_id: ctx.sourceId,
      url: ctx.sourceUrl,
      release: `EEA CO2 microdata ${ctx.datasetYear} (staged extract ${ctx.stagedAt})`,
      retrieved_at: ctx.retrieved,
      locator: `record ID ${recordId} in ${ctx.stagedPath}`,
      artifact_sha256: ctx.artifactSha256,
    },
    source_scope: "PUBLIC_ONLY",
    rights_status: "CC-BY-4.0-EEA",
    candidate_config_ids: candidates,
    identity_match_status: matchStatus,
    evidence,
    limitations,
  };
}

// ------------------------------------------------------------------- shards

class ShardWriter {
  constructor(outDir, prefix, startIndex = 1) {
    this.outDir = outDir;
    this.prefix = prefix;
    this.index = startIndex - 1;
    this.files = [];
    this.open();
  }

  open() {
    this.index = (this.index ?? 0) + 1;
    this.name = `${this.prefix}-${String(this.index).padStart(3, "0")}.jsonl`;
    this.stream = fs.createWriteStream(path.join(this.outDir, "observations", this.name), { encoding: "utf8" });
    this.bytes = 0;
    this.rows = 0;
  }

  write(line) {
    const encoded = `${line}\n`;
    if (this.rows >= MAX_SHARD_ROWS || this.bytes + Buffer.byteLength(encoded) > MAX_SHARD_BYTES) {
      this.rotate();
    }
    this.stream.write(encoded);
    this.bytes += Buffer.byteLength(encoded);
    this.rows += 1;
  }

  rotate() {
    if (!this.stream) return;
    this.files.push({ file: this.name, rows: this.rows, bytes: this.bytes });
    this.stream.end();
    this.open();
  }

  finish() {
    if (!this.stream) return Promise.resolve();
    this.files.push({ file: this.name, rows: this.rows, bytes: this.bytes });
    const stream = this.stream;
    this.stream = null;
    return new Promise((resolve) => stream.end(resolve));
  }
}

// --------------------------------------------------------------------- main

function parseArgs(argv) {
  const args = { _: [] };
  for (let i = 0; i < argv.length; i++) {
    const arg = argv[i];
    if (
      arg === "--out" || arg === "--identity-map" || arg === "--inventory" ||
      arg === "--dataset-year" || arg === "--source-id" || arg === "--source-url" ||
      arg === "--staged-at" || arg === "--retrieved" || arg === "--prefix" || arg === "--start-index"
    ) {
      args[arg.slice(2)] = argv[++i];
    } else {
      args._.push(arg);
    }
  }
  return args;
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  const input = args._[0];
  const outDir = args.out;
  if (!input || !outDir) {
    console.error("usage: node extract_eea_staged.mjs <eea.tsv> --out <dir> [--identity-map v1.json] [--inventory consolidated.json] [--dataset-year yyyy] [--source-id id] [--source-url url] [--staged-at path] [--retrieved iso]");
    process.exitCode = 2;
    return;
  }
  fs.mkdirSync(path.join(outDir, "observations"), { recursive: true });

  const datasetYear = args["dataset-year"] ?? "unknown";
  const stagedPath = args["staged-at"] ?? input;
  const ctx = {
    datasetYear,
    stagedPath: stagedPath.replaceAll("\\", "/"),
    sourceId: args["source-id"] ?? `eea-staged-${datasetYear}`,
    sourceUrl: args["source-url"] ?? DEFAULT_SOURCE_URL,
    retrieved: args.retrieved ?? new Date().toISOString().slice(0, 10),
    stagedAt: args["staged-at"] ?? input,
    artifactSha256: sha256File(input),
    maxCandidates: 5,
    identityByRecordId: buildIdentityIndex(
      args["identity-map"] ? JSON.parse(fs.readFileSync(args["identity-map"], "utf8")) : {},
    ),
    inventory: buildInventoryIndex(
      args.inventory ? JSON.parse(fs.readFileSync(args.inventory, "utf8")) : { configurations: [] },
    ),
  };

  const wb = XLSX.readFile(input, { raw: true });
  const ws = wb.Sheets[wb.SheetNames[0]];
  const rows = XLSX.utils.sheet_to_json(ws, { defval: "" });

  const writer = new ShardWriter(outDir, args.prefix ?? "eu", Number.parseInt(args["start-index"] ?? "1", 10) || 1);
  const stats = {
    source_rows: rows.length,
    emitted: 0,
    skipped_missing_id_or_tan: 0,
    by_match_status: {},
    by_make: {},
    with_identity_map_binding: 0,
    distinct_observation_ids: new Set(),
    artifact_sha256: ctx.artifactSha256,
  };

  for (const row of rows) {
    const observation = buildObservation(row, ctx);
    if (!observation) {
      stats.skipped_missing_id_or_tan += 1;
      continue;
    }
    stats.by_match_status[observation.identity_match_status] = (stats.by_match_status[observation.identity_match_status] ?? 0) + 1;
    stats.by_make[observation.identity.make ?? "UNKNOWN"] = (stats.by_make[observation.identity.make ?? "UNKNOWN"] ?? 0) + 1;
    if (observation.evidence.identity_map_binding) stats.with_identity_map_binding += 1;
    stats.distinct_observation_ids.add(observation.observation_id);
    writer.write(JSON.stringify(observation));
    stats.emitted += 1;
  }
  await writer.finish();

  stats.distinct_observation_ids = stats.distinct_observation_ids.size;
  stats.shards = writer.files;
  fs.writeFileSync(
    path.join(outDir, `extraction-stats-eu-${ctx.sourceId}.json`),
    `${JSON.stringify(stats, null, 2)}\n`,
  );
  console.log(`emitted ${stats.emitted} observations into ${writer.files.length} shards (${ctx.sourceId})`);
}

export { buildObservation, buildIdentityIndex, buildInventoryIndex, exactConfigMatches, fuzzyCandidates, main };

if (process.argv[1]?.endsWith("extract_eea_staged.mjs")) {
  main().catch((error) => {
    console.error(error);
    process.exitCode = 1;
  });
}



