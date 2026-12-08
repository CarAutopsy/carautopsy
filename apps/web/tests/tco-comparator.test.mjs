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
import { renderComparatorHtml, renderMileageButtons, renderMarketFilterButtons, renderTariffControls, renderCostBreakdownBar, scaleTcoScenario, resolveTariffEurPerKwh, parseTcoTariffHash, TCO_MARKET_DEFAULT_TARIFF_EUR_KWH } from "../tco-compare.mjs";
import { renderTcoScenariosPanel, page } from "../ledger-preview.mjs";

const scenarios = JSON.parse(await readFile(new URL("../../../data/inventory/ev_tco_scenarios_10.json", import.meta.url), "utf8")).scenarios;
const expandedScenarios = JSON.parse(await readFile(new URL("../../../data/inventory/ev_tco_scenarios_expanded.json", import.meta.url), "utf8")).scenarios;
const syntheticFixture = JSON.parse(await readFile(new URL("./fixtures/synthetic_tco_scenarios.fixture.json", import.meta.url), "utf8"));
const synAt = syntheticFixture.scenarios[0];
const de3 = scenarios.find(s => s.config_id === "tesla.model-3.highland.standard-rwd.my2023.bev");
const elroq60 = scenarios.find(s => s.config_id === "skoda.elroq.60.bev");
const elroq85 = scenarios.find(s => s.config_id === "skoda.elroq.85.bev");
const p7p = scenarios.find(s => s.config_id === "xpeng.p7-plus.oct-2026.rwd-long-range.my2026.bev");

test("scaleTcoScenarioByMileage baseline 15000 returns exact statutory engine numbers", () => {
  const scaled = scaleTcoScenarioByMileage(elroq60);
  assert.equal(scaled.energy_5y_eur, elroq60.energy_5y_eur);
  assert.equal(scaled.operating_5y_excl_list_eur, elroq60.operating_5y_excl_list_eur);
  assert.equal(scaled.total_5y_eur, elroq60.total_5y_eur);
  assert.equal(scaled.monthly_eur, elroq60.monthly_eur);
  assert.equal(scaled.nova_eur, elroq60.nova_eur);
  assert.equal(scaled.motor_tax_horizon_eur, elroq60.motor_tax_horizon_eur);
  assert.equal(scaled.isUserAssumption, false);
  assert.equal(scaled.provenanceBadge, `draft (${elroq60.country_pack})`);
  assert.equal(scaleTcoScenarioByMileage(elroq60, 15000).monthly_eur, elroq60.monthly_eur);
  // Pure: input scenario is never mutated
  assert.equal(elroq60.annual_km, undefined);
});

test("scaleTcoScenarioByMileage exact cent math at 10k / 20k / custom 12k", () => {
  const at10k = scaleTcoScenarioByMileage(synAt, 10000);
  assert.equal(at10k.energy_5y_eur, 2800);
  assert.equal(at10k.tyres_5y_eur, 800);
  assert.equal(at10k.operating_5y_excl_list_eur, 11700);
  assert.equal(at10k.total_5y_eur, 11700);
  assert.equal(at10k.monthly_eur, 195);
  assert.equal(at10k.nova_eur, synAt.nova_eur);
  assert.equal(at10k.motor_tax_horizon_eur, 2400);
  assert.equal(at10k.isUserAssumption, true);
  assert.equal(at10k.provenanceBadge, "USER_ASSUMPTION (energy and tyres scaled to 10000 km/yr; draft statutory pack)");

  const at20k = scaleTcoScenarioByMileage(synAt, 20000);
  assert.equal(at20k.energy_5y_eur, 5600);
  assert.equal(at20k.tyres_5y_eur, 1600);
  assert.equal(at20k.operating_5y_excl_list_eur, 15300);
  assert.equal(at20k.total_5y_eur, 15300);
  assert.equal(at20k.monthly_eur, 255);
  assert.equal(at20k.isUserAssumption, true);

  const at12k = scaleTcoScenarioByMileage(synAt, 12000);
  assert.equal(at12k.energy_5y_eur, 3360);
  assert.equal(at12k.tyres_5y_eur, 960);
  assert.equal(at12k.operating_5y_excl_list_eur, 12420);
  assert.equal(at12k.monthly_eur, 207);

  // DE Model 3 has 0 motor tax and retains exact static fees at 20k
  const de20k = scaleTcoScenarioByMileage(de3, 20000);
  assert.equal(de20k.energy_5y_eur, 5716.44);
  assert.equal(de20k.tyres_5y_eur, 2666.67);
  assert.equal(de20k.motor_tax_horizon_eur, 0);
  assert.equal(de20k.operating_5y_excl_list_eur, 13800.01);
  assert.equal(de20k.monthly_eur, 230);
  assert.equal(de20k.provenanceBadge, "USER_ASSUMPTION (energy and tyres scaled to 20000 km/yr; draft statutory pack)");
  assert.equal(synAt.energy_5y_eur, 4200);
});

