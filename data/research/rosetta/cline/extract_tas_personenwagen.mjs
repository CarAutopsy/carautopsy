#!/usr/bin/env node
/**
 * OPERATION ROSETTA — R-CL-001 (issue #312), Cline lane.
 *
 * Reproducible offline extractor for the Swiss ASTRA/FEDRO TAS
 * "Personenwagen" (M1 passenger car) type-approval extract.
 *
 * Input: the official TAS_Personenwagen.xlsb bulk extract from
 *   https://opendata.astra.admin.ch/ivzod/4000-Typengenehmigungen_TAS/4300-Datensaetze/
 * (the file is downloaded to a local staging directory OUTSIDE git; raw
 * archives are never committed).
 *
 * Output (into the directory given with --out):
 *   observations/ch-NNN.jsonl  — bounded shards (<= 10,000 rows and <= 5 MiB)
 *   extraction-stats.json      — deterministic run statistics for the manifest
 *
 * Contract: issue #310 / #312 observation schema. Every emitted value is
 * copied from the pinned source release; nothing is inferred. Model year is
 * never derived from approval/registration dates. The raw archive itself
 * never enters git — only bounded, sanitized observation shards do.
 *
 * Usage:
 *   node extract_tas_personenwagen.mjs <input.xlsb> --out <dir> \
 *     [--inventory <consolidated_vehicle_inventory.json>] \
 *     [--release <label>] [--retrieved <ISO date>]
 *
 * Requires the `xlsx` package (SheetJS) resolvable from this file.
 */

import { createRequire } from "node:module";
import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";

const require = createRequire(import.meta.url);
const XLSX = require("xlsx");

const SOURCE_ID = "astra-tas-personenwagen";
const SOURCE_URL =
  "https://opendata.astra.admin.ch/ivzod/4000-Typengenehmigungen_TAS/4300-Datensaetze/TAS_Personenwagen.xlsb";
const RELEASE_FALLBACK = "TAS-PW-2026-12-04";
const SCHEMA_VERSION = "rosetta-observation-1";
const RIGHTS_FALLBACK = "OGD-CH-ATTRIBUTION-REQUIRED";
const MAX_SHARD_ROWS = 10_000;
const MAX_SHARD_BYTES = 5 * 1024 * 1024;

// Swiss fuel-code enum (schema "Enumeration gemäss Codeübersetzungstabelle").
// Only codes with an evidenced Swiss meaning are mapped to canonical
// powertrains; everything else is preserved raw and mapped to null.
// B = Benzin (petrol), D = Diesel, E = Elektrisch (electric).
const FUEL_MAP = {
  B: "ice_petrol",
  D: "ice_diesel",
  E: "bev",
};

// Swiss drive-type codes recorded in the register (Antriebsart):
// V = Vorderradantrieb (front), H = Hinterradantrieb (rear),
// A = Allrad (all-wheel). Anything else stays unmapped.
const DRIVE_MAP = {
  V: "fwd",
  H: "rwd",
  A: "awd",
};

// Make-name aliases: TAS makeName -> consolidated inventory make spelling.
const MAKE_ALIASES = {
  VW: "Volkswagen",
  "MERCEDES-BENZ": "Mercedes-Benz",
  SKODA: "Skoda",
  AUDI: "Audi",
  SEAT: "Seat",
  PORSCHE: "Porsche",
  BMW: "BMW",
  MINI: "Mini",
  "LAND ROVER": "Land Rover",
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
  SUZUKI: "Suzuki",
  JEEP: "Jeep",
  DACIA: "Dacia",
  JAGUAR: "Jaguar",
  HONDA: "Honda",
  MITSUBISHI: "Mitsubishi",
  SUBARU: "Subaru",
  DS: "DS",
  SMART: "Smart",
  LEXUS: "Lexus",
  POLESTAR: "Polestar",
  BYD: "BYD",
  MG: "MG",
  AIWAYS: "Aiways",
  MAXUS: "Maxus",
  MLE: "ML-e",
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
  const buf = fs.readFileSync(filePath);
  return crypto.createHash("sha256").update(buf).digest("hex");
}

