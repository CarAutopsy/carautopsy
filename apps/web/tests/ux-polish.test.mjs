import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { test } from "node:test";
import { loadInventory, sortRows, filterRows, CATALOGUE_SORT_KEYS } from "../ledger-data.mjs";
import { renderComparatorHtml, renderMileageButtons, buildTcoComparison } from "../tco-compare.mjs";
import { renderTcoScenariosPanel, page } from "../ledger-preview.mjs";

const data = await loadInventory();
const scenarios = JSON.parse(await readFile(new URL("../../../data/inventory/ev_tco_scenarios_10.json", import.meta.url), "utf8")).scenarios;
const expandedScenarios = JSON.parse(await readFile(new URL("../../../data/inventory/ev_tco_scenarios_expanded.json", import.meta.url), "utf8")).scenarios;
const r5 = scenarios.find(s => s.config_id === "renault.r5.techno-150-ps-comfort-range.fwd.my2026.bev");
const r5Expanded = expandedScenarios.find(s => s.visibility === "PUBLIC_ONLY");
const scenarioPage = page(data, new URL("http://127.0.0.1/?tco=scenario"));

test("responsive and print media rules are present in rendered page CSS", () => {
  assert.ok(scenarioPage.includes("@media(max-width:768px)"));
  assert.ok(scenarioPage.includes("@media print"));
  // Narrow screens: filters stack, mileage buttons stack, tables scroll horizontally
  const mobile = scenarioPage.split("@media(max-width:768px)")[1].split("@media")[0];
  assert.ok(mobile.includes(".filters{grid-template-columns:1fr}"));
  assert.ok(mobile.includes(".km-buttons{flex-direction:column"));
  assert.ok(mobile.includes(".km-btn{width:100%}"));
  assert.ok(scenarioPage.includes(".table-scroll{overflow-x:auto;max-width:100%}"));
  assert.ok(scenarioPage.includes('class="table-scroll" style="overflow-x:auto"'));
  // Print: interactive chrome hidden, disclosures kept visible
  const print = scenarioPage.split("@media print")[1].split("</style>")[0];
  assert.ok(print.includes(".no-print,.cmp-toggle{display:none!important}"));
  assert.ok(!print.includes(".note{display:none"));
  assert.ok(!print.includes(".badge-assumption{display:none"));
  assert.ok(print.includes(".table-scroll{overflow:visible}"));
  // Interactive chrome carries no-print; disclosures do not
  assert.ok(scenarioPage.includes('<nav class="pills no-print"'));
  assert.ok(scenarioPage.includes('class="filters no-print"'));
  assert.ok(scenarioPage.includes('class="km-buttons no-print"'));
  assert.ok(scenarioPage.includes('<th class="no-print">Compare</th>'));
  assert.ok(!scenarioPage.includes('class="note no-print"'));
  // Focus visibility for keyboard navigation
  assert.ok(scenarioPage.includes(":focus-visible"));
  assert.ok(scenarioPage.includes("outline:3px solid"));
});

test("filter pills expose toggle semantics with aria-pressed", () => {
  const nav = scenarioPage.split('<nav class="pills no-print"')[1].split("</nav>")[0];
  const pills = nav.match(/<a class="pill[^"]*>/g) ?? [];
  assert.equal(pills.length, 10);
  for (const pill of pills) {
    assert.ok(pill.includes('role="button"'));
    assert.ok(/aria-pressed="(true|false)"/.test(pill));
  }
  // Active pill for ?tco=scenario is pressed, inactive ones are not
  assert.equal(pills.filter(p => p.includes('aria-pressed="true"')).length, 1);
  const active = pills.find(p => p.includes('aria-pressed="true"'));
  assert.ok(active.includes("pill active"));
  const allPage = page(data, new URL("http://127.0.0.1/"));
  assert.ok(allPage.includes('aria-pressed="true"'));
});

