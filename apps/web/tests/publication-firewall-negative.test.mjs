// Independent negative tests for the publication firewall (DACH004 restoration).
// Complements tests/publication-firewall.test.mjs: each case attacks one axis
// in isolation and verifies BOTH the exported data and the rendered output.
import assert from "node:assert/strict";
import { copyFile, mkdir, mkdtemp, readFile, rm, writeFile } from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import { DatabaseSync } from "node:sqlite";
import test from "node:test";
import {
  PUBLIC_EXPORT_RIGHTS_ALLOWLIST,
  ROOT,
  buildTcoComparison,
  exportPublicScenarios,
  filterVisibleScenarios,
  isPublicScenario,
  isPublicSourceId,
  loadInventory,
  lookupExactNationalCode,
} from "../ledger-data.mjs";
import { page, renderTcoScenariosPanel } from "../ledger-preview.mjs";
import { renderComparatorHtml } from "../tco-compare.mjs";

const LEAK_TOKEN = "NEGTEST_LEAK_TOKEN";

async function makeInventoryRoot(tmpDir) {
  const invDir = path.join(tmpDir, "data", "inventory");
  await mkdir(invDir, { recursive: true });
  await copyFile(path.join(ROOT, "data", "inventory", "consolidated_vehicle_inventory.json"), path.join(invDir, "consolidated_vehicle_inventory.json"));
  await copyFile(path.join(ROOT, "data", "inventory", "tco_readiness_matrix.json"), path.join(invDir, "tco_readiness_matrix.json"));
  return invDir;
}

async function writeScenarios(invDir, scenarios, targetName = "ev_tco_scenarios_expanded.json") {
  await writeFile(
    path.join(invDir, targetName),
    JSON.stringify({ schema_version: 1, scenarios_count: scenarios.length, scenarios }, null, 2),
    "utf8",
  );
}

async function publicSampleFromDisk(invDir) {
  const doc = JSON.parse(await readFile(path.join(invDir, "ev_tco_scenarios_expanded.json"), "utf8"));
  return doc.scenarios;
}

async function buildRoot(scenarios, targetName) {
  const tmpDir = await mkdtemp(path.join(os.tmpdir(), "carautopsy-fw-neg-"));
  const invDir = await makeInventoryRoot(tmpDir);
  await writeScenarios(invDir, scenarios, targetName);
  return { tmpDir, invDir };
}

function injectedScenario(cfg, overrides = {}) {
  return {
    config_id: cfg,
    label: `${LEAK_TOKEN}_${cfg}`,
    market: "AT",
    visibility: "INTERNAL",
    source_ids: ["atlas:internal/leak.json", "catalog:private/receipts.json"],
    ...overrides,
  };
}

async function sampleConfigIds(count) {
  const inv = JSON.parse(await readFile(path.join(ROOT, "data", "inventory", "consolidated_vehicle_inventory.json"), "utf8"));
  return inv.configurations.slice(0, count).map(cfg => cfg.config_id);
}

// Clone a REAL PUBLIC_ONLY scenario (full comparator-safe cost fields) from the
// expanded doc, optionally overriding config_id to a chosen inventory config.
async function realPublicScenario(configId = null) {
  const doc = JSON.parse(await readFile(path.join(ROOT, "data", "inventory", "ev_tco_scenarios_expanded.json"), "utf8"));
  const real = doc.scenarios.find(s => s.visibility === "PUBLIC_ONLY");
  assert.ok(real, "expanded doc must contain a PUBLIC_ONLY scenario");
  return configId ? { ...real, config_id: configId, label: "neg public real scenario" } : { ...real };
}