test("tyres scale with distance like the engine's linear km formula", () => {
  // The engine computes tyres = km / replacement_interval_km * cost, i.e.
  // exactly linear in annual distance; the client-side estimate must apply
  // the same ratio instead of freezing tyres at the baseline value.
  for (const km of [1000, 10000, 12000, 20000, 100000]) {
    const scaled = scaleTcoScenarioByMileage(synAt, km);
    const expected = Math.round(synAt.tyres_5y_eur * (km / 15000) * 100) / 100;
    assert.equal(scaled.tyres_5y_eur, expected, `tyres at ${km} km/yr`);
    const sum = Math.round((synAt.motor_tax_horizon_eur + scaled.energy_5y_eur + synAt.maintenance_5y_eur
      + synAt.insurance_5y_eur + scaled.tyres_5y_eur + synAt.inspection_5y_eur) * 100) / 100;
    assert.equal(scaled.operating_5y_excl_list_eur, sum, `operating at ${km} km/yr must include the scaled tyres`);
    assert.equal(scaled.total_5y_eur, scaled.operating_5y_excl_list_eur);
    assert.ok(!scaled.provenanceBadge.includes("NOT rescaled"), "badge must not claim tyres stay unscaled");
  }
  // Baseline keeps the exact engine numbers, tyres included.
  const baseline = scaleTcoScenarioByMileage(synAt);
  assert.equal(baseline.tyres_5y_eur, synAt.tyres_5y_eur);
});


test("scaleTcoScenarioByMileage invalid mileage fails safely back to baseline", () => {
  for (const bad of [undefined, null, NaN, Infinity, -5000, 0, 999, 100001, "20000", {}]) {
    const scaled = scaleTcoScenarioByMileage(synAt, bad);
    assert.equal(scaled.annual_km, 15000);
    assert.equal(scaled.isUserAssumption, false);
    assert.equal(scaled.energy_5y_eur, 4200);
    assert.equal(scaled.total_5y_eur, 13500);
    assert.equal(scaled.monthly_eur, 225);
  }
  assert.equal(scaleTcoScenarioByMileage(synAt, 1000).isUserAssumption, true);
  assert.equal(scaleTcoScenarioByMileage(synAt, 100000).isUserAssumption, true);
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
      const broken = { ...synAt, [field]: bad };
      for (const km of [15000, 20000]) {
        assert.throws(
          () => scaleTcoScenarioByMileage(broken, km),
          new RegExp(`missing or non-finite ${field}`),
          `${field}=${String(bad)} at ${km} km/yr must throw, not produce NaN`
        );
      }
    }
    const missing = { ...synAt };
    delete missing[field];
    assert.throws(() => scaleTcoScenarioByMileage(missing, 20000), new RegExp(`missing or non-finite ${field}`));
  }
  // A fully numeric scenario still scales cleanly (guard is not over-broad)
  assert.equal(scaleTcoScenarioByMileage(synAt, 20000).monthly_eur, 255);
});

test("buildTcoComparison selects at most 3 in selection order and computes deltas vs cheapest", () => {
  const cmp = buildTcoComparison(scenarios, [de3.config_id, elroq60.config_id, elroq85.config_id, p7p.config_id]);
  assert.equal(cmp.rows.length, 3);
  assert.deepEqual(cmp.rows.map(r => r.config_id), [de3.config_id, elroq60.config_id, elroq85.config_id]);
  assert.equal(cmp.summary.count, 3);
  assert.equal(cmp.summary.cheapestConfigId, de3.config_id);
  assert.equal(cmp.summary.cheapestMonthlyEur, 195.07);
  assert.equal(cmp.isUserAssumption, false);

  const [best, second, third] = cmp.rows;
  assert.equal(best.isLowestMonthly, true);
  assert.equal(best.deltaMonthlyEur, 0);
  assert.equal(best.delta5yEur, 0);
  assert.equal(second.isLowestMonthly, false);
  assert.equal(second.deltaMonthlyEur, 24.39);
  assert.equal(second.delta5yEur, 1463.52);
  assert.equal(third.deltaMonthlyEur, 48.47);
  assert.equal(third.delta5yEur, 2908.47);

  // Duplicate ids are ignored; unknown ids are skipped
  const dedup = buildTcoComparison(scenarios, [elroq60.config_id, elroq60.config_id, "does.not.exist", elroq85.config_id]);
  assert.deepEqual(dedup.rows.map(r => r.config_id), [elroq60.config_id, elroq85.config_id]);

  // Empty selection
  const empty = buildTcoComparison(scenarios, []);
  assert.deepEqual(empty.rows, []);
  assert.equal(empty.summary.count, 0);
  assert.equal(empty.summary.cheapestConfigId, null);
});