function sha256Text(text) {
  return crypto.createHash("sha256").update(text, "utf8").digest("hex");
}

// ---------------------------------------------------------------- inventory

function buildInventoryIndex(inventory) {
  const configs = Array.isArray(inventory?.configurations) ? inventory.configurations : [];
  const byMake = new Map();
  for (const config of configs) {
    if (typeof config?.config_id !== "string" || config.config_id === "") continue;
    const make = normalizeMake(config.make ?? "");
    const list = byMake.get(make) ?? [];
    list.push({
      config_id: config.config_id,
      make,
      model: normalizeText(config.model ?? ""),
      variant: normalizeText(config.variant ?? ""),
      generation: normalizeText(config.generation ?? ""),
      modelYear: config.model_year ?? null,
      powertrain: normalizeText(config.powertrain ?? ""),
      identityStatus: normalizeText(config.identity_status ?? ""),
    });
    byMake.set(make, list);
  }
  return { byMake, total: configs.length };
}

// Conservative name-based candidate matching. Returns at most maxCandidates
// config ids ordered by token overlap. This is deliberately NOT a verified
// link — candidates stay CANDIDATE/AMBIGUOUS until verified evidence exists.
function findCandidates(index, make, commercialName, maxCandidates = 5) {
  const list = index.byMake.get(make);
  if (!list || list.length === 0) return [];
  const queryTokens = new Set(slugToken(commercialName).split(" ").filter(Boolean));
  if (queryTokens.size === 0) return [];
  const scored = [];
  for (const config of list) {
    const target = slugToken(`${config.model} ${config.variant} ${config.generation}`);
    const targetTokens = new Set(target.split(" ").filter(Boolean));
    if (targetTokens.size === 0) continue;
    let overlap = 0;
    for (const token of queryTokens) {
      if (targetTokens.has(token)) overlap += 1;
    }
    const score = overlap / queryTokens.size;
    if (score >= 0.5) scored.push({ config_id: config.config_id, score });
  }
  scored.sort((a, b) => b.score - a.score || a.config_id.localeCompare(b.config_id));
  return scored.slice(0, maxCandidates).map((s) => s.config_id);
}

function matchStatusFor(candidates) {
  if (candidates.length === 1) return "CANDIDATE";
  if (candidates.length > 1) return "AMBIGUOUS";
  return "UNMATCHED";
}

// ------------------------------------------------------------- observations

