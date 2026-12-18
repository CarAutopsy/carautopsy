import assert from "node:assert/strict";
import { copyFile, mkdir, mkdtemp, readFile, rm, writeFile } from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import { test } from "node:test";
import {
  SUPPORTED_TCO_MARKETS,
  requireMarket,
  scaleTcoScenarioByMileage,
  buildTcoComparison,
  parseFilterHash,
  parseTcoMarketHash,
  serializeFilterHash,
  scenarioKey,
  filterTcoScenariosByMarket,
  loadInventory,
  filterRows,
  ROOT,
} from "../ledger-data.mjs";
import { renderComparatorHtml, renderMileageButtons, renderMarketFilterButtons, renderTariffControls, renderCostBreakdownBar, scaleTcoScenario, resolveTariffEurPerKwh, parseTcoTariffHash, TCO_MARKET_DEFAULT_TARIFF_EUR_KWH } from "../tco-compare.mjs";
import { renderTcoScenariosPanel, page } from "../ledger-preview.mjs";

const scenarios = JSON.parse(await readFile(new URL("../../../data/inventory/ev_tco_scenarios_10.json", import.meta.url), "utf8")).scenarios;
const expandedScenarios = JSON.parse(await readFile(new URL("../../../data/inventory/ev_tco_scenarios_expanded.json", import.meta.url), "utf8")).scenarios;
const syntheticFixture = JSON.parse(await readFile(new URL("./fixtures/synthetic_tco_scenarios.fixture.json", import.meta.url), "utf8"));
const r5 = scenarios.find(s => s.config_id === "renault.r5.i.techno-150-comfort-range.hatchback.my2026.bev");
// The 10-scenario suite carries exactly one DE pair; the former Tesla Model 3
// Highland DE scenario has been withheld since B009 because its technical
// cells are unsupported (SOURCE_BLOCKED), so tests use the live DE scenario.
const de10 = scenarios.find(s => s.market === "DE");
// Policy: a held/quarantined configuration never appears in either scenario suite.
const heldTesla = "tesla.model-3.highland.standard-rwd.bev";
assert.ok(!scenarios.some(s => s.config_id === heldTesla), "held Tesla Highland scenario must not be published");
assert.ok(!expandedScenarios.some(s => s.config_id === heldTesla), "held Tesla Highland scenario must not be published");
const leaf = scenarios.find(s => s.config_id === "nissan.leaf.gen3-2026.engage.fwd.my2026.bev");
const id3 = scenarios.find(s => s.config_id === "volkswagen.id-3.neo-e3.style-79-kwh.hatchback.my2026.bev");

test("scaleTcoScenarioByMileage baseline 15000 returns exact statutory engine numbers", () => {
  const scaled = scaleTcoScenarioByMileage(r5);
  assert.equal(scaled.energy_5y_eur, 4541.25);
  assert.equal(scaled.operating_5y_excl_list_eur, 13053.45);
  assert.equal(scaled.total_5y_eur, 13053.45);
  assert.equal(scaled.monthly_eur, 217.56);
  assert.equal(scaled.nova_eur, r5.nova_eur);
  assert.equal(scaled.motor_tax_horizon_eur, 1168.2);
  assert.equal(scaled.isUserAssumption, false);
  assert.equal(scaled.provenanceBadge, "draft (AT@1.2.0-draft)");
  assert.equal(scaleTcoScenarioByMileage(r5, 15000).monthly_eur, 217.56);
  // Pure: input scenario is never mutated
  assert.equal(r5.annual_km, undefined);
});

test("scaleTcoScenarioByMileage exact cent math at 10k / 20k / custom 12k", () => {
  const at10k = scaleTcoScenarioByMileage(r5, 10000);
  assert.equal(at10k.energy_5y_eur, 3027.5);
  assert.equal(at10k.tyres_5y_eur, 1333.33);
  assert.equal(at10k.operating_5y_excl_list_eur, 10873.03);
  assert.equal(at10k.total_5y_eur, 10873.03);
  assert.equal(at10k.monthly_eur, 181.22);
  assert.equal(at10k.nova_eur, r5.nova_eur);
  assert.equal(at10k.motor_tax_horizon_eur, 1168.2);
  assert.equal(at10k.isUserAssumption, true);
  assert.equal(at10k.provenanceBadge, "USER_ASSUMPTION (energy and tyres scaled to 10000 km/yr; draft statutory pack)");

  const at20k = scaleTcoScenarioByMileage(r5, 20000);
  assert.equal(at20k.energy_5y_eur, 6055);
  assert.equal(at20k.tyres_5y_eur, 2666.67);
  assert.equal(at20k.operating_5y_excl_list_eur, 15233.87);
  assert.equal(at20k.total_5y_eur, 15233.87);
  assert.equal(at20k.monthly_eur, 253.9);
  assert.equal(at20k.isUserAssumption, true);

  const at12k = scaleTcoScenarioByMileage(r5, 12000);
  assert.equal(at12k.energy_5y_eur, 3633);
  assert.equal(at12k.tyres_5y_eur, 1600);
  assert.equal(at12k.operating_5y_excl_list_eur, 11745.2);
  assert.equal(at12k.monthly_eur, 195.75);

  // The DE pair has 0 motor tax and keeps exact static fees at 20k; energy and
  // tyres scale linearly with distance (engine wh/km and km / interval formulas).
  const deRatio = 20000 / 15000;
  const de20k = scaleTcoScenarioByMileage(de10, 20000);
  assert.equal(de20k.energy_5y_eur, Math.round(de10.energy_5y_eur * deRatio * 100) / 100);
  assert.equal(de20k.tyres_5y_eur, Math.round(de10.tyres_5y_eur * deRatio * 100) / 100);
  assert.equal(de20k.motor_tax_horizon_eur, 0);
  assert.equal(de20k.maintenance_5y_eur, de10.maintenance_5y_eur);
  assert.equal(de20k.insurance_5y_eur, de10.insurance_5y_eur);
  assert.equal(de20k.inspection_5y_eur, de10.inspection_5y_eur);
  const deOperating = Math.round((de20k.motor_tax_horizon_eur + de20k.energy_5y_eur + de20k.maintenance_5y_eur
    + de20k.insurance_5y_eur + de20k.tyres_5y_eur + de20k.inspection_5y_eur) * 100) / 100;
  assert.equal(de20k.operating_5y_excl_list_eur, deOperating);
  assert.equal(de20k.monthly_eur, Math.round(deOperating / 60 * 100) / 100);
  assert.equal(de20k.provenanceBadge, "USER_ASSUMPTION (energy and tyres scaled to 20000 km/yr; draft statutory pack)");
  assert.equal(r5.energy_5y_eur, 4541.25);
});

