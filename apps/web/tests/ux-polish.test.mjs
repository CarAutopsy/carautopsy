import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { test } from "node:test";
import { loadInventory } from "../ledger-data.mjs";
import { renderComparatorHtml, renderMileageButtons, buildTcoComparison } from "../tco-compare.mjs";
import { renderTcoScenariosPanel, page } from "../ledger-preview.mjs";

const data = await loadInventory();
const scenarios = JSON.parse(await readFile(new URL("../../../data/inventory/ev_tco_scenarios_10.json", import.meta.url), "utf8")).scenarios;
const r5 = scenarios.find(s => s.config_id === "renault.r5.i.techno-150-comfort-range.hatchback.my2026.bev");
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
  const pills = nav.match(/<a class="pill[^>]*>/g) ?? [];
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
    const buttons = html.match(/<button[^>]*>/g) ?? [];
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
  const panel = renderTcoScenariosPanel(scenarios, true);
  for (const s of scenarios) {
    assert.ok(panel.includes(`aria-label="Compare ${s.label} (${s.market})"`));
  }
  assert.ok(scenarioPage.includes('id="tco-comparator" role="region" aria-label="Side-by-Side EV Operating & Tax Cost Comparator"'));
  assert.ok(scenarioPage.includes('id="catalogue" role="region" aria-label="Vehicle catalogue"'));
  // Scenario-verified vehicle cards keep descriptive compare labels and explicit market keys
  assert.ok(scenarioPage.includes(`class="cmp-toggle" data-config-id="${r5.config_id}" data-scenario-key="${r5.config_id}::AT" aria-label="Compare `));
});

test("zero-match filtering renders an empty state naming active filters with a reset control", () => {
  const url = new URL("http://127.0.0.1/?q=zzz-no-such-vehicle&make=Tesla&segment=European+commercial&powertrain=BEV");
  const html = page(data, url);
  assert.ok(html.includes("0 matching records"));
  assert.ok(html.includes('class="empty-state" role="status"'));
  assert.ok(html.includes("No matching vehicles"));
  assert.ok(html.includes("<strong>Search:</strong> zzz-no-such-vehicle"));
  assert.ok(html.includes("<strong>Make:</strong> Tesla"));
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