function buildObservation(row, ctx) {
  const tan = normalizeText(row.chTypeApprovalNumber);
  if (tan === "") return null;
  const euNumber = nullIfEmpty(row.typeApprovalNumber);
  const makeRaw = normalizeText(row.makeName);
  const make = normalizeMake(makeRaw);
  const commercialName = normalizeText(row.commercialName);
  const driveRaw = normalizeText(row.driveType).toUpperCase();
  const fuelRaw = normalizeText(row.chFuelType).toUpperCase();
  const category = normalizeText(row.vehicleCategoryCode);
  const ebFlag = String(row.chEbFlag ?? "").trim().toUpperCase() === "TRUE";
  const expiryReason = nullIfEmpty(row.reasonOfApprovalExpiry);
  const cancelDate = nullIfEmpty(row.cancelationDate);

  const status = ebFlag ? "EXCEPTION_MARKER" : "OBSERVED";

  const codeComponents = {
    swiss_type_approval_number: tan,
    eu_type_approval_number: euNumber,
    eu_extension_valid_from: nullIfEmpty(row.typeApprovalNumberExtFrom),
    eu_extension_valid_to: nullIfEmpty(row.typeApprovalNumberExtTo),
    type: nullIfEmpty(row.type),
    variant: nullIfEmpty(row.variant),
    version: nullIfEmpty(row.version),
    make_code: nullIfEmpty(row.makeCode),
    vehicle_category_code: category === "" ? null : category,
    ch_vehicle_type_code: nullIfEmpty(row.chVehicleType),
    basis_type_approval_number: nullIfEmpty(row.sourceChTypeApprovalNumber),
  };

  const identity = {
    make: makeRaw === "" ? null : make,
    model: commercialName === "" ? null : commercialName,
    generation: null,
    variant: null,
    model_year: null,
    drivetrain: DRIVE_MAP[driveRaw] ?? null,
    powertrain: FUEL_MAP[fuelRaw] ?? null,
  };

  const candidates = findCandidates(ctx.index, make, commercialName);
  const limitations = [];
  if (euNumber === null) limitations.push("no EU type-approval number recorded in the Swiss register for this approval");
  if (identity.powertrain === null && fuelRaw !== "") limitations.push(`chFuelType '${fuelRaw}' not mapped to a canonical powertrain`);
  if (identity.drivetrain === null && driveRaw !== "") limitations.push(`driveType '${driveRaw}' not mapped to a canonical drivetrain`);
  if (expiryReason !== null) limitations.push(`approval expiry recorded (reason '${expiryReason}')`);
  if (cancelDate !== null) limitations.push("approval cancellation recorded in the register");

  return {
    observation_id: `CH_TG_${tan}`,
    country: "CH",
    system: "CH_TG",
    code_components: codeComponents,
    status,
    identity,
    source_ref: {
      source_id: SOURCE_ID,
      url: SOURCE_URL,
      release: ctx.release,
      retrieved_at: ctx.retrieved,
      locator: `row ${ctx.rowNumber}`,
      artifact_sha256: ctx.artifactSha256,
    },
    source_scope: "PUBLIC_ONLY",
    rights_status: ctx.rightsStatus,
    candidate_config_ids: candidates,
    identity_match_status: matchStatusFor(candidates),
    evidence: {
      make_name_as_recorded: makeRaw.toUpperCase() === make.toUpperCase() ? null : (makeRaw === "" ? null : makeRaw),
      fuel_code_swiss: fuelRaw === "" ? null : fuelRaw,
      drive_code_swiss: driveRaw === "" ? null : driveRaw,
      date_of_approval: nullIfEmpty(row.dateOfApproval),
      date_of_last_change: nullIfEmpty(row.dateOfLastChange),
      approval_expiry_date: nullIfEmpty(row.dateOfApprovalExpiry),
      approval_expiry_reason: expiryReason,
      cancelation_date: cancelDate,
      importer_attested_flag: ebFlag,
    },
    limitations,
  };
}

// ------------------------------------------------------------------- shards

class ShardWriter {
  constructor(outDir, prefix) {
    this.outDir = outDir;
    this.prefix = prefix;
    this.index = 0;
    this.stream = null;
    this.bytes = 0;
    this.rows = 0;
    this.files = [];
  }

