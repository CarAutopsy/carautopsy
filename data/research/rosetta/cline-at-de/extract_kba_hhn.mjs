#!/usr/bin/env node
/**
 * OPERATION ROSETTA - R-CL-003 (issue #311, Cline AT/DE lane).
 * DE lane: reproducible offline extractor for the official KBA
 * "FZ Hersteller Handelsnamen Pkw" bulk release (Mobilithek offer
 * 923564609877446656, ArcGIS item d277ec18ff1e442597c9411d7c1aaeaa,
 * licence DL-DE/BY-2.0). The raw CSV is staged OUTSIDE git.
 *
 * Columns: Berichtszeitpunkt, Hersteller, Handelsname, Typschluessel (TSN),
 * Bundesland, Anzahl, ZS Anzahl, ObjectId. HSN is NOT published in this
 * release - every observation records a TSN WITHOUT an HSN and is flagged
 * as a partial pair (never a join key per issue #310).
 *
 * One observation per unique (Hersteller, Handelsname, Typschluessel) triple.
 * Usage:
 *   node extract_kba_hhn.mjs <kba.csv> --out <dir> [--inventory <json>]
 */

import { createRequire } from "node:module";
import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";

const require = createRequire(import.meta.url);
const XLSX = require("xlsx");

const SOURCE_ID = "kba-fz-hersteller-handelsnamen-pkw-bestand";
const SOURCE_URL = "https://www.govdata.de/web/guest/daten/-/details/fz-hersteller-handelsnamen-pkw";
const MOBILITHEK_URL = "https://mobilithek.info//offers/923564609877446656";
const CSV_URL = "https://das-kba-statistikportal.hub.arcgis.com/api/download/v1/items/d277ec18ff1e442597c9411d7c1aaeaa/csv%3Flayers=0";
const RELEASE_FALLBACK = "KBA-FZ-HHN-PKW-2026-01-26";
const RIGHTS = "DL_DE_BY_2_0";
const MAX_SHARD_ROWS = 10000;
const MAX_SHARD_BYTES = 5 * 1024 * 1024;

