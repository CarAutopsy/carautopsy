import { test } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const XLSX = require("xlsx");

const tasModule = await import("./extract_tas_personenwagen.mjs");
const eeaModule = await import("./extract_eea_staged.mjs");

function tempDir() {
  return fs.mkdtempSync(path.join(os.tmpdir(), "rosetta-test-"));
}

const TAS_COLUMNS = [
  "chTypeApprovalNumber", "VehicleType", "versionNo", "definitive", "chVehicleType", "chVehicleSubType",
  "vehicleCategoryCode", "makeCode", "makeName", "commercialName", "type", "variant", "version",
  "chVehicleBodyFormCode", "chIsOffRoadVehicle", "typeApprovalNumber", "typeApprovalNumberExtFrom",
  "typeApprovalNumberExtTo", "driveType", "chFuelType", "sourceChTypeApprovalNumber", "dateOfApproval",
  "dateOfLastChange", "cancelationDate", "reasonOfCancelation", "dateOfApprovalExpiry",
  "reasonOfApprovalExpiry", "chEbFlag",
];

function tasRow(overrides) {
  const row = Object.fromEntries(TAS_COLUMNS.map((c) => [c, ""]));
  row.VehicleType = "Automobil";
  row.vehicleCategoryCode = "M1";
  Object.assign(row, overrides);
  return TAS_COLUMNS.map((c) => row[c] ?? "");
}

function writeTasWorkbook(filePath, rows) {
  const sheet = XLSX.utils.aoa_to_sheet([TAS_COLUMNS, ...rows]);
  const wb = XLSX.utils.book_new();
  XLSX.utils.book_append_sheet(wb, sheet, "Personenwagen");
  XLSX.writeFile(wb, filePath, { bookType: "xlsx" });
}

test("TAS extractor preserves leading zeros and filters non-M1 rows", async () => {
  const dir = tempDir();
  const input = path.join(dir, "tas.xlsx");
  writeTasWorkbook(input, [
    tasRow({ chTypeApprovalNumber: "0123A1", makeName: "TESLA", commercialName: "MODEL 3", chFuelType: "E", driveType: "A", typeApprovalNumber: "e4*2007/46-195/2013*0667" }),
    tasRow({ chTypeApprovalNumber: "999Z9", makeName: "ACME", commercialName: "TRUCK", vehicleCategoryCode: "N1" }),
  ]);
  const out = path.join(dir, "out");
  process.argv = ["node", "extract", input, "--out", out];
  await tasModule.main();
  const shard = fs.readFileSync(path.join(out, "observations", "ch-001.jsonl"), "utf8").trim();
  const lines = shard.split("\n");
  assert.equal(lines.length, 1, "only the M1 row is emitted");
  const obs = JSON.parse(lines[0]);
  assert.equal(obs.code_components.swiss_type_approval_number, "0123A1", "leading zero preserved as string");
  assert.equal(obs.identity.make, "Tesla");
  assert.equal(obs.identity.powertrain, "bev");
  assert.equal(obs.identity.drivetrain, "awd");
  assert.equal(obs.code_components.eu_type_approval_number, "e4*2007/46-195/2013*0667");
});

test("TAS importer-attested flag yields EXCEPTION_MARKER status", async () => {
  const dir = tempDir();
  const input = path.join(dir, "tas.xlsx");
  writeTasWorkbook(input, [
    tasRow({ chTypeApprovalNumber: "7XX001", makeName: "ACME", commercialName: "IMPORT", chEbFlag: "TRUE" }),
  ]);
  const out = path.join(dir, "out");
  process.argv = ["node", "extract", input, "--out", out];
  await tasModule.main();
  const obs = JSON.parse(fs.readFileSync(path.join(out, "observations", "ch-001.jsonl"), "utf8"));
  assert.equal(obs.status, "EXCEPTION_MARKER");
  assert.equal(obs.evidence.importer_attested_flag, true);
});

test("EU extractor binds pinned identity-map records to exact configurations", async () => {
  const dir = tempDir();
  const identityMap = {
    entries: [
      {
        consumer_make: "Nissan",
        consumer_model: "Leaf 40KWH",
        variant: "A02",
        market: "AT",
        model_year: 2018,
        powertrain: "bev",
        confidence: "high",
        evidence: { eea_record_ids: ["2887803"] },
      },
    ],
  };
  const inventory = {
    configurations: [
      { config_id: "nissan.leaf-40kwh.leaf-40kwh.bev", make: "Nissan", model: "Leaf 40KWH", variant: "", generation: "" },
      { config_id: "nissan.leaf-62kwh.leaf-62kwh.bev", make: "Nissan", model: "Leaf", variant: "62 kWh", generation: "" },
    ],
  };
  const tsv = [
    "ID\tMS\tMp\tVFN\tMh\tMan\tMMS\tTAN\tT\tVa\tVe\tMk\tCn\tCt",
    "2887803\tAT\tPOOL\t\tNISSAN\tNISSAN IE\tNISSAN\te9*2007/46*6537*00\tZE1\tA\tA02\tNISSAN\tLEAF\tM1",
    "9999999\tAT\tPOOL\t\tACME\tACME\tACME\te1*2007/46*0001*00\tT1\tV1\tW1\tACME\tMYSTERY\tM1",
  ].join("\n");
  const input = path.join(dir, "eea.tsv");
  fs.writeFileSync(input, tsv, "utf8");
  const mapPath = path.join(dir, "map.json");
  fs.writeFileSync(mapPath, JSON.stringify(identityMap));
  const invPath = path.join(dir, "inv.json");
  fs.writeFileSync(invPath, JSON.stringify(inventory));
  const out = path.join(dir, "out");
  process.argv = [
    "node", "extract", input, "--out", out,
    "--identity-map", mapPath, "--inventory", invPath,
    "--dataset-year", "2018", "--source-id", "eea-test",
  ];
  await eeaModule.main();
  const lines = fs.readFileSync(path.join(out, "observations", "eu-001.jsonl"), "utf8").trim().split("\n");
  assert.equal(lines.length, 2);
  const pinned = JSON.parse(lines[0]);
  assert.equal(pinned.observation_id, "EU_TVV_2018_AT_2887803");
  assert.equal(pinned.identity_match_status, "EXACT_EVIDENCE");
  assert.deepEqual(pinned.candidate_config_ids, ["nissan.leaf-40kwh.leaf-40kwh.bev"]);
  assert.equal(pinned.code_components.eu_approval_extension, "00");
  assert.equal(pinned.identity.model_year, 2018);
  const fuzzy = JSON.parse(lines[1]);
  assert.equal(fuzzy.identity_match_status, "UNMATCHED");
  assert.equal(fuzzy.identity.model_year, null, "no model year invented for unpinned records");
});