  open() {
    this.index += 1;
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
    this.stream = null;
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
    if (arg === "--out" || arg === "--inventory" || arg === "--release" || arg === "--retrieved" || arg === "--rights-status") {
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
    console.error("usage: node extract_tas_personenwagen.mjs <input.xlsb> --out <dir> [--inventory <json>] [--release <label>] [--retrieved <iso>] [--rights-status <text>]");
    process.exitCode = 2;
    return;
  }
  const obsDir = path.join(outDir, "observations");
  fs.mkdirSync(obsDir, { recursive: true });

  const artifactSha256 = sha256File(input);
  const ctx = {
    release: args.release ?? RELEASE_FALLBACK,
    retrieved: args.retrieved ?? new Date().toISOString().slice(0, 10),
    artifactSha256,
    rightsStatus:
      args["rights-status"] ??
      RIGHTS_FALLBACK,
    totalRows: 0,
    index: buildInventoryIndex(
      args.inventory ? JSON.parse(fs.readFileSync(args.inventory, "utf8")) : { configurations: [] },
    ),
  };

  const wb = XLSX.readFile(input, { dense: true });
  const ws = wb.Sheets[wb.SheetNames[0]];
  const rows = XLSX.utils.sheet_to_json(ws, { header: 1, raw: false, defval: "" });
  const header = rows[0];
  const col = Object.fromEntries(header.map((h, i) => [h, i]));
  const get = (r, name) => (col[name] === undefined ? "" : (r[col[name]] ?? ""));
  ctx.totalRows = rows.length - 1;

  const writer = new ShardWriter(outDir, "ch");
  writer.open();
  const stats = {
    source_rows: 0,
    emitted: 0,
    skipped_empty_number: 0,
    skipped_not_m1: 0,
    by_status: {},
    by_match_status: {},
    by_make: {},
    with_eu_number: 0,
    with_candidates: 0,
    with_leading_zero_number: 0,
    distinct_observation_ids: new Set(),
    artifact_sha256: artifactSha256,
  };

  for (let i = 1; i < rows.length; i++) {
    const row = {};
    for (const key of [
      "chTypeApprovalNumber", "VehicleType", "versionNo", "definitive", "chVehicleType", "chVehicleSubType",
      "vehicleCategoryCode", "makeCode", "makeName", "commercialName", "type", "variant", "version",
      "chVehicleBodyFormCode", "chIsOffRoadVehicle", "typeApprovalNumber", "typeApprovalNumberExtFrom",
      "typeApprovalNumberExtTo", "driveType", "chFuelType", "sourceChTypeApprovalNumber", "dateOfApproval",
      "dateOfLastChange", "cancelationDate", "reasonOfCancelation", "dateOfApprovalExpiry",
      "reasonOfApprovalExpiry", "chEbFlag",
    ]) {
      row[key] = get(rows[i], key);
    }
    stats.source_rows += 1;
    const category = normalizeText(row.vehicleCategoryCode);
    if (category !== "" && category !== "M1") {
      stats.skipped_not_m1 += 1;
      continue;
    }
    if (normalizeText(row.chTypeApprovalNumber) === "") {
      stats.skipped_empty_number += 1;
      continue;
    }
    const observation = buildObservation(row, { ...ctx, rowNumber: i });
    if (!observation) {
      stats.skipped_empty_number += 1;
      continue;
    }
    if (observation.code_components.eu_type_approval_number !== null) stats.with_eu_number += 1;
    if (observation.candidate_config_ids.length > 0) stats.with_candidates += 1;
    if (/^0/.test(observation.code_components.swiss_type_approval_number)) stats.with_leading_zero_number += 1;
    stats.by_status[observation.status] = (stats.by_status[observation.status] ?? 0) + 1;
    stats.by_match_status[observation.identity_match_status] = (stats.by_match_status[observation.identity_match_status] ?? 0) + 1;
    stats.by_make[observation.identity.make ?? "UNKNOWN"] = (stats.by_make[observation.identity.make ?? "UNKNOWN"] ?? 0) + 1;
    stats.distinct_observation_ids.add(observation.observation_id);
    writer.write(JSON.stringify(observation));
    stats.emitted += 1;
  }
  await writer.finish();

  stats.distinct_observation_ids = stats.distinct_observation_ids.size;
  stats.shards = writer.files;
  const statsPath = path.join(outDir, "extraction-stats.json");
  fs.writeFileSync(statsPath, `${JSON.stringify(stats, null, 2)}\n`);
  console.log(`emitted ${stats.emitted} observations into ${writer.files.length} shards`);
  console.log(`stats: ${statsPath}`);
}

export { buildObservation, buildInventoryIndex, findCandidates, normalizeMake, FUEL_MAP, DRIVE_MAP, main };

if (import.meta.url === `file://${process.argv[1]}` || process.argv[1]?.endsWith("extract_tas_personenwagen.mjs")) {
  await main();
}