function sha256File(filePath) {
  return crypto.createHash("sha256").update(fs.readFileSync(filePath)).digest("hex");
}
function normalizeText(value) {
  return String(value == null ? "" : value).replace(/\s+/g, " ").trim();
}
function baseMake(hersteller) {
  return normalizeText(hersteller).replace(/\s*\([A-Z/]+\)\s*$/, "").trim();
}
const MAKE_ALIASES = { TESLA: "Tesla", SKODA: "Skoda", VOLKSWAGEN: "Volkswagen", AUDI: "Audi", SEAT: "Seat", PORSCHE: "Porsche", BMW: "BMW", OPEL: "Opel", FORD: "Ford", RENAULT: "Renault", PEUGEOT: "Peugeot", CITROEN: "Citroen", FIAT: "Fiat", TOYOTA: "Toyota", NISSAN: "Nissan", HONDA: "Honda", HYUNDAI: "Hyundai", KIA: "Kia", VOLVO: "Volvo", MAZDA: "Mazda", SUZUKI: "Suzuki", POLESTAR: "Polestar", BYD: "BYD", SMART: "Smart", DACIA: "Dacia", JEEP: "Jeep" };
function normalizeMake(raw) {
  const base = baseMake(raw).toUpperCase();
  return MAKE_ALIASES[base] || baseMake(raw);
}
function slugToken(text) {
  return normalizeText(text).toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
}
function buildInventoryIndex(inventory) {
  const configs = Array.isArray(inventory && inventory.configurations) ? inventory.configurations : [];
  const byMake = new Map();
  for (const config of configs) {
    if (typeof (config && config.config_id) !== "string" || config.config_id === "") continue;
    const make = normalizeMake(config.make || "");
    const list = byMake.get(make) || [];
    list.push({ config_id: config.config_id, make: make, model: normalizeText(config.model || ""), variant: normalizeText(config.variant || ""), generation: normalizeText(config.generation || "") });
    byMake.set(make, list);
  }
  return { byMake: byMake, total: configs.length };
}
function findCandidates(index, make, handelsname, maxCandidates) {
  maxCandidates = maxCandidates || 5;
  const list = index.byMake.get(make);
  if (!list || list.length === 0) return [];
  const queryTokens = new Set(slugToken(handelsname).split(" ").filter(Boolean));
  if (queryTokens.size === 0) return [];
  const scored = [];
  for (const config of list) {
    const targetTokens = new Set(slugToken(config.model + " " + config.variant + " " + config.generation).split(" ").filter(Boolean));
    if (targetTokens.size === 0) continue;
    let overlap = 0;
    for (const token of queryTokens) if (targetTokens.has(token)) overlap += 1;
    const score = overlap / queryTokens.size;
    if (score >= 0.5) scored.push({ config_id: config.config_id, score: score });
  }
  scored.sort((a, b) => b.score - a.score || a.config_id.localeCompare(b.config_id));
  return scored.slice(0, maxCandidates).map(function (s) { return s.config_id; });
}
function slugForId(text) {
  const slug = normalizeText(text).toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 48);
  return slug || "x";
}
function main() {
  const argv = process.argv.slice(2);
  const input = argv[0];
  let outDir = null;
  let inventoryPath = null;
  let release = RELEASE_FALLBACK;
  let retrieved = new Date().toISOString().slice(0, 10);
  for (let i = 1; i < argv.length; i++) {
    if (argv[i] === "--out") outDir = argv[++i];
    else if (argv[i] === "--inventory") inventoryPath = argv[++i];
    else if (argv[i] === "--release") release = argv[++i];
    else if (argv[i] === "--retrieved") retrieved = argv[++i];
  }
  if (!input || !outDir) {
    console.error("usage: node extract_kba_hhn.mjs <kba.csv> --out <dir> [--inventory <json>]");
    process.exitCode = 2;
    return;
  }
  fs.mkdirSync(path.join(outDir, "observations"), { recursive: true });
  const artifactSha256 = sha256File(input);
  const index = buildInventoryIndex(inventoryPath ? JSON.parse(fs.readFileSync(inventoryPath, "utf8")) : { configurations: [] });
  const raw = fs.readFileSync(input);
  let text = raw.toString("utf8");
  if (text.charCodeAt(0) === 0xfeff) text = text.slice(1);
  const wb = XLSX.read(text, { type: "string", raw: true });
  const rows = XLSX.utils.sheet_to_json(wb.Sheets[wb.SheetNames[0]], { defval: "" });
  const triples = new Map();
  let skippedNoTsn = 0;
  for (const row of rows) {
    const period = normalizeText(row["Berichtszeitpunkt"]);
    const herst = normalizeText(row["Hersteller"]);
    const handel = normalizeText(row["Handelsname"]);
    const tsn = normalizeText(row["Typschluessel"]) || normalizeText(row["Typschl\u00fcssel"]);
    const land = normalizeText(row["Bundesland"]);
    const anzahlRaw = normalizeText(row["Anzahl"]);
    const anzahl = /^\d+$/.test(anzahlRaw) ? parseInt(anzahlRaw, 10) : null;
    if (!tsn) { skippedNoTsn += 1; continue; }
    if (!herst && !handel) continue;
    const key = herst + "\u0000" + handel + "\u0000" + tsn;
    let entry = triples.get(key);
    if (!entry) {
      entry = { hersteller: herst, handelsname: handel, tsn: tsn, periodMin: period, periodMax: period, latestPeriod: period, latestTotal: 0, bundeslaender: new Set(), grandTotal: 0, rowCount: 0 };
      triples.set(key, entry);
    }
    if (period) {
      if (period < entry.periodMin) entry.periodMin = period;
      if (period > entry.periodMax) { entry.periodMax = period; entry.latestPeriod = period; entry.latestTotal = 0; }
      if (period === entry.latestPeriod) entry.latestTotal += anzahl || 0;
    }
    if (anzahl !== null) entry.grandTotal += anzahl;
    if (land) entry.bundeslaender.add(land);
    entry.rowCount += 1;
  }
  const shardEntries = [];
  let shardIndex = 0;
  let shardRows = 0;
  let shardBytes = 0;
  let stream = null;
  let shardName = "";
  function openShard() {
    shardIndex += 1;
    shardName = "de-" + String(shardIndex).padStart(3, "0") + ".jsonl";
    stream = fs.createWriteStream(path.join(outDir, "observations", shardName), { encoding: "utf8" });
    shardRows = 0;
    shardBytes = 0;
  }
  function closeShard() {
    return new Promise(function (resolve) {
      if (!stream) return resolve();
      shardEntries.push({ file: shardName, rows: shardRows, bytes: shardBytes });
      stream.end(resolve);
      stream = null;
    });
  }
  openShard();
  const stats = { source_rows: rows.length, skipped_no_tsn: skippedNoTsn, emitted: 0, distinct_triples: triples.size, by_make: {}, by_match_status: {}, with_candidates: 0, artifact_sha256: artifactSha256, hsn_available_in_release: false };
  const sortedTriples = Array.from(triples.values()).sort(function (a, b) {
    return a.hersteller.localeCompare(b.hersteller) || a.handelsname.localeCompare(b.handelsname) || a.tsn.localeCompare(b.tsn);
  });
  const writes = [];
  for (const t of sortedTriples) {
    const make = normalizeMake(t.hersteller);
    const candidates = findCandidates(index, make, t.handelsname);
    const tripleKey = t.hersteller + "|" + t.handelsname + "|" + t.tsn;
    const oid = "DE_KBA_" + slugForId(t.hersteller) + "_" + slugForId(t.handelsname) + "_" + slugForId(t.tsn) + "_" + crypto.createHash("sha256").update(tripleKey, "utf8").digest("hex").slice(0, 10);
    const observation = {
      observation_id: oid,
      country: "DE",
      system: "DE_HSN_TSN",
      code_components: { hsn: null, hsn_note: "HSN not published in the KBA FZ Hersteller Handelsnamen Pkw bulk release", tsn: t.tsn, partial_pair: true },
      status: "OBSERVED",
      identity: { make: make, model: t.handelsname === "" ? null : t.handelsname, generation: null, variant: null, model_year: null, drivetrain: null, powertrain: null },
      source_ref: { source_id: SOURCE_ID, url: SOURCE_URL, alternates: [MOBILITHEK_URL, CSV_URL], release: release, retrieved_at: retrieved, locator: "aggregated from " + t.rowCount + " CSV rows (Berichtszeitpunkt " + t.periodMin + " to " + t.periodMax + ")", artifact_sha256: artifactSha256 },
      source_scope: "PUBLIC_ONLY",
      rights_status: RIGHTS,
      candidate_config_ids: candidates,
      identity_match_status: candidates.length === 1 ? "CANDIDATE" : candidates.length > 1 ? "AMBIGUOUS" : "UNMATCHED",
      evidence: { hersteller_as_recorded: t.hersteller, berichtszeitpunkt_min: t.periodMin || null, berichtszeitpunkt_max: t.periodMax || null, registered_stock_latest_period: t.latestTotal, latest_period: t.latestPeriod || null, bundeslaender_count: t.bundeslaender.size, aggregated_csv_rows: t.rowCount },
      limitations: [
        "TSN without HSN: the pair is not a complete join key per issue #310",
        "Berichtszeitpunkt is a stock-reference date, never a model year",
        "inventory configuration links are name-based candidates, not verified links",
        "stock counts are registration statistics, not homologation records"
      ]
    };
    stats.by_make[observation.identity.make] = (stats.by_make[observation.identity.make] || 0) + 1;
    stats.by_match_status[observation.identity_match_status] = (stats.by_match_status[observation.identity_match_status] || 0) + 1;
    if (candidates.length > 0) stats.with_candidates += 1;
    const line = JSON.stringify(observation);
    if (shardRows >= MAX_SHARD_ROWS || shardBytes + Buffer.byteLength(line) + 1 > MAX_SHARD_BYTES) {
      writes.push(closeShard());
      openShard();
    }
    stream.write(line + "\n");
    shardRows += 1;
    shardBytes += Buffer.byteLength(line) + 1;
    stats.emitted += 1;
  }
  writes.push(closeShard());
  Promise.all(writes).then(function () {
    stats.shards = shardEntries;
    fs.writeFileSync(path.join(outDir, "extraction-stats.json"), JSON.stringify(stats, null, 2) + "\n");
    console.log("emitted " + stats.emitted + " DE_HSN_TSN observations into " + shardEntries.length + " shards");
    console.log("distinct triples: " + triples.size + ", skipped no-TSN rows: " + skippedNoTsn);
  });
}

main();