async function makeSqliteRoot(rows) {
  const tmpDir = await mkdtemp(path.join(os.tmpdir(), "carautopsy-fw-neg-sql-"));
  const invDir = path.join(tmpDir, "data", "inventory");
  await mkdir(invDir, { recursive: true });
  const db = new DatabaseSync(path.join(invDir, "carautopsy.db"));
  db.exec(`
    CREATE TABLE identifier_observations (
      observation_id TEXT PRIMARY KEY, country TEXT, system TEXT, raw_code TEXT,
      code_parts_json TEXT, status TEXT, make TEXT, model TEXT, variant TEXT,
      model_year INTEGER, rights_status TEXT, public_export_allowed INTEGER,
      identity_match_status TEXT, evidence_note TEXT, source_id TEXT, source_url TEXT
    );
    CREATE TABLE configuration_identifier_links (
      observation_id TEXT, config_id TEXT, match_status TEXT
    );
  `);
  const ins = db.prepare(`
    INSERT INTO identifier_observations
    (observation_id, country, system, raw_code, status, make, model, variant, rights_status, public_export_allowed, identity_match_status, source_id)
    VALUES (?, ?, ?, ?, 'OBSERVED', ?, ?, ?, ?, ?, 'UNMATCHED', 'negtest')
  `);
  for (const r of rows) ins.run(...r);
  db.close();
  return tmpDir;
}

test("negative: owner-internal inventory metadata alone cannot activate the owner view", async () => {
  const cfgs = await sampleConfigIds(2);
  const { tmpDir, invDir } = await buildRoot([
    { ...injectedScenario(cfgs[0]) },
    { config_id: cfgs[1], label: "public negtest scenario", market: "DE", visibility: "PUBLIC_ONLY" },
  ]);
  try {
    const invDoc = JSON.parse(await readFile(path.join(invDir, "consolidated_vehicle_inventory.json"), "utf8"));
    invDoc.scope = "RESEARCH_CONSOLIDATED_OWNER_INTERNAL";
    await writeFile(path.join(invDir, "consolidated_vehicle_inventory.json"), JSON.stringify(invDoc), "utf8");

    const data = await loadInventory(tmpDir);
    assert.equal(data.ownerInternal, false, "tampered scope alone must not activate ownerInternal");
    assert.ok(data.tcoScenarios.every(s => s.visibility === "PUBLIC_ONLY"));
    assert.ok(!JSON.stringify(data.tcoScenarios).includes(LEAK_TOKEN), "internal scenario must not be exported");

    const html = page(data, new URL("http://127.0.0.1/?tco=scenario"));
    assert.ok(!html.includes(LEAK_TOKEN), "rendered output must not leak internal scenario");
    assert.ok(!html.includes("atlas:internal/leak.json"), "rendered output must not leak restricted provenance");
  } finally {
    await rm(tmpDir, { recursive: true, force: true });
  }
});

test("negative: environment flag alone cannot activate the owner view", async () => {
  const cfgs = await sampleConfigIds(2);
  const { tmpDir } = await buildRoot([
    { ...injectedScenario(cfgs[0]) },
    { config_id: cfgs[1], label: "public negtest env scenario", market: "DE", visibility: "PUBLIC_ONLY" },
  ]);
  const prevEnv = process.env.CARAUTOPSY_OWNER_INTERNAL_PREVIEW;
  try {
    process.env.CARAUTOPSY_OWNER_INTERNAL_PREVIEW = "1";
    const data = await loadInventory(tmpDir);
    assert.equal(data.ownerInternal, false, "env flag alone must not activate ownerInternal");
    assert.ok(data.tcoScenarios.every(s => s.visibility === "PUBLIC_ONLY"));
    assert.ok(!JSON.stringify(data.tcoScenarios).includes(LEAK_TOKEN));

    const html = page(data, new URL("http://127.0.0.1/?owner=1&tco=scenario"));
    assert.ok(!html.includes(LEAK_TOKEN), "rendered output must not leak internal scenario under env flag alone");
  } finally {
    if (prevEnv === undefined) delete process.env.CARAUTOPSY_OWNER_INTERNAL_PREVIEW;
    else process.env.CARAUTOPSY_OWNER_INTERNAL_PREVIEW = prevEnv;
    await rm(tmpDir, { recursive: true, force: true });
  }
});