test("tyres scale with distance like the engine's linear km formula", () => {
  // The engine computes tyres = km / replacement_interval_km * cost, i.e.
  // exactly linear in annual distance; the client-side estimate must apply
  // the same ratio instead of freezing tyres at the baseline value.
  for (const km of [1000, 10000, 12000, 20000, 100000]) {
    const scaled = scaleTcoScenarioByMileage(r5, km);
    const expected = Math.round(r5.tyres_5y_eur * (km / 15000) * 100) / 100;
    assert.equal(scaled.tyres_5y_eur, expected, `tyres at ${km} km/yr`);
    const sum = Math.round((r5.motor_tax_horizon_eur + scaled.energy_5y_eur + r5.maintenance_5y_eur
      + r5.insurance_5y_eur + scaled.tyres_5y_eur + r5.inspection_5y_eur) * 100) / 100;
    assert.equal(scaled.operating_5y_excl_list_eur, sum, `operating at ${km} km/yr must include the scaled tyres`);
    assert.equal(scaled.total_5y_eur, scaled.operating_5y_excl_list_eur);
    assert.ok(!scaled.provenanceBadge.includes("NOT rescaled"), "badge must not claim tyres stay unscaled");
  }
  // Baseline keeps the exact engine numbers, tyres included.
  const baseline = scaleTcoScenarioByMileage(r5);
  assert.equal(baseline.tyres_5y_eur, r5.tyres_5y_eur);
});


test("scaleTcoScenarioByMileage invalid mileage fails safely back to baseline", () => {
  for (const bad of [undefined, null, NaN, Infinity, -5000, 0, 999, 100001, "20000", {}]) {
    const scaled = scaleTcoScenarioByMileage(r5, bad);
    assert.equal(scaled.annual_km, 15000);
    assert.equal(scaled.isUserAssumption, false);
    assert.equal(scaled.energy_5y_eur, 4541.25);
    assert.equal(scaled.total_5y_eur, 13053.45);
    assert.equal(scaled.monthly_eur, 217.56);
  }
  assert.equal(scaleTcoScenarioByMileage(r5, 1000).isUserAssumption, true);
  assert.equal(scaleTcoScenarioByMileage(r5, 100000).isUserAssumption, true);
});

test("renderMarketFilterButtons normalizes lowercase/whitespace scenario markets before counting", () => {
  const mixed = [
    { market: "at" }, { market: " AT " }, { market: "de" }, { market: " de " },
    { market: "CH" }, { market: "" }, {},
  ];
  const html = renderMarketFilterButtons("", mixed);
  assert.ok(html.includes("All (7)"));
  assert.ok(html.includes("Austria (AT) (2)"));
  assert.ok(html.includes("Germany (DE) (2)"));

  // activeMarket is normalized too: " de " activates the DE button
  const activeDe = renderMarketFilterButtons(" de ", mixed);
  assert.ok(activeDe.includes('class="mkt-btn active" data-market="DE" aria-pressed="true"'));
  assert.ok(!activeDe.includes('data-market="AT" aria-pressed="true"'));

  // Canonical uppercase data keeps identical counts
  const canonical = renderMarketFilterButtons("AT", [{ market: "AT" }, { market: "AT" }, { market: "DE" }]);
  assert.ok(canonical.includes("Austria (AT) (2)"));
  assert.ok(canonical.includes("Germany (DE) (1)"));
  assert.ok(canonical.includes('class="mkt-btn active" data-market="AT"'));
});

