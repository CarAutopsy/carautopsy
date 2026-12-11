// Browser acceptance for the Tesla customer preview against the live loopback engine.
// Run with the engine on 127.0.0.1:8000 and this preview on 127.0.0.1:3001:
//   node tests/tesla-preview.acceptance.mjs
// Not part of `npm test` (filename does not match the test-file pattern).
import assert from "node:assert/strict";
import { chromium } from "playwright";

const BASE = process.env.TESLA_PREVIEW_URL || "http://127.0.0.1:3001";
const results = { url: BASE, checks: [], blockers: [] };
const ok = (name, detail) => { results.checks.push({ name, detail }); console.log("PASS", name, "-", detail); };
const blocked = (name, detail) => { results.blockers.push({ name, detail }); console.log("BLOCKED", name, "-", detail); };

const browser = await chromium.launch({ headless: true });
try {
  const page = await browser.newPage();
  let calc = null;
  page.on("response", async response => {
    if (response.url().endsWith("/calculate")) calc = await response.json().catch(() => null);
  });
  await page.goto(BASE, { waitUntil: "load" });
  await page.waitForFunction(() => document.getElementById("ledger-summary")?.textContent.includes("Tesla records"), null, { timeout: 15000 });
  ok("loopback page + reviewed ledger", await page.textContent("#ledger-summary"));

  // Model, generation and selectable production year.
  await page.selectOption("#model", "Model Y");
  const years = await page.$$eval("#year option", options => options.map(o => o.value).filter(Boolean));
  assert.ok(years.includes("2025") && years.includes("2026"), "selectable years must include 2025 and 2026");
  await page.selectOption("#year", "2025");
  const references = await page.$$eval("#reference option", options => options.map(o => ({ value: o.value, label: o.textContent })));
  const rwd = references.find(r => r.label.includes("RWD (standard)"));
  assert.ok(rwd, "Juniper RWD commercial reference must be selectable");
  await page.selectOption("#reference", rwd.value);
  const generation = (await page.textContent("#generation")) || "";
  assert.ok(generation.includes("Juniper"), "2025 Model Y must display the Juniper generation");
  ok("model / generation / production year / commercial reference", `Model Y · 2025 · ${generation.trim()} · ${rwd.label}`);

  // New versus used acquisition handling.
  await page.selectOption("#condition", "used");
  assert.equal(await page.inputValue("#condition"), "used");
  await page.selectOption("#condition", "new");
  ok("new versus used selection", "both acquisition modes selectable; cash-only scene retained");

  // Identity/evidence blockers: no reconciled group, then no exact recorded year.
  await page.selectOption("#model", "Model 3");
  await page.selectOption("#year", "2017");
  const m3refs = await page.$$eval("#reference option", options => options.map(o => ({ value: o.value, label: o.textContent })).filter(o => o.value));
  await page.selectOption("#reference", m3refs[0].value);
  const noGroup = (await page.textContent("#ledger-note")) || "";
  assert.match(noGroup, /No reconciled ledger record for this reference family/);
  assert.equal(await page.isDisabled("#ledger-copy"), true);
  blocked("no reconciled ledger group", noGroup.trim());
  const lr = m3refs.find(r => r.label.includes("Long Range AWD"));
  await page.selectOption("#reference", lr.value);
  const noExact = (await page.textContent("#ledger-note")) || "";
  assert.match(noExact, /No exact recorded model year in this family/);
  assert.equal(await page.isDisabled("#ledger-copy"), true);
  blocked("no exact recorded year / unresolved identity", noExact.trim());

  // Customer scenario with an explicit purchase-price assumption and live engine calculation.
  await page.selectOption("#model", "Model Y");
  await page.selectOption("#year", "2025");
  await page.selectOption("#reference", rwd.value);
  const inputs = {
    gross_price_eur: "44000", own_weight_kg: "1906", maximum_mass_kg: "2416",
    continuous_power_kw: "110", consumption_kwh_100km: "14", annual_km: "15000",
    years: "5", electricity_tariff: "0.30", resale: "18000", fees: "0",
    registration_date: "2027-01-01", ownership_start: "2027-01-01",
  };
  for (const [id, value] of Object.entries(inputs)) await page.fill(`#${id}`, value);
  await page.check("#confirm");
  await page.click("#calculate");
  await page.waitForSelector("#results:not([hidden])", { timeout: 20000 });
  assert.ok(calc && calc.estimate === true, "engine must return an estimate receipt");
  const t = calc.tco, f = calc.finance;
  assert.equal(t.data_confidence, "USER_ASSUMPTION");
  assert.equal(t.variant_id, null);
  assert.equal(t.model, "Model Y");
  assert.equal(t.variant_name, "RWD (standard)");
  assert.equal(t.first_registration_date, "2027-01-01");
  assert.equal(t.ownership_start, "2027-01-01");
  assert.equal(t.inputs.annual_km, 15000);
  assert.equal(t.inputs.years, 5);
  assert.equal(t.list_price_eur, 44000, "customer purchase-price assumption must reach the engine");
  assert.equal(f.horizon_months, 60);
  assert.ok(Number.isSafeInteger(f.totals.economic_cost_cents) && f.totals.economic_cost_cents > 0);
  assert.ok(String(calc.engine_version).length > 0 && String(calc.country_pack).length > 0);
  assert.match((await page.textContent("#receipt")) || "", /USER_ASSUMPTION/);
  assert.match((await page.textContent("#total")) || "", /\d/);
  ok("live engine-backed ownership calculation", `engine ${calc.engine_version} · pack ${calc.country_pack} · ${f.totals.economic_cost_cents} cents · USER_ASSUMPTION`);

  // Exact blocker for an invalid ownership date (client-side contract, no engine call).
  await page.uncheck("#confirm");
  await page.fill("#ownership_start", "2026-12-31");
  await page.check("#confirm");
  await page.click("#calculate");
  await page.waitForFunction(() => /Enter valid dates|ownership cannot begin/.test(document.getElementById("status")?.textContent || ""), null, { timeout: 5000 });
  blocked("invalid ownership date", (await page.textContent("#status")) || "");

  results.status = "ACCEPTED";
} catch (error) {
  results.status = "FAILED";
  results.error = String(error?.stack || error);
  console.error(results.error);
  process.exitCode = 1;
} finally {
  await browser.close();
  console.log("ACCEPTANCE_RESULT " + JSON.stringify(results, null, 2));
}