test("mileage buttons are semantic buttons with aria-pressed and descriptive labels", () => {
  for (const km of [10000, 15000, 20000]) {
    const html = renderMileageButtons(km);
    const buttons = html.match(/<button[^"]*>/g) ?? [];
    assert.equal(buttons.length, 3);
    for (const btn of buttons) {
      assert.ok(btn.includes('type="button"'));
      assert.ok(/aria-pressed="(true|false)"/.test(btn));
      assert.ok(btn.includes("aria-label=\"Set annual mileage to"));
    }
    assert.equal(buttons.filter(b => b.includes('aria-pressed="true"')).length, 1);
    assert.ok(html.includes(`data-km="${km}" aria-pressed="true"`));
  }
  const html = renderMileageButtons(15000);
  assert.ok(html.includes("10,000 km per year"));
  assert.ok(html.includes("15,000 km per year (baseline)"));
  assert.ok(html.includes("20,000 km per year"));
  assert.ok(scenarioPage.includes('id="tco-mileage" role="group" aria-label="Annual mileage presets"'));
});

test("compare checkboxes name the vehicle and market; panels are labelled regions", () => {
  // Publication firewall: the panel renders PUBLIC_ONLY scenarios only, and the
  // committed fallback scenarios carry no visibility metadata (fail closed).
  const panel = renderTcoScenariosPanel(scenarios, true);
  const shown = scenarios.filter(s => s.visibility === "PUBLIC_ONLY");
  assert.equal(shown.length, 0);
  for (const s of scenarios) {
    assert.equal(panel.includes(`aria-label="Compare ${s.label} (${s.market})"`), s.visibility === "PUBLIC_ONLY", s.label);
  }
  assert.ok(scenarioPage.includes('id="tco-comparator" role="region" aria-label="Side-by-Side EV Operating & Tax Cost Comparator"'));
  assert.ok(scenarioPage.includes('id="catalogue" role="region" aria-label="Vehicle catalogue"'));
  // Scenario-verified vehicle cards keep descriptive compare labels and explicit market keys
  assert.ok(scenarioPage.includes(`class="cmp-toggle" data-config-id="${r5Expanded.config_id}" data-scenario-key="${r5Expanded.config_id}::AT" aria-label="Compare `));
});

test("zero-match filtering renders an empty state naming active filters with a reset control", () => {
  const url = new URL("http://127.0.0.1/?q=zzz-no-such-vehicle&make=Tesla&segment=European+commercial&powertrain=BEV");
  const html = page(data, url);
  assert.ok(html.includes("0 matching records"));
  assert.ok(html.includes('class="empty-state" role="status"'));
  assert.ok(html.includes("No matching vehicles"));
  assert.ok(html.includes("<strong>Search:</strong> zzz-no-such-vehicle"));
  assert.ok(html.includes('<strong>Make:</strong> <span style="display:inline-flex;align-items:center;gap:5px"><img src="/brand-logos/tesla.png" alt="" width="20" height="20" loading="lazy"'));
  assert.match(html, /<strong>Make:<\/strong> <span[^>]*><img src="\/brand-logos\/tesla\.png"[^>]*>Tesla<\/span>/);
  assert.ok(html.includes("<strong>Segment:</strong> European commercial"));
  assert.ok(html.includes("<strong>Powertrain:</strong> BEV"));
  assert.ok(html.includes('<a href="/" id="reset-filters" class="reset-filters">Reset all filters</a>'));
  // Reset clears query params and # hash filters via a clean pathname navigation
  assert.ok(html.includes('document.getElementById("reset-filters")'));
  assert.ok(html.includes("location.assign(location.pathname)"));
  // No empty state when records match
  assert.ok(!scenarioPage.includes('class="empty-state"'));
});

test("empty state escapes hostile filter values and print keeps USER_ASSUMPTION disclosure", () => {
  const hostile = page(data, new URL("http://127.0.0.1/?q=%3Cscript%3Ealert(1)%3C/script%3E"));
  assert.ok(hostile.includes('class="empty-state"'));
  assert.ok(!hostile.includes("<script>alert(1)</script>"));
  assert.ok(hostile.includes("&lt;script&gt;alert(1)&lt;/script&gt;"));

  const scaled = renderComparatorHtml(buildTcoComparison(scenarios, [r5.config_id], 20000));
  assert.ok(scaled.includes("USER_ASSUMPTION"));
  assert.ok(scaled.includes("draft statutory pack"));
  assert.ok(!scaled.includes("no-print"));
  // Scenario panel opens for print/PDF export via beforeprint
  assert.ok(scenarioPage.includes('window.addEventListener("beforeprint"'));
});

test("sortRows orders by price/power/completeness with nulls always last, never coerced to 0", () => {
  assert.deepEqual([...CATALOGUE_SORT_KEYS], ["default", "price_asc", "power_desc", "completeness_desc"]);
  const mk = (id, price, power, completeness) => ({ id, price, power, completeness });
  const rows = [
    mk("null-all", null, null, null),
    mk("cheap", 10000, 50, 40),
    mk("dear", 50000, 200, 90),
    mk("mid", 30000, undefined, 70),
    mk("zero", 0, 0, 0),
  ];
  const ids = list => list.map(r => r.id);
  assert.deepEqual(ids(sortRows(rows, "price_asc")), ["zero", "cheap", "mid", "dear", "null-all"]);
  assert.deepEqual(ids(sortRows(rows, "power_desc")), ["dear", "cheap", "zero", "null-all", "mid"]);
  assert.deepEqual(ids(sortRows(rows, "completeness_desc")), ["dear", "mid", "cheap", "zero", "null-all"]);
  // Missing values keep their relative order (stable) and stay last even when
  // a real 0 exists — null is never treated as the cheapest or weakest.
  assert.deepEqual(ids(sortRows(rows, "default")), ids(rows));
  assert.deepEqual(ids(sortRows(rows, "bogus")), ids(rows));
  assert.deepEqual(ids(sortRows(rows)), ids(rows));
  assert.deepEqual(ids(rows), ["null-all", "cheap", "dear", "mid", "zero"]); // input not mutated
  assert.deepEqual(sortRows(null, "price_asc"), []);
  // Ties are stable: equal prices keep catalogue order
  const tied = [mk("a", 100, 10, 10), mk("b", 100, 10, 10), mk("c", null, null, null)];
  assert.deepEqual(ids(sortRows(tied, "price_asc")), ["a", "b", "c"]);
});

test("filter bar exposes a sort select and the page renders a globally sorted flat list", () => {
  assert.ok(scenarioPage.includes('<select name="sort">'));
  for (const key of CATALOGUE_SORT_KEYS) {
    assert.ok(scenarioPage.includes(`<option value="${key}"`));
  }
  const sortedPage = page(data, new URL("http://127.0.0.1/?sort=price_asc"));
  assert.ok(sortedPage.includes('<option value="price_asc" selected>'));
  const renderedIds = [...sortedPage.matchAll(/data-entry-id="([^"]+)"/g)].map(m => m[1]);
  const expected = sortRows(data.rows, "price_asc").slice(0, 120).map(r => r.id);
  assert.deepEqual(renderedIds, expected);
  // Cheapest recorded price first; every null-price record sorts after all priced ones
  const sortedAll = sortRows(data.rows, "price_asc");
  const firstNull = sortedAll.findIndex(r => r.price == null);
  assert.ok(firstNull > 0);
  assert.ok(sortedAll.slice(0, firstNull).every(r => typeof r.price === "number" && r.price > 0));
  assert.ok(sortedAll.slice(firstNull).every(r => r.price == null));
  const powerPage = page(data, new URL("http://127.0.0.1/?sort=power_desc"));
  const powerIds = [...powerPage.matchAll(/data-entry-id="([^"]+)"/g)].map(m => m[1]);
  assert.deepEqual(powerIds, sortRows(data.rows, "power_desc").slice(0, 120).map(r => r.id));
  // Unknown sort keys fall back to the default grouped view
  const bogus = page(data, new URL("http://127.0.0.1/?sort=bogus"));
  assert.ok(bogus.includes('<option value="default" selected>'));
});

test("reset filters link appears whenever any filter or sort is active", () => {
  const tesla = page(data, new URL("http://127.0.0.1/?make=Tesla"));
  assert.ok(tesla.includes('id="reset-filters"'));
  assert.ok(tesla.includes("Reset filters"));
  assert.ok(tesla.includes('href="/" id="reset-filters"'));
  const sorted = page(data, new URL("http://127.0.0.1/?sort=power_desc"));
  assert.ok(sorted.includes('id="reset-filters"'));
  const unfiltered = page(data, new URL("http://127.0.0.1/"));
  assert.ok(!unfiltered.includes('id="reset-filters"'));
  // Exactly one reset control per page (empty state owns it when nothing matches)
  const zero = page(data, new URL("http://127.0.0.1/?q=zzz-no-such-vehicle"));
  assert.equal((zero.match(/id="reset-filters"/g) ?? []).length, 1);
  assert.equal((tesla.match(/id="reset-filters"/g) ?? []).length, 1);
});

test("pagination renders only for the unfiltered catalogue, deterministically", () => {
  const total = data.rows.length;
  assert.ok(total > 120);
  const totalPages = Math.ceil(total / 120);
  const cards = html => (html.match(/data-entry-id="/g) ?? []).length;

  const home = page(data, new URL("http://127.0.0.1/"));
  assert.ok(home.includes(`Showing 1–120 of ${total}`));
  assert.ok(home.includes(`${total} matching records`));
  assert.ok(home.includes('class="pagination no-print" aria-label="Catalogue pagination"'));
  assert.ok(home.includes(`Page 1 of ${totalPages}`));
  assert.ok(home.includes('href="/?page=2" rel="next"'));
  assert.ok(home.includes('<span class="disabled" aria-disabled="true">← Prev</span>'));
  assert.equal(cards(home), 120);

  const p2 = page(data, new URL("http://127.0.0.1/?page=2"));
  assert.ok(p2.includes(`Showing 121–240 of ${total}`));
  assert.ok(p2.includes('href="/" rel="prev"'));
  assert.ok(p2.includes('href="/?page=3" rel="next"'));
  assert.equal(cards(p2), 120);

  // Out-of-range and invalid page params clamp deterministically
  const clamp = page(data, new URL("http://127.0.0.1/?page=99999"));
  assert.ok(clamp.includes(`Page ${totalPages} of ${totalPages}`));
  assert.ok(clamp.includes(`Showing ${(totalPages - 1) * 120 + 1}–${total} of ${total}`));
  for (const bad of ["0", "-3", "abc", ""]) {
    const html = page(data, new URL(`http://127.0.0.1/?page=${bad}`));
    assert.ok(html.includes("Showing 1–120 of "), `page=${bad} must fall back to page 1`);
  }

  // Narrowing filters keep the full result set: no pagination, no sliced cards
  const teslaRows = filterRows(data.rows, "", "Tesla");
  const tesla = page(data, new URL("http://127.0.0.1/?make=Tesla"));
  assert.ok(!tesla.includes('class="pagination'));
  assert.equal(cards(tesla), teslaRows.length);
  const nearReady = page(data, new URL("http://127.0.0.1/?tco=near-ready"));
  assert.ok(!nearReady.includes('class="pagination'));
  assert.equal(cards(nearReady), data.counts.tco_near_ready_count);
  assert.ok(data.counts.tco_near_ready_count > 120); // proves filtered views bypass the 120 cap
  // page param is ignored when a narrowing filter is active
  const teslaP2 = page(data, new URL("http://127.0.0.1/?make=Tesla&page=2"));
  assert.equal(cards(teslaP2), teslaRows.length);
  assert.ok(!teslaP2.includes('class="pagination'));

  // Sort + pagination compose: page 2 of the sorted list, links preserve sort
  const sortedP2 = page(data, new URL("http://127.0.0.1/?sort=price_asc&page=2"));
  const sortedIds = [...sortedP2.matchAll(/data-entry-id="([^"]+)"/g)].map(m => m[1]);
  assert.deepEqual(sortedIds, sortRows(data.rows, "price_asc").slice(120, 240).map(r => r.id));
  assert.ok(sortedP2.includes('href="/?sort=price_asc" rel="prev"'));
  assert.ok(sortedP2.includes('href="/?sort=price_asc&page=3" rel="next"'));
});

test("tariff controls, clear button and cost bar stay accessible and print-safe", () => {
  assert.ok(scenarioPage.includes('id="tco-tariff" role="group" aria-label="Electricity tariff adjustment"'));
  assert.ok(scenarioPage.includes('class="tariff-controls no-print"'));
  assert.ok(scenarioPage.includes('<button type="button" id="tco-clear-selection" class="clear-selection" disabled>Clear selection</button>'));
  assert.ok(scenarioPage.includes('id="tco-tariff-input"'));
  // Print keeps the breakdown bar legible with borders instead of relying on fills
  const print = scenarioPage.split("@media print")[1].split("</style>")[0];
  assert.ok(print.includes(".cost-bar{border:1px solid #000"));
  assert.ok(print.includes(".cb-seg{border:1px solid #000}"));
  assert.ok(scenarioPage.includes("print-color-adjust:exact"));
  // Focus visibility covers the new controls via the shared button/input rules
  assert.ok(scenarioPage.includes("button:focus-visible"));
  assert.ok(scenarioPage.includes("input:focus-visible"));
});