test("negative: restricted source provenance is stripped from public exports but kept owner-internal", async () => {
  const restrictedIds = [
    "atlas:private/batch.json",
    "catalog:curated/x.json",
    "candidate:yyy.json",
    "eurotax:ch/report.json",
    "owner_internal:ledger.json",
    "local_only:disk.json",
    "restricted:grant.json",
    "NEXUS #316",
    "316",
  ];
  const publicIds = ["NEXUS #101", "102"];
  const scenario = {
    config_id: "neg.src.bev",
    label: "public negtest provenance scenario",
    market: "AT",
    visibility: "PUBLIC_ONLY",
    source_ids: [...restrictedIds, ...publicIds],
  };
  const [exported] = exportPublicScenarios([scenario]);
  assert.deepEqual(exported.source_ids, publicIds, "public export must keep only allowlisted source ids");
  for (const restricted of restrictedIds) {
    assert.equal(isPublicSourceId(restricted), false, `restricted source id must be rejected: ${restricted}`);
    assert.ok(!JSON.stringify(exported).includes(restricted), `restricted source id must not appear in exported data: ${restricted}`);
  }

  const cfgs = await sampleConfigIds(1);
  const { tmpDir } = await buildRoot([{ ...scenario, config_id: cfgs[0], source_ids: [...restrictedIds, ...publicIds] }]);
  try {
    const data = await loadInventory(tmpDir);
    assert.ok(!JSON.stringify(data.tcoScenarios).includes("atlas:private/batch.json"), "loadInventory public path strips restricted provenance");
    assert.ok(!JSON.stringify(data.tcoScenarios).includes("eurotax:ch/report.json"), "loadInventory public path strips restricted provenance");
    const html = page(data, new URL("http://127.0.0.1/"));
    assert.ok(!html.includes("catalog:curated/x.json"), "rendered output must not contain restricted provenance");
    assert.ok(html.includes("NEXUS #101"), "public provenance stays visible");
  } finally {
    await rm(tmpDir, { recursive: true, force: true });
  }

  const owner = filterVisibleScenarios([scenario], null, true);
  assert.deepEqual(owner[0].source_ids, [...restrictedIds, ...publicIds], "owner-internal view keeps full provenance");
});

test("negative: mixed public/private scenarios export and render public-only", async () => {
  const cfgs = await sampleConfigIds(4);
  const mixed = [
    await realPublicScenario(),
    { ...injectedScenario(cfgs[1]) },
    { config_id: cfgs[2], label: "neg unmarked B", market: "DE" },
    { config_id: cfgs[3], label: "neg partner C", market: "AT", visibility: "PARTNER_ONLY" },
  ];
  const exported = exportPublicScenarios(mixed);
  assert.deepEqual(exported.map(s => s.label), [mixed[0].label]);
  assert.ok(!JSON.stringify(exported).includes(LEAK_TOKEN));

  const panelHtml = renderTcoScenariosPanel(mixed, true);
  assert.ok(panelHtml.includes(mixed[0].label));
  for (const bad of mixed.slice(1)) assert.ok(!panelHtml.includes(bad.label), `panel leaked ${bad.label}`);

  const cmpHtml = renderComparatorHtml(buildTcoComparison(exportPublicScenarios(mixed), mixed.map(s => `${s.config_id}::${s.market}`)));
  assert.ok(!cmpHtml.includes(LEAK_TOKEN), "comparator must not leak internal scenario");

  const { tmpDir } = await buildRoot(mixed);
  try {
    const data = await loadInventory(tmpDir);
    assert.equal(data.tcoScenarios.length, 1);
    assert.equal(data.counts.tco_scenario_count, 1);
    const html = page(data, new URL("http://127.0.0.1/?tco=scenario"));
    const jsonBlock = html.split('id="tco-scenario-data">')[1].split("</script>")[0];
    const embedded = JSON.parse(jsonBlock);
    assert.equal(embedded.length, 1);
    assert.ok(!html.includes(LEAK_TOKEN), "rendered output must not leak internal scenario");
    assert.ok(!jsonBlock.includes("neg unmarked B"), "embedded JSON must not leak unmarked scenario");
    assert.ok(!jsonBlock.includes("neg partner C"), "embedded JSON must not leak partner scenario");
  } finally {
    await rm(tmpDir, { recursive: true, force: true });
  }
});

