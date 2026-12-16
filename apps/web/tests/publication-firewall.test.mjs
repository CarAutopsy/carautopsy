import { buildTcoComparison } from "./engine-comparison.mjs";
import assert from "node:assert/strict";
import { copyFile, mkdir, mkdtemp, readFile, rm, writeFile } from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import { DatabaseSync } from "node:sqlite";
import test from "node:test";
import {
  PUBLIC_EXPORT_RIGHTS_ALLOWLIST,
  ROOT,
  exportPublicScenarios,
  filterRows,
  filterVisibleScenarios,
  isPublicScenario,
  loadInventory,
  lookupExactNationalCode,
} from "../ledger-data.mjs";
import { page, renderTcoScenariosPanel } from "../ledger-preview.mjs";
import { renderComparatorHtml } from "../tco-compare.mjs";

const RESTRICTED_VISIBILITY_CASES = [
  { suffix: "internal", label: "INTERNAL_LEAK_TOKEN", visibility: "INTERNAL" },
  { suffix: "missing", label: "MISSING_VIS_LEAK_TOKEN", omitVisibility: true },
  { suffix: "null", label: "NULL_VIS_LEAK_TOKEN", visibility: null },
  { suffix: "empty", label: "EMPTY_VIS_LEAK_TOKEN", visibility: "" },
  { suffix: "number", label: "NUMBER_VIS_LEAK_TOKEN", visibility: 123 },
  { suffix: "object", label: "OBJECT_VIS_LEAK_TOKEN", visibility: { value: "PUBLIC_ONLY" } },
  { suffix: "unknown", label: "UNKNOWN_VIS_LEAK_TOKEN", visibility: "PARTNER_ONLY" },
];

async function buildAdversarialFixture(mode) {
  const tmpDir = await mkdtemp(path.join(os.tmpdir(), `carautopsy-fw-${mode}-`));
  const invDir = path.join(tmpDir, "data", "inventory");
  await mkdir(invDir, { recursive: true });
  await copyFile(path.join(ROOT, "data", "inventory", "consolidated_vehicle_inventory.json"), path.join(invDir, "consolidated_vehicle_inventory.json"));
  await copyFile(path.join(ROOT, "data", "inventory", "tco_readiness_matrix.json"), path.join(invDir, "tco_readiness_matrix.json"));

  const expandedDoc = JSON.parse(await readFile(path.join(ROOT, "data", "inventory", "ev_tco_scenarios_expanded.json"), "utf8"));
  const invDoc = JSON.parse(await readFile(path.join(invDir, "consolidated_vehicle_inventory.json"), "utf8"));
  const baseScenarios = expandedDoc.scenarios;
  const sampleCfgs = invDoc.configurations.slice(0, RESTRICTED_VISIBILITY_CASES.length);
  const injected = RESTRICTED_VISIBILITY_CASES.map((tc, i) => {
    const base = { ...baseScenarios[i % baseScenarios.length] };
    base.config_id = sampleCfgs[i].config_id;
    base.label = `${tc.label}_${sampleCfgs[i].config_id}`;
    base.market = i % 2 === 0 ? "AT" : "DE";
    if (tc.omitVisibility) {
      delete base.visibility;
    } else {
      base.visibility = tc.visibility;
    }
    return base;
  });

  const targetName = mode === "fallback" ? "ev_tco_scenarios_10.json" : "ev_tco_scenarios_expanded.json";
  const publicSample = baseScenarios.slice(0, 3).map(s => ({ ...s, visibility: "PUBLIC_ONLY" }));
  await writeFile(
    path.join(invDir, targetName),
    JSON.stringify({ schema_version: 1, scenarios_count: publicSample.length + injected.length, scenarios: [...publicSample, ...injected] }, null, 2),
    "utf8"
  );
  return { tmpDir, invDir, invDoc, publicSample, injected };
}

test("scenario visibility helpers strictly allowlist PUBLIC_ONLY and reject restricted or malformed inputs", () => {
  assert.equal(isPublicScenario({ config_id: "a", visibility: "PUBLIC_ONLY" }), true);
  for (const tc of RESTRICTED_VISIBILITY_CASES) {
    const candidate = { config_id: `cfg.${tc.suffix}` };
    if (!tc.omitVisibility) candidate.visibility = tc.visibility;
    assert.equal(isPublicScenario(candidate), false);
  }
  assert.equal(isPublicScenario(null), false);
  assert.equal(isPublicScenario("PUBLIC_ONLY"), false);
  assert.equal(isPublicScenario(["PUBLIC_ONLY"]), false);

  const ids = new Set(["a", ...RESTRICTED_VISIBILITY_CASES.map(c => `cfg.${c.suffix}`)]);
  const pool = [
    { config_id: "a", visibility: "PUBLIC_ONLY" },
    ...RESTRICTED_VISIBILITY_CASES.map(c => (c.omitVisibility ? { config_id: `cfg.${c.suffix}` } : { config_id: `cfg.${c.suffix}`, visibility: c.visibility })),
  ];
  assert.deepEqual(filterVisibleScenarios(pool, ids, false).map(s => s.config_id), ["a"]);
  assert.deepEqual(exportPublicScenarios(pool, ids).map(s => s.config_id), ["a"]);
  assert.equal(filterVisibleScenarios(pool, ids, true).length, pool.length);
});