test("buildTcoComparison deltas recomputed cleanly at 20000 km/yr", () => {
  const cmp = buildTcoComparison(scenarios, [de3.config_id, elroq60.config_id, elroq85.config_id], 20000);
  assert.equal(cmp.annualKm, 20000);
  assert.equal(cmp.isUserAssumption, true);
  assert.equal(cmp.summary.cheapestConfigId, de3.config_id);
  assert.equal(cmp.summary.cheapestMonthlyEur, 230);
  const elroqRow = cmp.rows.find(r => r.config_id === elroq60.config_id);
  assert.equal(elroqRow.isUserAssumption, true);
  assert.ok(elroqRow.delta5yEur > 0);
  assert.equal(buildTcoComparison(scenarios, [elroq60.config_id], -1).annualKm, 15000);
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
  const ids = [de3.config_id, elroq60.config_id];
  const baseline = renderComparatorHtml(buildTcoComparison(scenarios, ids, 15000));
  assert.ok(baseline.includes(`draft (${elroq60.country_pack})`));
  assert.ok(baseline.includes(`draft (${de3.country_pack})`));
  assert.ok(!baseline.includes("USER_ASSUMPTION"));
  assert.ok(baseline.includes("Delta vs Best"));
  assert.ok(baseline.includes("Best monthly (Op.+Tax)"));
  assert.ok(baseline.includes("5y Op. + Tax (excl. dep./fin.)"));
  assert.ok(baseline.includes("Monthly Op. + Tax"));
  assert.ok(baseline.includes("excludes vehicle purchase price, depreciation, and financing"));
  assert.ok(baseline.includes(`€${elroq60.monthly_eur.toFixed(2)}`));
  assert.ok(baseline.includes(" · "));

  const scaled = renderComparatorHtml(buildTcoComparison(scenarios, ids, 20000));
  const scaledElroq = scaleTcoScenarioByMileage(elroq60, 20000);
  assert.ok(scaled.includes("USER_ASSUMPTION"));
  assert.ok(scaled.includes("energy and tyres scaled to 20000 km/yr"));
  assert.ok(scaled.includes("20,000 km/yr"));
  assert.ok(scaled.includes(`€${scaledElroq.monthly_eur.toFixed(2)}`));

  const hostile = { ...synAt, label: "<script>alert(1)</script>", country_pack_status: "<b>x</b>" };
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
  assert.ok(panel.includes(`data-config-id="${elroq85.config_id}"`));
  assert.ok(panel.includes(`data-scenario-key="${elroq85.config_id}::AT"`));
  assert.ok(panel.includes('id="tco-market-filter"'));
  assert.ok(panel.includes("Austria (AT)"));
  assert.ok(panel.includes("Germany (DE)"));
  assert.ok(panel.includes("excludes vehicle purchase price, depreciation, and financing"));

  const data = await loadInventory();
  assert.equal(data.tcoScenarioSource, "expanded");
  const html = page(data, new URL("http://127.0.0.1/database?tco=scenario"));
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
  assert.ok(html.includes(`class="cmp-toggle" data-config-id="${elroq85.config_id}" data-scenario-key="${elroq85.config_id}::AT"`));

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
  const nrPage = page(data, new URL("http://127.0.0.1/database?tco=near-ready"));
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
    assert.equal(fallbackData.tcoScenarios.length, 5);
    assert.equal(fallbackData.counts.tco_scenario_count, 5);
    assert.ok(fallbackData.tcoScenarios.every(s => s.visibility === "PUBLIC_ONLY"));
    const html = page(fallbackData, new URL("http://127.0.0.1/database?tco=scenario"));
    assert.ok(html.includes("First 5 Evidence-Supported European EV Operating &amp; Tax Cost Scenarios"));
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
  const fullHtml = page(data, new URL("http://127.0.0.1/database?tco=scenario"));
  assert.ok(fullHtml.includes("€"));
  assert.ok(fullHtml.includes("·"));
  assert.ok(fullHtml.includes("—"));
  for (const token of mojibakeTokens) {
    assert.equal(fullHtml.includes(token), false, `Rendered HTML contains mojibake token ${token}`);
  }
});