test("negative: unknown rights status is excluded from public SQLite lookup", async () => {
  const tmpDir = await makeSqliteRoot([
    ["obs-unknown", "DE", "DE_HSN_TSN", "101101", "VW", "ID.3", "Pro", "UNKNOWN_RIGHTS_CLASSIFICATION", 1],
  ]);
  try {
    const pub = lookupExactNationalCode("101101", tmpDir, false);
    assert.equal(pub.unmatchedRows.length, 0, "unknown rights must not appear in public lookup");
    assert.deepEqual(pub.matchedConfigIds, []);
    const own = lookupExactNationalCode("101101", tmpDir, true);
    assert.equal(own.unmatchedRows.length, 1, "owner view still surfaces the observation");
    assert.ok(!PUBLIC_EXPORT_RIGHTS_ALLOWLIST.has("UNKNOWN_RIGHTS_CLASSIFICATION"));
  } finally {
    await rm(tmpDir, { recursive: true, force: true });
  }
});

test("negative: null rights status is excluded from public SQLite lookup", async () => {
  const tmpDir = await makeSqliteRoot([
    ["obs-null", "DE", "DE_HSN_TSN", "202202", "VW", "ID.4", "Pro", null, 1],
  ]);
  try {
    const pub = lookupExactNationalCode("202202", tmpDir, false);
    assert.equal(pub.unmatchedRows.length, 0, "null rights must not appear in public lookup");
    assert.deepEqual(pub.matchedConfigIds, []);
    const own = lookupExactNationalCode("202202", tmpDir, true);
    assert.equal(own.unmatchedRows.length, 1, "owner view still surfaces the observation");
  } finally {
    await rm(tmpDir, { recursive: true, force: true });
  }
});

test("negative: malformed visibility metadata is rejected by helpers, exports and rendered output", async () => {
  const cfgs = await sampleConfigIds(4);
  const malformed = [
    { ...injectedScenario(cfgs[0]), visibility: 1, label: `${LEAK_TOKEN}_num` },
    { ...injectedScenario(cfgs[1]), visibility: { level: "PUBLIC_ONLY" }, label: `${LEAK_TOKEN}_obj` },
    { ...injectedScenario(cfgs[2]), visibility: "", label: `${LEAK_TOKEN}_empty` },
    { ...injectedScenario(cfgs[3]), visibility: ["PUBLIC_ONLY"], label: `${LEAK_TOKEN}_arr` },
  ];
  for (const s of malformed) assert.equal(isPublicScenario(s), false, `visibility ${JSON.stringify(s.visibility)} must not count as public`);

  const pub = await realPublicScenario();
  const exported = exportPublicScenarios([...malformed, pub]);
  assert.deepEqual(exported.map(s => s.label), [pub.label]);

  const panelHtml = renderTcoScenariosPanel(malformed, true);
  assert.equal(panelHtml, "", "panel must render nothing but leak tokens absent — fail closed");

  const { tmpDir } = await buildRoot([...malformed, pub]);
  try {
    const data = await loadInventory(tmpDir);
    assert.equal(data.tcoScenarios.length, 1);
    assert.ok(!JSON.stringify(data.tcoScenarios).includes(LEAK_TOKEN), "exported data must not contain malformed-visibility scenarios");
    const html = page(data, new URL("http://127.0.0.1/?tco=scenario"));
    const jsonBlock = html.split('id="tco-scenario-data">')[1].split("</script>")[0];
    assert.ok(!jsonBlock.includes(LEAK_TOKEN), "embedded JSON must not contain malformed-visibility scenarios");
    assert.ok(!html.includes(LEAK_TOKEN), "rendered output must not contain malformed-visibility scenarios");
  } finally {
    await rm(tmpDir, { recursive: true, force: true });
  }
});