for (const mode of ["expanded", "fallback"]) {
  test(`publication firewall strips all non-PUBLIC_ONLY scenarios across loading, search, comparator, exports and HTML (${mode})`, async () => {
    const { tmpDir, publicSample, injected } = await buildAdversarialFixture(mode);
    try {
      const data = await loadInventory(tmpDir);
      assert.equal(data.ownerInternal, false);
      assert.equal(data.tcoScenarios.length, publicSample.length);
      assert.equal(data.counts.tco_scenario_count, publicSample.length);
      assert.ok(data.tcoScenarios.every(s => s.visibility === "PUBLIC_ONLY"));

      const html = page(data, new URL("http://127.0.0.1/?tco=scenario"));
      const jsonBlock = html.split('id="tco-scenario-data">')[1].split("</script>")[0];
      const embedded = JSON.parse(jsonBlock);
      assert.equal(embedded.length, publicSample.length);

      for (const bad of injected) {
        assert.ok(!html.includes(bad.label), `Leaked ${bad.label} in HTML (${mode})`);
        assert.ok(!jsonBlock.includes(bad.label), `Leaked ${bad.label} in embedded JSON (${mode})`);
        const row = data.rows.find(r => r.id === bad.config_id);
        assert.ok(row, `Expected config ${bad.config_id}`);
        assert.ok(!(row.tcoScenarios ?? []).some(s => s.label === bad.label), `Leaked into row.tcoScenarios (${mode})`);
        assert.equal(filterRows([row], bad.label).length, 0, `Search matched restricted label (${mode})`);
      }

      // Direct render/export helpers fail closed even if caller passes mixed array
      const panelHtml = renderTcoScenariosPanel([...publicSample, ...injected], true);
      const leakedCmp = renderComparatorHtml(buildTcoComparison(exportPublicScenarios([...publicSample, ...injected]), injected.map(s => `${s.config_id}::${s.market}`)));
      for (const bad of injected) {
        assert.ok(!panelHtml.includes(bad.label));
        assert.ok(!leakedCmp.includes(bad.label));
      }
    } finally {
      await rm(tmpDir, { recursive: true, force: true });
    }
  });
}

test("changing artifact scope metadata OR env flag alone cannot activate ownerInternal on public loader or page", async () => {
  const { tmpDir, invDir, invDoc, publicSample, injected } = await buildAdversarialFixture("expanded");
  const prevEnv = process.env.CARAUTOPSY_OWNER_INTERNAL_PREVIEW;
  try {
    process.env.CARAUTOPSY_OWNER_INTERNAL_PREVIEW = "1";
    invDoc.scope = "RESEARCH_CONSOLIDATED_OWNER_INTERNAL";
    await writeFile(path.join(invDir, "consolidated_vehicle_inventory.json"), JSON.stringify(invDoc), "utf8");

    // Default public loader ignores BOTH tampered inv.scope AND CARAUTOPSY_OWNER_INTERNAL_PREVIEW=1
    const unauthData = await loadInventory(tmpDir);
    assert.equal(unauthData.ownerInternal, false);
    assert.equal(unauthData.tcoScenarios.length, publicSample.length);
    const html = page(unauthData, new URL("http://127.0.0.1/?owner=1&tco=scenario"));
    for (const bad of injected) {
      assert.ok(!html.includes(bad.label));
    }

    // Even if spoofed ownerInternal=true and precomputed row.fields internal lines are passed to page()
    // without explicit trusted { allowOwnerInternal: true }, page() strips leaked fields & scenarios.
    const leakedRow = {
      id: "leak.test.bev",
      make: "Test",
      model: "Leak",
      name: "Leak Test",
      category: "Vehicle configuration",
      status: "Test",
      tcoReady: true,
      tcoScenarios: [injected[0]],
      fields: [
        ["TCO readiness", "TCO_READY_AT (Scenario #AT Verified)"],
        ["5-Year EV Operating + Tax (AT, excl. dep./fin.)", "€99,999 total INTERNAL_LEAK"],
      ],
    };
    const spoofHtml = page(
      { ...unauthData, ownerInternal: true, rows: [leakedRow], tcoScenarios: [...publicSample, ...injected] },
      new URL("http://127.0.0.1/"),
    );
    for (const bad of injected) {
      assert.ok(!spoofHtml.includes(bad.label));
    }
    assert.ok(!spoofHtml.includes("INTERNAL_LEAK"));
    assert.ok(!spoofHtml.includes("Scenario #AT Verified"));
  } finally {
    if (prevEnv === undefined) delete process.env.CARAUTOPSY_OWNER_INTERNAL_PREVIEW;
    else process.env.CARAUTOPSY_OWNER_INTERNAL_PREVIEW = prevEnv;
    await rm(tmpDir, { recursive: true, force: true });
  }
});