test("cost per km is computed in cents from operating cost over annual_km * 5", () => {
  const baseline = scaleTcoScenario(synAt);
  assert.equal(baseline.cost_per_km_eur, 0.18); // 13500 / 75000 = 0.18
  const at20k = scaleTcoScenario(synAt, { annualKm: 20000 });
  assert.equal(at20k.cost_per_km_eur, 0.15); // 15300 / 100000 = 0.153 → 0.15
  const cmp = buildTcoComparison([synAt, de3], [synAt.config_id, de3.config_id], 15000);
  for (const row of cmp.rows) {
    assert.equal(row.cost_per_km_eur, Math.round(row.operating_5y_excl_list_eur / (row.annual_km * 5) * 100) / 100);
    assert.ok(Number.isFinite(row.cost_per_km_eur));
  }
  const html = renderComparatorHtml(cmp);
  assert.ok(html.includes("<th class=\"num\">€/km</th>"));
  assert.ok(html.includes("€0.18/km"));
});

test("cost-breakdown bar renders accessible pure-CSS segments that sum to 100%", () => {
  const scaled = scaleTcoScenario(synAt);
  const bar = renderCostBreakdownBar(scaled);
  assert.ok(bar.includes('class="cost-bar" role="img"'));
  assert.ok(bar.includes("aria-label=\"5-year cost breakdown: Tax €2,400.00, Energy €4,200.00, Tyres €1,200.00, Maintenance+Insurance+Inspection €5,700.00 (total €13,500.00)\""));
  for (const key of ["cb-tax", "cb-energy", "cb-tyres", "cb-other"]) {
    assert.ok(bar.includes(`cb-seg ${key}`));
  }
  const widths = [...bar.matchAll(/width:([\d.]+)%/g)].map(m => Number(m[1]));
  assert.equal(widths.length, 4);
  assert.ok(Math.abs(widths.reduce((a, b) => a + b, 0) - 100) < 0.05);
  assert.ok(!bar.includes("NaN"));
  assert.ok(bar.includes('aria-hidden="true"'));

  // Zero-total scenario must not divide by zero or emit NaN widths
  const zero = scaleTcoScenario({ ...synAt, energy_5y_eur: 0, tyres_5y_eur: 0, motor_tax_horizon_eur: 0, maintenance_5y_eur: 0, insurance_5y_eur: 0, inspection_5y_eur: 0, operating_5y_excl_list_eur: 0, total_5y_eur: 0, monthly_eur: 0 });
  const zeroBar = renderCostBreakdownBar(zero);
  assert.ok(!zeroBar.includes("NaN"));
  assert.ok(zeroBar.includes("width:0.00%"));

  const html = renderComparatorHtml(buildTcoComparison([synAt], [synAt.config_id], 15000));
  assert.ok(html.includes('class="cost-bar"'));
  assert.ok(html.includes("cb-legend"));
  assert.ok(!html.includes("no-print"));
});