test("negative: SQLite public_export_allowed=1 with unauthorized rights classification stays hidden in public view", async () => {
  const tmpDir = await mkdtemp(path.join(os.tmpdir(), "carautopsy-fw-neg-sql-"));
  const invDir = await makeInventoryRoot(tmpDir);
  const db = new DatabaseSync(path.join(invDir, "carautopsy.db"));
  db.exec(`
    CREATE TABLE identifier_observations (
      observation_id TEXT PRIMARY KEY, country TEXT, system TEXT, raw_code TEXT,
      code_parts_json TEXT, status TEXT, make TEXT, model TEXT, variant TEXT,
      model_year INTEGER, rights_status TEXT, public_export_allowed INTEGER,
      identity_match_status TEXT, evidence_note TEXT, source_id TEXT, source_url TEXT
    );
    CREATE TABLE configuration_identifier_links (
      observation_id TEXT, config_id TEXT, match_status TEXT
    );
  `);
  const ins = db.prepare(`
    INSERT INTO identifier_observations
    (observation_id, country, system, raw_code, status, make, model, variant, rights_status, public_export_allowed, identity_match_status, source_id)
    VALUES (?, ?, ?, ?, 'OBSERVED', ?, ?, ?, ?, ?, 'UNMATCHED', 'negtest')
  `);
  ins.run("obs-reserved", "DE", "DE_HSN_TSN", "303303", "VW", "ID.7", "Pro", "ALL_RIGHTS_RESERVED", 1);
  ins.run("obs-eurotax", "CH", "CH_TG", "404404", "Tesla", "Model Y", "LR", "EUROTAX_LICENSED", 1);
  ins.run("obs-allow", "DE", "DE_HSN_TSN", "505505", "Renault", "5 E-Tech", "Techno", "CC BY 4.0", 1);
  ins.run("obs-zero", "DE", "DE_HSN_TSN", "606606", "VW", "ID. Buzz", "Pro", "CC BY 4.0", 0);
  db.close();

  try {
    assert.ok(PUBLIC_EXPORT_RIGHTS_ALLOWLIST.has("CC BY 4.0"));
    const pub1 = lookupExactNationalCode("303303", tmpDir, false);
    assert.equal(pub1.unmatchedRows.length, 0, "public_export_allowed=1 + ALL_RIGHTS_RESERVED must stay hidden");
    const pub2 = lookupExactNationalCode("404404", tmpDir, false);
    assert.equal(pub2.unmatchedRows.length, 0, "public_export_allowed=1 + EUROTAX_LICENSED must stay hidden");
    const pub3 = lookupExactNationalCode("505505", tmpDir, false);
    assert.equal(pub3.unmatchedRows.length, 1, "allowlisted rights with flag=1 stays visible");
    const pub4 = lookupExactNationalCode("606606", tmpDir, false);
    assert.equal(pub4.unmatchedRows.length, 0, "flag=0 stays hidden even with allowlisted rights");

    // Exported data: public lookup result never carries the unauthorized classification.
    assert.ok(!JSON.stringify(pub1).includes("ALL_RIGHTS_RESERVED"));
    assert.ok(!JSON.stringify(pub2).includes("EUROTAX_LICENSED"));

    for (const code of ["303303", "404404", "505505"]) {
      const own = lookupExactNationalCode(code, tmpDir, true);
      assert.equal(own.unmatchedRows.length, 1, `owner view keeps observation ${code}`);
    }

    // Rendered output: page over the fixture root via the public loader path.
    const data = await loadInventory(tmpDir);
    const html = page(data, new URL("http://127.0.0.1/?tco=scenario"));
    assert.ok(!html.includes("ALL_RIGHTS_RESERVED"), "rendered output must not surface unauthorized rights classification");
    assert.ok(!html.includes("EUROTAX_LICENSED"), "rendered output must not surface unauthorized rights classification");
    assert.ok(!html.includes("606606"), "flag=0 observation code must not render publicly");
  } finally {
    await rm(tmpDir, { recursive: true, force: true });
  }
});