test("SQLite lookupExactNationalCode enforces PUBLIC_EXPORT_RIGHTS_ALLOWLIST even if public_export_allowed is 1", async () => {
  const tmpDir = await mkdtemp(path.join(os.tmpdir(), "carautopsy-sqlite-fw-"));
  try {
    const invDir = path.join(tmpDir, "data", "inventory");
    await mkdir(invDir, { recursive: true });
    const db = new DatabaseSync(path.join(invDir, "carautopsy.db"));
    db.exec(`
      CREATE TABLE identifier_observations (
        observation_id TEXT PRIMARY KEY,
        country TEXT,
        system TEXT,
        raw_code TEXT,
        code_parts_json TEXT,
        status TEXT,
        make TEXT,
        model TEXT,
        variant TEXT,
        model_year INTEGER,
        rights_status TEXT,
        public_export_allowed INTEGER,
        identity_match_status TEXT,
        evidence_note TEXT,
        source_id TEXT,
        source_url TEXT
      );
      CREATE TABLE configuration_identifier_links (
        observation_id TEXT,
        config_id TEXT,
        match_status TEXT
      );
    `);
    const insObs = db.prepare(`
      INSERT INTO identifier_observations
      (observation_id, country, system, raw_code, status, make, model, variant, rights_status, public_export_allowed, identity_match_status, source_id)
      VALUES (?, ?, ?, ?, 'OBSERVED', ?, ?, ?, ?, ?, 'UNMATCHED', 'test')
    `);
    insObs.run("obs-allow", "EU", "EU_TYPE_APPROVAL_TVV", "111222", "Renault", "5 E-Tech", "Techno", "CC BY 4.0", 1);
    insObs.run("obs-restricted-flag", "CH", "CH_TG", "333444", "Tesla", "Model Y", "LR", "EUROTAX_RESTRICTED", 1);
    insObs.run("obs-null-rights", "CH", "CH_TG", "555666", "Tesla", "Model 3", "RWD", null, 1);
    insObs.run("obs-disallow-cc", "DE", "DE_HSN_TSN", "777888", "BMW", "iX1", "eDrive20", "CC BY 4.0", 0);
    db.close();

    assert.ok(PUBLIC_EXPORT_RIGHTS_ALLOWLIST.has("CC BY 4.0"));
    assert.equal(lookupExactNationalCode("111222", tmpDir, false).unmatchedRows.length, 1);
    assert.equal(lookupExactNationalCode("333444", tmpDir, false).unmatchedRows.length, 0);
    assert.equal(lookupExactNationalCode("555666", tmpDir, false).unmatchedRows.length, 0);
    assert.equal(lookupExactNationalCode("777888", tmpDir, false).unmatchedRows.length, 0);
    assert.equal(lookupExactNationalCode("333444", tmpDir, true).unmatchedRows.length, 1);
  } finally {
    await rm(tmpDir, { recursive: true, force: true });
  }
});

test("public view strips unauthorized source_ids; owner view keeps them", () => {
  const source_ids = ["catalog:private.json", "NEXUS #101", "atlas:x.json", "NEXUS #316", "102"];
  const scenario = { config_id: "a", visibility: "PUBLIC_ONLY", source_ids };
  assert.deepEqual(exportPublicScenarios([scenario])[0].source_ids, ["NEXUS #101", "102"]);
  assert.deepEqual(filterVisibleScenarios([scenario], null, true)[0].source_ids, source_ids);
  assert.equal(source_ids.length, 5);
});

test("public inventory data carries no internal provenance references", async () => {
  const data = await loadInventory();
  const blob = JSON.stringify(data);
  assert.equal(data.ownerInternal, false);
  assert.doesNotMatch(blob, /(?:atlas|catalog|candidate|curated|eurotax):[\w/]/i);
});