test("scaleTcoScenario tariff adjustment scales energy against the baseline tariff", () => {
  assert.deepEqual(TCO_MARKET_DEFAULT_TARIFF_EUR_KWH, { AT: 0.35, DE: 0.3618 });
  // AT baseline 0.35 → 0.70 doubles energy, exact cents
  const doubled = scaleTcoScenario(synAt, { tariffEurPerKwh: 0.7 });
  assert.equal(doubled.energy_5y_eur, 8400);
  assert.equal(doubled.operating_5y_excl_list_eur, 17700);
  assert.equal(doubled.total_5y_eur, 17700);
  assert.equal(doubled.monthly_eur, 295);
  assert.equal(doubled.cost_per_km_eur, 0.24);
  assert.equal(doubled.tariff_eur_kwh, 0.7);
  assert.equal(doubled.baseline_tariff_eur_kwh, 0.35);
  assert.equal(doubled.isUserAssumption, true);
  assert.ok(doubled.provenanceBadge.startsWith("USER_ASSUMPTION ("));
  assert.ok(doubled.provenanceBadge.includes("electricity tariff €0.70/kWh vs baseline €0.35/kWh"));
  assert.equal(doubled.motor_tax_horizon_eur, synAt.motor_tax_horizon_eur);
  assert.equal(doubled.tyres_5y_eur, synAt.tyres_5y_eur);
  assert.equal(synAt.energy_5y_eur, 4200); // pure

  // Numeric strings are accepted; tariff equal to baseline is a no-op
  assert.deepEqual(scaleTcoScenario(synAt, { tariffEurPerKwh: "0.70" }), doubled);
  const same = scaleTcoScenario(synAt, { tariffEurPerKwh: 0.35 });
  assert.equal(same.energy_5y_eur, 4200);
  assert.equal(same.isUserAssumption, false);

  // Scenario-provided baseline overrides the market default
  const customBase = scaleTcoScenario({ ...synAt, electricity_tariff_eur_kwh: 0.5 }, { tariffEurPerKwh: 0.25 });
  assert.equal(customBase.baseline_tariff_eur_kwh, 0.5);
  assert.equal(customBase.energy_5y_eur, 2100);
  assert.equal(customBase.operating_5y_excl_list_eur, 11400);

  // DE market default 0.3618
  const de = scaleTcoScenario(de3, { tariffEurPerKwh: 0.7236 });
  assert.equal(de.baseline_tariff_eur_kwh, 0.3618);
  assert.equal(de.energy_5y_eur, Math.round(de3.energy_5y_eur * 2 * 100) / 100);

  // Combined mileage + tariff: both scale energy, badge names both assumptions
  const both = scaleTcoScenario(synAt, { annualKm: 20000, tariffEurPerKwh: 0.7 });
  assert.equal(both.energy_5y_eur, 11200);
  assert.equal(both.tyres_5y_eur, 1600);
  assert.ok(both.provenanceBadge.includes("energy and tyres scaled to 20000 km/yr"));
  assert.ok(both.provenanceBadge.includes("electricity tariff €0.70/kWh"));
  assert.equal(both.isUserAssumption, true);
});

test("invalid or missing tariff fails closed to the exact baseline (no NaN)", () => {
  const baseline = scaleTcoScenario(synAt);
  for (const bad of [undefined, null, "", "   ", NaN, 0, -0.5, Infinity, "abc", {}, true]) {
    assert.equal(resolveTariffEurPerKwh(bad), null, `resolveTariffEurPerKwh(${String(bad)})`);
    const scaled = scaleTcoScenario(synAt, { tariffEurPerKwh: bad });
    assert.deepEqual(scaled, baseline, `tariff ${String(bad)} must keep exact baseline numbers`);
    assert.equal(scaled.energy_5y_eur, 4200);
    assert.equal(scaled.isUserAssumption, false);
  }
  // Backward compatibility: mileage-only wrapper and options form agree exactly
  assert.deepEqual(scaleTcoScenarioByMileage(synAt, 20000), scaleTcoScenario(synAt, { annualKm: 20000 }));
  assert.deepEqual(scaleTcoScenarioByMileage(synAt), scaleTcoScenario(synAt));
  assert.deepEqual(scaleTcoScenarioByMileage(synAt, null), scaleTcoScenario(synAt, { annualKm: null, tariffEurPerKwh: null }));
});

test("buildTcoComparison and renderComparatorHtml carry the tariff assumption", () => {
  const cmp = buildTcoComparison([synAt], [synAt.config_id], 15000, 0.7);
  assert.equal(cmp.tariffEurPerKwh, 0.7);
  assert.equal(cmp.isUserAssumption, true);
  assert.equal(cmp.summary.isUserAssumption, true);
  assert.equal(cmp.rows[0].monthly_eur, 295);
  const html = renderComparatorHtml(cmp);
  assert.ok(html.includes("USER_ASSUMPTION"));
  assert.ok(html.includes("electricity tariff adjusted from the scenario/market baseline"));
  assert.ok(html.includes("statutory motor tax and NoVA left untouched"));
  // Invalid tariff argument keeps the baseline comparison untouched
  const invalid = buildTcoComparison([synAt], [synAt.config_id], 15000, -1);
  assert.equal(invalid.isUserAssumption, false);
  assert.equal(invalid.tariffEurPerKwh, null);
  assert.equal(invalid.rows[0].monthly_eur, 225);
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
  const html = page(data, new URL("http://127.0.0.1/database?tco=scenario"));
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