test("scaleTcoScenarioByMileage fails closed on missing/NaN/non-numeric cost fields", () => {
  const requiredFields = [
    "energy_5y_eur", "tyres_5y_eur", "motor_tax_horizon_eur",
    "maintenance_5y_eur", "insurance_5y_eur", "inspection_5y_eur",
  ];
  for (const field of requiredFields) {
    for (const bad of [undefined, null, NaN, Infinity, "1234.5", true, {}]) {
      const broken = { ...r5, [field]: bad };
      for (const km of [15000, 20000]) {
        assert.throws(
          () => scaleTcoScenarioByMileage(broken, km),
          new RegExp(`missing or non-finite ${field}`),
          `${field}=${String(bad)} at ${km} km/yr must throw, not produce NaN`
        );
      }
    }
    const missing = { ...r5 };
    delete missing[field];
    assert.throws(() => scaleTcoScenarioByMileage(missing, 20000), new RegExp(`missing or non-finite ${field}`));
  }
  // A fully numeric scenario still scales cleanly (guard is not over-broad)
  assert.equal(scaleTcoScenarioByMileage(r5, 20000).monthly_eur, 253.9);
});

test("buildTcoComparison selects at most 3 in selection order and computes deltas vs cheapest", () => {
  const cmp = buildTcoComparison(scenarios, [de10.config_id, r5.config_id, leaf.config_id, id3.config_id]);
  assert.equal(cmp.rows.length, 3);
  assert.deepEqual(cmp.rows.map(r => r.config_id), [de10.config_id, r5.config_id, leaf.config_id]);
  assert.equal(cmp.summary.count, 3);
  assert.equal(cmp.isUserAssumption, false);

  // Deltas are exactly recomputed from each row's own total vs the cheapest row.
  const cheapest = cmp.rows.reduce((a, b) => (b.monthly_eur < a.monthly_eur ? b : a));
  assert.equal(cmp.summary.cheapestConfigId, cheapest.config_id);
  assert.equal(cmp.summary.cheapestMonthlyEur, cheapest.monthly_eur);
  for (const row of cmp.rows) {
    assert.equal(row.deltaMonthlyEur, Math.round((row.monthly_eur - cheapest.monthly_eur) * 100) / 100);
    assert.equal(row.delta5yEur, Math.round((row.total_5y_eur - cheapest.total_5y_eur) * 100) / 100);
    assert.equal(row.isLowestMonthly, row.monthly_eur === cheapest.monthly_eur);
  }

  // Duplicate ids are ignored; unknown ids are skipped
  const dedup = buildTcoComparison(scenarios, [r5.config_id, r5.config_id, "does.not.exist", leaf.config_id]);
  assert.deepEqual(dedup.rows.map(r => r.config_id), [r5.config_id, leaf.config_id]);

  // Empty selection
  const empty = buildTcoComparison(scenarios, []);
  assert.deepEqual(empty.rows, []);
  assert.equal(empty.summary.count, 0);
  assert.equal(empty.summary.cheapestConfigId, null);
});

test("buildTcoComparison deltas recomputed cleanly at 20000 km/yr", () => {
  const cmp = buildTcoComparison(scenarios, [de10.config_id, r5.config_id, leaf.config_id], 20000);
  assert.equal(cmp.annualKm, 20000);
  assert.equal(cmp.isUserAssumption, true);
  const cheapest = cmp.rows.reduce((a, b) => (b.monthly_eur < a.monthly_eur ? b : a));
  assert.equal(cmp.summary.cheapestConfigId, cheapest.config_id);
  assert.equal(cmp.summary.cheapestMonthlyEur, cheapest.monthly_eur);
  const r5Row = cmp.rows.find(r => r.config_id === r5.config_id);
  // r5 at 20k: scaled energy/tyres + static tax/maintenance/insurance/inspection.
  const ratio = 20000 / 15000;
  const r5Energy = Math.round(r5.energy_5y_eur * ratio * 100) / 100;
  const r5Tyres = Math.round(r5.tyres_5y_eur * ratio * 100) / 100;
  const r5Operating = Math.round((r5.motor_tax_horizon_eur + r5Energy + r5.maintenance_5y_eur
    + r5.insurance_5y_eur + r5Tyres + r5.inspection_5y_eur) * 100) / 100;
  assert.equal(r5Row.monthly_eur, Math.round(r5Operating / 60 * 100) / 100);
  assert.equal(r5Row.deltaMonthlyEur, Math.round((r5Row.monthly_eur - cheapest.monthly_eur) * 100) / 100);
  assert.equal(r5Row.delta5yEur, Math.round((r5Row.total_5y_eur - cheapest.total_5y_eur) * 100) / 100);
  assert.equal(r5Row.isUserAssumption, true);
  assert.equal(buildTcoComparison(scenarios, [r5.config_id], -1).annualKm, 15000);
});

test("parseFilterHash / serializeFilterHash deterministic round-trip", () => {
  const state = {
    make: "Tesla", segment: "European commercial", powertrain: "BEV",
    tcoFilter: "scenario", q: "Model Y & more", compare: "a.bev,b.bev", km: "20000",
  };
  const hash = serializeFilterHash(state);
  assert.ok(hash.startsWith("#"));
  assert.deepEqual(parseFilterHash(hash), state);
  assert.equal(serializeFilterHash(parseFilterHash(hash)), hash);

  assert.equal(serializeFilterHash({}), "");
  assert.deepEqual(parseFilterHash(""), { make: "", segment: "", powertrain: "", tcoFilter: "", q: "", compare: "", km: "" });
  assert.deepEqual(parseFilterHash("#"), parseFilterHash(""));
  assert.deepEqual(parseFilterHash(null), parseFilterHash(""));

  const parsed = parseFilterHash("#unknown=1&make=Tesla&km=10000");
  assert.equal(parsed.make, "Tesla");
  assert.equal(parsed.km, "10000");
  assert.equal("unknown" in parsed, false);
  assert.deepEqual(parseFilterHash("make=Tesla"), parseFilterHash("#make=Tesla"));

  assert.equal(serializeFilterHash({ compare: ["a.bev", "b.bev"], make: "" }), "#compare=a.bev%2Cb.bev");
  assert.equal(serializeFilterHash({ q: "  " }), "");
});

