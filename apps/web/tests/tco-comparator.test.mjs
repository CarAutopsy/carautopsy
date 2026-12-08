import assert from "node:assert/strict";
import { copyFile, mkdir, mkdtemp, readFile, rm } from "node:fs/promises";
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
import { renderComparatorHtml, renderMileageButtons, renderMarketFilterButtons } from "../tco-compare.mjs";
import { renderTcoScenariosPanel, page } from "../ledger-preview.mjs";

const scenarios = JSON.parse(await readFile(new URL("../../../data/inventory/ev_tco_scenarios_10.json", import.meta.url), "utf8")).scenarios;
const expandedScenarios = JSON.parse(await readFile(new URL("../../../data/inventory/ev_tco_scenarios_expanded.json", import.meta.url), "utf8")).scenarios;
const syntheticFixture = JSON.parse(await readFile(new URL("./fixtures/synthetic_tco_scenarios.fixture.json", import.meta.url), "utf8"));
const r5 = scenarios.find(s => s.config_id === "renault.r5.i.techno-150-comfort-range.hatchback.my2026.bev");
const de3 = scenarios.find(s => s.config_id === "tesla.model-3.highland.standard-rwd.my2023.bev");
const ev3 = scenarios.find(s => s.config_id === "kia.ev3.sv.air-standard-range.suv.my2027.bev");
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

  // DE Model 3 has 0 motor tax and retains exact static fees at 20k
  const de20k = scaleTcoScenarioByMileage(de3, 20000);
  assert.equal(de20k.energy_5y_eur, 5716.44);
  assert.equal(de20k.tyres_5y_eur, 2666.67);
  assert.equal(de20k.motor_tax_horizon_eur, 0);
  assert.equal(de20k.operating_5y_excl_list_eur, 13800.01);
  assert.equal(de20k.monthly_eur, 230);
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
  const cmp = buildTcoComparison(scenarios, [de3.config_id, r5.config_id, ev3.config_id, id3.config_id]);
  assert.equal(cmp.rows.length, 3);
  assert.deepEqual(cmp.rows.map(r => r.config_id), [de3.config_id, r5.config_id, ev3.config_id]);
  assert.equal(cmp.summary.count, 3);
  assert.equal(cmp.summary.cheapestConfigId, de3.config_id);
  assert.equal(cmp.summary.cheapestMonthlyEur, 195.07);
  assert.equal(cmp.isUserAssumption, false);

  const [best, second, third] = cmp.rows;
  assert.equal(best.isLowestMonthly, true);
  assert.equal(best.deltaMonthlyEur, 0);
  assert.equal(best.delta5yEur, 0);
  assert.equal(second.isLowestMonthly, false);
  assert.equal(second.deltaMonthlyEur, 22.49);
  assert.equal(second.delta5yEur, 1349.22);
  assert.equal(third.deltaMonthlyEur, 22.76);
  assert.equal(third.delta5yEur, 1365.72);

  // Duplicate ids are ignored; unknown ids are skipped
  const dedup = buildTcoComparison(scenarios, [r5.config_id, r5.config_id, "does.not.exist", ev3.config_id]);
  assert.deepEqual(dedup.rows.map(r => r.config_id), [r5.config_id, ev3.config_id]);

  // Empty selection
  const empty = buildTcoComparison(scenarios, []);
  assert.deepEqual(empty.rows, []);
  assert.equal(empty.summary.count, 0);
  assert.equal(empty.summary.cheapestConfigId, null);
});

test("buildTcoComparison deltas recomputed cleanly at 20000 km/yr", () => {
  const cmp = buildTcoComparison(scenarios, [de3.config_id, r5.config_id, ev3.config_id], 20000);
  assert.equal(cmp.annualKm, 20000);
  assert.equal(cmp.isUserAssumption, true);
  assert.equal(cmp.summary.cheapestConfigId, de3.config_id);
  assert.equal(cmp.summary.cheapestMonthlyEur, 230);
  const r5Row = cmp.rows.find(r => r.config_id === r5.config_id);
  assert.equal(r5Row.monthly_eur, 253.9);
  assert.equal(r5Row.deltaMonthlyEur, 23.9);
  assert.equal(r5Row.delta5yEur, 1433.86);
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
  const ids = [de3.config_id, r5.config_id];
  const baseline = renderComparatorHtml(buildTcoComparison(scenarios, ids, 15000));
  assert.ok(baseline.includes("draft (AT@1.2.0-draft)"));
  assert.ok(baseline.includes("draft (DE@0.1.0-draft)"));
  assert.ok(!baseline.includes("USER_ASSUMPTION"));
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
  assert.equal(JSON.parse(jsonBlock).length, 20);
});

test("expanded 20-scenario multi-market comparison, market filter & near-ready filter", async () => {
  const atScenarios = filterTcoScenariosByMarket(expandedScenarios, "AT");
  const deScenarios = filterTcoScenariosByMarket(expandedScenarios, "DE");
  assert.equal(expandedScenarios.length, 20);
  assert.equal(atScenarios.length + deScenarios.length, 20);
  assert.equal(parseTcoMarketHash("#make=Tesla&tcoMarket=DE"), "DE");
  assert.equal(parseTcoMarketHash("#tcoMarket=INVALID"), "");

  // Dual-market Model Y Standard RWD (present in both AT & DE in PUBLIC_ONLY expanded dataset) + XPeng G6 DE
  const yStdId = "tesla.model-y.juniper.standard-rwd.my2025.bev";
  const g6Id = "xpeng.g6.oct-2026-facelift.awd-performance.my2026.bev";
  const cmp = buildTcoComparison(expandedScenarios, [`${yStdId}::AT`, `${yStdId}::DE`, `${g6Id}::DE`], 15000);
  assert.equal(cmp.rows.length, 3);
  assert.deepEqual(cmp.rows.map(r => scenarioKey(r)), [`${yStdId}::AT`, `${yStdId}::DE`, `${g6Id}::DE`]);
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
    assert.equal(fallbackData.tcoScenarios.length, 10);
    assert.equal(fallbackData.counts.tco_scenario_count, 10);
    const html = page(fallbackData, new URL("http://127.0.0.1/?tco=scenario"));
    assert.ok(html.includes("First 10 Evidence-Supported European EV Operating &amp; Tax Cost Scenarios"));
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
