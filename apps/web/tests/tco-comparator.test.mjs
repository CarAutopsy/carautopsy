import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { test } from "node:test";
import { scaleTcoScenarioByMileage, buildTcoComparison, parseFilterHash, parseTcoMarketHash, serializeFilterHash, scenarioKey, filterTcoScenariosByMarket, loadInventory, filterRows } from "../ledger-data.mjs";
import { renderComparatorHtml, renderMileageButtons, renderMarketFilterButtons } from "../tco-compare.mjs";
import { renderTcoScenariosPanel, page } from "../ledger-preview.mjs";

const scenarios = JSON.parse(await readFile(new URL("../../../data/inventory/ev_tco_scenarios_10.json", import.meta.url), "utf8")).scenarios;
const expandedScenarios = JSON.parse(await readFile(new URL("../../../data/inventory/ev_tco_scenarios_expanded.json", import.meta.url), "utf8")).scenarios;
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
  assert.equal(r5.energy_5y_eur, 4541.25);
  assert.equal("isUserAssumption" in r5, false);
  assert.equal("provenanceBadge" in r5, false);
});

test("scaleTcoScenarioByMileage exact cent math at 10k / 20k / custom 12k", () => {
  const at10k = scaleTcoScenarioByMileage(r5, 10000);
  assert.equal(at10k.energy_5y_eur, 3027.5);
  assert.equal(at10k.operating_5y_excl_list_eur, 11539.7);
  assert.equal(at10k.total_5y_eur, 11539.7);
  assert.equal(at10k.monthly_eur, 192.33);
  assert.equal(at10k.nova_eur, r5.nova_eur);
  assert.equal(at10k.motor_tax_horizon_eur, 1168.2);
  assert.equal(at10k.isUserAssumption, true);
  assert.equal(at10k.provenanceBadge, "USER_ASSUMPTION (energy scaled to 10000 km/yr; draft statutory pack)");

  const at20k = scaleTcoScenarioByMileage(r5, 20000);
  assert.equal(at20k.energy_5y_eur, 6055);
  assert.equal(at20k.operating_5y_excl_list_eur, 14567.2);
  assert.equal(at20k.total_5y_eur, 14567.2);
  assert.equal(at20k.monthly_eur, 242.79);

  const at12k = scaleTcoScenarioByMileage(r5, 12000);
  assert.equal(at12k.energy_5y_eur, 3633);
  assert.equal(at12k.operating_5y_excl_list_eur, 12145.2);
  assert.equal(at12k.monthly_eur, 202.42);

  // DE pack: zero horizon tax stays zero, non-AT inspection cost preserved
  const de20k = scaleTcoScenarioByMileage(de3, 20000);
  assert.equal(de20k.energy_5y_eur, 5716.44);
  assert.equal(de20k.motor_tax_horizon_eur, 0);
  assert.equal(de20k.operating_5y_excl_list_eur, 13133.34);
  assert.equal(de20k.monthly_eur, 218.89);
  assert.equal(de20k.provenanceBadge, "USER_ASSUMPTION (energy scaled to 20000 km/yr; draft statutory pack)");
});

test("scaleTcoScenarioByMileage invalid mileage fails safely back to baseline", () => {
  for (const bad of [0, -5000, 999, 100001, NaN, Infinity, -Infinity, "20000", null, true, {}]) {
    const scaled = scaleTcoScenarioByMileage(r5, bad);
    assert.equal(scaled.energy_5y_eur, 4541.25, `input ${String(bad)} must fall back to baseline`);
    assert.equal(scaled.total_5y_eur, 13053.45);
    assert.equal(scaled.monthly_eur, 217.56);
    assert.equal(scaled.isUserAssumption, false);
    assert.equal(scaled.provenanceBadge, "draft (AT@1.2.0-draft)");
  }
  // Boundary values are valid
  assert.equal(scaleTcoScenarioByMileage(r5, 1000).isUserAssumption, true);
  assert.equal(scaleTcoScenarioByMileage(r5, 100000).isUserAssumption, true);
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
  assert.equal(cmp.summary.cheapestMonthlyEur, 218.89);
  const r5Row = cmp.rows.find(r => r.config_id === r5.config_id);
  assert.equal(r5Row.monthly_eur, 242.79);
  assert.equal(r5Row.deltaMonthlyEur, 23.9);
  assert.equal(r5Row.delta5yEur, 1433.86);
  assert.equal(r5Row.isUserAssumption, true);
  // Invalid mileage falls back to baseline for the whole comparison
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

  // Empty state serializes to empty string and parses back to all-empty defaults
  assert.equal(serializeFilterHash({}), "");
  assert.deepEqual(parseFilterHash(""), { make: "", segment: "", powertrain: "", tcoFilter: "", q: "", compare: "", km: "" });
  assert.deepEqual(parseFilterHash("#"), parseFilterHash(""));
  assert.deepEqual(parseFilterHash(null), parseFilterHash(""));

  // Unknown keys ignored, leading '#' optional, values trimmed
  const parsed = parseFilterHash("#unknown=1&make=Tesla&km=10000");
  assert.equal(parsed.make, "Tesla");
  assert.equal(parsed.km, "10000");
  assert.equal("unknown" in parsed, false);
  assert.deepEqual(parseFilterHash("make=Tesla"), parseFilterHash("#make=Tesla"));

  // compare accepts arrays on serialize, empty values are dropped
  assert.equal(serializeFilterHash({ compare: ["a.bev", "b.bev"], make: "" }), "#compare=a.bev%2Cb.bev");
  assert.equal(serializeFilterHash({ q: "  " }), "");
});