test("renderComparatorHtml smoke: UTF-8 EUR/dot, cost-scope disclosure, escaping, empty state", () => {
  const ids = [de10.config_id, r5.config_id];
  const cmpBaseline = buildTcoComparison(scenarios, ids, 15000);
  const baseline = renderComparatorHtml(cmpBaseline);
  assert.ok(baseline.includes("draft (AT@1.2.0-draft)"));
  assert.ok(baseline.includes("draft (DE@0.1.0-draft)"));
  assert.ok(!baseline.includes("USER_ASSUMPTION"));
  const money = v => `€${Number(v).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
  for (const row of cmpBaseline.rows) {
    assert.ok(baseline.includes(money(row.monthly_eur)), `rendered monthly for ${row.config_id}`);
  }
  assert.ok(baseline.includes("Delta vs Best"));
  assert.ok(baseline.includes("Best monthly (Op.+Tax)"));
  assert.ok(baseline.includes("5y Op. + Tax (excl. dep./fin.)"));
  assert.ok(baseline.includes("Monthly Op. + Tax"));
  assert.ok(baseline.includes("excludes vehicle purchase price, depreciation, and financing"));
  assert.ok(baseline.includes("€217.56"));
  assert.ok(baseline.includes(" · "));

  const scaled = renderComparatorHtml(buildTcoComparison(scenarios, ids, 20000));
  assert.ok(scaled.includes("USER_ASSUMPTION"));
  assert.ok(scaled.includes("energy and tyres scaled to 20000 km/yr"));
  assert.ok(scaled.includes("20,000 km/yr"));
  assert.ok(scaled.includes("€253.90"));

  const hostile = { ...r5, label: "<script>alert(1)</script>", country_pack_status: "<b>x</b>" };
  const html = renderComparatorHtml(buildTcoComparison([hostile], [hostile.config_id], 10000));
  assert.ok(!html.includes("<script>"));
  assert.ok(html.includes("&lt;script&gt;"));

  assert.ok(renderComparatorHtml(buildTcoComparison(scenarios, [])).includes("excludes vehicle purchase price, depreciation, and financing"));

  const buttons = renderMileageButtons(20000);
  assert.equal((buttons.match(/km-btn/g) ?? []).length, 3);
  assert.ok(buttons.includes('data-km="10000"'));
  assert.ok(buttons.includes('data-km="15000"'));
  assert.ok(buttons.includes('class="km-btn active" data-km="20000"'));
  assert.ok(buttons.includes("15,000 km/yr baseline"));
});

test("preview page wires comparator, checkboxes, hash script without starting a server", async () => {
  const panel = renderTcoScenariosPanel(expandedScenarios, true);
  assert.equal((panel.match(/cmp-toggle/g) ?? []).length, 20);
  assert.ok(panel.includes(`data-config-id="${r5.config_id}"`));
  assert.ok(panel.includes(`data-scenario-key="${r5.config_id}::AT"`));
  assert.ok(panel.includes('id="tco-market-filter"'));
  assert.ok(panel.includes("Austria (AT)"));
  assert.ok(panel.includes("Germany (DE)"));
  assert.ok(panel.includes("excludes vehicle purchase price, depreciation, and financing"));

  const data = await loadInventory();
  assert.equal(data.tcoScenarioSource, "expanded");
  const html = page(data, new URL("http://127.0.0.1/?tco=scenario"));
  assert.ok(html.includes('id="tco-comparator"'));
  assert.ok(html.includes("Side-by-Side EV Operating &amp; Tax Cost Comparator"));
  assert.ok(html.includes("Purchase price, depreciation, and financing are excluded"));
  assert.ok(html.includes('id="tco-mileage"'));
  assert.ok(html.includes('id="tco-market-filter"'));
  assert.ok(html.includes('id="tco-comparator-body"'));
  assert.ok(html.includes('type="application/json" id="tco-scenario-data"'));
  assert.ok(html.includes('type="module"'));
  assert.ok(html.includes('from "/tco-compare.mjs"'));
  assert.ok(html.includes("parseFilterHash(location.hash)"));
  assert.ok(html.includes("parseTcoMarketHash(location.hash)"));
  assert.ok(html.includes(`class="cmp-toggle" data-config-id="${r5.config_id}" data-scenario-key="${r5.config_id}::AT"`));

  const jsonBlock = html.split('id="tco-scenario-data">')[1].split("</script>")[0];
  assert.ok(!jsonBlock.includes("<"));
  // Stronger than a fixed count: every embedded scenario is unique, comes from
  // the live expanded suite, and respects live evidence holds (no quarantined
  // or held configuration is ever embedded in the comparator payload).
  const embedded = JSON.parse(jsonBlock);
  assert.deepEqual(embedded, expandedScenarios);
  assert.equal(new Set(embedded.map(s => `${s.config_id}::${s.market}`)).size, embedded.length);
  const inventory = JSON.parse(await readFile(path.join(ROOT, "data/inventory/consolidated_vehicle_inventory.json"), "utf8"));
  const holds = JSON.parse(await readFile(path.join(ROOT, "data/inventory/research_europe_ii/tco_holds.json"), "utf8"));
  const byId = new Map(inventory.configurations.map(c => [c.config_id, c]));
  for (const s of embedded) {
    assert.ok(["AT", "DE"].includes(s.market), `${s.config_id} market`);
    const cfg = byId.get(s.config_id);
    assert.ok(cfg, `${s.config_id} exists in inventory`);
    assert.equal(cfg.identity_status, "RESOLVED_CONFIGURATION", s.config_id);
    assert.equal((cfg.quarantine_notices ?? []).length, 0, `${s.config_id} is quarantined but embedded`);
    assert.equal(holds[s.config_id], undefined, `${s.config_id} is held but embedded`);
  }
});

test("expanded 20-scenario multi-market comparison, market filter & near-ready filter", async () => {
  const atScenarios = filterTcoScenariosByMarket(expandedScenarios, "AT");
  const deScenarios = filterTcoScenariosByMarket(expandedScenarios, "DE");
  assert.equal(expandedScenarios.length, 20);
  assert.equal(atScenarios.length + deScenarios.length, 20);
  assert.equal(parseTcoMarketHash("#make=Tesla&tcoMarket=DE"), "DE");
  assert.equal(parseTcoMarketHash("#tcoMarket=INVALID"), "");

  // Multi-market AT vs DE side-by-side comparison using active expanded scenarios
  const selectedKeys = [scenarioKey(atScenarios[0]), scenarioKey(deScenarios[0]), scenarioKey(deScenarios[1])];
  const cmp = buildTcoComparison(expandedScenarios, selectedKeys, 15000);
  assert.equal(cmp.rows.length, 3);
  assert.deepEqual(cmp.rows.map(r => scenarioKey(r)), selectedKeys);
  const marketBtns = renderMarketFilterButtons("DE", expandedScenarios);
  assert.ok(marketBtns.includes('class="mkt-btn active" data-market="DE"'));

  const data = await loadInventory();
  const nearReadyRows = filterRows(data.rows, "", "", "", "", "near-ready");
  assert.equal(nearReadyRows.length, data.counts.tco_near_ready_count);
  assert.ok(nearReadyRows.every(r => r.tcoNearReady && r.tcoNearReady.missing_count >= 1));
  const nrPage = page(data, new URL("http://127.0.0.1/?tco=near-ready"));
  assert.ok(nrPage.includes("Near TCO-ready blocker"));
});

test("10-scenario fallback loads cleanly when expanded scenarios file is absent", async () => {
  const tmpDir = await mkdtemp(path.join(os.tmpdir(), "carautopsy-fallback10-"));
  try {
    const invDir = path.join(tmpDir, "data", "inventory");
    await mkdir(invDir, { recursive: true });
    for (const fname of ["consolidated_vehicle_inventory.json", "tco_readiness_matrix.json", "ev_tco_scenarios_10.json"]) {
      await copyFile(path.join(ROOT, "data", "inventory", fname), path.join(invDir, fname));
    }
    const fallbackData = await loadInventory(tmpDir);
    assert.equal(fallbackData.tcoScenarioSource, "fallback_10");
    assert.equal(fallbackData.tcoScenarios.length, 9);
    assert.equal(fallbackData.counts.tco_scenario_count, 9);
    const html = page(fallbackData, new URL("http://127.0.0.1/?tco=scenario"));
    assert.ok(html.includes("First 9 Evidence-Supported European EV Operating &amp; Tax Cost Scenarios"));
  } finally {
    await rm(tmpDir, { recursive: true, force: true });
  }
});

test("explicit market identity guard rejects missing/unsupported markets and ambiguous bare IDs", () => {
  assert.equal(syntheticFixture.fixture_classification, "SYNTHETIC_TEST_FIXTURE_ONLY");
  assert.equal(syntheticFixture.customer_facing, false);
  assert.deepEqual(SUPPORTED_TCO_MARKETS, ["AT", "DE"]);

  const [synAt, synDe] = syntheticFixture.scenarios;
  const [missingMkt, unsupportedMkt] = syntheticFixture.invalid_market_cases;

  assert.equal(requireMarket(" at "), "AT");
  assert.throws(() => requireMarket(undefined), /Missing or unsupported TCO market identity/);
  assert.throws(() => requireMarket(""), /Missing or unsupported TCO market identity/);
  assert.throws(() => requireMarket("CH"), /Missing or unsupported TCO market identity/);

  assert.throws(() => scenarioKey(missingMkt), /Missing or unsupported TCO market identity/);
  assert.throws(() => scenarioKey(unsupportedMkt), /Missing or unsupported TCO market identity/);
  assert.throws(() => filterTcoScenariosByMarket([synAt, missingMkt]), /Missing or unsupported TCO market identity/);
  assert.throws(() => filterTcoScenariosByMarket([synAt], "CH"), /Missing or unsupported TCO market identity/);
  assert.throws(() => scaleTcoScenarioByMileage(missingMkt, 15000), /Missing or unsupported TCO market identity/);

  // Bare dual-market config_id MUST NOT silently select AT; requires explicit ::AT or ::DE
  const ambiguous = buildTcoComparison([synAt, synDe], ["synthetic.demo-ev.dual-market.bev"], 15000);
  assert.equal(ambiguous.rows.length, 0);
  assert.deepEqual(ambiguous.ambiguousIds, ["synthetic.demo-ev.dual-market.bev"]);
  const ambiguousHtml = renderComparatorHtml(ambiguous);
  assert.ok(ambiguousHtml.includes("Ambiguous bare selection skipped"));
  assert.ok(ambiguousHtml.includes("select an explicit Austria (AT) or Germany (DE) scenario checkbox"));

  // Explicit ::AT and ::DE compare cleanly side-by-side
  const disambiguated = buildTcoComparison(
    [synAt, synDe],
    ["synthetic.demo-ev.dual-market.bev::AT", "synthetic.demo-ev.dual-market.bev::DE"],
    15000
  );
  assert.equal(disambiguated.rows.length, 2);
  assert.deepEqual(disambiguated.ambiguousIds, []);
  assert.deepEqual(disambiguated.rows.map(r => scenarioKey(r)), [
    "synthetic.demo-ev.dual-market.bev::AT",
    "synthetic.demo-ev.dual-market.bev::DE",
  ]);
});

test("UTF-8 integrity check: zero mojibake across web sources and rendered HTML", async () => {
  const mojibakeTokens = [
    "\u0393\u00e9\u00bc",
    "\u252c\u2556",
    "\u252c\u00d1",
    "\u0393\u00c7\u00f6",
    "\u0393\u00c7\u00aa",
    "\u00c3\u00a2",
    "\ufffd",
  ];
  for (const rel of ["apps/web/tco-compare.mjs", "apps/web/ledger-preview.mjs", "apps/web/ledger-data.mjs", "apps/web/tests/ledger-preview.test.mjs"]) {
    const content = await readFile(path.join(ROOT, rel), "utf8");
    for (const token of mojibakeTokens) {
      assert.equal(content.includes(token), false, `${rel} contains UTF-8 mojibake token ${token}`);
    }
  }
  const data = await loadInventory();
  const fullHtml = page(data, new URL("http://127.0.0.1/?tco=scenario"));
  assert.ok(fullHtml.includes("€"));
  assert.ok(fullHtml.includes("·"));
  assert.ok(fullHtml.includes("—"));
  for (const token of mojibakeTokens) {
    assert.equal(fullHtml.includes(token), false, `Rendered HTML contains mojibake token ${token}`);
  }
});

test("cost per km is computed in cents from operating cost over annual_km * 5", () => {
  const baseline = scaleTcoScenario(r5);
  assert.equal(baseline.cost_per_km_eur, 0.17); // 13053.45 / 75000 = 0.174046 → 0.17
  const at20k = scaleTcoScenario(r5, { annualKm: 20000 });
  assert.equal(at20k.cost_per_km_eur, 0.15); // 15233.87 / 100000 → 0.15
  const cmp = buildTcoComparison(scenarios, [r5.config_id, de10.config_id], 15000);
  for (const row of cmp.rows) {
    assert.equal(row.cost_per_km_eur, Math.round(row.operating_5y_excl_list_eur / (row.annual_km * 5) * 100) / 100);
    assert.ok(Number.isFinite(row.cost_per_km_eur));
  }
  const html = renderComparatorHtml(cmp);
  assert.ok(html.includes("<th class=\"num\">€/km</th>"));
  assert.ok(html.includes("€0.17/km"));
});

test("cost-breakdown bar renders accessible pure-CSS segments that sum to 100%", () => {
  const scaled = scaleTcoScenario(r5);
  const bar = renderCostBreakdownBar(scaled);
  assert.ok(bar.includes('class="cost-bar" role="img"'));
  assert.ok(bar.includes("aria-label=\"5-year cost breakdown: Tax €1,168.20, Energy €4,541.25, Tyres €2,000.00, Maintenance+Insurance+Inspection €5,344.00 (total €13,053.45)\""));
  for (const key of ["cb-tax", "cb-energy", "cb-tyres", "cb-other"]) {
    assert.ok(bar.includes(`cb-seg ${key}`));
  }
  const widths = [...bar.matchAll(/width:([\d.]+)%/g)].map(m => Number(m[1]));
  assert.equal(widths.length, 4);
  assert.ok(Math.abs(widths.reduce((a, b) => a + b, 0) - 100) < 0.05);
  assert.ok(!bar.includes("NaN"));
  assert.ok(bar.includes('aria-hidden="true"'));

  // Zero-total scenario must not divide by zero or emit NaN widths
  const zero = scaleTcoScenario({ ...r5, energy_5y_eur: 0, tyres_5y_eur: 0, motor_tax_horizon_eur: 0, maintenance_5y_eur: 0, insurance_5y_eur: 0, inspection_5y_eur: 0, operating_5y_excl_list_eur: 0, total_5y_eur: 0, monthly_eur: 0 });
  const zeroBar = renderCostBreakdownBar(zero);
  assert.ok(!zeroBar.includes("NaN"));
  assert.ok(zeroBar.includes("width:0.00%"));

  const html = renderComparatorHtml(buildTcoComparison(scenarios, [r5.config_id], 15000));
  assert.ok(html.includes('class="cost-bar"'));
  assert.ok(html.includes("cb-legend"));
  assert.ok(!html.includes("no-print"));
});

test("scaleTcoScenario tariff adjustment scales energy against the baseline tariff", () => {
  assert.deepEqual(TCO_MARKET_DEFAULT_TARIFF_EUR_KWH, { AT: 0.35, DE: 0.3618 });
  // AT baseline 0.35 → 0.70 doubles energy, exact cents
  const doubled = scaleTcoScenario(r5, { tariffEurPerKwh: 0.7 });
  assert.equal(doubled.energy_5y_eur, 9082.5);
  assert.equal(doubled.operating_5y_excl_list_eur, 17594.7);
  assert.equal(doubled.total_5y_eur, 17594.7);
  assert.equal(doubled.monthly_eur, 293.25);
  assert.equal(doubled.cost_per_km_eur, 0.23);
  assert.equal(doubled.tariff_eur_kwh, 0.7);
  assert.equal(doubled.baseline_tariff_eur_kwh, 0.35);
  assert.equal(doubled.isUserAssumption, true);
  assert.ok(doubled.provenanceBadge.startsWith("USER_ASSUMPTION ("));
  assert.ok(doubled.provenanceBadge.includes("electricity tariff €0.70/kWh vs baseline €0.35/kWh"));
  assert.equal(doubled.motor_tax_horizon_eur, r5.motor_tax_horizon_eur);
  assert.equal(doubled.tyres_5y_eur, r5.tyres_5y_eur);
  assert.equal(r5.energy_5y_eur, 4541.25); // pure

  // Numeric strings are accepted; tariff equal to baseline is a no-op
  assert.deepEqual(scaleTcoScenario(r5, { tariffEurPerKwh: "0.70" }), doubled);
  const same = scaleTcoScenario(r5, { tariffEurPerKwh: 0.35 });
  assert.equal(same.energy_5y_eur, 4541.25);
  assert.equal(same.isUserAssumption, false);

  // Scenario-provided baseline overrides the market default
  const customBase = scaleTcoScenario({ ...r5, electricity_tariff_eur_kwh: 0.5 }, { tariffEurPerKwh: 0.25 });
  assert.equal(customBase.baseline_tariff_eur_kwh, 0.5);
  assert.equal(customBase.energy_5y_eur, 2270.63);
  assert.equal(customBase.operating_5y_excl_list_eur, 10782.83);

  // DE market default 0.3618
  const de = scaleTcoScenario(de10, { tariffEurPerKwh: 0.7236 });
  assert.equal(de.baseline_tariff_eur_kwh, 0.3618);
  assert.equal(de.energy_5y_eur, Math.round(de10.energy_5y_eur * 2 * 100) / 100);

  // Combined mileage + tariff: both scale energy, badge names both assumptions
  const both = scaleTcoScenario(r5, { annualKm: 20000, tariffEurPerKwh: 0.7 });
  assert.equal(both.energy_5y_eur, 12110);
  assert.equal(both.tyres_5y_eur, 2666.67);
  assert.ok(both.provenanceBadge.includes("energy and tyres scaled to 20000 km/yr"));
  assert.ok(both.provenanceBadge.includes("electricity tariff €0.70/kWh"));
  assert.equal(both.isUserAssumption, true);
});

test("invalid or missing tariff fails closed to the exact baseline (no NaN)", () => {
  const baseline = scaleTcoScenario(r5);
  for (const bad of [undefined, null, "", "   ", NaN, 0, -0.5, Infinity, "abc", {}, true]) {
    assert.equal(resolveTariffEurPerKwh(bad), null, `resolveTariffEurPerKwh(${String(bad)})`);
    const scaled = scaleTcoScenario(r5, { tariffEurPerKwh: bad });
    assert.deepEqual(scaled, baseline, `tariff ${String(bad)} must keep exact baseline numbers`);
    assert.equal(scaled.energy_5y_eur, 4541.25);
    assert.equal(scaled.isUserAssumption, false);
  }
  // Backward compatibility: mileage-only wrapper and options form agree exactly
  assert.deepEqual(scaleTcoScenarioByMileage(r5, 20000), scaleTcoScenario(r5, { annualKm: 20000 }));
  assert.deepEqual(scaleTcoScenarioByMileage(r5), scaleTcoScenario(r5));
  assert.deepEqual(scaleTcoScenarioByMileage(r5, null), scaleTcoScenario(r5, { annualKm: null, tariffEurPerKwh: null }));
});

test("buildTcoComparison and renderComparatorHtml carry the tariff assumption", () => {
  const cmp = buildTcoComparison(scenarios, [r5.config_id], 15000, 0.7);
  assert.equal(cmp.tariffEurPerKwh, 0.7);
  assert.equal(cmp.isUserAssumption, true);
  assert.equal(cmp.summary.isUserAssumption, true);
  assert.equal(cmp.rows[0].monthly_eur, 293.25);
  const html = renderComparatorHtml(cmp);
  assert.ok(html.includes("USER_ASSUMPTION"));
  assert.ok(html.includes("electricity tariff adjusted from the scenario/market baseline"));
  assert.ok(html.includes("statutory motor tax and NoVA left untouched"));
  // Invalid tariff argument keeps the baseline comparison untouched
  const invalid = buildTcoComparison(scenarios, [r5.config_id], 15000, -1);
  assert.equal(invalid.isUserAssumption, false);
  assert.equal(invalid.tariffEurPerKwh, null);
  assert.equal(invalid.rows[0].monthly_eur, 217.56);
});

test("parseTcoTariffHash and renderTariffControls expose an accessible tariff UI", () => {
  assert.equal(parseTcoTariffHash("#tariff=0.4"), 0.4);
  assert.equal(parseTcoTariffHash("#make=Tesla&tariff=0.45&km=20000"), 0.45);
  assert.equal(parseTcoTariffHash("tariff=0.3"), 0.3);
  for (const bad of ["", "#", "#tariff=", "#tariff=abc", "#tariff=0", "#tariff=-1", "#tariff=NaN", null]) {
    assert.equal(parseTcoTariffHash(bad), null, `parseTcoTariffHash(${String(bad)})`);
  }
  const controls = renderTariffControls(null);
  assert.ok(controls.includes('id="tco-tariff-input"'));
  assert.ok(controls.includes('type="number"'));
  assert.ok(controls.includes('aria-label="Custom electricity tariff in euro per kWh (leave empty for baseline)"'));
  const buttons = controls.match(/<button[^>]*>/g) ?? [];
  assert.equal(buttons.length, 3); // baseline + 2 presets
  for (const btn of buttons) {
    assert.ok(btn.includes('type="button"'));
    assert.ok(/aria-pressed="(true|false)"/.test(btn));
  }
  assert.equal(buttons.filter(b => b.includes('aria-pressed="true"')).length, 1);
  assert.ok(controls.includes('class="tariff-btn active" data-tariff="" aria-pressed="true"'));
  const active = renderTariffControls(0.3);
  assert.ok(active.includes('class="tariff-btn active" data-tariff="0.3" aria-pressed="true"'));
  assert.ok(active.includes('value="0.3"'));
  assert.ok(renderTariffControls(-5).includes('class="tariff-btn active" data-tariff=""'));
});

test("clear-selection button and tariff controls are wired in the page and client script", async () => {
  const data = await loadInventory();
  const html = page(data, new URL("http://127.0.0.1/?tco=scenario"));
  assert.ok(html.includes('<button type="button" id="tco-clear-selection" class="clear-selection" disabled>Clear selection</button>'));
  assert.ok(html.includes('id="tco-tariff" role="group" aria-label="Electricity tariff adjustment"'));
  assert.ok(html.includes('id="tco-tariff-input"'));
  assert.ok(html.includes('document.getElementById("tco-clear-selection")'));
  assert.ok(html.includes('document.getElementById("tco-tariff")'));
  assert.ok(html.includes("parseTcoTariffHash(location.hash)"));
  assert.ok(html.includes("buildTcoComparison(scenarios, selected, km, tariff)"));
  // Clear handler empties the selection, unchecks every toggle and rewrites the hash
  const clearBlock = html.split('clearBtn.addEventListener("click"')[1].split("});")[0];
  assert.ok(clearBlock.includes("selected = []"));
  assert.ok(clearBlock.includes('document.querySelectorAll(".cmp-toggle")'));
  assert.ok(clearBlock.includes("box.checked = false"));
  assert.ok(clearBlock.includes("render(); writeHash()"));
});

test("stale matrix and scenario rows cannot override live evidence holds", async () => {
  const root = await mkdtemp(path.join(os.tmpdir(), "rosetta-hold-"));
  try {
    const dir = path.join(root, "data", "inventory");
    await mkdir(dir, { recursive: true });
    const readJson = async name => JSON.parse(await readFile(path.join(ROOT, "data", "inventory", name), "utf8"));
    const inventory = await readJson("consolidated_vehicle_inventory.json");
    const matrix = await readJson("tco_readiness_matrix.json");
    const ids = expandedScenarios.slice(0, 2).map(s => s.config_id);
    const find = id => inventory.configurations.find(row => row.config_id === id);
    find(ids[0]).quarantine_notices = [{ reason: "Synthetic test hold" }];
    find(ids[1]).identity_status = "UNRESOLVED_OBSERVATION";
    for (const [file, value] of [
      ["consolidated_vehicle_inventory.json", inventory],
      ["tco_readiness_matrix.json", matrix],
      ["ev_tco_scenarios_expanded.json", { scenarios: expandedScenarios }],
    ]) {
      await writeFile(path.join(dir, file), JSON.stringify(value));
    }
    const result = await loadInventory(root);
    for (const id of ids) {
      assert.equal(result.rows.find(row => row.id === id).tcoReady, false);
      assert.ok(!result.tcoScenarios.some(s => s.config_id === id));
    }
    assert.ok(result.tcoScenarios.length > 0);
  } finally {
    await rm(root, { recursive: true, force: true });
  }
});