test("renderComparatorHtml smoke: badges, deltas, escaping, empty state", () => {
  const ids = [de3.config_id, r5.config_id];
  const baseline = renderComparatorHtml(buildTcoComparison(scenarios, ids, 15000));
  assert.ok(baseline.includes("draft (AT@1.2.0-draft)"));
  assert.ok(baseline.includes("draft (DE@0.1.0-draft)"));
  assert.ok(!baseline.includes("USER_ASSUMPTION"));
  assert.ok(baseline.includes("Delta vs Best"));
  assert.ok(baseline.includes("Best monthly"));
  assert.ok(baseline.includes("€217.56"));

  const scaled = renderComparatorHtml(buildTcoComparison(scenarios, ids, 20000));
  assert.ok(scaled.includes("USER_ASSUMPTION"));
  assert.ok(scaled.includes("energy scaled to 20000 km/yr"));
  assert.ok(scaled.includes("20,000 km/yr"));
  assert.ok(scaled.includes("€242.79"));

  // Hostile labels are escaped, never rendered as markup
  const hostile = { ...r5, label: "<script>alert(1)</script>", country_pack_status: "<b>x</b>" };
  const html = renderComparatorHtml(buildTcoComparison([hostile], [hostile.config_id], 10000));
  assert.ok(!html.includes("<script>"));
  assert.ok(html.includes("&lt;script&gt;"));

  assert.ok(renderComparatorHtml(buildTcoComparison(scenarios, [])).includes("Select up to 3 EVs"));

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
  assert.ok(panel.includes('id="tco-market-filter"'));
  assert.ok(panel.includes("Austria (AT)"));
  assert.ok(panel.includes("Germany (DE)"));

  const data = await loadInventory();
  const html = page(data, new URL("http://127.0.0.1/?tco=scenario"));
  assert.ok(html.includes('id="tco-comparator"'));
  assert.ok(html.includes("Side-by-Side EV TCO Comparator"));
  assert.ok(html.includes('id="tco-mileage"'));
  assert.ok(html.includes('id="tco-market-filter"'));
  assert.ok(html.includes('id="tco-comparator-body"'));
  assert.ok(html.includes('type="application/json" id="tco-scenario-data"'));
  assert.ok(html.includes('type="module"'));
  assert.ok(html.includes('from "/tco-compare.mjs"'));
  assert.ok(html.includes("parseFilterHash(location.hash)"));
  assert.ok(html.includes("parseTcoMarketHash(location.hash)"));
  // Scenario-verified vehicle cards carry compare checkboxes too
  assert.ok(html.includes(`class="cmp-toggle" data-config-id="${r5.config_id}"`));
  // Embedded JSON cannot break out of the script block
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

  // Dual-market AT vs DE side-by-side comparison for the same Model Y config + XPeng G6 DE
  const yId = "tesla.model-y.juniper.long-range-awd.my2025.bev";
  const g6Id = "xpeng.g6.oct-2026-facelift.awd-performance.my2026.bev";
  const cmp = buildTcoComparison(expandedScenarios, [`${yId}::AT`, `${yId}::DE`, `${g6Id}::DE`], 15000);
  assert.equal(cmp.rows.length, 3);
  assert.deepEqual(cmp.rows.map(r => scenarioKey(r)), [`${yId}::AT`, `${yId}::DE`, `${g6Id}::DE`]);
  const marketBtns = renderMarketFilterButtons("DE", expandedScenarios);
  assert.ok(marketBtns.includes('class="mkt-btn active" data-market="DE"'));

  // Near-ready filter surfaces queue entries & blocker fields in HTML
  const data = await loadInventory();
  const nearReadyRows = filterRows(data.rows, "", "", "", "", "near-ready");
  assert.equal(nearReadyRows.length, data.counts.tco_near_ready_count);
  assert.ok(nearReadyRows.every(r => r.tcoNearReady && r.tcoNearReady.missing_count >= 1));
  const nrPage = page(data, new URL("http://127.0.0.1/?tco=near-ready"));
  assert.ok(nrPage.includes("Near TCO-ready blocker"));
});
